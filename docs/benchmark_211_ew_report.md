# PulseWave — 211-Ticker (20-Year) Out-of-Sample Elliott Wave Benchmark Report

**Generated from:** `backend/.cache/benchmark20y/_benchmark_report.json` (`ew_benchmark_lab.py`, zero-lookahead `2006–2026`, run time `26.3s`)  
**Sample:** **211 tickers total** — **Set A (Discovery Watchlist): 32 tickers** vs. **Set B (Unseen Broad Market across 10 buckets): 179 tickers** (`134/135` newly downloaded from GitHub Actions Run `49770736820` + `45` initial Set B tickers; only `MMC` returned empty rows from Tiingo).

---

## 1. Executive Verdict: Why the 179-Ticker Test Matters

Testing across `211` tickers (up from `77`) caught a classic **small-sample watchlist overfit**:

1. **Package 1's core baseline (`E0_Baseline`) already generalizes cleanly to the broad market.**
   - **Weekly Set B (`n = 4,379` trades):** **`62.8%` Win**, **`+6.69%` Avg Ret** (`+0.241R`), **`PF = 2.33`**, `14.0%` invalidation, **`76.2%` Cohort Win%**, **Cohort Sharpe `+1.92`**.
   - **Daily Set B (`n = 6,873` trades):** **`59.6%` Win**, **`+3.18%` Avg Ret** (`+0.159R`), **`PF = 1.81`**, `13.6%` invalidation, **`69.8%` Cohort Win%**, **Cohort Sharpe `+1.54`**.
   - Across all 10 unseen buckets (including Energy, Financials, Staples, REITs, Macro ETFs, and Fallen Angels / Lost-Decade Laggards), `E0_Baseline` stays profitable everywhere (`PF 1.52–3.00`).

2. **Complex stacked filters (`E13`–`E14c`) overfitted the 32-ticker Weekly watchlist.**
   - On **Set A Weekly**, stacking `E14b_HiConv_BS1b_Pure` jumped `PF` from `2.33` → `3.03` (`cSh +1.70`).
   - On **Set B (179 unseen Weekly tickers)**, **every single `E13`–`E14` combo underperformed `E0_Baseline`** (`PF 1.97–2.12` vs `2.33`, `cSh +1.20–1.38` vs `+1.92`, Bear/Crash `PF 0.90–0.93` vs `1.31`), largely because `E8` (`channel_w2`) and multi-gate filters eliminated `68%` of Weekly `W2 Reversing` setups (`n = 2,507, Win = 65.2%, PF = 2.55, Inv = 7.7%`).

3. **Weekly and Daily behave differently:**
   - **On Weekly**, selective single rules beat heavy stacking: `E5_Rising_200SMA` (`PF 2.45`), `E3_HTF_Lock` (`PF 2.37`), `E11_Exit_33pct_1.5R_CloseBE` (`Win 64.0%, PF 2.36`), `E6a_EWO_Struct_All` (`Win 63.8%, cSh +1.97`), and `E6b_EWO_Struct_W4Only` (`W4 PF 2.47, Inv -8.0 pp`).
   - **On Daily**, stacked structure + confirmation (`E13b_Combo_Bal_PlusExit` / `E13c_Combo_Bal_BS1b_Pure`) **beats baseline** on Profit Factor (`1.86–1.88` vs `1.81`), Win% (`60.5%` vs `59.6%`), and especially **Bear/Crash** resilience (`PF 1.35–1.36` vs `1.09`, `Win 52.0–53.4%` vs `49.1%`), though it trims total signal count (`~6,873` → `2,517–2,821`).

---

## 2. Full Experiment Matrix — Set A (`32`) vs Set B (`179`)

### 2A. Weekly (`2006–2026`, Zero-Lookahead)

