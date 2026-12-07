"""Università italiane: iscritti, immatricolati, laureati, atenei e corsi (portale Ustat del Ministero
dell'Università e della Ricerca, licenza pubblico dominio).

Scarica dal catalogo CKAN https://dati-ustat.mur.gov.it tutti i file CSV dei dataset su studenti e atenei
e li salva in dati/universita/<dataset>/<file>.csv (gzip se superano 20 MB). Riscarica un file solo se il
Ministero lo ha modificato (data di ultima modifica in dati/universita/stato.json).

Il portale non risponde ai collegamenti dall'estero (anche dai server di GitHub): in quel caso i CSV si scaricano
a mano dall'Italia e si elaborano con --da-cartella CARTELLA (stessa conversione, dataset "iscritti").

Dopo ogni aggiornamento ricalcola dati/universita/iscritti_comuni_sede.csv: iscritti per comune sede del corso
e anno accademico (dai file "iscritti per corso di studi", che hanno il codice Istat del comune sede).

Uso: python universita.py [--solo-elenco] [--da-cartella CARTELLA]
"""

import argparse
import csv
import gzip
import io
import json
import os
import re
import sys
import time

import requests

API = "https://dati-ustat.mur.gov.it/api/3/action"
CARTELLA = os.path.join("dati", "universita")
STATO = os.path.join(CARTELLA, "stato.json")
# dataset da includere (parole nel nome o nel titolo)
TEMI = re.compile(r"iscritt|immatricolat|laureat|atene|cors|sed[ei]|offerta|residenz|alloggi|fuori.?sede|"
                  r"provenienz|internazional|dottor|docent|collegi|diritto.allo.studio|dsu", re.I)
MAX_NON_COMPRESSO = 20_000_000
# proxy pubblici italiani (il portale blocca i collegamenti dall'estero). Il traffico verso il portale è HTTPS
# con verifica del certificato: il proxy fa solo da tunnel cifrato e non può leggere né alterare i file.
PROXY_IT = "https://raw.githubusercontent.com/proxyscrape/free-proxy-list/main/proxies/countries/it/data.json"
# elenco proxifly (aggiornato ogni 5 minuti, decine di migliaia di proxy verificati)
PROXY_IT_PROXIFLY = "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/countries/IT/data.txt"
PROXY_IT_LIVE = ("https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies&proxy_format=protocolipport"
                 "&format=text&country=it&timeout=10000")
MAX_PROXY_DA_PROVARE = 80

sessione = requests.Session()
sessione.headers["User-Agent"] = "scuole-portale (GitHub Actions)"


def raggiungibile(timeout=(6, 20)):
    try:
        r = sessione.get(f"{API}/package_list", timeout=timeout)
        return r.status_code == 200 and r.json().get("success")
    except (requests.RequestException, ValueError):
        return False


def trova_proxy():
    """Se il portale non risponde direttamente, prova i proxy pubblici italiani e tiene il primo che funziona."""
    if raggiungibile():
        print("Portale raggiungibile direttamente")
        return True
    elenco, visti = [], set()
    try:  # proxifly
        for riga in requests.get(PROXY_IT_PROXIFLY, timeout=60).text.split():
            proto, _, resto = riga.strip().partition("://")
            ip, _, porta = resto.partition(":")
            if ip and porta.isdigit():
                elenco.append({"protocol": proto, "ip": ip, "port": porta, "country_code": "IT"})
        print(f"proxifly: {len(elenco)} proxy italiani")
    except requests.RequestException as e:
        print(f"Elenco proxifly non disponibile: {e}")
    try:  # elenco aggiornato ogni minuto
        for riga in requests.get(PROXY_IT_LIVE, timeout=60).text.split():
            proto, _, resto = riga.strip().partition("://")
            ip, _, porta = resto.partition(":")
            if ip and porta.isdigit():
                elenco.append({"protocol": proto, "ip": ip, "port": porta, "country_code": "IT"})
    except requests.RequestException as e:
        print(f"Elenco proxy in tempo reale non disponibile: {e}")
    try:  # copia su GitHub, aggiornata ogni 5 minuti, con affidabilità e latenza
        statico = [p for p in requests.get(PROXY_IT, timeout=60).json() if p.get("country_code", "").upper() == "IT"]
        statico.sort(key=lambda p: (-(p.get("uptime_percent") or 0), p.get("latency_ms") or 9999))
        elenco = elenco + statico
    except (requests.RequestException, ValueError) as e:
        print(f"Elenco proxy su GitHub non disponibile: {e}")
    elenco = [p for p in elenco if (p["ip"], str(p["port"])) not in visti and not visti.add((p["ip"], str(p["port"])))]
    print(f"{len(elenco)} proxy italiani nell'elenco, ne provo al massimo {MAX_PROXY_DA_PROVARE}")
    for p in elenco[:MAX_PROXY_DA_PROVARE]:
        url = f"{p['protocol']}://{p['ip']}:{p['port']}"
        if p["protocol"].startswith("socks"):
            url = url.replace("socks5://", "socks5h://")
        sessione.proxies = {"http": url, "https": url}
        if raggiungibile():
            print(f"Uso il proxy {p['protocol']}://{p['ip']}:{p['port']} ({p.get('city') or ''}, {p.get('isp') or ''})")
            return True
    sessione.proxies = {}
    print("Nessun proxy italiano funzionante")
    return False


