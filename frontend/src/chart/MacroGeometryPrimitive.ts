import type {
  ISeriesPrimitive,
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  Logical,
  SeriesAttachedParameter,
  Time,
} from 'lightweight-charts';
import type { GeometryFan, GeometryPoint, GeometryRay, MacroGeometryOverlay } from '../types';

export interface MacroGeometryPrimitiveOptions {
  geometry: MacroGeometryOverlay | null;
  showMacroFibs: boolean;
  showGannFan: boolean;
  showGannSquare: boolean;
}

interface CoordPt {
  x: number;
  y: number;
}

function resolveTimeX(
  timeStr: string,
  timeToCoord: (t: string) => number | null,
  candleTimes: string[],
): number | null {
  const direct = timeToCoord(timeStr);
  if (direct !== null) return direct;
  for (const ct of candleTimes) {
    if (ct >= timeStr) {
      return timeToCoord(ct);
    }
  }
  return candleTimes.length > 0 ? timeToCoord(candleTimes[candleTimes.length - 1]) : null;
}

function formatPrice(p: number): string {
  if (p >= 100) return `$${p.toFixed(1)}`;
  if (p >= 10) return `$${p.toFixed(2)}`;
  return `$${p.toFixed(3)}`;
}

class MacroGeometryRenderer implements IPrimitivePaneRenderer {
  private readonly opts: MacroGeometryPrimitiveOptions;
  private readonly priceToCoord: (price: number) => number | null;
  private readonly timeToCoord: (time: string) => number | null;
  private readonly logicalToCoord: (logical: number) => number | null;
  private readonly candleTimes: string[];

  constructor(
    opts: MacroGeometryPrimitiveOptions,
    priceToCoord: (price: number) => number | null,
    timeToCoord: (time: string) => number | null,
    logicalToCoord: (logical: number) => number | null,
    candleTimes: string[],
  ) {
    this.opts = opts;
    this.priceToCoord = priceToCoord;
    this.timeToCoord = timeToCoord;
    this.logicalToCoord = logicalToCoord;
    this.candleTimes = candleTimes;
  }

  private mapPoints(
    pts: GeometryPoint[],
    hRatio: number,
    vRatio: number,
  ): CoordPt[] {
    const out: CoordPt[] = [];
    for (const pt of pts) {
      const x = resolveTimeX(pt.time, this.timeToCoord, this.candleTimes);
      const y = this.priceToCoord(pt.price);
      if (x === null || y === null) continue;
      out.push({ x: x * hRatio, y: y * vRatio });
    }
    return out;
  }

  private extendRight(
    coords: CoordPt[],
    projectedPrice: number,
    width: number,
    hRatio: number,
    vRatio: number,
  ): CoordPt[] {
    if (coords.length < 2) return coords;
    const last = coords[coords.length - 1];
    const projY = this.priceToCoord(projectedPrice);
    if (projY === null) return coords;
    // Project ~6 bars past last visible candle (clamped cleanly inside right viewport edge)
    const extX = Math.min(width - 4 * hRatio, last.x + 36 * hRatio);
    if (extX <= last.x + 4 * hRatio) return coords;
    return [...coords, { x: extX, y: projY * vRatio }];
  }