| Experiment | Set A n | Set A Win% | Set A PF | Set A cSh | Set B n | Set B Win% | Set B AvgRet | Set B AvgR | Set B PF | Set B Inv% | Set B cWin% | Set B cSh | Set B cDD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `E0_Baseline` | 508 | 59.4% | 2.33 | +1.31 | 4379 | 62.8% | +6.69% | +0.241 | 2.33 | 14.0% | 76.2% | +1.92 | -87.9% |
| `E1_BuyStop_1b` | 464 | 60.3% | 2.38 | +1.33 | 4042 | 63.2% | +6.31% | +0.209 | 2.23 | 12.7% | 72.5% | +1.69 | -90.5% |
| `E2_BuyStop_3b` | 470 | 61.3% | 2.34 | +1.29 | 4116 | 62.9% | +5.99% | +0.193 | 2.16 | 12.8% | 73.3% | +1.68 | -91.0% |
| `E3_HTF_Lock` | 427 | 60.7% | 2.43 | +1.22 | 3796 | 63.1% | +6.54% | +0.241 | **2.37** | **11.7%** | 74.2% | +1.72 | -94.9% |
| `E4_Mansfield_RS` | 393 | 58.3% | 2.42 | +1.26 | 2915 | 62.2% | +6.41% | +0.231 | 2.20 | 13.4% | 75.0% | +1.75 | -90.6% |
| `E5_Rising_200SMA` | 399 | 59.6% | 2.06 | +1.22 | 3673 | **63.4%** | +6.48% | +0.247 | **2.45** | **11.7%** | 74.8% | +1.84 | -89.7% |
| `E6a_EWO_Struct_All` | 416 | 59.4% | 2.36 | +0.94 | 3792 | **63.8%** | **+6.76%** | +0.210 | **2.34** | **11.4%** | 74.1% | **+1.97** | -88.0% |
| `E6b_EWO_Struct_W4Only` | 55 | 63.6% | 4.01 | +1.57 | 694 | 62.8% | +6.30% | +0.321 | **2.47** | 16.6% | 69.7% | +1.36 | **-77.9%** |
| `E6c_W4_Baseline` | 194 | 60.3% | 2.67 | +1.51 | 1489 | 59.2% | +6.09% | +0.376 | 2.31 | 24.6% | 69.0% | +1.62 | -70.3% |
| `E7_Alternation_Time` | 440 | 59.3% | 2.50 | +1.37 | 3579 | 61.6% | +6.53% | +0.250 | 2.19 | 17.0% | 73.3% | +1.81 | -88.3% |
| `E8_Channel_W2_Break` | 408 | 60.3% | 2.60 | +1.37 | 3359 | 61.9% | +6.28% | +0.244 | 2.27 | 14.3% | **77.5%** | +1.82 | -89.6% |
| `E9a_W3_POR_Open` | 33 | 69.7% | 2.36 | +1.07 | 360 | 62.2% | +5.95% | +0.197 | 1.91 | 13.9% | 64.5% | +0.97 | -82.3% |
| `E9a_W3_POR_BuyStop3b` | 27 | 70.4% | 2.51 | +1.22 | 301 | **64.5%** | **+6.83%** | +0.229 | 2.14 | 11.6% | 64.0% | +1.12 | -82.3% |
| `E9b_Pullbacks_BS3b_Plus_POR` | 470 | 61.7% | 2.36 | +1.28 | 4148 | 62.9% | +6.00% | +0.193 | 2.16 | 12.7% | 73.8% | +1.67 | -90.6% |
| `E10a_Eq_W4_Target_W4Only` | 197 | 60.4% | 2.28 | +1.37 | 1505 | 59.5% | +5.77% | +0.361 | 2.25 | 24.7% | 70.7% | +1.63 | -76.1% |
| `E10b_Eq_W4_Target_All` | 512 | 59.6% | 2.23 | +1.22 | 4398 | 62.9% | +6.64% | +0.239 | 2.33 | 14.0% | 76.2% | **+2.01** | -87.2% |
| `E11_Exit_33pct_1.5R_CloseBE` | 518 | 60.2% | 2.15 | +1.18 | 4400 | **64.0%** | +6.60% | +0.240 | **2.36** | 12.8% | 75.0% | **+1.94** | -87.4% |
| `E12_Miner_SwingLow_Stop_BS3b` | 674 | 47.9% | 1.75 | +0.91 | 5774 | 49.0% | +3.37% | +0.449 | 1.68 | 46.9% | 65.4% | +1.33 | -80.5% |
| `E13a_Combo_Bal_PureEntry` | 294 | 64.3% | 2.78 | +1.59 | 2369 | 61.8% | +5.68% | +0.231 | 2.07 | 14.7% | 72.2% | +1.28 | -95.8% |
| `E13b_Combo_Bal_PlusExit` | 297 | 66.3% | 2.70 | +1.59 | 2381 | 63.0% | +5.62% | +0.227 | 2.09 | 13.6% | 72.2% | +1.28 | -95.7% |
| `E13c_Combo_Bal_BS1b_Pure` | 292 | 64.7% | 2.92 | +1.63 | 2314 | 61.8% | +5.85% | +0.240 | 2.12 | 14.5% | 71.0% | +1.31 | -94.7% |
| `E13d_Combo_Bal_PlusPOR_BS3b` | 299 | 64.5% | 2.71 | +1.41 | 2427 | 62.2% | +5.82% | +0.227 | 2.10 | 14.1% | 71.7% | +1.38 | -95.4% |
| `E14a_HiConv_BS3b_Pure` | 223 | 65.5% | 2.87 | +1.72 | 1522 | 61.6% | +5.24% | +0.224 | 1.97 | 15.1% | 65.9% | +1.20 | -92.9% |
| `E14b_HiConv_BS1b_Pure` | 221 | 65.6% | 3.03 | +1.70 | 1467 | 61.8% | +5.43% | +0.225 | 2.03 | 15.1% | 66.8% | +1.28 | -90.0% |
| `E14c_HiConv_BS1b_PlusExit` | 222 | 66.7% | 2.93 | +1.64 | 1479 | 63.1% | +5.34% | +0.213 | 2.05 | 13.9% | 67.2% | +1.31 | -88.7% |