def api(azione, **parametri):
    for tentativo in range(5):
        try:
            r = sessione.get(f"{API}/{azione}", params=parametri, timeout=120)
            r.raise_for_status()
            return r.json()["result"]
        except (requests.RequestException, ValueError, KeyError) as e:
            if tentativo == 4:
                raise
            print(f"  errore {e}, riprovo")
            time.sleep(10 * (tentativo + 1))


def nome_file(risorsa):
    url = risorsa.get("url", "")
    base = os.path.basename(url.split("?")[0]) or f"{risorsa['id']}.csv"
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base)
    return base if base.lower().endswith(".csv") else base + ".csv"


def testo_csv(contenuto):
    for codifica in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return contenuto.decode(codifica)
        except UnicodeDecodeError:
            continue
    return contenuto.decode("utf-8", errors="replace")


def salva_csv(contenuto, percorso):
    """Converte un CSV del Ministero (cp1252, punto e virgola) in UTF-8 con virgola; gzip oltre 20 MB."""
    testo = testo_csv(contenuto)
    prima = testo.splitlines()[0] if testo else ""
    sep = ";" if prima.count(";") > prima.count(",") else ","
    righe = list(csv.reader(io.StringIO(testo), delimiter=sep))
    if len(righe) < 2:
        return None
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(righe)
    dati = buf.getvalue().encode("utf-8")
    for vecchio in (percorso, percorso + ".gz"):
        if os.path.exists(vecchio):
            os.remove(vecchio)
    if len(dati) > MAX_NON_COMPRESSO:
        with gzip.GzipFile(percorso + ".gz", "wb", mtime=0) as f:
            f.write(dati)
    else:
        with open(percorso, "wb") as f:
            f.write(dati)
    return righe


