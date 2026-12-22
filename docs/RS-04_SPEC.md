# RS-04 · What drove an industry across the halfway mark?

Register before splitting results. Development only. Both the ETF and earlier portfolio data were previously inspected in [RS-03](RS-03.md). No holdout access, stock tests, live signals, package combinations or changes to the application.

## Population and clock

Reproduce all 138 EARLY crossings and 41 subsequent hits in RS-03. Use its frozen 18 industry ETFs and 127 signal months from February 2016 to August 2026. A fund moved from rank 10 or worse last month to ranks 5–9 now, with three consecutive observed ranks. The primary event is a top-four rank at any of the next three month-ends. Keep the three latest incomplete months separate. Use the same adjusted prices and positive endpoint volume. Do not impute missing prices. Rank one is best, break ties alphabetically.

## Accounting for the change

For each crossing use the same eligible peers for the four rankings below. Require positive volume at all four price endpoints and both original ranks unchanged when recomputing on that common set. Label any changed rank as unmatched and exclude it from mechanism comparisons. Let P be adjusted close and t the current month-end.

| Rank | Ratio | Interpretation |
|---|---|---|
| A | P(t−1) / P(t−12) | Previous eleven months |
| B | P(t−1) / P(t−11) | Drop the oldest month only |
| C | P(t) / P(t−12) | Add the newest month only |
| D | P(t) / P(t−11) | Current eleven months |

Average each change over both possible orders. New month contribution = ((A−C) + (B−D)) / 2. Expiry contribution = ((A−B) + (C−D)) / 2. They sum to A−D, can be negative and refer to places gained, not flows or causes. For monthly performance compare each simple return with the equally weighted mean of the other common funds in that month.

* **Fresh** requires a strictly larger new contribution, positive new return and outperformance of peers.
* **Defensive** requires a strictly larger new contribution, negative new return and outperformance of peers.
* **Expiry** requires a strictly larger expiry contribution and an old return below the peer mean. Separately count absolute losses rolling out.
* **Mixed** includes equal contributions, zero new return when new dominates, and cases that miss the relative performance conditions. Report separately. Do not force them into one of the three groups.

## Three comparisons

For each named mechanism compare to all other attributable crossings including Mixed at the same current rank. This tests added information beyond the crossing. Use RS-03 exact rank weights, 10,000 circular six-month block draws over the full calendar with seed 603 and Bonferroni intervals for three comparisons. Use its unchanged decision rules including minimum 60 per arm, 36 alert months, three shared ranks, 9,900 valid draws, 10 alerts and estimable contrast in each era. An underpowered group remains inconclusive. Require at least +10 percentage points, adjusted lower bound above zero, positive difference in three of four eras and positive repeat-suppressed lift for further development. Reject for the stated minimum only with sufficient support and upper bound below +10 points.

Report raw counts, month-three persistence and a secondary comparison to ordinary non-crossers in ranks 5–9. Repeat the primary comparison on the earlier 49 French value-weighted industries from RS-03 using ranks 25+ to 11–24 and future top ten. This is a separate historical check with different portfolios. Report all differences including reversals. Do not use it to override the ETF decision.

For each group and all crossings, illustrate the RS-03 switch into a fund against retaining the equally weighted eligible basket over three months, next-session closing fills, with 0, 10 and 25 bp charged per side. Report mean excess, win share, frequency of underlying losses and descriptive 95% intervals for mean excess at 10 bp using the same block draws. These overlapping decisions are not a compound strategy. No rule selection by return. Keep individual calculations local and save aggregate results, source fingerprints and code.
