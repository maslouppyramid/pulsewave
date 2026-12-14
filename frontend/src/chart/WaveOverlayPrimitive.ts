import type {
  ISeriesPrimitive,
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  SeriesAttachedParameter,
  Time,
} from 'lightweight-charts';
import type { BacktestSignal, DegreeMode, WaveCycleItem } from '../types';

export interface WaveOverlayOptions {
  cycles: WaveCycleItem[];
  degreeMode: DegreeMode;
  showPastCycles: boolean;
  isolatedCycleId: number | null;
  showBacktestSignals: boolean;
  backtestSignals: BacktestSignal[];
  selectedTrade: BacktestSignal | null;
}

interface BoxRect {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

function rectsOverlap(a: BoxRect, b: BoxRect): boolean {
  return !(a.x2 < b.x1 || a.x1 > b.x2 || a.y2 < b.y1 || a.y1 > b.y2);
}

function resolveTimeX(
  timeStr: string,
  timeToCoord: (t: string) => number | null,
  candleTimes: string[],
): number | null {
  const direct = timeToCoord(timeStr);
  if (direct !== null) return direct;
  // Fallback: snap to nearest candle date >= timeStr (handles holiday/weekend alignment)
  for (const ct of candleTimes) {
    if (ct >= timeStr) {
      return timeToCoord(ct);
    }
  }
  return candleTimes.length > 0 ? timeToCoord(candleTimes[candleTimes.length - 1]) : null;
}

/**
 * Bottom canvas layer: discrete per-cycle shading, START/END vertical boundary dividers,
 * and slim top-of-chart Cycle Banners so every structure's origin & completion are unambiguous.
 */
class CycleBackgroundRenderer implements IPrimitivePaneRenderer {
  private readonly opts: WaveOverlayOptions;
  private readonly timeToCoord: (t: string) => number | null;
  private readonly candleTimes: string[];

  constructor(
    opts: WaveOverlayOptions,
    timeToCoord: (t: string) => number | null,
    candleTimes: string[],
  ) {
    this.opts = opts;
    this.timeToCoord = timeToCoord;
    this.candleTimes = candleTimes;
  }

