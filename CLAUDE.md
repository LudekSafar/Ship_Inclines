# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

"Lodní Logger" (Ship Logger) — a single-page PWA for capturing ship incline data from mobile phone sensors and uploading it to Google Sheets via a Google Apps Script backend.

**No build system.** The app is pure vanilla HTML/CSS/JS. Open `index.html` directly in a browser or serve as static files. Sensor APIs only work on actual mobile hardware (or HTTPS) — testing incline/accelerometer features requires a real device.

## Architecture

Two files contain all application logic:

- [index.html](index.html) — all UI, styles, and layout inline
- [script.js](script.js) — all JS (~200 lines): sensor reading, buffering, upload, UI state

**Backend** is a deployed Google Apps Script (external, not in this repo). The URL is hardcoded in `script.js` at line 2 (`SCRIPT_URL`). It receives POST requests and writes to Google Sheets.

## Data Flow

**Sensor loop (100ms interval):**
- `DeviceMotionEvent` → ax, ay, az, G-force
- `DeviceOrientationEvent` → beta (X tilt), gamma (Y tilt)
- Each tick appends a CSV line to `rawBuffer`; per-minute max/min stats go to `maxBuffer`

**Upload loop (every 60s and on stop):**
- POSTs `{ rawCsv, maxCsv, maxFilename }` JSON to `SCRIPT_URL`
- Uses `mode: 'no-cors'` — no response body is readable; success is assumed on promise resolution
- If offline, skips upload and shows a Czech status message; retries next interval

## Key Behaviours to Know

- iOS 13+ requires a user gesture to grant `DeviceMotionEvent` permission — `askPerm()` handles this gate; the Start button only appears after permission is granted
- `navigator.wakeLock` is acquired on start and released on stop to prevent screen sleep during measurement
- The app UI and comments are in Czech; keep UI-facing strings in Czech

## Analysis Subproject

`analysis/` contains offline data analysis. Raw Google Sheets exports (xlsx/csv) go in `analysis/data/raw/`. Notebooks live in `analysis/notebooks/`, produced reports in `analysis/reports/`.

```bash
cd analysis && pip install -r requirements.txt && jupyter notebook
```

`analysis/data/processed/` is git-ignored. When the project structure or code changes significantly, update [docs/specification.md](docs/specification.md) — it is the living specification for the whole system.

## Deployment

Static file hosting (e.g. GitHub Pages). The Google Apps Script backend is deployed separately — update `SCRIPT_URL` in [script.js:2](script.js#L2) when redeploying the backend.
