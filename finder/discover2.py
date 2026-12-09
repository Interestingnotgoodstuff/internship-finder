"""Fast discovery for a long list of firm names (config/firms_to_find.yaml).

For each firm it guesses board names from the firm's name and checks:
  * Greenhouse, Lever and Ashby (one cheap GET each)
  * Workday: opening https://<tenant>.<wdN>.myworkdayjobs.com/ redirects to
    the firm's default careers site, which gives the site name in one request.
Writes docs/discovery2.json and a ready-to-paste YAML block to the run summary.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "config" / "firms_to_find.yaml"
OUT = ROOT / "docs" / "discovery2.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
S = requests.Session()
S.headers.update({"User-Agent": UA, "Accept-Language": "en-US"})
WDS = ["wd1", "wd5", "wd3", "wd12", "wd501", "wd503", "wd10", "wd108"]
DROP = re.compile(r"\b(the|inc|llc|lp|co|corp|corporation|company|group|holdings|&|and|financial|partners|capital|bank|securities|advisors|management)\b")


def slugs(name: str, extra: list[str]) -> list[str]:
    base = re.sub(r"[^a-z0-9 &]", "", name.lower())
    full = base.replace(" ", "").replace("&", "")
    short = re.sub(r"\s+", "", DROP.sub(" ", base)).strip()
    first = base.split()[0] if base.split() else full
    out = []
    for s in [*extra, full, short, first, full + "careers", short + "careers"]:
        if s and s not in out:
            out.append(s)
    return out


def ok_get(url, **kw):
    try:
        r = S.get(url, timeout=20, **kw)
        return r
    except requests.RequestException:
        return None


def check_greenhouse(s):
    r = ok_get(f"https://boards-api.greenhouse.io/v1/boards/{s}/jobs")
    if r is not None and r.status_code == 200:
        n = len(r.json().get("jobs", []))
        return {"ats": "greenhouse", "token": s, "total_jobs": n}


def check_lever(s):
    r = ok_get(f"https://api.lever.co/v0/postings/{s}", params={"mode": "json"})
    if r is not None and r.status_code == 200 and isinstance(r.json(), list):
        return {"ats": "lever", "slug": s, "total_jobs": len(r.json())}


def check_ashby(s):
    r = ok_get(f"https://api.ashbyhq.com/posting-api/job-board/{s}")
    if r is not None and r.status_code == 200:
        return {"ats": "ashby", "org": s, "total_jobs": len(r.json().get("jobs", []))}


def check_workday(tenant):
    for wd in WDS:
        r = ok_get(f"https://{tenant}.{wd}.myworkdayjobs.com/", allow_redirects=True)
        time.sleep(0.5)
        if r is None or r.status_code >= 400:
            continue
        m = re.search(r"myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?([^/?#]+)", r.url)
        site = m.group(1) if m else ""
        if site and site.lower() not in ("wday", "en-us"):
            return {"ats": "workday", "tenant": tenant, "wd": wd, "site": site}
    return None


def probe_firm(f):
    name = f["name"] if isinstance(f, dict) else f
    extra = [str(x) for x in ((f.get("slugs") if isinstance(f, dict) else None) or [])]
    cat = (f.get("category") if isinstance(f, dict) else None) or "Finance"
    hits = []
    for s in slugs(name, extra):
        for fn in (check_greenhouse, check_lever, check_ashby):
            h = fn(s)
            if h:
                hits.append(h)
        if hits:
            break
    if not hits:
        for s in slugs(name, extra)[:3]:
            h = check_workday(s)
            if h:
                hits.append(h)
                break
    return name, cat, hits


def main() -> int:
    firms = yaml.safe_load(LIST.read_text())["firms"]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(12) as ex:
        results = list(ex.map(probe_firm, firms))
    report, found_yaml, missing = [], [], []
    for name, cat, hits in results:
        report.append({"name": name, "hits": hits})
        if hits:
            h = max(hits, key=lambda x: x.get("total_jobs", 0))
            fields = ", ".join(f"{k}: {v}" for k, v in h.items() if k != "total_jobs")
            line = f'  - {{name: "{name}", category: "{cat}", {fields}}}'
            found_yaml.append(line)
            print("FOUND", line, h.get("total_jobs", ""), flush=True)
        else:
            missing.append(name)
            print("miss ", name, flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    text = "## Found\n```yaml\n" + "\n".join(found_yaml) + "\n```\n\n## Not found\n" + ", ".join(missing) + "\n"
    print("\n" + text)
    if summary:
        with open(summary, "a") as fh:
            fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