### 2B. Daily (`2006–2026`, Zero-Lookahead)

| Experiment | Set A n | Set A Win% | Set A PF | Set A cSh | Set B n | Set B Win% | Set B AvgRet | Set B AvgR | Set B PF | Set B Inv% | Set B cWin% | Set B cSh | Set B cDD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `E0_Baseline` | 861 | 55.3% | 1.78 | +0.77 | 6873 | 59.6% | +3.18% | +0.159 | 1.81 | 13.6% | 69.8% | +1.54 | -62.8% |
| `E1_BuyStop_1b` | 683 | 57.8% | 1.93 | +0.88 | 5773 | **60.2%** | **+3.25%** | +0.151 | **1.85** | **11.9%** | 71.4% | +1.42 | -70.4% |
| `E2_BuyStop_3b` | 764 | 57.2% | 1.86 | +0.84 | 6331 | **60.2%** | +3.18% | +0.153 | 1.82 | 12.1% | 68.2% | +1.48 | -67.3% |
| `E3_HTF_Lock` | 607 | 58.5% | 1.90 | +0.95 | 5151 | 59.7% | +3.12% | +0.158 | **1.86** | 12.2% | 70.0% | +1.38 | -74.5% |
| `E4_Mansfield_RS` | 612 | 57.2% | 1.83 | +0.97 | 4331 | 58.6% | +3.17% | +0.159 | 1.78 | 13.6% | 68.2% | **+1.55** | -61.1% |
| `E5_Rising_200SMA` | 663 | 56.3% | 1.79 | +0.85 | 5482 | 59.8% | +3.10% | +0.160 | **1.85** | 12.1% | **73.0%** | +1.48 | -68.8% |
| `E6a_EWO_Struct_All` | 777 | 55.3% | 1.75 | +0.74 | 6285 | **60.2%** | +3.20% | +0.140 | 1.80 | **11.8%** | 66.9% | +1.53 | -64.3% |
| `E6b_EWO_Struct_W4Only` | 158 | 51.3% | 1.55 | +0.66 | 1248 | 57.0% | +3.36% | +0.231 | **1.93** | 24.0% | 69.1% | +1.52 | **-43.4%** |
| `E6c_W4_Baseline` | 284 | 52.5% | 1.84 | +0.85 | 1988 | 54.8% | +3.11% | +0.245 | 1.85 | 28.0% | 68.1% | +1.48 | -44.2% |
| `E7_Alternation_Time` | 695 | 55.1% | 1.92 | +0.95 | 5483 | 58.7% | +3.14% | +0.169 | 1.75 | 15.8% | 69.0% | +1.43 | -64.1% |
| `E8_Channel_W2_Break` | 653 | 57.3% | 2.09 | +1.07 | 5100 | 58.8% | +3.15% | +0.168 | 1.80 | 14.6% | 70.6% | +1.49 | -59.9% |
| `E9a_W3_POR_Open` | 92 | 58.7% | 1.89 | +1.16 | 770 | 61.0% | +2.84% | +0.144 | 1.69 | 8.4% | 60.4% | +0.62 | -74.9% |
| `E9a_W3_POR_BuyStop3b` | 69 | 63.8% | 1.63 | +0.98 | 575 | 60.7% | +2.70% | +0.138 | 1.67 | 6.4% | 59.5% | +0.66 | -77.5% |
| `E9b_Pullbacks_BS3b_Plus_POR` | 770 | 57.5% | 1.86 | +0.89 | 6450 | **60.3%** | +3.15% | +0.150 | 1.81 | 11.9% | 68.6% | +1.47 | -68.0% |
| `E10a_Eq_W4_Target_W4Only` | 296 | 53.7% | 1.58 | +0.75 | 2003 | 56.7% | +2.80% | +0.227 | 1.79 | 28.0% | 68.1% | +1.43 | -38.4% |
| `E10b_Eq_W4_Target_All` | 873 | 55.4% | 1.72 | +0.75 | 6918 | 60.0% | +3.10% | +0.154 | 1.79 | 13.6% | 69.8% | +1.53 | -61.5% |
| `E11_Exit_33pct_1.5R_CloseBE` | 866 | 56.7% | 1.73 | +0.70 | 6889 | **60.4%** | +3.12% | +0.151 | 1.81 | 12.9% | 69.8% | +1.54 | -61.0% |
| `E12_Miner_SwingLow_Stop_BS3b` | 1118 | 42.3% | 1.38 | +0.58 | 9037 | 40.3% | +1.05% | +0.261 | 1.34 | 58.2% | 62.4% | +0.90 | -46.3% |
| `E13a_Combo_Bal_PureEntry` | 375 | 59.5% | 2.03 | +0.95 | 2809 | 59.5% | **+3.26%** | **+0.182** | **1.87** | 15.1% | 68.9% | +1.24 | -77.0% |
| `E13b_Combo_Bal_PlusExit` | 376 | 61.7% | 2.07 | +1.02 | 2821 | **60.5%** | +3.16% | +0.174 | **1.86** | 14.1% | 68.5% | +1.24 | -76.8% |
| `E13c_Combo_Bal_BS1b_Pure` | 335 | 60.9% | 2.12 | +1.08 | 2517 | 59.7% | **+3.28%** | **+0.178** | **1.88** | 15.3% | 67.6% | +1.23 | -64.4% |
| `E13d_Combo_Bal_PlusPOR_BS3b` | 387 | 59.4% | 2.00 | +0.93 | 2980 | 59.4% | +3.14% | +0.173 | 1.83 | 14.2% | 69.7% | +1.16 | -79.0% |
| `E14a_HiConv_BS3b_Pure` | 306 | 58.2% | 2.05 | +1.00 | 1926 | 58.2% | +3.17% | +0.172 | 1.80 | 16.2% | 65.7% | +0.97 | -84.7% |
| `E14b_HiConv_BS1b_Pure` | 276 | 60.5% | 2.20 | +1.13 | 1716 | 57.7% | +3.08% | +0.166 | 1.77 | 16.4% | 65.8% | +1.12 | -65.9% |
| `E14c_HiConv_BS1b_PlusExit` | 277 | 62.8% | 2.25 | +1.22 | 1723 | 58.9% | +2.97% | +0.154 | 1.76 | 15.3% | 65.8% | +1.12 | -61.9% |

