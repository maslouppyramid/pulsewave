# RS-03 · Do changes in industry leadership give advance warning?

**Development only.** Register before scoring. The dates overlap RS-01 and RS-02. No new data purchases, individual stock tests, deployment, production signals, Package combinations or locked ticker access. The primary question concerns alerts. Trade outcomes are separate diagnostics.

## Clock and universe

Freeze the [RS-02 roster and sources](../backend/research/registry/relative_strength/RS-02.plan.json). Rank all eligible funds at each completed month-end from December 2015 through November 2026 by adjusted close divided by close eleven month-ends earlier, descending with alphabetical ties. Use strictly positive volume at both endpoints. This is the RS-02 return window brought forward one month. The skipped-month ranking for t+1 is already observable at t. Scoring that as a new outcome would give credit for information already known. Keep the new rank separate from RS-02 in the UI. Hold the eligibility thresholds fixed if a fund is missing. Require current and both preceding ranks for every classification. Never classify a missing rank as a loss.

Start alerts in February 2016 after two monthly changes. The primary outcome occurs at any of t+1 through t+3. Require a full three-month follow-up for rates. Withhold the latest three origins, even if an event already happened. If one of three ranks is missing, omit that fund's incomplete outcome from both rank and paired diagnostics and count it. Include all observable alerts in the separate return vs universe diagnostic. Report one-month rates on the same complete cohort. A signal repeated in a later month is a new observation. Count distinct funds and signal months, and give a separate sensitivity suppressing repeated alerts for the same fund and rule for the next two months. A month can produce more than one type of alert. Do not pool them.

## Three primary tests

Rank one is best. A gain is prior rank minus current rank. Thresholds are proposals, with no claim that these are optimal.

| ID | Eligible risk set | Trigger | Future event |
|---|---|---|---|
| EARLY | Currently ranks 5–9 | Crossed from 10 or worse last month | Reaches the top four |
| ACCEL | Currently ranks 5–9 and gained at least two places this month | Also improved last month, and this month's gain strictly exceeds last month's gain | Reaches the top four |
| FADE | Currently in the top four | Slipped at least one place since last month | Leaves the top four |

Example paths from oldest to newest are 12 → 11 → 8 for both EARLY and ACCEL, 7 → 8 → 6 for an ordinary rebound and 1 → 1 → 3 for FADE. Compare acceleration with other fast risers, not all industries. A fade tests lost leadership, not an outright price decline.

## Evaluation

Report unadjusted counts, hits, misses, control events, raw precision, one-month rate, first lead time and whether the event state holds at month three. Recall uses only events in the specified risk set. For the primary comparison stratify by exact current rank. Within each rank let A and C be trigger and other eligible observations. Compare event rates with weights A × C / (A + C), renormalized over supported ranks. This estimates a within-rank risk difference. The comparator is a historical comparison across dates, not a prospective probability estimate. No future value enters the trigger.

Resample whole months including all funds together in 10,000 circular six-month blocks of origins with seed 603. Recompute weights in each draw. Report marginal 95% and Bonferroni intervals across three primary tests, excluding undefined draws. Require at least 60 trigger and 60 control observations, 36 distinct trigger months, three supported ranks, 99% valid draws, at least ten triggers and a defined contrast per era (2016–18, 2019–21, 2022–24, 2025–end). Otherwise inconclusive. Research floor is +10 percentage points of event-rate improvement. Reject this minimum if the family-adjusted upper bound is below ten points. Promising requires meeting the floor, positive adjusted lower bound, positive lift in three of four eras and positive lift in the repeat-suppressed check. Else inconclusive. No automatic trading inference.

Secondary checks, without retuning or promotion:

* Within month, compare each alert with the closest non-alert in its risk set within two current rank places. Prefer the better rank on equal distance, allow reuse, count unmatched cases and report event-rate differences. For ACCEL also condition on rank and current gain bucket (2–3 or 4+). Exact-rank and nearby-rank results can disagree.
* Use the same monthly observations for a cost illustration. Enter at the first trading close after the alert, exit at the first trading close after the third following month-end. Require positive volume on all fills. Compute simple three-month returns from adjusted closes. Deduct round-trip friction using (1 − c)/(1 + c) on gross wealth at 0, 10 and 25 bp per side. Compare an alert purchase after costs against an already-held equally weighted eligible basket left untouched for the interval, and separately against an already-held nearby peer. For FADE switch into the comparator at cost versus keeping the flagged holding. Positive differences always favor acting. Report per-alert means, positive shares and negative underlying returns. These are overlapping hypothetical decisions, never a compounded portfolio. Also report a one-month holding at 10 bp. No cash-flow, tax or order-size assumptions beyond friction.
* Recheck transfer on the previously used Kenneth French value-weighted 49 industries for 1980–2015 signals with all outcomes completed by December 2015. Use ranks 1–10 and 11–24, a prior rank of 25+ for EARLY and a gain of at least six for ACCEL. Keep FADE as a slip of at least one place, which is a smaller proportional move. Use the same first two lag months, exact-rank estimator and no ETF fills. This is a different historical universe and a diagnostic only.
* Archive the most recent completed month’s classifications apart from scores. Preserve both positive and negative outcomes. Revisit breadth and company selection only in later studies.
