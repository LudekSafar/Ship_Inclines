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

**Current version:** `Lodní Logger v3.8` (shown in `index.html:82`).

**Key constants in `script.js`:**
- `SCRIPT_URL` (`script.js:2`) — Google Apps Script deployment URL; update when redeploying backend
- `UPLOAD_INTERVAL_MS` (`script.js:5`) — upload cadence, currently 60000 ms

**Data flow:**
- `DeviceMotionEvent` → `ax`, `ay`, `az` (m/s²), `TotalG = √(x²+y²+z²) / 9.81`
- `DeviceOrientationEvent` → `beta` (fore–aft °), `gamma` (port–starboard °)
- 100 ms tick (`measureInterval`): appends a raw CSV line to `rawBuffer`; tracks per-minute stats in `minuteStats`
- After 600 ticks (60 s): calls `saveMinuteStats()` → appends a line to `maxBuffer`, then resets stats
- Every 60 s (`uploadInterval`): calls `tryUploadData()` — POSTs `{ rawCsv, maxCsv, maxFilename }` to `SCRIPT_URL` with `mode: 'no-cors'`

**Upload detail:** `no-cors` means the PWA cannot read the response body; it assumes success if the `fetch` promise resolves. On success, `rawBuffer` and `maxBuffer` are sliced (not cleared) to avoid losing data written during the in-flight request.

**Key behaviours:**
- iOS 13+: `askPerm()` gates `DeviceMotionEvent` permission behind a user gesture before showing the START button
- `navigator.wakeLock` acquired on `start()`; re-acquired on `visibilitychange` while logging is active
- `sessionMaxFilename` is set once per session at `start()` time: `Lod_Log_Max_<YYYY_MM_DD_HHMM>.csv`
- On `stop()`: flushes remaining `minuteTicks > 10` to `maxBuffer` then triggers a final `tryUploadData()`
- UI strings and comments are in Czech — keep them that way

---

## Backend (`backend/Kód.js`)

