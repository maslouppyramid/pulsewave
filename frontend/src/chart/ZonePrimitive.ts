import type {
  ISeriesPrimitive,
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  SeriesAttachedParameter,
  Time,
} from 'lightweight-charts';
import type { ChartPriceLine, ChartZone } from '../types';

class ZonePaneRenderer implements IPrimitivePaneRenderer {
  private readonly zones: ChartZone[];
  private readonly lines: ChartPriceLine[];
  private readonly priceToCoordinate: (price: number) => number | null;
  private readonly timeToCoordinate: (time: string) => number | null;

  constructor(
    zones: ChartZone[],
    lines: ChartPriceLine[],
    priceToCoordinate: (price: number) => number | null,
    timeToCoordinate: (time: string) => number | null,
  ) {
    this.zones = zones;
    this.lines = lines;
    this.priceToCoordinate = priceToCoordinate;
    this.timeToCoordinate = timeToCoordinate;
  }

  draw(target: Parameters<IPrimitivePaneRenderer['draw']>[0]) {
    target.useBitmapCoordinateSpace((scope) => {
      const ctx = scope.context;
      const width = scope.bitmapSize.width;
      const vRatio = scope.verticalPixelRatio;
      const hRatio = scope.horizontalPixelRatio;

      for (const zone of this.zones) {
        const yHigh = this.priceToCoordinate(zone.high);
        const yLow = this.priceToCoordinate(zone.low);
        if (yHigh === null || yLow === null) continue;

        let startX = 0;
        if (zone.start_time) {
          const sx = this.timeToCoordinate(zone.start_time);
          if (sx !== null) {
            startX = Math.max(0, Math.min(width, sx * hRatio));
          }
        }
        let endX = width;
        if (zone.end_time) {
          const ex = this.timeToCoordinate(zone.end_time);
          if (ex !== null) {
            endX = Math.max(startX + 4 * hRatio, Math.min(width, ex * hRatio));
          }
        }
        const spanW = endX - startX;
        if (spanW < 4 * hRatio) continue;

        const top = Math.min(yHigh, yLow) * vRatio;
        const bottom = Math.max(yHigh, yLow) * vRatio;
        const height = Math.max(2 * vRatio, bottom - top);

        ctx.save();
        ctx.fillStyle = zone.color;
        ctx.fillRect(startX, top, spanW, height);

        // Top/bottom dashed zone edges + crisp left anchor edge
        ctx.strokeStyle = zone.borderColor;
        ctx.lineWidth = Math.max(1, vRatio);
        ctx.setLineDash([4 * hRatio, 4 * hRatio]);
        ctx.beginPath();
        ctx.moveTo(startX, top);
        ctx.lineTo(endX, top);
        ctx.moveTo(startX, top + height);
        ctx.lineTo(endX, top + height);
        ctx.stroke();

        // Solid left boundary tick showing exact structure start
        ctx.setLineDash([]);
        ctx.lineWidth = Math.max(1.5, 1.5 * hRatio);
        ctx.beginPath();
        ctx.moveTo(startX, top);
        ctx.lineTo(startX, top + height);
        ctx.stroke();

        // Compact zone label pill anchored right inside the zone's start edge
        ctx.font = `${Math.round(9.5 * vRatio)}px "JetBrains Mono", monospace`;
        const padX = 5 * hRatio;
        const padY = 2 * vRatio;
        const textWidth = ctx.measureText(zone.label).width;
        const textHeight = 10.5 * vRatio;
        if (spanW >= textWidth + 14 * hRatio) {
          const labelX = startX + 8 * hRatio;
          const labelY = top + 4 * vRatio;
          ctx.fillStyle = 'rgba(15, 17, 23, 0.85)';
          ctx.fillRect(labelX - padX, labelY - padY, textWidth + padX * 2, textHeight + padY * 2);
          ctx.fillStyle = zone.borderColor;
          ctx.textAlign = 'left';
          ctx.textBaseline = 'top';
          ctx.fillText(zone.label, labelX, labelY);
        }
        ctx.restore();
      }

      // Time-bounded horizontal price lines (e.g. Close-Based Invalidation Line starting at Wave 0)
      for (const pl of this.lines) {
        const y = this.priceToCoordinate(pl.price);
        if (y === null) continue;
        let startX = 0;
        if (pl.start_time) {
          const sx = this.timeToCoordinate(pl.start_time);
          if (sx !== null) {
            startX = Math.max(0, Math.min(width - 20 * hRatio, sx * hRatio));
          }
        }
        const py = Math.round(y * vRatio) + 0.5;

        ctx.save();
        ctx.strokeStyle = pl.color;
        ctx.lineWidth = Math.max(1.25, 1.25 * vRatio);
        if (pl.lineStyle === 'dashed') {
          ctx.setLineDash([6 * hRatio, 4 * hRatio]);
        } else if (pl.lineStyle === 'dotted') {
          ctx.setLineDash([2 * hRatio, 3 * hRatio]);
        }
        ctx.beginPath();
        ctx.moveTo(startX, py);
        ctx.lineTo(width, py);
        ctx.stroke();

        // Compact right-aligned crisp label pill (keeps active candles completely unobstructed)
        ctx.setLineDash([]);
        const shortTitle = pl.title.toLowerCase().includes('invalidation') ? 'INV' : pl.title;
        const labelText = `${shortTitle} $${pl.price.toFixed(2)}`;
        ctx.font = `700 ${Math.round(9.5 * vRatio)}px "JetBrains Mono", monospace`;
        const tw = ctx.measureText(labelText).width;
        const th = 12 * vRatio;
        const px = Math.max(startX + 4 * hRatio, width - tw - 14 * hRatio);
        const pillY = py - th - 3 * vRatio;
        ctx.fillStyle = pl.color;
        ctx.beginPath();
        ctx.roundRect(px, pillY, tw + 10 * hRatio, th + 2 * vRatio, 3 * hRatio);
        ctx.fill();
        ctx.fillStyle = '#0f1117';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.fillText(labelText, px + 5 * hRatio, pillY + (th + 2 * vRatio) / 2);
        ctx.restore();
      }
    });
  }
}