def leggi_salvato(percorso):
    if os.path.exists(percorso + ".gz"):
        with gzip.open(percorso + ".gz", "rt", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    if os.path.exists(percorso):
        with open(percorso, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    return []


def riepilogo_sedi():
    """Iscritti per comune sede del corso e anno accademico, dai file per corso di studi."""
    cartella = os.path.join(CARTELLA, "iscritti")
    tot = {}
    for nome in sorted(os.listdir(cartella)) if os.path.isdir(cartella) else []:
        if not re.match(r"13(bis|ter)?_iscrittixcorso", nome):
            continue
        for r in leggi_salvato(os.path.join(cartella, nome.removesuffix(".gz"))):
            sede = (r.get("SedeC") or "").strip()
            if not sede.isdigit():
                continue
            chiave = (r["AnnoA"], sede.zfill(6))
            v = tot.setdefault(chiave, {"iscritti": 0, "donne": 0, "telematiche": 0, "corsi": set(), "atenei": set()})
            n = int(float(r.get("Iscritti") or r.get("Isc") or 0))
            v["iscritti"] += n
            if "telematic" in (r.get("AteneoNOME") or "").lower():
                v["telematiche"] += n
            if (r.get("Sesso") or "").upper().startswith("F"):
                v["donne"] += n
            v["corsi"].add((r.get("AteneoCOD"), r.get("CorsoNOME")))
            v["atenei"].add(r.get("AteneoNOME", ""))
    if not tot:
        print("Riepilogo sedi: nessun file per corso di studi")
        return
    with open(os.path.join(CARTELLA, "iscritti_comuni_sede.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        # le università telematiche hanno la sede legale in un comune ma studenti a distanza in tutta Italia:
        # per la domanda di alloggi conta "iscritti_in_presenza"
        w.writerow(["anno_accademico", "codice_istat_sede", "iscritti", "iscritti_in_presenza", "iscritti_telematiche",
                    "iscritte_donne", "corsi", "atenei"])
        for (anno, cod), v in sorted(tot.items()):
            w.writerow([anno, cod, v["iscritti"], v["iscritti"] - v["telematiche"], v["telematiche"], v["donne"],
                        len(v["corsi"]), "; ".join(sorted(a.strip() for a in v["atenei"] if a))])
    print(f"Riepilogo sedi: {len(tot)} righe (anno, comune sede)")


def da_cartella(cartella):
    """Elabora i CSV scaricati a mano (dataset iscritti)."""
    stato = json.load(open(STATO, encoding="utf-8")) if os.path.exists(STATO) else {}
    n = 0
    for nome in sorted(os.listdir(cartella)):
        if not nome.lower().endswith(".csv") or "(" in nome:
            continue
        with open(os.path.join(cartella, nome), "rb") as f:
            contenuto = f.read()
        file = re.sub(r"[^A-Za-z0-9._-]+", "_", nome)
        righe = salva_csv(contenuto, os.path.join(CARTELLA, "iscritti", file))
        if righe:
            stato[f"iscritti/{file}"] = {"modificato": "scaricato a mano", "righe": len(righe) - 1,
                                        "colonne": righe[0], "fonte": "https://dati-ustat.mur.gov.it/dataset/iscritti"}
            n += 1
            print(f"  {file}: {len(righe) - 1} righe")
    with open(STATO, "w", encoding="utf-8") as f:
        json.dump(dict(sorted(stato.items())), f, ensure_ascii=False, indent=1)
    print(f"{n} file elaborati")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo-elenco", action="store_true")
    ap.add_argument("--da-cartella")
    args = ap.parse_args()
    if args.da_cartella:
        da_cartella(args.da_cartella)
        riepilogo_sedi()
        return

    stato = {}
    if os.path.exists(STATO):
        with open(STATO, encoding="utf-8") as f:
            stato = json.load(f)

    if not trova_proxy():
        print("Portale Ustat non raggiungibile: dati invariati")
        return
    try:
        pacchetti = api("package_list")
    except requests.RequestException as e:
        # il portale non accetta collegamenti dall'estero: si aggiorna a mano con --da-cartella
        print(f"Portale Ustat non raggiungibile ({e.__class__.__name__}): dati invariati")
        return
    print(f"{len(pacchetti)} dataset nel catalogo")
    scelti = []
    for nome in pacchetti:
        p = api("package_show", id=nome)
        if TEMI.search(nome) or TEMI.search(p.get("title", "")):
            scelti.append(p)
        else:
            print(f"  escluso: {nome} ({p.get('title', '')})")
    print(f"{len(scelti)} dataset scelti")

    nuovi = 0
    for p in scelti:
        print(f"== {p['name']}: {p.get('title', '')}")
        for r in p.get("resources", []):
            if (r.get("format") or "").upper() != "CSV":
                continue
            file = nome_file(r)
            chiave = f"{p['name']}/{file}"
            modifica = r.get("last_modified") or r.get("metadata_modified") or ""
            print(f"  {file}: {r.get('name', '')} (modificato {modifica[:10]})")
            if args.solo_elenco:
                continue
            percorso = os.path.join(CARTELLA, p["name"], file)
            esiste = os.path.exists(percorso) or os.path.exists(percorso + ".gz")
            if esiste and stato.get(chiave, {}).get("modificato") == modifica:
                continue
            try:
                risposta = sessione.get(r["url"], timeout=600)
                risposta.raise_for_status()
            except requests.RequestException as e:
                print(f"    non scaricato: {e}")
                continue
            righe = salva_csv(risposta.content, percorso)
            if not righe:
                print("    file vuoto, saltato")
                continue
            stato[chiave] = {"modificato": modifica, "righe": len(righe) - 1, "colonne": righe[0],
                             "fonte": r["url"], "titolo": r.get("name", "")}
            nuovi += 1
            print(f"    salvato: {len(righe) - 1} righe, colonne {righe[0]}")

    if not args.solo_elenco:
        os.makedirs(CARTELLA, exist_ok=True)
        with open(STATO, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(stato.items())), f, ensure_ascii=False, indent=1)
        riepilogo_sedi()
    print(f"File nuovi o aggiornati: {nuovi}")


if __name__ == "__main__":
    main()
