# RS-06 · Standalone stock relative strength

Freeze before scoring. Development only. No combination with industry leadership, market regimes or packages. No production edits or locked holdout access. Previous [pilot](PKG6_PILOT_SPEC.md) dates and many companies overlap. This is a selected survivor sample. The classifications are static research proxies, with no claim to historical membership.

## Data and clock

Use only development names and the dated SPDR industry proxies listed in the manifest. Require at least two companies per group, no duplicate company and no overlap with the locked list. SPY and stocks use Tiingo adjusted closes and opens. Industry ETFs use RS-02 adjusted closes and open × adjusted close / close. Require valid positive prices and volume throughout on the SPY calendar from January 2015 through December 11, 2026. No imputation. The industry proxy can include the company. XSD represents the semiconductor cycle for equipment suppliers too. RTX and other reorganized histories can include predecessor businesses. Industry matching does not eliminate size, risk or factor exposure.

Use completed daily closes from January 2016, with prior history for warm-up and cooldown. A condition must turn from false to true. Accept the next new episode at least 21 sessions after the last accepted alert, independently per stock and test. Score only completed periods. Trade at the next session's adjusted open, exit at the close of session 21 counting entry day as one. Repeat at 63 sessions as a secondary check with the same alerts where complete. Isolate pending alerts from all scores. All comparisons are hypothetical individual decisions and cannot be compounded.

## Five independent questions

R is stock adjusted close divided by benchmark adjusted close. Positive 63-session strength means R(t) > R(t−63). Market uses SPY. All other rules use the assigned industry proxy.

| ID | Condition entering today | Decision tested |
|---|---|---|
| Market | Positive 63-session strength against SPY | Switch from SPY to stock |
| Industry | Positive 63-session strength against industry | Switch from ETF to stock |
| Breakout | R strictly exceeds all prior 63 closes of R while stock closes strictly below its prior 63-close high | Switch from ETF to stock before price confirms |
| Persistent | R(t) > R(t−21) > R(t−42) > R(t−63) | Switch from ETF to stock after three strong blocks |
| Fade | Nonpositive 63-session strength today, positive yesterday, and R(t−21) > R(t−84) | Switch from the stock to the ETF on loss of leadership |

These tests concern discrete ratio changes. No ranking on the existing composite score. No claims about institutional flows. No small-group quintiles. Overlap across rules is allowed. Do not pool alerts or count them as independent votes.

## Scoring

Primary metric for each test is mean 21-session net advantage of switching over retaining the original asset. Multiply gross wealth in the replacement by (1−c)/(1+c) with c = 10 bp per side. The original holding remains untouched. Positive favors switching even on Fade. Recheck at zero and 25 bp. Report fraction ahead, replacement profitability, mean gains and losses, median and worst net returns, worst and median adverse close relative to entry, advantage excluding five best outcomes, and the stock's gross return versus both SPY and industry. Report Fade's missed upside and avoided losses. Breakout separately tracks the first close above the fixed prior price high within the holding window and the median delay. A new high alone need not be profitable.

Use equal event weights. Preserve all same-date events in 10,000 circular resamples of six calendar months, seed 606, including empty months. Report marginal 95% intervals and two-sided Bonferroni intervals across the five primary means. A research lead needs at least 100 events, 20 stocks, 60 distinct months, 10 events in each of 2016–18, 2019–21, 2022–24 and 2025–end, a primary mean of at least +0.50 percentage points with adjusted lower bound above zero, positive means in three eras and at 25 bp, and positive same-date matched difference. Reject the stated minimum with sufficient coverage and adjusted upper bound below +0.50 points, otherwise inconclusive. Secondary analyses cannot promote a rule.

Match within industry and day to a different company outside the condition with no accepted alert in the current or preceding 20 sessions of that rule. Choose closest trailing 63-session standard deviation of daily adjusted returns, alphabetical ties, allow reuse. Require Breakout controls below their own prior price high and Fade controls positive yesterday and 21 sessions ago and still positive today. Report count and difference in net decision advantage versus applying the same switch to that peer, and both price-confirmation rates for Breakout. For market alerts also report stock less industry and industry less SPY to separate components. These diagnostics describe selection, without causal interpretation. Keep event records private. Save protocol, source hashes, tests, results and replay commands.