class ZonePaneView implements IPrimitivePaneView {
  private readonly source: ZonePrimitive;

  constructor(source: ZonePrimitive) {
    this.source = source;
  }

  zOrder(): 'bottom' {
    return 'bottom';
  }

  renderer(): IPrimitivePaneRenderer | null {
    const param = this.source.getAttached();
    if (!param) return null;
    const { series, chart } = param;
    return new ZonePaneRenderer(
      this.source.getZones(),
      this.source.getLines(),
      (p) => series.priceToCoordinate(p),
      (t) => chart.timeScale().timeToCoordinate(t as Time),
    );
  }
}

/**
 * Renders time-bounded shaded Fibonacci/Target zones and close-based Invalidation lines
 * anchored strictly at each wave structure's START (0) timestamp.
 */
export class ZonePrimitive implements ISeriesPrimitive<Time> {
  private zones: ChartZone[];
  private lines: ChartPriceLine[];
  private attachedParam: SeriesAttachedParameter<Time> | null = null;
  private readonly paneViewsList: ZonePaneView[];

  constructor(zones: ChartZone[] = [], lines: ChartPriceLine[] = []) {
    this.zones = zones;
    this.lines = lines;
    this.paneViewsList = [new ZonePaneView(this)];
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

  getZones() {
    return this.zones;
  }

  getLines() {
    return this.lines;
  }

  update(zones: ChartZone[], lines: ChartPriceLine[] = []) {
    this.zones = zones;
    this.lines = lines;
    this.attachedParam?.requestUpdate();
  }

  paneViews() {
    return this.paneViewsList;
  }
}
