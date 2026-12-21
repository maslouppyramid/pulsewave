# Workbench indicators · 2B

Select **Indicators**, search by name, abbreviation or category, then click a result to add an instance. Edit its inputs and click **Apply**. Use the eye to hide or show it and the bin to remove it. Clicking a study in the chart readout also hides it. Drag the divider between panes to resize them. **Clean** hides Package overlays and keeps independent studies.

Settings apply across symbols and timeframes in the same browser storage context. A downloaded preview and GitHub Pages have separate storage. The library reads older custom settings once and stores changes under `pulsewave.studies.v2`. Existing RSI instances retain their original initialization. Select Wilder in their settings to match the new default.

## Calculation boundaries

- Calculations use published daily or weekly candles. Each new timeframe starts its own warm-up. A short history may not support every component. An unavailable study displays a reason. Its inputs remain saved.
- EMA starts at the first close. MACD uses the fast and slow EMAs and a signal EMA. SMA and Bollinger Bands use full windows with population standard deviation. Values may differ from a chart with a longer prehistory.
- New RSI, ATR, directional movement and ADX use Wilder smoothing seeded by the initial mean. The legacy RSI starts at the first price change. A flat RSI or stochastic window returns 50. Supertrend starts in the down state.
- Ichimoku shows conversion, base and the two leading spans displaced forward by the specified number of bars. Only dates in the available series are drawn. It omits the lagging line.
- Anchored VWAP approximates traded prices with the average of each bar's high, low and close weighted by that bar's volume. The anchor uses the first bar dated on or after the selected date. Weekly bars include the entire week. An anchor before the available window needs a new date.
- OBV starts at zero. Relative strength uses the normalized SPY comparison from Package 6 matched by date. Neither study fetches extra history.
- Visual changes do not change Package settings, trades or performance statistics. The offline export is a fixed snapshot.

## Verification

From `frontend`, run `node --test tests/*.test.mjs` with Node 24 and `npm run build`. To generate a self-contained preview outside the repository, use `PULSEWAVE_OFFLINE_HTML=/tmp/PulseWave-2B.html npm run build`. Check the short-history and full-history cases, resize panes, switch Packages, toggle the original macro tools, change symbols and reload.
