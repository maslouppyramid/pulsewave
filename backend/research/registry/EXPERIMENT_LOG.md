# PulseWave Package 1 — Research Experiment Ledger & Leaderboard

Git-tracked Champion/Challenger governance ledger protecting production Package 1 (`backend/packages/`) from curve-fitting or regression.

- **Data Architecture:** Set A Watchlist (`32` tickers) | Set B Research Dev Split (`90` stratified tickers) | Set B Locked Holdout Vault (`89` stratified tickers, never tuned on).
- **Rule:** New ideas run strictly in `backend/research/challenger_lab.py`. A Challenger is only tested on the Locked Holdout Vault if it clears the Dev Gate first.

---

## 1. Active Production Champions

| Timeframe | Version | Tag / Commit | Rule Profile | Dev (`90`) | Locked Holdout (`89`) | Holdout Bear PF | Holdout Decades (`IS / OOS PF`) |
|---|---|---|---|---|---|---|---|
| **Weekly** | `v1.1` | `pkg1-champion-v1.1` (`75de77a`) | Weekly v1.1 · EWO W4 + W3 POR + 33% @ +1.5R + 3.0× ATR Runner (NoCap) | 1402 / `64.6%` / PF `2.81` / cSh `+2.02` | 1270 / `67.4%` / PF `2.95` / cSh `+1.97` | `1.50` (`n=309`) | `2.83` / `3.10` |
| **Daily** | `v1.1` | `pkg1-champion-v1.1` (`75de77a`) | Daily v1.1 · SPY>=200D + 1-Bar Buy-Stop + 33% @ +1.5R + 2.5× ATR Runner | 2002 / `64.4%` / PF `2.43` / cSh `+1.94` | 1876 / `62.6%` / PF `2.22` / cSh `+1.48` | `2.18` (`n=221`) | `2.56` / `1.98` |

---

## 2. Promotion Gate Criteria

1. **Frequency Floor:** Retain `>= 60%` of active Champion trade count.
2. **Two-Decade Consistency:** `PF >= 1.15` on both `2006–2016` and `2017–2026`.
3. **Dev Lift Bar:** Beat Champion on `PF >= +0.05` (with `cSh >= -0.05`), OR `cSh >= +0.08` (with `PF >= -0.02`), OR Bear PF `>= +0.15` (with non-negative PF delta).
4. **Locked Holdout Vault Bar:** Only Dev passers touch Holdout. Must keep Bear `PF >= Champion - 0.05` AND achieve `Holdout PF > Champion` with `cSh >= Champion` (or `PF >= +0.05` with `cSh >= -0.05` and higher `AvgR` or `Bear PF`).

---

## 3. Round 2 Challengers (Tracks 1–4 — Dev Leaderboard & Holdout Vault Verdicts)

### 3A. Weekly Challengers

**Weekly Leaderboard (Active Champion, Holdout Passers & Prior Baseline):**

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_CHAMPION_V1_1` | Champion v1.1 | 1402 | 64.6% | +11.85% | +0.363 | **2.81** | 18.0% | +2.02 | 1.28 | **ACTIVE_CHAMPION** | PF `2.95`, cSh `+1.97`, Win `67.4%`, Bear PF `1.50`, `n=1270` |
| `R2_T1_02_Trail_ATR30_NoCap` | Track 1 · Exit/Risk | 1402 | 64.6% | +11.85% | +0.363 | **2.81** | 18.0% | +2.02 | 1.28 | **PROMOTED_TO_V1_1** | PF `2.95`, cSh `+1.97`, Win `67.4%`, Bear PF `1.50`, `n=1270` |
| `R2_W2_COMBO_Best_Plus_Trail` | Wave 2 + Wave 1 Combo | 1319 | 66.0% | +11.87% | +0.421 | **2.90** | 19.3% | +2.02 | 1.24 | **CANDIDATE_PASS** | PF `2.91`, cSh `+1.95`, Win `65.9%`, Bear PF `1.58`, `n=1295` |
| `R2_T4_02_SPY_50_Gt_200D` | Track 4 · Regime/Vol | 1664 | 67.2% | +7.50% | +0.223 | **2.77** | 8.8% | +2.14 | 2.39 | **CANDIDATE_PASS** | PF `2.93`, cSh `+2.12`, Win `65.6%`, Bear PF `4.37`, `n=1548` |
| `R2_T1_01_Trail_ATR25_NoCap` | Track 1 · Exit/Risk | 1417 | 64.6% | +11.73% | +0.355 | **2.77** | 18.1% | +2.09 | 1.27 | **CANDIDATE_PASS** | PF `2.86`, cSh `+1.94`, Win `66.9%`, Bear PF `1.43`, `n=1295` |
| `R2_T1_04_Trail_ATR25_KeepTgt` | Track 1 · Exit/Risk | 1434 | 65.2% | +11.42% | +0.338 | **2.77** | 17.6% | +2.04 | 1.27 | **CANDIDATE_PASS** | PF `2.81`, cSh `+2.01`, Win `67.0%`, Bear PF `1.41`, `n=1314` |
| `R2_T1_03_Trail_EMA20_NoCap` | Track 1 · Exit/Risk | 1427 | 64.8% | +11.52% | +0.355 | **2.75** | 18.3% | +2.12 | 1.20 | **CANDIDATE_PASS** | PF `2.83`, cSh `+1.97`, Win `67.3%`, Bear PF `1.47`, `n=1302` |
| `R2_T4_03_SPY_Weekly_50W` | Track 4 · Regime/Vol | 1676 | 66.6% | +7.17% | +0.216 | **2.66** | 8.9% | +2.02 | 1.28 | **CANDIDATE_PASS** | PF `2.93`, cSh `+2.07`, Win `65.7%`, Bear PF `2.20`, `n=1575` |
| `R2_T4_01_SPY_Above_200D` | Track 4 · Regime/Vol | 1700 | 64.5% | +6.56% | +0.196 | **2.35** | 10.0% | +1.84 | 1.39 | **CANDIDATE_PASS** | PF `2.65`, cSh `+2.00`, Win `64.7%`, Bear PF `1.79`, `n=1593` |
| `R2_CHAMPION_V1` | Champion v1.0 | 1987 | 65.1% | +6.74% | +0.199 | **2.33** | 11.9% | +1.80 | 1.14 | **SUPERSEDED_CHAMPION** | PF `2.43`, cSh `+1.84`, Win `64.5%`, Bear PF `1.44`, `n=1879` |

#### Weekly — Track 1 · Exit/Risk

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_T1_02_Trail_ATR30_NoCap` | Track 1 · Exit/Risk | 1402 | 64.6% | +11.85% | +0.363 | **2.81** | 18.0% | +2.02 | 1.28 | **PROMOTED_TO_V1_1** | PF `2.95`, cSh `+1.97`, Win `67.4%`, Bear PF `1.50`, `n=1270` |
| `R2_T1_01_Trail_ATR25_NoCap` | Track 1 · Exit/Risk | 1417 | 64.6% | +11.73% | +0.355 | **2.77** | 18.1% | +2.09 | 1.27 | **CANDIDATE_PASS** | PF `2.86`, cSh `+1.94`, Win `66.9%`, Bear PF `1.43`, `n=1295` |
| `R2_T1_04_Trail_ATR25_KeepTgt` | Track 1 · Exit/Risk | 1434 | 65.2% | +11.42% | +0.338 | **2.77** | 17.6% | +2.04 | 1.27 | **CANDIDATE_PASS** | PF `2.81`, cSh `+2.01`, Win `67.0%`, Bear PF `1.41`, `n=1314` |
| `R2_T1_03_Trail_EMA20_NoCap` | Track 1 · Exit/Risk | 1427 | 64.8% | +11.52% | +0.355 | **2.75** | 18.3% | +2.12 | 1.20 | **CANDIDATE_PASS** | PF `2.83`, cSh `+1.97`, Win `67.3%`, Bear PF `1.47`, `n=1302` |
| `R2_T1_07_Min_RR_20` | Track 1 · Exit/Risk | 1726 | 64.5% | +7.17% | +0.217 | **2.45** | 11.8% | +1.83 | 1.25 | **REJECTED_ON_HOLDOUT** | PF `2.48`, cSh `+1.78`, Win `64.2%`, Bear PF `1.57`, `n=1638` |
| `R2_T1_05_ATR_Buf_Stop_05` | Track 1 · Exit/Risk | 1964 | 65.8% | +6.94% | +0.189 | **2.36** | 9.7% | +1.83 | 1.16 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T1_08_Scale50_15R_BE` | Track 1 · Exit/Risk | 1987 | 65.3% | +6.73% | +0.200 | **2.33** | 11.9% | +1.80 | 1.14 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T1_06_Min_RR_15` | Track 1 · Exit/Risk | 1905 | 64.3% | +6.77% | +0.200 | **2.32** | 12.4% | +1.82 | 1.11 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T1_09_Scale33_20R_BE` | Track 1 · Exit/Risk | 1983 | 64.4% | +6.78% | +0.198 | **2.32** | 12.3% | +1.79 | 1.14 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |

#### Weekly — Track 2 · Wave/Pivots

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_T2_06_Pivot_LocalATR_30` | Track 2 · Wave/Pivots | 1850 | 66.4% | +7.58% | +0.267 | **2.64** | 11.5% | +1.88 | 1.43 | **REJECTED_ON_HOLDOUT** | PF `2.66`, cSh `+1.77`, Win `65.5%`, Bear PF `1.63`, `n=1867` |
| `R2_T2_07_Pivot_LocalATR_40` | Track 2 · Wave/Pivots | 1832 | 67.0% | +7.08% | +0.205 | **2.56** | 7.0% | +1.73 | 1.05 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_08_Pivot_LocalATR_50` | Track 2 · Wave/Pivots | 1815 | 65.8% | +6.67% | +0.176 | **2.52** | 4.4% | +1.58 | 1.14 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_02_NEoWave_02_TL_Hold` | Track 2 · Wave/Pivots | 1933 | 65.0% | +6.76% | +0.196 | **2.32** | 12.0% | +1.75 | 1.13 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_04_BW_Fractal_Turn` | Track 2 · Wave/Pivots | 1819 | 64.7% | +6.67% | +0.200 | **2.29** | 12.0% | +1.91 | 1.12 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_03_NEoWave_02_Early_Stop` | Track 2 · Wave/Pivots | 2243 | 63.5% | +5.80% | +0.171 | **2.26** | 9.7% | +1.70 | 1.13 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_01_NEoWave_W3_Velocity` | Track 2 · Wave/Pivots | 1776 | 64.8% | +6.64% | +0.185 | **2.26** | 11.3% | +1.69 | 1.11 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_09_Pivot_BW_Fractals` | Track 2 · Wave/Pivots | 1923 | 64.2% | +5.96% | +0.303 | **2.23** | 19.6% | +1.73 | 1.28 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_10_Pivot_Tight_ZigZag` | Track 2 · Wave/Pivots | 2055 | 65.3% | +6.08% | +0.289 | **2.21** | 17.9% | +1.96 | 1.09 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_05_BW_Fractal_BOS` | Track 2 · Wave/Pivots | 915 | 64.5% | +6.43% | +0.176 | **2.18** | 8.1% | +1.19 | 1.01 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |

#### Weekly — Track 3 · Oscillators/Scorecard

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_T3_09_Ablate_NoMomReclaim` | Track 3 · Oscillators/Scorecard | 1846 | 65.3% | +6.90% | +0.210 | **2.37** | 11.3% | +1.69 | 1.16 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_07_Ablate_NoVolSig` | Track 3 · Oscillators/Scorecard | 1946 | 64.9% | +6.87% | +0.198 | **2.36** | 12.0% | +1.80 | 1.20 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_03_Miner_DTosc_OS_Turn` | Track 3 · Oscillators/Scorecard | 1632 | 64.5% | +6.67% | +0.201 | **2.34** | 11.9% | +1.36 | 1.11 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_13_Score_Replace_Vol_AO` | Track 3 · Oscillators/Scorecard | 1997 | 64.6% | +6.71% | +0.197 | **2.31** | 12.2% | +1.74 | 1.23 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_08_Ablate_NoRSIDiv` | Track 3 · Oscillators/Scorecard | 1981 | 65.2% | +6.62% | +0.193 | **2.30** | 11.8% | +1.80 | 1.10 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_14_Score_7Check_Ge3` | Track 3 · Oscillators/Scorecard | 1875 | 64.0% | +6.64% | +0.192 | **2.29** | 12.5% | +1.85 | 1.23 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_12_Score_Replace_RSI_DTosc` | Track 3 · Oscillators/Scorecard | 2019 | 64.9% | +6.53% | +0.196 | **2.27** | 12.0% | +1.79 | 1.14 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_01_Miner_DTosc_Cross` | Track 3 · Oscillators/Scorecard | 1407 | 64.5% | +6.36% | +0.190 | **2.27** | 11.2% | +1.34 | 0.94 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_06_Ablate_NoCandle` | Track 3 · Oscillators/Scorecard | 1692 | 63.4% | +6.57% | +0.189 | **2.25** | 11.9% | +1.65 | 1.20 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_11_EntryScore_Ge3` | Track 3 · Oscillators/Scorecard | 1618 | 63.5% | +6.52% | +0.187 | **2.23** | 11.7% | +1.63 | 1.06 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_10_Ablate_NoMAReclaim` | Track 3 · Oscillators/Scorecard | 1829 | 63.8% | +6.42% | +0.185 | **2.22** | 12.1% | +1.76 | 1.10 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_02_Miner_DTosc_DualTF` | Track 3 · Oscillators/Scorecard | 838 | 63.4% | +5.50% | +0.158 | **2.01** | 12.3% | +1.00 | 0.76 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_04_BW_AO_Bull` | Track 3 · Oscillators/Scorecard | 1512 | 61.8% | +5.85% | +0.166 | **1.99** | 13.1% | +1.56 | 1.11 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_05_BW_AO_Strict` | Track 3 · Oscillators/Scorecard | 1050 | 63.2% | +5.94% | +0.164 | **1.99** | 12.3% | +1.17 | 1.15 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |

