# Package 1 Enhanced Specification: Elliott Wave Rules & Decision Commentary

*(Distilled from all 5 Echo Analysis articles: "How I Find Support", "How to Use Fibonacci", "The Three Corrections", "What I Wait For Before I Buy", and "Most People Buy Wave 5".)*

---

## Part 1: Automated Engine Rules (Python Code)

These rules are calculated mathematically from your Tiingo EOD data and rendered directly on the chart.

### 1.1 Charting & Fibonacci Math Rules
* **Wick-to-Wick Anchoring:** All ZigZag pivots and Fibonacci calculations must use candle `High` and `Low` (wicks), never open/close bodies.
* **Log Scale on Higher Timeframes:** Calculate Fibonacci retracements and extensions in **logarithmic scale** on `Monthly` and `Weekly` charts (or any swing $>100\%$); linear scale is acceptable on `Daily`.
* **Two Distinct Fibonacci Tools (Critical Distinction):**
  * **Retracement (2 points: Swing Low $\rightarrow$ Swing High):** Used strictly for pullbacks (`Wave 2`, `Wave 4`, and post-5-wave corrections).
  * **Trend-Based Extension (3 points: Start of W1 $\rightarrow$ End of W1 $\rightarrow$ End of W2):** Used strictly for forward targets (`Wave 3`, `Wave 5`, and `Wave C`). *Never read a Wave 3 target off the 2-point retracement tool.*
* **Zones, Not Lines (Close-Based Invalidation):** Render every Fib level as a shaded **zone**. A wick poking through a zone does **not** invalidate it—invalidation triggers only on a **candle close** beyond the zone boundary.

### 1.2 Exact Retracement & Extension Ranges
* **Wave 2 Retracement (anchored W1 Low $\rightarrow$ W1 High):**
  * Wide Zone: `0.50 – 0.786` | **Sweet Spot:** `0.618 – 0.786` *(~90% of high-probability W2 buys sit here)*.
  * Deep Warning (`0.886`): Still valid, but flag as **"Low Conviction / Weak Impulse."**
  * Invalidation: Close below `1.0` (start of Wave 1).
* **Wave 3 Extension (3-point from W1 Start $\rightarrow$ W1 High $\rightarrow$ W2 Low):**
  * Moderate stall: `1.272` | **Primary Target:** `1.618` | Extended: `2.0 – 2.618` *(if reached, add note: "Verify wave degree")*.
* **Wave 4 Retracement (anchored W2 Low $\rightarrow$ W3 High):**
  * Wide Zone: `0.236 – 0.50` | **Sweet Spot:** `0.382 – 0.50`
  * Invalidation: Overlap with Wave 1 High (unless `Allow Diagonal Overlap` toggle is enabled).
* **Wave 5 Dual-Method Target Confluence:**
  * **Method A (from W2 low):** Anchor `W1 Start` $\rightarrow$ `W1 Top` $\rightarrow$ `W2 Low` $\rightarrow$ target `2.618`.
  * **Method B (from W4 low):** Anchor `W1 Start` $\rightarrow$ `W3 Top` $\rightarrow$ `W4 Low` $\rightarrow$ target `0.618 – 1.0` (extended: `1.414`).
  * **Confluence Zone:** Highlight the overlap area when Method A and Method B land near each other.

### 1.3 Support Hierarchy, MA Flips & Confluence Scoring
Flag a price zone as **"High-Probability Confluence"** only when **at least 2 independent reasons** stack within the same price band:
1. **Fibonacci Stacking:** Two separate Fib calculations aligning (e.g., `0.618` retracement of one move landing on the `1.0` or `1.618` extension of another).
2. **Moving Average Hierarchy (`50` & `200` across Daily, Weekly, Monthly):**
   * Track `50 DMA`, `200 DMA`, `50 WMA`, `200 WMA`, `50 MMA`, and `200 MMA`.
   * **Weighting Rule:** Longer-period MAs carry significantly higher weight (`200 WMA` $\gg$ `200 DMA` $\gg$ `50 DMA`).
   * **Resistance-to-Support Flip:** Detect when price breaks above a major MA on rising volume, pulls back for a **low-volume retest**, and bounces on returning volume.
   * **MA Failure Rule:** A decisive close back below the MA on increased selling volume invalidates the support.
3. **Structural Support & Touch Count:** Prior swing highs/lows, trendlines, or respected channel bases. Track **touch count**—the more times a level has been tested and held, the higher its strength score.
4. **Higher-Timeframe Precedence:** When `Daily` and `Weekly` levels conflict, prioritize the `Weekly` level.

### 1.4 Correction Classifier (A–B–C & Alternation)
Automatically classify active corrections based on Wave A and Wave B structure:
* **Zigzag (5–3–5) — Most common in Wave 2:**
  * Wave B retraces `0.50 – 0.786` of Wave A (never exceeds start of A).
  * Wave C target: `1.0` extension of Wave A (extended: `1.618`).
* **Flat (3–3–5) — Most common in Wave 4:**
  * *Regular Flat:* Wave B nears `100%` of A without breaking it; C ends near A low.
  * *Expanded Flat:* Wave B breaks `105% – 138%` past start of A; C breaks well below A low (target `1.618`).
  * *Running Flat:* Wave B breaks past start of A; C stops short of A low *(flag as "Rare — verify count")*.
* **Triangle (3–3–3–3–3) — Wave 4 or Wave B only:**
  * 5 contracting waves (`A–E`).
  * **Thrust Target:** Measure widest distance (`A` to `B`) and project from breakout point.
* **Complex Correction (`W–X–Y`):** If an A–B–C completes, bounces, and rolls over to new lows, trigger a UI alert: *"Possible W–X–Y Complex Correction — avoid forcing a new Wave 1."*
* **Alternation Guideline:** If Wave 2 was sharp/deep (Zigzag), automatically set Wave 4 expectation to shallow/sideways (Flat/Triangle), and vice versa.

