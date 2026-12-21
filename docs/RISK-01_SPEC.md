# RISK-01 v1 · Can SPY volatility improve a 20-session loss forecast?

One development trial follows [the roadmap](MACRO_RESEARCH_MASTER_PLAN.md) and [the original screen](../backend/research/registry/MARKET_3A_01.md) at commit 2e64c76. We know the historical group rates and instability. This is a new test of probability error on familiar history. No trading, additional predictors, other securities, holdout, optimization or automatic deployment.

## Information and scoring

- Use the fingerprinted Tiingo SPY adjusted open and close only, 5,269 XNYS sessions from 2006-01-03 to 2026-12-11. Stop on invalid, unordered, missing or changed inputs. Historical adjustments may differ from those known on the day.
- At close t take sample standard deviation of 20 log changes in adjusted closes, times 100√252. Elevated means strictly above the linearly interpolated 75th percentile of its preceding 252 values. Ties are ordinary. First valid origin has zero-based index 272. No filling.
- Event equals one if any adjusted close from t+1 through t+20 inclusive is at or below 95% of adjusted open at t+1. Record first hit offset, otherwise zero. No intraday lows. Require all 20 follow-up sessions even for early hits.
- Fit once before each 2013–16, 2017–20, 2021–23 and 2024–archive-end block on the expanding history from 2006. All training endpoints precede the block. Estimate raw historical event frequency by flag versus frequency across all training origins. Use baseline for both states if fewer than 50 training dates in either, marking the block unsupported. No use of evaluation rates in fitting. All evaluation windows start and finish inside their block. Require exact agreement with previous counts and event totals by state in each block. Investigate discrepancies before interpretation.
- Primary score is 1 minus the ratio of pooled Brier errors (mean squared probability errors), indicator over baseline. Positive means lower error. Report each period and observed versus forecast probabilities by flag. Disjoint sensitivity takes every 20th date from the first eligible origin in each period.
- Resample paired daily errors in circular 63-session segments within each block, truncating the final segment to length. Draw starts in period, segment, replicate order using PCG64 seed 3103, 5,000 replicates. Recompute the pooled ratio, then linear 2.5% and 97.5% quantiles. Condition on estimated forecasts. Zero baseline error gives undefined skill. Omit and count invalid draws. Undefined ratios or lead times are null.

## Warnings and dependence

Each elevated origin issues a warning even if yesterday was also elevated. Report true and false warnings, misses, correct quiet dates, warning frequency, precision, recall, false share of warnings and false positive rate among non-events. This diagnostic is separate from forecasting probabilities. No 50% decision threshold.

Within each block merge overlapping [t+1,t+20] windows of event-positive origins transitively. Two windows sharing a session merge, adjacent disjoint windows stay separate. These are distinct episodes under a fixed convention, with no guarantee of statistical independence. Long selloffs can merge and boundaries can split episodes.

The first breach is the earliest qualifying close across all member origins. A strict early warning requires an elevated member whose own 5% threshold is breached at that first close. Measure lead from the earliest such signal close to that breach in trading sessions. Also report episodes with a member warning at any point, including later hits. The median lead uses strict successes only. For a looser timing diagnostic count any elevated scored origin among the 20 sessions preceding first breach, even if its own entry never loses 5%. All diagnostics use eligible dates only. At block edges warning history can be incomplete.

For each episode exclude all scored origins whose forward windows touch its union, including negative outcomes. Recompute skill on the remaining fixed forecasts. This is a sensitivity check, with no refitting or new verdict.

## Predeclared decision order

1. Input or pairing integrity failure stops the run. Require 3,428 rolling and 173 disjoint origins. Reconcile with the parent. For adequate support require all four supported blocks with positive baseline error, 200 pooled dates per state, 40 disjoint windows, at least 12 distinct episodes overall with one in every block, and 4,950 valid draws. Otherwise inconclusive. Episode minimum is a guard against a few clusters, not a power calculation.
2. Promising only if pooled skill is at least 1%, lower interval bound above zero and positive skill in at least three blocks.
3. Reject for the stated minimum if the interval upper bound is below 1%. Otherwise inconclusive. Diagnostics cannot replace the primary result.

Freeze plan, implementation revision and tests before evaluation. Keep forecasts private and log the aggregate result, even on failure. Only a separate prospective test with precommitted evidence requirements could validate the claim.
