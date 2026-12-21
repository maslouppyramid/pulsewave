# CURVE-01 v1 · The Treasury spread and recession status twelve months later

[Master plan](MACRO_RESEARCH_MASTER_PLAN.md#curve-01) · One US development trial · No market returns, Packages, holdout, optimization or deployment.

## Question and data choices made before scoring

Estimate the probability the US will be in an NBER recession in month M+12 given only the mean 10-year minus 3-month Treasury spread in month M. This is a point-in-time target. A recession that starts and ends before the target month counts as an expansion at the horizon.

- Use [FRED T10Y3M](https://fred.stlouisfed.org/series/T10Y3M) daily nonmissing quotes, equally weighted within each complete month January 1982–November 2026. Units are percentage points. Require at least 15 quotes and agreement within one basis point with [T10Y3MM](https://fred.stlouisfed.org/series/T10Y3MM). Check gaps and duplicates. No forward fill. December 2026 is partial.
- For older training pairs only, use the [New York Fed](https://www.newyorkfed.org/research/capital_markets/ycfaq) historical [Spread column](https://www.newyorkfed.org/medialibrary/media/research/capital_markets/yield/assets/data/yield.csv) from January 1962 through December 1981. It uses a bill yield converted to a bond-equivalent basis. It is a proxy for the later constant-maturity spread. Keep the two sources identified. Never import the NY Fed probabilities or its labels. No evaluation forecast uses the proxy as its current input.
- [NBER dates](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions) and [announcement archive](https://www.nber.org/research/business-cycle-dating/business-cycle-dating-committee-announcements). Under [NBER conventions](https://www.nber.org/research/business-cycle-dating), a peak month belongs to expansion and a trough month belongs to recession. Before the committee began in 1978, there was no equivalent release schedule. Treat the 1969–75 turns as historical training information known by 1982. This assumption and latest-vintage yields prevent a fully real-time claim.
- Issue after the month closes and its daily yields are available, using only announcements dated by calendar month-end. Exclude training targets later than the most recent **announced turning point month**, including apparently quiet expansion months. This conservative rule can make estimates stale. At a peak announcement add the preceding expansion through the peak. Only at a trough announcement add the completed contraction. Use expanding pairs starting with January 1963 outcomes. Do not derive training labels from any later announcement.
- Evaluate targets January 1983 through April 2020, the last announced trough at the snapshot. Fixed periods 1983–92, 1993–2002, 2003–12 and January 2013–April 2020. This endpoint is conditional on a downturn. Separately show May 2020–November 2026 as provisionally expansion under the 21 December 2026 chronology and show the extended total. Never fit on provisional labels. Exclude December 2025 and later origins since their target month is incomplete or future. No live forecast.

## One model and benchmark

Fit a probit with intercept and one continuous spread coefficient by unpenalized maximum likelihood on each new eligible training set. The intercept-only comparator is the fraction of recession months in exactly those same pairs. Refit only on newly settled outcomes. Do not impose a negative slope or use a fixed published coefficient from later data. Stop for integrity errors, nonconvergence or incomplete forecasts. Require both training outcomes.

Primary skill = 1 − pooled candidate Brier error divided by baseline Brier error, where each error is mean squared probability error across months. Positive values mean improvement. Use paired circular resampling of 24-month runs within each period, wrapping and truncating the last segment, PCG64 seed 3105, 5,000 draws in period, segment, replicate order. Report the linear 2.5% and 97.5% quantiles conditional on fitted forecasts. Omit zero-denominator draws and count them. An undefined ratio is null.

## Frozen decision order

1. Require 448 paired primary months, four distinct contractions, at least 24 recession months and 120 expansion months, at least 120 training pairs and two complete contractions per fit, positive baseline error per block and 4,950 valid draws. A coverage mismatch stops execution. Insufficient support gives inconclusive. The minimums are safeguards and do not guarantee independent evidence.
2. Promising if skill is at least 1%, interval lower limit above zero, positive skill in three of four periods or more and higher average forecasts in recession than expansion months.
3. If the upper limit is below 1%, reject for the stated minimum. Otherwise inconclusive. No validation verdict is available from a retrospective study.

## Diagnostics

Report mean probabilities versus observed rates overall and in fixed bins [0,10%), [10,20%), [20,40%) and [40,100%]. Report each contraction, its months, mean forecasts and how many target months had an inverted curve twelve months earlier. Omit each contraction’s target months in turn without refitting, retaining all expansions. Show the full periods to expose sensitivity to surrounding expansions. The interval can understate uncertainty given only four downturns.

For a separate threshold diagnostic, a mean spread strictly below zero flags the target month. Count hits, missed recession months, expansion false alarms, precision, recall, false-positive rate and distinct consecutive inversion runs. Count a run as matched if one or more of its target months are in recession. Do not count consecutive alerts as independent crises. This rule makes no claim about optimal cutoffs and cannot alter the primary verdict.

Freeze the normalized input hash and source metadata before scoring. Preserve the raw downloads and individual forecasts outside Git. Keep aggregate results and a run identity in the macro ledger.
