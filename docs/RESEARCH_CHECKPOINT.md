# PulseWave research checkpoint · macro and relative strength

**Start here after a break.** The updated checkpoint is on branch `research/rs-09-package-review`. See [the Package 6 decision and beta plan](PACKAGE_6_REVIEW.md). RS-06 is preserved at `d69fc06`. RS-05 is preserved at `851d0f4`. RS-04 is preserved at `f109235`. RS-03 is preserved at `16ba9fd`. The ETF study is preserved at `9140292`. The original Package 6 review remains at `e463805`. The original macro batch is preserved at `35eaca5` on `research/macro-batch`. The research branch includes the whole macro history. Production is separate. No strategy or dashboard release is implied.

## Research map

| Record | Where to resume | Status |
|---|---|---|
| [Macro roadmap](MACRO_RESEARCH_MASTER_PLAN.md) | [Catalog](macro_research_catalog.json) and [ledger](../backend/research/registry/market/ledger.jsonl) | 19 primary records. SIZE-01 is a secondary finding within DIR-SPY-001, with no new sample consumed. |
| [Initial risk screen](MARKET_3A_RESULTS.md) | [Original procedure](../backend/research/registry/MARKET_3A_01.md) | Earlier descriptive work, distinct from RISK-01. Keep its discovery and development JSON. |
| [SPY direction](DIR-SPY-001.md), [loss risk](RISK-01.md), [momentum](MOM-01.md) | [Direction](MARKET_DIRECTION_SPEC.md), [risk](RISK-01_SPEC.md), [momentum](MOM-01_SPEC.md) protocols | Inconclusive for their original probability targets. |
| [Treasury curve](CURVE-01.md), [VIX](IV-01.md) | [Curve](CURVE-01_SPEC.md) and [volatility](IV-01_SPEC.md) protocols | Promising historical results with sensitivity to unsettled dates or stress periods. Neither predicts a buy point. |
| [Credit](CREDIT-01.md) | [Credit protocol](CREDIT-01_SPEC.md) | Rejected as tested for recession onset. |
| [13 remaining screens](MACRO_BATCH.md) | [Protocol](MACRO_BATCH_SPEC.md), [inputs](../backend/research/registry/market/MACRO-BATCH-v1.plan.json) and [results](../backend/research/registry/market/MACRO-BATCH-v1.result.json) | 4 rejected for minimum improvement, 3 inconclusive, 6 exploratory. Stock-level breadth and Fed funds pricing still need direct data. |
| [Package 6](PACKAGE_6_RESEARCH.md) | [Protocol](PKG6_PILOT_SPEC.md) at cf4c31d, [engine](../backend/research/relative_strength_study.py) at 3949342 and [results](../backend/research/registry/relative_strength/RS-01.result.json) | Exploratory. See RS-02 for the ETF follow-up. |
| [RS-02 industry ETF rotation](RS-02.md) | [Rules](RS-02_SPEC.md), [manifest](../backend/research/registry/relative_strength/RS-02.plan.json), [outcome](../backend/research/registry/relative_strength/RS-02.result.json) | Inconclusive over 130 months. One of four periods improved. Keep rank changes descriptive. |
| [RS-03 leadership transitions](RS-03.md) | [Rules](RS-03_SPEC.md), [manifest](../backend/research/registry/relative_strength/RS-03.plan.json), [outcome](../backend/research/registry/relative_strength/RS-03.result.json) | Early and accelerating ranks inconclusive. A slip within the top group failed the 10-point minimum. No trading changes. |
| [RS-04 rank drivers](RS-04.md) | [Rules](RS-04_SPEC.md), [manifest](../backend/research/registry/relative_strength/RS-04.plan.json), [outcome](../backend/research/registry/relative_strength/RS-04.result.json) | No reliable lift in leadership. Fresh outperformance warrants a separate test of returns. |
| [RS-05 funded portfolio](RS-05.md) | [Rules](RS-05_SPEC.md), [manifest](../backend/research/registry/relative_strength/RS-05.plan.json), [results](../backend/research/registry/relative_strength/RS-05.result.json) | Positive mean three-month portfolio gaps with wide uncertainty. Earlier industry performance weakened at higher costs. |
| [RS-06 standalone stock alerts](RS-06.md) | [Protocol](RS-06_SPEC.md), [manifest](../backend/research/registry/relative_strength/RS-06.plan.json), [outcome](../backend/research/registry/relative_strength/RS-06.result.json) | Five inconclusive tests. Check distance to the prior high before attributing confirmation to a relative breakout. |
| [RS-07–09 price, filters and selection](PACKAGE_6_REVIEW.md) | [Rules](RS-07-09_SPEC.md), [manifest](../backend/research/registry/relative_strength/RS-07-09.plan.json), [results](../backend/research/registry/relative_strength/RS-07-09.result.json) | No return rule cleared the screen. |
| [RS-10 observational beta](RS-10_SPEC.md) | [Results](../backend/research/registry/relative_strength/RS-10.result.json) | Breakout size describes five-session fallback risk. No automatic entries or exits. |

