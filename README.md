# scuole-portale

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

Studenti universitari dal portale Ustat del Ministero dell'Università e della Ricerca (licenza pubblico dominio).

| File | Contenuto |
|---|---|
| `dati/universita/iscritti/*.csv` | I file del dataset "Iscritti" così come pubblicati, in UTF-8 con virgola (`.csv.gz` oltre 20 MB): iscritti per anno, ateneo, gruppo e classe di corso, tipo di corso, anno di nascita, **comune di residenza** (dal 2010/11), corso di studi con **comune sede** (dal 2010/11), provenienza (residenza e scuola superiore) per sede del corso, studenti internazionali per paese e ateneo, fuori corso |
| `dati/universita/<dataset>/*.csv` | Gli altri dataset del portale: immatricolati, laureati, iscritti AFAM (conservatori, accademie), tasse e contributi degli atenei, **collegi universitari** e **diritto allo studio regionale** (posti alloggio, borse) per anno |
| `dati/universita/iscritti_comuni_sede.csv` | Per anno accademico e comune sede dei corsi: iscritti totali, **iscritti in presenza** (senza le università telematiche, che hanno la sede legale in un comune ma studenti a distanza in tutta Italia), iscritti alle telematiche, donne, numero di corsi, atenei presenti |
| `dati/universita/stato.json` | File elaborati con righe, colonne e fonte |

Per chi investe in affitti a studenti conta `iscritti_in_presenza`: per esempio nel 2025/26 Roma ha 364.000 iscritti, di cui 213.000 in presenza; Napoli 212.000, di cui 107.000 in presenza.

Aggiornamento: il workflow `universita.yml` gira ogni mese il giorno 16. Il portale non risponde ai collegamenti dall'estero (server di GitHub compresi): se non è raggiungibile direttamente, il workflow prova i proxy pubblici italiani (elenchi [proxifly/free-proxy-list](https://github.com/proxifly/free-proxy-list) e ProxyScrape) e usa il primo che funziona. Il collegamento resta HTTPS con verifica del certificato, quindi il proxy non può leggere né alterare i dati. Se nessun proxy funziona, i CSV si scaricano dall'Italia da https://dati-ustat.mur.gov.it (Università → Studenti → Iscritti) e si elaborano con `python universita.py --da-cartella CARTELLA`. I dati escono una volta l'anno.