---

## 3. Badge-Level Anatomy on Set B (`179` Tickers)

| Timeframe | Strategy | Badge | n | Win% | AvgRet | AvgR | PF | Inv% | cSh |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| **Weekly** | `E0_Baseline` | `A+ Setup` | 65 | 60.0% | +7.52% | +0.199 | 2.02 | 20.0% | +0.75 |
| **Weekly** | `E0_Baseline` | **`W2 Reversing`** | **2507** | **65.2%** | **+7.41%** | **+0.203** | **2.55** | **7.7%** | **+1.90** |
| **Weekly** | `E0_Baseline` | `W2 Sweet Spot` | 522 | 58.0% | +4.39% | +0.163 | 1.64 | 23.6% | +1.02 |
| **Weekly** | `E0_Baseline` | `W4 Support Hold` | 1285 | 60.2% | +6.19% | +0.351 | 2.34 | 22.1% | +1.59 |
| **Weekly** | `E13d` (POR add-on) | **`W3 Breakout`** | **111** | **70.3%** | **+10.41%** | **+0.355** | **3.34** | **7.2%** | **+1.35** |
| **Daily** | `E0_Baseline` | `A+ Setup` | 267 | 62.9% | +4.06% | +0.197 | 2.02 | 9.4% | +0.88 |
| **Daily** | `E0_Baseline` | `W2 Reversing` | 3852 | 61.1% | +3.29% | +0.113 | 1.84 | 7.7% | +1.41 |
| **Daily** | `E0_Baseline` | `W2 Sweet Spot` | 978 | 58.9% | +2.40% | +0.124 | 1.50 | 16.9% | +0.88 |
| **Daily** | `E0_Baseline` | `W4 Support Hold` | 1776 | 56.3% | +3.24% | +0.272 | 1.91 | 25.4% | +1.46 |
| **Daily** | `E13b_Combo_Bal_PlusExit` | `W2 Reversing` | 884 | **63.9%** | **+3.64%** | +0.119 | **2.01** | **5.0%** | +1.12 |
| **Daily** | `E13b_Combo_Bal_PlusExit` | `W2 Sweet Spot` | 346 | **62.4%** | **+3.16%** | +0.133 | **1.83** | **6.6%** | +1.00 |
| **Daily** | `E13b_Combo_Bal_PlusExit` | `W4 Support Hold` | 1481 | 58.0% | +2.95% | +0.221 | 1.81 | 22.1% | +1.01 |