## How to verify or reproduce

From the repository root or extracted library, the first command uses only Python’s standard library. It compares the catalog and ledger and verifies identifiers, specifications, engine fingerprints and the saved RS-01 plan. The remaining commands require the private inputs.

```sh
python -m backend.research.verify_research_checkpoint
python -m backend.research.verify_research_checkpoint --private
python -m backend.research.replay_macro_solos
python -m backend.research.macro_batch --replay
python -m backend.research.relative_strength_study
python -m backend.research.industry_rotation
python -m backend.research.industry_rotation_review
python -m backend.research.leadership_transitions
python -m backend.research.leadership_review
python -m backend.research.rank_drivers
python -m backend.research.rank_drivers_review
python -m backend.research.fresh_returns
python -m backend.research.fresh_returns_review
python -m backend.research.stock_strength
python -m backend.research.stock_strength_review
OPENBLAS_NUM_THREADS=1 python -m backend.research.package_review
python -m backend.research.package_review_audit
python -m backend.research.breakout_watch
```

For a new environment use Python 3.12.14 and [the checkpoint dependency versions](../backend/research/checkpoint-requirements.txt). The original six standalone entry points normally reuse results by identity. The replay helper directly recomputes their scores without replacing any registered result. Batch replay regenerates local audit CSVs and checks full equality. The RS-01 engine reruns its rank checks and all 15 comparisons. Use a scratch copy for any fresh work. The six solo scores, 13 batch results, RS-01 comparisons and RS-02 ETF study reproduced at this checkpoint. Restore the 20 files named in the RS-02 manifest to `backend/.cache/rs02/` for the ETF study. The independent review also checks all 130 monthly holdings and returns. The earlier descriptive risk screen was preserved separately. Run `python -m pytest -q backend/tests` from the full repository.

### Input boundaries

The review library and Git include code, records, protocols and aggregate findings. Raw prices, source snapshots, individual forecasts and trades remain private. No raw inputs are required to read the findings. The cache is outside Git. A copy in the same workspace is not independent storage.

* Restore the original private SPY file to `backend/.cache/hist20y/SPY.json`. The RS plan identifies 50 exact development files under `backend/.cache/benchmark20y/` and the original French portfolio archive under `backend/.cache/batch/ff.zip`. Restore only those named inputs for this pilot. Keep the holdout sealed.
* The standalone audits live in `backend/.cache/{direction,risk,momentum,curve,iv,credit}/<run_id>.csv.gz`. The verifier checks the decompressed fingerprints. Restore CURVE-01-input.json and CREDIT-01-input.json in their respective directories and VIX.csv and SPX.csv in iv. The private check needs the audits even when the raw data are available. RS-03 uses the same ETF and French snapshots. Its local audit is backend/.cache/rs03/episodes.csv. Recreate that file with the leadership_transitions module if necessary. The leadership_review module checks against a second calculation.
* RS-04 reuses the RS-03 inputs. Run rank_drivers to rebuild `backend/.cache/rs04/events.csv` and rank_drivers_review to verify classifications and exploratory diagnostics.
* RS-05 shares those sources and adds the 1946–69 portion of the same French archive. Rebuild `backend/.cache/rs05/{monthly,events}.csv` with fresh_returns. The early period has now been scored. Preserve it as previously inspected.
* RS-06 uses only the 36 development stock files, SPY and ten industry ETF files named in its manifest. Restore their original snapshots. Rebuild `backend/.cache/rs06/{signals,events}.csv` by running stock_strength before private verification.
* RS-07 through RS-10 reuse RS-01 and RS-06 snapshots. Rebuild `backend/.cache/rs07-09/` with package_review. The 2007–14 breakout outcomes are now inspected. Use a new prospective evaluation for any beta.
* The batch plan identifies the exact sources and SHA-256 fingerprints for the 128 inputs including SPY. Restore the named snapshots under `backend/.cache/batch/`. Public endpoints can change and some series are window-limited. Respect provider licensing. Fetching current values cannot guarantee identical historical inputs. Keep all original results when an upstream file changes.
* New work must use a new study ID, specification, dates and input fingerprints. Log previously inspected data, version the result, and keep research separate from Package promotions. Do not tune these rules on the same dates and call them confirmation.
