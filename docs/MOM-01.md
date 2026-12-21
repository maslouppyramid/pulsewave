# MOM-01 · Does a positive year predict a positive month?

**Inconclusive. Keep the 12-month sign out of directional alerts.** It increased probability error in every evaluation period. Only 17 months followed a flat or negative year, below the preregistered minimum of 20. This finding applies to one US equity ETF and one forecast horizon.

[Specification](MOM-01_SPEC.md) · [Frozen plan](../backend/research/registry/market/MOM-01-v1.plan.json) · [Aggregate results](../backend/research/registry/market/MOM-01-v1.result.json) · [Research plan](MACRO_RESEARCH_MASTER_PLAN.md#mom-01)

## What happened next?

At each month-end, compare SPY’s adjusted close with the close 12 calendar months earlier. A gain requires the next month’s last adjusted close to exceed its first adjusted open. The estimates below were refitted each month, using only outcomes completed by the signal close.

| Prior 12 months | Months | Next month up | Observed | Average momentum forecast | Average baseline |
|---|---:|---:|---:|---:|---:|
| Positive | 150 | 105 | 70.00% | 66.40% | 65.86% |
| Flat or negative | 17 | 12 | 70.59% | 63.88% | 66.06% |
| All | 167 | 117 | 70.06% | 66.15% | 65.88% |

The observed difference was −0.59 percentage points. Changing one outcome in the smaller group shifts its rate by 5.88 points. The small difference provides little basis for either continuation or reversal. Eleven of the 17 observations came from 2021–23. The most recent period had none.

## Did the forecast improve?

The baseline estimates the historical frequency of a gain over all prior months. Momentum uses the same estimate within the current state. The baseline Brier error was 0.214834 and the momentum error was 0.215602. Lower is better.

| Outcome period | Months | After positive year | After flat or negative year | Relative error reduction |
|---|---:|---:|---:|---:|
| 2013–16 | 48 | 45 | 3 | −0.47% |
| 2017–20 | 48 | 45 | 3 | −0.28% |
| 2021–23 | 36 | 25 | 11 | −0.61% |
| Jan 2024–Nov 2026 | 35 | 35 | 0 | −0.01% |
| All | 167 | 150 | 17 | **−0.36%** |

The 95% interval for error reduction was −0.88% to +0.15%. Although even its upper bound fell short of the 1% target, the sample requirement takes precedence over rejection. No period improved, compared with three required. Omitting each calendar year in turn without refitting left skill negative throughout, from −0.47% to −0.14%.

## Why the headline accuracy can mislead

Both probability estimates always exceeded 50%. Calling a gain on that basis produced exactly the same calls as always predicting up, with 117 correct predictions out of 167 (70.06%) and balanced accuracy of 50%.

A separate rule that simply repeated the prior year’s sign scored 110 of 167 (65.87%). Its 17 non-gain calls correctly identified five non-gains but missed twelve gains. It made seven fewer correct calls than always predicting up. This secondary diagnostic cannot change the probability test verdict.

## Audit and scope

- The checksum-verified adjusted SPY snapshot covers 5,269 XNYS sessions from 3 January 2006 to 11 December 2026. December 2026 was incomplete and excluded. The first 71 eligible outcomes from February 2007 through December 2012 initialized training. There were no fallback forecasts.
- Monthly outcome windows do not overlap. Prior-year signals share data. Positive observations formed six runs, nonpositive observations five. All 5,000 paired circular resamples used 12-month segments within evaluation periods. The interval is conditional on fitted forecasts and does not recover missing market regimes.
- A second calculation using decimal price comparisons, explicit calendar lookups and an alternate bootstrap implementation verified dates, states, probabilities, errors, classification counts, all year exclusions and the interval. In the private audit, outcome_month is a calendar month label. The endpoint column records the actual last trading session.
- Registration 19cdf94, implementation 96290bf. Run `python -m backend.research.momentum_study` from the repository root in the registered environment. Existing results are reused. Raw prices and per-month records remain private.
- Previously explored history and revised prices limit confirmation. This test says nothing about the profitability of diversified futures trend following, other lookbacks or other horizons. No Packages, holdout securities or allocation rules entered the study.

The next data preparation priority is [CURVE-01](MACRO_RESEARCH_MASTER_PLAN.md#curve-01), the 10-year minus 3-month Treasury yield spread and US recession status twelve months ahead. Verify historical coverage and recession announcement timing before registration.
