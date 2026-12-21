# Chart Workbench · 2E

## Indicator styles

Under **Indicators**, expand an instance on the right. Set the line type (solid, dashed or dotted), width (0.5, 1, 1.5, 2, 3 or 4 CSS pixels) and opacity (0–100% in 5% steps). **Apply** saves the instance. **Done** applies the open settings and closes the library. New lines default to 1 px. Older saved settings retain their widths. Histogram bars have opacity and color controls, with no line style. Opacity multiplies the existing transparency of volume, MACD bars and cloud fills. Use the eye to remove a study from the scale and legend.

## Drawing on price

Choose a tool from the left rail. Hover for its name. Click the points in order or drag the first segment. The magnet snaps to the nearest candle open, high, low or close. Escape cancels the current action. The pointer tool restores pan and zoom. Drawing tools are inactive while choosing a Gann anchor.

| Tool | How to place it |
| --- | --- |
| Trend line or ray | Start and end. The ray continues beyond the second point. |
| Horizontal or vertical line | Click once at the desired level or session. |
| Parallel channel | Start and end of one edge, then the start of the opposite edge. |
| Rectangle | Opposite corners. |
| Fibonacci retracement | Swing start and end. The end is the zero level. |
| Fibonacci extension | Swing start, swing end and the origin for projecting the move. |
| Measure | Two candles. The label shows price change, percentage change and bar intervals. |
| Text note | Click an anchor and enter the note. |
| Long or short position | Entry, stop, then target. The target date sets the box width. R is absolute reward divided by absolute risk. These are visual estimates without fees, fills or order placement. |

Click a drawing to select it. Drag its body to move it or a circular handle to adjust a point. Use the selected drawing's controls to recolor, hide, lock, edit text or delete. The list recovers hidden objects. Undo and redo support up to 50 edits in the current chart session, including Cmd/Ctrl+Z and Cmd/Ctrl+Shift+Z.

Drawings are saved by symbol **and timeframe** in browser local storage. They are shared between Packages and Clean mode. They are not synchronized across devices, separate downloads or sites. Anchors store a calendar date and price. If an anchor rolls outside the available history, the drawing remains in the list but will not render. Package results and research data are unchanged.


## Drawing styles and projections

Click the stroke sample in the floating toolbar before placing a drawing or after selecting one. Changes preview on the chart. **Apply style** saves the settings as the default for that tool in this browser. Undo restores the edited object in one step. **Cancel** discards the preview.

- Choose a swatch or custom color. Lines support solid, dashed and dotted strokes, five widths from 0.5 to 3 px and opacity from 5% to 100%. Use Hide to remove a drawing temporarily.
- Shaded drawings have a separate fill slider. Overall opacity also affects the fill. Long and short positions keep green targets and red stops. Their entry line uses the chosen color.
- Labels can be hidden or resized. Text notes have adjustable size.
- Trend lines, parallel channels and Fibonacci retracements have left, right and both-side extension options. Right extension continues to the chart edge while preserving both anchors.

The divider marks the end of real prices. Place or drag anchors to the right of it. Reset with **0** to restore space after the latest bar. The chart supplies 504 future daily slots or 104 weekly slots. Daily slots use weekdays and omit scheduled NYSE closures through 2040. Weekly positions use Friday labels, including holiday weeks. These dates are visual guides and may differ from actual sessions, especially for non-US CSV data. Only the time axis and drawing tools receive these slots. The magnet snaps to real candles only.

## Watchlists

Use **+** next to the list name to create a list. The folder button creates a group. The three-dot menus manage lists, groups and symbols. The first launch picks up existing saved groups. The matrix uses the selected list. Portfolio and custom lists calculate the summary from displayed symbols with backtests. The default watchlist retains the published aggregates.

- Search by symbol to open a chart. Use the plus on the result to add it to the selected group.
- In **Custom order**, drag symbols before another symbol or onto a group header to append them. Drag a group header onto another to reorder categories. Sorting by day change or name applies within each group. Up and down arrows follow the displayed order.
- Favorites are shared across lists. The Portfolio shortcut and the list selectors in Workbench and Matrix open one permanent list. **All** returns to the previous ordinary list in the Workbench.
- In Portfolio, choose **Add tickers**, choose the destination group, then use **+** beside each symbol. **Done** returns to the list. An empty group also offers the current chart symbol. Use **×** to remove just the Portfolio membership. Use the row menu to move a ticker or add one from another list. Portfolio holds up to 50 distinct symbols across all groups.
- Use **Manage list → Export portfolio.json** for a portable copy. **Import portfolio JSON** adds missing tickers without moving existing ones and refuses an import that would exceed the limit. The upgrade reads older shortlist entries when accessible in the same browser storage.
- Portfolio is a private browser list for daily attention. It does not trigger a refresh, scheduled analysis or orders. See [Market and industry context](MARKET_CONTEXT_PILOT.md) for the proposed first analysis.
- Export JSON from the list menu to save the active groups and symbols. Browser storage also holds your other lists, flags, favorites and portfolio. Keep the same browser and file location to reuse them. Browser behavior for local HTML files can vary.

## Historical data for the private preview

The original 74 charts retain their full published payloads. An optional supplement adds up to 1,300 adjusted daily bars per additional archived symbol. Search loads the individual series on demand. These charts show their own last trade date and have no Package calculations. Relative strength against SPY and precomputed macro geometry need a published payload.

For a symbol without saved data, type its exact symbol in search and choose **Import daily CSV**. Use a plain comma-separated header with Date, Open, High, Low, Close, Volume and one row per date (YYYY-MM-DD). Supply at least two rows. Imports are stored in the current browser within its storage limit. Weekly candles combine daily rows, including a partial final week. Keep your CSV originals.

Run these commands from `frontend` to build the optional private copy. Use paths outside the repository. The regular build omits the private supplement, including from all files in `dist`.

```sh
python3 scripts/private-history.py /private/PULSEWAVE_HISTORICAL_RAW.zip /private/history.json
PULSEWAVE_PRIVATE_HISTORY=/private/history.json PULSEWAVE_OFFLINE_HTML=/private/PulseWave.html npm run build
node --experimental-strip-types --test tests/*.mjs
```
