# PulseWave · Relative strength and breakouts

**Decision.** Pilot a 63-session breakout annotation in Chart Workbench. Keep all qualifying events visible, including small breaks. Use the feature to plan a review of the old level in five sessions. The evidence does not justify an automatic buy, sale, industry switch or change to the current Package 6 score.

The accompanying offline replay shows 1,640 historical alerts for 36 development stocks, with the first five and next 16 sessions hidden until requested. It is separate from production, has no broker connection and makes no market data requests. The portable research library includes the aggregate report and replay generator. Personal price histories and the detailed replay stay outside the library and Git.

## Beta decision

| Priority | Feature | Use and limit |
|---|---|---|
| 1 · Observational beta | Breakout size and old closing high | Mark a new high, show how far price cleared it relative to normal daily movement and record if the level holds. A larger initial distance makes it mechanically harder to fall back. |
| 2 · Descriptive context | Stock vs industry vs SPY | Show absolute return, relative differences and named benchmark over identical dates. Keep an unclassified state. Do not double count the components. |
| 3 · Forward research | Industry rank attribution, relative high and high volume | Record whether new gains or old weakness drove rank changes. Test if ratio and volume add information beyond breakout distance before assigning extra weight. |
| Leave unchanged | Composite ranking and buy/sell decisions | No closing return test passed. Do not suppress smaller breaks, automatically sell former leaders or rotate only to the highest-ranked industries. |

### What qualified for an observational beta

At a completed daily close, take the maximum of the **previous** 63 adjusted closes. Detect the first close strictly above this high after a non-breakout. Apply a 21-session cooldown by stock. Divide the fraction above that prior high by the sample standard deviation of the last 63 daily simple returns through the signal. At least one such unit is a larger breakout. Example: a price 2.4% above the high with 2% daily volatility scores 1.2. No future observations enter the tag.

| Result | 2016–26 larger | Smaller | 2007–14 larger | Smaller |
|---|---:|---:|---:|---:|
| Events | 345 | 1,295 | 224 | 957 |
| Any close back at or below the high within five sessions | 26.7% | 60.2% | 29.9% | 61.1% |
| Still above the old high on day 21 | 72.2% | 58.3% | 74.1% | 63.5% |
| Above the breakout close on day 21 | 55.9% | 54.7% | 56.3% | 59.6% |
| Mean 21-session net advantage vs SPY | +0.01 pp | −0.17 pp | −0.29 pp | +0.31 pp |

The estimated reduction in the fallback rate was 33.6 percentage points in the modern sample (95% block range 27.8–38.8) and 31.2 points earlier (23.2–38.6). A larger breakout tells us more about the probability of revisiting the old level than the next return. Filtering out smaller breaks would have hidden **64.8%** of all modern cases that avoided the early fallback and held through day 21. The earlier figure was 68.9%. The size diagnostic followed an inspection of the original tests and is exploratory. The intervals do not adjust for that discovery process.

### Suggested paper test

1. On each eligible close, record symbol, instrument ID, daily timeframe, data vintage, signal timestamp, previous high and its date, breakout close, normalized size, volume ratio, industry ETF if known, source and evaluation version. No live order or action badge. Cache the calculated values with end-of-day results. No synchronous provider call on the chart path.
2. Require complete aligned adjusted history and an observed previous condition. Return unavailable for missing or stale history, unverified corporate actions or zero volatility. Keep a frozen level and report subsequent adjustments consistently. Suppress repeats and record whether the watchlist contained the stock at the time. Never reconstruct historical membership from today's list.
3. Day 5 records a fallback if any close was at or below that level. Day 21 independently records retention, continuation beyond the alert close, net return from the next open and relative performance. Keep unresolved, delisted or incomplete positions visible. Score the complete prospective population and record review burden.
4. Freeze the rule for a proposed minimum of 12 months and 100 events per size group, whichever comes later. Require at least a ten-point reduction in fallbacks with a positive lower 95% block bound, then assess usefulness with the user. If samples are thin, extend observation. Do not introduce a hard filter. Require separate prospective risk and return evidence for trading use.

## All ten studies

