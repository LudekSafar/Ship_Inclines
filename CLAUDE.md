# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

"Lodní Logger" (Ship Logger) — a system for capturing ship incline data from mobile phone sensors, streaming it to Google Drive via Google Apps Script, and analyzing it offline in Jupyter notebooks.

## Components

| Component | Location | Tech |
|-----------|----------|------|
| Logger PWA | `index.html`, `script.js` | Vanilla HTML/CSS/JS |
| Backend | `backend/Kód.js` | Google Apps Script |
| Analysis notebook | `analysis/notebooks/shipinclines.ipynb` | Python / Jupyter |
| Report generator | `analysis/generate_report.py` | Python / python-docx |
| Specification | `docs/specification.md` | Markdown — update on structural changes |

---

## Logger PWA (`index.html`, `script.js`)

**No build system** — open `index.html` directly or serve as static files. Sensor APIs only work on real mobile hardware (or HTTPS).

**Data flow:**
- `DeviceMotionEvent` → ax, ay, az, G-force; `DeviceOrientationEvent` → beta, gamma
- 100ms tick: appends CSV line to `rawBuffer`; per-minute stats to `maxBuffer`
- Every 60s: POSTs `{ rawCsv, maxCsv, maxFilename }` to `SCRIPT_URL` (`script.js:2`) with `mode: 'no-cors'`

**Key behaviours:**
- iOS 13+: `askPerm()` gates `DeviceMotionEvent` permission behind a user gesture
- `navigator.wakeLock` prevents screen sleep during measurement
- UI strings and comments are in Czech — keep them that way

---

## Backend (`backend/Kód.js`)

Google Apps Script deployed as a web app. Managed with [clasp](https://github.com/google/clasp).

```bash
npm install -g @google/clasp
cd backend
clasp login
clasp pull          # sync from Google → local
clasp push          # sync local → Google (redeploy)
```

**`FOLDER_ID`** at the top of `Kód.js` points to the Google Drive folder where CSV files are stored — do not commit changes to this value.

**Functions:**
- `doPost(e)` — receives the PWA payload, calls `saveToDrive()` for raw and max CSV
- `saveToDrive(fileName, content)` — appends to existing file or creates new with header
- `doGet(e)` — returns version string (checked by PWA on load); update when deploying
- `checkHealth()` — run on a time trigger; emails the owner if no new data for >15 min

After editing `Kód.js`, run `clasp push` then create a new deployment in the Apps Script editor. Update `SCRIPT_URL` in `script.js` if the deployment URL changes.

---

## Analysis

### Setup
```bash
cd analysis
pip install -r requirements.txt
jupyter notebook        # run notebooks
python3 generate_report.py   # generate reports/report.docx
```

`analysis/data/` is git-ignored — place CSV exports from Google Drive in `analysis/data/raw/`.

### Notebook `notebooks/shipinclines.ipynb`

Set `START_TIME` / `END_TIME` in Cell 1 to select the analysis window.

| Cell | Purpose |
|------|---------|
| 1 | Load `Lod_Log_*.csv` from `data/raw/`, filter by time window → `data_frames` |
| 2 | Concat + sort → `final_df` |
| 3 | Identify extreme events (`LIMIT` °) → `extremy` |
| 4 | Remove extreme event periods from `final_df` |
| 5 | Original timeline chart (every raw point — slow on large datasets) |
| 6 | Resampled timeline chart with min/max envelope (`RESAMPLE_INTERVAL`) |
| 7 | Gamma incline distribution (histogram + binned bar, 0.5° steps) |
| 8 | Beta incline distribution (histogram + binned bar, 0.5° steps) |

### Report generator `generate_report.py`

Reads all CSVs, computes statistics, and writes `reports/report.docx` in Czech. Handles its own data loading independently of the notebook — run it directly, no kernel state needed.