  draw(target: Parameters<IPrimitivePaneRenderer['draw']>[0]) {
    const { geometry, showMacroFibs, showGannFan, showGannSquare } = this.opts;
    if (!geometry || !geometry.available || (!showMacroFibs && !showGannFan && !showGannSquare)) return;

    target.useBitmapCoordinateSpace((scope) => {
      const ctx = scope.context;
      const width = scope.bitmapSize.width;
      const height = scope.bitmapSize.height;
      const hRatio = scope.horizontalPixelRatio;
      const vRatio = scope.verticalPixelRatio;

      ctx.save();
      ctx.beginPath();
      ctx.rect(0, 0, width, height);
      ctx.clip();

      const usedRightLabelYs: number[] = [];
      const usedLeftLabelYs: number[] = [];
      const minLabelGap = 15 * vRatio;

      const tryReserveY = (list: number[], rawY: number): number | null => {
        if (rawY < 16 * vRatio || rawY > height - 22 * vRatio) return null;
        let y = rawY;
        for (const existing of list) {
          if (Math.abs(y - existing) < minLabelGap) {
            return null;
          }
        }
        list.push(y);
        return y;
      };

      const drawPillLabel = (
        text: string,
        x: number,
        y: number,
        color: string,
        align: 'left' | 'right',
      ) => {
        ctx.save();
        ctx.font = `${Math.round(9 * vRatio)}px "JetBrains Mono", monospace`;
        const tw = ctx.measureText(text).width;
        const padX = 4 * hRatio;
        const padY = 2 * vRatio;
        const boxH = 11 * vRatio + padY * 2;
        const boxW = tw + padX * 2;
        const bx = align === 'right' ? Math.max(4 * hRatio, x - boxW) : Math.min(width - boxW - 4 * hRatio, x);
        const by = y - boxH / 2;

        ctx.fillStyle = 'rgba(15, 17, 23, 0.84)';
        ctx.fillRect(bx, by, boxW, boxH);
        ctx.strokeStyle = color;
        ctx.lineWidth = Math.max(0.75, 0.75 * hRatio);
        ctx.strokeRect(bx, by, boxW, boxH);

        ctx.fillStyle = color;
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.fillText(text, bx + padX, y + 0.5 * vRatio);
        ctx.restore();
      };

      const drawPolylineRay = (
        ray: GeometryRay,
        strokeColor: string,
        labelColor: string,
        lineWidthPx: number,
        dash: number[],
        prefixLabel?: string,
      ) => {
        const baseCoords = this.mapPoints(ray.points, hRatio, vRatio);
        if (baseCoords.length < 2) return;
        const coords = this.extendRight(baseCoords, ray.projected_price, width, hRatio, vRatio);

        ctx.save();
        ctx.strokeStyle = strokeColor;
        ctx.lineWidth = Math.max(1, lineWidthPx * vRatio);
        ctx.setLineDash(dash.map((d) => d * hRatio));
        ctx.beginPath();
        ctx.moveTo(coords[0].x, coords[0].y);
        for (let i = 1; i < coords.length; i++) {
          ctx.lineTo(coords[i].x, coords[i].y);
        }
        ctx.stroke();
        ctx.restore();

        // Find rightmost visible segment endpoint for crisp ratio pill
        let tip = coords[coords.length - 1];
        for (let i = coords.length - 1; i >= 0; i--) {
          if (coords[i].y >= 16 * vRatio && coords[i].y <= height - 22 * vRatio) {
            tip = coords[i];
            break;
          }
        }
        const labelY = tryReserveY(usedRightLabelYs, tip.y);
        if (labelY !== null) {
          const text = prefixLabel ? `${prefixLabel}${ray.label}` : ray.label;
          drawPillLabel(text, Math.min(width - 6 * hRatio, tip.x + 2 * hRatio), labelY, labelColor, 'right');
        }
      };

      const drawFan = (fan: GeometryFan, isGann: boolean) => {
        const isUp = fan.direction === 'up';
        const isSec = fan.secondary;

        // Draw subtle origin marker if anchor_a is visible on chart
        const ax = resolveTimeX(fan.anchor_a.time, this.timeToCoord, this.candleTimes);
        const ay = this.priceToCoord(fan.anchor_a.price);
        if (ax !== null && ay !== null) {
          const px = ax * hRatio;
          const py = ay * vRatio;
          if (px >= 0 && px <= width && py >= 0 && py <= height) {
            ctx.save();
            ctx.beginPath();
            ctx.arc(px, py, 3.5 * hRatio, 0, Math.PI * 2);
            ctx.fillStyle = isGann ? 'rgba(251, 191, 36, 0.85)' : 'rgba(167, 139, 250, 0.85)';
            ctx.fill();
            ctx.restore();
          }
        }

        for (const ray of fan.rays) {
          let strokeColor: string;
          let labelColor: string;
          let lw: number;
          let dash: number[];

          if (isGann) {
            if (isUp) {
              strokeColor = ray.emphasis
                ? 'rgba(251, 191, 36, 0.68)'
                : isSec
                  ? 'rgba(251, 191, 36, 0.28)'
                  : 'rgba(251, 191, 36, 0.38)';
              labelColor = ray.emphasis ? '#fcd34d' : 'rgba(251, 191, 36, 0.82)';
            } else {
              strokeColor = ray.emphasis
                ? 'rgba(251, 146, 60, 0.62)'
                : isSec
                  ? 'rgba(251, 146, 60, 0.28)'
                  : 'rgba(251, 146, 60, 0.38)';
              labelColor = ray.emphasis ? '#fdba74' : 'rgba(251, 146, 60, 0.82)';
            }
            lw = ray.emphasis ? 1.5 : 1.0;
            dash = ray.emphasis ? [] : [4, 4];
          } else {
            if (isUp) {
              strokeColor = ray.emphasis
                ? 'rgba(167, 139, 250, 0.56)'
                : isSec
                  ? 'rgba(167, 139, 250, 0.26)'
                  : 'rgba(167, 139, 250, 0.34)';
              labelColor = ray.emphasis ? '#c4b5fd' : 'rgba(167, 139, 250, 0.82)';
            } else {
              strokeColor = ray.emphasis
                ? 'rgba(244, 114, 182, 0.50)'
                : 'rgba(244, 114, 182, 0.30)';
              labelColor = ray.emphasis ? '#f9a8d4' : 'rgba(244, 114, 182, 0.80)';
            }
            lw = ray.emphasis ? 1.35 : 0.95;
            dash = ray.emphasis ? [6, 3] : [3, 4];
          }

          drawPolylineRay(ray, strokeColor, labelColor, lw, dash, isGann ? (isSec ? 'G↓ ' : 'G ') : undefined);
        }
      };

      // ================================================================
      // TOGGLE 1: MACRO FIBS (Horizontal Log-Fibs + Channel + Fib Fan)
      // ================================================================
      if (showMacroFibs && geometry.macro_fibs) {
        const { horizontal_levels, fib_fans, channel } = geometry.macro_fibs;

        // 1a. Symmetrical 3-Pivot Log Channel
        if (channel) {
          const uPts = this.extendRight(
            this.mapPoints(channel.upper.points, hRatio, vRatio),
            channel.upper.projected_price,
            width,
            hRatio,
            vRatio,
          );
          const lPts = this.extendRight(
            this.mapPoints(channel.lower.points, hRatio, vRatio),
            channel.lower.projected_price,
            width,
            hRatio,
            vRatio,
          );
          if (uPts.length >= 2 && lPts.length >= 2) {
            ctx.save();
            ctx.fillStyle = 'rgba(56, 189, 248, 0.035)';
            ctx.beginPath();
            ctx.moveTo(uPts[0].x, uPts[0].y);
            for (let i = 1; i < uPts.length; i++) ctx.lineTo(uPts[i].x, uPts[i].y);
            for (let i = lPts.length - 1; i >= 0; i--) ctx.lineTo(lPts[i].x, lPts[i].y);
            ctx.closePath();
            ctx.fill();
            ctx.restore();
          }
          drawPolylineRay(channel.upper, 'rgba(56, 189, 248, 0.38)', 'rgba(125, 211, 252, 0.82)', 1.15, []);
          drawPolylineRay(channel.median, 'rgba(56, 189, 248, 0.24)', 'rgba(125, 211, 252, 0.65)', 0.95, [4, 4]);
          drawPolylineRay(channel.lower, 'rgba(56, 189, 248, 0.38)', 'rgba(125, 211, 252, 0.82)', 1.15, []);
        }

        // 1b. Long-Term Horizontal Macro Log-Fibs
        for (const lvl of horizontal_levels) {
          const yRaw = this.priceToCoord(lvl.price);
          if (yRaw === null) continue;
          const py = Math.round(yRaw * vRatio) + 0.5;
          if (py < 12 * vRatio || py > height - 16 * vRatio) continue;

          let startX = 0;
          const sx = resolveTimeX(lvl.start_time, this.timeToCoord, this.candleTimes);
          if (sx !== null) {
            startX = Math.max(0, Math.min(width - 40 * hRatio, sx * hRatio));
          }

          ctx.save();
          const stroke =
            lvl.kind === 'extension'
              ? 'rgba(192, 132, 252, 0.38)'
              : lvl.kind === 'extreme'
                ? 'rgba(148, 163, 184, 0.30)'
                : lvl.emphasis
                  ? 'rgba(167, 139, 250, 0.48)'
                  : 'rgba(167, 139, 250, 0.24)';
          ctx.strokeStyle = stroke;
          ctx.lineWidth = Math.max(1, (lvl.emphasis ? 1.25 : 0.9) * vRatio);
          ctx.setLineDash(lvl.emphasis ? [6, 4].map((d) => d * hRatio) : [2, 4].map((d) => d * hRatio));
          ctx.beginPath();
          ctx.moveTo(startX, py);
          ctx.lineTo(width, py);
          ctx.stroke();
          ctx.restore();

          const labelY = tryReserveY(usedLeftLabelYs, py);
          if (labelY !== null) {
            const color =
              lvl.kind === 'extension'
                ? '#d8b4fe'
                : lvl.kind === 'extreme'
                  ? '#94a3b8'
                  : lvl.emphasis
                    ? '#c4b5fd'
                    : 'rgba(167, 139, 250, 0.78)';
            drawPillLabel(
              `${lvl.label} ${formatPrice(lvl.price)}`,
              startX + 6 * hRatio,
              labelY,
              color,
              'left',
            );
          }
        }

        // 1c. Fib Speed Resistance Fan(s)
        for (const fan of fib_fans) {
          drawFan(fan, false);
        }
      }

      // ================================================================
      // TOGGLE 2: SYMMETRICAL GANN FAN
      // ================================================================
      if (showGannFan && geometry.gann_fans) {
        for (const fan of geometry.gann_fans) {
          drawFan(fan, true);
        }
      }

      // ================================================================
      // TOGGLE 3: GANN SQUARE (PRICE EIGHTHS × TIME CYCLES + DIAGONALS)
      // ================================================================
      const gsq = geometry.gann_square;
      if (showGannSquare && gsq?.available) {
        const yTopRaw = gsq.price_high !== undefined ? this.priceToCoord(gsq.price_high) : null;
        const yBotRaw = gsq.price_low !== undefined ? this.priceToCoord(gsq.price_low) : null;
        const xStartRaw = gsq.box_start_time
          ? resolveTimeX(gsq.box_start_time, this.timeToCoord, this.candleTimes)
          : null;
        const xBoxEndRaw = gsq.box_end_time
          ? resolveTimeX(gsq.box_end_time, this.timeToCoord, this.candleTimes)
          : null;
        const xExtEndRaw = gsq.extended_end_time
          ? resolveTimeX(gsq.extended_end_time, this.timeToCoord, this.candleTimes)
          : null;

        // Clamp vertical frame onto visible viewport even when 8/8 or 0/8 sits off-axis
        const boxTopY = yTopRaw !== null ? Math.max(8 * vRatio, Math.min(height - 16 * vRatio, yTopRaw * vRatio)) : 8 * vRatio;
        const boxBotY = yBotRaw !== null ? Math.max(8 * vRatio, Math.min(height - 16 * vRatio, yBotRaw * vRatio)) : height - 20 * vRatio;
        const frameTop = Math.min(boxTopY, boxBotY);
        const frameH = Math.max(4 * vRatio, Math.abs(boxBotY - boxTopY));

        if (xStartRaw !== null && xBoxEndRaw !== null && frameH > 4 * vRatio) {
          const sx1 = Math.max(0, Math.min(width, xStartRaw * hRatio));
          const sx2 = Math.max(sx1, Math.min(width, xBoxEndRaw * hRatio));
          const extX2 = xExtEndRaw !== null ? Math.max(sx2, Math.min(width, xExtEndRaw * hRatio)) : sx2;

          // Square 1 background tint + perimeter
          if (sx2 > sx1 + 4 * hRatio) {
            ctx.save();
            ctx.fillStyle = 'rgba(45, 212, 191, 0.028)';
            ctx.fillRect(sx1, frameTop, sx2 - sx1, frameH);
            ctx.strokeStyle = 'rgba(45, 212, 191, 0.34)';
            ctx.lineWidth = Math.max(1, hRatio);
            ctx.setLineDash([4 * hRatio, 4 * hRatio]);
            ctx.strokeRect(sx1, frameTop, sx2 - sx1, frameH);
            ctx.restore();
          }

          // Square 2 mirrored continuation tint + perimeter
          if (gsq.has_mirror && extX2 > sx2 + 4 * hRatio) {
            ctx.save();
            ctx.fillStyle = 'rgba(45, 212, 191, 0.018)';
            ctx.fillRect(sx2, frameTop, extX2 - sx2, frameH);
            ctx.strokeStyle = 'rgba(45, 212, 191, 0.22)';
            ctx.lineWidth = Math.max(1, hRatio);
            ctx.setLineDash([3 * hRatio, 5 * hRatio]);
            ctx.strokeRect(sx2, frameTop, extX2 - sx2, frameH);
            ctx.restore();
          }
        }

        // Horizontal Gann Eighths (0/8 .. 8/8)
        const sqPriceLabels: number[] = [];
        for (const lvl of gsq.price_levels ?? []) {
          const yRaw = this.priceToCoord(lvl.price);
          if (yRaw === null) continue;
          const py = Math.round(yRaw * vRatio) + 0.5;
          if (py < 12 * vRatio || py > height - 18 * vRatio) continue;

          const x0Raw = resolveTimeX(lvl.start_time, this.timeToCoord, this.candleTimes);
          const x1Raw = resolveTimeX(lvl.end_time, this.timeToCoord, this.candleTimes);
          if (x0Raw === null || x1Raw === null) continue;
          const lx1 = Math.max(0, Math.min(width - 20 * hRatio, x0Raw * hRatio));
          const lx2 = gsq.has_mirror
            ? Math.min(width, Math.max(lx1 + 12 * hRatio, x1Raw * hRatio + 28 * hRatio))
            : Math.max(lx1 + 8 * hRatio, Math.min(width, x1Raw * hRatio));

          ctx.save();
          ctx.strokeStyle =
            lvl.ratio === 0.5
              ? 'rgba(45, 212, 191, 0.62)'
              : lvl.emphasis
                ? 'rgba(45, 212, 191, 0.44)'
                : 'rgba(45, 212, 191, 0.22)';
          ctx.lineWidth = Math.max(1, (lvl.ratio === 0.5 ? 1.35 : 0.9) * vRatio);
          ctx.setLineDash(lvl.ratio === 0.5 ? [] : [3 * hRatio, 4 * hRatio]);
          ctx.beginPath();
          ctx.moveTo(lx1, py);
          ctx.lineTo(lx2, py);
          ctx.stroke();
          ctx.restore();

          const lblY = tryReserveY(sqPriceLabels, py);
          if (lblY !== null && tryReserveY(usedLeftLabelYs, py) !== null) {
            drawPillLabel(
              `G ${lvl.label} ${formatPrice(lvl.price)}`,
              lx1 + 6 * hRatio,
              lblY,
              lvl.emphasis ? '#5eead4' : 'rgba(45, 212, 191, 0.80)',
              'left',
            );
          }
        }

        // Vertical Time Cycle Divisions (including near-future cycles via logicalToCoord)
        const usedTimeLabelXs: number[] = [];
        for (const tl of gsq.time_lines ?? []) {
          let txRaw: number | null = null;
          if (tl.future_bars > 0 && this.candleTimes.length > 0) {
            txRaw = this.logicalToCoord(this.candleTimes.length - 1 + tl.future_bars);
          } else {
            txRaw = resolveTimeX(tl.time, this.timeToCoord, this.candleTimes);
          }
          if (txRaw === null) continue;
          const px = Math.round(txRaw * hRatio) + 0.5;
          if (px < 10 * hRatio || px > width - 8 * hRatio) continue;

          ctx.save();
          ctx.strokeStyle = tl.emphasis
            ? 'rgba(45, 212, 191, 0.42)'
            : 'rgba(45, 212, 191, 0.18)';
          ctx.lineWidth = Math.max(1, (tl.emphasis ? 1.15 : 0.85) * hRatio);
          ctx.setLineDash(tl.future_bars > 0 ? [4 * vRatio, 3 * vRatio] : [2 * vRatio, 4 * vRatio]);
          ctx.beginPath();
          ctx.moveTo(px, frameTop);
          ctx.lineTo(px, Math.min(height - 6 * vRatio, frameTop + frameH));
          ctx.stroke();
          ctx.restore();

          if (usedTimeLabelXs.every((ux) => Math.abs(px - ux) >= 42 * hRatio)) {
            usedTimeLabelXs.push(px);
            const labelBottomY = Math.min(height - 14 * vRatio, Math.max(24 * vRatio, frameTop + frameH - 8 * vRatio));
            drawPillLabel(
              tl.label,
              Math.max(4 * hRatio, px - 18 * hRatio),
              labelBottomY,
              tl.emphasis ? '#5eead4' : 'rgba(45, 212, 191, 0.78)',
              'left',
            );
          }
        }

        // Symmetry Diagonals (Square 1 X, Inner Diamond, Square 2 Mirror)
        for (const diag of gsq.diagonals ?? []) {
          const baseCoords = this.mapPoints(diag.points, hRatio, vRatio);
          if (baseCoords.length < 2) continue;
          const coords =
            diag.projected_price !== null
              ? this.extendRight(baseCoords, diag.projected_price, width, hRatio, vRatio)
              : baseCoords;

          ctx.save();
          if (diag.kind === 'primary') {
            ctx.strokeStyle = 'rgba(45, 212, 191, 0.55)';
            ctx.lineWidth = Math.max(1.2, 1.25 * vRatio);
            ctx.setLineDash([]);
          } else if (diag.kind === 'mirror') {
            ctx.strokeStyle = 'rgba(45, 212, 191, 0.45)';
            ctx.lineWidth = Math.max(1.0, 1.1 * vRatio);
            ctx.setLineDash([5 * hRatio, 3 * hRatio]);
          } else if (diag.kind === 'mirror_sub') {
            ctx.strokeStyle = 'rgba(45, 212, 191, 0.30)';
            ctx.lineWidth = Math.max(0.9, 0.9 * vRatio);
            ctx.setLineDash([3 * hRatio, 4 * hRatio]);
          } else {
            // Inner diamond
            ctx.strokeStyle = 'rgba(45, 212, 191, 0.32)';
            ctx.lineWidth = Math.max(0.9, 0.95 * vRatio);
            ctx.setLineDash([4 * hRatio, 4 * hRatio]);
          }
          ctx.beginPath();
          ctx.moveTo(coords[0].x, coords[0].y);
          for (let i = 1; i < coords.length; i++) {
            ctx.lineTo(coords[i].x, coords[i].y);
          }
          ctx.stroke();
          ctx.restore();
        }
      }

      ctx.restore();
    });
  }
}