  draw(target: Parameters<IPrimitivePaneRenderer['draw']>[0]) {
    target.useBitmapCoordinateSpace((scope) => {
      const ctx = scope.context;
      const width = scope.bitmapSize.width;
      const height = scope.bitmapSize.height;
      const hRatio = scope.horizontalPixelRatio;
      const vRatio = scope.verticalPixelRatio;

      const { cycles, showPastCycles, isolatedCycleId } = this.opts;

      for (let idx = 0; idx < cycles.length; idx++) {
        const cyc = cycles[idx];
        const isActive = cyc.status === 'active';
        if (!isActive && !showPastCycles && isolatedCycleId !== cyc.cycle_id) continue;

        const dimmed = isolatedCycleId !== null && isolatedCycleId !== cyc.cycle_id;
        const sxRaw = resolveTimeX(cyc.start_date, this.timeToCoord, this.candleTimes);
        const exRaw = isActive
          ? width / hRatio
          : resolveTimeX(cyc.end_date, this.timeToCoord, this.candleTimes);
        if (sxRaw === null || exRaw === null) continue;

        const x1 = Math.max(0, Math.min(width, sxRaw * hRatio));
        const x2 = Math.max(x1, Math.min(width, exRaw * hRatio));
        const spanW = x2 - x1;
        if (spanW < 4 * hRatio) continue;

        ctx.save();
        // Subtle per-cycle tint
        if (!dimmed) {
          if (isActive || isolatedCycleId === cyc.cycle_id) {
            ctx.fillStyle = 'rgba(16, 185, 129, 0.032)';
          } else if (cyc.kind.includes('correction') || cyc.kind === 'complex_wxy') {
            ctx.fillStyle = 'rgba(245, 158, 11, 0.022)';
          } else if (cyc.status === 'invalidated') {
            ctx.fillStyle = 'rgba(239, 68, 68, 0.022)';
          } else {
            ctx.fillStyle = idx % 2 === 0 ? 'rgba(56, 189, 248, 0.022)' : 'rgba(148, 163, 184, 0.018)';
          }
          ctx.fillRect(x1, 0, spanW, height);
        }

        // Vertical dashed START boundary line
        ctx.strokeStyle = isActive || isolatedCycleId === cyc.cycle_id
          ? 'rgba(16, 185, 129, 0.42)'
          : dimmed
            ? 'rgba(100, 116, 139, 0.12)'
            : 'rgba(148, 163, 184, 0.24)';
        ctx.lineWidth = Math.max(1, hRatio);
        ctx.setLineDash([4 * vRatio, 4 * vRatio]);
        ctx.beginPath();
        ctx.moveTo(Math.round(x1) + 0.5, 0);
        ctx.lineTo(Math.round(x1) + 0.5, height);
        ctx.stroke();

        // Top-of-pane Cycle Banner pill (with compact fallback so narrow ACTIVE / C1 spans always label cleanly)
        const fullBanner = cyc.banner_label || `C${cyc.cycle_id}`;
        const shortBanner = isActive ? 'ACTIVE' : `C${cyc.cycle_id}`;
        ctx.setLineDash([]);
        ctx.font = `600 ${Math.round(9 * vRatio)}px "JetBrains Mono", monospace`;
        const fullTw = ctx.measureText(fullBanner).width;
        const shortTw = ctx.measureText(shortBanner).width;
        const useFull = spanW >= fullTw + 18 * hRatio;
        const banner = useFull ? fullBanner : shortBanner;
        const tw = useFull ? fullTw : shortTw;
        const pillW = tw + 12 * hRatio;
        const pillH = 15 * vRatio;
        if (spanW >= pillW + 4 * hRatio || isActive) {
          const rawPillX = x1 + 5 * hRatio;
          const pillX = Math.max(4 * hRatio, Math.min(width - pillW - 4 * hRatio, rawPillX));
          const pillY = 6 * vRatio;
          ctx.globalAlpha = dimmed ? 0.28 : 0.95;
          ctx.fillStyle = isActive
            ? 'rgba(16, 185, 129, 0.16)'
            : isolatedCycleId === cyc.cycle_id
              ? 'rgba(56, 189, 248, 0.20)'
              : 'rgba(21, 24, 33, 0.88)';
          ctx.strokeStyle = isActive
            ? 'rgba(16, 185, 129, 0.5)'
            : isolatedCycleId === cyc.cycle_id
              ? 'rgba(56, 189, 248, 0.6)'
              : 'rgba(71, 85, 105, 0.45)';
          ctx.lineWidth = Math.max(1, hRatio);
          ctx.beginPath();
          ctx.roundRect(pillX, pillY, pillW, pillH, 3 * hRatio);
          ctx.fill();
          ctx.stroke();

          ctx.fillStyle = isActive
            ? '#6ee7b7'
            : isolatedCycleId === cyc.cycle_id
              ? '#7dd3fc'
              : '#94a3b8';
          ctx.textAlign = 'left';
          ctx.textBaseline = 'middle';
          ctx.fillText(banner, pillX + 6 * hRatio, pillY + pillH / 2);
        }
        ctx.restore();
      }
    });
  }
}

/**
 * Top canvas layer: Two-degree Macro (boxed pills, bold spine, ○/◆/✕ Start/End anchors)
 * + Nested Subwaves (thin colored lines, smaller unboxed labels with collision avoidance)
 * + Optional Backtest Signal Markers & Click-to-Audit Trade Bracket.
 */
class WaveForegroundRenderer implements IPrimitivePaneRenderer {
  private readonly opts: WaveOverlayOptions;
  private readonly priceToCoord: (p: number) => number | null;
  private readonly timeToCoord: (t: string) => number | null;
  private readonly candleTimes: string[];

  constructor(
    opts: WaveOverlayOptions,
    priceToCoord: (p: number) => number | null,
    timeToCoord: (t: string) => number | null,
    candleTimes: string[],
  ) {
    this.opts = opts;
    this.priceToCoord = priceToCoord;
    this.timeToCoord = timeToCoord;
    this.candleTimes = candleTimes;
  }

