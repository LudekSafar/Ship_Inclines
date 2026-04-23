# Ship Inclines — Project Specification

## Overview

A system for measuring and analyzing ship incline data during sailing. A mobile phone runs the logger web app, captures accelerometer and orientation data from onboard sensors, and streams it to Google Drive via Google Apps Script. Collected data is analyzed offline in Jupyter notebooks and summarized in generated Word reports.

---

## System Architecture

```
[Mobile Phone]
  └─ index.html + script.js (PWA)
       │  DeviceMotionEvent (ax, ay, az, G)
       │  DeviceOrientationEvent (beta, gamma)
       │  POST { rawCsv, maxCsv, maxFilename } every 60s
       ▼
[Google Apps Script — backend/Kód.js]
       │  saveToDrive(): append or create CSV in Google Drive
       ▼
[Google Drive — FOLDER_ID]
       │  Lod_Log_<date>_H<hour>.csv     (raw, 100ms)
       │  Lod_Log_Max_<timestamp>.csv    (per-minute stats)
       │
       │  manual download
       ▼
[analysis/data/raw/]
       │
       ├─ notebooks/shipinclines.ipynb   (interactive analysis)
       └─ generate_report.py             (automated Word report)
                ▼
         [analysis/reports/report.docx]
```

The PWA and backend are decoupled via a single constant: `SCRIPT_URL` in `script.js:2`.

---

## Data Formats

All CSV files use **semicolon (`;`) as delimiter**. Headers are written by the Apps Script on file creation.

### Raw log — `Lod_Log_<YYYY-MM-DD>_H<HH>.csv`

Recorded every **100 ms**. One file per hour.

| Column | Type | Description |
|--------|------|-------------|
| `Cas_ms` | `YYYY-MM-DD HH:MM:SS.mmm` | Local device time |
| `AccX` | float (m/s²) | Acceleration X incl. gravity |
| `AccY` | float (m/s²) | Acceleration Y incl. gravity |
| `AccZ` | float (m/s²) | Acceleration Z incl. gravity |
| `TotalG` | float (G) | Total G-force = √(x²+y²+z²) / 9.81 |
| `Beta` | float (°) | Fore–aft tilt (negative = bow down) |
| `Gamma` | float (°) | Port–starboard tilt (positive = starboard up) |

### Per-minute max stats — `Lod_Log_Max_<YYYY_MM_DD_HHMM>.csv`

One row per minute. One file per session.

| Column | Type | Description |
|--------|------|-------------|
| `Cas_ms` | `YYYY-MM-DD HH:MM:SS.mmm` | End of the minute window |
| `Max_TotalG` | float (G) | Peak G-force in the minute |
| `Min_Beta` | float (°) | Minimum beta in the minute |
| `Max_Beta` | float (°) | Maximum beta in the minute |
| `Min_Gamma` | float (°) | Minimum gamma in the minute |
| `Max_Gamma` | float (°) | Maximum gamma in the minute |

---

## Project Structure

```
Ship_inclines/
  index.html                  # Logger PWA — all UI and styles
  script.js                   # Logger PWA — sensor reading, buffering, upload
  backend/
    Kód.js                    # Google Apps Script — receives data, writes to Drive
    appsscript.json           # Apps Script project manifest
    .clasp.json               # clasp link to script deployment (git-ignored)
  analysis/
    data/
      raw/                    # CSV exports from Google Drive (git-ignored)
      processed/              # Cleaned data (git-ignored)
    notebooks/
      shipinclines.ipynb      # Main analysis notebook
    reports/
      report.docx             # Generated Word report (output)
    generate_report.py        # Standalone report generator script
    requirements.txt          # Python dependencies
    .gitignore
  docs/
    specification.md          # This file
```

---

## Backend — Google Apps Script (`backend/Kód.js`)

**Current version:** v3.7 (reported by `doGet()`, checked by PWA on load)