Key insight: **`W2 Reversing`** is the highest-volume, lowest-invalidation (`7.7%` on `E0`) workhorse on both timeframes, while **`W2 Sweet Spot`** benefits sharply on **Daily** from confirmation + trend/channel filters (`PF 1.50 → 1.83–2.07`, `Inv 16.9% → 4.2–6.6%`). Requiring Weekly **W3 Breakout (POR)** alongside pullbacks adds high-win `70.3%` (`PF 3.34`) Weekly breakouts without dragging down overall expectancy.

---

## 4. Regime Robustness (`2006–2016` vs `2017–2026` & Bear Stress) — Set B

| Timeframe | Rule / Strategy | `2006–2016` Win / PF / cSh | `2017–2026` Win / PF / cSh | Bear & Crash (`2007–09`, `2021–22`) Win / Ret / PF / Inv | Bull/Other Win / PF / cSh |
|---|---|---|---|---|---|
| **Weekly** | `E0_Baseline` | `64.0% / 2.22 / +1.76` | `61.6% / 2.47 / +2.26` | **`51.1% / +2.75% / 1.31 / 26.0%`** | `66.1% / 2.96 / +2.54` |
| **Weekly** | `E1_BuyStop_1b` | `65.1% / 2.14 / +1.55` | `61.3% / 2.34 / +1.91` | `50.2% / +1.51% / 1.16 / 25.0%` | `66.7% / 2.92 / +2.30` |
| **Weekly** | `E3_HTF_Lock` | `65.3% / 2.31 / +1.46` | `60.9% / 2.43 / +2.19` | `48.4% / +0.40% / 1.04 / 21.6%` | **`66.1% / 2.98 / +2.62`** |
| **Weekly** | `E13b_Combo_Bal_PlusExit` | `65.2% / 2.07 / +1.08` | `61.0% / 2.11 / +1.53` | `49.3% / -0.63% / 0.93 / 22.0%` | `65.9% / 2.60 / +1.87` |
| **Daily** | `E0_Baseline` | `63.0% / 1.98 / +1.70` | `56.3% / 1.66 / +1.37` | `49.1% / +0.57% / 1.09 / 24.2%` | `62.2% / 2.12 / +2.06` |
| **Daily** | `E1_BuyStop_1b` | `63.9% / 2.08 / +1.27` | `56.5% / 1.66 / +1.41` | `51.1% / +1.17% / 1.20 / 19.6%` | `62.3% / 2.11 / +1.95` |
| **Daily** | `E3_HTF_Lock` | `62.0% / 1.92 / +1.27` | `57.5% / 1.80 / +1.50` | `48.9% / +0.71% / 1.13 / 20.6%` | `61.9% / 2.11 / +1.99` |
| **Daily** | **`E13b_Combo_Bal_PlusExit`** | `62.8% / 1.95 / +1.07` | **`58.5% / 1.79 / +1.41`** | **`53.4% / +1.68% / 1.35 / 18.6%`** | `62.1% / 2.02 / +1.85` |

