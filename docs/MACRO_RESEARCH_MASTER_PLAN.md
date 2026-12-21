# PulseWave Macro Research Master Plan

**Phase 3A · Review 1.6 · US markets · 21 December 2026**
[Research catalog for agents](macro_research_catalog.json) · [Evaluation framework](MACRO_RESEARCH_FRAMEWORK.md) · [Run ledger](../backend/research/registry/market/ledger.jsonl)

**[RISK-01 is complete](RISK-01.md).** The probability test was inconclusive. Keep volatility descriptive. [MOM-01](MOM-01.md) also finished inconclusive. Momentum increased probability error in all four periods, with insufficient months following flat or negative years.

**[CURVE-01](CURVE-01.md) passed the historical development screen.** Its 27.31% error reduction fell to 2.27% including provisional expansion months. Keep it in research. [IV-01](IV-01.md) was promising for typical 30-day volatility after calibration. The calibrated forecast underestimated the average in volatile periods. Neither result enables a trading rule.

**[CREDIT-01](CREDIT-01.md) failed the minimum improvement test.** Recession-onset probability error increased 15.43% on revised data. No alert adopted.

**[Ranks 6–18 screened](MACRO_BATCH.md).** Four tests ruled out a 1% improvement, three were inconclusive and six were exploratory. Stock-level breadth and meeting-specific Fed funds pricing remain open. Keep the original SIZE confirmation sample untouched.

The research order below supersedes the provisional queue in the original framework. Existing results and frozen specifications retain their original meanings. Original ranks are retained for traceability. Skip prior findings when choosing the next study.

## What matters for an investor

| Question | First useful reading | What a successful forecast would tell us | What remains open |
|---|---|---|---|
| Risk | Recent realized volatility | Whether a material loss is unusually likely within a month | Which action would improve the outcome |
| Direction | Absolute momentum | Whether the odds of a gain have changed next month | Magnitude of the move |
| Strength | Breadth | How likely participation is to persist over 20 sessions | Whether a few leaders can carry the index |
| Economic backdrop | Yield curve, then credit, each separately | Recession status in a year or entry over the next year | Timing of a market peak or recovery |
| Opportunity | Valuation | A range for real returns over a decade | Attractive entry date |
| Confidence | Calibration, uncertainty and stability | How much trust to place in each claim | No combined confidence score at this stage |

The [previous risk screen](MARKET_3A_RESULTS.md) found a loss event on 188 of 871 elevated-volatility dates versus 283 of 2,557 ordinary dates. That is **21.58% versus 11.07%**. Even among flagged dates, about **78% had no qualifying loss**. Many forecasts overlap. This is an association on historical dates, with substantial variation across periods. The useful question now is whether an investor could have estimated those odds in advance.

The [200-session study](DIR-SPY-001.md) is a warning about the wrong KPI. Accuracy of 67.85% merely matched always predicting a gain. Probability error improved by only 0.07%. Error in forecasting absolute move size improved by 7.54% in a secondary comparison. An endpoint gain, a large absolute change and a temporary 5% decline are three different outcomes. Each gets its own test.

## What the evidence changed

