# Ship Inclines — Project Specification

## Overview

A system for measuring and analyzing ship incline data during sailing. A mobile phone runs the logger web app, captures accelerometer and orientation data from onboard sensors, and streams it to Google Sheets. Collected data is later analyzed offline in Jupyter notebooks.

---

## System Architecture

```
[Mobile Phone]
  └─ index.html + script.js (PWA)
       │  DeviceMotionEvent (ax, ay, az, G)
       │  DeviceOrientationEvent (beta, gamma)
       │  POST /rawCsv + /maxCsv every 60s
       ▼
[Google Apps Script] ──► [Google Sheets]
       │
       │  manual export (xlsx / csv)
       ▼
[analysis/data/raw/]
       │
       │  Jupyter notebooks
       ▼
[analysis/reports/]
```

The frontend and backend (Google Apps Script) are decoupled — `SCRIPT_URL` in `script.js` is the only coupling point.

---

## Data Formats

All CSV files use **semicolon (`;`) as delimiter**.

### Raw log — `Lod_Log_<date>_H<hour>.xlsx` / `.csv`

Recorded every **100 ms**.

| Column | Type | Description |
|--------|------|-------------|
| timestamp | `YYYY-MM-DD HH:MM:SS.mmm` | Local device time |
| ax | float (m/s²) | Acceleration X incl. gravity |
| ay | float (m/s²) | Acceleration Y incl. gravity |
| az | float (m/s²) | Acceleration Z incl. gravity |
| g | float (G) | Total G-force = √(ax²+ay²+az²) / 9.81 |
| beta | float (°) | X-axis tilt (fore–aft incline) |
| gamma | float (°) | Y-axis tilt (port–starboard incline) |

### Per-minute max stats — `Lod_Log_Max_<YYYY_MM_DD_HHMM>.csv`

One row per minute.

| Column | Type | Description |
|--------|------|-------------|
| timestamp | `YYYY-MM-DD HH:MM:SS.mmm` | End of the minute window |
| maxG | float (G) | Peak G-force in the minute |
| minBeta | float (°) | Minimum beta in the minute |
| maxBeta | float (°) | Maximum beta in the minute |
| minGamma | float (°) | Minimum gamma in the minute |
| maxGamma | float (°) | Maximum gamma in the minute |

---

## Project Structure

```
Ship_inclines/
  index.html              # Logger PWA — all UI and styles
  script.js               # Logger PWA — all sensor/upload logic
  docs/
    specification.md      # This file
  analysis/
    data/
      raw/                # Original exports from Google Sheets (xlsx, csv)
      processed/          # Cleaned/transformed data (git-ignored)
    notebooks/            # Jupyter notebooks (.ipynb)
    reports/              # Produced output documents
    requirements.txt      # Python dependencies
    .gitignore
```

---

## Analysis Subproject Setup

```bash
cd analysis
pip install -r requirements.txt
jupyter notebook
```

Place raw data exports (xlsx or csv from Google Sheets) into `analysis/data/raw/` before running notebooks.

### Column names in Google Sheets exports

The notebook expects these column names (as exported by Google Sheets):

| Column | Description |
|--------|-------------|
| `Cas` | Timestamp (first column — renamed automatically if different) |
| `TotalG` | G-force |
| `Beta` | Fore–aft tilt |
| `Gamma` | Port–starboard tilt |

### Notebook: `notebooks/shipinclines.ipynb`

| Cell | Purpose |
|------|---------|
| 1 | Load all `Lod_Log_*.csv` and `Lod_Log_*.xlsx` from `data/raw/`, filter by `START_TIME` / `END_TIME` |
| 2 | Concat, sort, final time clip → `final_df` |
| 3 | Remove anomaly time ranges |
| 4 | Timeline plots: Gamma, Beta, TotalG |
| 5 | Gamma incline distribution (histogram + binned bar, 0.5° steps) |
| 6 | Beta incline distribution (histogram + binned bar, 0.5° steps) |

To run a different time window, change `START_TIME` and `END_TIME` in Cell 1.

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
- Removed `google.colab.drive` dependency; data path now resolves to `../data/raw/` relative to the notebook
- Added xlsx support alongside csv in the file loader (uses `pd.read_excel` for `.xlsx` files)
- Added `seaborn` to `requirements.txt`
- Documented column names and notebook cell structure in this specification
