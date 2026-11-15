#!/usr/bin/env python3
"""career-ops local parser: JobSpy searches (Naukri / Indeed India / LinkedIn) -> {"jobs": [...]} on stdout.

Wired in portals.yml as scan_method: local_parser, so scan.mjs applies the usual title/location/
age filters, dedups against scan-history and writes data/pipeline.md.

JobSpy (MIT, github.com/speedyapply/JobSpy) is installed in local/jobspy-venv, pinned to commit
68b88d6, which was security-reviewed on 2026-10-30. Upgrade by re-reviewing, then reinstalling at
the new commit. Runs logged out, one small search at a time.

  python3 local/jobspy_parser.py --site naukri --term "java backend developer" --location "Gurugram, Noida, Delhi"
  python3 local/jobspy_parser.py --site indeed --term "backend engineer" --location "India" --remote
  python3 local/jobspy_parser.py --self-test
"""

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

VENV_PY = Path(__file__).resolve().parent / "jobspy-venv" / "bin" / "python"
# JD text JobSpy already downloaded, kept for triage (web/src/lib/triage-batch.mjs reads
# jds/jobspy/<sha1(url)[:16]>.md, keyed by the URL this script emits).
JD_DIR = Path(os.environ.get("CAREER_OPS_ROOT") or Path(__file__).resolve().parent.parent) / "jds" / "jobspy"


def clean(v):
    # pandas fills missing cells with NaN, which JSON can't carry
    return None if v is None or v != v else str(v).strip() or None


def naukri_location(loc):
    """Naukri reads "Gurugram, India" as Gurugram OR India, which is every job in the country.
    Drop the country so the city actually filters; "India" alone means no city filter."""
    cities = [p.strip() for p in (loc or "").split(",") if p.strip() and p.strip().lower() != "india"]
    return ", ".join(cities) or None


def min_years(exp):
    m = re.match(r"\s*(\d+)", exp or "")
    return int(m.group(1)) if m else None


def salary(r):
    """Annual {min, max, currency} for scan.mjs (pipeline compensation column, salary_filter)."""
    lo, hi = r.get("min_amount"), r.get("max_amount")
    nums = {k: float(v) for k, v in (("min", lo), ("max", hi)) if v is not None and v == v and float(v) > 0}
    if not nums or clean(r.get("interval")) not in (None, "yearly"):
        return None  # hourly/daily rates do not annualize honestly
    return {**nums, "currency": clean(r.get("currency")) or "INR"}


def location(r, remote_search):
    loc = clean(r.get("location")) or ""
    mode = (clean(r.get("work_from_home_type")) or "").lower()
    # A --remote search is filtered by the site itself (Naukri, Indeed), so every row is remote.
    is_remote = remote_search or mode == "remote" or str(r.get("is_remote")) == "True"
    if is_remote and "remote" not in loc.lower():
        return f"Remote, {loc}" if loc else "Remote, India"
    return f"{loc} (Hybrid)" if mode == "hybrid" and loc else loc


def build_job(r, remote_search=False, max_min_years=None):
    """One JobSpy row -> (job dict for scan.mjs, JD markdown or None). None when the row is unusable."""
    source, title = clean(r.get("job_url")), clean(r.get("title"))
    if not source or not title:
        return None
    exp = clean(r.get("experience_range"))
    lo = min_years(exp)
    if max_min_years is not None and lo is not None and lo > max_min_years:
        return None
    # The employer's own posting when the site exposes it (Indeed, some Naukri/LinkedIn rows):
    # that is the page to verify and apply on, so it is the row's URL. The job site stays as Source.
    direct = clean(r.get("job_url_direct"))
    url = direct if direct and re.match(r"https?://", direct) else source
    company, loc, pay = clean(r.get("company")) or "", location(r, remote_search), salary(r)
    skills = r.get("skills")
    skills = ", ".join(map(str, skills)) if isinstance(skills, (list, tuple)) else clean(skills)
    facts = [
        f"Experience: {exp}" if exp else None,  # scan.mjs's experience_filter reads years from here
        f"Skills: {skills}" if skills else None,
        f"Work mode: {clean(r.get('work_from_home_type'))}" if clean(r.get("work_from_home_type")) else None,
        f"Salary: {pay.get('min', '')}-{pay.get('max', '')} {pay['currency']} per year" if pay else None,
    ]
    desc = "\n".join(x for x in [*facts, clean(r.get("description"))] if x)
    jd = None
    if desc:
        head = f"# {title} — {company}\nURL: {url}\n" + (f"Source: {source}\n" if url != source else "")
        jd = f"{head}Location: {loc}\n\n{desc}"
    job = {"title": title, "url": url, "company": company, "location": loc, "postedAt": clean(r.get("date_posted"))}
    if desc:
        job["description"] = desc
    if pay:
        job["salary"] = pay
    return job, jd