- **Momentum stays near the front, with a harder test.** [Moskowitz et al.](https://www.aqr.com/Insights/Research/Journal-Article/Time-Series-Momentum) find trend persistence across 58 contracts. [Huang et al.](https://ideas.repec.org/a/eee/jfinec/v135y2020i3p774-794.html) find weak asset-by-asset evidence. A diversified strategy can make money even if one ETF’s probability forecast barely changes.
- **Separate warnings from portfolio rules.** [Moreira and Muir](https://www.nber.org/papers/w22208) report benefits from scaling exposure. [Cederburg et al.](https://ideas.repec.org/a/eee/jfinec/v138y2020i1p95-117.html) question real-time performance across 103 strategies. RISK-01 scored probabilities as its primary outcome.
- **Economic indicators need economic targets.** [New York Fed research](https://www.newyorkfed.org/research/current_issues/ci2-7.html) evaluates recessions two to six quarters ahead. [Fed credit research](https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/recession-risk-and-the-excess-bond-premium-20160408.html) records a false alarm in 2002. A credit event and an economic contraction can diverge.
- **Test regime shifts explicitly.** [BIS analysis](https://www.bis.org/publ/qtrpdf/r_qt2312a.htm) links the change in stock–bond co-movement to the inflation environment. [Stock and Watson](https://www.nber.org/papers/w4014) document a leading index missing the sharp late-1990 declines. Predefine stability checks across expansions, recessions, stress episodes and changing inflation where history permits. Use hindsight labels only for diagnostics.
- **Defer variations that answer the same question.** Breakouts and pivot rules share price history with momentum. Additional windows increase the odds of a lucky winner. [Sullivan et al.](https://doi.org/10.1111/0022-1082.00163) explain why selection must account for the full rule family.

## Work order

Rank is a recommendation about research effort. It combines the relevance of the outcome, closeness and independence of evidence, usable history and distinct information. The first two require only SPY. For the broader economic layer, prepare the curve data first. Among data-dependent studies, move one forward only after its data check passes. Do not promote any indicator by its ranking.

| Order | Candidate | Horizon | Stage | Evidence fit |
|---:|---|---|---|---|
| 1 | [SPY realized volatility](#risk-01) | 20 sessions | Prior finding | Related |
| 2 | [Twelve-month absolute momentum](#mom-01) | 1 month | Prior finding | Mixed |
| 3 | [10-year minus 3-month Treasury yield](#curve-01) | 12 months | Prior finding | Close |
| 4 | [VIX implied volatility](#iv-01) | 30 calendar days | Prior finding | Close |
| 5 | [Excess bond premium](#credit-01) | 12 months | Prior finding | Close |
| 6 | [Share above the 50-session average](#breadth-01) | 20 sessions | Exploratory | Related |
| 7 | [Chicago Fed NFCI](#fci-01) | 1 quarter | Inconclusive | Related |
| 8 | [Manufacturing new orders](#orders-01) | 3 months | Inconclusive | Indirect |
| 9 | [Three-month core PCE inflation](#infl-01) | 3 months | Rejected for 1% | Related |
| 10 | [Stock–Treasury correlation](#bond-01) | 63 sessions | Inconclusive | Related |
| 11 | [Futures-implied Fed cut probability](#policy-01) | Next meeting | Exploratory | Indirect |
| 12 | [US high-yield option-adjusted spread](#hy-01) | 1 month | Exploratory | Indirect |
| 13 | [Cyclically adjusted price/earnings ratio](#value-01) | 10 years | Exploratory | Mixed |
| 14 | [Equity-only put/call volume ratio](#put-01) | 5 sessions | Exploratory | Indirect |
| 15 | [Leveraged funds’ S&P futures positioning](#cot-01) | 4 weeks | Exploratory | Indirect |
| 16 | [Break above a prior range](#break-01) | 20 sessions | Rejected for 1% | Related |
| 17 | [Higher confirmed swing highs and lows](#struct-01) | 20 sessions | Rejected for 1% | Indirect |
| 18 | [Short-term reversal](#rev-01) | 5 sessions | Rejected for 1% | Indirect |
| — | [200-session average and direction](#dir-spy-001) | 20 sessions | Prior finding | Mixed |
| — | [200-session average and move size](#size-01) | 20 sessions | Prior finding | Exploratory |

## Original study brief · RISK-01

**Archived proposal.** See the [frozen specification](RISK-01_SPEC.md) and [recorded result](RISK-01.md). Preserve the [original event and flag](../backend/research/registry/MARKET_3A_01.md). Change only the research question from an observed difference in rates to forecast performance. Log this as a new, related study with full disclosure of prior exposure.

1. **Observation.** At close, compute the sample standard deviation of 20 daily SPY adjusted log returns. Flag elevated risk only when it exceeds the 75th percentile of the previous 252 such readings, excluding today. Use the original percentile convention.
2. **Outcome.** Mark one if any adjusted close in sessions 1–20 is at or below 95% of session 1’s adjusted open. A fall followed by a recovery still counts. An intraday low alone does not.
3. **Forecast.** Use the historical loss frequency for the current flag state, compared with the frequency across all eligible training dates. Use only completed outcomes. Fit through 2012 for 2013–16, then refit before 2017–20, 2021–23 and 2024–archive end. Purge crossing windows. Never use the reported full-period 21.58% and 11.07% as forecasts.
4. **Primary test.** Brier skill equals one minus the ratio of candidate to baseline mean squared probability error. Positive is better. A proposed development standard, carried over from the direction pilot for comparability, is at least 1% relative improvement, a positive lower 95% bound and improvement in three of four periods. This is a research threshold, with no claimed economic payoff.
5. **Reliability.** Pair errors by origin. Use within-period 63-session circular blocks, 5,000 paired resamples and a fixed seed. Repeat on disjoint windows. Report state counts, calibration, misses, false warnings, median lead and performance after excluding each crisis in turn. Group overlapping positive windows into episodes under a rule frozen before scoring. Do not count 20 forecasts of the same crash as 20 independent successes.
6. **Before scoring.** Specify sample and independent-episode minimums, missing-value behavior, block support and fallback, alert timing and episode matching, treatment of zero denominators, and rejection versus inconclusive boundaries. Freeze the specification, code, timestamps, hashes and seed before generating scores. Reconcile with the old screen on matching dates. The old screen used a joint calendar, so explain any difference in coverage.
7. **Decision.** This archive can support a promising development finding at most. Store forecasts before fresh outcomes arrive. Reserve a separately registered, unchanged confirmation sample with enough independent events. A successful probability test still leaves trading costs and actions for later work.

## Data and research controls

- **Money and access.** Start with existing SPY history. Check the coverage and usage terms of public series before paying for additional data. FRED’s [ICE high-yield series](https://fred.stlouisfed.org/series/BAMLH0A0HYM2) states a three-year limit from April 2026. Longer history requires a verified alternative. The [excess bond premium](https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/recession-risk-and-the-excess-bond-premium-20160408.html) has a different construction and target.
- **Information timing.** Save observation date, first public timestamp and timezone, vintage, revision, source, ingestion timestamp, units, release lag, rights and hash. Check [ALFRED](https://alfred.stlouisfed.org/help) coverage series by series. Confirm release time separately. If only revised histories exist, label the test retrospective. Join as of the forecast timestamp and count each release once. Never train on unannounced recession labels.
- **Coverage.** Keep the private SPY archive separate from live watchlists. A curated survivor sample cannot validate broad market participation. Obtain historical membership and exit returns, then report missingness by date and sector. Keep the locked 89 tickers sealed. Leave the watchlist, industry layer, Packages and production unchanged.
- **Benchmarks.** Estimate historical frequencies or medians only from eligible prior outcomes. Numerical forecasts target a median and use mean absolute error. Probability forecasts use Brier skill and report calibration. For all tests show raw errors, effect size, uncertainty, sample size, distinct episodes, relevant naive forecasts and failure periods. Do not compare percentage improvements across unlike targets as a league table.
- **Horizon.** Use the release or market clock in each record. Do not convert a monthly release into twenty daily observations. Treat 5, 20, 63, 126 and 252 sessions as optional diagnostics only for daily-market questions where appropriate. Multiple horizons and alternative lookbacks form a test family. Freeze adjustment rules or keep those results exploratory.
- **Agent handoff.** Start with the [catalog](macro_research_catalog.json). Search the [macro ledger](../backend/research/registry/market/ledger.jsonl), [prior screen](MARKET_3A_RESULTS.md) and previous specifications by input, transform, horizon and target before assigning a fresh run ID. Record plan and parent IDs, failed attempts, identical runs reused, data and code hashes, metrics and verdict. Preserve frozen records. Keep raw observations private. Update the catalog and plan together. Evaluate overlap and combinations only in a later phase.

## Evidence review method and limits

This is a targeted review of academic research, institutional analysis, counterevidence, series definitions and previous PulseWave work. Selection started with the ten proposed research areas and prioritized primary sources with an identifiable forecast target. The review used accessible abstracts, research summaries, institutional notes and data documentation. It does not establish a complete literature census, a replication or a survey of professional holdings. Research Affiliates is included as a publication listing only. AQR practitioner research and the corresponding papers can share authors and datasets.

**Evidence fit** describes how closely the published work matches the question. **Close** means similar mechanism, target and horizon. **Related** indicates a material change to market, input or outcome. **Indirect** identifies a mechanism or use with little direct evidence for the proposed forecast. **Mixed** flags conflicting findings or important failures. **Exploratory** marks a local secondary lead. No label constitutes PulseWave validation.

Each entry lists the relevant sources, the closest documented use and where the inference breaks. A published benchmark, data feed or practitioner discussion establishes availability or interest only. The catalog records no adoption rates. Priority and the proposed test designs are PulseWave judgments.

## Individual research records

### RISK-01

[Inconclusive](RISK-01.md) · Error reduced by 0.90% with two periods improved. No warning activated.

**SPY realized volatility** · Volatility and risk · 20 sessions · Prior finding · Related

- **Rationale.** Volatility tends to persist. A wider distribution of returns may put a fixed loss threshold within reach more often.
- **Evidence.** Andersen et al. found volatility persistence using intraday FX data. PulseWave observed 21.58% versus 11.07% loss-event rates after elevated versus ordinary readings. This is the closest local evidence.
- **Professional use.** Moreira and Muir studied exposure scaling. Cederburg et al. found no systematic direct outperformance across 103 strategies. Neither result establishes a calibrated warning.
- **Limitations.** One shock can trigger weeks of observations. The 2013–16 difference was −0.46 percentage points and the 2021–23 difference was +32.75. Development history has already been examined.
- **Data needed.** Available for development. Reuse the archived SPY adjusted open and close and the original volatility flag. Preserve the as-issued series for future confirmation.
- **Forecast.** Probability of at least one close 5% or more below the next open within 20 sessions.
- **Measure of success.** Brier skill versus historical event frequency. Report calibration, warning rate, unique episodes, misses and lead time.

[PulseWave · Earlier market risk screen](https://github.com/maslouppyramid/pulsewave/blob/c15aed3/docs/MARKET_3A_RESULTS.md) · [Andersen et al. · Modeling and Forecasting Realized Volatility](https://www.nber.org/papers/w8160) · [Moreira & Muir · Volatility Managed Portfolios](https://www.nber.org/papers/w22208) · [Cederburg et al. (2020) · Performance of volatility-managed portfolios](https://ideas.repec.org/a/eee/jfinec/v138y2020i1p95-117.html)

### MOM-01

[Inconclusive](MOM-01.md) · Forecast error increased by 0.36%. Only 17 months followed a flat or negative year, below the required 20.

**Twelve-month absolute momentum** · Market trend · 1 month · Prior finding · Mixed

- **Rationale.** Slow adjustment to information may allow recent gains or losses to persist.
- **Evidence.** Moskowitz et al. report continuation across 58 futures and forwards. Hurst et al. extend a diversified simulation to 1880. Huang et al. find little reliable individual-asset predictability and similar profits using historical means.
- **Professional use.** Simple trend models explain part of managed-futures returns. This documents use of the family, with no evidence that managers rely on this exact SPY rule.
- **Limitations.** One US ETF has far less variation than a global futures portfolio. SPY total return differs from futures excess return. A persistent equity premium makes raw hit rate misleading.
- **Data needed.** SPY adjusted history available. At each month-end use only the sign of the trailing 12-month adjusted return. Freeze holiday and execution rules.
- **Forecast.** Probability of a gain from next open through the following month-end.
- **Measure of success.** Brier skill versus expanding up frequency at monthly origins. Show down-state counts and accuracy against always up.

[Moskowitz, Ooi & Pedersen (2012) · Time Series Momentum](https://www.aqr.com/Insights/Research/Journal-Article/Time-Series-Momentum) · [Hurst, Ooi & Pedersen (2017) · A Century of Evidence on Trend-Following Investing](https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing) · [Hurst, Ooi & Pedersen (2013) · Demystifying Managed Futures](https://www.aqr.com/Insights/Research/Journal-Article/Demystifying-Managed-Futures) · [Huang et al. (2020) · Time Series Momentum, Is It There?](https://ideas.repec.org/a/eee/jfinec/v135y2020i3p774-794.html)

### CURVE-01

[Promising in development](CURVE-01.md) · Four recessions, with considerable sensitivity to the inclusion of recent expansion months. No live alert.

**10-year minus 3-month Treasury yield** · Economic cycle · 12 months · Prior finding · Close

- **Rationale.** Tight short rates and expectations of easing can flatten or invert the curve ahead of a slowdown.
- **Evidence.** Estrella and Mishkin found useful recession prediction two to six quarters ahead. Board researchers later emphasized the near-term forward spread as an alternative explanation.
- **Professional use.** The New York Fed has published a recession forecasting application. Its mandate here is economic context.
- **Limitations.** Few independent recessions, changing term premiums and delayed cycle dating. The 2006 SPY start would throw away much of the evidence.
- **Data needed.** Obtain monthly means of T10Y3M and NBER turning points with announcement dates. Older history requires a separately documented series. Use only cycle labels settled by fit time.
- **Forecast.** Probability the economy is in an NBER recession exactly 12 months after the observation month.
- **Measure of success.** Brier skill versus historical recession prevalence. Report calibration, performance by recession and false alarms in expansions.

[New York Fed · Estrella & Mishkin (1996), yield curve and recessions](https://www.newyorkfed.org/research/current_issues/ci2-7.html) · [Federal Reserve Board · Engstrom & Sharpe (2018), near-term forward spread](https://www.federalreserve.gov/econres/notes/feds-notes/dont-fear-the-yield-curve-20180628.html) · [Federal Reserve via FRED · T10Y3M Treasury spread](https://fred.stlouisfed.org/series/T10Y3M) · [NBER · US expansions and contractions](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions) · [NBER · Dating procedure and announcement timing](https://www.nber.org/research/business-cycle-dating/business-cycle-dating-procedure-frequently-asked-questions)

### IV-01

[Promising in development](IV-01.md) · Calibration reduced error by 22.84% versus trailing volatility. Raw VIX increased error by 9.18%. No live forecast.

**VIX implied volatility** · Volatility and risk · 30 calendar days · Prior finding · Close

- **Rationale.** Option prices reflect the cost of insuring against future variation.
- **Evidence.** Cboe defines VIX over 30 days. Implied volatility has tended to exceed realized volatility. A risk premium can make a raw level forecast systematically high.
- **Professional use.** Cboe documents hedging and volatility trading. The index itself is a measurement, separate from returns on VIX derivatives.
- **Limitations.** Weekend alignment, method changes and the choice of price versus total return matter. Large volatility can accompany a rally.
- **Data needed.** Obtain official VIX closes and matched S&P 500 index closes. Check rights, close times and methodology history. SPY substitution requires a new specification.
- **Forecast.** Median annualized realized volatility over the following 30 calendar days from daily index returns.
- **Measure of success.** Mean absolute error in annualized volatility points versus trailing matched-window volatility. Show bias and error versus historical median.

[Cboe · VIX horizon and options](https://www.cboe.com/tradable_products/vix/vix_options/) · [Cboe · VIX uses and volatility risk premium](https://www.cboe.com/tradable_products/vix/) · [Cboe · VIX history and methodology change](https://www.cboe.com/tradable_products/vix/vix_historical_data/) · [Andersen et al. · Modeling and Forecasting Realized Volatility](https://www.nber.org/papers/w8160)

### CREDIT-01

[Rejected for the stated minimum](CREDIT-01.md) · Retrospective study only. Forecast error increased in every period. No complete real-time history was verified.

**Excess bond premium** · Credit conditions · 12 months · Prior finding · Close

- **Rationale.** Less appetite to hold risky corporate debt may tighten financing ahead of a downturn.
- **Evidence.** Gilchrist and Zakrajšek separate expected default losses from the residual premium. A Fed study linked the latter to recession entry and documented a false alarm around corporate scandals in 2002.
- **Professional use.** Fed economists use this decomposition for recession research. An ordinary high-yield spread measures something different.
- **Limitations.** Estimated residuals can change with the model and revised inputs. Several successive alerts may refer to one contraction.
- **Data needed.** Check Fed EBP releases and archived vintages, then recover cycle announcement dates. Current reconstructed history alone allows only a retrospective study.
- **Forecast.** Probability of a new NBER contraction starting within the next 12 months across all monthly origins. Never screen dates using hindsight about the current cycle.
- **Measure of success.** Brier skill versus historical onset frequency. Count distinct recessions warned, false alerts and first lead time.

[Gilchrist & Zakrajšek (2012) · Credit Spreads and Business Cycle Fluctuations](https://doi.org/10.1257/aer.102.4.1692) · [Federal Reserve Board (2016) · Recession risk and the excess bond premium](https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/recession-risk-and-the-excess-bond-premium-20160408.html) · [NBER · Dating procedure and announcement timing](https://www.nber.org/research/business-cycle-dating/business-cycle-dating-procedure-frequently-asked-questions) · [NBER · US expansions and contractions](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions)

### BREADTH-01

[Exploratory](MACRO_BATCH.md#breadth-01) · The industry proxy raised error by 0.14%. Equal weighting within industries reduced it by 0.35%. Neither result answers the stock-level question.

**Share above the 50-session average** · Market breadth · 20 sessions · Prior finding · Related

- **Rationale.** Widespread participation may persist beyond the gains of a few large companies.
- **Evidence.** Zaremba et al. found return differences across markets and industries in 64 countries over 1973–2018, using advancing versus declining stocks. Our average-based measure and majority outcome differ.
- **Professional use.** StockCharts publishes the percentage measure as a market breadth tool. The named research uses a different breadth definition.
- **Limitations.** Current survivors, index additions, missing exits and sector concentration distort history. A second ticker on the same day adds no new market cycle.
- **Data needed.** Acquire membership as of each origin, delisting proceeds and corporate actions. Record coverage and freeze the denominator. The current static universe permits exploratory descriptions only.
- **Forecast.** Probability that more than half the origin constituents gain from next open through session 20, including exits.
- **Measure of success.** Brier skill versus historical majority frequency. Publish eligible counts, missing exits and sensitivity to concentration.

[Zaremba et al. (2021) · Market breadth and global equity returns](https://ideas.repec.org/a/eee/ecmode/v97y2021icp348-364.html) · [StockCharts ChartSchool · Percent above moving average](https://chartschool.stockcharts.com/table-of-contents/market-indicators/percent-above-moving-average)

### FCI-01

[Inconclusive](MACRO_BATCH.md#fci-01) · Error fell 33.26% against persistence but was 5.20% higher than simply forecasting the historical median. Only 19 nonoverlapping cases qualified.

**Chicago Fed NFCI** · Financial conditions and liquidity · 1 quarter · Prior finding · Related

- **Rationale.** Broad tightening may restrict borrowing and reduce future activity.
- **Evidence.** The Chicago Fed summarizes conditions across credit, money and equity markets. A separate Fed Board index links financial conditions to growth. The latter does not establish NFCI accuracy for industrial production.
- **Professional use.** Chicago Fed monitoring product. A published composite can be evaluated as one external series. It cannot isolate funding liquidity.
- **Limitations.** Inputs and weights are revised. Equities embedded in the index can create apparent agreement with market data. Defer it if only primitive indicators are wanted.
- **Data needed.** Recover actual Wednesday NFCI releases for the prior Friday and INDPRO vintages. Use the last available release each quarter. Archive publication delays.
- **Forecast.** Median quarter-over-quarter growth of average industrial production in the next quarter, measured when its final month first appears.
- **Measure of success.** Mean absolute error in percentage points versus persistence of the latest fully published quarterly growth rate.

[Chicago Fed · NFCI release schedule and revisions](https://www.chicagofed.org/research/data/nfci/current-data) · [Federal Reserve Board (2023) · Financial conditions and growth](https://www.federalreserve.gov/econres/notes/feds-notes/a-new-index-to-measure-us-financial-conditions-20230630.html) · [Federal Reserve via FRED · INDPRO industrial production](https://fred.stlouisfed.org/series/INDPRO) · [St. Louis Fed · ALFRED vintage data](https://alfred.stlouisfed.org/help)

### ORDERS-01

[Inconclusive](MACRO_BATCH.md#orders-01) · The forecast beat persistence in all four periods by 35.71% overall. Its advantage over the historical median was only 0.95%. There were 23 nonoverlapping cases.

**Manufacturing new orders** · Economic cycle · 3 months · Prior finding · Indirect

- **Rationale.** New orders may precede production as manufacturers fill their order books.
- **Evidence.** The Census series records nominal orders. Stock and Watson documented a leading index missing the sharp late-1990 deterioration. That study illustrates cycle risk and supplies no direct test of this input.
- **Professional use.** Official Census and Federal Reserve series allow comparison. No verified professional deployment of this exact forecast.
- **Limitations.** Inflation, transport orders and subsequent revisions can dominate. Release lags may erase the lead.
- **Data needed.** Obtain first-release AMTMNO and INDPRO vintages. Use trailing three-month growth in orders at release and forecast the next three full calendar months.
- **Forecast.** Median three-month change in industrial production ending in the third full month, measured at its first publication.
- **Measure of success.** Mean absolute error in growth points versus persistence of the latest available three-month production growth.

[Census via FRED · AMTMNO manufacturing orders](https://fred.stlouisfed.org/series/AMTMNO) · [Federal Reserve via FRED · INDPRO industrial production](https://fred.stlouisfed.org/series/INDPRO) · [Stock & Watson (1992) · Real-time experience with leading indicators](https://www.nber.org/papers/w4014) · [St. Louis Fed · ALFRED vintage data](https://alfred.stlouisfed.org/help)

### INFL-01

[Rejected for 1%](MACRO_BATCH.md#infl-01) · Extrapolating three months of inflation raised absolute error by 27.64%. The trailing year won in every period.

**Three-month core PCE inflation** · Inflation and policy · 3 months · Prior finding · Related

- **Rationale.** Removing volatile food and energy may reveal persistent price pressure.
- **Evidence.** Stock and Watson show that inflation dynamics change over time and a simple univariate model can be hard to beat. The best averaging window remains open.
- **Professional use.** The Fed monitors multiple core measures. This signal measures inflation persistence, with no implication for the next policy decision.
- **Limitations.** Short windows amplify noise. Seasonal revisions and supply shocks can reverse apparent trends.
- **Data needed.** Recover PCEPILFE first releases. Use annualized three-month growth at release, with the target measured from a consistent vintage when the third subsequent observation appears.
- **Forecast.** Median annualized core inflation over the next three observation months.
- **Measure of success.** Mean absolute error in annualized percentage points versus trailing 12-month inflation available at the same release.

[Federal Reserve Board · How policymakers assess inflation](https://www.federalreserve.gov/faqs/economy_14419.htm) · [Stock & Watson (2006) · Why Has U.S. Inflation Become Harder to Forecast?](https://www.nber.org/papers/w12324) · [BEA via FRED · PCEPILFE core price index](https://fred.stlouisfed.org/series/PCEPILFE) · [St. Louis Fed · ALFRED vintage data](https://alfred.stlouisfed.org/help)

### BOND-01

[Inconclusive](MACRO_BATCH.md#bond-01) · Error fell 16.17% against the median. Simply carrying forward the latest correlation did better, with 0.2424 absolute error versus 0.2585. The model lost in the first two periods.

**Stock–Treasury correlation** · Intermarket relationships · 63 sessions · Prior finding · Related

- **Rationale.** When inflation shocks drive both assets, bonds may offer less protection during equity sell-offs.
- **Evidence.** The BIS documented changing stock–bond co-movement around the inflation surge after mid-2021. A historically negative relationship can turn positive.
- **Professional use.** BIS analysts discuss this in the context of portfolio diversification. No portfolio weights would be set in this test.
- **Limitations.** Correlation is noisy and duration matters. A broad correlation is not the probability of joint losses.
- **Data needed.** Source synchronized daily total returns on US equities and a fixed-duration Treasury benchmark outside the locked universe. Specify duration and roll rules.
- **Forecast.** Median realized correlation over the next 63 sessions using trailing 63-session correlation as the input.
- **Measure of success.** Mean absolute correlation error versus the expanding historical median. Also compare with unchanged trailing correlation.

[BIS Quarterly Review (Dec 2023) · Box A, equity and bond correlation](https://www.bis.org/publ/qtrpdf/r_qt2312a.htm)

### POLICY-01

[Exploratory](MACRO_BATCH.md#policy-01) · The SOFR proxy reduced error by 28.39%, but averaged 37.60% odds against 20.69% observed. Six cuts occurred in two runs. The interval is unstable because some bootstrap samples have almost zero baseline error.

**Futures-implied Fed cut probability** · Inflation and policy · Next meeting · Prior finding · Indirect

- **Rationale.** Overnight-rate futures aggregate traders’ expectations about the policy path.
- **Evidence.** CME derives meeting probabilities assuming discrete rate increments. Publication of the probabilities does not demonstrate their calibration.
- **Professional use.** FedWatch is a market expectations tool. Evaluate its original probability rather than fitting to the final market price.
- **Limitations.** Unscheduled action, changing effective-to-target spreads and risk premiums may distort implied odds. Few meetings occur in some regimes.
- **Data needed.** Obtain timestamped FedWatch snapshots or licensed futures settlements with contemporaneous meeting calendars and FOMC decisions. Freeze the observation 20 sessions before the scheduled meeting.
- **Forecast.** Probability that the announced upper target bound is lower than at the observation date by the scheduled decision.
- **Measure of success.** Brier skill versus historical cut frequency at the same lead. Show reliability by probability band and number of easing cycles.

[CME Group · FedWatch calculation methodology](https://www.cmegroup.com/articles/2023/understanding-the-cme-group-fedwatch-tool-methodology.html) · [CME Group · FedWatch market expectations](https://www.cmegroup.com/markets/interest-rates/cme-fedwatch-tool.html)

### HY-01

[Exploratory](MACRO_BATCH.md#hy-01) · Error increased 3.68%. Median change forecasts missed by 23.70 basis points on average versus 22.16 for zero change.

**US high-yield option-adjusted spread** · Credit conditions · 1 month · Prior finding · Indirect

- **Rationale.** Broad repricing of credit risk can persist when refinancing becomes harder.
- **Evidence.** The Fed evidence concerns a residual default-adjusted premium and economic activity. Evidence that a high raw spread predicts further widening is weaker.
- **Professional use.** ICE publishes a broad high-yield pricing benchmark via FRED. The index contains default and other risk components.
- **Limitations.** Composition and defaults change. High spreads may subsequently narrow. A three-year window is too short to establish behavior across cycles.
- **Data needed.** FRED reports a three-year limit from April 2026 for BAMLH0A0HYM2. Verify licensed longer history, distribution rights and close timing first.
- **Forecast.** Probability next month-end spread exceeds the current month-end spread.
- **Measure of success.** Brier skill versus historical widening frequency. Secondary spread-change error in basis points versus zero change.

[ICE via FRED · US high-yield option-adjusted spread BAMLH0A0HYM2](https://fred.stlouisfed.org/series/BAMLH0A0HYM2) · [Gilchrist & Zakrajšek (2012) · Credit Spreads and Business Cycle Fluctuations](https://doi.org/10.1257/aer.102.4.1692) · [Federal Reserve Board (2016) · Recession risk and the excess bond premium](https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/recession-risk-and-the-excess-bond-premium-20160408.html)

### VALUE-01

[Exploratory](MACRO_BATCH.md#value-01) · Median returns were 10.59% in the lowest valuation group and 5.00% in the highest. Forecast error fell 4.51%, with only ten nonoverlapping decades.

**Cyclically adjusted price/earnings ratio** · Valuation · 10 years · Prior finding · Mixed

- **Rationale.** High prices relative to smoothed real earnings can imply lower long-run prospective returns.
- **Evidence.** Campbell and Shiller studied US data from 1871–2000 and twelve countries. Goyal and Welch found weak real-time equity premium forecasts for many familiar predictors. Targets and horizons differ.
- **Professional use.** Research Affiliates published an asset allocation discussion of CAPE. The listing establishes practitioner interest only.
- **Limitations.** The SPY archive cannot deliver enough disjoint decades. Accounting, payouts and interest-rate regimes change the comparison.
- **Data needed.** Source long-run index prices, dividends, CPI and 10 years of lagged real reported earnings per origin, with historical publication lags and rights. Avoid revised data for confirmation.
- **Forecast.** Median annualized real US equity total return over the following decade.
- **Measure of success.** Mean absolute error in annualized real return points versus expanding historical median. Report disjoint decades and interval width.

[Campbell & Shiller (2001) · Valuation Ratios and the Long-Run Stock Market Outlook](https://www.nber.org/papers/w8221) · [Goyal & Welch · Equity premium prediction out of sample](https://www.nber.org/papers/w10483) · [Research Affiliates · Arnott, Masturzo & Kalesnik (2018), CAPE Fear, publication listing](https://www.researchaffiliates.com/publications/articles/645-cape-fear-why-cape-naysayers-are-wrong)

### PUT-01

[Exploratory](MACRO_BATCH.md#put-01) · Error fell 0.33%, then rose 0.34% with one more session of delay. Higher ratios coincided with more gains, opposite to the hypothesis.

**Equity-only put/call volume ratio** · Sentiment and positioning · 5 sessions · Prior finding · Indirect

- **Rationale.** Option flows may contain information about demand for protection or informed positions.
- **Evidence.** Pan and Poteshman identified information in buyer-initiated opening trades on individual stocks. Baker and Wurgler study differences among stocks. Neither tests this aggregate market call.
- **Professional use.** Cboe publishes separate equity and index ratios. The open-buy breakdown cannot be inferred from a public total.
- **Limitations.** Opening and closing trades, hedging and short-dated contracts can change the interpretation. Do not choose a contrarian sign after seeing outcomes.
- **Data needed.** Obtain timestamped historical equity-only Cboe ratios with definition changes and align to the next tradable SPY open.
- **Forecast.** Probability of a positive SPY return over five sessions following publication.
- **Measure of success.** Brier skill versus historical up frequency. Report calibration and stability before and after the expansion of short-dated options.

[Pan & Poteshman · The Information of Option Volume for Future Stock Prices](https://www.nber.org/papers/w10925) · [Baker & Wurgler · Investor Sentiment and the Cross-Section of Stock Returns](https://www.nber.org/papers/w10449) · [Cboe · Daily put/call ratios by category](https://www.cboe.com/us/options/market_statistics/daily/)

### COT-01

[Exploratory](MACRO_BATCH.md#cot-01) · Error rose 0.64% with the modeled Friday release and 0.78% with one extra week of delay. The 70 positive windows formed 28 runs.

**Leveraged funds’ S&P futures positioning** · Sentiment and positioning · 4 weeks · Prior finding · Indirect

- **Rationale.** Concentrated positions could amplify losses if investors reduce leverage together.
- **Evidence.** CFTC reports document holdings. The reviewed sentiment evidence does not establish that crowded S&P positions predict a sell-off.
- **Professional use.** CFTC reports serve transparency and market monitoring. No verified use of this exact forecast by professional investors.
- **Limitations.** Spread trades and hedging can obscure exposure. Positions generally reflect Tuesday holdings released on Friday.
- **Data needed.** Use actual CFTC Traders in Financial Futures releases, E-mini S&P futures-only net leveraged-fund longs divided by open interest. Freeze mapping, missing reports and release timestamps.
- **Forecast.** Probability of a loss of at least 5% at any close in the four calendar weeks after the first tradable SPY open following publication.
- **Measure of success.** Brier skill versus historical loss frequency at weekly origins, with episode counts and sensitivity to release delays.

[CFTC · Commitments of Traders release conventions](https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm) · [Baker & Wurgler · Investor Sentiment and the Cross-Section of Stock Returns](https://www.nber.org/papers/w10449)

### BREAK-01

[Rejected for 1%](MACRO_BATCH.md#break-01) · Across 307 breakout runs, 67.3% of flagged dates were followed by gains versus 68.6% of other dates. The forecast missed the 1% improvement requirement.

**Break above a prior range** · Market trend · 20 sessions · Prior finding · Related

- **Rationale.** Breakouts may reflect persistent repricing after new information.
- **Evidence.** Brock et al. found support for range rules on the Dow from 1897–1986. Sullivan et al. show why the entire family of tested rules matters for inference.
- **Professional use.** Range breaks are described in academic work as popular trading rules. Current institutional use of a particular window is unverified.
- **Limitations.** Testing many ranges favors luck. This study overlaps the momentum question, so prioritize one trend test first.
- **Data needed.** SPY adjusted closes available. Candidate definition is today above the highest close of the preceding 63 sessions. Freeze a single lookback before scoring.
- **Forecast.** Probability of a gain from next open through session 20 on all eligible dates, conditional on breakout state.
- **Measure of success.** Brier skill versus historical up frequency. Count distinct breakouts and report both states.

[Brock, Lakonishok & LeBaron (1992) · Simple Technical Trading Rules](https://doi.org/10.1111/j.1540-6261.1992.tb04681.x) · [Sullivan, Timmermann & White (1999) · Data-snooping and rule selection](https://doi.org/10.1111/0022-1082.00163)

### STRUCT-01

[Rejected for 1%](MACRO_BATCH.md#struct-01) · Gains followed 64.7% of rising structures versus 71.4% otherwise. The forecast failed to improve on historical frequency.

**Higher confirmed swing highs and lows** · Market trend · 20 sessions · Prior finding · Indirect

- **Rationale.** Persistent buying pressure may lift both local peaks and troughs.
- **Evidence.** Lo et al. found incremental information in some algorithmically detected chart patterns. This gives no direct result for a higher-highs rule.
- **Professional use.** Chart analysis has a documented practitioner history. This specific pivot convention has no verified adoption.
- **Limitations.** Pivots can appear predictive if backdated. Their confirmation delay may consume any lead.
- **Data needed.** Check SPY high/low adjustment basis. Specify strict extrema, two bars each side and ties. Use only the last two confirmed peaks and troughs, starting on confirmation day.
- **Forecast.** Probability SPY gains from the next open through session 20.
- **Measure of success.** Brier skill versus expanding up frequency plus a mandatory replay proving no backdated pivots.

[Lo, Mamaysky & Wang (2000) · Foundations of Technical Analysis](https://www.nber.org/papers/w7613) · [Sullivan, Timmermann & White (1999) · Data-snooping and rule selection](https://doi.org/10.1111/0022-1082.00163)

### REV-01

[Rejected for 1%](MACRO_BATCH.md#rev-01) · A gain followed 61.9% of nonpositive weeks versus 59.6% of positive weeks. The difference did not improve probability forecasts overall.

**Short-term reversal** · Market trend · 5 sessions · Prior finding · Indirect

- **Rationale.** Temporary selling pressure may unwind after liquidity returns.
- **Evidence.** Lehmann found weekly reversals among individual winners and losers. This cross-sectional result may not transfer to a broad index.
- **Professional use.** The study concerns a long–short trading idea. No direct evidence for use of the proposed index signal.
- **Limitations.** A sharp market decline can continue through a crisis. Choosing extreme thresholds retrospectively introduces selection bias.
- **Data needed.** SPY adjusted closes available. Use sign of trailing five-session return as a single state and predeclare the expected reversal direction.
- **Forecast.** Probability of a positive return from next open through session five after each state.
- **Measure of success.** Brier skill versus historical up frequency. Require the forecast difference to agree with the reversal hypothesis before interpreting a gain as reversal.

[Lehmann (1990) · Fads, Martingales, and Market Efficiency](https://www.nber.org/papers/w2533) · [Sullivan, Timmermann & White (1999) · Data-snooping and rule selection](https://doi.org/10.1111/0022-1082.00163)

### DIR-SPY-001

**200-session average and direction** · Market trend · 20 sessions · Prior finding · Mixed

- **Rationale.** Trend persistence might change the probability of a gain.
- **Evidence.** The frozen test reduced probability error by 0.0665% with a 95% interval of −1.63% to +1.85%. Two of four periods improved. The primary verdict is inconclusive.
- **Professional use.** Moving-average rules have extensive published history. Both PulseWave classifiers always called up, matching the 67.85% always-up accuracy.
- **Limitations.** The registered 1% improvement floor was missed. The interval still includes worthwhile effects. Do not tune the window on these dates.
- **Data needed.** Completed on the registered SPY archive. Reuse the result and preserve the original run identity.
- **Forecast.** Probability of a positive return from next open through session 20 given close at or above versus below the 200-session mean.
- **Measure of success.** Brier skill versus historical up frequency. Keep this as a historical record, outside the active queue.

[PulseWave · Frozen SPY direction result](https://github.com/maslouppyramid/pulsewave/blob/c15aed3/docs/DIR-SPY-001.md) · [Brock, Lakonishok & LeBaron (1992) · Simple Technical Trading Rules](https://doi.org/10.1111/j.1540-6261.1992.tb04681.x)

### SIZE-01

**200-session average and move size** · Volatility and risk · 20 sessions · Prior finding · Exploratory

- **Rationale.** Prices below a long trend may accompany larger moves in either direction.
- **Evidence.** In the same study, absolute-move error fell 7.54% and all four periods improved. Median moves were 5.33% below the average and 2.30% at or above it.
- **Professional use.** Internal follow-up lead only. No external validation of this particular magnitude forecast was established.
- **Limitations.** One of 14 secondary comparisons, without multiplicity adjustment. Endpoint size misses losses that recover before the final close.
- **Data needed.** Reserve fresh SPY dates only. Freeze the new primary claim, sample size and minimum useful effect before examining them.
- **Forecast.** Median absolute return from next open through session 20, conditional on the original moving-average state.
- **Measure of success.** Mean absolute error in percentage points versus the historical median absolute move. Count disjoint windows.

[PulseWave · Frozen SPY direction result](https://github.com/maslouppyramid/pulsewave/blob/c15aed3/docs/DIR-SPY-001.md)