#### Weekly — Track 4 · Regime/Vol

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_T4_02_SPY_50_Gt_200D` | Track 4 · Regime/Vol | 1664 | 67.2% | +7.50% | +0.223 | **2.77** | 8.8% | +2.14 | 2.39 | **CANDIDATE_PASS** | PF `2.93`, cSh `+2.12`, Win `65.6%`, Bear PF `4.37`, `n=1548` |
| `R2_T4_03_SPY_Weekly_50W` | Track 4 · Regime/Vol | 1676 | 66.6% | +7.17% | +0.216 | **2.66** | 8.9% | +2.02 | 1.28 | **CANDIDATE_PASS** | PF `2.93`, cSh `+2.07`, Win `65.7%`, Bear PF `2.20`, `n=1575` |
| `R2_T4_01_SPY_Above_200D` | Track 4 · Regime/Vol | 1700 | 64.5% | +6.56% | +0.196 | **2.35** | 10.0% | +1.84 | 1.39 | **CANDIDATE_PASS** | PF `2.65`, cSh `+2.00`, Win `64.7%`, Bear PF `1.79`, `n=1593` |
| `R2_T4_10_Vol_Accum_Any` | Track 4 · Regime/Vol | 1902 | 65.1% | +6.95% | +0.212 | **2.39** | 11.0% | +1.83 | 1.24 | **REJECTED_ON_HOLDOUT** | PF `2.37`, cSh `+1.76`, Win `64.1%`, Bear PF `1.42`, `n=1810` |
| `R2_T4_06_ADX_Ge_18` | Track 4 · Regime/Vol | 1608 | 65.0% | +6.87% | +0.212 | **2.38** | 10.4% | +1.74 | 1.24 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T4_08_CMF20_Positive` | Track 4 · Regime/Vol | 1682 | 65.3% | +6.88% | +0.202 | **2.38** | 10.0% | +1.72 | 1.25 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T4_07_ADX18_PlusDI` | Track 4 · Regime/Vol | 1129 | 63.6% | +7.12% | +0.203 | **2.38** | 8.2% | +1.66 | 1.40 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T4_05_Chop_Lt_618` | Track 4 · Regime/Vol | 1922 | 64.5% | +6.74% | +0.204 | **2.32** | 11.5% | +1.81 | 1.18 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T4_04_SPY_Bear_Tighten` | Track 4 · Regime/Vol | 1993 | 65.6% | +6.56% | +0.196 | **2.31** | 11.5% | +1.80 | 1.11 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T4_09_OBV_Above_SMA20` | Track 4 · Regime/Vol | 1584 | 63.4% | +6.69% | +0.191 | **2.28** | 10.7% | +1.51 | 1.25 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |

#### Weekly — Track 1 + Track 4 Combo

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_COMBO_T1_T4` | Track 1 + Track 4 Combo | 1164 | 67.8% | +13.00% | +0.380 | **3.46** | 13.9% | +2.42 | 1.78 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |

#### Weekly — Wave 2 + Wave 1 Combo

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_W2_COMBO_Best_Plus_Trail` | Wave 2 + Wave 1 Combo | 1319 | 66.0% | +11.87% | +0.421 | **2.90** | 19.3% | +2.02 | 1.24 | **CANDIDATE_PASS** | PF `2.91`, cSh `+1.95`, Win `65.9%`, Bear PF `1.58`, `n=1295` |

**Weekly Locked Holdout Vault Evaluation (`89` Tickers):**

- `R2_CHAMPION_V1_1` -> **ACTIVE_CHAMPION** | n=1270 · Win 67.4% · Ret +11.65% · R +0.388 · PF **2.95** · Inv 15.0% · cSh +1.97 | Bear: `1.50` | Active production v1.1 baseline (promoted from R2_T1_02_Trail_ATR30_NoCap)
- `R2_T1_02_Trail_ATR30_NoCap` -> **PROMOTED_TO_V1_1** | n=1270 · Win 67.4% · Ret +11.65% · R +0.388 · PF **2.95** · Inv 15.0% · cSh +1.97 | Bear: `1.50` | CANDIDATE_PASS Holdout (PF 2.95 vs 2.43, cSh +1.97 vs +1.84, Bear PF 1.50)
- `R2_W2_COMBO_Best_Plus_Trail` -> **CANDIDATE_PASS** | n=1295 · Win 65.9% · Ret +10.90% · R +0.397 · PF **2.91** · Inv 17.6% · cSh +1.95 | Bear: `1.58` | CANDIDATE_PASS Holdout (PF 2.91 vs 2.43, cSh +1.95 vs +1.84, Bear PF 1.58)
- `R2_T4_02_SPY_50_Gt_200D` -> **CANDIDATE_PASS** | n=1548 · Win 65.6% · Ret +7.44% · R +0.254 · PF **2.93** · Inv 5.8% · cSh +2.12 | Bear: `4.37` | CANDIDATE_PASS Holdout (PF 2.93 vs 2.43, cSh +2.12 vs +1.84, Bear PF 4.37)
- `R2_T1_01_Trail_ATR25_NoCap` -> **CANDIDATE_PASS** | n=1295 · Win 66.9% · Ret +11.37% · R +0.372 · PF **2.86** · Inv 15.2% · cSh +1.94 | Bear: `1.43` | CANDIDATE_PASS Holdout (PF 2.86 vs 2.43, cSh +1.94 vs +1.84, Bear PF 1.43)
- `R2_T1_04_Trail_ATR25_KeepTgt` -> **CANDIDATE_PASS** | n=1314 · Win 67.0% · Ret +11.02% · R +0.358 · PF **2.81** · Inv 15.0% · cSh +2.01 | Bear: `1.41` | CANDIDATE_PASS Holdout (PF 2.81 vs 2.43, cSh +2.01 vs +1.84, Bear PF 1.41)
- `R2_T1_03_Trail_EMA20_NoCap` -> **CANDIDATE_PASS** | n=1302 · Win 67.3% · Ret +11.11% · R +0.364 · PF **2.83** · Inv 15.1% · cSh +1.97 | Bear: `1.47` | CANDIDATE_PASS Holdout (PF 2.83 vs 2.43, cSh +1.97 vs +1.84, Bear PF 1.47)
- `R2_T4_03_SPY_Weekly_50W` -> **CANDIDATE_PASS** | n=1575 · Win 65.7% · Ret +7.42% · R +0.256 · PF **2.93** · Inv 5.7% · cSh +2.07 | Bear: `2.20` | CANDIDATE_PASS Holdout (PF 2.93 vs 2.43, cSh +2.07 vs +1.84, Bear PF 2.20)
- `R2_T4_01_SPY_Above_200D` -> **CANDIDATE_PASS** | n=1593 · Win 64.7% · Ret +6.90% · R +0.235 · PF **2.65** · Inv 6.4% · cSh +2.00 | Bear: `1.79` | CANDIDATE_PASS Holdout (PF 2.65 vs 2.43, cSh +2.00 vs +1.84, Bear PF 1.79)
- `R2_CHAMPION_V1` -> **SUPERSEDED_CHAMPION** | n=1879 · Win 64.5% · Ret +6.76% · R +0.230 · PF **2.43** · Inv 9.4% · cSh +1.84 | Bear: `1.44` | Superseded by pkg1-champion-v1.1
- `R2_T2_06_Pivot_LocalATR_30` -> **REJECTED_ON_HOLDOUT** | n=1867 · Win 65.5% · Ret +7.22% · R +0.260 · PF **2.66** · Inv 11.1% · cSh +1.77 | Bear: `1.63` | Did not beat Champion on Holdout (PF 2.66 vs 2.43, cSh +1.77 vs +1.84, AvgR +0.260 vs +0.230)
- `R2_T1_07_Min_RR_20` -> **REJECTED_ON_HOLDOUT** | n=1638 · Win 64.2% · Ret +6.99% · R +0.248 · PF **2.48** · Inv 9.5% · cSh +1.78 | Bear: `1.57` | Did not beat Champion on Holdout (PF 2.48 vs 2.43, cSh +1.78 vs +1.84, AvgR +0.248 vs +0.230)
- `R2_T4_10_Vol_Accum_Any` -> **REJECTED_ON_HOLDOUT** | n=1810 · Win 64.1% · Ret +6.58% · R +0.220 · PF **2.37** · Inv 9.2% · cSh +1.76 | Bear: `1.42` | Did not beat Champion on Holdout (PF 2.37 vs 2.43, cSh +1.76 vs +1.84, AvgR +0.220 vs +0.230)

### 3B. Daily Challengers

