import re, subprocess
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
def curl(u, out=None):
    a = ["curl", "-sS", "-4", "-L", "--max-time", "90", "-A", UA] + (["-o", out] if out else []) + [u]
    return subprocess.run(a, capture_output=True, text=True).stdout
print("######## PVP JS")
js = curl("https://pvp.giustizia.it/pvp/cmsresources/bundles/ve-3f723b85/widgets/area-annunci-3f723b85/main.575805795f3dcc5d.js")
for pat in ["vendite-service", "recaptcha", "grecaptcha", "execute(", "ricerca", "/inserzion", "/annunc", "X-Recaptcha", "token"]:
    for m in list(re.finditer(re.escape(pat), js))[:4]:
        print(f"[{pat}] ...{js[max(0,m.start()-250):m.end()+250]}...".replace("\n", " "))
print("######## BDI")
t = curl("https://www.bancaditalia.it/pubblicazioni/sondaggio-abitazioni/2026-sondaggio-abitazioni/03/index.html")
for l in sorted(set(re.findall(r'href="([^"]+)"', t))):
    if re.search(r"(zip|xls|csv|pdf|app_stat|dati|tavol|statist)", l, re.I): print("   ", l)
