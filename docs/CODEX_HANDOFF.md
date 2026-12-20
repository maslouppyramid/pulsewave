# PulseWave — Complete Project Handoff for OpenAI Codex

**Generated:** 2026-12-20  
**Repository:** `https://github.com/maslouppyramid/pulsewave.git` (branch `main`, HEAD before handoff doc commit: `aaa6ae0`)  
**Live GitHub Pages App:** `https://maslouppyramid.github.io/pulsewave/`  
**Purpose:** Single self-contained handoff document so Codex can immediately continue work from the exact point where the Antigravity session stopped — and so the project can seamlessly return later if needed.

---

## 1. Where Things Stand Right Now (Immediate Next Task)

**Status:** All code on `main` is clean, tested (`20 passed`), built, and pushed up to commit `aaa6ae0`.

**Pending approved task (NOT YET IMPLEMENTED):**  
The user already replied **`1`** to promote **Package 1 `v1.2`** into production (creating tag `pkg1-champion-v1.2`), **but no `v1.2` edits have been made yet**. The exact approved specification is in **Section 7** below.

### Exact Release Tags (Rollback Safety)
| Tag | Commit | Meaning |
|---|---|---|
| `pkg1-champion-v1.0` | `6554f10` | Original 211-ticker validated Weekly/Daily Elliott Wave Champion |
| `pkg1-champion-v1.1` | `75de77a` | **Currently live in production & `champions.json`** (promoted in `034873a`) |
| `pkg1-champion-v1.2` | *(pending)* | Approved promotion target (Section 7) — NOT created yet |

---

## 2. Key Links & Automation