| Record | Main takeaway |
|---|---|
| [RS-01](PACKAGE_6_RESEARCH.md) | Ranking research industries showed promise. The existing score selecting two stocks per sector trailed the sector-matched basket by 28.8 bp monthly. Reducing exposure below the 200-day average reduced drawdown with a return cost. |
| [RS-02](RS-02.md) | Four industry ETF leaders added 2.47 bp per month over 130 months, below the target. Compound growth trailed holding all eligible ETFs. |
| [RS-03](RS-03.md) | 41 of 138 early industry crossings reached the top four. Adjusted lift was four points. Acceleration and a slip within the leaders did not justify trading. |
| [RS-04](RS-04.md) | Fresh gains beat the basket after costs in 36 of 55 comparisons. The five strongest outcomes accounted for nearly all the average excess. |
| [RS-05](RS-05.md) | Three-month funded ETF growth was 15.24% annualized versus 13.08% passive, with uncertain monthly advantage. Higher costs erased the advantage in the two earlier industry samples. |
| [RS-06](RS-06.md) | All five individual stock return alerts were inconclusive. A price confirmation advantage shrank from 26.8 to 3.3 points when distance and risk were more closely matched. |
| [RS-07](RS-07-09_SPEC.md) | Prices frequently exceeded a nearby high. More than half of confirmed modern breaks revisited the old level inside five sessions. No robust timing winner. |
| [RS-08](RS-07-09_SPEC.md) | Industry-relative highs plus volume were associated with fewer fallbacks. Much of that gap disappeared after accounting for breakout size. |
| [RS-09](RS-07-09_SPEC.md) | Removing the score's high component, adjusting for beta or buying the strongest stock in each leading industry did not produce a reliable advantage. |
| [RS-10](RS-10_SPEC.md) | The distance above the prior closing high met the exploratory criterion for a watchlist annotation. Returns did not consistently improve. |

## RS-07 · Price mechanics

The historical price study included 6,569 modern and 4,710 earlier confirmed breakouts across the four lookbacks. The same price move can qualify for multiple lookbacks. An approach enters a band from below relative to a fixed high. Price confirmation is any higher close within 21 sessions. The separate breakout sample uses the first close above a rolling high even without a preceding approach.

| Lookback | Confirmed after approaching within 2% | From 2–5% | Breakouts | Fallback by day 5 | Above high day 21 | Net gap vs SPY day 21 | Day 63 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 20 | 79.4% | 57.1% | 2,564 | 54.8% | 61.8% | −0.07 pp | −0.03 pp |
| 63 | 78.1% | 55.3% | 1,640 | 53.2% | 61.2% | −0.13 pp | +0.01 pp |
| 126 | 77.3% | 56.2% | 1,304 | 56.7% | 61.1% | −0.05 pp | +0.29 pp |
| 252 | 76.1% | 54.0% | 1,061 | 57.8% | 59.7% | −0.27 pp | −0.32 pp |

At 63 sessions the median time to a new high among successful approaches was three sessions. A confirmed switch had a 53.8% absolute win rate, with +6.44% average winners and −6.12% average losers. Only 35.5% avoided an early fallback and held on day 21. The adjusted interval for net advantage spanned −0.98 to +0.68 points. Historical 21-session gaps were positive in the earlier panel across all four windows, but every adjusted interval included zero.

On the same 1,636 modern near-high setups with complete 42-session follow-up, entering immediately trailed SPY by 0.085 points. Waiting in SPY up to 21 sessions for confirmation trailed by 0.032 points, a 0.053-point difference with a 95% block range of −0.33 to +0.49 points. The earlier sample favored immediate entry by 0.42 points. No entry policy dominated across periods.

## RS-08 · Incremental signals

For modern 63-session price breakouts, compare net excess returns of the qualifying group with the rest. Industry relative strength means the stock/ETF ratio also made a strict 63-session high. High volume is at least 1.5 times the previous 20-session median adjusted volume.