  draw(target: Parameters<IPrimitivePaneRenderer['draw']>[0]) {
    target.useBitmapCoordinateSpace((scope) => {
      const ctx = scope.context;
      const width = scope.bitmapSize.width;
      const height = scope.bitmapSize.height;
      const hRatio = scope.horizontalPixelRatio;
      const vRatio = scope.verticalPixelRatio;

      const {
        cycles,
        degreeMode,
        showPastCycles,
        isolatedCycleId,
        showBacktestSignals,
        backtestSignals,
        selectedTrade,
      } = this.opts;

      const occupiedRects: BoxRect[] = [];

      // ------------------------------------------------------------------
      // 1. Draw Nested Subwaves FIRST (underneath Macro spines & pills)
      // ------------------------------------------------------------------
      for (const cyc of cycles) {
        const isActive = cyc.status === 'active';
        const isIsolated = isolatedCycleId === cyc.cycle_id;
        if (!isActive && !showPastCycles && !isIsolated) continue;

        const showSubs =
          degreeMode === 'all_sub' ||
          (degreeMode === 'active_sub' && (isActive || isIsolated));
        if (!showSubs || !cyc.subwaves || cyc.subwaves.length === 0) continue;

        const dimmed = isolatedCycleId !== null && !isIsolated;

        for (const leg of cyc.subwaves) {
          const coords: Array<{ x: number; y: number; kind: 'low' | 'high'; label: string; isVertex: boolean }> = [];
          for (const sp of leg.points) {
            const x = resolveTimeX(sp.time, this.timeToCoord, this.candleTimes);
            const y = this.priceToCoord(sp.price);
            if (x === null || y === null) continue;
            coords.push({
              x: x * hRatio,
              y: y * vRatio,
              kind: sp.kind,
              label: sp.label,
              isVertex: Boolean(sp.is_vertex),
            });
          }
          if (coords.length < 2) continue;

          ctx.save();
          ctx.globalAlpha = dimmed ? 0.16 : isActive || isIsolated ? 0.85 : 0.45;
          ctx.strokeStyle = leg.is_motive ? '#38bdf8' : '#f59e0b';
          ctx.lineWidth = Math.max(1.1, 1.2 * hRatio);
          ctx.setLineDash(isActive || isIsolated ? [3 * hRatio, 2 * hRatio] : [2 * hRatio, 3 * hRatio]);
          ctx.beginPath();
          ctx.moveTo(coords[0].x, coords[0].y);
          for (let k = 1; k < coords.length; k++) {
            ctx.lineTo(coords[k].x, coords[k].y);
          }
          ctx.stroke();

          // Small unboxed subwave labels on interior pivots only
          ctx.setLineDash([]);
          ctx.font = `600 ${Math.round(9.5 * vRatio)}px "JetBrains Mono", monospace`;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          for (const pt of coords) {
            if (pt.isVertex || !pt.label) continue;
            const offset = (pt.kind === 'high' ? -11 : 11) * vRatio;
            const ly = Math.max(26 * vRatio, Math.min(height - 14 * vRatio, pt.y + offset));
            const box: BoxRect = {
              x1: pt.x - 8 * hRatio,
              y1: ly - 7 * vRatio,
              x2: pt.x + 8 * hRatio,
              y2: ly + 7 * vRatio,
            };
            if (!occupiedRects.some((r) => rectsOverlap(r, box))) {
              ctx.fillStyle = 'rgba(15, 17, 23, 0.72)';
              ctx.beginPath();
              ctx.roundRect(box.x1, box.y1, box.x2 - box.x1, box.y2 - box.y1, 2 * hRatio);
              ctx.fill();
              ctx.fillStyle = leg.is_motive ? '#7dd3fc' : '#fcd34d';
              ctx.fillText(pt.label, pt.x, ly);
              occupiedRects.push(box);
            }
          }
          ctx.restore();
        }
      }

      // ------------------------------------------------------------------
      // 2. Draw Macro Wave Spines, Start/End Anchor Glyphs, and Boxed Pills
      // ------------------------------------------------------------------
      for (const cyc of cycles) {
        const isActive = cyc.status === 'active';
        const isIsolated = isolatedCycleId === cyc.cycle_id;
        if (!isActive && !showPastCycles && !isIsolated) continue;
        if (!cyc.macro_points || cyc.macro_points.length < 2) continue;

        const dimmed = isolatedCycleId !== null && !isIsolated;
        const pts: Array<{
          x: number;
          y: number;
          kind: 'low' | 'high';
          label: string;
          anchor?: string;
        }> = [];
        for (const mp of cyc.macro_points) {
          const x = resolveTimeX(mp.time, this.timeToCoord, this.candleTimes);
          const y = this.priceToCoord(mp.price);
          if (x === null || y === null) continue;
          pts.push({
            x: x * hRatio,
            y: y * vRatio,
            kind: mp.kind,
            label: mp.label,
            anchor: mp.anchor,
          });
        }
        if (pts.length < 2) continue;

        ctx.save();
        ctx.globalAlpha = dimmed ? 0.2 : 1.0;

        // Draw Macro polyline segments (solid for confirmed pivots, dashed for developing NOW tail)
        for (let k = 0; k < pts.length - 1; k++) {
          const a = pts[k];
          const b = pts[k + 1];
          const isDev = b.anchor === 'developing';
          ctx.beginPath();
          ctx.strokeStyle =
            isActive || isIsolated
              ? isDev
                ? 'rgba(248, 250, 252, 0.6)'
                : '#f8fafc'
              : cyc.status === 'invalidated'
                ? 'rgba(239, 68, 68, 0.55)'
                : 'rgba(148, 163, 184, 0.78)';
          ctx.lineWidth = (isActive || isIsolated ? 2.4 : 1.75) * hRatio;
          ctx.setLineDash(isDev ? [5 * hRatio, 4 * hRatio] : []);
          ctx.moveTo(a.x, a.y);
          ctx.lineTo(b.x, b.y);
          ctx.stroke();
        }
        ctx.setLineDash([]);

        // Draw Anchor Glyphs (○ START, ◆ END, ✕ INVALIDATED) + Boxed Macro Pill Labels
        for (const pt of pts) {
          if (pt.anchor === 'developing') continue;

          // Vertex anchor dot/glyph
          if (pt.anchor === 'start') {
            ctx.beginPath();
            ctx.arc(pt.x, pt.y, 4.5 * hRatio, 0, Math.PI * 2);
            ctx.fillStyle = '#0f1117';
            ctx.fill();
            ctx.lineWidth = 2 * hRatio;
            ctx.strokeStyle = isActive || isIsolated ? '#10b981' : '#94a3b8';
            ctx.stroke();
          } else if (pt.anchor === 'end') {
            const r = 4.5 * hRatio;
            ctx.beginPath();
            ctx.moveTo(pt.x, pt.y - r);
            ctx.lineTo(pt.x + r, pt.y);
            ctx.lineTo(pt.x, pt.y + r);
            ctx.lineTo(pt.x - r, pt.y);
            ctx.closePath();
            ctx.fillStyle = isActive || isIsolated ? '#38bdf8' : '#94a3b8';
            ctx.fill();
          } else if (pt.anchor === 'invalidated') {
            const r = 4 * hRatio;
            ctx.strokeStyle = '#ef4444';
            ctx.lineWidth = 2 * hRatio;
            ctx.beginPath();
            ctx.moveTo(pt.x - r, pt.y - r);
            ctx.lineTo(pt.x + r, pt.y + r);
            ctx.moveTo(pt.x + r, pt.y - r);
            ctx.lineTo(pt.x - r, pt.y + r);
            ctx.stroke();
          } else {
            ctx.beginPath();
            ctx.arc(pt.x, pt.y, 2.5 * hRatio, 0, Math.PI * 2);
            ctx.fillStyle = isActive || isIsolated ? '#f8fafc' : '#94a3b8';
            ctx.fill();
          }

          // Pill badge text
          const displayLabel =
            pt.anchor === 'start'
              ? isActive || isIsolated
                ? 'START 0'
                : `C${cyc.cycle_id}·0`
              : pt.label;
          const isCorr = displayLabel.startsWith('[');
          const isFail = displayLabel.includes('✕');

          ctx.font = `700 ${Math.round((isActive || isIsolated ? 10.5 : 9.5) * vRatio)}px "JetBrains Mono", monospace`;
          const tw = ctx.measureText(displayLabel).width;
          const pillW = tw + 10 * hRatio;
          const pillH = (isActive || isIsolated ? 17 : 15) * vRatio;
          const dir = pt.kind === 'high' ? -1 : 1;
          let cy = pt.y + dir * (16 * vRatio + pillH / 2);
          cy = Math.max(28 * vRatio + pillH / 2, Math.min(height - 14 * vRatio - pillH / 2, cy));

          let box: BoxRect = {
            x1: pt.x - pillW / 2,
            y1: cy - pillH / 2,
            x2: pt.x + pillW / 2,
            y2: cy + pillH / 2,
          };
          // Basic vertical nudge to prevent Macro pill overlap (never nudging above top banner strip)
          for (let tries = 0; tries < 3 && occupiedRects.some((r) => rectsOverlap(r, box)); tries++) {
            cy = Math.max(
              28 * vRatio + pillH / 2,
              Math.min(height - 14 * vRatio - pillH / 2, cy + dir * (pillH + 3 * vRatio)),
            );
            box = {
              x1: pt.x - pillW / 2,
              y1: cy - pillH / 2,
              x2: pt.x + pillW / 2,
              y2: cy + pillH / 2,
            };
          }

          const borderColor = isFail
            ? '#ef4444'
            : isActive || isIsolated
              ? pt.anchor === 'start'
                ? '#10b981'
                : isCorr
                  ? '#f59e0b'
                  : pt.kind === 'low'
                    ? '#10b981'
                    : '#38bdf8'
              : 'rgba(148, 163, 184, 0.55)';

          const textColor = isFail
            ? '#fca5a5'
            : isActive || isIsolated
              ? pt.anchor === 'start'
                ? '#6ee7b7'
                : isCorr
                  ? '#fcd34d'
                  : pt.kind === 'low'
                    ? '#6ee7b7'
                    : '#7dd3fc'
              : '#cbd5e1';

          ctx.fillStyle = 'rgba(15, 17, 23, 0.92)';
          ctx.strokeStyle = borderColor;
          ctx.lineWidth = (isActive || isIsolated ? 1.4 : 1.0) * hRatio;
          ctx.beginPath();
          ctx.roundRect(box.x1, box.y1, pillW, pillH, 4 * hRatio);
          ctx.fill();
          ctx.stroke();

          ctx.fillStyle = textColor;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(displayLabel, pt.x, cy);
          occupiedRects.push(box);
        }
        ctx.restore();
      }

      // ------------------------------------------------------------------
      // 3. Compact Walk-Forward Backtest Markers (Only when toggled ON)
      // ------------------------------------------------------------------
      if (showBacktestSignals && backtestSignals.length > 0) {
        for (const sig of backtestSignals) {
          if (selectedTrade && selectedTrade.id === sig.id) continue; // Drawn as full bracket below
          const xRaw = resolveTimeX(sig.entry_date, this.timeToCoord, this.candleTimes);
          const yRaw = this.priceToCoord(sig.entry_price);
          if (xRaw === null || yRaw === null) continue;
          const x = xRaw * hRatio;
          const y = yRaw * vRatio;
          if (x < 0 || x > width) continue;

          const isLong = sig.kind === 'long';
          const dropVal = Math.max(0, sig.mfe_pct ?? 0);
          const tag = isLong
            ? `${sig.won ? '▲' : '▼'} ${sig.return_pct >= 0 ? '+' : ''}${sig.return_pct.toFixed(0)}%`
            : dropVal > 0
              ? `⚠ -${dropVal.toFixed(0)}%`
              : `⚠ 0%`;

          ctx.save();
          ctx.font = `600 ${Math.round(9 * vRatio)}px "JetBrains Mono", monospace`;
          const tw = ctx.measureText(tag).width;
          const pw = tw + 8 * hRatio;
          const ph = 14 * vRatio;
          const dir = isLong ? 1 : -1;
          const cy = Math.max(24 * vRatio, Math.min(height - 14 * vRatio, y + dir * 22 * vRatio));
          const box: BoxRect = { x1: x - pw / 2, y1: cy - ph / 2, x2: x + pw / 2, y2: cy + ph / 2 };

          const color = isLong
            ? sig.won
              ? '#10b981'
              : '#ef4444'
            : sig.won
              ? '#f59e0b'
              : '#64748b';
          ctx.fillStyle = 'rgba(15, 17, 23, 0.88)';
          ctx.strokeStyle = color;
          ctx.lineWidth = Math.max(1, hRatio);
          ctx.beginPath();
          ctx.roundRect(box.x1, box.y1, pw, ph, 3 * hRatio);
          ctx.fill();
          ctx.stroke();
          ctx.fillStyle = color;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(tag, x, cy);
          ctx.restore();
        }
      }

      // ------------------------------------------------------------------
      // 4. Selected Backtest Trade Audit Bracket (Entry -> Exit + Stop/Target)
      // ------------------------------------------------------------------
      if (selectedTrade) {
        const sx = resolveTimeX(selectedTrade.entry_date, this.timeToCoord, this.candleTimes);
        const ex = resolveTimeX(selectedTrade.exit_date, this.timeToCoord, this.candleTimes);
        const ey = this.priceToCoord(selectedTrade.entry_price);
        const xy = this.priceToCoord(selectedTrade.exit_price);
        if (sx !== null && ex !== null && ey !== null && xy !== null) {
          const x1 = sx * hRatio;
          const x2 = Math.max(x1 + 12 * hRatio, ex * hRatio);
          const y1 = ey * vRatio;
          const y2 = xy * vRatio;
          const tradeColor = selectedTrade.kind === 'long'
            ? selectedTrade.won ? '#10b981' : '#ef4444'
            : '#f59e0b';

          ctx.save();
          // Optional Stop & Target horizontal bars over the exact trade duration
          if (selectedTrade.invalidation !== null) {
            const stopY = this.priceToCoord(selectedTrade.invalidation);
            if (stopY !== null) {
              const sy = stopY * vRatio;
              ctx.fillStyle = 'rgba(239, 68, 68, 0.10)';
              ctx.fillRect(x1, Math.min(y1, sy), x2 - x1, Math.abs(sy - y1));
              ctx.strokeStyle = '#ef4444';
              ctx.lineWidth = 1.4 * hRatio;
              ctx.setLineDash([4 * hRatio, 3 * hRatio]);
              ctx.beginPath();
              ctx.moveTo(x1, sy);
              ctx.lineTo(x2, sy);
              ctx.stroke();
            }
          }
          if (selectedTrade.target !== null) {
            const tgtY = this.priceToCoord(selectedTrade.target);
            if (tgtY !== null) {
              const ty = tgtY * vRatio;
              ctx.fillStyle = 'rgba(16, 185, 129, 0.10)';
              ctx.fillRect(x1, Math.min(y1, ty), x2 - x1, Math.abs(ty - y1));
              ctx.strokeStyle = '#10b981';
              ctx.lineWidth = 1.4 * hRatio;
              ctx.setLineDash([4 * hRatio, 3 * hRatio]);
              ctx.beginPath();
              ctx.moveTo(x1, ty);
              ctx.lineTo(x2, ty);
              ctx.stroke();
            }
          }

          // Entry -> Exit connector vector
          ctx.setLineDash([5 * hRatio, 3 * hRatio]);
          ctx.strokeStyle = tradeColor;
          ctx.lineWidth = 2.2 * hRatio;
          ctx.beginPath();
          ctx.moveTo(x1, y1);
          ctx.lineTo(x2, y2);
          ctx.stroke();

          // Entry & Exit anchor dots
          ctx.setLineDash([]);
          for (const [cx, cy, label] of [
            [x1, y1, `ENTRY $${selectedTrade.entry_price.toFixed(2)}`],
            [
              x2,
              y2,
              `EXIT $${selectedTrade.exit_price.toFixed(2)} (${
                selectedTrade.return_pct >= 0 ? '+' : ''
              }${selectedTrade.return_pct.toFixed(1)}%)`,
            ],
          ] as Array<[number, number, string]>) {
            ctx.beginPath();
            ctx.arc(cx, cy, 4.5 * hRatio, 0, Math.PI * 2);
            ctx.fillStyle = tradeColor;
            ctx.fill();
            ctx.strokeStyle = '#0f1117';
            ctx.lineWidth = 1.5 * hRatio;
            ctx.stroke();

            ctx.font = `700 ${Math.round(9.5 * vRatio)}px "JetBrains Mono", monospace`;
            const tw = ctx.measureText(label).width;
            const pw = tw + 10 * hRatio;
            const ph = 16 * vRatio;
            const px = Math.max(4 * hRatio, Math.min(width - pw - 4 * hRatio, cx - pw / 2));
            const py = Math.max(24 * vRatio, cy - ph - 8 * vRatio);
            ctx.fillStyle = tradeColor;
            ctx.beginPath();
            ctx.roundRect(px, py, pw, ph, 3 * hRatio);
            ctx.fill();
            ctx.fillStyle = '#0f1117';
            ctx.textAlign = 'left';
            ctx.textBaseline = 'middle';
            ctx.fillText(label, px + 5 * hRatio, py + ph / 2);
          }
          ctx.restore();
        }
      }
    });
  }
}

class CycleBackgroundView implements IPrimitivePaneView {
  private readonly source: WaveOverlayPrimitive;