Notable split:
- **Weekly** edge stayed *stronger* in the recent decade (`2017–2026` `E0` `PF = 2.47, cSh = +2.26` vs `2006–2016` `2.22, +1.76`).
- **Daily** edge decayed slightly after `2017` under `E0_Baseline` (`PF 1.98 → 1.66`), and `E13b` / `E3_HTF_Lock` restored Daily post-`2017` PF (`1.79–1.80`) plus made Bear/Crash Daily trades genuinely positive (`PF 1.35`, `+0.100R`).

---

## 5. Sector / Archetype Breakdown on Set B (`10` Buckets)

| Bucket | Weekly `E0` Win / PF / cSh | Weekly `E13b` Win / PF / cSh | Daily `E0` Win / PF / cSh | Daily `E13b` Win / PF / cSh |
|---|---|---|---|---|
| Consumer Disc & Retail | `68.2% / 2.93 / +1.66` | **`69.2% / 3.01 / +1.45`** | `58.4% / 1.94 / +1.16` | **`63.6% / 2.42 / +1.27`** |
| Consumer Staples | `68.2% / 3.00 / +1.74` | `69.6% / 2.36 / +1.31` | `63.4% / 2.01 / +0.73` | **`63.1% / 2.26 / +1.00`** |
| Energy | `58.4% / 2.25 / +1.06` | `62.3% / 2.25 / +0.78` | `57.2% / 1.75 / +0.86` | `56.9% / 1.67 / +0.49` |
| **Fallen Angels & Laggards** | **`52.5% / 1.66 / +0.89`** | `51.0% / 1.47 / +0.50` | `54.8% / 1.52 / +0.69` | **`58.1% / 1.78 / +0.98`** |
| Financials | `63.1% / 2.07 / +1.21` | `64.3% / 1.89 / +0.78` | `63.0% / 1.91 / +0.94` | `60.3% / 1.47 / +0.44` |
| Healthcare & Pharma | **`64.1% / 2.66 / +1.55`** | `61.0% / 1.97 / +0.75` | `60.9% / 2.02 / +1.12` | **`62.9% / 2.21 / +1.16`** |
| Industrials & Defense | **`69.8% / 2.94 / +1.69`** | `65.6% / 2.22 / +1.13` | `61.4% / 1.93 / +1.10` | `61.2% / 1.72 / +0.56` |
| Macro & Sector ETFs | `63.4% / 2.04 / +1.08` | `64.2% / 2.15 / +0.99` | `60.8% / 1.79 / +0.83` | **`62.2% / 2.00 / +0.95`** |
| Tech & Mid-Cap Compounders | `62.9% / 2.51 / +1.26` | `66.9% / 2.32 / +0.98` | `59.7% / 1.79 / +1.17` | `58.4% / 1.72 / +0.69` |
| Utilities, REITs & Materials | `63.7% / 2.53 / +1.21` | `63.8% / 2.27 / +1.17` | `61.4% / 1.94 / +1.15` | **`61.9% / 2.10 / +0.99`** |

