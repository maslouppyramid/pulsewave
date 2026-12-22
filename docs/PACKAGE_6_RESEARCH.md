# Package 6 · Relative strength and leadership

[Study protocol](PKG6_PILOT_SPEC.md) · [Inputs and sector membership](../backend/research/registry/relative_strength/RS-01.plan.json) · [All 15 comparisons](../backend/research/registry/relative_strength/RS-01.result.json) · [Research archive guide](RESEARCH_CHECKPOINT.md)

**Use relative strength first to explain leadership and prioritize research.** The strongest lead in our pilot is ranking industries. The current Package 6 numeric score underperformed its peers when used for stock selection. Keep the stock chart informative and remove any implication that a high rank alone warrants an order from future designs. No production behavior changed.

## Three comparisons on every chart

For liquid US equities use a common adjusted total-return series, aligned to completed sessions. Relative strength here means comparative performance. RSI is a separate oscillator computed from one instrument’s advances and declines.

| Question | Comparison | What it tells us |
|---|---|---|
| Where is leadership moving? | Industry versus broad market, then rank across industries | Which groups are gaining ground and which are fading |
| Is the company adding anything? | Stock versus industry, then rank within the peer set | Whether a stock is keeping up with closer alternatives |
| Is holding the asset making money? | Stock versus SPY, plus the stock’s own signed return and trend | Whether relative resilience coexists with an absolute loss |

**Example.** Over 63 sessions an illustrative stock gains 8%, its industry gains 14% and SPY gains 4%. The stock beats SPY by 4 percentage points but trails its industry by 6. A market-only badge misses the reason for the gain. Review alternatives in that group. If the same stock falls 4% while its industry falls 9% and SPY falls 6%, it is relatively resilient and still losing money.

Use a rebased ratio line of 100 × (stock / benchmark) divided by its initial value. For return attribution use percentage-point differences on identical dates. Stock minus market equals stock minus industry plus industry minus market. Do not add these three numbers into a score. A common benchmark also cancels when ranking simple same-period excess returns. Changing the comparison group matters.

For a US semiconductor name, show SPY and a documented semiconductor proxy such as SOXX, plus a peer rank only if membership is credible. Check the ETF’s constituent weights. A large component partly benchmarks itself. Prefer a lagged, leave-one-out peer basket for research and report the result against the investable ETF separately. Store instrument ID, peer classification, weight, benchmark, currency, effective dates and availability date. Never infer an industry from a user folder. Treat unmatched stocks as unclassified, funds as funds and international shares, commodities and crypto as separate markets with appropriate clocks and benchmarks.

## What PulseWave computes today

The [engine](../backend/packages/pkg6_relative_strength.py) compares adjusted prices with SPY. It displays relative strength, its 50-day or 10-week average, Mansfield strength against a 252-day or 52-week average of the ratio, distances from highs and approximate 1/3/6-month excess returns. Positive Mansfield means the ratio is above its trailing average. The excess-return fields labeled alpha are simple differences without a risk model.

The [pipeline](../backend/run_pipeline.py) ranks the watchlist by Mansfield + 0.35 × three-month excess in points + 0.25 × signed percent distance from the high. The bullish badge follows a different rule using five related checks and an override. Rank, badge and a crossover describe different claims. Neither price nor ratio data identifies institutional buyers.

Before treating these as alerts, address the following issues.

* Missing scores currently enter the rank at zero, which can put an unscored stock ahead of a known laggard. Short histories can use a shortened Mansfield baseline. Show the effective history, suppress incomplete ranks and display the eligible count. For a full 252-bar baseline the existing shortened-window code needs 257 aligned observations.
* The current delta labeled five bars compares the last value to the fifth from last, four intervals apart. Standardize the definition before using it for alerts.
* Rankings can change when the watchlist changes. Keep a dated research universe separate from a personal list. Record effective dates and the latest aligned timestamp. Show “stale” instead of carrying a missing comparison forward.
* The 18% price-high and 8% relative-high tolerances and existing score weights are heuristics. Do not present the check count as a calibrated probability. Keep any Elliott Wave commentary outside the independent Package 6 evidence.

## What we tested

Signals formed at month-end, entries at the next session close, then held to the following rebalance. We modeled 10 basis points on each dollar traded in both portfolios including entry and exit. Positive differences favor the first basket. A basis point is 0.01 percentage point. Intervals are exploratory 95% paired six-month block estimates. The observations are months, not thousands of independent stock selections.

