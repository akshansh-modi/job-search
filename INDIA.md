# India add-ons

This fork adds two things to career-ops for job searching in India. Everything else is upstream [career-ops](https://github.com/career-ops-hq/career-ops).

| File | What it does |
|---|---|
| `local/jobspy_parser.py` | Adds **Naukri**, **Indeed India** and **LinkedIn** searches to `/career-ops scan` via [JobSpy](https://github.com/speedyapply/JobSpy) (runs logged out). |
| `local/instahyre_parser.py` | Adds **Instahyre** searches (its public search JSON, Python stdlib only). |
| `save-draft.py` | Saves an application email with your CV attached into **Gmail Drafts** over IMAP. Python stdlib only, never sends. |

## Naukri / Indeed / LinkedIn

```bash
python3 -m venv local/jobspy-venv
local/jobspy-venv/bin/pip install "git+https://github.com/speedyapply/JobSpy@68b88d6909a2342ad75fbb945c4204a3a7ed6665"
python3 local/jobspy_parser.py --site naukri --term "java backend developer" --location "Gurugram, Noida, Delhi"
python3 local/jobspy_parser.py --site indeed --term "backend engineer" --remote --location "India"
python3 local/jobspy_parser.py --self-test
```

JobSpy is pinned to a reviewed commit. Review the diff before moving the pin.

| Flag | Meaning |
|---|---|
| `--site` | `naukri`, `indeed` (India) or `linkedin` |
| `--term` | Search term. Repeat it for several searches in one run. |
| `--location` | Naukri: cities only (`"Gurugram, Noida, Delhi"`). Naukri reads `"Gurugram, India"` as "Gurugram or anywhere in India", so the script drops the country. Indeed: `"Gurugram, Haryana"`. LinkedIn: `"Gurugram, India"`. |
| `--remote` | Remote / work-from-home roles only. Naukri and Indeed only (JobSpy cannot filter LinkedIn by remote). Use `--hours 168`: few are posted per day. |
| `--max-min-years N` | Naukri only: drop roles whose stated minimum is above N years. |
| `--hours`, `--results` | Posting age window (default 72) and results per term (default 25). |

What each row carries:

- **The employer's own posting as the URL** when the site exposes it (most Indeed rows, some Naukri). That is the page to verify and apply on; the job-site link is kept as `Source:` in the saved JD.
- **The full JD**, saved to `jds/jobspy/` for triage. Naukri JDs are included.
- **Salary** when the site states an annual figure, and `Remote, ...` / `(Hybrid)` in the location.

A blocked site (Naukri 406, LinkedIn 429) exits non-zero with the reason on stderr, so the scan shows that source as failed instead of "0 new".

## Instahyre

```bash
python3 local/instahyre_parser.py --skill Java --years 2 --location "Gurgaon, Noida, Delhi"
python3 local/instahyre_parser.py --skill Java --years 2 --remote
```

Cities are spelled as Instahyre spells them (`Gurgaon`, `Bangalore`). The API has no posting date and no JD text, so a row carries skills and a company note only, and the first scan brings in every open role at once.

## portals.yml

Add entries to `tracked_companies`:

```yaml
- name: "Naukri: Java backend / SDE (NCR)"
  careers_url: https://www.naukri.com
  scan_method: local_parser
  parser:
    command: python3
    script: local/jobspy_parser.py
    args: ["--site", "naukri", "--term", "java backend developer", "--term", "spring boot developer", "--max-min-years", "3", "--location", "Gurugram, Noida, Delhi"]
    format: jobs-json-v1
    timeout_ms: 60000
  enabled: true
```

A Naukri or Indeed search takes 2 to 12 seconds, a LinkedIn search about 25 (it fetches each JD), so LinkedIn entries set `timeout_ms: 90000`. For more coverage add terms or entries rather than bigger searches.

Job-site listings can be stale: confirm each role on the employer's own careers page before applying.

Not supported: **Foundit** (its `robots.txt` disallows the search API), **Hirist** and **Cutshort** (no listing data without their private APIs), Google Jobs (JobSpy returns nothing for it).

## Gmail drafts

1. Turn on 2-Step Verification and create an [app password](https://myaccount.google.com/apppasswords).
2. Add to `.env` in the career-ops folder (it's gitignored):

   ```
   EMAIL_ADDRESS=you@gmail.com
   EMAIL_APP_PASSWORD=abcd efgh ijkl mnop
   ```

3. `python3 save-draft.py --to hr@company.com --subject "..." --body-file email.txt --attach resume.pdf` (add `--dry-run` to test without touching Gmail).