| Condition | Cases | Mean net vs SPY | Difference vs remaining cases | Adjusted interval |
|---|---:|---:|---:|---:|
| Stock/SPY high | 534 | −0.21 pp | −0.12 pp | −1.39 to +1.14 |
| Industry-relative high | 342 | +0.54 pp | +0.85 pp | −0.62 to +2.29 |
| High volume | 451 | +0.001 pp | +0.18 pp | −0.87 to +1.36 |
| Above 200-day mean | 1,516 | +0.09 pp | +2.91 pp | −0.18 to +7.68 |
| Relative high and high volume | 148 | +0.34 pp | +0.52 pp | −1.05 to +2.34 |

Only 58 months had breakouts below or at the moving average, short of 60. That small group drives the large trend difference. When both volume and the ratio qualified, only 47.3% beat SPY. The relative-only subset averaged +0.69 points versus −0.16 points for volume alone without the relative high.

Five-session fallback rates were 29.1% with both conditions and 55.6% otherwise. The groups started a median 2.77% and 0.70% above the high respectively. A post-score check balanced historical era and starting distance in volatility units using cut points 0.25, 0.5, 0.75, 1, 1.5, 2.5 and 4 and within-cell overlap weights. Of 138 qualifying and 1,460 comparison events on shared support, weighted fallback rates were 35.7% versus 40.6%. This checks association, not causality. Among the separate near alerts, matching distance and volatility gave an 82.3% versus 78.4% confirmation rate for ratio highs.

## RS-09 · Portfolio and exit tests

After costs, the original and stripped scores trailed the same sector basket by 28.8 and 25.9 bp per month over 154 observations. Removing the high term changed 58 monthly selections. The original minus stripped gap was −3.0 bp with an adjusted interval of −14.4 to +7.1, short of the +10 bp target. Neither approach warrants switching the live score.

For the ten ETF groups over 130 months, raw selection trailed holding all sample members by 2.3 bp per month. Regression-adjusted selection trailed raw selection by 9.1 bp or 5.1 bp with the volatility cap. Selecting two leading industries added 12.5 bp over the ten-fund reference. Selecting stocks inside those industries added 15.6 bp over the two ETFs but only 5.2 bp over their sampled members. The latter became −2.2 bp at 25 bp costs. Compound growth was 15.32% for picks versus 15.41% for members. All six intervals included zero. The registry also records monthly drawdowns, volatility and rebound diagnostics.

A switch from laggards to their stronger industry ETF trailed holding the original stock by 0.65 points in 1,279 cases. A resilient stock in a decline trailed its industry by 0.03 points in 817 cases. These secondary checks support no automatic action.

## Other work and data boundaries

The [macro checkpoint](RESEARCH_CHECKPOINT.md) preserves 19 primary records. The calibrated VIX model reduced historical error for typical volatility by 22.84% and is worth tracking separately. The curve signal's improvement was sensitive to the endpoint. Neither is established for buy timing. Package 1, the Chart Workbench and the production pipeline were unchanged in this batch. No locked ticker was used.

The earlier price panel excludes MPC, PSX and VRTX for incomplete coverage. Static survivor samples, overlapping observations, changing corporate businesses, ETF membership overlap and hypothetical fills limit transfer. Current data cannot support true constituent breadth including exits or point-in-time analyst consensus and earnings surprises. Those questions remain untested. Other strategy combinations remain outside this independent research phase.

## Record and reproduction

The closing batch had 14 inconclusive return tests, one comparison below the minimum and one without required coverage. [Aggregate results](../backend/research/registry/relative_strength/RS-07-09.result.json), [audit](../backend/research/registry/relative_strength/RS-07-09.review.json) and [size study](../backend/research/registry/relative_strength/RS-10.result.json) are preserved. The original tests were registered at 2676527 and the engines frozen at 3869b46. RS-10 followed the earlier results at a7e38d7. The event audit reconstructed 45,663 ledger rows, which include multiple horizons on some of the same events. It also checked portfolio metrics against 1,632 monthly return cells. Follow the [replay guide](RESEARCH_CHECKPOINT.md) for the study data. The first report command only needs aggregate results. The private replay requires the local archives and event ledgers.

```sh
python -m backend.research.package_review_report /tmp/PulseWave-Package-6-Review.html
python -m backend.research.package_review_report --private /tmp/PulseWave-Breakout-Replay.html
```