def self_test():
    assert naukri_location("Gurugram, India") == "Gurugram"
    assert naukri_location("Gurugram, Noida, Delhi") == "Gurugram, Noida, Delhi"
    assert naukri_location("India") is None
    assert min_years("3-8 Yrs") == 3 and min_years(None) is None
    nan = float("nan")
    row = {"job_url": "https://in.indeed.com/viewjob?jk=1", "job_url_direct": "https://jobs.acme.com/1", "title": "SDE",
           "company": "Acme", "location": "Remote, India", "experience_range": nan, "min_amount": 1500000.0,
           "max_amount": 2500000.0, "currency": "INR", "interval": "yearly", "description": "Build things", "is_remote": True}
    job, jd = build_job(row)
    assert job["url"] == "https://jobs.acme.com/1" and "Source: https://in.indeed.com/viewjob?jk=1" in jd
    assert job["salary"] == {"min": 1500000.0, "max": 2500000.0, "currency": "INR"} and job["location"] == "Remote, India"
    nk = {"job_url": "https://www.naukri.com/x", "title": "Java Dev", "location": "Pune, India", "experience_range": "5-9 Yrs",
          "work_from_home_type": "Hybrid", "skills": ["Java", "Kafka"], "min_amount": nan, "interval": nan}
    assert build_job(nk, max_min_years=3) is None  # needs 5+ years
    job, jd = build_job(nk)
    assert job["location"] == "Pune, India (Hybrid)" and "salary" not in job and "Skills: Java, Kafka" in jd
    assert build_job({"job_url": "https://x", "title": "A", "location": "Pune, India"}, remote_search=True)[0]["location"] == "Remote, Pune, India"
    assert build_job({"title": "no url"}) is None
    assert salary({"min_amount": 400.0, "interval": "hourly"}) is None
    print("ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--site", choices=["naukri", "linkedin", "indeed"])
    ap.add_argument("--term", action="append", help="search term; repeat for several searches in one run")
    ap.add_argument("--location", default="India")
    ap.add_argument("--remote", action="store_true", help="remote / work-from-home roles only")
    # ponytail: 25 results x 72h per term. Naukri ~2s with JDs; LinkedIn fetches each JD, ~25s,
    # so its portals.yml entries set timeout_ms: 90000. More volume = more terms/entries, not bigger searches.
    ap.add_argument("--results", type=int, default=25)
    ap.add_argument("--hours", type=int, default=72)
    # Naukri's experience_range is structured and exact, so a role whose minimum is above
    # this is dropped here. LinkedIn/Indeed have no such field; scan.mjs reads years from the JD.
    ap.add_argument("--max-min-years", type=int)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.site or not a.term:
        ap.error("--site and --term are required")
    if a.remote and a.site == "linkedin":
        # JobSpy ignores is_remote on LinkedIn: the rows would be on-site roles labelled remote.
        ap.error("--remote works for naukri and indeed only")

    try:
        from jobspy import scrape_jobs
    except ImportError:
        # Started by scan.mjs as plain `python3`: switch into the JobSpy venv once.
        # The venv python is a symlink to the system one, so compare prefixes, not resolved paths.
        if VENV_PY.exists() and sys.prefix == sys.base_prefix:
            os.execv(str(VENV_PY), [str(VENV_PY), "-I", __file__, *sys.argv[1:]])
        sys.exit("jobspy not installed: see INDIA.md (python3 -m venv local/jobspy-venv, then pip install the pinned commit)")

    where = naukri_location(a.location) if a.site == "naukri" else a.location
    jobs, errors = {}, []
    for i, term in enumerate(a.term):
        if i:
            time.sleep(2)  # one polite pause between searches on the same site
        try:
            df = scrape_jobs(
                site_name=[a.site], search_term=term, location=where, is_remote=a.remote,
                results_wanted=a.results, hours_old=a.hours, country_indeed="India", verbose=0,
                fetch_description=True, enforce_annual_salary=True,
            )
        except Exception as e:  # one failed term must not lose the others
            errors.append(f"{term}: {type(e).__name__}: {e}")
            continue
        # JobSpy swallows a block (Naukri 406, LinkedIn 429) and returns no rows: surface it.
        errors += [f"{term}: {msg}" for msg in (df.attrs.get("errors") or {}).values()]
        for r in df.to_dict("records"):
            built = build_job(r, a.remote, a.max_min_years)
            if not built or built[0]["url"] in jobs:
                continue
            job, jd = built
            if jd:
                JD_DIR.mkdir(parents=True, exist_ok=True)
                (JD_DIR / (hashlib.sha1(job["url"].encode()).hexdigest()[:16] + ".md")).write_text(jd, encoding="utf-8")
            jobs[job["url"]] = job

    for e in errors:
        print(f"jobspy_parser: {a.site}: {e}", file=sys.stderr)
    if errors and not jobs:
        # Non-zero exit: scan.mjs records the source as failed instead of "0 new", so a block is visible.
        sys.exit(1)
    print(json.dumps({"jobs": list(jobs.values())}))


if __name__ == "__main__":
    main()