| Comparison | Months | Mean monthly difference | Interval in bp | Months ahead |
|---|---:|---:|---:|---:|
| Top ten industries vs all 49 | 560 | +20.5 bp | −0.9 to +42.6 | 55.5% |
| Top ten vs bottom ten industries | 560 | +51.1 bp | +10.0 to +92.0 | 57.1% |
| Top ten vs all, equal weights inside each industry | 560 | +43.3 bp | +16.9 to +70.2 | 58.6% |
| Current score, top two per sector vs sector-matched peers | 154 | −28.8 bp | −56.2 to −0.4 | 43.5% |
| Current score, top twelve vs all 50 stocks | 154 | −21.8 bp | −53.8 to +10.4 | 47.4% |
| Prior-month / twelve-month ranking, top two per sector vs peers | 154 | −17.0 bp | −50.1 to +16.0 | 46.8% |
| Current sector selections with 200-day filter vs unfiltered | 154 | −13.8 bp | −34.8 to +4.5 | 18.8% |
| Filtered vs same exposure distributed over all selections | 154 | +1.6 bp | −7.0 to +10.5 | 20.1% |

**Industry interpretation.** From January 1980 through August 2026 signal dates, the main test ranked industries on growth from twelve month-ends ago through the prior month-end, skipping the latest month. It used value weights inside industries and equal weights across the chosen industries. No Package 6 score was applied to industries. The leading basket beat all 49 on average in each of four periods, though its interval includes zero. At 25 bp trading cost the gap fell to +13.8 bp. The larger top–bottom spread is a comparison of two long baskets. It includes no borrow or short execution assumptions. In 13.0% of all months, leaders beat the reference while losing money. Worst month-end drawdown was 56.1% versus 54.5% for all industries.

**Ticker interpretation.** January 2014 through October 2026 signal dates used only 50 selected development names in six broad sectors. No locked ticker was touched. Equal sector weights isolate stock selection. The top two per sector trailed in every period and by 22.4 bp per month even before assumed costs. We checked the numeric reproduction against the live function for all 50 stocks at the first and last signals. The pilot does not evaluate every daily entry, the weekly badge, or every short-term pattern. Static sector labels, survivor selection and small groups limit generalization. A weak top basket is insufficient reason to buy laggards.

**Combining trend with strength.** Putting each selected stock’s slot in cash below or at its 200-day average reduced the worst month-end drawdown from 33.4% to 20.8%, while compounded annual growth fell from 12.2% to 10.9%. At the same average 94.9% exposure, proportional cash reduction had a 26.5% drawdown. The filter beat that matched portfolio by only 1.6 bp a month on average. The low strict win rates include many ties when the filter changed nothing. Evaluate the filter on drawdown and lost upside. Cash earns zero here.

All results are exploratory. The French portfolios are reconstructed research series with annual membership changes. Individual names and real implementation costs differ from a tradable ETF basket. A one-close delay cannot guarantee timely historical publication. The tests share data with earlier work, use multiple comparisons and have no fresh confirmation. The prior BREADTH study asked whether most industries would rise. This test asks which groups lead, even in a decline.

## Proposed alerts to evaluate next

These are proposed experiments. Only the basket comparisons above have been scored. Treat timestamps as end of completed session, use the next tradable open for new event tests, track 21 sessions as primary and 63 as a secondary diagnostic, and confirm slow changes only on completed weeks or months. Show daily changes in Portfolio. Trigger once on entry, reset on exit and group repeated alerts within the primary horizon.

| Scenario | Proposed trigger | Action in PulseWave | Outcome to score |
|---|---|---|---|
| Industry rotation | Industry enters the top fifth on the monthly ranking after being outside it | Open the industry shortlist and show new entrants and displaced groups | Forward industry excess over all groups, persistence, turnover and maximum adverse move |
| Strength inside a leading group | Strong industry plus stock first enters the top fifth of an adequately sized peer set with positive 63-session peer excess | Prioritize company review and show alternatives | Incremental stock excess over industry and over the industry-only selection |
| Early relative breakout | Stock / industry closes above the previous 63-session ratio high while price remains below its prior 63-session high | Set a price confirmation watch | Fraction making a price high within 21 sessions versus matched non-alerts, lead time and false alarms |
| Industry carries a laggard | Industry beats SPY over 63 sessions while stock trails industry over 21 and 63 | Compare a portfolio holding with peers | Subsequent relative shortfall, recovery rate and cost of replacing it |
| Resilient in a decline | Stock beats industry and SPY over 21 sessions while its absolute return is negative | Keep on recovery watch and show absolute loss | Further drawdown, time to recover, excess and absolute returns separately |
| Leadership failure | Former top-fifth stock falls below the median and its stock / industry ratio closes below its 10-week mean | Review the thesis and exposure | Avoidable 21-session loss versus holding, missed rebound and churn |
| Concentrated leadership | Industry beats SPY but fewer than half its eligible members beat SPY over the same 63 sessions | Flag dependence on a few names | Relative performance of narrow versus broad leaders, reversal frequency and drawdown |