- **GitHub Repository:** `https://github.com/maslouppyramid/pulsewave`
- **Live Dashboard (GitHub Pages):** `https://maslouppyramid.github.io/pulsewave/`
- **GitHub Actions Workflows (`.github/workflows/`):**
  - `daily_eod_sync.yml`: Two-wave Mon–Fri cron (`30 22 * * 1-5` and `35 23 * * 1-5`) running `python backend/run_pipeline.py --max-fetches 45` (respecting Tiingo's 50 req/hr free tier for 74 tickers), commits updated `frontend/public/data/`, uses `TIINGO_API_KEY` GitHub Secret and `actions/cache@v4` for `backend/.cache`. Also supports `workflow_dispatch` with `demo` input.
  - `deploy_pages.yml`: Auto-deploys GitHub Pages on every `push` to `main`, after `Daily EOD Market Sync` completes, or via `workflow_dispatch`.
  - `benchmark_20y_fetch.yml`: Manual `workflow_dispatch` multi-batch collector for the 20-year broad-market Tiingo dataset (`backend/.cache/benchmark20y`, cached via `actions/cache@v4` under key prefix `benchmark20y-cache-`).
- **Required Secret:** `TIINGO_API_KEY` (stored in GitHub Secrets for Actions, or locally in `.env` copied from `.env.example` — **never committed**).
- **Local Test / Build Commands:**
  - Backend tests: `pytest backend/tests/test_research_registry.py backend/tests/test_phase1.py -v` (last verified on `aaa6ae0`: **`20 passed in 62.43s`**)
  - Offline watchlist regen (ZERO API calls): `python3 -u backend/run_pipeline.py --max-fetches 0`
  - Synthetic demo regen (no cache/API needed): `python3 -u backend/run_pipeline.py --demo`
  - Lint: `ruff check backend/` (configured in `pyproject.toml`: line-length `120`, target `py311`)
  - Frontend build: `npm --prefix frontend run build` (`tsc --noEmit && vite build`; last verified on `034873a`: **`built in 5.72s`**, `dist/assets/index-C91f1EnT.js 551.05 kB`)
  - Frontend dev: `cd frontend && npm install && npm run dev`

---

## 3. Repository Map (Every Important File)

### Docs & Config
- `README.md` — High-level overview & quick start
- `docs/package_1_enhanced_rules.md` — Full Echo Analysis specification distilled from all 5 articles (Fib math, zones, MA hierarchy, correction classifier, Entry Reaction Scorecard, A+ Setup, Wave 5 Exhaustion, checklists)
- `docs/benchmark_211_ew_report.md` — Full initial Round 1 (211-ticker, 2006–2026) Elliott Wave benchmark report (copied from Antigravity artifacts into git)
- `docs/CODEX_HANDOFF.md` — This handoff guide
- `watchlist.json` — Categorized **74 US tickers across 8 groups** (`indexes`, `big-tech`, `semiconductors`, `ai-datacenters`, `photonics-optics`, `space`, `crypto`, `minerals-industrials`)
- `pyproject.toml` — pytest & ruff configuration
- `.env.example` — `TIINGO_API_KEY` template
- `.gitignore` — Excludes `.env`, `.venv/`, `backend/.cache/`, `frontend/node_modules/`, `frontend/dist/`

### Production Backend (`backend/`)
- `backend/requirements.txt` — `requests`, `python-dotenv`, `pandas`, `numpy`, `scipy`, `pydantic`, `pytest`, `ruff`
- `backend/fetch_tiingo.py` — Tiingo EOD fetcher, normalization (`_normalize_tiingo_rows`), demo data generator, grouped/flat `watchlist.json` loader
- `backend/resample.py` — Daily → Weekly (`W-FRI`) & Monthly (`ME`) wick-preserving resampling + `compute_ema`, `compute_sma`, `compute_rsi`, `compute_macd`, `compute_atr`, `compute_ma_hierarchy`
- `backend/run_pipeline.py` — Parallel pipeline orchestrator generating `frontend/public/data/index.json` + 74 `<TICKER>.json` files (passes `spy_df=spy_by_tf["daily"]` to `analyze_elliott_wave`)
- `backend/packages/base.py` — Standardized Pydantic schema (`PackageResult`, `Levels`, `RuleCheck`, `Scorecard`, `PreBuyCategory`, `CommentaryBlock`)
- `backend/packages/pkg1_elliott_wave.py` — Package 1 Elliott Wave engine (6 UI variants: Tight/Medium/Wide × Strict/Diagonal Overlap), `_build_spy_regime_timeline`, `_build_trade_plan`, EWO W4 gate, W3 POR breakout, Daily `SPY >= 200 DMA` gate, Warnings, Scorecards
- `backend/packages/pkg1_backtest.py` — Strict zero-lookahead walk-forward backtester (currently **v1.1**: Weekly 3.0× ATR uncapped runner over 52w; Daily 1-bar buy-stop + 2.5× ATR runner to Fib target over 120d; causal `bisect_right` `spy_timeline` lookup)
- `backend/packages/pkg1_wave_history.py` — Two-degree Macro + Nested Subwave history builder
- `backend/packages/macro_geometry.py` — Toggleable shared overlays: Macro Log-Fibs, Fib Speed Fans, Gann Fans, Gann Square (eighths grid, time cycles, X/diamond symmetry)
- `backend/packages/pkg6_relative_strength.py` — Relative Strength vs `SPY`, Mansfield RS, 52W high proximity, 1M/3M/6M alpha, watchlist RS rank

### Research Governance & Labs (`backend/research/`) — Git-Tracked
- `backend/research/benchmark_universe.json` — Frozen 180-ticker stratified broad-market universe across 10 buckets + disjoint stratified splits: **`dev` (`90` tickers)** and **`holdout` (`89` tickers)**, zero overlap with `watchlist.json`
- `backend/research/registry.py` — Immutable ledger writer, two-stage Promotion Gate (`check_dev_gate`, `check_holdout_gate`, `evaluate_promotion_gate`), Round 1 backfill, and `render_experiment_log` (renders Rounds 3, 2, and 1 sequentially)
- `backend/research/registry/champions.json` — Active production Champions (**currently `v1.1`**)
- `backend/research/registry/experiments.jsonl` — Append-only/keyed ledger of **all** Round 1, Round 2 (Waves 1 & 2), and Round 3 (Wave 3) experiments with strict anti-peeking (`holdout: null` whenever `evaluated_holdout: false`)
- `backend/research/registry/EXPERIMENT_LOG.md` — Auto-rendered human-readable leaderboard & graveyard of rejected ideas
- `backend/research/ew_benchmark_lab.py` — Round 1 211-ticker benchmark & causal tape builder
- `backend/research/challenger_lab.py` — Wave 1 (Tracks 1 & 4), active `CHAMPION_SPECS`, `--init-registry`, `--run-wave1`, `--promote-champion`
- `backend/research/wave2_lab.py` — Wave 2 (Tracks 2 & 3: Local-ATR pivots, NEoWave, Bill Williams Fractals, Miner DTosc, Williams AO, Echo Scorecard ablation)
- `backend/research/wave3_lab.py` — Wave 3 (Tracks 5 & 6 + Track 6B Warnings Lab v2: VCP, BB blowoff, TTM Squeeze, Anchored VWAP, Connie Brown RSI, Monthly SMA10, SPY Golden Cross, adaptive exits, strict W5/WB warnings)
- `backend/research/fetch_benchmark_20y.py` — Tiingo 20-year downloader used by `benchmark_20y_fetch.yml`

### Tests (`backend/tests/`)
- `backend/tests/test_phase1.py` — 13 production tests (resampling, Fib log/linear, Tiingo normalization, Pkg 1 variants/W5/WXY/history/walk-forward/trend gates/v1.1 timeframe strategies & trade plan, Pkg 6 RS, macro geometry, end-to-end demo pipeline)
- `backend/tests/test_research_registry.py` — 7 governance & causality tests (split integrity, registry anti-peeking, promotion gates, causal simulator invariants for Waves 1–3, causal indicator invariance for Waves 2 & 3)

### Frontend (`frontend/src/`)
- React 19 + Vite 6 + TypeScript 5.7 + Tailwind CSS v4 + TradingView `lightweight-charts` v5.0.7 + `lucide-react`
- `App.tsx`, `types.ts`, `index.css`, `hooks/useWatchlist.ts`
- Components: `TopNav.tsx`, `ConfluenceMatrix.tsx`, `WatchlistRail.tsx`, `ChartWorkbench.tsx`, `SignalInspector.tsx`, `GannLabPopovers.tsx`
- Chart primitives: `ZonePrimitive.ts`, `WaveOverlayPrimitive.ts`, `MacroGeometryPrimitive.ts`, `GannLabPrimitive.ts`, `gannLabMath.ts`
- Static generated data (committed in git): `frontend/public/data/index.json` + 74 `<TICKER>.json` files (`87M`, generated `2026-12-17T12:40:05Z`, `data_source: "tiingo"`)

### Local-Only Caches (NOT in Git — `.gitignore`d!)
`backend/.cache/` (`834M` total) only exists on the old Antigravity VM and is **NOT pushed to GitHub**:
- `backend/.cache/*_2026-12-14.json` — `74` watchlist 6Y daily OHLCV JSONs (needed only for offline `--max-fetches 0` runs; otherwise restored by GitHub Actions cache `tiingo-eod-cache-` or re-fetched via `TIINGO_API_KEY`)
- `backend/.cache/hist20y/*.json` — `32` Set A 20Y ticker JSONs
- `backend/.cache/benchmark20y/*.json` — `181` Set B 20Y ticker JSONs (`179` unseen tickers + benchmark extras) — cached in GitHub Actions under `benchmark20y-cache-`
- `backend/.cache/benchmark20y/_tapes/*.pkl` — `211` precomputed causal tapes (regenerable from the 20Y JSONs via `ew_benchmark_lab.py`)
- `backend/.cache/benchmark20y/_sidecars_v1.pkl` (`69M`), `_sidecars_wave2_v1.pkl` (`134M`), `_sidecars_wave3_v1.pkl` (`143M`) — auto-rebuilt by `challenger_lab.py`, `wave2_lab.py`, `wave3_lab.py` when raw 20Y JSONs & tapes are present
- `backend/.cache/benchmark20y/_benchmark_report.json` (`746K`) — Round 1 summary JSON (already backfilled into `experiments.jsonl` and `docs/benchmark_211_ew_report.md`)

---

## 4. Complete Project Git History (Newest First)

```text
aaa6ae0 feat(research): run Wave 3 Challengers (Tracks 5 & 6 vs Champion v1.1)
034873a chore(research): promote active Champions to pkg1-champion-v1.1
75de77a feat(pkg1): promote Package 1 v1.1 Champion (Weekly 3.0x ATR runner trail; Daily SPY>=200D + 2.5x ATR runner trail)
02ab93a feat(research): run Wave 2 Challengers (Tracks 2 & 3 - ATR pivots, NEoWave, Fractals, Miner DTosc, AO, Scorecard Ablation)
a9e8921 feat(research): add Champion/Challenger registry, locked holdout split, and Wave 1 (Tracks 1 & 4) benchmark
6554f10 feat(pkg1): deploy 211-ticker validated Weekly/Daily Elliott Wave strategies and trade plan
17129cb fix(chart): project Gann Square arcs continuously across price box
4b9f432 feat(chart): add GannBot-style Square of 9 and Gann Square interactive overlays
c0646fb chore(research): switch 20Y benchmark collector to single-run workflow_dispatch
ec8160e chore(research): add 180-ticker 20Y broad-market benchmark toolkit & hourly collector
8d97fdf Add third Gann Square overlay toggle with eighths grid, time cycles, and X/diamond symmetry
a23ff29 Add toggleable Long-Term Macro Fibs and Gann Fan shared chart overlays
1f7f25b Expand watchlist to 74 active US tickers across 8 categories with two-wave Tiingo sync
df967f0 Refine Package 1 trend gates, Wave B guard, and A+ Setup on 20Y benchmark
3af753f feat: categorized watchlist groups (32 live Tiingo tickers across 6 sectors) & per-group backtest analytics
8d7bbb1 polish(pkg1): compact INV badge, fallback Cycle Banners for narrow active spans, top headroom, and warning sign formatting
95c9cbb feat(pkg1): two-degree Macro/Subwave hierarchy, cycle Start/End framing, time-bounded zones, and trade audit brackets
c9f7a9f feat(pkg1): add full chronological past wave counts and zero-lookahead walk-forward backtester
58389be fix(pkg1): calibrate Elliott Wave rules against real Tiingo data & auto-deploy Pages after EOD sync
d40a892 chore(data): daily EOD analysis sync (2026-12-14)
7456927 chore(data): sync live 6-year Tiingo EOD market data (2026-12-11)
995bf29 feat: implement PulseWave Phase 1 MVP (Tiingo pipeline, enhanced Pkg 1 Elliott Wave, Pkg 6 RS, React/Lightweight Charts UI)
b818d80 Initial commit
```

---

## 5. Active Production Baseline (`pkg1-champion-v1.1` @ `75de77a`)

### Rules Currently Live in Production
- **Weekly (`v1.1`):** `EWO W4` peak/reset gate + `W3 Point-of-Recognition Breakout (POR)` + next-bar open entry + `33% @ +1.5R` partial + causal `3.0× ATR(14)` Chandelier uncapped runner trail (`52w` horizon; `SPY` gate advisory only).
- **Daily (`v1.1`):** Causal `SPY >= 200 DMA` regime gate (suppresses longs to `"Regime Caution (SPY<200)"`) + `1-bar buy-stop` above signal high + `33% @ +1.5R` partial + causal `2.5× ATR(14)` Chandelier runner trail up to Fib target (`120d` horizon).
- **Warnings (`v1.1`):** `Wave B Trap` OR `W5 Exhaustion` requiring `>= 3/5` score AND `(ewo_w5_div or tl_24_broken)`.

### Locked Holdout (`89` Tickers) — `v1.0` → `v1.1`
| TF | Version | n | Win% | AvgRet | AvgR | PF | cSh | Bear PF | IS / OOS PF |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Weekly | `v1.0` (`R2_CHAMPION_V1`) | 1879 | 64.5% | +6.76% | +0.230 | 2.43 | +1.84 | 1.44 | `2.30 / 2.59` |
| Weekly | **`v1.1` (`R2_CHAMPION_V1_1`)** | 1270 | 67.4% | +11.65% | +0.388 | **2.95** | +1.97 | 1.50 | `2.83 / 3.10` |
| Daily | `v1.0` (`R2_CHAMPION_V1`) | 2780 | 61.5% | +3.09% | +0.147 | 1.81 | +1.13 | 1.29 | `2.03 / 1.62` |
| Daily | **`v1.1` (`R2_CHAMPION_V1_1`)** | 1876 | 62.6% | +5.66% | +0.247 | **2.22** | +1.48 | 2.18 | `2.56 / 1.98` |

### Live 74-Ticker Watchlist (`frontend/public/data/index.json` @ `2026-12-17`)
- **Weekly `v1.1`:** `301` trades, `180` wins, `59.8%` Win, `+25.8%` AvgRet, `+0.61` AvgR, **`2.79` PF**, `527` warnings (`354` accurate, `67.2%`)
- **Daily `v1.1`:** `238` trades, `129` wins, `54.2%` Win, `+11.5%` AvgRet, `+0.25` AvgR, **`1.82` PF**, `365` warnings (`222` accurate, `60.8%`)

---

## 6. Research Summary Across Waves 1–3 (Full Details in `EXPERIMENT_LOG.md`)

**Governance Rule:** Stratified 3-way split — Set A (`32` watchlist), Set B Dev (`90`), Set B Locked Holdout Vault (`89`). A Challenger only touches Holdout if it passes `check_dev_gate` (`>= 60%` n, both decades `PF >= 1.15`, Dev lift bar).

- **Round 1 (211-ticker Echo playbook, `docs/benchmark_211_ew_report.md`):**
  - Core Echo baseline (`E0`) generalized cleanly across all 10 unseen sectors.
  - Complex stacked filters (`E13`–`E14`) overfit Set A Weekly and degraded Set B.
  - Promoted to `v1.0`: `E11` (`33% @ 1.5R`), `E6b` (Weekly W4 EWO gate), `E9a` (Weekly W3 POR), `E1` (Daily 1-bar buy-stop), `W4` (strict W5 confirmation).
  - Rejected graveyard: `E4` Mansfield RS, `E7` Alternation Time, `E8` Channel W2 break, `E10a` W4 equality target cap, `E12` Miner swing-low stop (catastrophic whipsaw: 46–58% invalidation).
- **Round 2 Wave 1 (Tracks 1 & 4 — Exit/Risk & Regime/Vol):**
  - Chandelier ATR runner trails dominated fixed caps across both timeframes. Promoted `ATR30 NoCap` (Weekly) and `SPY>=200D + ATR25 KeepTgt` (Daily) to **`v1.1`**.
  - Rejected: ADX/Chop/OBV/CMF volume gates, `ATR_Buf_Stop_05`, `Min_RR`, `Scale50@1.5R`, `Scale33@2.0R`.
- **Round 2 Wave 2 (Tracks 2 & 3 — Structure/Pivots, NEoWave, Fractals, DTosc, AO, Scorecard Ablation):**
  - **0 Challengers beat Champion on Holdout.** Best was `R2_T2_06_Pivot_LocalATR_30` (Weekly Dev passed, Holdout rejected on `cSh +1.77 vs +1.84`).
  - NEoWave W3 velocity / 0-2 TL, Bill Williams Fractals / AO, Robert Miner DTosc, and all Echo 5-check scorecard ablations failed Dev. Keep Echo 5-check scorecard intact.
- **Round 3 Wave 3 (Tracks 5 & 6 + Track 6B Warnings Lab v2 vs `v1.1`):**
  - **Weekly Longs — 4 Holdout Winners (`CANDIDATE_PASS`):**
    - **`R3_T5_09_Macro_SPY_GoldenCross` (`SPY 50 DMA > 200 DMA` atop Weekly `v1.1`):** Dev `PF 3.46 / cSh +2.42 / n=1164`; Holdout **`n=1071` (`84.3%`), Win `69.5%`, Ret `+11.94%`, AvgR `+0.409`, PF `3.36` (`+0.41`), Inv `10.8%`, cSh `+2.19`, Bear PF `2.77`, IS/OOS `4.13 / 2.83`**.
    - `R3_W3_COMBO_T5_T6` (`SPY 50>200D` + Early BE `@ +1.0R`): Holdout PF `3.34`, cSh `+2.07`, Bear PF `2.84`, `n=1086` (slightly behind `R3_T5_09` alone).
    - `R3_T5_02_BB_No_Downside_Blowoff`: Holdout PF `3.04`, cSh `+1.99`, Bear PF `1.67`, `n=1219` (`96.0%`).
    - `R3_T6_08_Early_BE_Lock_10R`: Holdout PF `3.00`, cSh `+1.94`, Bear PF `1.56`, `n=1293`.
  - **Daily Longs — 0 Challengers beat `v1.1` on Holdout** (only `R3_T5_09` cleared Dev at `PF 2.44` and failed Holdout at `PF 2.18 vs 2.22`). **Daily `v1.1` long engine remains undefeated.**
  - **Track 6B Warnings Lab v2 (`R3_WARN_05_Strict_W5_EMA9_WB_EMA21`, both Weekly & Daily):**
    - Weekly: Dev `Acc 54.9% / Drop -12.3% (n=1243)`; Holdout **`Acc 55.2%` (`+6.0 pp` vs `49.2%`), `Drop -13.0%` (vs `-10.8%`), `n=1118`**.
    - Daily: Dev `Acc 41.2% / Drop -8.0% (n=2306)`; Holdout **`Acc 39.6%` (`+2.6 pp` vs `37.0%`), `Drop -7.8%` (vs `-6.9%`), `n=2206`**.

---

## 7. Next Task Already Approved by User: Promote `pkg1-champion-v1.2`

Before switching to Codex, the user answered **`1`** to promote **`v1.2`**:

1. **Weekly Longs (`R3_T5_09_Macro_SPY_GoldenCross`):** Enforce causal `SPY 50 DMA > 200 DMA` atop Weekly `v1.1` (downgrade Weekly longs to `"Regime Caution (SPY 50<=200)"` when `not eff_spy.get("sma50_gt_200d", True)`).
2. **Daily Longs:** Keep Daily `v1.1` long logic unchanged (`SPY >= 200 DMA + 1-bar buy-stop + 2.5× ATR runner`).
3. **Bearish Warnings v2 (`R3_WARN_05_Strict_W5_EMA9_WB_EMA21`, both Weekly & Daily):**
   - `W5 Exhaustion`: require `close < last_ema9` in addition to `>= 3/5` score AND `(ewo_w5_div or tl_24_broken)`.
   - `Wave B Trap`: require `(close < last_ema21) or (not eff_spy.get("above_200d", True))`; otherwise downgrade to neutral `"W-B Caution"`.
4. **Do NOT stack `R3_T5_02_BB_No_Downside_Blowoff`** onto `R3_T5_09` (their combo was not independently verified on Holdout).
5. **Files to update:**
   - Production: `backend/packages/pkg1_elliott_wave.py`, `backend/packages/pkg1_backtest.py`, `backend/tests/test_phase1.py`
   - Offline data rebuild (when Tiingo cache is available): `python3 -u backend/run_pipeline.py --max-fetches 0` (note: on a fresh Codex clone without `backend/.cache`, either restore the GitHub Actions cache `tiingo-eod-cache-` / run `daily_eod_sync.yml` or pass `--max-fetches 45` with `TIINGO_API_KEY`)
   - Commit production changes & create annotated tag `pkg1-champion-v1.2` (preserving `pkg1-champion-v1.0` & `pkg1-champion-v1.1`).
   - Registry: `backend/research/challenger_lab.py` (`CHAMPION_VERSION = "v1.2"`, `CHAMPION_TAG = "pkg1-champion-v1.2"`, `CHAMPION_SPECS["weekly"]["require_spy_50_gt_200d"] = True`, `--promote-champion` updating `champions.json` & `experiments.jsonl` with `R3_CHAMPION_V1_2`), `backend/research/registry.py` (`render_experiment_log` deduping `R3_CHAMPION_V1_2` vs `R2_CHAMPION_V1_1`), `backend/tests/test_research_registry.py`.
   - Note: `challenger_lab.py --promote-champion` requires the 20Y cache (`backend/.cache/benchmark20y/_tapes` and `_sidecars_v1.pkl`). If Codex runs without that local cache, either restore the `benchmark20y-cache-` artifact from GitHub Actions or update `champions.json` / `experiments.jsonl` directly using the verified Holdout stats from `R3_T5_09_Macro_SPY_GoldenCross` (Weekly) and `R2_COMBO_T1_T4` (Daily) already stored verbatim in `backend/research/registry/experiments.jsonl`.
   - **Hard Invariants:** Never modify `watchlist.json`, `.github/workflows/*`, `frontend/src/*` unless requested; never commit `.env` or secrets; always run `pytest` and `npm --prefix frontend run build` before pushing `main` and tags.

---

## 8. Copy-Paste Starter Prompt for OpenAI Codex

> Clone/open `https://github.com/maslouppyramid/pulsewave.git` on `main`. Read `docs/CODEX_HANDOFF.md` and `backend/research/registry/EXPERIMENT_LOG.md` first.
>
> Your immediate task is to implement the already-approved **Package 1 `v1.2` promotion** detailed in **Section 7 of `docs/CODEX_HANDOFF.md`**:
> 1. Weekly Longs: add causal `SPY 50 DMA > 200 DMA` gate (`Regime Caution (SPY 50<=200)`) atop Weekly `v1.1`.
> 2. Daily Longs: keep Daily `v1.1` unchanged.
> 3. Warnings v2 (`R3_WARN_05_Strict_W5_EMA9_WB_EMA21`): require `close < ema9` for `W5 Exhaustion` and `(close < ema21) or (SPY < 200 DMA)` for `Wave B Trap` on both Weekly and Daily.
> 4. Update `backend/packages/pkg1_elliott_wave.py`, `backend/packages/pkg1_backtest.py`, and `backend/tests/test_phase1.py`. Run `pytest` and `npm --prefix frontend run build`.
> 5. Commit production `v1.2`, create annotated tag `pkg1-champion-v1.2` (keeping `v1.0` and `v1.1` intact), then update the research registry (`challenger_lab.py`, `registry.py`, `champions.json`, `experiments.jsonl`, `EXPERIMENT_LOG.md`, `test_research_registry.py`) and push `main` + `pkg1-champion-v1.2`.
>
> Respect all invariants in `docs/CODEX_HANDOFF.md` (do not touch `watchlist.json`, `.github/workflows/*`, or commit secrets; keep `backend/research/registry/` anti-peeking intact). Note that `backend/.cache/` (`834M`) is gitignored, so use `TIINGO_API_KEY` or `--demo` if needed — do not fail silently if caches are absent.