class MacroGeometryPaneView implements IPrimitivePaneView {
  private readonly primitive: MacroGeometryPrimitive;

  constructor(primitive: MacroGeometryPrimitive) {
    this.primitive = primitive;
  }

  zOrder(): 'bottom' {
    return 'bottom';
  }

  renderer(): IPrimitivePaneRenderer | null {
    const param = this.primitive.attachedParam;
    if (!param) return null;
    const { series, chart } = param;
    const timeScale = chart.timeScale();
    return new MacroGeometryRenderer(
      this.primitive.opts,
      (price: number) => series.priceToCoordinate(price),
      (time: string) => timeScale.timeToCoordinate(time as Time),
      (logical: number) => timeScale.logicalToCoordinate(logical as Logical),
      this.primitive.candleTimes,
    );
  }
}

export class MacroGeometryPrimitive implements ISeriesPrimitive<Time> {
  public opts: MacroGeometryPrimitiveOptions;
  public readonly candleTimes: string[];
  public attachedParam: SeriesAttachedParameter<Time> | null = null;
  private readonly paneView: MacroGeometryPaneView;

  constructor(opts: MacroGeometryPrimitiveOptions, candleTimes: string[]) {
    this.opts = opts;
    this.candleTimes = candleTimes;
    this.paneView = new MacroGeometryPaneView(this);
  }

  attached(param: SeriesAttachedParameter<Time>) {
    this.attachedParam = param;
  }

  detached() {
    this.attachedParam = null;
  }

  updateAllViews() {
    // Recomputed dynamically during draw()
  }

  paneViews() {
    return [this.paneView];
  }
}
