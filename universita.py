"""Università italiane: iscritti, immatricolati, laureati, atenei e corsi (portale Ustat del Ministero
dell'Università e della Ricerca, licenza pubblico dominio).

Scarica dal catalogo CKAN https://dati-ustat.mur.gov.it tutti i file CSV dei dataset su studenti e atenei
e li salva in dati/universita/<dataset>/<file>.csv (gzip se superano 20 MB). Riscarica un file solo se il
Ministero lo ha modificato (data di ultima modifica in dati/universita/stato.json).

Uso: python universita.py [--solo-elenco]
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
                  r"provenienz|internazional|dottor|docent", re.I)
MAX_NON_COMPRESSO = 20_000_000

sessione = requests.Session()
sessione.headers["User-Agent"] = "scuole-portale (GitHub Actions)"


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo-elenco", action="store_true")
    args = ap.parse_args()

    stato = {}
    if os.path.exists(STATO):
        with open(STATO, encoding="utf-8") as f:
            stato = json.load(f)

    pacchetti = api("package_list")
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
            testo = testo_csv(risposta.content)
            prima = testo.splitlines()[0] if testo else ""
            sep = ";" if prima.count(";") > prima.count(",") else ","
            righe = list(csv.reader(io.StringIO(testo), delimiter=sep))
            if len(righe) < 2:
                print("    file vuoto, saltato")
                continue
            os.makedirs(os.path.dirname(percorso), exist_ok=True)
            buf = io.StringIO()
            csv.writer(buf, lineterminator="\n").writerows(righe)  # sempre UTF-8 con virgola
            dati = buf.getvalue().encode("utf-8")
            for vecchio in (percorso, percorso + ".gz"):
                if os.path.exists(vecchio):
                    os.remove(vecchio)
            if len(dati) > MAX_NON_COMPRESSO:
                with gzip.open(percorso + ".gz", "wb", mtime=0) as f:
                    f.write(dati)
            else:
                with open(percorso, "wb") as f:
                    f.write(dati)
            stato[chiave] = {"modificato": modifica, "righe": len(righe) - 1, "colonne": righe[0],
                             "fonte": r["url"], "titolo": r.get("name", "")}
            nuovi += 1
            print(f"    salvato: {len(righe) - 1} righe, colonne {righe[0]}")

    if not args.solo_elenco:
        os.makedirs(CARTELLA, exist_ok=True)
        with open(STATO, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(stato.items())), f, ensure_ascii=False, indent=1)
    print(f"File nuovi o aggiornati: {nuovi}")


if __name__ == "__main__":
    main()
