# Standalone macro research · ranks 6–18

[Protocol](MACRO_BATCH_SPEC.md) · [Source fingerprints](../backend/research/registry/market/MACRO-BATCH-v1.plan.json) · [Results by period and state](../backend/research/registry/market/MACRO-BATCH-v1.result.json) · [Roadmap](MACRO_RESEARCH_MASTER_PLAN.md)

**No new indicator cleared the development criteria.** Across 29,032 paired forecasts, four tests ruled out the requested 1% minimum, three were inconclusive and six were exploratory. The count includes overlapping windows and different targets. Positive skill means less error than the stated reference. Comparing scores across different outcomes would be misleading.

Manufacturing orders merit follow-up. The latest growth rate was a weak benchmark for industrial production. The historical median was almost as accurate as the orders forecast and more accurate than financial conditions. For stock–Treasury correlation, the latest reading beat the fitted model.

| Study | Forecasts | Disjoint | Error | Reference | Skill | Adjusted interval | Better periods | Decision |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| [BREADTH-01](#breadth-01) | 11,783 | 536 | 0.2323 | 0.2320 | -0.14% | -0.50% to +0.23% | 1/4 | Exploratory |
| [FCI-01](#fci-01) | 38 | 19 | 1.3097 | 1.9625 | +33.26% | -18.80% to +72.24% | 4/4 | Inconclusive |
| [ORDERS-01](#orders-01) | 115 | 23 | 1.3036 | 2.0276 | +35.71% | +7.29% to +62.28% | 4/4 | Inconclusive |
| [INFL-01](#infl-01) | 246 | 62 | 0.9048 | 0.7089 | -27.64% | -52.98% to -4.87% | 0/4 | Rejected for 1% |
| [BOND-01](#bond-01) | 3,419 | 54 | 0.2585 | 0.3083 | +16.17% | +4.58% to +24.83% | 2/4 | Inconclusive |
| [POLICY-01](#policy-01) | 29 | 29 | 0.1358 | 0.1896 | +28.39% | -7392.58% to +80.10% | 3/4 | Exploratory |
| [HY-01](#hy-01) | 25 | 13 | 0.2778 | 0.2680 | -3.68% | -19.63% to +10.53% | 2/4 | Exploratory |
| [VALUE-01](#value-01) | 1,158 | 10 | 4.5162 | 4.7297 | +4.51% | -16.51% to +24.72% | 2/4 | Exploratory |
| [PUT-01](#put-01) | 1,198 | 200 | 0.2400 | 0.2408 | +0.33% | -1.39% to +2.09% | 2/4 | Exploratory |
| [COT-01](#cot-01) | 542 | 110 | 0.1149 | 0.1142 | -0.64% | -1.79% to +0.38% | 1/4 | Exploratory |
| [BREAK-01](#break-01) | 3,488 | 167 | 0.2195 | 0.2192 | -0.17% | -0.67% to +0.36% | 2/4 | Rejected for 1% |
| [STRUCT-01](#struct-01) | 3,488 | 167 | 0.2191 | 0.2188 | -0.12% | -0.80% to +0.45% | 2/4 | Rejected for 1% |
| [REV-01](#rev-01) | 3,503 | 584 | 0.2403 | 0.2402 | -0.03% | -0.45% to +0.36% | 3/4 | Rejected for 1% |

A rejection concerns the specific rule and minimum, not the entire indicator family. The six exploratory rows include two substitutes. BREADTH measures industry participation. POLICY uses SOFR options. Neither settles the original question. Intervals use 5,000 paired block resamples per study with Bonferroni adjustment across 13 studies. Extreme bounds are approximate. Full precision, state calibration and coverage are in the linked JSON.

## Checks after scoring

Excluding observations whose origin-to-publication interval touched 2020 left 99 orders forecasts. Error was 0.732 growth points versus 1.011 for persistence and 0.745 for the median. For 32 financial conditions forecasts it was 0.707 versus 0.767 and 0.651. These additional checks are descriptive only.

## Individual results

### BREADTH-01

**Industry participation · Exploratory.** More than half of 49 industries gain over 20 sessions. Historical majority frequency is the comparator. Errors are in squared probability.

The industry proxy raised error by 0.14%. Equal weighting within industries reduced it by 0.35%. Neither result answers the stock-level question. The private development set contains 80 selected equities and 10 ETFs with no dated membership or exit ledger. The French industry series uses next close instead of next open.

Origins from 1980-01-02 through 2026-10-01. Nonoverlapping skill -0.33%. Marginal 95% interval -0.38% to +0.11%. Largest miss on 2022-01-03.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 1980-01 – 1991-12 | 3034 | 0.2393 | 0.2385 | -0.33% |
| 1992-01 – 2003-12 | 3026 | 0.2306 | 0.2310 | +0.17% |
| 2004-01 – 2015-12 | 3021 | 0.2338 | 0.2332 | -0.23% |
| 2016-01 – 2026-10 | 2702 | 0.2248 | 0.2244 | -0.15% |

Obtain historical membership, adjusted opens, corporate actions and exit proceeds before the stock-level test.

### FCI-01

**Financial conditions · Inconclusive.** Next quarter’s industrial production growth. Repeat latest published quarterly growth is the comparator. Errors are in growth points.

Error fell 33.26% against persistence but was 5.20% higher than simply forecasting the historical median. Only 19 nonoverlapping cases qualified. The less restrictive state occurred only ten times across two periods. The series includes market inputs and is revised.

Origins from 2017-03-31 through 2026-06-30. Nonoverlapping skill +33.12%. Marginal 95% interval -6.09% to +62.98%. Largest miss on 2020-03-31.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 2017-03 – 2018-12 | 8 | 0.5638 | 0.7289 | +22.65% |
| 2019-03 – 2021-12 | 12 | 2.9177 | 4.5577 | +35.98% |
| 2022-03 – 2023-12 | 8 | 0.7383 | 0.8229 | +10.28% |
| 2024-03 – 2026-06 | 10 | 0.4340 | 0.7468 | +41.88% |

Collect more distinct quarters in both states. Retain the historical median as a control.

### ORDERS-01

**Manufacturing orders · Inconclusive.** Industrial production growth over the next three full months. Repeat latest published three-month growth is the comparator. Errors are in growth points.

The forecast beat persistence in all four periods by 35.71% overall. Its advantage over the historical median was only 0.95%. There were 23 nonoverlapping cases. The ALFRED orders archive starts in 2011. Overlapping monthly forecasts provide limited independent evidence.

Origins from 2017-01-06 through 2026-08-04. Nonoverlapping skill +38.41%. Marginal 95% interval +12.66% to +55.43%. Largest miss on 2020-02-04.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 2017-01 – 2018-12 | 24 | 0.7252 | 0.9390 | +22.78% |
| 2019-02 – 2021-12 | 36 | 2.6592 | 4.2652 | +37.65% |
| 2022-01 – 2023-12 | 24 | 0.8765 | 1.2449 | +29.59% |
| 2024-01 – 2026-08 | 31 | 0.5077 | 0.8776 | +42.15% |

Track subsequent first releases unchanged against both benchmarks.

### INFL-01

**Core inflation · Rejected for 1%.** Annualized core PCE growth over the next three months. Trailing 12-month inflation is the comparator. Errors are in annualized inflation points.

Extrapolating three months of inflation raised absolute error by 27.64%. The trailing year won in every period. The result applies to direct extrapolation. It does not measure the usefulness of reporting the latest inflation rate.

Origins from 2006-01-30 through 2026-08-26. Nonoverlapping skill -29.82%. Marginal 95% interval -44.75% to -12.39%. Largest miss on 2020-06-26.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 2006-01 – 2010-12 | 60 | 0.8145 | 0.6107 | -33.38% |
| 2011-01 – 2015-12 | 60 | 0.5386 | 0.4745 | -13.51% |
| 2016-02 – 2020-12 | 59 | 1.0473 | 0.7116 | -47.17% |
| 2021-01 – 2026-08 | 67 | 1.1882 | 1.0043 | -18.31% |

Retain the trailing year as a reference for future independent hypotheses.

### BOND-01

**Stocks and Treasuries · Inconclusive.** Correlation of stock and Treasury returns over 63 sessions. Historical median correlation is the comparator. Errors are in correlation units.

Error fell 16.17% against the median. Simply carrying forward the latest correlation did better, with 0.2424 absolute error versus 0.2585. The model lost in the first two periods. A fitted 10-year zero-coupon Treasury rolls at each common close. Market clocks differ. The lowest correlation group appeared in only two periods.

Origins from 2013-01-02 through 2026-09-10. Nonoverlapping skill +17.34%. Marginal 95% interval +8.62% to +22.42%. Largest miss on 2026-03-06.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 2013-01 – 2016-12 | 1000 | 0.2223 | 0.2059 | -7.97% |
| 2017-01 – 2020-12 | 1000 | 0.1557 | 0.1504 | -3.55% |
| 2021-01 – 2023-12 | 748 | 0.3771 | 0.4912 | +23.24% |
| 2024-01 – 2026-09 | 671 | 0.3333 | 0.4924 | +32.31% |

Use unchanged correlation as the main comparator in a future independent sample.

### POLICY-01

**Policy expectations · Exploratory.** Lower upper target bound by the next scheduled Fed decision. Historical cut frequency at the same lead is the comparator. Errors are in squared probability.

The SOFR proxy reduced error by 28.39%, but averaged 37.60% odds against 20.69% observed. Six cuts occurred in two runs. The interval is unstable because some bootstrap samples have almost zero baseline error. Atlanta Fed SOFR options cover a future rate window. Their odds differ from meeting-specific Fed funds futures. Historical calendars were reconstructed.

Origins from 2023-04-04 through 2026-09-30. Nonoverlapping skill +28.39%. Marginal 95% interval -186.94% to +70.61%. Largest miss on 2024-01-02.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 2023-04 – 2023-11 | 6 | 0.0170 | 0.0009 | -1766.88% |
| 2024-01 – 2024-12 | 9 | 0.2326 | 0.3101 | +25.00% |
| 2025-02 – 2025-12 | 8 | 0.2149 | 0.3336 | +35.57% |
| 2026-02 – 2026-09 | 6 | 0.0037 | 0.0054 | +30.67% |

Acquire dated FedWatch probabilities or licensed Fed funds settlements and calendars as published.

### HY-01

**High-yield spreads · Exploratory.** Wider US high-yield spread at the next month-end. Historical widening frequency is the comparator. Errors are in squared probability.

Error increased 3.68%. Median change forecasts missed by 23.70 basis points on average versus 22.16 for zero change. Only 25 test forecasts fit the three-year public history. Availability was modeled with a seven-day lag. ICE observations are excluded from distribution.

Origins from 2024-11-07 through 2026-11-07. Nonoverlapping skill +3.20%. Marginal 95% interval -15.03% to +7.03%. Largest miss on 2024-12-07.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 2024-11 – 2024-12 | 2 | 0.3368 | 0.2793 | -20.58% |
| 2025-01 – 2025-06 | 6 | 0.3024 | 0.2704 | -11.86% |
| 2025-07 – 2025-12 | 6 | 0.2242 | 0.2246 | +0.20% |
| 2026-01 – 2026-11 | 11 | 0.2829 | 0.2882 | +1.84% |

Verify licensed multi-cycle history and publication times before interpreting the result.

### VALUE-01

**Long-run valuation · Exploratory.** Annualized real equity total return over ten years. Historical median ten-year real return is the comparator. Errors are in annualized real return points.

Median returns were 10.59% in the lowest valuation group and 5.00% in the highest. Forecast error fell 4.51%, with only ten nonoverlapping decades. Historical prices, dividends and earnings include interpolation and revisions. The six-month lag does not reconstruct original publications.

Origins from 1920-01-01 through 2016-06-01. Nonoverlapping skill +8.68%. Marginal 95% interval -10.11% to +18.84%. Largest miss on 1920-05-01.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 1920-01 – 1944-12 | 300 | 4.0631 | 3.7377 | -8.70% |
| 1945-01 – 1969-12 | 300 | 5.4592 | 6.2863 | +13.16% |
| 1970-01 – 1994-12 | 300 | 4.2594 | 4.9182 | +13.40% |
| 1995-01 – 2016-06 | 258 | 4.2453 | 3.8541 | -10.15% |

Verify original earnings vintages and historical accounting changes. Keep this separate from short-term timing.

### PUT-01

**Equity put/call ratio · Exploratory.** Positive SPY return over five sessions. Historical gain frequency is the comparator. Errors are in squared probability.

Error fell 0.33%, then rose 0.34% with one more session of delay. Higher ratios coincided with more gains, opposite to the hypothesis. Cboe changed equity coverage in June 2012. The available file ends in October 2019. The recent short-dated options era is missing.

Origins from 2015-01-02 through 2019-10-04. Nonoverlapping skill -1.34%. Marginal 95% interval -0.83% to +1.49%. Largest miss on 2015-01-07.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 2015-01 – 2015-12 | 252 | 0.2543 | 0.2518 | -1.02% |
| 2016-01 – 2016-12 | 252 | 0.2368 | 0.2394 | +1.09% |
| 2017-01 – 2017-12 | 251 | 0.2212 | 0.2204 | -0.36% |
| 2018-01 – 2019-10 | 443 | 0.2444 | 0.2470 | +1.05% |

Obtain consistent exchange data and publication times covering the newer regime.

### COT-01

**Futures positioning · Exploratory.** SPY closes at least 5% below the entry open within four weeks. Historical loss frequency is the comparator. Errors are in squared probability.

Error rose 0.64% with the modeled Friday release and 0.78% with one extra week of delay. The 70 positive windows formed 28 runs. CFTC report dates identify positions. Historical publication dates were approximated, disrupted periods excluded and the sample stopped at 2024 positions.

Origins from 2014-01-03 through 2025-01-03. Nonoverlapping skill -0.77%. Marginal 95% interval -1.39% to +0.06%. Largest miss on 2018-01-12.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 2014-01 – 2016-12 | 157 | 0.0713 | 0.0712 | -0.11% |
| 2017-01 – 2019-12 | 138 | 0.1077 | 0.1050 | -2.56% |
| 2020-01 – 2022-12 | 156 | 0.1893 | 0.1890 | -0.17% |
| 2023-04 – 2025-01 | 91 | 0.0734 | 0.0738 | +0.54% |

Recover actual publication dates and reconcile the newer release convention.

### BREAK-01

**63-session breakout · Rejected for 1%.** Positive SPY return over 20 sessions. Historical gain frequency is the comparator. Errors are in squared probability.

Across 307 breakout runs, 67.3% of flagged dates were followed by gains versus 68.6% of other dates. The forecast missed the 1% improvement requirement. Successive breakout days often share most of their future returns.

Origins from 2013-01-02 through 2026-11-12. Nonoverlapping skill +0.37%. Marginal 95% interval -0.51% to +0.18%. Largest miss on 2014-02-27.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 2013-01 – 2016-12 | 1008 | 0.2259 | 0.2246 | -0.58% |
| 2017-01 – 2020-12 | 1007 | 0.2037 | 0.2035 | -0.08% |
| 2021-01 – 2023-12 | 753 | 0.2372 | 0.2373 | +0.03% |
| 2024-01 – 2026-11 | 720 | 0.2144 | 0.2145 | +0.05% |

Archive this window. Avoid optimizing another lookback on these dates.

### STRUCT-01

**Higher highs and lows · Rejected for 1%.** Positive SPY return over 20 sessions. Historical gain frequency is the comparator. Errors are in squared probability.

Gains followed 64.7% of rising structures versus 71.4% otherwise. The forecast failed to improve on historical frequency. Strict two-sided swings require two sessions to confirm. The result applies to this convention.

Origins from 2013-01-02 through 2026-11-12. Nonoverlapping skill +0.23%. Marginal 95% interval -0.55% to +0.30%. Largest miss on 2026-01-21.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 2013-01 – 2016-12 | 1008 | 0.2251 | 0.2241 | -0.42% |
| 2017-01 – 2020-12 | 1007 | 0.2034 | 0.2029 | -0.25% |
| 2021-01 – 2023-12 | 753 | 0.2370 | 0.2374 | +0.19% |
| 2024-01 – 2026-11 | 720 | 0.2141 | 0.2143 | +0.11% |

Archive the tested definition. Keep visual swing labels separate from forecasts.

### REV-01

**Short-term reversal · Rejected for 1%.** Positive SPY return over five sessions. Historical gain frequency is the comparator. Errors are in squared probability.

A gain followed 61.9% of nonpositive weeks versus 59.6% of positive weeks. The difference did not improve probability forecasts overall. The small historical separation cannot establish a tradable opportunity.

Origins from 2013-01-02 through 2026-12-04. Nonoverlapping skill -0.35%. Marginal 95% interval -0.31% to +0.24%. Largest miss on 2022-01-06.

| Origin years | Count | Forecast error | Reference error | Skill |
|---|---:|---:|---:|---:|
| 2013-01 – 2016-12 | 1008 | 0.2412 | 0.2416 | +0.14% |
| 2017-01 – 2020-12 | 1007 | 0.2360 | 0.2351 | -0.38% |
| 2021-01 – 2023-12 | 753 | 0.2459 | 0.2459 | +0.00% |
| 2024-01 – 2026-12 | 735 | 0.2392 | 0.2396 | +0.18% |

Archive the standalone five-session rule.

## Data and replication

Inputs came from [ALFRED](https://alfred.stlouisfed.org/), the [Fed fitted yield curve](https://www.federalreserve.gov/data/nominal-yield-curve.htm), [French industry portfolios](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_49_ind_port.html), [Atlanta Fed](https://www.atlantafed.org/cenfis/market-probability-tracker), [FOMC](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm), [CFTC](https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm), [Cboe](https://www.cboe.com/us/options/market_statistics/historical_data/), [Shiller data mirror](https://github.com/datasets/s-and-p-500) and the private SPY snapshot. The 920 vintage columns include 347 industrial production, 318 core PCE, 192 orders and 63 quarter-selected NFCI releases. Missing software returns on 11 March 1971 removed 71 training windows. Forecasts omit incomplete targets, unavailable inputs and warmup. No constituent holdout prices were accessed.

Protocol 87b0608 and first engine 91b4f1d. Initial results remain in b02372e. Revision fa65dda corrects the direction label for the policy diagnostic. All forecasts, scores, intervals and decisions were unchanged. The original batch ID was `2a2b354dd051ee3a722ae6b287ad65941a3ee49743df4c60f56ebc72e9b51182`. The corrected result keys are in the ledger.

From the repository root use `python -m backend.research.macro_batch --replay` with the private snapshot and versions in the manifest. Add `--fetch` with requests installed to retrieve missing public files. Changed upstream bytes require the saved snapshot. Audit CSVs stay under the ignored backend/.cache/batch folder. Run `python -m pytest -q backend/tests/test_macro_batch.py` for the synthetic tests. No dashboard, Package, watchlist, deployment or trading changes.