  constructor(source: WaveOverlayPrimitive) {
    this.source = source;
  }

  zOrder(): 'bottom' {
    return 'bottom';
  }

  renderer(): IPrimitivePaneRenderer | null {
    const param = this.source.getAttached();
    if (!param) return null;
    const { chart } = param;
    return new CycleBackgroundRenderer(
      this.source.getOptions(),
      (t) => chart.timeScale().timeToCoordinate(t as Time),
      this.source.getCandleTimes(),
    );
  }
}

class WaveForegroundView implements IPrimitivePaneView {
  private readonly source: WaveOverlayPrimitive;

  constructor(source: WaveOverlayPrimitive) {
    this.source = source;
  }

  zOrder(): 'top' {
    return 'top';
  }

  renderer(): IPrimitivePaneRenderer | null {
    const param = this.source.getAttached();
    if (!param) return null;
    const { series, chart } = param;
    return new WaveForegroundRenderer(
      this.source.getOptions(),
      (p) => series.priceToCoordinate(p),
      (t) => chart.timeScale().timeToCoordinate(t as Time),
      this.source.getCandleTimes(),
    );
  }
}

export class WaveOverlayPrimitive implements ISeriesPrimitive<Time> {
  private options: WaveOverlayOptions;
  private candleTimes: string[];
  private attachedParam: SeriesAttachedParameter<Time> | null = null;
  private readonly views: IPrimitivePaneView[];

  constructor(options: WaveOverlayOptions, candleTimes: string[]) {
    this.options = options;
    this.candleTimes = candleTimes;
    this.views = [new CycleBackgroundView(this), new WaveForegroundView(this)];
  }

  attached(param: SeriesAttachedParameter<Time>) {
    this.attachedParam = param;
  }

  detached() {
    this.attachedParam = null;
  }

  getAttached() {
    return this.attachedParam;
  }

  getOptions() {
    return this.options;
  }

  getCandleTimes() {
    return this.candleTimes;
  }

  update(options: WaveOverlayOptions, candleTimes: string[]) {
    this.options = options;
    this.candleTimes = candleTimes;
    this.attachedParam?.requestUpdate();
  }

  paneViews() {
    return this.views;
  }
}
