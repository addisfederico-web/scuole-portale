# scuole-portale-immobiliare

Anagrafe delle scuole italiane statali e paritarie (Ministero dell'Istruzione e del Merito, Portale Unico dei Dati della Scuola), per anno scolastico, con il codice Istat del comune.

## File

| File | Contenuto |
|---|---|
| `dati/<AAAA-AA>/scuole.csv` | Tutte le scuole dell'anno scolastico: codice meccanografico, denominazione, istituto di riferimento, grado (infanzia, primaria, secondaria di I e II grado...), gestione (statale/paritaria), indirizzo, CAP, comune (codice catastale e Istat), email, PEC, sito |
| `dati/riepilogo_comuni.csv` | Numero di scuole per comune, anno scolastico, gestione e grado |
| `dati/stato.json` | File del Ministero elaborati per ogni anno |

Comprende le scuole delle province autonome di Trento e Bolzano e della Valle d'Aosta (dataset separati del Ministero). Le coordinate non sono fornite dal Ministero: si ottengono dall'indirizzo.

## Aggiornamento

Il workflow gira ogni mese il giorno 15 e scarica solo gli anni scolastici nuovi o ripubblicati. Fonte: Ministero dell'Istruzione e del Merito, licenza IODL 2.0.

## Università

| File | Contenuto |
|---|---|
| `dati/universita/*.csv` | Iscritti per ateneo (serie dal 2000/01), iscritti per provenienza (stessa regione / fuori regione), iscritti internazionali, tabella degli atenei: utili a misurare la domanda di affitti per studenti |

Fonte: Ministero dell'Università e della Ricerca, portale open data USTAT (dati-ustat.mur.gov.it). Il portale non risponde ai server di GitHub: i CSV si scaricano una volta all'anno e si caricano nella cartella `importa/universita/`; il workflow `universita.yml` li copia in `dati/universita/`.
