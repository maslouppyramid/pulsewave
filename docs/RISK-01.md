# RISK-01 · SPY downside risk

**Inconclusive. Keep the volatility reading descriptive.** Elevated readings identified riskier dates in aggregate, yet the probabilities estimated from past data were unreliable across periods. Do not activate a Portfolio alert or trading rule.

[Registered specification](RISK-01_SPEC.md) · [Frozen plan](../backend/research/registry/market/RISK-01-v1.plan.json) · [Aggregate results](../backend/research/registry/market/RISK-01-v1.result.json) · [Earlier screen](MARKET_3A_RESULTS.md)

## Did the forecast improve?

Each signal was issued at the close. A loss required at least one of the next 20 closes to be 5% or more below the following session’s opening price. Recoveries still counted. The forecast used the historical rate for elevated or ordinary volatility, fitted before each evaluation period. The benchmark used all eligible historical dates.

- The probability forecast reduced mean squared error from 0.129104 to 0.127943, a relative improvement of **0.90%**. The development minimum was 1%. Two periods improved, short of the required three.
- The 95% paired block interval was **−3.04% to +4.52%**. It includes deterioration and a worthwhile improvement. All support checks passed. Under the frozen criteria the evidence is insufficient to declare success or rule out a 1% gain.
- On 173 non-overlapping windows, error increased by 0.15%. Removing each loss episode in turn, including every overlapping window, gave skill from −0.61% to +1.77%. One omission reversed the sign. These are sensitivity checks only.

| Period | Dates | Forecast when elevated | Observed when elevated | Observed when ordinary | Error reduction | Early warnings / episodes |
|---|---:|---:|---:|---:|---:|---:|
| 2013–16 | 988 | 40.31% | 6.64% | 7.10% | −4.07% | 1 / 6 |
| 2017–20 | 987 | 27.49% | 24.32% | 12.64% | +1.94% | 2 / 7 |
| 2021–23 | 733 | 26.57% | 45.03% | 12.28% | +6.89% | 1 / 6 |
| 2024–11 Dec 2026 | 720 | 29.54% | 16.00% | 13.27% | −2.67% | 0 / 6 |
| Pooled | 3,428 | 31.33% | 21.58% | 11.07% | +0.90% | 4 / 25 |

The ordinary forecast also overstated losses, averaging 17.49% versus 11.07% observed. Early in the test, high crisis-era training rates carried into a calmer period. In 2021–23 the elevated forecast underestimated risk. The historical difference between states cannot be used directly as a calibrated forecast.

## Could an investor have relied on the warning?

| At signal close | Loss within 20 sessions | No loss | All dates |
|---|---:|---:|---:|
| Elevated | 188 | 683 | 871 |
| Ordinary | 283 | 2,274 | 2,557 |

The flag was on for 25.41% of eligible dates. Of flagged dates, **78.42% had no qualifying loss**. Of dates without losses, 23.10% were flagged. The flag captured 39.92% of the 471 loss windows. Consecutive dates can refer to the same decline.

Merging overlapping positive windows within periods produced **25 episodes**. Four received a warning whose own 5% threshold was reached at the first qualifying close. The four leads were 14, 5, 10 and 16 sessions, a median of 12 among successes only. The other 21 lacked that strict warning. A looser measure found an elevated reading in the preceding 20 sessions for 11 episodes regardless of the entry price. In 12 episodes some elevated origin eventually experienced a loss, potentially after the first breach. These definitions answer different questions. Episode counts depend on grouping, and block boundaries can split a selloff or limit warning history.

## Record and limits

The earlier study had already examined these dates. This test uses previously known group counts for reconciliation only. All four periods match. The private archive spans 5,269 SPY sessions from 3 Jan 2006 through 11 Dec 2026. Revisions and adjusted historical prices may differ from as-issued data. No other ticker, holdout, strategy or trading result entered the calculation.

The interval uses 5,000 valid 63-session circular resamples within periods conditional on the fitted forecasts. A separate calculation using sample standard deviations, inclusive quartiles and direct resampling verified all 3,428 rolling forecasts, the interval, episode counts, lead times and 25 exclusions. The spec was frozen in b57bb87 and the engine in b136cf5. Use `python -m backend.research.risk_study` from the repository root. A matching recorded run is reused. Keep the per-date audit private.

Next independent question in the [master plan](MACRO_RESEARCH_MASTER_PLAN.md) is MOM-01. Does the sign of SPY’s prior 12-month return improve the probability forecast of a gain next month? Preserve RISK-01 without tuning its threshold on these observations.
