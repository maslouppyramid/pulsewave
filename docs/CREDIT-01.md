# CREDIT-01 · Did credit stress warn of a new US recession?

**Reject this standalone forecast for the specified minimum improvement.** Using the excess bond premium (EBP) raised probability error by 15.43% compared with the historical frequency of recession starts. The separate high-EBP warning caught two of four downturns. Keep the warning out of the dashboard.

[Registered design](CREDIT-01_SPEC.md) · [Plan and data hashes](../backend/research/registry/market/CREDIT-01-v1.plan.json) · [Aggregate results](../backend/research/registry/market/CREDIT-01-v1.result.json) · [Research roadmap](MACRO_RESEARCH_MASTER_PLAN.md#credit-01)

## Test and scope

The Federal Reserve Board’s EBP measures the component of corporate credit spreads left after accounting for estimated default risk. For each month-end, we asked whether a **new** NBER contraction would begin in any of the next twelve months. A contraction begins in the month following a peak. A recession already underway does not count as a new start. All months were retained, including those later classified as recession months.

We used only EBP as the predictor in a probit model. We did not use the broader credit spread or the Fed’s fitted probability. The [original Fed study](https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/recession-risk-and-the-excess-bond-premium-20160408.html) includes a different event definition and in-sample estimates. The PulseWave result applies to this specific onset question.

**Retrospective only.** The [Fed CSV](https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/files/ebp_csv.csv) contained 647 readings from January 1973 through November 2026. We could not verify a complete first-release archive. We assumed one month between the observation month and forecast month and tested two months separately. Neither assumption eliminates revisions to the series or possible hindsight in its construction.

## Forecast quality

| Forecast month | Forecasts | EBP probability¹ | Baseline¹ | Observed¹ | Error reduction |
|---|---:|---:|---:|---:|---:|
| 1984–92 | 108 | 27.46% | 29.21% | 11.11% | −1.66% |
| 1993–2002 | 120 | 20.92% | 19.66% | 10.00% | −15.20% |
| 2003–12 | 120 | 17.84% | 15.80% | 10.00% | −48.33% |
| Jan 2013–Nov 2025 | 155 | 13.68% | 14.95% | 7.74% | −0.55% |
| **All** | **503** | **19.36%** | **19.34%** | **9.54%** | **−15.43%** |

¹ Mean forecast probability and share of forecast months followed by an onset within a year. The 48 positive windows represent only four recessions.

The mean squared probability error was 0.11098 for EBP and 0.09615 for the benchmark. The paired 95% interval for error reduction ran from −38.44% to −0.58%. Its upper end fell below the required +1%. No period improved. EBP forecasts averaged 17.25% ahead of onsets and 19.58% on other dates. The 11 forecasts at 40% or higher produced no onsets.

- Both models trained on the same completed windows through the last turning point the NBER had announced at the time. The conservative delay left the historical rate stale during long expansions. The first fit used 106 origins and three distinct starts.
- Error increased 15.33% with a two-month lag. Removing each recession’s twelve lead months separately left error increases from 15.37% to 17.56%. Restricting to the 424 windows ending through April 2020 raised error by 17.92%. That subset covers only two of the twelve lead months for the March 2020 onset.
- The 79 windows ending after the last announced trough use provisional chronology. This group includes ten windows already containing the March 2020 onset. From May 2016, after publication of the Fed note, error increased 0.98% across 115 forecasts with only one recession start.
- All 5,000 paired circular resamples of 24-month segments were valid. Resampling cannot increase the number of independent business cycles. This interval conditions on the fitted forecasts and revised data.

## Would the warning have arrived in time?

The diagnostic flagged an EBP reading at or above the 90th percentile of eligible training readings. This threshold is separate from the probability model.

| First contraction month | First qualifying warning in prior year | Lead | Alert months in prior year |
|---|---|---:|---:|
| Aug 1990 | Aug 1989 | 12 months | 6 |
| Apr 2001 | Jun 2000 | 10 months | 10 |
| Jan 2008 | None | — | 0 |
| Mar 2020 | None | — | 0 |

Of 66 flagged months, 16 correctly preceded a new recession, giving 24.24% precision. The remaining 50 were false alarms for this target, or 10.99% of the 455 negative months. The 66 flags formed 12 consecutive runs. Two runs included a correct warning.

**Exploratory timing check after scoring.** Of the 50 false-alert months, 26 were already in an NBER recession when the forecast was issued. Eight were during 2001, seventeen during 2008–09 and one during 2020. The other 24 were expansion months. This breakdown uses hindsight solely to describe errors. It does not establish whether EBP could identify an ongoing recession in real time. No original score or verdict changed.

## Replication

[US cycle dates](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions) and [announcement dates](https://www.nber.org/research/business-cycle-dating/business-cycle-dating-committee-announcements) matched the earlier chronology. Pre-1978 dates were treated as known by 1984. The source snapshot was downloaded on 21 December 2026. The Fed file’s last-modified date was 11 December 2026.

Registration 7bc3a46 and engine 4dc5177. From the repository root run `python -m backend.research.credit_data` to prepare sources, then `python -m backend.research.credit_study` to score or reuse the trial. If the sources change, restore the frozen normalized input at `backend/.cache/credit/CREDIT-01-input.json` instead of rebuilding it. Monthly audits and input snapshots remain outside Git. Independent calculations verified both lag assumptions, nine fits per lag, 1,006 forecasts, lead times, exclusions and uncertainty bounds.

Next data check is [BREADTH-01](MACRO_RESEARCH_MASTER_PLAN.md#breadth-01). Verify historical constituents and delisting treatment before evaluating market participation. No changes to Packages, production or the locked universe.
