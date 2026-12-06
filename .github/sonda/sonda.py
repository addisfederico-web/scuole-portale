import re, json, io, zipfile, requests, subprocess
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
def get(u, **k):
    try:
        r = S.get(u, timeout=k.pop("timeout", 120), **k); print(f"-- {r.status_code} {len(r.content)} {u[:180]}"); return r
    except Exception as e:
        print(f"-- ERR {str(e)[:160]} {u[:150]}"); return None
print("######## BANCA D'ITALIA")
r = get("https://www.bancaditalia.it/pubblicazioni/sondaggio-abitazioni/2026-sondaggio-abitazioni/03/index.html")
if r is not None:
    for l in sorted(set(re.findall(r'href="([^"]+\.(?:zip|xlsx|xls|csv|pdf))"', r.text))): print("   ", l)
r = get("https://www.bancaditalia.it/pubblicazioni/sondaggio-abitazioni/ricerca/ricerca.html?min_anno_pubblicazione=2012&max_anno_pubblicazione=2012&categoria=mercabit&follow=1")
if r is not None:
    for l in sorted(set(re.findall(r'href="([^"]*sondaggio-abitazioni/20\d\d[^"]*)"', r.text)))[:12]: print("   ", l)
print("######## SANITA")
r = get("https://www.dati.salute.gov.it/page-data/index/page-data.json")
if r is not None and r.status_code == 200:
    t = r.text
    print("   chiavi:", list(r.json().keys())[:10])
    for m in sorted(set(re.findall(r'"(?:title|titolo|name)"\s*:\s*"([^"]{5,90})"', t)))[:120]: print("   T", m)
    for m in sorted(set(re.findall(r'[\w/\-.%]+\.csv', t)))[:60]: print("   F", m)
print("######## ASTE")
for u in ["https://bancadatiastegiudiziarie.giustizia.it/", "https://pvp.giustizia.it/pvp/", "https://pvp.giustizia.it/pvp/it/homepage.page"]:
    print(subprocess.run(["curl", "-sS", "-4", "-L", "--max-time", "90", "-o", "/tmp/p.html", "-w", "%{http_code} %{url_effective} %{size_download}\n", "-A", S.headers["User-Agent"], u], capture_output=True, text=True).stdout)
    try:
        t = open("/tmp/p.html", errors="replace").read()
        print("   title", re.findall(r"<title>(.*?)</title>", t, re.S)[:1])
        js = re.findall(r'(?:src)="([^"]+\.js[^"]*)"', t); print("   js", js[:10])
        base = re.match(r"https://[^/]+", u).group(0)
        for j in js[:12]:
            ju = j if j.startswith("http") else base + (j if j.startswith("/") else "/pvp/" + j)
            c = subprocess.run(["curl", "-sS", "-4", "-L", "--max-time", "60", "-A", S.headers["User-Agent"], ju], capture_output=True, text=True).stdout
            p = sorted(set(re.findall(r'["\'`]((?:https?://[a-z0-9.\-]+)?/[a-zA-Z0-9/_\-.{}$]*(?:api|ricerca|search|export|annunc|vendit|inserz|ast[ae])[a-zA-Z0-9/_\-.{}$]*)["\'`]', c)))[:60]
            if p: print("   JS", ju, len(c)); print("     ", p)
    except Exception as e:
        print("   ", e)