**Daily Leaderboard (Active Champion, Holdout Passers & Prior Baseline):**

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_CHAMPION_V1_1` | Champion v1.1 | 2002 | 64.4% | +6.03% | +0.275 | **2.43** | 16.2% | +1.94 | 1.89 | **ACTIVE_CHAMPION** | PF `2.22`, cSh `+1.48`, Win `62.6%`, Bear PF `2.18`, `n=1876` |
| `R2_COMBO_T1_T4` | Track 1 + Track 4 Combo | 2002 | 64.4% | +6.03% | +0.275 | **2.43** | 16.2% | +1.94 | 1.89 | **PROMOTED_TO_V1_1** | PF `2.22`, cSh `+1.48`, Win `62.6%`, Bear PF `2.18`, `n=1876` |
| `R2_T1_04_Trail_ATR25_KeepTgt` | Track 1 · Exit/Risk | 2318 | 62.9% | +5.78% | +0.259 | **2.24** | 17.7% | +1.78 | 1.32 | **CANDIDATE_PASS** | PF `2.11`, cSh `+1.46`, Win `62.3%`, Bear PF `1.44`, `n=2154` |
| `R2_T1_01_Trail_ATR25_NoCap` | Track 1 · Exit/Risk | 2253 | 62.1% | +5.85% | +0.257 | **2.23** | 17.9% | +1.71 | 1.27 | **CANDIDATE_PASS** | PF `2.17`, cSh `+1.36`, Win `62.0%`, Bear PF `1.48`, `n=2109` |
| `R2_T1_03_Trail_EMA20_NoCap` | Track 1 · Exit/Risk | 2248 | 62.2% | +5.80% | +0.258 | **2.22** | 18.0% | +1.69 | 1.26 | **CANDIDATE_PASS** | PF `2.09`, cSh `+1.42`, Win `62.0%`, Bear PF `1.43`, `n=2112` |
| `R2_T1_02_Trail_ATR30_NoCap` | Track 1 · Exit/Risk | 2238 | 62.2% | +5.89% | +0.262 | **2.22** | 18.0% | +1.66 | 1.24 | **CANDIDATE_PASS** | PF `2.14`, cSh `+1.44`, Win `62.1%`, Bear PF `1.49`, `n=2098` |
| `R2_T4_01_SPY_Above_200D` | Track 4 · Regime/Vol | 2568 | 60.9% | +3.63% | +0.168 | **2.06** | 10.2% | +1.62 | 1.76 | **CANDIDATE_PASS** | PF `1.88`, cSh `+1.08`, Win `61.9%`, Bear PF `1.84`, `n=2386` |
| `R2_T4_02_SPY_50_Gt_200D` | Track 4 · Regime/Vol | 2520 | 60.6% | +3.59% | +0.165 | **2.05** | 10.7% | +1.85 | 1.86 | **CANDIDATE_PASS** | PF `1.88`, cSh `+1.09`, Win `61.6%`, Bear PF `2.43`, `n=2321` |
| `R2_T4_03_SPY_Weekly_50W` | Track 4 · Regime/Vol | 2551 | 60.7% | +3.56% | +0.170 | **2.04** | 10.1% | +1.74 | 1.28 | **CANDIDATE_PASS** | PF `1.91`, cSh `+1.30`, Win `62.2%`, Bear PF `1.62`, `n=2374` |
| `R2_CHAMPION_V1` | Champion v1.0 | 3002 | 60.2% | +3.34% | +0.150 | **1.89** | 11.5% | +1.43 | 1.12 | **SUPERSEDED_CHAMPION** | PF `1.81`, cSh `+1.13`, Win `61.5%`, Bear PF `1.29`, `n=2780` |

#### Daily — Track 1 · Exit/Risk

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_T1_04_Trail_ATR25_KeepTgt` | Track 1 · Exit/Risk | 2318 | 62.9% | +5.78% | +0.259 | **2.24** | 17.7% | +1.78 | 1.32 | **CANDIDATE_PASS** | PF `2.11`, cSh `+1.46`, Win `62.3%`, Bear PF `1.44`, `n=2154` |
| `R2_T1_01_Trail_ATR25_NoCap` | Track 1 · Exit/Risk | 2253 | 62.1% | +5.85% | +0.257 | **2.23** | 17.9% | +1.71 | 1.27 | **CANDIDATE_PASS** | PF `2.17`, cSh `+1.36`, Win `62.0%`, Bear PF `1.48`, `n=2109` |
| `R2_T1_03_Trail_EMA20_NoCap` | Track 1 · Exit/Risk | 2248 | 62.2% | +5.80% | +0.258 | **2.22** | 18.0% | +1.69 | 1.26 | **CANDIDATE_PASS** | PF `2.09`, cSh `+1.42`, Win `62.0%`, Bear PF `1.43`, `n=2112` |
| `R2_T1_02_Trail_ATR30_NoCap` | Track 1 · Exit/Risk | 2238 | 62.2% | +5.89% | +0.262 | **2.22** | 18.0% | +1.66 | 1.24 | **CANDIDATE_PASS** | PF `2.14`, cSh `+1.44`, Win `62.1%`, Bear PF `1.49`, `n=2098` |
| `R2_T1_07_Min_RR_20` | Track 1 · Exit/Risk | 820 | 56.7% | +3.55% | +0.184 | **1.96** | 23.8% | +1.03 | 1.45 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T1_05_ATR_Buf_Stop_05` | Track 1 · Exit/Risk | 2991 | 60.4% | +3.38% | +0.139 | **1.90** | 10.2% | +1.41 | 1.10 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T1_08_Scale50_15R_BE` | Track 1 · Exit/Risk | 3002 | 60.4% | +3.34% | +0.149 | **1.89** | 11.5% | +1.43 | 1.12 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T1_09_Scale33_20R_BE` | Track 1 · Exit/Risk | 3000 | 59.9% | +3.37% | +0.152 | **1.89** | 11.8% | +1.42 | 1.12 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T1_06_Min_RR_15` | Track 1 · Exit/Risk | 1829 | 58.5% | +3.32% | +0.152 | **1.86** | 16.2% | +1.18 | 1.23 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |

#### Daily — Track 2 · Wave/Pivots

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_T2_01_NEoWave_W3_Velocity` | Track 2 · Wave/Pivots | 2573 | 60.6% | +3.39% | +0.139 | **1.88** | 9.6% | +1.47 | 1.03 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_08_Pivot_LocalATR_50` | Track 2 · Wave/Pivots | 3385 | 60.4% | +3.16% | +0.158 | **1.88** | 13.9% | +1.21 | 1.16 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_04_BW_Fractal_Turn` | Track 2 · Wave/Pivots | 2781 | 60.6% | +3.31% | +0.147 | **1.87** | 11.2% | +1.33 | 1.11 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_02_NEoWave_02_TL_Hold` | Track 2 · Wave/Pivots | 2891 | 60.1% | +3.28% | +0.145 | **1.86** | 11.4% | +1.41 | 1.06 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_03_NEoWave_02_Early_Stop` | Track 2 · Wave/Pivots | 3198 | 58.3% | +2.98% | +0.132 | **1.86** | 9.3% | +1.34 | 1.07 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_07_Pivot_LocalATR_40` | Track 2 · Wave/Pivots | 3647 | 58.4% | +2.66% | +0.153 | **1.72** | 18.1% | +1.12 | 1.08 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_06_Pivot_LocalATR_30` | Track 2 · Wave/Pivots | 3714 | 59.1% | +2.44% | +0.182 | **1.69** | 22.2% | +1.16 | 1.12 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_10_Pivot_Tight_ZigZag` | Track 2 · Wave/Pivots | 3575 | 58.8% | +2.27% | +0.161 | **1.63** | 21.3% | +1.05 | 1.14 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_09_Pivot_BW_Fractals` | Track 2 · Wave/Pivots | 3094 | 59.1% | +1.83% | +0.186 | **1.53** | 29.1% | +0.79 | 0.91 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T2_05_BW_Fractal_BOS` | Track 2 · Wave/Pivots | 1146 | 59.3% | +2.13% | +0.074 | **1.51** | 7.2% | +0.74 | 1.16 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |

