#!/usr/bin/env python3
"""career-ops local parser: Instahyre (India tech jobs) -> {"jobs": [...]} on stdout. Stdlib only.

Reads Instahyre's public search JSON (the one its own search page calls; robots.txt allows it,
checked 2026-11-15). Logged out, a few pages, one second apart. The API has no posting date and
no JD text, so rows carry skills + company note only: open the posting, and confirm the role on
the employer's own careers page before applying (AGENTS.md, aggregator rule).

  python3 local/instahyre_parser.py --skill Java --years 2 --location "Gurgaon, Noida, Delhi"
  python3 local/instahyre_parser.py --skill Java --years 2 --remote
  python3 local/instahyre_parser.py --self-test
"""

import argparse
import hashlib
import json
import os
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://www.instahyre.com/api/v1/job_search"
PAGE = 35  # the API's own page size
JD_DIR = Path(os.environ.get("CAREER_OPS_ROOT") or Path(__file__).resolve().parent.parent) / "jds" / "jobspy"
REMOTE = "work from home"


def wanted(locations, cities, remote):
    """The API ignores a location filter, so match here. `locations` is "Bangalore,Gurgaon"."""
    have = [c.strip().lower() for c in (locations or "").split(",")]
    if remote:
        return REMOTE in have
    return not cities or any(c in have for c in cities)


def build_job(o, years):
    url, title = o.get("public_url"), (o.get("title") or "").strip()
    if not url or not title:
        return None
    emp = o.get("employer") or {}
    places = [c.strip() for c in (o.get("locations") or "").split(",") if c.strip()]
    loc = ", ".join("Remote" if c.lower() == REMOTE else c for c in places)
    facts = [
        f"Experience: listed for candidates with {years} years of experience" if years is not None else None,
        f"Skills: {', '.join(o['keywords'])}" if o.get("keywords") else None,
        f"Company: {emp['instahyre_note']}" if emp.get("instahyre_note") else None,
    ]
    return {
        "title": title, "url": url, "company": (emp.get("company_name") or "").strip(),
        "location": f"{loc}, India" if loc else "India",
        "description": "\n".join(x for x in facts if x),
    }


def self_test():
    assert wanted("Bangalore,Gurgaon", ["gurgaon"], False) and not wanted("Bangalore", ["gurgaon"], False)
    assert wanted("Pune", [], False) and wanted("Work From Home,Pune", [], True) and not wanted("Pune", [], True)
    o = {"public_url": "https://www.instahyre.com/job-1-x/", "title": "SDE", "locations": "Gurgaon,Work From Home",
         "keywords": ["Java", "Kafka"], "employer": {"company_name": "Acme", "instahyre_note": "Builds things."}}
    j = build_job(o, 2)
    assert j["location"] == "Gurgaon, Remote, India" and j["company"] == "Acme"
    assert "Skills: Java, Kafka" in j["description"] and "2 years" in j["description"]
    assert build_job({"title": "no url"}, 2) is None
    print("ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--skill", help='skill to search, e.g. "Java"')
    ap.add_argument("--years", type=int, help="your years of experience (Instahyre matches roles open to it)")
    ap.add_argument("--location", default="", help='comma list of cities as Instahyre names them: "Gurgaon, Noida, Delhi, Bangalore"')
    ap.add_argument("--remote", action="store_true", help='only "Work From Home" roles')
    ap.add_argument("--pages", type=int, default=6, help=f"pages of {PAGE} to read (the city filter runs after download)")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.skill:
        ap.error("--skill is required")

    tls = ssl.create_default_context()
    if not tls.get_ca_certs() and os.path.exists("/etc/ssl/cert.pem"):
        tls.load_verify_locations("/etc/ssl/cert.pem")  # python.org macOS builds ship without a CA bundle
    cities = [c.strip().lower() for c in a.location.split(",") if c.strip() and c.strip().lower() != "india"]
    jobs = {}
    for page in range(a.pages):
        if page:
            time.sleep(1)
        q = {"company_size": 0, "job_type": 0, "status": 0, "skills": a.skill, "limit": PAGE, "offset": page * PAGE}
        if a.years is not None:
            q["years"] = a.years
        req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(q)}", headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0 career-ops-local-parser"})
        try:
            with urllib.request.urlopen(req, timeout=20, context=tls) as res:
                data = json.load(res)
        except Exception as e:
            # A block or an API change must read as a failed source, not as "no new jobs".
            if not jobs:
                sys.exit(f"instahyre_parser: page {page + 1}: {type(e).__name__}: {e}")
            print(f"instahyre_parser: stopped at page {page + 1}: {e}", file=sys.stderr)
            break
        for o in data.get("objects") or []:
            job = build_job(o, a.years) if wanted(o.get("locations"), cities, a.remote) else None
            if not job or job["url"] in jobs:
                continue
            jobs[job["url"]] = job
            JD_DIR.mkdir(parents=True, exist_ok=True)
            head = f"# {job['title']} — {job['company']}\nURL: {job['url']}\nLocation: {job['location']}\n\n"
            (JD_DIR / (hashlib.sha1(job["url"].encode()).hexdigest()[:16] + ".md")).write_text(head + job["description"], encoding="utf-8")
        if not (data.get("meta") or {}).get("next"):
            break
    print(json.dumps({"jobs": list(jobs.values())}))


if __name__ == "__main__":
    main()
