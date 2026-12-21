# PulseWave — Modular Multi-Timeframe Technical Analysis Platform

A **$0/month**, automated personal stock-analysis platform that fetches End-of-Day (EOD) market data via the **Tiingo API**, evaluates a customizable watchlist across **Daily** and **Weekly** timeframes (Monthly in Phase 3), and renders an interactive dark-slate **Confluence Matrix** and **Chart Workbench** powered by **TradingView Lightweight Charts**.

See [platform operations](docs/PLATFORM_OPERATIONS.md) for data freshness, chart indicators, deployment checks and private archive recovery. The [development plan](docs/PLATFORM_PLAN.md) describes the roadmap.

For standalone market research, start with the [Macro Research Master Plan](docs/MACRO_RESEARCH_MASTER_PLAN.md) and its [indicator catalog](docs/macro_research_catalog.json).

## Phase 1 (MVP) Included
- **Tiingo EOD Data Pipeline (`backend/fetch_tiingo.py`, `backend/resample.py`, `backend/run_pipeline.py`)**: Fetches 6 years of adjusted Daily OHLCV data for every watchlist ticker plus `SPY`, aggregates Weekly and Monthly candles (preserving wick highs/lows), and outputs static JSON to `frontend/public/data/`.
- **Package 1 — Enhanced Elliott Wave & Trend Structure (`backend/packages/pkg1_elliott_wave.py`)**: Implements the Echo Analysis specification (`docs/package_1_enhanced_rules.md`), including wick-to-wick ZigZag pivots (`Tight` / `Medium` / `Wide`), Log-scale Weekly & >100% swing Fibonacci math, distinct 2-point Retracement vs. 3-point Extension tools, hard impulse rules with `Allow Diagonal Overlap`, dual-method Wave 5 target confluence, 50/200 MA hierarchy, Correction Classifier (`Zigzag`, `Flat`, `Triangle`, `W-X-Y`), Entry Reaction Scorecard, `A+ Setup` detector, Wave 5 Exhaustion Scorecard (`>=3/5` warning), context-aware playbook commentary, and the 4-category Pre-Buy Checklist.
- **Package 6 — Relative Strength & Leadership (`backend/packages/pkg6_relative_strength.py`)**: Relative Strength line vs. `SPY`, Mansfield Relative Strength, 52-week high proximity, 1M/3M/6M alpha, and watchlist RS ranking.
- **React + Vite + Tailwind + Lightweight Charts UI (`frontend/`)**: Confluence Matrix with inline watchlist management (`localStorage` + `Export watchlist.json`), Chart Workbench with custom shaded Fib/Target zones (`ZonePrimitive`), `1`/`6` package shortcuts, `↑`/`↓` watchlist navigation, and Signal Inspector.
- **GitHub Actions (`.github/workflows/`)**: `daily_eod_sync.yml` (Mon–Fri post-close cron + manual dispatch) and `deploy_pages.yml` ($0/month GitHub Pages deploy).

## Quick Start

### 1. Backend Pipeline
```bash
cp .env.example .env
# Add your raw Tiingo token to .env: TIINGO_API_KEY=...
pip install -r backend/requirements.txt

# Live Tiingo EOD sync
python backend/run_pipeline.py

# Or synthetic demo mode (offline testing in backend/.cache/demo)
python backend/run_pipeline.py --demo

# Run unit tests & lint
pytest -v
ruff check backend/
```

### 2. Frontend Dashboard
```bash
cd frontend
npm install
npm run dev
```

### 3. GitHub Automation ($0/Month)
1. In your repository **Settings → Secrets and variables → Actions**, add `TIINGO_API_KEY`.
2. In **Settings → Pages**, set **Source** to **GitHub Actions**.
3. Trigger **Daily EOD Market Sync** manually from the **Actions** tab to populate live data. With an empty cache, allow two runs at least 65 minutes apart or let the two weekday schedules handle recovery. Each run makes at most 45 requests. Missing tickers come first, followed by the oldest cached prices. If a ticker still lacks history, Actions reports a warmup warning and saves progress without replacing the dashboard. Once all symbols have history, the first daily run can reuse older prices until the second run refreshes them.
