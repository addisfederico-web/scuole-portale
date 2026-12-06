"""Anagrafe delle scuole italiane (Ministero dell'Istruzione e del Merito - Portale Unico dei Dati della Scuola).

Dataset (uno per anno scolastico, pubblicati a settembre):
  DS0400SCUANAGRAFESTAT  scuole statali
  DS0410SCUANAGRAFEPAR   scuole paritarie
  DS0420SCUANAAUTSTAT    scuole statali delle province autonome di Trento e Bolzano e della Valle d'Aosta
  DS0430SCUANAAUTPAR     scuole paritarie delle province autonome e della Valle d'Aosta

L'elenco dei file disponibili si legge dalla pagina di ogni dataset; si scaricano solo gli anni che mancano.
A ogni scuola si aggiunge il codice Istat del comune (dal codice catastale).

Uscita:
  dati/<AAAA-AA>/scuole.csv     tutte le scuole di quell'anno scolastico (statali e paritarie, una colonna 'gestione')
  dati/riepilogo_comuni.csv     numero di scuole per comune, anno e grado
  dati/stato.json               file elaborati
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import requests

BASE = "https://dati.istruzione.it/opendata/opendata/catalogo/elements1/"
DATASET = {"DS0400SCUANAGRAFESTAT": "statale", "DS0410SCUANAGRAFEPAR": "paritaria",
           "DS0420SCUANAAUTSTAT": "statale", "DS0430SCUANAAUTPAR": "paritaria"}
ISTAT_COMUNI = "https://www.istat.it/storage/codici-unita-amministrative/Elenco-comuni-italiani.csv"
DATI = Path("dati")
STATO = DATI / "stato.json"
COLONNE = ["anno_scolastico", "gestione", "codice_scuola", "denominazione", "codice_istituto_riferimento",
           "denominazione_istituto_riferimento", "grado", "caratteristica", "sede_direttivo", "indirizzo", "cap",
           "codice_catastale", "codice_istat", "comune", "provincia", "regione", "email", "pec", "sito_web"]
CAMPI = {"codice_scuola": "CODICESCUOLA", "denominazione": "DENOMINAZIONESCUOLA",
         "codice_istituto_riferimento": "CODICEISTITUTORIFERIMENTO",
         "denominazione_istituto_riferimento": "DENOMINAZIONEISTITUTORIFERIMENTO",
         "grado": "DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA", "caratteristica": "DESCRIZIONECARATTERISTICASCUOLA",
         "sede_direttivo": "INDICAZIONESEDEDIRETTIVO", "indirizzo": "INDIRIZZOSCUOLA", "cap": "CAPSCUOLA",
         "codice_catastale": "CODICECOMUNESCUOLA", "comune": "DESCRIZIONECOMUNE", "provincia": "PROVINCIA",
         "regione": "REGIONE", "email": "INDIRIZZOEMAILSCUOLA", "pec": "INDIRIZZOPECSCUOLA", "sito_web": "SITOWEBSCUOLA"}
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) dati-scuole/1.0"


def get(url: str) -> requests.Response:
    for n in range(4):
        try:
            r = S.get(url, timeout=180)
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass
        time.sleep(10 * (n + 1))
    raise RuntimeError(f"download fallito: {url}")


def pulisci(v: str) -> str:
    v = (v or "").strip()
    v = v.replace("https//", "https://").replace("http//", "http://")
    return "" if v.lower() == "non disponibile" else v


def main() -> int:
    DATI.mkdir(exist_ok=True)
    stato = json.loads(STATO.read_text(encoding="utf-8")) if STATO.exists() else {}
    righe_ist = list(csv.reader(io.StringIO(get(ISTAT_COMUNI).content.decode("cp1252")), delimiter=";"))
    h = [x.replace("\n", " ").lower() for x in righe_ist[0]]
    i_ist = next(i for i, x in enumerate(h) if "formato alfanumerico" in x)
    i_bel = next(i for i, x in enumerate(h) if "catastale" in x)
    istat = {r[i_bel]: r[i_ist] for r in righe_ist[1:] if len(r) > i_bel}

    per_anno: dict[str, list[tuple[str, str]]] = {}
    for ds, gestione in DATASET.items():
        pagina = get(f"{BASE}leaf?area=Scuole&datasetId={ds}").text
        for f in sorted(set(re.findall(r'([A-Z]+(\d{4})(\d{2})\d{8}\.csv)', pagina))):
            nome, a1, a2 = f
            per_anno.setdefault(f"{a1}-{a2}", []).append((nome, gestione))
    cambiati = 0
    for anno, files in sorted(per_anno.items()):
        firma = sorted(n for n, _ in files)
        out = DATI / anno / "scuole.csv"
        if out.exists() and stato.get(anno) == firma:
            continue
        righe = []
        for nome, gestione in files:
            testo = get(BASE + "leaf/" + nome).content.decode("utf-8-sig", errors="replace")
            for r in csv.DictReader(io.StringIO(testo)):
                x = {k: pulisci(r.get(v, "")) for k, v in CAMPI.items()}
                righe.append([anno, gestione, x["codice_scuola"], x["denominazione"], x["codice_istituto_riferimento"],
                              x["denominazione_istituto_riferimento"], x["grado"], x["caratteristica"],
                              x["sede_direttivo"], x["indirizzo"], x["cap"], x["codice_catastale"],
                              istat.get(x["codice_catastale"], ""), x["comune"].title(), x["provincia"].title(),
                              x["regione"].title(), x["email"].lower(), x["pec"].lower(), x["sito_web"]])
            time.sleep(1)
        righe.sort(key=lambda r: (r[12], r[2]))
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(COLONNE)
            w.writerows(righe)
        stato[anno] = firma
        cambiati += 1
        print(f"{anno}: {len(righe)} scuole da {len(files)} file")
    # riepilogo per comune, anno e grado
    conta = Counter()
    for p in sorted(DATI.glob("*/scuole.csv")):
        for r in csv.DictReader(p.open(encoding="utf-8")):
            conta[(r["codice_istat"], r["codice_catastale"], r["comune"], r["anno_scolastico"], r["gestione"], r["grado"])] += 1
    with (DATI / "riepilogo_comuni.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["codice_istat", "codice_catastale", "comune", "anno_scolastico", "gestione", "grado", "numero_scuole"])
        w.writerows(sorted([*k, v] for k, v in conta.items()))
    STATO.write_text(json.dumps(stato, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"anni aggiornati: {cambiati}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