### 1.5 Automated Signal Triggers & Scorecards
Add three automated detectors to `pkg1_elliott_wave.py`:

**A. Entry Reaction Scorecard (Active when price is inside a W2, W4, or Wave C Confluence Zone):**
1. **Bullish Candle:** Hammer (long lower wick) or Bullish Engulfing daily/weekly close at the zone.
2. **Volume Signature:** Either (a) selling volume dried up into the zone and expanded on the bounce, OR (b) a **capitulation spike (selling climax)** occurred at the low followed by a bounce.
3. **RSI Divergence (Not Oversold Alone):** Price makes a lower low while RSI(14) (ideally near/below `30`) makes a higher low.
   * *Bonus Weight:* **Multi-Timeframe (MTF) Divergence** (showing on both Daily & Weekly).
   * *Invalidation:* If price breaks to a new low AND RSI breaks its prior low with it, clear the divergence flag immediately.
4. **Momentum / Short-Term MA Reclaim:** Close back above `9 EMA` and `21 EMA`, and/or a **MACD bullish cross** at the level.
5. **Major MA Reclaim / Break & Retest:** Reclaim of `50 DMA` / `200 DMA` / `200 WMA`, or a low-volume retest that holds.

**B. "A+ High-Conviction Setup" Detector:**
Highlight a ticker with a special **`A+ Setup`** badge in the Confluence Matrix when all 4 align simultaneously:
1. 3-wave pullback from Wave 1 on falling volume.
2. Price sitting at `0.618–0.786` Fib **and** a major MA (`200 WMA` or `200 DMA`) confluence.
3. RSI oversold ($\le 35$) with bullish divergence (bonus if multi-timeframe).
4. Bounce candle on rising volume + reclaim of `9 / 21 EMA`.

**C. Wave 5 Exhaustion Scorecard (Active when price is in Wave 5):**
1. **Bearish RSI Divergence:** Price makes a higher high above Wave 3, but Daily/Weekly RSI makes a lower high.
2. **Volume Divergence:** Price rising on lower volume than Wave 3 (or extreme buying-climax spike).
3. **Fib Target Reached:** Price enters Method A (`2.618`) / Method B (`0.618–1.0`) confluence zone.
4. **Heavy-Volume Rejection:** Long upper wick, bearish engulfing, or large red day on a volume spike.
5. **Ending Diagonal (Rising Wedge):** Converging upward trendlines with overlapping swings, or break below lower wedge line.
* **Rule:** If **$\ge 3$ of 5** tick, automatically switch the Wave 5 badge to Amber/Red: **"Wave 5 Exhaustion — Avoid Chasing."**

---

## Part 2: Context-Aware Commentary & Checklists (Signal Inspector UI)

The right-hand **Signal Inspector** should display the exact playbook commentary matching the stock's current wave phase:

### When in a Pullback Zone (Wave 2, Wave 4, or Wave C)
> **Core Reminder:** *"The level tells you where to look. The reaction tells you whether to act. Do not buy the level blind, and never buy purely because RSI is under 30."*
* **Action Plan:**
  * **Starter:** Small entry only after $\ge 2$ Reaction signs appear (or on a high-confluence MA breakout).
  * **Add Heavily:** On the **low-volume retest** that bounces with returning volume, or upon reclaiming the `50 / 200 DMA`.
  * **Stop Placement:** Place stop below the **confluence cluster** (Wave 2 low / Wave 1 start + MA/support), never just below a single thin line.
* **Failed-Level Protocol (If daily candle closes decisively below zone/MA on heavy volume with no divergence):**
  * Cut the starter and walk away. Do **not** average down. Old support is now resistance; watch the next zone down (e.g., `0.886`).

### When in Wave B (Bounce After Wave A)
> **Trap Warning:** *"Never underestimate Wave B — it can look like a new uptrend while Wave C is still ahead."*
* **Action Plan:** Treat strictly as a short-term counter-trend trade targeting `0.50 – 0.786` of Wave A. Do not chase above the start of Wave A (Expanded Flat trap).

### When in Wave 5 (or Breaking Out of a Wave 4 Triangle)
> **Late-Stage Warning:** *"Most people buy Wave 5. Once Wave 5 ends, the entire 1–5 impulse gets corrected—not just Wave 5."*
* **Action Plan:** Tighten stops or scale out into the Fib target zone (`0.618–1.0` from W4 / `2.618` from W2). Out of a Wave 4 triangle, take profit at the `A–B` thrust target. Avoid buying the first bounce after a Wave 5 top (usually Wave B).

### 4-Category Pre-Buy Checklist (Displayed in Signal Inspector on Entry Setups)
* **Structure:**
  * [ ] In Wave 2 or Wave 4? Pulled back in 3 waves?
  * [ ] Respecting key Fib zone (`0.618–0.786` for W2; `0.382–0.50` for W4)?
  * [ ] Retracement meeting an extension (Fib + Fib confluence)?
* **Momentum:**
  * [ ] RSI oversold ($\le 30$) AND showing bullish divergence?
  * [ ] Divergence confirmed on multiple timeframes (Daily + Weekly)?
  * [ ] MACD bullish cross at the level?
* **Levels:**
  * [ ] At a major MA (`50/200` Daily, Weekly, or Monthly — longer = stronger)?
  * [ ] At prior structural support (more prior touches = stronger), trendline, or channel base?
* **Volume & Discipline:**
  * [ ] Capitulation spike OR volume dry-up into support, followed by volume returning on bounce?
  * [ ] Starter, Add level, and Invalidation Stop defined *before* entry (sized off full distance to stop)?