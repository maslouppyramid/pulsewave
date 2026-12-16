import type {
  ISeriesPrimitive,
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  Logical,
  SeriesAttachedParameter,
  Time,
} from 'lightweight-charts';
import {
  formatGannPrice,
  type GannSquareComputedData,
  type GannSquareSettings,
  type Sq9ComputedData,
  type Sq9Level,
  type Sq9Settings,
  type Sq9Tier,
} from './gannLabMath';

export interface GannLabPrimitiveOptions {
  showSq9: boolean;
  sq9Data: Sq9ComputedData | null;
  sq9Settings: Sq9Settings;
  showGannSquare: boolean;
  gannSquareData: GannSquareComputedData | null;
  gannSquareSettings: GannSquareSettings;
  candleTimes: string[];
}

function drawBadgePill(
  ctx: CanvasRenderingContext2D,
  text: string,
  x: number,
  y: number,
  strokeColor: string,
  textColor: string,
  hRatio: number,
  vRatio: number,
  align: 'left' | 'right' | 'center',
  width: number,
  fillAlpha = 0.88,
) {
  ctx.save();
  ctx.font = `600 ${Math.round(9.5 * vRatio)}px "JetBrains Mono", ui-monospace, monospace`;
  const tw = ctx.measureText(text).width;
  const padX = 5 * hRatio;
  const boxH = 14 * vRatio;
  const boxW = tw + padX * 2;
  const radius = 3 * Math.min(hRatio, vRatio);

  let bx = x;
  if (align === 'right') bx = x - boxW;
  else if (align === 'center') bx = x - boxW / 2;
  bx = Math.max(4 * hRatio, Math.min(width - boxW - 4 * hRatio, bx));
  const by = y - boxH / 2;

  ctx.beginPath();
  ctx.roundRect(bx, by, boxW, boxH, radius);
  ctx.fillStyle = `rgba(15, 17, 23, ${fillAlpha})`;
  ctx.fill();
  ctx.strokeStyle = strokeColor;
  ctx.lineWidth = Math.max(0.75, 0.8 * hRatio);
  ctx.stroke();

  ctx.fillStyle = textColor;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.fillText(text, bx + padX, y + 0.5 * vRatio);
  ctx.restore();
}

function resolveTimeCoord(
  timeStr: string | null,
  timeToCoord: (t: string) => number | null,
  candleTimes: string[],
): number | null {
  if (!timeStr) return null;
  const direct = timeToCoord(timeStr);
  if (direct !== null) return direct;
  for (const ct of candleTimes) {
    if (ct >= timeStr) return timeToCoord(ct);
  }
  return candleTimes.length > 0 ? timeToCoord(candleTimes[candleTimes.length - 1]) : null;
}

class GannLabRenderer implements IPrimitivePaneRenderer {
  private readonly opts: GannLabPrimitiveOptions;
  private readonly priceToCoord: (price: number) => number | null;
  private readonly timeToCoord: (time: string) => number | null;
  private readonly logicalToCoord: (logical: number) => number | null;

  constructor(
    opts: GannLabPrimitiveOptions,
    priceToCoord: (price: number) => number | null,
    timeToCoord: (time: string) => number | null,
    logicalToCoord: (logical: number) => number | null,
  ) {
    this.opts = opts;
    this.priceToCoord = priceToCoord;
    this.timeToCoord = timeToCoord;
    this.logicalToCoord = logicalToCoord;
  }