Google Apps Script deployed as a web app. Managed with [clasp](https://github.com/google/clasp).

**Current version:** `Backend v3.7 (Min/Max Columns)` (returned by `doGet()`).

**Configuration:** `FOLDER_ID` (`Kód.js:2`) — Google Drive folder ID for CSV storage. **Do not commit changes to this value.**

**`appsscript.json`:** timezone `Europe/Prague`, runtime V8, access `ANYONE_ANONYMOUS`, executes as `USER_DEPLOYING`.

```bash
npm install -g @google/clasp
cd backend
clasp login
clasp pull          # sync from Google → local
clasp push          # sync local → Google (redeploy)
```

**Functions:**

| Function | Trigger | Description |
|----------|---------|-------------|
| `doPost(e)` | HTTP POST from PWA | Parses JSON body, routes `rawCsv` → hourly file, `maxCsv` → session file via `saveToDrive()` |
| `saveToDrive(fileName, content)` | called by `doPost` | Appends to existing Drive file (reads full content + writes back) or creates new file with appropriate CSV header |
| `doGet(e)` | HTTP GET (version check) | Returns plain-text version string; PWA displays it on load |
| `checkHealth()` | Time-based trigger (manual setup) | Emails owner if no `Lod_Log*` file updated for >15 min; uses `PropertiesService` to send at most one alert per outage |

**File naming by `doPost`:**
- Raw file: `Lod_Log_<YYYY-MM-DD>_H<HH>.csv` (one per hour, timezone `Europe/Prague`)
- Max file: whatever `maxFilename` the PWA sends (`Lod_Log_Max_<YYYY_MM_DD_HHMM>.csv`)

**Deployment workflow:**
1. Edit `Kód.js` locally
2. `clasp push`
3. In Apps Script editor: Deploy → New deployment
4. If the URL changes, update `SCRIPT_URL` in `script.js:2`
5. Update the version string in `doGet()` to match the new state

**Note:** `backend/.clasp.json` is git-ignored (contains the script ID).

---

## Data Formats

All CSV files use **semicolons (`;`) as delimiter** and **`.` as decimal separator**.

### Raw log — `Lod_Log_<YYYY-MM-DD>_H<HH>.csv`

One row per 100 ms. Header written by `saveToDrive()` on first file creation.

| Column | Description |
|--------|-------------|
| `Cas_ms` | Local device time `YYYY-MM-DD HH:MM:SS.mmm` |
| `AccX` | Acceleration X incl. gravity (m/s²) |
| `AccY` | Acceleration Y incl. gravity (m/s²) |
| `AccZ` | Acceleration Z incl. gravity (m/s²) |
| `TotalG` | Total G-force = √(x²+y²+z²) / 9.81 |
| `Beta` | Fore–aft tilt ° (negative = bow down) |
| `Gamma` | Port–starboard tilt ° (positive = starboard up) |

### Per-minute max stats — `Lod_Log_Max_<YYYY_MM_DD_HHMM>.csv`

One row per minute. Header written on first file creation.

| Column | Description |
|--------|-------------|
| `Cas_ms` | End-of-minute timestamp |
| `Max_TotalG` | Peak G-force in the minute |
| `Min_Beta` | Minimum beta in the minute |
| `Max_Beta` | Maximum beta in the minute |
| `Min_Gamma` | Minimum gamma in the minute |
| `Max_Gamma` | Maximum gamma in the minute |

---

## Analysis

### Setup
```bash
cd analysis
pip install -r requirements.txt
jupyter notebook            # run notebooks
python3 generate_report.py  # generate reports/report.docx
```

`analysis/data/` is git-ignored — place CSV exports from Google Drive in `analysis/data/raw/`.

### Notebook `analysis/notebooks/shipinclines.ipynb`

Set `START_TIME` / `END_TIME` in Cell 1 to select the analysis window. `LIMIT` in Cell 3 controls the extreme-event threshold (currently 5°). Cells must be run in order; each cell depends on the state of the previous.

| Cell | Key variable(s) | Purpose |
|------|-----------------|---------|
| 1 | `data_frames`, `START_TIME`, `END_TIME` | Load `Lod_Log_*.csv` (excluding Max files) from `data/raw/`, skip files outside the time window |
| 2 | `final_df` | Concat + sort all frames; trim to exact `[START_TIME, END_TIME]` window |
| 3 | `extremy`, `LIMIT` | Identify contiguous extreme-tilt events (\|Beta\| or \|Gamma\| > `LIMIT`°), grouped by 1 s gap |
| 4 | `final_df` | Remove full time spans of extreme events from dataset |
| 5 | — | Raw timeline chart: Gamma, Beta, TotalG — all points (slow on large data) |
| 6 | `RESAMPLE_INTERVAL` | Resampled timeline: mean line + min/max shaded envelope; default `'15min'` |
| 7 | — | Gamma distribution: histogram (0.1° bins) + binned bar chart (0.5° steps) |
| 8 | — | Beta distribution: histogram (0.1° bins) + binned bar chart (0.5° steps) |

### Report generator `analysis/generate_report.py`

Standalone script — loads all raw CSVs independently of the notebook, computes statistics, writes `analysis/reports/report.docx` in Czech. Run directly, no kernel state needed.

**Key configuration at the top of the file:**
- `FOLDER` — path to `analysis/data/raw/`
- `LIMIT_DEG = 50` — extreme event threshold (much more permissive than notebook default of 5°)
- `OUT_PATH` — `analysis/reports/report.docx`

**One-time data cleanup line** (`generate_report.py:41`): a known sensor-spike at `2026-02-14 18:10:51–52` is hard-filtered out before processing. If new data spans different dates, this line may need updating or removal.

**Sections generated:** Úvod, Metodika měření, Základní statistiky (Gamma / Beta / TotalG), Distribuce bočního náklonu, Extrémní události, Denní přehled, Závěr.

**Phase shift auto-detection:** `generate_report.py` scans `daily_gamma['mean']` for a day-over-day jump > 0.3°. If found, the Gamma section notes the date and the before/after means. This detects phone repositioning events automatically.

---

## Version Tracking

| Artefact | Current version | Where stored |
|----------|----------------|--------------|
| Logger PWA | v3.8 | `index.html:82` (h2 heading) |
| Backend | v3.7 | `Kód.js` → `doGet()` return string |

Keep these in sync with the deployed state. When making breaking changes to the data format or upload protocol, bump both versions and update `doGet()`.

---

## Git-ignored Items

| Path | Reason |
|------|--------|
| `analysis/data/` | Raw CSV data (large, user-specific) |
| `backend/.clasp.json` | Contains sensitive script deployment ID |
| `backend/node_modules/` | npm dependencies |
| `.venv/` | Python virtual environment |
| `.ipynb_checkpoints/` | Jupyter auto-saves |
| `__pycache__/`, `*.pyc` | Python bytecode |
| `.DS_Store` | macOS metadata |