#### Daily — Track 3 · Oscillators/Scorecard

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_T3_02_Miner_DTosc_DualTF` | Track 3 · Oscillators/Scorecard | 888 | 61.8% | +3.77% | +0.154 | **2.01** | 8.7% | +0.83 | 0.83 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_05_BW_AO_Strict` | Track 3 · Oscillators/Scorecard | 1160 | 62.8% | +3.33% | +0.149 | **1.92** | 8.2% | +0.84 | 0.80 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_12_Score_Replace_RSI_DTosc` | Track 3 · Oscillators/Scorecard | 3067 | 60.4% | +3.32% | +0.154 | **1.89** | 11.6% | +1.50 | 1.10 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_08_Ablate_NoRSIDiv` | Track 3 · Oscillators/Scorecard | 2980 | 60.2% | +3.32% | +0.149 | **1.88** | 11.5% | +1.42 | 1.10 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_01_Miner_DTosc_Cross` | Track 3 · Oscillators/Scorecard | 1753 | 59.6% | +3.22% | +0.154 | **1.88** | 10.6% | +1.09 | 1.16 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_13_Score_Replace_Vol_AO` | Track 3 · Oscillators/Scorecard | 3034 | 60.1% | +3.28% | +0.147 | **1.87** | 11.8% | +1.39 | 1.09 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_07_Ablate_NoVolSig` | Track 3 · Oscillators/Scorecard | 2968 | 60.2% | +3.28% | +0.149 | **1.87** | 11.4% | +1.36 | 1.09 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_09_Ablate_NoMomReclaim` | Track 3 · Oscillators/Scorecard | 2876 | 59.9% | +3.23% | +0.145 | **1.86** | 11.8% | +1.32 | 1.09 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_03_Miner_DTosc_OS_Turn` | Track 3 · Oscillators/Scorecard | 2191 | 59.2% | +3.18% | +0.147 | **1.84** | 11.4% | +1.22 | 1.12 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_10_Ablate_NoMAReclaim` | Track 3 · Oscillators/Scorecard | 2345 | 60.8% | +3.16% | +0.127 | **1.81** | 10.5% | +1.20 | 0.98 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_14_Score_7Check_Ge3` | Track 3 · Oscillators/Scorecard | 2716 | 59.9% | +3.08% | +0.137 | **1.80** | 11.3% | +1.33 | 1.10 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_06_Ablate_NoCandle` | Track 3 · Oscillators/Scorecard | 2459 | 60.7% | +3.02% | +0.125 | **1.76** | 11.0% | +1.18 | 1.03 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_11_EntryScore_Ge3` | Track 3 · Oscillators/Scorecard | 2255 | 60.6% | +2.95% | +0.121 | **1.74** | 10.7% | +1.10 | 0.95 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T3_04_BW_AO_Bull` | Track 3 · Oscillators/Scorecard | 2099 | 61.4% | +2.76% | +0.125 | **1.72** | 9.4% | +1.01 | 1.05 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |

