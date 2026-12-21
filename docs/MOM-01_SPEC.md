# MOM-01 v1 · Twelve-month momentum and next-month SPY gains

[Research queue](MACRO_RESEARCH_MASTER_PLAN.md#mom-01) · [Framework](MACRO_RESEARCH_FRAMEWORK.md)

One predeclared SPY-only development trial. Does conditioning on the sign of the past 12 calendar months of adjusted price change reduce next-month probability error? Momentum specifically implies a higher gain frequency after a positive year. The archive has been explored in earlier research. Do not tune, combine signals, read holdout data, simulate trades or change the platform.

## Calendar and information

- Check the archived Tiingo SPY hash and every adjusted open and close against the 5,269 ordered XNYS sessions from 3 Jan 2006 through 11 Dec 2026. Require finite positive values and full session coverage. Calendar boundaries use the actual first and last sessions, including short sessions. No forward filling. Verify month completeness against an exchange schedule extending through 31 December. Omit partial December 2026.
- After the last close of month M, compare that adjusted close with the last adjusted close of M minus 12 calendar months. Positive means strictly higher. Flat belongs with negative in the nonpositive group. Use no cash hurdle, skipped month, return size or second input.
- Outcome equals one for a strictly positive return from the first adjusted open of M+1 through its last adjusted close. Flat counts as zero. Exclude the overnight move before entry. Each outcome is a full, disjoint calendar month. First signal January 2007, first outcome February 2007. Adjusted prices may have been revised since the forecast dates.
- Refit monthly at the signal close. Use all earlier forecast pairs with outcomes completed by that close, including the month just ended. Never use the month being predicted. The benchmark is the fraction positive over that training set. The candidate is the fraction positive among training pairs in the current signal state. If either training group has fewer than 12 dates, mark unsupported and use the benchmark for that month. No smoothing, parameter search or fitted cutoffs.
- Begin with 71 completed training pairs through December 2012. Evaluate 167 forecasts by **outcome month** across 2013–16, 2017–20, 2021–23 and January 2024–November 2026 (48, 48, 36, 35). Periods measure stability, with no reset of training history.

## Score and decision order

Primary Brier skill equals 1 minus candidate mean squared probability error divided by benchmark mean squared probability error, pooling months equally. A 1% improvement means 1% less error. Report both errors, state counts, actual frequencies, average forecasts and calibration by period and state.

The outcome months do not overlap, but trailing signals do. Draw 5,000 paired circular block bootstrap samples from monthly errors within each period. Use consecutive 12-month blocks truncated to the period length on the last draw. PCG64 seed 3104, draws in period, segment, replicate order. Recompute the pooled ratio and take linear 2.5% and 97.5% quantiles, conditional on fitted forecasts. Omit and count samples with zero baseline error. Undefined ratios are null.

1. Stop on invalid data, dates or pairing. Require full training support, at least 20 evaluation observations and three distinct runs in each state, both outcomes overall, positive baseline error in each period and at least 4,950 valid resamples. Otherwise inconclusive. Count maximal contiguous sequences across the full sample without splitting at period boundaries. These monthly minimums guard against very sparse data and are not a power guarantee.
2. Promising only if skill is at least 1%, the lower bound is positive, at least three of four periods improve and the observed up frequency after a positive year exceeds that after a nonpositive year.
3. If the interval upper bound is below 1%, reject for the stated minimum. Otherwise inconclusive. Rejection concerns this exact forecast and threshold. Even a promising development result needs an independently registered test on unseen months.

Secondary diagnostics only. For probability forecasts, call a gain above 50% and a non-gain otherwise. Compare accuracy and balanced accuracy with always up and with the literal rule that predicts a gain exactly when the trailing year is positive. Report counts, the gain-rate difference between groups and sensitivity to omitting each calendar year from scoring without refitting. No secondary comparison changes the verdict.

Record the plan, engine revision and tests before evaluation. Keep monthly estimates and outcomes in the private audit. Publish aggregates, errors and limitations. Reuse a matching run.
