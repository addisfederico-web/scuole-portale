import re, json, io, csv, zipfile, requests
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) Chrome/120.0 dati-comuni/1.0"
def get(u, **k):
    try:
        r = S.get(u, timeout=k.pop("timeout", 180), **k); print(f"-- {r.status_code} {len(r.content)} {u[:200]}"); return r
    except Exception as e:
        print(f"-- ERR {str(e)[:150]} {u[:150]}"); return None
def testa(b, n=4):
    t = b[:4000].decode("utf-8", "replace") if isinstance(b, bytes) else b[:4000]
    for l in t.splitlines()[:n]: print("   |", l[:500])
print("######## SCUOLE")
r = get("https://dati.istruzione.it/opendata/opendata/catalogo/elements1/?area=Scuole")
if r is not None:
    for l in sorted(set(re.findall(r'(leaf/[^"\'\s<>]+\.csv)', r.text)))[:40]: print("   ", l)
    for l in sorted(set(re.findall(r'href="([^"]*(?:SCUANAGRAFE|ALU|scuola)[^"]*)"', r.text, re.I)))[:30]: print("   href", l)
for f in ["SCUANAGRAFESTAT20252620250901.csv", "SCUANAGRAFEPAR20252620250901.csv", "SCUANAAUTSTAT20252620250901.csv"]:
    r = get("https://dati.istruzione.it/opendata/opendata/catalogo/elements1/leaf/" + f)
    if r is not None and r.status_code == 200: testa(r.content, 3)
print("######## SANITA")
r = get("https://www.dati.salute.gov.it/page-data/index/page-data.json")
if r is not None and r.status_code == 200:
    t = r.text
    for u in sorted(set(re.findall(r'(https?://[^"\\]+?\.(?:csv|json|zip|xlsx))', t)))[:80]: print("   ", u)
print("######## AGCOM")
r = get("https://geo.agcom.it/arcgis/sharing/rest/search?q=Reportistica%20Comuni&f=json&num=50&sortField=modified&sortOrder=desc")
if r is not None and r.status_code == 200:
    for it in r.json().get("results", [])[:20]: print("   ", it.get("id"), it.get("type"), it.get("title"), it.get("modified"))
print("######## ARIA EEA")
r = get("https://discodata.eea.europa.eu/sql?query=" + requests.utils.quote("SELECT TOP 3 * FROM [AirQualityStatistics].[latest].[Station_AggregatedStatistics] WHERE Country = 'Italy'") + "&p=1&nrOfHits=3")
if r is not None: testa(r.text, 6)
r = get("https://www.isprambiente.gov.it/it/banche-dati/banche-dati-folder/aria/qualita-dellaria")
if r is not None:
    for l in sorted(set(re.findall(r'href="([^"]+\.(?:csv|xlsx|zip))"', r.text)))[:30]: print("   ", l)
r = get("https://indicatoriambientali.isprambiente.it/it/qualita-dellaria")
print("######## BANCA D'ITALIA")
for u in ["https://www.bancaditalia.it/pubblicazioni/sondaggio-abitazioni/index.html",
          "https://www.bancaditalia.it/pubblicazioni/sondaggio-abitazioni/2025-sondaggio-abitazioni/index.html",
          "https://www.bancaditalia.it/pubblicazioni/sondaggio-abitazioni/2026-sondaggio-abitazioni/index.html"]:
    r = get(u)
    if r is not None and r.status_code == 200:
        for l in sorted(set(re.findall(r'href="([^"]*sondaggio-abitazioni[^"]*)"', r.text)))[:40]: print("   ", l)
r = get("https://www.bancaditalia.it/pubblicazioni/sondaggio-abitazioni/2025-sondaggio-abitazioni/02/app_stat_II_trim_2025.zip")
if r is not None and r.status_code == 200:
    z = zipfile.ZipFile(io.BytesIO(r.content)); print("   zip:", z.namelist()[:20])