Require a credible peer count before displaying quintiles, for example at least 15 investable members. Do not apply this proposed cutoff to the historical top-two sector pilot. For each alert record the as-of universe, peers, rank change, trigger, reference, entry and exit, data freshness, transaction costs, worst interim move, and both absolute and relative outcomes. Report alert count and distinct episodes alongside precision. Compare with the same eligible dates, matched by sector and recent risk. Preserve failures.

## Which indicators to add, and when

1. **Absolute trend.** Keep the price-above-200-day flag as a separate risk context. The pilot quantified its return trade-off.
2. **Industry breadth and concentration.** Compare rank alone with rank plus the share of members outperforming. Measure whether it reduces failed rotations. Require dated constituent data including exits.
3. **Volatility and beta.** Compare raw ranking with ranking on trailing residual returns using only past market and industry sensitivities. Also match portfolio risk. Test drawdown and after-cost returns around sharp rebounds.
4. **Proximity to the 52-week high.** Test removing this component from the existing score before adding a second high-based rule. Keep the remaining weights fixed. Measure whether the high actually adds information.
5. **Earnings surprises and volume.** Test each alone against the same strength baseline. Use timestamped actuals and contemporaneous consensus, then separately test volume relative to normal turnover. Do not infer buying pressure from high volume alone.
6. **Other Packages.** Defer Elliott Wave and macro interactions. If revisited, compare the original rule, the new feature alone and the combination on identical dates. Require incremental performance after costs and disclose missed opportunities.

## Evidence and boundaries

* [Jegadeesh & Titman, 1993](https://ideas.repec.org/a/bla/jfinan/v48y1993i1p65-91.html) document intermediate-horizon winner and loser spreads. [French’s momentum construction](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_mom_factor.html) supplies the prior 2–12 month convention. Our long-only portfolios omit the factor’s size sorts and short side.
* [Moskowitz & Grinblatt, 1999](https://ideas.repec.org/a/bla/jfinan/v54y1999i4p1249-1290.html) find strong industry momentum and weaker stock momentum after controlling for industries. [French’s 49 industries](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_49_ind_port.html) use annually refreshed SIC assignments. These studies motivate separating the two levels.
* [George & Hwang, 2004](https://doi.org/10.1111/j.1540-6261.2004.00695.x) study proximity to the 52-week high. [Blitz, Huij & Martens, 2011](https://ideas.repec.org/a/eee/empfin/v18y2011i3p506-521.html) examine residual momentum. Neither validates PulseWave’s weights.
* [Chan, Jegadeesh & Lakonishok, 1996](https://ideas.repec.org/a/bla/jfinan/v51y1996i5p1681-1713.html) examine earnings and price momentum. [Lee & Swaminathan, 2000](https://ideas.repec.org/a/bla/jfinan/v55y2000i5p2017-2069.html) show why the relationship between turnover and momentum depends on horizon.
* [Daniel & Moskowitz, 2016](https://ideas.repec.org/a/eee/jfinec/v122y2016i2p221-247.html) describe momentum crashes around high-volatility rebounds. [AQR research on trading costs](https://www.aqr.com/Insights/Research/Working-Paper/Trading-Costs-of-Asset-Pricing-Anomalies) motivates measuring turnover. Our cost assumptions are illustrative.
* [iShares MTUM](https://www.ishares.com/us/products/251614/ishares-msci-usa-momentum-factor-etf) demonstrates practical use of price momentum in a fund. It gives no evidence of adoption or validation of the precise Mansfield score or alert thresholds.

**Priority for the next independent study.** Register a live-implementable industry rotation test with a dated investable ETF universe, explicit inception and closure rules, locked ranks, realistic trading costs and an equal-weight universe benchmark. Require incremental after-cost returns and measure risk before adding a ticker filter. The current sample is already observed.
