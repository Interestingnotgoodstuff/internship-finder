"""Probe 4: check that firm websites load, and look for a careers page."""
import re
import requests
from concurrent.futures import ThreadPoolExecutor

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
SITES = """
solomonpartners.com ducerapartners.com gordiangroup.com berkerynoyes.com jl-co.com drakestar.com
threeoceanpartners.com marlinllc.com liontree.com ardeapartners.com brightwoodlp.com deerpathcapital.com
starmountain.com starmountaincapital.com odeoncap.com odeonsecurities.com configurepartners.com
mesirow.com bglco.com pmcf.com cabreracapital.com marathoncapital.com sikich.com auctuscapitalinc.com
originmerchant.com monroecap.com freeportfinancialpartners.com fdus.com maranoncapital.com
peakstonegroup.com livingstonepartners.com dresnerpartners.com
intrepidfp.com intrepidpartnersllc.com pphb.com pickeringenergypartners.com detring.com gulfstargroup.com
eiapartners.com chironfinance.com romanchukco.com kingspointllc.com hgp.com pwpartners.com
mainstcapital.com stelluscapital.com crestlineinvestors.com capitalsouthwest.com
westlakesecurities.com navidar.com phpartners.com focus-strategies.com scaleviewpartners.com
austindalegroup.com austingrowthcapital.com cfaw.com tequityadvisors.com benchmarkintl.com
allegiancecapital.com kratoscapital.com generationalgroup.com pinecrestcp.com
""".split()
PATHS = ["careers", "careers/", "join-us", "join-our-team", "about/careers", "company/careers", "contact", "contact-us"]


def title(html):
    m = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.I | re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip()[:80] if m else ""


def check(dom):
    s = requests.Session()
    s.headers["User-Agent"] = UA
    try:
        r = s.get(f"https://{dom}", timeout=20, allow_redirects=True)
    except Exception as e:
        try:
            r = s.get(f"https://www.{dom}", timeout=20, allow_redirects=True)
        except Exception as e2:
            return f"{dom}\tERR\t{type(e2).__name__}"
    out = f"{dom}\t{r.status_code}\t{r.url}\t{title(r.text)}"
    links = sorted(set(re.findall(r'href="([^"]*(?:career|join|recruit|opportunit|talent)[^"]*)"', r.text, re.I)))[:4]
    found = []
    base = r.url.rstrip("/")
    for p in PATHS[:6]:
        try:
            c = s.get(f"{base}/{p}", timeout=15, allow_redirects=True)
            if c.status_code == 200 and len(c.text) > 2000:
                found.append(c.url)
                break
        except Exception:
            pass
    return out + f"\tlinks={links}\tcareers={found}"


with ThreadPoolExecutor(12) as ex:
    for line in ex.map(check, SITES):
        print(line, flush=True)
