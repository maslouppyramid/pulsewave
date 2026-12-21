# CREDIT-01 v1 · Excess bond premium and recession onset

[Master plan](MACRO_RESEARCH_MASTER_PLAN.md#credit-01) · One retrospective development study. Does the excess bond premium (EBP) improve the probability forecast of a new US recession starting in the next twelve calendar months? No equity forecasts, other predictors, allocation rules, alerts, holdout access or deployment.

## Feasibility and data

- Use only the ebp column of the [Federal Reserve Board CSV](https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/files/ebp_csv.csv), with 647 ordered finite monthly readings from January 1973 to November 2026 inclusive. Preserve the 11 December 2026 file version downloaded on 21 December. Ignore the overall GZ spread and published probability. The [Board note](https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/recession-risk-and-the-excess-bond-premium-20160408.html) describes a different outcome and an in-sample exercise.
- The current file has observation dates only. No complete monthly first-release archive was verified in the Board materials or ALFRED search. This is a reconstruction on revised data. Full-sample estimation of the published input can embed hindsight even if forecast training is chronological. **Do not interpret a pass as evidence of real-time reliability.**
- At the end of month M use EBP for M−1, a modeled availability assumption. Separately repeat using M−2 with its own training, leaving evaluation origins unchanged. Neither lag can restore vintage values. Preserve each new release as issued before prospective evaluation.
- Verify peaks and troughs against the [NBER chronology](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions) and [announcements](https://www.nber.org/research/business-cycle-dating/business-cycle-dating-committee-announcements). A peak month is the final expansion month. The first subsequent month is onset. Treat turns before the committee began in 1978 as known history by 1984.

## Outcome and forecast

For every month M, including months during existing downturns, label one if an onset falls from M+1 through M+12 inclusive. A recession already underway is insufficient. Do not select months using hindsight about the cycle. Positive windows starting at different origins can cover the same onset.

Start evaluation in January 1984, the first full year after the NBER announced the November 1982 trough. Use all 503 monthly origins through November 2025, the latest with twelve complete subsequent months in the snapshot. Evaluate by origin in 1984–92, 1993–2002, 2003–12 and January 2013–November 2025. By including the latest history, avoid ending every test at a contraction. Treat windows ending after April 2020 as provisional under the current chronology. Separately report the 424 windows entirely through the last announced trough, the remaining 79, and origins from May 2016 after the paper. The settled-only view covers only two eligible early warnings before the March 2020 onset.

At each origin fit on all earlier origins with an available lagged input and a complete subsequent twelve months ending no later than the last NBER turning point announced by M. Only announced turns determine training outcomes. A forecast from February 1973 is the first eligible primary training observation. This conservative rule delays both positive and negative labels and can leave a stale base rate during long expansions. Use an intercept and one EBP coefficient in an unpenalized maximum-likelihood probit, refitting whenever training changes. No other predictor. Compare with recession-onset frequency on the exact same training pairs. Use the CURVE-01 numerical routines only, with no yield data or model outputs.

## Assessment

Primary skill is 1 − pooled mean squared probability error divided by the matching baseline error. All months have equal weight. Resample paired losses in 24-month circular blocks within each evaluation period. Truncate the final block to length. Use PCG64 seed 3107 with 5,000 replicates in period, segment, replicate order. Compute the linear 2.5% and 97.5% quantiles conditional on fitted predictions. Drop and count zero-denominator samples. Undefined ratios are null.

1. Stop on input, coverage, pairing or fit failure. Require at least 100 training origins and two distinct training onsets per fit, four distinct evaluation onsets, 36 positive and 120 negative months, nonzero baseline error in each period and 4,950 valid resamples. Otherwise inconclusive. These practical minima cannot guarantee power.
2. Promising retrospectively only if pooled skill is at least 1%, lower interval bound above zero, positive skill in at least three periods and higher average forecasts ahead of onsets than on other dates.
3. Reject for the stated minimum if the upper limit is below 1%. Otherwise inconclusive. No secondary test can override the decision.

Report calibration in probability bands below 10%, 10–<20%, 20–<40% and 40% or more. Exclude each onset’s twelve positive months in turn without retraining and recompute skill. The separate warning diagnostic uses EBP at or above the 90th percentile of eligible training readings, linear interpolation. Count true and false alert months, precision, recall, false-positive rate, distinct contiguous runs and runs with at least one hit. For every onset show whether it received a warning and the earliest lead among warnings within the preceding twelve months. Do not equate overlapping warnings with independent events.

Freeze hashes, implementation and tests before scoring. Keep the local source snapshot and monthly audit outside Git. Save the aggregate result even when weak. Reuse matching trials.
