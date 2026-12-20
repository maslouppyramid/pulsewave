# PulseWave operating notes

Use [Pages](https://maslouppyramid.github.io/pulsewave/) for the published dashboard. The [roadmap](PLATFORM_PLAN.md) records the pre-implementation review. For production rules use the [registry](../backend/research/registry/EXPERIMENT_LOG.md) and the matching tag. The Antigravity handoff is historical.

## Workbench

Open [AAPL weekly](https://maslouppyramid.github.io/pulsewave/#/chart/AAPL?tf=weekly&pkg=1). A link stores the symbol, daily or weekly interval and Package. Custom studies are local to the current browser profile and origin. They persist across symbols and Packages. Adding a ticker locally does not change the server's ingestion universe.

Use **Indicators** to add EMA, SMA or RSI, change color, hide a line or remove it. The custom lines use the close prices in the published candle window. Averages require the specified number of observations and RSI requires that many price changes. EMA uses the first close as its seed. RSI uses exponentially smoothed gains and losses with alpha 1/period, starting from the first change. A flat series gives 50. The default Package 1 EMA pair comes from the backend and can have a longer warm-up. Custom studies are visual only. New strategy inputs need their own reference checks before promotion.

The top bar reports the last daily session and Package 1 release. The inspector gives the last chart bar, which can be earlier on a weekly chart. Package 1 v1.2 retains the daily v1.1 long rules. Package 6 currently has no separate release tag. Its rank is relative to the monitored list.

## Publication

The US equity job checks the last completed XNYS session including holidays and short days. A run can finish successfully while still filling the Tiingo cache. A 45-request cap allows the second run to resume using the actual latest bar of each series. If the expected session is missing for any ticker or SPY, keep the last complete release and investigate the job warning. A persistently unavailable ticker can prevent updates of the entire list.

Schema 2 identifies a single calculation with an ID, code revision, last session, next market close and Package metadata. The ID must agree across all files. The frontend marks the snapshot stale at the next close, including the normal delay before evening publication. Refresh after a deployment to load new files. Legacy snapshots have no verified manifest. The pipeline excludes unfinished weekly bars and routes default demo output to the ignored backend cache. The monthly hierarchy remains a diagnostic.

Before merging, run from the repository root with the backend requirements, Node 22.18+ and frontend dependencies installed.

```sh
python -m pytest -q
node --experimental-strip-types --test frontend/tests/*.mjs
npm --prefix frontend run build
```

Verify the public release after deployment. The default compares against the latest closed market session. Use an explicit date only for a historical snapshot. The local equivalent omits the Pages flag.

```sh
python -m backend.verify_release --pages
python -m backend.verify_release --pages --through 2026-12-11
```

A failed release check calls for investigation of the market sync and Pages jobs, including whether cached data advanced. Roll back the complete compatible data commit along with any incompatible code. Keep earlier research and release tags intact.

## Private archive recovery

Keep the verified export outside the public repository. The verifier checks the export digest and inner files, then restores all 211 raw series to temporary storage, checks split membership, hashes, counts and dates and removes the temporary copy on exit. To repeat the Round 1 discovery baseline, use a clone containing the historical commit ec8160e.

```sh
python -m backend.research.verify_archive /path/to/PulseWave-Research-Backup.zip --replay-discovery
```

The replay rebuilds tapes only for the 32 discovery instruments. It reads the original engine from Git and compares daily and weekly metrics with R1_E0_Baseline. Running the same research script with later production filters can change the weekly result. Record the engine revision alongside the lab script and dataset in future experiments. Leave the 89 holdout series locked for strategy evaluation.
