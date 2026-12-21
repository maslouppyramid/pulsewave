# Market risk study · Phase 3A

**Decision** — Keep elevated volatility as a candidate warning for a future Portfolio review. Leave Package 1 v1.2 unchanged. Treat the direction labels as descriptions. No automatic position or entry changes.

[Precommitted rules](../backend/research/registry/MARKET_3A_01.md) · [Discovery output](../backend/research/registry/market/discovery-c25e45b89da4a254.json) · [Development output](../backend/research/registry/market/development-4a8c5bf8bd0d6270.json) · [Experiment ledger](../backend/research/registry/experiments.jsonl)

## What changed the decision

SPY volatility was elevated when the annualized standard deviation of 20 daily log returns exceeded the 75th percentile of the preceding 252 volatility readings. The outcome was any adjusted close at least 5% below the next adjusted open during the next 20 sessions. Each date contributes one overlapping observation.

| Period | Elevated | Ordinary | Difference in percentage points |
| --- | ---: | ---: | ---: |
| Discovery 2006–2012 after warmup | 40.31% | 22.75% | +17.56 |
| 2013–2016 | 16 / 241 | 53 / 747 | −0.46 |
| 2017–2020 | 63 / 259 | 92 / 728 | +11.69 |
| 2021–2023 | 77 / 171 | 69 / 562 | +32.75 |
| 2024–11 Dec 2026 | 32 / 200 | 69 / 520 | +2.73 |
| Development pooled | 188 / 871 (21.58%) | 283 / 2,557 (11.07%) | +10.52 |

The development spread passed the registered screen. Its approximate 95% interval was +1.72 to +19.02 points across 5,000 circular block bootstrap samples. Results varied substantially over time. Above or at the 200-day average, the spread was +7.45 points. Below that average the spread reversed to −2.26 points, with 142 ordinary observations. Risk was already high below the average. The volatility flag alone cannot determine direction.

Average 20-session returns were +1.67% after elevated readings and +0.88% otherwise. The mean following negative trend readings also exceeded that following positive readings at all three horizons. Only ten non-overlapping 252-session windows could fit across the development blocks. The long-horizon sample cannot support a reliable forecast.

## Allocation and trade checks

The hypothetical SPY rule held half exposure after elevated readings and full exposure otherwise. At 5 basis points per side, annualized growth was 12.05% and worst open-to-open drawdown was −19.02%. A constant 87.32% allocation matched average exposure in hindsight with 12.15% growth and −28.47% drawdown. Full SPY returned 13.85% annualized with −32.03% drawdown. At 10 basis points the rule grew 11.81% annualized. Assumptions include next-open execution, daily rebalancing, zero interest on cash and no taxes. The matched allocation is a retrospective control.

The pre-existing Package 1 development baseline reproduced trade count, win rate, average R, profit factor and monthly cohort Sharpe on both timeframes. The fixed-fill comparison below covers signals from 2013 with exits by the archived SPY cutoff and an approximate 10 basis point round-trip cost.

| Timeframe | All fills | Excluding elevated dates | Excluded trades |
| --- | ---: | ---: | ---: |
| Daily | 1,393 · +0.274R | 1,105 · +0.286R | 288 · +0.227R |
| Weekly | 796 · +0.363R | 547 · +0.341R | 249 · +0.412R |

R is profit divided by initial risk. Filtering trades after simulation cannot model changed cooldowns or portfolio constraints. Historical samples have already informed Package selection. These results do not justify a new trade rule.

## Evidence for the next experiment

IWM trailing SPY over 63 sessions separated event rates by +12.94 points in the secondary screen. Its binary correlation with elevated volatility was 0.13. This is an exploratory lead among several comparisons. Register the incremental test within SPY volatility and 200-day trend strata before running it. Use later untouched observations for confirmation. The fixed development panel is vulnerable to selection bias. The 89 locked symbols, including the proposed bond proxies, were excluded. Economic releases require publication-time data.

## Reproduction

Run from the project root with the verified inventory and raw data in the private cache. Inputs are checksum-bound. Use the virtual environment with backend dependencies installed. Results include versions and input identifiers. A repeated run in the same output directory reuses the matching result.

```sh
python -m backend.research.market_regime /workspace/PulseWave-211.csv backend/.cache/market3 --stage discovery
python -m backend.research.market_regime /workspace/PulseWave-211.csv backend/.cache/market3 --stage development --tapes backend/.cache/benchmark20y/_tapes
```

The original run used locally generated Round 1 tapes in a separate private cache. Only use trusted local tapes. To rebuild missing tapes after discovery, restrict the work list to the frozen development cohort before calling the builder.

```python
from backend.research.ew_benchmark_lab import _discover_work_items, _ensure_all_tapes
from backend.research.registry import load_universe_splits

dev = set(load_universe_splits()["dev"])
items = [row for row in _discover_work_items() if row[0] in dev]
assert len(items) == len(dev) == 90
_ensure_all_tapes(items)
```

Protocol revision c865a85. Engine revision 65847d8. The first discovery run 93bbb936393ba686 was repeated as c25e45b89da4a254 after lint fixes. The evidence was identical. Development used 4a8c5bf8bd0d6270. No threshold was retuned.
