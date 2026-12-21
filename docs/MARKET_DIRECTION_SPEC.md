# PulseWave · Can one moving average improve a market forecast?

**Phase 3A.2 · DIR-SPY-001 v1 · Untested**

[Research framework](MACRO_RESEARCH_FRAMEWORK.md) · [Prior study and limitations](MARKET_3A_RESULTS.md)

## 1. One primary question

At the close of a US trading session, does knowing whether SPY closed at or above its 200-session simple moving average improve the estimated probability of a positive SPY return over the next **20 trading sessions**?

**Why start here?** The calculation is transparent, requires one series and has no fitted lookback. It sets a reproducible standard against which more complex methods can later compete. The 20-session horizon has substantially more historical windows than the longer horizons. Neither choice represents a finding about which indicator or horizon performs best.

**Prior exposure.** Earlier work examined SPY trend conditions, including the 200-day average. This study tests a different claim about probability forecast error. The available historical period has already been explored. Even a strong result can qualify only as promising.

## 2. Data and observation clock

| Item | Fixed definition |
|---|---|
| Market | SPY as a proxy for US large-cap equities. No other series enters the forecast |
| Input | Archived Tiingo daily adjusted open and adjusted close, 3 Jan 2006 through 11 Dec 2026 inclusive |
| Calendar | 5,269 distinct, ordered NYSE sessions checked against XNYS in exchange_calendars 4.13.4 |
| Timing | Issue after the close of session t. Reference the following session's open. All offsets count trading sessions |
| State | A if today's adjusted close is at least the simple mean of the last 200 adjusted closes including today. B otherwise |
| Forecast horizons | 5, **20 primary**, 63, 126 and 252 sessions. The lookback stays at 200 for every horizon |
| Input failure | During warmup return unknown. Stop on duplicate, missing, unordered, nonpositive or nonfinite required prices, calendar gaps or a hash mismatch. Resolve source issues before scoring |
| Snapshot identity | SHA-256 of the archived SPY JSON is `90fed8f9bb488193754d552faba2728b6edf3d704a0bedba614fd177d4d3360b` |

Use a consistent adjustment basis for both prices. Archive adjustments and corrections may differ from what was available historically. Record that limitation. For later forward confirmation, preserve as-issued forecasts and the data available when each forecast was made.

## 3. Outcome and forecasts

For horizon H, the signed return in percent is **100 × (adjusted close at t + H / adjusted open at t + 1 − 1)**. The first session counts. A five-session outcome begins at the next open and ends at the fifth subsequent close. A mid-window decline can coexist with a positive final return.

| Question | Outcome | Forecast using this indicator | Baseline |
|---|---|---|---|
| Direction | One for a strictly positive return, zero otherwise | Fraction positive among past observations in today's state | Fraction positive among all eligible past observations |
| Signed return | Return in percent | Historical median return in today's state | Historical median return across both states |
| Move size | Absolute return in percent | Historical median of absolute returns in today's state | Historical median absolute return across both states |

Estimate each horizon separately using only the training set for the relevant block. Use unweighted empirical frequencies and medians, without smoothing or fitted thresholds. For even counts use the mean of the two middle values. If either state has fewer than 50 eligible training dates, use the baseline for all three forecasts in that block and label the block unsupported. Keep those forecasts in the paired totals.

**Worked example with invented data.** If 600 of 1,000 training observations gained, the baseline probability is 60%. If 455 of 700 observations in state A gained, an A reading forecasts 65%. Following a gain, squared error is 0.1225 for the candidate and 0.1600 for the baseline. Following a flat or negative result, errors are 0.4225 and 0.3600. The more confident forecast pays a larger penalty when wrong.

The labels A and B describe the price position. Neither forces a bullish or bearish forecast. For the secondary classification table only, call a gain when the predicted probability is strictly greater than 50%. Report the difference from the baseline probability alongside the absolute forecast.

## 4. Chronological evaluation

The first 199 sessions supply warmup. Use 2006–2012 as initial training history. Refit once before each evaluation block using the expanding archive, then keep the estimates fixed until that block ends.

| Evaluation block | Training outcomes must be known by | Sessions | Maximum 20-session forecasts |
|---|---|---:|---:|
| 2013–2016 | Last close of 2012 | 1,008 | 988 |
| 2017–2020 | Last close of 2016 | 1,007 | 987 |
| 2021–2023 | Last close of 2020 | 753 | 733 |
| 2024–11 Dec 2026 | Last close of 2023 | 740 | 720 |

For training, include every warmed-up origin whose entire outcome has matured by the stated cutoff. Previously omitted boundary dates may enter later training once mature. For evaluation, both the forecast date and the entire outcome must fall inside the same block. Drop the last H origins of each block. Earlier prices may supply lookback history. A forecast cannot use the next open as an input.

### How much evidence can the archive support?

These are calendar limits calculated before testing. For a block of N sessions, at most N − H origins qualify. Starting with the first origin and taking every Hth origin gives at most floor((N − 1) / H) disjoint outcome windows. Add the counts across blocks.

