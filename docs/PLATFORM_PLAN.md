# PulseWave development plan

Proposal based on a review of main at `726daef`. The existing [GitHub Pages dashboard](https://maslouppyramid.github.io/pulsewave/) is the starting point. No changes to the running system are part of this review.

## Current research scope

Follow the [standalone macro framework](MACRO_RESEARCH_FRAMEWORK.md) and [first direction specification](MARKET_DIRECTION_SPEC.md). Evaluate each indicator on its own target and baseline before considering combinations. The earlier market and industry pilot remains a future design. The [first volatility study](MARKET_3A_RESULTS.md) is historical evidence only. Its Package diagnostics are outside the new standalone scope.

## Decision

Keep the React and TypeScript application, Lightweight Charts, Python analysis code, scheduled GitHub Actions and static Pages delivery. Keep one repository and separate the code by responsibility. Start with reliable daily and weekly analysis. Prioritize the Chart Workbench immediately after establishing that its data and Package version are trustworthy. Defer the Dashboard layout until the underlying summaries are useful. Research work starts in parallel with a small backend task to preserve the historical dataset.

The key design test is whether we can add an indicator, Package, benchmark or provider without editing every screen, or changing any previous experiment.

## What the review found

| Evidence | Consequence |
|---|---|
| All 75 public JSON files matched the checkout. The last data commit was `75de77a` (v1.1). The index was built Dec 17, 2026, and all 74 last bars were Dec 11. The registry and engine are at v1.2 (`755e3e7`). | Treat the displayed figures as v1.1 until a verified regeneration. The old handoff also predates v1.2. Use the registry and release tags for current rules. |
| [Last inspected EOD run](https://github.com/maslouppyramid/pulsewave/actions/runs/50593954474) hit Tiingo HTTP 429 on OPTX. It ran before `726daef`. The revised pipeline limits requests to 45 per run and may retain older bars or exit successfully while warming caches. Pages can build after a completed sync even if data did not advance. | Verify the published files themselves. A successful build or today's generation timestamp gives insufficient evidence of freshness. |
| [useWatchlist](../frontend/src/hooks/useWatchlist.ts) saves categories in local storage. [run_pipeline](../backend/run_pipeline.py) takes its list from watchlist.json. | An added ticker can appear in the UI without prices. Keep personal labels separate from data coverage. |
| [ChartWorkbench](../frontend/src/components/ChartWorkbench.tsx) binds EMA 50/200 to Package 1 and manages individual geometry controls. [types.ts](../frontend/src/types.ts) and the pipeline name two Packages explicitly. | Keep working chart primitives. Move indicator visibility and parameter state out of Package conditionals before adding more indicators. |
| Package 6 ranks the watchlist against itself and uses SPY as a benchmark. | Label that universe explicitly. A watchlist percentile cannot answer who leads an industry. |
| [Registry](../backend/research/registry.py) has 218 logged entries at review, duplicate checks by ID and timeframe, promotion gates and [published research history](../backend/research/registry/EXPERIMENT_LOG.md). | Extend the existing ledger. Experiment names alone cannot identify a repeated strategy with identical parameters. |

## How the pieces should fit

1. **Market data.** Tiingo initially supplies daily bars. Normalize once in Python and aggregate by exchange session. Assign a stable instrument ID distinct from provider symbol. Record asset class, venue, currency, calendar, timezone, adjustment basis, source, observation time, availability time and whether the bar is final. Check duplicate dates, gaps, splits and invalid prices. Keep raw inputs for replay. Daily and weekly screens and backtests must agree for the same snapshot and cutoff.
2. **Shared calculations.** Use a named, versioned indicator catalogue. Each entry specifies inputs, parameters, warm-up, timeframe and output series. Reuse common geometry, volatility and trend calculations. Python is authoritative for signals. Browser calculations for instant exploration must match reference fixtures before becoming strategy inputs.
3. **Independent Packages.** Register each Package by ID, version, supported instruments and timeframes, dependencies, default visible indicators and evaluation method. Feed it bars and explicitly declared inputs. Return timestamped signals, evidence, invalidation conditions, metrics, overlays and references to history. Keep specialized wave and relative-strength detail panels. One Package cannot silently depend on another's score. Preserve existing SPY rules inside Package 1.
4. **Two uses of results.** The scheduled job emits a small dashboard index and lazily loaded ticker files. The Research Lab runs the same production rules on a frozen snapshot, plus isolated challengers. A browser data reader supports today's static JSON and later an authenticated API. Keep historical archives and bulk experiments outside the browser.
5. **Presentation.** Dashboard and Workbench share instrument, timeframe and selected Package. Preserve the existing left rail, central chart and right inspector. A link such as `#/chart/AAPL?tf=weekly` should reopen the exact view and work on GitHub Pages. A future Research page reads approved summaries only.

### The distinction that protects the research

Selecting Package 1 loads its default indicators. Hiding an EMA or adding RSI changes the view only. A separate explicit action to test changed rules creates an experimental variant with its own settings and results. Never attach the champion's historical success metrics to changed rules. A macro warning can explain context alongside a bullish signal. Making the warning a trade filter requires a new tested version.

## Delivery sequence

Each row is a separately reviewable release. Keep the current dashboard working throughout.

| Order | Scope | Evidence required before moving on |
|---|---|---|
| 0A · Reliable snapshot | Run the existing capped sync through cache warm-up. Stage results, validate against the expected last closed session, record per-symbol bar dates, Package versions, source, code revision, schema version and generation time. Add visible freshness and version details to the existing header and inspector. | Verify the public index and 74 ticker files, including SPY. Compare a weekly v1.2 gate and both warning rules against Python fixtures. Simulate a rate limit, stale benchmark and missing symbol. Preserve last good data and clearly flag age. Never publish demo data as real. |
| 0B · Research archive | Preserve the recovered raw files, manifest, split membership and checksums in private durable storage with a second independent copy, subject to data rights. Rebuild derived files from raw data. | Restore into an empty directory without API calls. Verify all 211 file hashes, dates and row counts. Reproduce a registered discovery or development baseline. No holdout evaluation needed. |
| 1 · Compatibility | Add a typed data reader with a legacy JSON adapter, a Package registry wrapping 1 and 6 and a chart layer manager. Keep existing formats readable while adding metadata. Add navigation links that retain ticker and timeframe. | Same candles, signals, ranks, overlays and inspector history on fixed samples. Test daily and weekly, missing files and switching symbols quickly. No look-ahead from partial weekly bars. |
| 2 · Chart Workbench | Deliver independent EMA, SMA, volume and RSI controls first. Support multiple instances, color, period, visibility, remove, reset and saved layouts. Preserve zoom, crosshair, existing Fib/Gann tools, signal markers and history jumps. | Show EMA 9, EMA 21 and RSI 14 together. Hide one, switch Packages, reload and restore the layout. Confirm unchanged Package trades and metrics. |
| 3 · Daily monitoring | Separate the monitored universe, custom categories and a 1–50 ticker shortlist. Add coverage status, priority refresh and a daily change summary. Keep the matrix as a dashboard section. | Adding an uncovered ticker shows pending or unavailable. A covered ticker opens immediately. A stale ticker cannot produce a fresh alert. Repeated syncs for the same session create no duplicate events. |
| 4 · Market context | Add broad-market and industry evidence by horizon, industry mapping, peer ranks and drill-down. Agree on Dashboard content after reviewing a sample daily report. | Every label explains its benchmark, date, horizon, coverage and change. Switching a watchlist category cannot change an industry rank. |
| 5 · Advanced charting and live feeds | Prioritize drawings, alerts, comparisons, replay, additional timeframes and saved templates by actual usage. Introduce a private service when on-demand requests, synced private lists or streaming are needed. Pilot IBKR on a small set. | Check entitlement, session requirements, timestamps, gaps, reconnects, delayed-feed labels and costs. Reconcile historical and live prices before expanding. |

**First visible milestone.** On the existing chart, select a weekly ticker, see its actual last closed bar and Package version, display two custom EMAs and RSI together, and reopen the same chart from the matrix. No dashboard redesign is required.

## Data and daily decisions

**Coverage.** Use the same definitions across two update schedules. Refresh the operational universe daily and the shortlist first when quotas bind. Freeze research snapshots by ID. Add a newer snapshot when studying recent regimes or confirming results prospectively. Keep earlier versions reproducible. The recovered sample contains 32 discovery, 90 development and 89 locked symbols. Of 211 series, 178 start in 2006. The latest starter begins in 2024. The benchmark specifies ten buckets. Coverage varies by period and the equities and ETFs do not establish performance for crypto or commodities.

**Expansion.** Audit sector, market cap, liquidity, listing age, delistings and geographic coverage before acquiring more names. Track point-in-time sector and index membership, survivorship bias and correlated holdings. Use actual historical constituents where available. Label present-day cohorts as such otherwise. Add asset-specific validation before new markets, including continuous crypto sessions and futures roll rules. A larger trade count across correlated stocks is not an independent sample.

**Daily policy.** Set a target after the relevant exchange close and provider publication window. Check holidays and half-days. Compare the latest session with the previous completed session for each horizon. Rank data issues separately from market events. Prioritize new signals, invalidations, risk changes and threshold crossings for the shortlist. Each item links to evidence, names the next condition to watch and may say no action. A private shortlist can initially filter downloaded results in the browser. Prioritized server processing requires private stored configuration.

| Layer | Proposed first measurements | Output |
|---|---|---|
| Broad market | Broad-index trend, breadth over a defined stable universe, realized volatility and drawdown. Later add rates and credit with point-in-time release data. | Short, medium and long horizon status, drivers, change and confidence. Distinguish market conditions from economic releases. |
| Industry | Industry ETF relative to the broad index, group breadth and proportion of peers improving. | Leadership or weakness by horizon, benchmark, eligible peer count and data gaps. |
| Ticker | Relative return against industry and market, rank among actual peers, independent Package evidence. | Ticker strength, context conflicts, setup, invalidation and chart link. |

Daily market studies report 5, 20, 63, 126 and 252 trading sessions separately. Predeclare one primary horizon per study. Chart intervals and decision horizons are separate. Keep missing evidence marked unknown. Derive neutral only from valid measurements. Avoid collapsing conflicting horizons into one score.

**Illustrative report.** Long-term market trend is strong, short-term breadth is weak, and the industry leads over 20 sessions. The ticker trails its industry. Flag the divergence for review and show what would confirm improvement. Preserve the Package signal and explain its own decision separately.

## Research Lab for agents

Start with a command-line workflow and a searchable ledger. Keep [champions.json](../backend/research/registry/champions.json) and [experiments.jsonl](../backend/research/registry/experiments.jsonl) authoritative. Add a short current-state entry point for agents linking to both, the data manifest and the latest approved versions.

- **Before running**, record a falsifiable hypothesis, parent version, primary metric, acceptance thresholds, trial budget and rejection rule. Search previous failures. Derive a repeatable ID from the rules, parameters, code, snapshot, split, dates, execution assumptions and seed. Return a previous result for an exact match. Link deliberate replications to the prior run.
- **During testing**, use discovery then chronological walk-forward development with appropriate separation for overlapping outcomes. Respect publication lags, next executable prices, fees, slippage, liquidity and the actual Package order rules. Compare to the active version and a consistent benchmark. Test for future-data leakage by changing later observations and checking earlier signals.
- **Measure by purpose.** For trades, report net expectancy in units of initial risk, drawdown, profit factor, win rate, average win and loss, turnover, exposure and sample size. Show stability across time, sectors and regimes with uncertainty accounting for correlated trades. Evaluate warnings by subsequent adverse moves, false alarms and lead time. Evaluate relative-strength rankings by forward spreads and rank stability. Keep the existing Package 1 promotion criteria intact.
- **Protect validation.** Restrict access to the 89-symbol set to gated, recorded evaluations. Track prior evaluations and multiple trials. The set has already informed promotion decisions. Reserve new forward dates or a fresh untouched cohort for independent confirmation. Do not expose locked data through exploratory chart controls.
- **After each run**, append verdict, reasons, artifacts, environment, data and code identifiers, limitations and next hypothesis. Record failures and rejected ideas. Preserve corrections as linked records. Generate a lightweight history by Package and timeframe. Require explicit promotion approval, version tag and rollback reference.

A 70% win rate with wins of 0.3R and losses of 1R yields −0.09R per trade before costs. Optimizing hit rate alone would reward a losing strategy.

## Release and hosting boundaries

Use short branches from current main. Test Python and the frontend build, replay fixed data and smoke-test the matrix, chart and inspector before merging. Main deploys to Pages. Confirm the deployed revision and data manifest after each release. Keep the previous compatible build and snapshot available for rollback. A strategy tag by itself does not restore the corresponding data files.

Pages can continue serving approved static content. Review market-data redistribution rights before expanding public delivery. Keep brokerage access, private positions, raw archives and credentials off Pages. For genuine on-demand requests, use an authenticated backend with provider adapters, request budgets and caching. Keep execution outside this plan. No new hosting subscription is required for the initial chart work.
