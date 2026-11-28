# Item Bank Manager

[![Live Demo](https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-2ea44f?logo=githubpages&logoColor=white)](https://bonavolonta.github.io/item-bank-manager/)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24631647.svg)](https://doi.org/10.5281/zenodo.24631647)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Applicazione web standalone (`HTML/CSS/JS`) e toolkit Python per la gestione di banche dati di domande a scelta multipla, la consultazione di indici docimologici (CTT item analysis), la composizione di batterie d'esame e l'esportazione in formato **Moodle Aiken (`.txt`)**.

🌐 **Versione Online**: [https://bonavolonta.github.io/item-bank-manager/](https://bonavolonta.github.io/item-bank-manager/)

> **Separazione Codice / Dati & Privacy Client-Side**: questo repository contiene esclusivamente l'applicativo generico, lo schema formale del database (`schema/item-bank.schema.json`), gli strumenti Python e un esempio dimostrativo sintetico (`examples/sample-database.json`). Sia aprendo `index.html` in locale sia collegandosi alla versione online su GitHub Pages, l'applicazione opera **al 100% nel browser del client** (zero server backend, zero tracciamento o invio di file su rete). I database reali dei singoli corsi restano file `.json` privati sul computer locale del docente.

## Funzionalità principali
- Apertura immediata via `file://` (`index.html`) senza server né dipendenze esterne.
- Caricamento e salvataggio di database portabili `.json` conformi allo schema `1.0.0`.
- Consultazione completa per item: testo, alternative, chiave, distrattori per fascia alta/bassa, storico delle batterie e date di utilizzo, indici `P`, `1-P`, `D`, `r_pb_total`, `r_pb_corrected`, `DP_4pq`, omissioni.
- Aggiunta e modifica di quesiti con protezione dell'integrità statistica (`duplicazione` o stato `stale_after_edit`).
- Compositore batteria con metriche medie sui soli item calibrati, preset rapidi e validatore/exporter Moodle Aiken (`.txt` UTF-8 senza BOM).
- Sezione "Guida indicatori" integrata con intervalli min–max, condizioni di non stimabilità e note metodologiche sulle soglie.

## Documentazione & Citazione
- [Specifica del Database JSON e uso di `build_database.py`](docs/DATABASE_SPEC.md)
- **Zenodo DOI**: `10.5281/zenodo.24631647` ([https://doi.org/10.5281/zenodo.24631647](https://doi.org/10.5281/zenodo.24631647))