**Configuration:** `FOLDER_ID` at the top of `Kód.js` — Google Drive folder ID where CSV files are stored.

| Function | Trigger | Description |
|----------|---------|-------------|
| `doPost(e)` | HTTP POST from PWA | Parses JSON payload, routes to `saveToDrive()` for raw and max CSV |
| `saveToDrive(fileName, content)` | called by doPost | Appends to existing file or creates new file with appropriate header |
| `doGet(e)` | HTTP GET from PWA | Returns version string — update when redeploying |
| `checkHealth()` | Time-based trigger (manual setup) | Emails owner if no new Drive file for >15 min; uses `PropertiesService` to suppress repeat alerts |

**Deployment workflow:**
1. Edit `Kód.js` locally
2. `clasp push` to sync to Google
3. In Apps Script editor: Deploy → New deployment
4. If URL changes, update `SCRIPT_URL` in `script.js:2`

---

## Analysis Subproject

### Setup
```bash
cd analysis
pip install -r requirements.txt
jupyter notebook
```

### Notebook `notebooks/shipinclines.ipynb`

The analysis window is controlled by `START_TIME` / `END_TIME` in Cell 1, and the extreme events threshold by `LIMIT` in Cell 3.

| Cell | Variable | Purpose |
|------|----------|---------|
| 1 | `data_frames` | Load `Lod_Log_*.csv` (excluding Max files), filter to time window |
| 2 | `final_df` | Concat, sort, trim to exact time window |
| 3 | `extremy` | Identify periods where \|Beta\| or \|Gamma\| > `LIMIT`° |
| 4 | `final_df` | Remove full time spans of extreme events from dataset |
| 5 | — | Original timeline chart (raw points — slow on large data) |
| 6 | — | Resampled timeline chart: mean line + min/max shaded envelope, configurable `RESAMPLE_INTERVAL` |
| 7 | — | Gamma distribution: histogram + binned bar chart (0.5° steps) |
| 8 | — | Beta distribution: histogram + binned bar chart (0.5° steps) |

### Report generator `generate_report.py`

Standalone script — loads all CSVs, computes statistics, writes `reports/report.docx` in Czech.

```bash
cd analysis
python3 generate_report.py
```

Sections generated: Úvod, Metodika, Základní statistiky (Gamma / Beta / TotalG), Distribuce bočního náklonu, Extrémní události, Denní přehled, Závěr.

---

## Iteration History

### v1 — 2026-04-23
- Initial project structure established
- Logger frontend (`index.html`, `script.js`) captures sensor data and uploads to Google Apps Script / Google Sheets
- `analysis/` subproject created with `data/raw/`, `data/processed/`, `notebooks/`, `reports/`
- `docs/` folder created with this specification
- First data file `Lod_Log_2025-12-03_H09.xlsx` placed in `analysis/data/raw/`

### v2 — 2026-04-23
- Notebook `shipinclines.ipynb` migrated from Google Colab to local Jupyter
- Removed `google.colab.drive` dependency; data path resolves to `../data/raw/` relative to notebook
- CSV-only loading (xlsx dropped); `openpyxl` removed from requirements
- Added `seaborn` to `requirements.txt`

### v3 — 2026-04-23
- Backend (`backend/Kód.js`) added to repository via clasp; `.clasp.json` git-ignored
- Notebook extended: extreme event identification and removal cells (3, 4), resampled timeline chart (6)
- `generate_report.py` added — generates `reports/report.docx` in Czech from raw CSVs
- `python-docx` added to `requirements.txt`
- Data format corrected: actual CSV column names are `Cas_ms`, `AccX`, `AccY`, `AccZ`, `TotalG`, `Beta`, `Gamma`
- Max CSV columns corrected: `Cas_ms`, `Max_TotalG`, `Min_Beta`, `Max_Beta`, `Min_Gamma`, `Max_Gamma`
- Architecture diagram updated to reflect Google Drive (not Sheets) as storage target
