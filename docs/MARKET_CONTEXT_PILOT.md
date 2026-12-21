# PulseWave · Market and industry context

**Deferred until standalone studies are complete.** See the [current macro framework](MACRO_RESEARCH_FRAMEWORK.md).

**Earlier proposal** · Use completed daily bars to explain each Portfolio symbol from the top down. Keep the existing Elliott Wave labels and Package rules during development. This proposal does not enable automated monitoring or change any trade decisions.

## First question to test

When a semiconductor stock is beating its industry, does it matter whether that industry is also beating the market? Test whether that combination improves subsequent 20-session returns versus the market, after accounting for market direction. Separately check whether adding this context to existing Package 1 setups improves net expectancy compared with those same setups alone.

Start with semiconductors. The working snapshot contains SPY, QQQ, IWM, SMH, SOXX and several chip stocks. The private research archive also contains SPY, QQQ, IWM and SMH. SOXX is available for the recent comparison only. Use SMH consistently as the primary industry benchmark. Establish benchmark mappings independently of personal folders. For a ticker without a defensible mapping, show industry as unavailable.

## Sample daily review

**AMD · 18 Dec 2026 · saved PulseWave snapshot**
The three columns describe trailing changes over trading sessions. All calculations use matching daily closes from that snapshot. Spreads are percentage points, calculated before rounding.

| Evidence | Short · 20 | Medium · 63 | Long · 252 |
|---|---:|---:|---:|
| Broad market · SPY | +1.94% | −5.66% | +9.86% |
| Industry · SMH | +5.17% | −21.04% | +39.15% |
| SMH minus SPY | +3.23 pp | −15.38 pp | +29.29 pp |
| Stock · AMD | +4.83% | −16.68% | +158.87% |
| AMD minus SMH | −0.33 pp | +4.36 pp | +119.72 pp |
| AMD minus SPY | +2.90 pp | −11.02 pp | +149.01 pp |

Over 20 sessions, AMD beat the market but trailed its industry slightly. Over 63 sessions, it lost less than the industry while still falling nearly 17%. Over 252 sessions it led both benchmarks. These comparisons answer different questions. A single green or red badge would hide the distinction.

**What to watch next** · Does AMD start outperforming SMH over 20 sessions while SMH continues to lead SPY? Is the 63-session industry gap narrowing? A daily report should identify changes since the previous completed session and link the evidence to the chart. The example describes a single historical snapshot and establishes no predictive edge.

## Proposed evidence by layer

1. **Market direction and risk.** Show SPY return and drawdown on each horizon. For trend confirmation test price relative to its 200-day average and the slope of its 50-day average. Track 20-day realized volatility against its own trailing distribution. Compare QQQ and IWM to SPY for leadership. These ETFs alone cannot establish market breadth. Add breadth only with a defined historical universe and coverage counts.
2. **Industry leadership.** Show SMH absolute return alongside its excess return over SPY. Check agreement with SOXX where dates overlap. Later measure the share of eligible peers beating SPY. A rising industry in a declining market is different from an industry simply declining less.
3. **Ticker leadership.** Show stock return, excess over SMH and SPY, and eventually rank among eligible peers. Retain Package 1's independent setup and invalidation. Reuse Package 6's relative-strength calculations where definitions match. Its current rank covers the watchlist and cannot substitute for a peer rank.

**Economic macro data** can follow in a separate study. The archive contains Treasury and high-yield bond ETFs including IEF, TLT and HYG. Their prices are proxies with interest-rate and duration exposure. For economic releases such as inflation and employment, use values and vintages known on each publication date. Keep these distinct from price-based market direction.

## Research and delivery sequence

- **Define the evidence.** Compute trailing return as close today divided by close N market sessions ago, minus one. Require both dates and compatible adjustments. Display as-of date, benchmark, horizon, price change, relative change, coverage and the previous session's value. Flag stale data and missing evidence explicitly. Use a small neutral band only after its definition is agreed and tested.
- **Register the test before running it.** Start with 63-session leadership and a fixed 20-session forward horizon. The other two lookbacks provide context. On each eligible decision date compare stocks beating SMH with and without SMH beating SPY, stratified by the sign of SPY's 63-session return. Use next-session execution and consistent trading costs. Report the difference in mean forward excess return, sample size by period, downside and uncertainty. Cluster overlapping observations by time and account for common industry exposure. Verify adequate independent observations before interpreting results.
- **Validate independently.** Follow the research ledger. Start on discovery data, freeze definitions, then use chronological development windows. Account for overlapping outcome windows and point-in-time membership. Keep the locked holdout sealed during design. Package 1 already uses SPY filters. Compare any extra filter against that exact baseline and report retained trades, net expectancy in R and drawdown. Preserve negative results.
- **Deliver a daily review.** First present the evidence for one symbol at a time alongside its existing chart. Then summarize changes across Portfolio after the close, prioritize data gaps and material changes, and avoid duplicate alerts. The browser list can filter available results immediately. Scheduled private analysis requires a private way to supply portfolio membership and a current feed for every covered ticker. Archived and CSV symbols must show their actual dates.