  draw(target: Parameters<IPrimitivePaneRenderer['draw']>[0]) {
    const {
      showSq9,
      sq9Data,
      sq9Settings,
      showGannSquare,
      gannSquareData,
      gannSquareSettings,
      candleTimes,
    } = this.opts;

    if ((!showSq9 || !sq9Data) && (!showGannSquare || !gannSquareData)) return;

    target.useBitmapCoordinateSpace((scope) => {
      const ctx = scope.context;
      const width = scope.bitmapSize.width;
      const height = scope.bitmapSize.height;
      const hRatio = scope.horizontalPixelRatio;
      const vRatio = scope.verticalPixelRatio;

      const candleCount = candleTimes.length;
      const refIdx = Math.max(1, candleCount - 1);
      const refX0 = candleCount > 0 ? this.logicalToCoord(0) : null;
      const refXN = candleCount > 0 ? this.logicalToCoord(refIdx) : null;
      const barSpacingCss =
        refX0 !== null &&
        refXN !== null &&
        Number.isFinite(refX0) &&
        Number.isFinite(refXN) &&
        Math.abs(refXN - refX0) > 1e-6
          ? (refXN - refX0) / refIdx
          : null;

      const toX = (barIdx: number): number | null => {
        if (!Number.isFinite(barIdx)) return null;
        if (refX0 !== null && barSpacingCss !== null) {
          return (refX0 + barIdx * barSpacingCss) * hRatio;
        }
        if (Number.isInteger(barIdx)) {
          const direct = this.logicalToCoord(barIdx);
          if (direct !== null && Number.isFinite(direct)) return direct * hRatio;
        }
        return null;
      };

      const toY = (price: number): number | null => {
        if (!Number.isFinite(price) || price <= 0) return null;
        const y = this.priceToCoord(price);
        return y !== null && Number.isFinite(y) ? y * vRatio : null;
      };

      ctx.save();
      ctx.beginPath();
      ctx.rect(0, 0, width, height);
      ctx.clip();

      const usedRightYs: number[] = [];
      const minRightGap = 19 * vRatio;

      // =====================================================================
      // 1. GANNBOT-STYLE GANN SQUARE (Grid, 11 Fan Rays, 10 Paired Arcs)
      // =====================================================================
      if (showGannSquare && gannSquareData) {
        const gsq = gannSquareData;
        const x0 = toX(gsq.anchor.idx);
        const x1 = toX(gsq.anchor.idx + gsq.widthBars);
        const yBot = toY(gsq.anchor.price);
        const yTop = toY(gsq.topPrice);

        if (x0 !== null && x1 !== null && yBot !== null && yTop !== null && x1 > x0) {
          const boxLeft = x0;
          const boxRight = x1;
          const boxTop = Math.min(yTop, yBot);
          const boxBot = Math.max(yTop, yBot);
          const boxW = boxRight - boxLeft;
          const boxH = boxBot - boxTop;

          // Interior clipped to Square Box
          ctx.save();
          ctx.beginPath();
          ctx.rect(boxLeft, boxTop, boxW, boxH);
          ctx.clip();

          // 5x5 Color-Coded Grid (20%, 40%, 60%, 80%)
          if (gannSquareSettings.showGrid) {
            for (const g of gsq.grid) {
              const gxRaw = toX(g.barIdx);
              if (gxRaw !== null) {
                const gx = Math.round(gxRaw) + 0.5;
                ctx.save();
                ctx.strokeStyle = g.color;
                ctx.globalAlpha = 0.52;
                ctx.lineWidth = Math.max(1, 1 * hRatio);
                ctx.beginPath();
                ctx.moveTo(gx, boxTop);
                ctx.lineTo(gx, boxBot);
                ctx.stroke();
                ctx.restore();
              }

              const gyRaw = toY(g.price);
              if (gyRaw !== null) {
                const gy = Math.round(gyRaw) + 0.5;
                ctx.save();
                ctx.strokeStyle = g.color;
                ctx.globalAlpha = 0.52;
                ctx.lineWidth = Math.max(1, 1 * vRatio);
                ctx.beginPath();
                ctx.moveTo(boxLeft, gy);
                ctx.lineTo(boxRight, gy);
                ctx.stroke();
                ctx.restore();
              }
            }
          }

          // 10 Paired Quarter-Arcs (2 per 20% band, first & second line)
          if (gannSquareSettings.showArcs) {
            const arcSteps = 96;
            for (const arc of gsq.arcs) {
              ctx.save();
              ctx.strokeStyle = arc.color;
              ctx.globalAlpha = arc.isSecondLine ? 0.58 : 0.78;
              ctx.lineWidth = Math.max(1, (arc.isSecondLine ? 1.0 : 1.3) * vRatio);
              ctx.beginPath();
              let started = false;
              for (let s = 0; s <= arcSteps; s++) {
                const theta = (s / arcSteps) * (Math.PI / 2);
                const u = arc.radius * Math.cos(theta);
                const v = arc.radius * Math.sin(theta);
                const px = toX(gsq.anchor.idx + u * gsq.widthBars);
                const py = toY(gsq.boxVToPrice(v));
                if (px === null || py === null) continue;
                if (!started) {
                  ctx.moveTo(px, py);
                  started = true;
                } else {
                  ctx.lineTo(px, py);
                }
              }
              if (started) ctx.stroke();
              ctx.restore();
            }
          }

          // 11 Fan Rays (8x1..1x8 with bold 1x1)
          if (gannSquareSettings.showFanLines) {
            const raySteps = gsq.isCurvedOnAxis ? 48 : 1;
            for (const ang of gsq.angles) {
              const uEnd = Math.min(1, 1 / ang.mult);
              ctx.save();
              ctx.strokeStyle = ang.color;
              ctx.globalAlpha = ang.primary ? 0.92 : 0.78;
              ctx.lineWidth = Math.max(1, (ang.primary ? 2.1 : 1.2) * vRatio);
              ctx.beginPath();
              let started = false;
              for (let s = 0; s <= raySteps; s++) {
                const u = (s / raySteps) * uEnd;
                const px = toX(gsq.anchor.idx + u * gsq.widthBars);
                const py = toY(gsq.boxVToPrice(ang.mult * u));
                if (px === null || py === null) continue;
                if (!started) {
                  ctx.moveTo(px, py);
                  started = true;
                } else {
                  ctx.lineTo(px, py);
                }
              }
              if (started) ctx.stroke();
              ctx.restore();
            }
          }

          ctx.restore(); // end box clip

          // Outer Gann Square Frame
          ctx.save();
          ctx.strokeStyle = 'rgba(148, 163, 184, 0.5)';
          ctx.lineWidth = Math.max(1, 1.15 * hRatio);
          ctx.strokeRect(boxLeft, boxTop, boxW, boxH);
          ctx.restore();

          // Anchor origin dot
          if (boxLeft >= 0 && boxLeft <= width && boxBot >= 0 && boxBot <= height) {
            ctx.save();
            ctx.beginPath();
            ctx.arc(boxLeft, boxBot, 3.8 * hRatio, 0, Math.PI * 2);
            ctx.fillStyle = '#2dd4bf';
            ctx.fill();
            ctx.strokeStyle = '#0f1117';
            ctx.lineWidth = 1.2 * hRatio;
            ctx.stroke();
            ctx.restore();
          }

          // Corner Numbers (top price, price/bar rate, width bars)
          if (gannSquareSettings.showCornerNumbers) {
            const clampedTopY = Math.max(18 * vRatio, Math.min(height - 26 * vRatio, boxTop + 12 * vRatio));
            const clampedBotY = Math.max(18 * vRatio, Math.min(height - 16 * vRatio, boxBot - 12 * vRatio));
            const clampedLeftX = Math.max(8 * hRatio, Math.min(width - 90 * hRatio, boxLeft + 6 * hRatio));
            const clampedRightX = Math.max(90 * hRatio, Math.min(width - 8 * hRatio, boxRight - 6 * hRatio));

            drawBadgePill(
              ctx,
              `Top $${formatGannPrice(gsq.topPrice)}`,
              clampedLeftX,
              clampedTopY,
              'rgba(45, 212, 191, 0.45)',
              '#cbd5e1',
              hRatio,
              vRatio,
              'left',
              width,
            );
            const rateStr =
              gsq.pricePerBar >= 10
                ? gsq.pricePerBar.toFixed(1)
                : gsq.pricePerBar >= 1
                  ? gsq.pricePerBar.toFixed(2)
                  : gsq.pricePerBar.toFixed(3);
            drawBadgePill(
              ctx,
              `${rateStr} / bar`,
              clampedRightX,
              clampedTopY,
              'rgba(45, 212, 191, 0.45)',
              '#cbd5e1',
              hRatio,
              vRatio,
              'right',
              width,
            );
            if (clampedRightX >= width - 160 * hRatio) {
              usedRightYs.push(clampedTopY);
            }
            const botPillY =
              showSq9 && sq9Data
                ? Math.max(18 * vRatio, clampedBotY - 18 * vRatio)
                : clampedBotY;
            drawBadgePill(
              ctx,
              `${gsq.widthBars} bars`,
              clampedRightX,
              botPillY,
              'rgba(45, 212, 191, 0.45)',
              '#cbd5e1',
              hRatio,
              vRatio,
              'right',
              width,
            );
            if (clampedRightX >= width - 160 * hRatio) {
              usedRightYs.push(botPillY);
            }
          }

          // Optional Angle Names along box top & right edges
          if (gannSquareSettings.showAngleNames && gannSquareSettings.showFanLines) {
            const placedLabels: Array<{ x: number; y: number }> = [];
            for (const ang of gsq.angles) {
              const uExit = ang.mult > 1 ? 1 / ang.mult : 1;
              const vExit = ang.mult > 1 ? 1 : ang.mult;
              const ex = toX(gsq.anchor.idx + uExit * gsq.widthBars);
              const ey = toY(gsq.boxVToPrice(vExit));
              if (ex === null || ey === null) continue;
              const cx = Math.max(22 * hRatio, Math.min(width - 26 * hRatio, ex));
              const cy = Math.max(16 * vRatio, Math.min(height - 16 * vRatio, ey));
              if (ex < 0 || ex > width + 80 * hRatio || ey < -40 * vRatio || ey > height + 40 * vRatio) {
                continue;
              }
              if (
                placedLabels.some(
                  (p) => Math.abs(p.x - cx) < 34 * hRatio && Math.abs(p.y - cy) < 16 * vRatio,
                )
              ) {
                continue;
              }
              placedLabels.push({ x: cx, y: cy });
              if (cx >= width - 140 * hRatio) {
                usedRightYs.push(cy);
              }
              drawBadgePill(
                ctx,
                ang.label,
                cx,
                cy,
                ang.color,
                ang.color,
                hRatio,
                vRatio,
                ang.mult > 1 ? 'center' : 'right',
                width,
              );
            }
          }
        }
      }

      // =====================================================================
      // 2. GANNBOT-STYLE SQUARE OF 9 (Horizontal Cycle Levels & Pills)
      // =====================================================================
      if (showSq9 && sq9Data) {
        const pivotYRaw = toY(sq9Data.pivotPrice);
        if (pivotYRaw !== null && pivotYRaw >= -4 * vRatio && pivotYRaw <= height + 4 * vRatio) {
          const py = Math.round(pivotYRaw) + 0.5;
          ctx.save();
          ctx.strokeStyle = 'rgba(217, 164, 65, 0.85)';
          ctx.lineWidth = Math.max(1.2, 1.35 * vRatio);
          ctx.setLineDash([6 * hRatio, 4 * hRatio]);
          ctx.beginPath();
          ctx.moveTo(0, py);
          ctx.lineTo(width, py);
          ctx.stroke();
          ctx.restore();

          if (sq9Settings.showLabels) {
            drawBadgePill(
              ctx,
              `Pivot $${formatGannPrice(sq9Data.pivotPrice)} [${sq9Data.isLog ? 'LOG' : 'LIN'}]`,
              width - 6 * hRatio,
              py,
              '#d9a441',
              '#fde68a',
              hRatio,
              vRatio,
              'right',
              width,
            );
            usedRightYs.push(py);
          }
        }

        // Pivot candle anchor marker if visible
        if (sq9Data.pivotTime && pivotYRaw !== null) {
          const axRaw = resolveTimeCoord(sq9Data.pivotTime, this.timeToCoord, candleTimes);
          if (axRaw !== null) {
            const ax = axRaw * hRatio;
            if (ax >= 0 && ax <= width && pivotYRaw >= 0 && pivotYRaw <= height) {
              ctx.save();
              ctx.fillStyle = '#d9a441';
              ctx.beginPath();
              ctx.arc(ax, pivotYRaw, 4 * hRatio, 0, Math.PI * 2);
              ctx.fill();
              ctx.strokeStyle = '#0f1117';
              ctx.lineWidth = 1.2 * hRatio;
              ctx.stroke();
              ctx.restore();
            }
          }
        }

        // Render visible horizontal Square of 9 lines
        const lw = Math.max(0.8, sq9Settings.lineWidth * vRatio);
        const visible: Array<{ lv: Sq9Level; y: number }> = [];
        for (const lv of sq9Data.levels) {
          const yRaw = toY(lv.price);
          if (yRaw === null || yRaw < 2 * vRatio || yRaw > height - 2 * vRatio) continue;
          const y = Math.round(yRaw) + 0.5;
          ctx.save();
          ctx.strokeStyle = lv.color;
          ctx.globalAlpha =
            lv.tier === 'half'
              ? 0.78
              : lv.tier === 'full'
                ? 0.65
                : lv.tier === 'quarter'
                  ? 0.58
                  : 0.42;
          ctx.lineWidth = lw;
          if (lv.dashed) {
            ctx.setLineDash([2 * hRatio, 3 * hRatio]);
          }
          ctx.beginPath();
          ctx.moveTo(0, y);
          ctx.lineTo(width, y);
          ctx.stroke();
          ctx.restore();
          visible.push({ lv, y });
        }

        // Right-edge collision-free labels prioritizing Full > Half > Quarter > Minor
        if (sq9Settings.showLabels && visible.length > 0) {
          const tierRank: Record<Sq9Tier, number> = {
            full: 0,
            half: 1,
            quarter: 2,
            minor: 3,
          };
          const sortedForLabels = [...visible].sort((a, b) => {
            const tr = tierRank[a.lv.tier] - tierRank[b.lv.tier];
            if (tr !== 0) return tr;
            return Math.abs(a.lv.pctDist) - Math.abs(b.lv.pctDist);
          });

          for (const item of sortedForLabels) {
            if (item.y < 18 * vRatio || item.y > height - 16 * vRatio) continue;
            if (usedRightYs.some((uy) => Math.abs(uy - item.y) < minRightGap)) continue;
            usedRightYs.push(item.y);
            drawBadgePill(
              ctx,
              `${item.lv.label} $${formatGannPrice(item.lv.price)}`,
              width - 6 * hRatio,
              item.y,
              item.lv.color,
              item.lv.tier === 'half' ? '#fde68a' : '#e2e8f0',
              hRatio,
              vRatio,
              'right',
              width,
              0.84,
            );
          }
        }
      }

      ctx.restore();
    });
  }
}

class GannLabPaneView implements IPrimitivePaneView {
  private readonly primitive: GannLabPrimitive;

  constructor(primitive: GannLabPrimitive) {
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
    return new GannLabRenderer(
      this.primitive.opts,
      (price: number) => series.priceToCoordinate(price),
      (time: string) => timeScale.timeToCoordinate(time as Time),
      (logical: number) => timeScale.logicalToCoordinate(logical as Logical),
    );
  }
}

export class GannLabPrimitive implements ISeriesPrimitive<Time> {
  public opts: GannLabPrimitiveOptions;
  public attachedParam: SeriesAttachedParameter<Time> | null = null;
  private readonly paneView: GannLabPaneView;

  constructor(opts: GannLabPrimitiveOptions) {
    this.opts = opts;
    this.paneView = new GannLabPaneView(this);
  }

  updateOptions(nextOpts: GannLabPrimitiveOptions) {
    this.opts = nextOpts;
    this.attachedParam?.requestUpdate();
  }

  attached(param: SeriesAttachedParameter<Time>) {
    this.attachedParam = param;
  }

  detached() {
    this.attachedParam = null;
  }

  updateAllViews() {
    // Dynamically recomputed on every paint
  }

  paneViews() {
    return [this.paneView];
  }
}
