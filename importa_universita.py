"""Copia i CSV del portale open data del Ministero dell'Università e della Ricerca (USTAT), caricati in
importa/universita/, in dati/universita/ con codifica UTF-8 e nome normalizzato. Un file con lo stesso
nome sostituisce la versione precedente (le serie storiche della fonte sono complete a ogni rilascio).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

IN = Path("importa/universita")
OUT = Path("dati/universita")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for p in sorted(IN.glob("*.csv")):
        b = p.read_bytes()
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                t = b.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        nome = re.sub(r"[^a-z0-9]+", "_", p.stem.lower()).strip("_") + ".csv"
        (OUT / nome).write_text(t.replace("\r\n", "\n"), encoding="utf-8")
        p.unlink()
        print(f"{p.name} -> {OUT / nome} ({t.count(chr(10))} righe)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
