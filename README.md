# Item Bank Manager

Applicazione web standalone offline (`HTML/CSS/JS`) e toolkit Python per la gestione di banche dati di domande a scelta multipla, la consultazione di indici docimologici (CTT item analysis), la composizione di batterie d'esame e l'esportazione in formato **Moodle Aiken (`.txt`)**.

> **Separazione Codice / Dati**: questo repository contiene esclusivamente l'applicativo generico, lo schema formale del database (`schema/item-bank.schema.json`), gli strumenti Python e un esempio dimostrativo sintetico (`examples/sample-database.json`). I database reali dei singoli corsi restano file `.json` locali sul computer del docente.

## Funzionalità principali
- Apertura immediata via `file://` (`index.html`) senza server né dipendenze esterne.
- Caricamento e salvataggio di database portabili `.json` conformi allo schema `1.0.0`.
- Consultazione completa per item: testo, alternative, chiave, distrattori per fascia alta/bassa, storico delle batterie e date di utilizzo, indici `P`, `1-P`, `D`, `r_pb_total`, `r_pb_corrected`, `DP_4pq`, omissioni.
- Aggiunta e modifica di quesiti con protezione dell'integrità statistica (`duplicazione` o stato `stale_after_edit`).
- Compositore batteria con metriche medie sui soli item calibrati, preset rapidi e validatore/exporter Moodle Aiken (`.txt` UTF-8 senza BOM).
- Guida integrata agli indicatori docimologici con intervalli min–max e soglie interpretative.

## Documentazione & Citazione
- [Specifica del Database JSON e uso di `build_database.py`](docs/DATABASE_SPEC.md)
- **Zenodo DOI**: `10.5281/zenodo.24631647` ([https://doi.org/10.5281/zenodo.24631647](https://doi.org/10.5281/zenodo.24631647))