#### Daily — Track 4 · Regime/Vol

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_T4_01_SPY_Above_200D` | Track 4 · Regime/Vol | 2568 | 60.9% | +3.63% | +0.168 | **2.06** | 10.2% | +1.62 | 1.76 | **CANDIDATE_PASS** | PF `1.88`, cSh `+1.08`, Win `61.9%`, Bear PF `1.84`, `n=2386` |
| `R2_T4_02_SPY_50_Gt_200D` | Track 4 · Regime/Vol | 2520 | 60.6% | +3.59% | +0.165 | **2.05** | 10.7% | +1.85 | 1.86 | **CANDIDATE_PASS** | PF `1.88`, cSh `+1.09`, Win `61.6%`, Bear PF `2.43`, `n=2321` |
| `R2_T4_03_SPY_Weekly_50W` | Track 4 · Regime/Vol | 2551 | 60.7% | +3.56% | +0.170 | **2.04** | 10.1% | +1.74 | 1.28 | **CANDIDATE_PASS** | PF `1.91`, cSh `+1.30`, Win `62.2%`, Bear PF `1.62`, `n=2374` |
| `R2_T4_06_ADX_Ge_18` | Track 4 · Regime/Vol | 2330 | 60.8% | +3.48% | +0.157 | **2.00** | 10.6% | +1.62 | 1.28 | **REJECTED_ON_HOLDOUT** | PF `1.87`, cSh `+1.05`, Win `61.9%`, Bear PF `1.38`, `n=2141` |
| `R2_T4_04_SPY_Bear_Tighten` | Track 4 · Regime/Vol | 3004 | 60.7% | +3.38% | +0.152 | **1.92** | 11.3% | +1.50 | 1.15 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T4_05_Chop_Lt_618` | Track 4 · Regime/Vol | 2893 | 60.3% | +3.34% | +0.151 | **1.91** | 11.3% | +1.38 | 1.13 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T4_07_ADX18_PlusDI` | Track 4 · Regime/Vol | 1471 | 60.8% | +3.33% | +0.135 | **1.85** | 10.1% | +1.14 | 1.04 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T4_09_OBV_Above_SMA20` | Track 4 · Regime/Vol | 2179 | 60.6% | +3.18% | +0.126 | **1.83** | 9.5% | +1.26 | 1.10 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T4_10_Vol_Accum_Any` | Track 4 · Regime/Vol | 2753 | 60.2% | +3.16% | +0.137 | **1.82** | 11.3% | +1.37 | 1.04 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |
| `R2_T4_08_CMF20_Positive` | Track 4 · Regime/Vol | 2219 | 59.7% | +2.90% | +0.128 | **1.72** | 11.0% | +0.97 | 0.93 | **REJECTED_ON_DEV** | — *(blocked at Dev)* |

#### Daily — Track 1 + Track 4 Combo

| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `R2_COMBO_T1_T4` | Track 1 + Track 4 Combo | 2002 | 64.4% | +6.03% | +0.275 | **2.43** | 16.2% | +1.94 | 1.89 | **PROMOTED_TO_V1_1** | PF `2.22`, cSh `+1.48`, Win `62.6%`, Bear PF `2.18`, `n=1876` |

**Daily Locked Holdout Vault Evaluation (`89` Tickers):**

- `R2_CHAMPION_V1_1` -> **ACTIVE_CHAMPION** | n=1876 · Win 62.6% · Ret +5.66% · R +0.247 · PF **2.22** · Inv 16.6% · cSh +1.48 | Bear: `2.18` | Active production v1.1 baseline (promoted from R2_COMBO_T1_T4)
- `R2_COMBO_T1_T4` -> **PROMOTED_TO_V1_1** | n=1876 · Win 62.6% · Ret +5.66% · R +0.247 · PF **2.22** · Inv 16.6% · cSh +1.48 | Bear: `2.18` | CANDIDATE_PASS Holdout (PF 2.22 vs 1.81, cSh +1.48 vs +1.13, Bear PF 2.18)
- `R2_T1_04_Trail_ATR25_KeepTgt` -> **CANDIDATE_PASS** | n=2154 · Win 62.3% · Ret +5.47% · R +0.237 · PF **2.11** · Inv 17.6% · cSh +1.46 | Bear: `1.44` | CANDIDATE_PASS Holdout (PF 2.11 vs 1.81, cSh +1.46 vs +1.13, Bear PF 1.44)
- `R2_T1_01_Trail_ATR25_NoCap` -> **CANDIDATE_PASS** | n=2109 · Win 62.0% · Ret +5.73% · R +0.236 · PF **2.17** · Inv 18.0% · cSh +1.36 | Bear: `1.48` | CANDIDATE_PASS Holdout (PF 2.17 vs 1.81, cSh +1.36 vs +1.13, Bear PF 1.48)
- `R2_T1_03_Trail_EMA20_NoCap` -> **CANDIDATE_PASS** | n=2112 · Win 62.0% · Ret +5.43% · R +0.234 · PF **2.09** · Inv 18.2% · cSh +1.42 | Bear: `1.43` | CANDIDATE_PASS Holdout (PF 2.09 vs 1.81, cSh +1.42 vs +1.13, Bear PF 1.43)
- `R2_T1_02_Trail_ATR30_NoCap` -> **CANDIDATE_PASS** | n=2098 · Win 62.1% · Ret +5.61% · R +0.240 · PF **2.14** · Inv 18.0% · cSh +1.44 | Bear: `1.49` | CANDIDATE_PASS Holdout (PF 2.14 vs 1.81, cSh +1.44 vs +1.13, Bear PF 1.49)
- `R2_T4_01_SPY_Above_200D` -> **CANDIDATE_PASS** | n=2386 · Win 61.9% · Ret +3.20% · R +0.150 · PF **1.88** · Inv 10.4% · cSh +1.08 | Bear: `1.84` | CANDIDATE_PASS Holdout (PF 1.88 vs 1.81, cSh +1.08 vs +1.13, Bear PF 1.84)
- `R2_T4_02_SPY_50_Gt_200D` -> **CANDIDATE_PASS** | n=2321 · Win 61.6% · Ret +3.15% · R +0.153 · PF **1.88** · Inv 10.4% · cSh +1.09 | Bear: `2.43` | CANDIDATE_PASS Holdout (PF 1.88 vs 1.81, cSh +1.09 vs +1.13, Bear PF 2.43)
- `R2_T4_03_SPY_Weekly_50W` -> **CANDIDATE_PASS** | n=2374 · Win 62.2% · Ret +3.26% · R +0.156 · PF **1.91** · Inv 10.2% · cSh +1.30 | Bear: `1.62` | CANDIDATE_PASS Holdout (PF 1.91 vs 1.81, cSh +1.30 vs +1.13, Bear PF 1.62)
- `R2_CHAMPION_V1` -> **SUPERSEDED_CHAMPION** | n=2780 · Win 61.5% · Ret +3.09% · R +0.147 · PF **1.81** · Inv 11.1% · cSh +1.13 | Bear: `1.29` | Superseded by pkg1-champion-v1.1
- `R2_T4_06_ADX_Ge_18` -> **REJECTED_ON_HOLDOUT** | n=2141 · Win 61.9% · Ret +3.22% · R +0.161 · PF **1.87** · Inv 10.3% · cSh +1.05 | Bear: `1.38` | Did not beat Champion on Holdout (PF 1.87 vs 1.81, cSh +1.05 vs +1.13, AvgR +0.161 vs +0.147)

---

## 4. Round 1 Historical Ledger & Graveyard of Rejected Ideas

_Backfilled from the initial 211-ticker benchmark (`E0`–`E15`, `W0`–`W4`). Avoid repeating rejected rules labeled `REJECTED_GRAVEYARD` or `REJECTED_OVERFIT`._

| ID | TF | Set B (`179`) Performance | Verdict | Lesson / Notes |
|---|---|---|---|---|
| `R1_E0_Baseline` | `weekly` | n=4379 · Win 62.8% · Ret +6.69% · R +0.241 · PF **2.33** · Inv 14.0% · cSh +1.92 | `BASELINE_V0` | Unfiltered Echo baseline (strong broad-market PF 2.33 on 179 unseen Set B) |
| `R1_E1_BuyStop_1b` | `weekly` | n=4042 · Win 63.2% · Ret +6.31% · R +0.209 · PF **2.23** · Inv 12.7% · cSh +1.69 | `REJECTED_ON_SETB` | Next-bar 1b buy-stop trimmed Weekly PF 2.33 -> 2.23 and cSh +1.92 -> +1.69 |
| `R1_E2_BuyStop_3b` | `weekly` | n=4116 · Win 62.9% · Ret +5.99% · R +0.193 · PF **2.16** · Inv 12.8% · cSh +1.68 | `REJECTED_ON_SETB` | 3b buy-stop diluted Weekly PF 2.33 -> 2.16 |
| `R1_E3_HTF_Lock` | `weekly` | n=3796 · Win 63.1% · Ret +6.54% · R +0.241 · PF **2.37** · Inv 11.7% · cSh +1.72 | `ADVISORY_ONLY` | Lifted Weekly PF 2.33 -> 2.37 but Bear PF dropped 1.31 -> 1.04; kept advisory |
| `R1_E4_Mansfield_RS` | `weekly` | n=2915 · Win 62.2% · Ret +6.41% · R +0.231 · PF **2.20** · Inv 13.4% · cSh +1.75 | `REJECTED_GRAVEYARD` | Hurt Weekly Win% (62.8 -> 62.2%), PF (2.33 -> 2.20), and cut trade count 33% |
| `R1_E5_Rising_200SMA` | `weekly` | n=3673 · Win 63.4% · Ret +6.48% · R +0.247 · PF **2.45** · Inv 11.7% · cSh +1.84 | `ADVISORY_CANDIDATE` | Set B Weekly PF 2.45 (Win 63.4%, Inv 11.7%), cuts n by 16% |
| `R1_E6a_EWO_Struct_All` | `weekly` | n=3792 · Win 63.8% · Ret +6.76% · R +0.210 · PF **2.34** · Inv 11.4% · cSh +1.97 | `ADVISORY_SUPERSEDED` | Strong cSh +1.97 & Inv 11.4%, superseded on Weekly by targeted W4 EWO gate |
| `R1_E6b_EWO_Struct_W4Only` | `weekly` | n=694 · Win 62.8% · Ret +6.30% · R +0.321 · PF **2.47** · Inv 16.6% · cSh +1.36 | `PROMOTED_TO_V1` | Core Weekly v1.0 W4 gate: lifts W4 Win% 59.2 -> 62.8%, PF 2.31 -> 2.47, Inv 24.6 -> 16.6% |
| `R1_E6c_W4_Baseline` | `weekly` | n=1489 · Win 59.2% · Ret +6.09% · R +0.376 · PF **2.31** · Inv 24.6% · cSh +1.62 | `REFERENCE_SLICE` | Wave 4 Support Hold baseline slice |
| `R1_E7_Alternation_Time` | `weekly` | n=3579 · Win 61.6% · Ret +6.53% · R +0.250 · PF **2.19** · Inv 17.0% · cSh +1.81 | `REJECTED_GRAVEYARD` | Hurt Weekly Win% (62.8 -> 61.6%), PF (2.33 -> 2.19), and raised Inv 14.0 -> 17.0% |
| `R1_E8_Channel_W2_Break` | `weekly` | n=3359 · Win 61.9% · Ret +6.28% · R +0.244 · PF **2.27** · Inv 14.3% · cSh +1.82 | `REJECTED_GRAVEYARD` | Blocked 68% of Weekly W2 Reversing winners; Set B PF dropped 2.33 -> 2.27 |
| `R1_E9a_W3_POR_Open` | `weekly` | n=360 · Win 62.2% · Ret +5.95% · R +0.197 · PF **1.91** · Inv 13.9% · cSh +0.97 | `PROMOTED_TO_V1` | Core Weekly v1.0 additive setup: 70.3% Win / 3.34 PF standalone when layered atop pullbacks |
| `R1_E9a_W3_POR_BuyStop3b` | `weekly` | n=301 · Win 64.5% · Ret +6.83% · R +0.229 · PF **2.14** · Inv 11.6% · cSh +1.12 | `REFERENCE_SLICE` | W3 POR 3-bar buy-stop variant |
| `R1_E9b_Pullbacks_BS3b_Plus_POR` | `weekly` | n=4148 · Win 62.9% · Ret +6.00% · R +0.193 · PF **2.16** · Inv 12.7% · cSh +1.67 | `REJECTED_DOMINATED` | Dominated because BS3b weakened pullbacks vs next-open |
| `R1_E10a_Eq_W4_Target_W4Only` | `weekly` | n=1505 · Win 59.5% · Ret +5.77% · R +0.361 · PF **2.25** · Inv 24.7% · cSh +1.63 | `REJECTED_GRAVEYARD` | W4 equality target cap lowered AvgR (+0.376 -> +0.361) and PF (2.31 -> 2.25) |
| `R1_E10b_Eq_W4_Target_All` | `weekly` | n=4398 · Win 62.9% · Ret +6.64% · R +0.239 · PF **2.33** · Inv 14.0% · cSh +2.01 | `INCONCLUSIVE` | Neutral PF 2.33, slightly lower AvgRet |
| `R1_E11_Exit_33pct_1.5R_CloseBE` | `weekly` | n=4400 · Win 64.0% · Ret +6.60% · R +0.240 · PF **2.36** · Inv 12.8% · cSh +1.94 | `PROMOTED_TO_V1` | Core v1.0 exit rule: lifts Weekly Win% 62.8 -> 64.0%, PF 2.33 -> 2.36, zero signal loss |
| `R1_E12_Miner_SwingLow_Stop_BS3b` | `weekly` | n=5774 · Win 49.0% · Ret +3.37% · R +0.449 · PF **1.68** · Inv 46.9% · cSh +1.33 | `REJECTED_GRAVEYARD` | Catastrophic whipsaw: Inv surged to 46.9%, Win% fell to 49.0%, PF collapsed to 1.68 |
| `R1_E13a_Combo_Bal_PureEntry` | `weekly` | n=2369 · Win 61.8% · Ret +5.68% · R +0.231 · PF **2.07** · Inv 14.7% · cSh +1.28 | `REJECTED_OVERFIT` | Overfitted Set A (PF 2.78); Set B underperformed baseline (PF 2.07 vs 2.33) |
| `R1_E13b_Combo_Bal_PlusExit` | `weekly` | n=2381 · Win 63.0% · Ret +5.62% · R +0.227 · PF **2.09** · Inv 13.6% · cSh +1.28 | `REJECTED_OVERFIT` | Overfitted Set A (PF 2.70); Set B degraded (PF 2.09 vs 2.33, Bear PF 0.93) |
| `R1_E13c_Combo_Bal_BS1b_Pure` | `weekly` | n=2314 · Win 61.8% · Ret +5.85% · R +0.240 · PF **2.12** · Inv 14.5% · cSh +1.31 | `REJECTED_OVERFIT` | Overfitted Set A (PF 2.92); Set B degraded (PF 2.12 vs 2.33) |
| `R1_E13d_Combo_Bal_PlusPOR_BS3b` | `weekly` | n=2427 · Win 62.2% · Ret +5.82% · R +0.227 · PF **2.10** · Inv 14.1% · cSh +1.38 | `REJECTED_OVERFIT` | Overfitted Set A (PF 2.71); Set B degraded (PF 2.10 vs 2.33) |
| `R1_E14a_HiConv_BS3b_Pure` | `weekly` | n=1522 · Win 61.6% · Ret +5.24% · R +0.224 · PF **1.97** · Inv 15.1% · cSh +1.20 | `REJECTED_OVERFIT` | Severe Set A overfit (PF 2.87 -> Set B 1.97) |
| `R1_E14b_HiConv_BS1b_Pure` | `weekly` | n=1467 · Win 61.8% · Ret +5.43% · R +0.225 · PF **2.03** · Inv 15.1% · cSh +1.28 | `REJECTED_OVERFIT` | Worst Set A overfit (PF 3.03 -> Set B 2.03, Bear PF < 1.0) |
| `R1_E14c_HiConv_BS1b_PlusExit` | `weekly` | n=1479 · Win 63.1% · Ret +5.34% · R +0.213 · PF **2.05** · Inv 13.9% · cSh +1.31 | `REJECTED_OVERFIT` | Overfitted Set A (PF 2.93 -> Set B 2.05) |
| `R1_E0_Baseline` | `daily` | n=6873 · Win 59.6% · Ret +3.18% · R +0.159 · PF **1.81** · Inv 13.6% · cSh +1.54 | `BASELINE_V0` | Unfiltered Echo baseline (PF 1.81 on 179 unseen Set B) |
| `R1_E1_BuyStop_1b` | `daily` | n=5773 · Win 60.2% · Ret +3.25% · R +0.151 · PF **1.85** · Inv 11.9% · cSh +1.42 | `PROMOTED_TO_V1` | Core Daily v1.0 execution rule: lifts Set B Win% 59.6 -> 60.2%, PF 1.81 -> 1.85, Bear PF 1.09 -> 1.20 |
| `R1_E2_BuyStop_3b` | `daily` | n=6331 · Win 60.2% · Ret +3.18% · R +0.153 · PF **1.82** · Inv 12.1% · cSh +1.48 | `REJECTED_DOMINATED` | Dominated by 1-bar buy-stop (PF 1.82 vs 1.85) |
| `R1_E3_HTF_Lock` | `daily` | n=5151 · Win 59.7% · Ret +3.12% · R +0.158 · PF **1.86** · Inv 12.2% · cSh +1.38 | `ADVISORY_ONLY` | Set B PF 1.86, but hard-blocking hurt live 74-watchlist V-bottom recoveries (PF 1.41); kept advisory in Trade Plan |
| `R1_E4_Mansfield_RS` | `daily` | n=4331 · Win 58.6% · Ret +3.17% · R +0.159 · PF **1.78** · Inv 13.6% · cSh +1.55 | `REJECTED_GRAVEYARD` | Hurt Daily Win% (59.6 -> 58.6%) and PF (1.81 -> 1.78) |
| `R1_E5_Rising_200SMA` | `daily` | n=5482 · Win 59.8% · Ret +3.10% · R +0.160 · PF **1.85** · Inv 12.1% · cSh +1.48 | `INCONCLUSIVE` | Set B PF 1.85 (+0.04) but cSh +1.48 vs +1.54 |
| `R1_E6a_EWO_Struct_All` | `daily` | n=6285 · Win 60.2% · Ret +3.20% · R +0.140 · PF **1.80** · Inv 11.8% · cSh +1.53 | `REJECTED_ON_SETB` | Hurt Daily AvgR (+0.159 -> +0.140) and PF (1.81 -> 1.80) |
| `R1_E6b_EWO_Struct_W4Only` | `daily` | n=1248 · Win 57.0% · Ret +3.36% · R +0.231 · PF **1.93** · Inv 24.0% · cSh +1.52 | `INCONCLUSIVE` | Lifted Daily W4 PF 1.85 -> 1.93; queued as optional follow-up |
| `R1_E6c_W4_Baseline` | `daily` | n=1988 · Win 54.8% · Ret +3.11% · R +0.245 · PF **1.85** · Inv 28.0% · cSh +1.48 | `REFERENCE_SLICE` | Wave 4 Support Hold baseline slice |
| `R1_E7_Alternation_Time` | `daily` | n=5483 · Win 58.7% · Ret +3.14% · R +0.169 · PF **1.75** · Inv 15.8% · cSh +1.43 | `REJECTED_GRAVEYARD` | Hurt Daily Win% (59.6 -> 58.7%) and PF (1.81 -> 1.75) |
| `R1_E8_Channel_W2_Break` | `daily` | n=5100 · Win 58.8% · Ret +3.15% · R +0.168 · PF **1.80** · Inv 14.6% · cSh +1.49 | `REJECTED_GRAVEYARD` | Good on Set A (PF 2.09) but degraded Set B PF 1.81 -> 1.80 |
| `R1_E9a_W3_POR_Open` | `daily` | n=770 · Win 61.0% · Ret +2.84% · R +0.144 · PF **1.69** · Inv 8.4% · cSh +0.62 | `REJECTED_ON_SETB` | Daily W3 POR lagged baseline (PF 1.69, cSh +0.62) |
| `R1_E9a_W3_POR_BuyStop3b` | `daily` | n=575 · Win 60.7% · Ret +2.70% · R +0.138 · PF **1.67** · Inv 6.4% · cSh +0.66 | `REJECTED_ON_SETB` | Daily W3 POR 3b buy-stop lagged baseline (PF 1.67) |
| `R1_E9b_Pullbacks_BS3b_Plus_POR` | `daily` | n=6450 · Win 60.3% · Ret +3.15% · R +0.150 · PF **1.81** · Inv 11.9% · cSh +1.47 | `REJECTED_ON_SETB` | Daily BS3b + POR matched baseline PF 1.81 |
| `R1_E10a_Eq_W4_Target_W4Only` | `daily` | n=2003 · Win 56.7% · Ret +2.80% · R +0.227 · PF **1.79** · Inv 28.0% · cSh +1.43 | `REJECTED_GRAVEYARD` | W4 equality target cap lowered Daily W4 AvgR (+0.245 -> +0.227) and PF (1.85 -> 1.79) |
| `R1_E10b_Eq_W4_Target_All` | `daily` | n=6918 · Win 60.0% · Ret +3.10% · R +0.154 · PF **1.79** · Inv 13.6% · cSh +1.53 | `REJECTED_ON_SETB` | Lowered Daily PF 1.81 -> 1.79 and AvgRet +3.18 -> +3.10% |
| `R1_E11_Exit_33pct_1.5R_CloseBE` | `daily` | n=6889 · Win 60.4% · Ret +3.12% · R +0.151 · PF **1.81** · Inv 12.9% · cSh +1.54 | `PROMOTED_TO_V1` | Core v1.0 exit rule: lifts Daily Win% 59.6 -> 60.4%, Inv 13.6 -> 12.9%, zero signal loss |
| `R1_E12_Miner_SwingLow_Stop_BS3b` | `daily` | n=9037 · Win 40.3% · Ret +1.05% · R +0.261 · PF **1.34** · Inv 58.2% · cSh +0.90 | `REJECTED_GRAVEYARD` | Catastrophic whipsaw: Inv surged to 58.2%, Win% fell to 40.3%, PF collapsed to 1.34 |
| `R1_E13a_Combo_Bal_PureEntry` | `daily` | n=2809 · Win 59.5% · Ret +3.26% · R +0.182 · PF **1.87** · Inv 15.1% · cSh +1.24 | `REJECTED_OVERFIT` | Improved Set B Bear PF (1.35) but halved trade count & cut live 74-watchlist PF to 1.41 |
| `R1_E13b_Combo_Bal_PlusExit` | `daily` | n=2821 · Win 60.5% · Ret +3.16% · R +0.174 · PF **1.86** · Inv 14.1% · cSh +1.24 | `REJECTED_OVERFIT` | Cut Set B n by 59% & hurt live watchlist PF (1.41 vs 1.79 v1.0) |
| `R1_E13c_Combo_Bal_BS1b_Pure` | `daily` | n=2517 · Win 59.7% · Ret +3.28% · R +0.178 · PF **1.88** · Inv 15.3% · cSh +1.23 | `REJECTED_OVERFIT` | Cut Set B n by 63%; abandoned for production Daily after watchlist PF regression |
| `R1_E13d_Combo_Bal_PlusPOR_BS3b` | `daily` | n=2980 · Win 59.4% · Ret +3.14% · R +0.173 · PF **1.83** · Inv 14.2% · cSh +1.16 | `REJECTED_OVERFIT` | Cut Set B n by 57%; dominated by simpler v1.0 rules |
| `R1_E14a_HiConv_BS3b_Pure` | `daily` | n=1926 · Win 58.2% · Ret +3.17% · R +0.172 · PF **1.80** · Inv 16.2% · cSh +0.97 | `REJECTED_OVERFIT` | Cut Set B n by 72%; cSh collapsed +1.54 -> +0.97 |
| `R1_E14b_HiConv_BS1b_Pure` | `daily` | n=1716 · Win 57.7% · Ret +3.08% · R +0.166 · PF **1.77** · Inv 16.4% · cSh +1.12 | `REJECTED_OVERFIT` | Cut Set B n by 75%; cSh dropped +1.54 -> +1.12 |
| `R1_E14c_HiConv_BS1b_PlusExit` | `daily` | n=1723 · Win 58.9% · Ret +2.97% · R +0.154 · PF **1.76** · Inv 15.3% · cSh +1.12 | `REJECTED_OVERFIT` | Cut Set B n by 75%; PF fell 1.81 -> 1.76 |

### Round 1 Warnings Lab (`E15`)

| ID | TF | n | Acc% | Avg Drop Avoided | W5 Acc% | WB Acc% | Verdict |
|---|---|---:|---:|---:|---:|---:|---|
| `R1_W0_Baseline` | `weekly` | 4681 | 48.9% | -10.3% | 44.6% | 50.6% | `BASELINE_V0` |
| `R1_W1_Plus_EWO_Div_Ge3` | `weekly` | 5215 | 48.0% | -10.0% | 43.1% | 50.6% | `REJECTED_GRAVEYARD` |
| `R1_W2_Plus_24TL_Ge3` | `weekly` | 4773 | 48.8% | -10.3% | 44.4% | 50.6% | `REJECTED_GRAVEYARD` |
| `R1_W3_Plus_Both_Ge3` | `weekly` | 5274 | 47.9% | -10.0% | 43.1% | 50.6% | `REJECTED_GRAVEYARD` |
| `R1_W4_Strict_W5_Confirmed` | `weekly` | 4095 | 49.4% | -10.6% | 43.7% | 50.6% | `PROMOTED_TO_V1` |
| `R1_W0_Baseline` | `daily` | 8101 | 37.8% | -6.9% | 32.9% | 39.2% | `BASELINE_V0` |
| `R1_W1_Plus_EWO_Div_Ge3` | `daily` | 8688 | 37.6% | -6.8% | 33.5% | 39.2% | `REJECTED_GRAVEYARD` |
| `R1_W2_Plus_24TL_Ge3` | `daily` | 8226 | 37.7% | -6.9% | 32.9% | 39.2% | `REJECTED_GRAVEYARD` |
| `R1_W3_Plus_Both_Ge3` | `daily` | 8756 | 37.6% | -6.8% | 33.6% | 39.2% | `REJECTED_GRAVEYARD` |
| `R1_W4_Strict_W5_Confirmed` | `daily` | 7288 | 38.1% | -7.0% | 31.4% | 39.1% | `PROMOTED_TO_V1` |
