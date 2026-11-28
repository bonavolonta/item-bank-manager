# Specifica del Database JSON (`schema_version: "1.0.0"`)

Questo documento descrive la struttura del file `.json` portabile gestito da **Item Bank Manager** (`index.html`) e generato dallo script [`tools/build_database.py`](../tools/build_database.py), in conformità con [`schema/item-bank.schema.json`](../schema/item-bank.schema.json).

## 1. Struttura generale

Un database è un oggetto JSON con 5 campi obbligatori alla radice:

- `schema_version`: stringa semver fissa `"1.0.0"`.
- `database_name`: nome leggibile della banca dati.
- `updated_at`: timestamp ISO-8601 dell'ultimo aggiornamento.
- `batteries`: elenco delle somministrazioni/batterie censite nel database.
- `questions`: elenco di tutte le domande presenti nel repository.

### Oggetto `batteries[]`

| Campo | Tipo | Descrizione |
| :--- | :--- | :--- |
| `battery_id` | `string` | Identificativo univoco della batteria (es. `"2025-12-15_itinere"`). |
| `name` | `string` | Titolo descrittivo della somministrazione. |
| `date` | `string` | Data nel formato `YYYY-MM-DD`. |
| `n_students` | `integer >= 1` | Numero di studenti analizzati. |
| `n_items` | `integer >= 1` | Numero di quesiti somministrati nella batteria. |
| `profile` | `enum` | Profilo soglie: `"dossier_6_2"`, `"corsini_scheda_5"` o `"custom"`. |

### Oggetto `questions[]`

| Campo | Tipo | Descrizione |
| :--- | :--- | :--- |
| `id` | `string` | ID univoco (`REPO_001` per import CLI; `USR_<ts>_<rand>` per creazione in browser). |
| `stem` | `string` | Testo della domanda. |
| `options` | `object` | Dizionario con chiavi `"A".."Z"` (2–26 opzioni non vuote). |
| `answer` | `string` | Lettera della risposta corretta (deve esistere in `options`). |
| `topic` | `string` | Argomento o nucleo tematico (può essere `""`). |
| `notes` | `string` | Note editoriali o docimologiche (può essere `""`). |
| `tags` | `string[]` | Elenco di etichette opzionali. |
| `usage_history` | `array` | Elenco di `{ "battery_id": "...", "question_order": "Q01" }`. |
| `ctt_status` | `enum` | `"untested"` (mai analizzata), `"valid"` (analisi valida), `"stale_after_edit"` (modificata dopo l'analisi). |
| `item_analysis` | `array` | Elenco di record CTT per batteria (vedi sotto). |

### Oggetto `item_analysis[]`

Ogni elemento corrisponde a una somministrazione (`battery_id`) ed espone:
- `n`, `correct`, `explicit_omissions` (interi)
- `P` (`[0, 1]`), `difficulty_1_minus_P` (`[0, 1]`), `DP_4pq` (`[0, 1]`)
- `D`, `r_pb_total`, `r_pb_corrected` (`[-1, 1]` oppure `null` quando la varianza è nulla)
- `distractors`: mappa per lettera `{ "A": { "count", "proportion", "p_upper", "p_lower", "is_key" }, ... }` con proporzioni in `[0, 1]` (`p_upper` e `p_lower` possono essere `null`).

## 2. Come generare il database con `tools/build_database.py`

### Caso A — Solo file Aiken (senza item analysis)
```bash
python3 tools/build_database.py \
  --aiken percorso/domande.txt \
  --database-name "Il mio corso" \
  --output mio_database.json
```

### Caso B — File Aiken + analisi `docimologia.py` (abbinamento posizionale o con `--mapping`)
Se il file Aiken contiene più domande di quelle somministrate nella prova (es. repository da 115 quesiti vs prova da 31), passare un file `--mapping` JSON che associ ciascun `item_id` dell'analisi all'indice 1-based nel file Aiken (oppure al testo esatto dello stem):

```json
{
  "Q01": 10,
  "Q02": 85
}
```

Comando:
```bash
python3 tools/build_database.py \
  --aiken percorso/repository_domande.txt \
  --analysis percorso/risultato_docimologia.json \
  --battery-id "2025-12-15_itinere" \
  --battery-name "Prova in itinere 15/12/2025" \
  --date "2025-12-15" \
  --mapping percorso/mapping.json \
  --database-name "Il mio corso" \
  --output mio_database.json
```

### Caso C — Aggiungere una nuova somministrazione a un database esistente
```bash
python3 tools/build_database.py \
  --merge mio_database.json \
  --aiken percorso/nuova_batteria.txt \
  --analysis percorso/nuova_analisi.json \
  --battery-id "2026-06-10_appello" \
  --battery-name "Appello 10/06/2026" \
  --date "2026-06-10" \
  --output mio_database_aggiornato.json
```
