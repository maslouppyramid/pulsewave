# IV-01 v1 · Does VIX improve a 30-calendar-day volatility forecast?

One retrospective development test from the [macro plan](MACRO_RESEARCH_MASTER_PLAN.md#iv-01). Forecast the typical magnitude of S&P 500 price fluctuations in annualized volatility points. This is distinct from return direction, drawdown and trading VIX products. No SPY, other Packages, holdout, parameter search or portfolio action.

## Data clock

- Freeze daily [Cboe VIX](https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv) CLOSE and [Cboe SPX](https://cdn.cboe.com/api/global/us_indices/daily_prices/SPX_History.csv) price index closes from 2 January 2004 through 30 November 2026. Start in the first full year after the [2003 VIX redesign](https://www.cboe.com/tradable_products/vix/vix_historical_data/). Later methodology changes, including weekly options, may affect comparability. December 2026 is incomplete.
- Match all 5,764 XNYS sessions. Discard 35 VIX-only non-session rows. Stop on missing, duplicated, unordered, invalid or changed inputs. No forward fill. Retain snapshots and individual forecasts privately. Publish only aggregates, code, metadata and checksums in line with [source terms](https://www.cboe.com/terms/).
- Issue after both daily closes are available. The cash index normally closes at 4 pm Eastern and [SPX options](https://www.cboe.com/tradable_products/sp_500/spx_options/specifications/) can trade until 4:15 pm. Files give session dates, without synchronized timestamps. VIX can contain information after the cash mark. First forecast return ends at the next session close. This is an end-of-day proxy, not an executable simultaneous fill. Check a one-session VIX lag separately.
- For each trading day t, define the outcome as 100 × sqrt(365/30 × sum of squared daily log changes in SPX). Include changes ending strictly after t through calendar day t+30 inclusive. Weekend and holiday ends use the last close inside the window. No extrapolation and no demeaning. Trailing volatility uses the identical formula with returns ending in (t−30 days, t]. Include the preceding close needed for the first return. Require both entire calendar windows and at least 15 returns in each. Units are annualized percentage points. Close-based realized volatility approximates the option horizon.
- Cross-check availability against FRED VIXCLS and SP500 during source preparation. For the one SPX day differing by more than 0.10 index point (28 February 2019), retain the Cboe observation in the primary test. Separately exclude every training and evaluation window using that close, including as the previous close of a return. No data replacement.

## Forecast and baseline

The roadmap asks for a median forecast. VIX incorporates an insurance premium and is not itself an estimate of the physical median. Use a single proportional calibration for the primary claim. At each period start, multiply VIX by the historical median of realized volatility divided by VIX. This assumes a stable median ratio. No intercept or other predictors. The primary benchmark is trailing matched-window volatility. Also show the historical median of realized volatility, raw VIX and an equally rescaled trailing-volatility benchmark. The latter controls for calibration alone. Assess the lagged VIX using its own prior ratios against the same trailing benchmark.

Expand training from 2004 once per period and freeze all medians for the period. Require a fully matured t+30 before the period starts. Keep complete evaluation windows inside each period. The periods are 2007–11, 2012–16, 2017–21 and January 2022–November 2026. Expect 1,240 / 1,238 / 1,238 / 1,212 daily origins. For a disjoint sensitivity check take the first eligible date per period and the next eligible date at least 30 calendar days after each selected origin. Expect 59 / 59 / 59 / 58 windows. Do not select a favorable starting offset.

## KPI and decision

Primary skill equals 1 minus the pooled candidate mean absolute error divided by the trailing benchmark mean absolute error. Score all dates equally. Positive means less error. Show signed mean error (forecast minus outcome), absolute error, and the proportion of overpredictions. Report forecast levels against observations in fixed raw VIX bands under 15, 15 to below 20, 20 to below 30, and 30 or above. Examine each period and remove each calendar year of origins separately without refitting. These are diagnostics only.

Use 5,000 circular paired resamples of loss series within periods, 63 trading sessions per segment, truncated to original length. Draw order is period then segment then replicate with PCG64 seed 3106. Compute pooled ratios and linear 2.5% and 97.5% quantiles conditional on frozen fits. Drop zero-denominator draws and count them. Undefined ratios are null.

1. Stop on coverage or timing violations. Require 500 mature training dates per fit, at least 200 disjoint observations overall, at least 100 origins at VIX 30 or above, positive primary baseline errors in each period and 4,950 valid draws. Otherwise inconclusive.
2. Promising against trailing volatility only if skill is at least 1%, the interval lower bound exceeds zero and at least three of four periods improve.
3. If the interval upper bound is below 1%, reject for that minimum. Otherwise inconclusive. No secondary result can rescue the primary claim. Stronger benchmark comparisons affect interpretation. Future confirmation needs previously unseen observations.

Freeze the normalized input, protocol and engine before scoring. Record failures and an aggregate result. Reuse an identical run.
