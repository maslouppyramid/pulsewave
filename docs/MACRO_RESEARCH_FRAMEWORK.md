# PulseWave · Standalone macro research

**Phase 3A.1 · Framework v1 · Design only**

Each study answers one question about one indicator at one horizon. Its result is useful only if the reader knows **what was measured, what happened next, how much the indicator improved on a simple forecast, and how uncertain that improvement is**.

For example, “SPY is above its 200-day average” describes the market now. “SPY has a 60% chance of gaining over the next 20 sessions” is a forecast. If the historical chance was already 65%, 60% represents reduced optimism even though a gain is still more likely than a loss. The numbers in this example are illustrative.

## 1. Research order

The first design covers US equities. SPY represents large US stocks and is an imperfect proxy for the broader market. Claims about the real economy need economic data. Each question below has its own outcome and benchmark. Rows after direction are a research queue, with definitions to freeze individually.

| Study | First candidate to examine alone | What to predict | What to measure against a baseline |
|---|---|---|---|
| 3A.2 · Direction | SPY close relative to its 200-session average | Probability of a positive SPY return and size of the move | Probability error versus historical up frequency. Return error versus historical median |
| 3A.3 · Downside risk | 20-session SPY realized volatility | Any close at least 5% below the reference open within 20 sessions | Event probability error versus base rate. Also report missed events, false alarms and warning time |
| 3A.4 · Participation | Share of eligible stocks above a 50-session average | Probability that an equal-weight majority of the same eligible stocks advances over the next horizon | Probability error versus historical frequency. Report universe coverage and delistings |
| 3A.5 · Liquidity and credit | A credit spread, such as US high-yield option-adjusted spread | Probability of further spread widening over the next month | Probability error versus historical frequency and error in basis points versus no change. Credit stress is one aspect of liquidity |
| 3A.6 · Economic cycle | First-published manufacturing new orders | Next three months of industrial production growth | Forecast error in growth points versus persistence of the last known growth rate |
| 3A.7 · Inflation and policy | Latest available three-month core inflation rate | Next three months of core inflation, annualized | Error in annualized percentage points versus trailing twelve-month inflation. A policy-rate forecast needs a separate study |

For participation, fix constituents as of the forecast date, document treatment of exits, and retain an eligibility denominator. A fixed group of surviving stocks supports exploratory work only. For economic series, anchor observations to release timestamps and vintages. One monthly release repeated across twenty daily rows is still one observation. Use release horizons where appropriate and explicitly define first-print versus revised targets.

## 2. What the indicator must earn

- **A descriptive reading** requires a precise calculation, defined units, known data availability and sensible behavior on missing or stale data.
- **A predictive claim** additionally requires a future outcome, a usable baseline and a measurable reduction in held-forward forecast error. Every horizon gets its own result.
- **A decision rule** requires later research into its costs, trade-offs and opportunity loss. Defer that work. No entry filters, position sizing, combined scores, Package comparisons or dashboard changes belong to this stage.

For daily market series use **5, 20, 63, 126 and 252 trading sessions**, roughly a week, a month, a quarter, half a year and a year. A trailing lookback, forecast horizon and chart interval are independent choices. Pick one primary horizon before looking at results. Keep the others visible, including failures.

## 3. Reusable indicator record

Complete the design rows before any outcome calculation. Add results as new records so an agent can reconstruct rejected ideas as readily as successful ones.

| Record | Required content |
|---|---|
| Identity | Study ID, version, parent or replication ID, scope, prior tests and reasons for revisiting |
| Hypothesis | One falsifiable claim, predicted outcome, expected direction of effect and useful minimum improvement |
| Observation | Provider, series, universe, adjustment policy, units, timestamps, release lag, warmup and missing-data behavior |
| Formula | Indicator expression, parameters, ties, transformation into a forecast, and an example with invented numbers |
| Target | Reference price or release, observation clock, endpoint, horizon, outcome unit and label maturity |
| Comparator | Simple forecast available at the same time using the same eligible observations |
| Evaluation | Primary metric and horizon, secondary diagnostics, trial count, dates, purge rule, sample minimums and uncertainty method |
| Decision | Exact thresholds, rejection rule and conditions for an inconclusive result. State what confirmation would require |
| Reproducibility | Immutable code revision, input hashes, calendar, environment, random seed and configuration. Check for an identical earlier run |
| Results | Per horizon and time block, counts, coverage, benchmark, score, improvement, interval, error cases, stability, limitations, verdict and next question |

### Match the KPI to the claim

For direction or event probabilities, score each probability against an outcome of zero or one. **Brier score** is mean squared probability error. Lower is better. **Brier skill** is the fraction of baseline error removed. Zero means a tie. Negative means the benchmark did better. Check calibration by comparing predicted probabilities with observed frequencies.

For numerical forecasts, use **mean absolute error** in the target's units for a median forecast. Separate signed returns from absolute move size. A correct forecast of the size of a move may say nothing about its sign.

For a binary warning, report the complete table of true alarms, false alarms, missed events and correct quiet periods. Precision is the fraction of alarms followed by an event. Recall is the fraction of events flagged. The false-alarm share of warnings and the false-positive rate among quiet outcomes use different denominators. Always show the base rate, warning frequency and overlapping event windows. Count distinct episodes separately when evaluating lead time.

## 4. Evidence and verdicts

Use chronological development periods. At every fit, exclude labels whose end date is still in the future. Score the candidate and baseline on paired observations. Report missing forecasts and periods with too few examples. Preserve serial dependence when estimating uncertainty. Repeated dates around a single market shock can dominate the result.

| Verdict | Meaning |
|---|---|
| Untested | The design exists. There is no performance result |
| Inconclusive | Coverage, variation, sample size or precision is inadequate to decide |
| Rejected | Adequate evidence rules out the predeclared minimum useful improvement for the tested claim |
| Promising | The predeclared development criteria passed. Independent confirmation remains open |
| Validated | The unchanged claim passed its predeclared confirmation test on previously unseen evidence |

A positive secondary result creates a hypothesis for a separate test. It cannot rescue the primary claim. Track the whole family of attempted variants, including abandoned ones. Freeze a multiple-comparison plan before running a family as a competition. Never choose the most favorable lookback, horizon, universe or crisis period after seeing the scores.

## 5. Boundaries and handoff

The [earlier volatility study](MARKET_3A_RESULTS.md) found a difference in event rates. Its standing here is **promising for downside risk over 20 sessions**. That difference alone establishes neither calibrated direction forecasts nor a reason to trade. Preserve the earlier research as history.

The next specification is the [standalone SPY direction pilot](MARKET_DIRECTION_SPEC.md). At execution, keep a dedicated macro research record separate from trading Package scorecards. The existing 89-symbol holdout remains sealed. The 90 development symbols cannot create 90 independent histories of the same US market.

Only after individual results exist should Phase 3A.8 examine redundancy and incremental value. Phase 3A.9 may then propose an aggregate, with its own target, baseline and fresh validation. Defer industry, ticker and Package interactions until those independent claims are understood.