| Horizon | Eligible origins at most | Disjoint windows at most | Role |
|---|---:|---:|---|
| 5 sessions | 3,488 | 699 | Exploratory |
| 20 sessions | 3,428 | 173 | Primary direction test |
| 63 sessions | 3,256 | 52 | Exploratory |
| 126 sessions | 3,004 | 24 | Descriptive only |
| 252 sessions | 2,500 | 10 | Descriptive only |

Disjoint windows can still be correlated. Two thousand five hundred rolling annual forecasts do not represent two thousand five hundred independent years.

## 5. Scorecard and decision rule

**One attempt.** One indicator definition, one lookback, one calibration method and one primary endpoint. Publish the complete five-horizon table for all three outcomes. The remaining fourteen comparisons are diagnostics. No grid search, threshold tuning, sign reversal, regime exclusions or selection of a replacement primary endpoint are allowed in this version.

1. **Primary metric.** For each forecast compute squared error between probability and binary outcome. Pool dates with equal weight. Compute Brier skill as 1 − mean candidate error / mean baseline error. A value of 0.01 means a 1% relative reduction in probability error. It does not mean one extra percentage point of correct calls.
2. **Probability diagnostics.** Report both Brier scores, skill, and average forecast versus observed up frequency by block and state. Also report up and non-up counts, raw and balanced accuracy, and the four classification counts versus both the historical-rate classifier and always-up. Mark metrics with a zero denominator unavailable.
3. **Magnitude diagnostics.** For signed and absolute returns separately, show median forecasts, observed medians, mean absolute errors in percentage points and relative error reduction versus baseline. Report the result even when the candidate loses.
4. **Uncertainty.** For each block draw contiguous circular sequences of paired candidate and baseline errors with replacement. Choose starting offsets uniformly, use length max(63, H), and trim the last sequence to the block's original size. Pool resampled blocks and recompute skill. Use 5,000 replicates, NumPy PCG64 seed 3102 reset per horizon, and the 2.5th and 97.5th percentiles with linear interpolation. Report invalid replicates. These intervals describe variation in historical forecast errors conditional on the fitted forecasts.
5. **Stability.** Show each block separately, the pooled score, and a sensitivity check using disjoint origins at offsets 0, H, 2H and so on from each block start. Never pick the best offset. Only the paired rolling score determines the primary verdict.

### Proposed minimums for the 20-session direction claim

Use this ordering. These are proposed research thresholds. Freeze them before calculating any performance results.

| Order | Condition | Verdict |
|---|---|---|
| 1 | Any unsupported block, incomplete paired coverage, fewer than 200 pooled development dates in either state, fewer than 40 disjoint outcomes overall, zero baseline error in any block, or fewer than 4,950 valid resamples | Inconclusive |
| 2 | Skill at least 0.01, interval lower bound above zero, and positive skill in at least three of the four blocks | Promising |
| 3 | Interval upper bound below 0.01 | Rejected for the stated minimum |
| 4 | All other cases | Inconclusive |

A data integrity failure invalidates a run before verdicts. Record and fix it transparently. The 1% floor rejects trivial improvements, the period check limits reliance on a single episode, and the sample minimums guard against sparse states. None guarantees adequate power. Validation requires a separately registered, unchanged test on genuinely unseen observations. No validation verdict is available from this archive alone.

## 6. Implementation handoff

At execution, write one immutable plan identifier before generating outcomes. Record the exact code revision, this specification's hash, data and calendar fingerprints, environment and seed. Search prior runs by those fields and link deliberate replications. Keep failed and inconclusive results. Do not import a Package evaluator, the earlier multi-indicator scoring routine or any development or holdout ticker data.

**Acceptance checks before scoring**

- Mutate all prices after a chosen origin. Earlier states, training estimates and forecasts must be identical. Changing the next open may change the outcome at that origin. It must leave the forecast at that origin unchanged.
- Check an exact average tie, a flat outcome, a holiday, a missing session, the warmup edge and every train/evaluation cutoff.
- Reconcile date counts to the table. Verify each training endpoint precedes the block and each evaluation endpoint stays inside it.
- Match the invented example by hand. Identical forecasts must give zero skill when baseline error is positive. Exercise the sparse-state fallback and every verdict branch.

**Return to the research ledger** with one row per origin and horizon in a private audit file. Include forecast date, block, training cutoff, state and counts, three candidate forecasts and baselines, endpoint, realized outcomes and errors. Save a public-safe aggregate scorecard, limitations and one next hypothesis. Keep raw series and individual observations private.

## 7. Candidate queue after the pilot

Each later family gets its own registered definition and independent scorecard. No other family is part of this run.

| Family | Standalone question |
|---|---|
| Absolute momentum | Does a positive trailing return change the probability of the next gain? |
| Market structure | Do higher highs and higher lows using only completed windows anticipate further gains? |
| Breakouts | Does a close outside the previous range predict continuation? |
| Trend strength | Does sustained directional movement predict the size of the next move? |
| Mean reversion | Does an unusually large deviation from trend predict a reversal? |
| Statistical trend | Does the slope of a fitted log-price trend improve directional forecasts? |

No composite score, industry overlay, position rule or Package interaction is included.
