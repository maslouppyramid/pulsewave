# SPY direction study · DIR-SPY-001 v1

**Inconclusive for direction over 20 sessions.** The forecast based on SPY's position relative to its 200-session moving average reduced probability error by 0.0665% against the historical up rate. The minimum was 1%. The 95% block bootstrap interval ran from −1.63% to +1.85%, spanning both deterioration and a useful improvement. Two of four evaluation periods improved. No change to the platform or any investment rule follows from this study.

[Framework](MACRO_RESEARCH_FRAMEWORK.md) · [Specification](MARKET_DIRECTION_SPEC.md) · [Frozen plan](../backend/research/registry/market/DIR-SPY-001-v1.plan.json) · [Aggregate scorecard](../backend/research/registry/market/DIR-SPY-001-v1.result.json)

## Why hit rate is misleading

On all 3,428 eligible forecast dates, both the conditional and unconditional estimates exceeded 50%. Both classified every observation as up. That produced 67.85% accuracy, identical to always predicting a gain, and 50% balanced accuracy. The Brier scores were 0.220651 for the indicator and 0.220798 for the baseline. Lower is better.

| Price at forecast close | Dates | Average baseline probability | Average indicator probability | Observed positive | Median absolute move |
|---|---:|---:|---:|---:|---:|
| At or above average | 2,920 | 63.51% | 66.48% | 68.12% | 2.30% |
| Below average | 508 | 64.21% | 56.58% | 66.34% | 5.33% |

Below the average, the indicator underestimated the up frequency by nearly ten percentage points. The price could still rise substantially. The two baseline probabilities differ because the proportions of dates in each evaluation period differ by state.

## Three distinct outcomes

Numbers are relative error reductions against forecasts made using all eligible historical observations. Positive means improvement. Direction uses squared probability error. The other two columns use mean absolute error in percentage points, forecasting the signed return and its absolute size with historical medians.

| Sessions | Rolling dates | Disjoint dates | Direction | Signed return | Absolute move |
|---|---:|---:|---:|---:|---:|
| 5 | 3,488 | 699 | +0.05% | +0.02% | +6.56% |
| **20** | **3,428** | **173** | **+0.07%** | −0.73% | +7.54% |
| 63 | 3,256 | 52 | +1.07% | −0.92% | +4.47% |
| 126 | 3,004 | 24 | +0.29% | −1.63% | −4.22% |
| 252 | 2,500 | 10 | −0.09% | −1.60% | −9.93% |

The 63-session probability result changed sign on disjoint windows. The longest two horizons are descriptive. The only primary outcome was 20-session probability skill. All secondary results are exploratory and share market history.

## Stability of the primary result and the move-size lead

| Period | Direction skill | Absolute move skill |
|---|---:|---:|
| 2013–2016 | −0.57% | +8.62% |
| 2017–2020 | +0.30% | +5.19% |
| 2021–2023 | +0.83% | +9.83% |
| 2024–11 Dec 2026 | −0.18% | +7.17% |
| Disjoint 20-session windows pooled | +0.06% | +11.28% |

The mean error in estimating absolute 20-session moves fell from 1.950 to 1.802 percentage points. The nominal interval for relative improvement was +4.93% to +10.19%. This was one of fourteen secondary comparisons, without multiplicity adjustment. An absolute move can go either way. It is neither an intraperiod drawdown nor realized volatility.

**Next hypothesis.** Does this same single indicator reduce mean absolute error when forecasting move size over 20 sessions on previously unseen observations? Register a new primary claim, minimum useful improvement and independent evidence before testing. Do not recycle this sample as confirmation.

## Run record

- The input was one checksum-verified SPY series from 3 Jan 2006 to 11 Dec 2026. Use the adjusted open after each signal and adjusted close on the Hth following session. Historical adjustment vintages may differ from what was known in real time.
- Fit on 2006–2012 initially, then expand once per period using only outcomes mature by its start. Each test outcome ends within its period. Each state cleared the 50-date training requirement in all blocks. No fallback was used.
- Resample paired errors within periods in circular blocks of max(63, H) sessions. All 5,000 samples were valid for the primary test. Calendar-ordered, non-overlapping sensitivity samples start at the first origin in each block. The uncertainty interval is conditional on the fitted forecasts.
- Plan commit dfd6122, engine f5a2a4e. The private audit contains 15,676 rows and is excluded from Git. A separate calculation verified each origin, endpoint, state, probability, median and error, plus all 15 resampling intervals. No Package or other ticker data entered the run.
- Run `python -m backend.research.direction_study` from the repository root in the pinned environment with the registered SPY snapshot. An existing result with the same identity is reused. The immutable plan and aggregate result contain the fingerprints. Keep future studies in the [macro ledger](../backend/research/registry/market/ledger.jsonl).