---

## 6. E15 Warnings Lab (`W5 Exhaustion` & `Wave B Trap`)

| Variant | Weekly Set A (n / Acc / Drop) | Weekly Set B (n / Acc / Drop) | Daily Set A (n / Acc / Drop) | Daily Set B (n / Acc / Drop) |
|---|---|---|---|---|
| `W0_Baseline` | `713 / 62.1% / -17.6%` | `4681 / 48.9% / -10.3%` | `1124 / 52.7% / -12.2%` | `8101 / 37.8% / -6.9%` |
| `W1_Plus_EWO_Div_Ge3` | `794 / 60.8% / -16.9%` | `5215 / 48.0% / -10.0%` | `1189 / 52.3% / -12.0%` | `8688 / 37.6% / -6.8%` |
| `W2_Plus_24TL_Ge3` | `737 / 62.1% / -17.4%` | `4773 / 48.8% / -10.3%` | `1134 / 52.8% / -12.2%` | `8226 / 37.7% / -6.9%` |
| `W3_Plus_Both_Ge3` | `802 / 61.0% / -16.8%` | `5274 / 47.9% / -10.0%` | `1198 / 52.5% / -12.0%` | `8756 / 37.6% / -6.8%` |
| `W4_Strict_W5_Confirmed` | **`622 / 64.5% / -18.2%`** | **`4095 / 49.4% / -10.6%`** | **`1006 / 54.4% / -12.5%`** | **`7288 / 38.1% / -7.0%`** |

On Set B Weekly, `WB` (`Wave B Trap`) stays at `50.6%` (`n = 3,387`), while tightening W5 alerts to require confirmation (`W4_Strict_W5_Confirmed`) halves Weekly W5 noise (`1,294` → `707`) and Daily W5 noise (`1,788` → `971`) with slightly higher accuracy (`38.1%` Daily, `49.4%` Weekly).

---

## 7. Evidence-Backed Recommendations for Package 1

Do **not** blindly ship the 32-ticker watchlist `E14b` preset into production — on `179` unseen tickers it hurts Weekly performance. Instead, promote **only** the timeframe-appropriate rules that proved positive out-of-sample on Set B:

1. **Trade Management / Partial Exit (`E11_Exit_33pct_1.5R_CloseBE`):** Scale out `33%` at `+1.5R` and trail close-based breakeven — improves Win% (`+1.2 pp` Weekly, `+0.8 pp` Daily) and Weekly PF (`2.36`) with zero signal loss.
2. **EWO Peak & Reset Quality Gate on Wave 4 (`E6b`):** Lifts Set B `W4 Support Hold` Win% (`59.2% → 62.8%` Weekly, `54.8% → 57.0%` Daily), lifts PF (`2.31 → 2.47` Weekly, `1.85 → 1.93` Daily), and cuts W4 invalidations by `4–8 pp`.
3. **Timeframe-Aware Execution & Regime Conditioning:**
   - **Weekly:** Preserve `W2 Reversing` pullback entries cleanly without forcing hard `channel_w2` or weekly `BuyStop` delays; use `Rising 200SMA` (`E5`, `PF 2.45`) / `HTF` (`E3`, `PF 2.37`) as **conviction/sizing boosters** rather than hard blocks during bear bottoms, and optionally surface `W3 Breakout (POR)` (`70.3%` Win, `PF 3.34`).
   - **Daily:** Use `BuyStop +1 bar` (`E1`, `PF 1.85`) + `HTF Lock` (`E3`, `PF 1.86`) + `E13b` structure gates during downtrends/bear regimes (`Bear/Crash PF 1.35` vs `1.09`).
4. **Drop `E12` Swing-Low Stop & Restrict `W5 Exhaustion` Alerts (`W4_Strict`):** `E12` degrades Win% to `40–49%`; requiring EWO divergence OR `2–4` trendline break on `W5 Exhaustion` cuts warning spam by `~45%` without losing downside protection.
