"""Third probe: job-board aggregators and a Workday rate-limit workaround."""
import json, re, time, requests
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
def p(*a): print(*a, flush=True)
def sess():
    s = requests.Session(); s.headers.update({"User-Agent": UA, "Accept-Language": "en-US"}); return s
FIN = re.compile(r"financ|bank|credit|invest|capital|account|treasur|fp&a|analyst|wealth|equity|lending|risk|audit|tax|insur|real estate|m&a", re.I)

p("=== SIMPLIFY listings")
for repo in ["SimplifyJobs/Summer2027-Internships", "SimplifyJobs/Summer2026-Internships", "vanshb03/Summer2027-Internships"]:
    for br in ["dev", "main"]:
        u = f"https://raw.githubusercontent.com/{repo}/{br}/.github/scripts/listings.json"
        try:
            r = requests.get(u, timeout=30)
            if r.status_code != 200:
                p(repo, br, r.status_code); continue
            d = r.json(); p(repo, br, "rows", len(d), "keys", sorted(d[0].keys()))
            from collections import Counter
            p(" categories", Counter(x.get("category") for x in d).most_common(12))
            p(" terms", Counter(t for x in d for t in (x.get("terms") or [])).most_common(6))
            fin = [x for x in d if x.get("active") and FIN.search(x.get("title", "")) and any("2027" in t for t in (x.get("terms") or []))]
            p(" active 2027 finance-ish titles:", len(fin), [(x["company_name"], x["title"]) for x in fin[:25]])
            break
        except Exception as e:
            p(repo, br, "ERR", e)

p("\n=== THE MUSE")
s = sess()
for cat in ["Accounting and Finance", "Finance", "Banking"]:
    try:
        r = s.get("https://www.themuse.com/api/public/jobs", params={"category": cat, "level": "Internship", "page": 0}, timeout=30)
        d = r.json(); p(cat, r.status_code, "page_count", d.get("page_count"), "total", d.get("total"),
                        [(j["company"]["name"], j["name"], [l["name"] for l in j.get("locations", [])][:2]) for j in d.get("results", [])[:12]])
        if d.get("results"): p(" keys", sorted(d["results"][0].keys()))
    except Exception as e:
        p(cat, "ERR", e)

p("\n=== RIPPLEMATCH greenhouse")
for tok in ["ripplematch", "ripplematchinterns", "ripplematchnewgrad"]:
    try:
        r = s.get(f"https://boards-api.greenhouse.io/v1/boards/{tok}/jobs", timeout=30)
        jobs = r.json().get("jobs", []) if r.status_code == 200 else []
        fin = [j["title"] for j in jobs if FIN.search(j["title"])]
        p(tok, r.status_code, "jobs", len(jobs), "finance-ish", len(fin), fin[:20])
        if jobs:
            j = jobs[0]; d = s.get(f"https://boards-api.greenhouse.io/v1/boards/{tok}/jobs/{j['id']}", timeout=30).json()
            p(" sample loc", j.get("location"), "content head:", re.sub("<[^>]+>|&\\w+;", " ", d.get("content", ""))[:500])
    except Exception as e:
        p(tok, "ERR", e)

p("\n=== WORKDAY 429 test")
def wd(tenant, w, site, prime):
    s = sess()
    host = f"https://{tenant}.{w}.myworkdayjobs.com"
    if prime:
        g = s.get(f"{host}/en-US/{site}", timeout=30); p("  prime GET", g.status_code, "cookies", list(s.cookies.keys()))
    h = {"Content-Type": "application/json", "Accept": "application/json", "Origin": host, "Referer": f"{host}/en-US/{site}"}
    tok = s.cookies.get("CALYPSO_CSRF_TOKEN")
    if tok: h["X-Calypso-CSRF-Token"] = tok
    codes = []
    for i in range(6):
        r = s.post(f"{host}/wday/cxs/{tenant}/{site}/jobs", json={"appliedFacets": {}, "limit": 20, "offset": i * 20, "searchText": "intern"}, headers=h, timeout=30)
        codes.append(r.status_code)
        if r.status_code == 200 and i == 0: p("  total", r.json().get("total"))
        time.sleep(1.2)
    return codes
for t, w, site in [("bmo", "wd3", "Campus"), ("barclays", "wd3", "External_Career_Site_Barclays"), ("statestreet", "wd1", "Global"), ("raymondjames", "wd1", "RaymondJamesEarlyCareers")]:
    for prime in (False, True):
        try:
            p(t, "prime" if prime else "plain", wd(t, w, site, prime))
        except Exception as e:
            p(t, prime, "ERR", e)
