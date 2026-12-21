# CURVE-01 · What does the US yield curve tell us about recession risk?

**Promising in the registered historical test, fragile in the recent extension.** The curve improved probability forecasts by 27.31% through the last confirmed trough. Counting later months as expansions reduced the improvement to 2.27%. Retain the spread for economic research. Do not activate Portfolio alerts, infer stock returns or promote a trading rule.

[Specification](CURVE-01_SPEC.md) · [Input and plan fingerprints](../backend/research/registry/market/CURVE-01-v1.plan.json) · [Aggregate scorecard](../backend/research/registry/market/CURVE-01-v1.result.json) · [Roadmap](MACRO_RESEARCH_MASTER_PLAN.md#curve-01)

## The cutoff changes the conclusion

A forecast issued using the January spread asks whether the US will be in recession **the following January**. A downturn ending in December counts as an expansion at that January horizon. A monthly probit model maps the continuous 10-year minus 3-month Treasury spread to a probability. The benchmark is the historical recession frequency among exactly the same settled training observations.

| Target months | Months | Recession months | Model Brier error | Baseline error | Relative error reduction |
|---|---:|---:|---:|---:|---:|
| Jan 1983–Apr 2020 · primary | 448 | 36 | 0.05900 | 0.08117 | +27.31% |
| May 2020–Nov 2026 · provisional only | 79 | 0 assumed | 0.13117 | 0.01629 | −705.24% |
| Jan 1983–Nov 2026 · combined | 527 | 36 assumed | 0.06982 | 0.07144 | +2.27% |

Lower Brier error is better. The very large negative percentage in the second row reflects a small baseline error in a period classified entirely as expansion. Averaging the percentages would be misleading. The combined row uses the underlying monthly errors.

The primary horizon ends at the most recent NBER trough on record, April 2020. The [NBER announced it in July 2021](https://www.nber.org/research/business-cycle-dating/business-cycle-dating-committee-announcements). This cutoff selects a period ending during a recession. The separately specified extension assumes the subsequent expansion continues through November 2026 under the 21 December 2026 snapshot. Those later labels never enter training. Their omission from the primary period matters. The inversion from November 2022 through November 2024 alone produced 25 consecutive alerts for provisionally expansionary months.

## What passed and what remains uncertain

- Probability error improved in all four target periods. The reductions were 40.16% in 1983–92, 37.76% in 1993–2002, 7.86% in 2003–12 and 53.22% in January 2013–April 2020. The required minimum was three positive periods and 1% pooled skill.
- The primary 95% interval was +14.37% to +58.29% using 5,000 valid paired resamples of 24-month blocks. Average forecasts were 21.01% for actual recession months and 5.68% for expansion months. All support checks passed. There were only **four recessions**. Resampling months cannot create additional independent crises or account for a different regime.
- Baseline risk averaged 16.12% against 8.04% observed in the primary sample. The model averaged 6.92%. Conservative label availability leaves the benchmark high and stale for long expansions. The 27.31% improvement is specific to that comparison. It is neither an accuracy percentage nor an investment return.

| Forecast probability band | Months | Mean forecast | Observed frequency |
|---|---:|---:|---:|
| Under 10% | 336 | 2.64% | 2.08% |
| 10% to under 20% | 69 | 14.62% | 13.04% |
| 20% to under 40% | 41 | 27.25% | 46.34% |
| At least 40% | 2 | 42.18% | 50.00% |

The model underestimated risk in the 20–40% band. Two observations in the highest band are insufficient to judge its reliability.

## How useful was inversion as a warning?

An inverted spread means the monthly mean is strictly negative. This separate diagnostic ignores how steep the curve was.

| Recession months under NBER convention | Mean probability | Months inverted a year earlier | Skill after excluding this recession |
|---|---:|---:|---:|
| Aug 1990–Mar 1991 | 21.99% | 3 / 8 | +31.15% |
| Apr–Nov 2001 | 30.03% | 5 / 8 | +27.15% |
| Jan 2008–Jun 2009 | 16.08% | 5 / 18 | +41.58% |
| Mar–Apr 2020 | 25.42% | 0 / 2 | +27.48% |

The exclusions retain all expansions and the original fits. No single recession explains the historical gain. A negative monthly spread preceded at least one target month in three of four recessions, but only **13 of 36 recession months** overall. The 2019 inversion was too late to match the brief 2020 recession at exactly twelve months.

In the primary test, 9 of 412 expansion months generated false alarms. Of 22 inverted readings, 13 matched a recession month (59.09% precision). The four inversion runs matched three recessions as two runs preceded the same downturn. Adding the provisional months brings the totals to 45 false alarms and 13 hits in 58 alerts (22.41% precision). Only four of nine runs matched. Consecutive alerts can describe one prolonged episode.

## Data, timing and replication

Every scored spread is an average of daily [T10Y3M](https://fred.stlouisfed.org/series/T10Y3M) readings. All 539 complete monthly means through November 2026 agreed within one basis point with [the monthly series](https://fred.stlouisfed.org/series/T10Y3MM). Only origins through November 2025 have complete targets. The 240 earlier training inputs from 1962–81 use the [New York Fed’s bond-equivalent bill spread](https://www.newyorkfed.org/research/capital_markets/ycfaq), a different rate convention. No New York Fed forecasts entered the study.

The [NBER chronology](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions) treats the peak as the last expansion month and the trough as the last recession month. Twelve published turning-point announcements were checked from 1980 onward. Dates before the committee’s formation were treated as known by 1982. For each forecast use labels only through the most recently announced turning point. For example, the July 1990 peak entered training in April 1991, and the March 1991 trough in December 1992. This yielded ten distinct fits across 527 forecasts. The first fit used 223 months and three completed recessions. The measure is reconstructed using current historical yields, without a complete as-issued yield vintage archive.

Registration d7c3a33, engine 9b238d7. Use the registered Python environment. Run `python -m backend.research.curve_data` to prepare the frozen input and `python -m backend.research.curve_study` for the trial. A matching result is reused. If source history changes, restore the registered normalized file under `backend/.cache/curve/CURVE-01-input.json`. External files and individual forecasts stay outside Git. A separate implementation checked the announcement clock, all 527 probabilities, error ratios, warning counts, recession exclusions and interval with a second solver and resampling method.

**Next question.** Can VIX forecast the magnitude of realized volatility over the next 30 calendar days? Keep IV-01 independent. For CURVE-01, preserve future as-issued inputs and compare against a stronger predeclared benchmark on fresh evidence before considering a user-facing signal.
