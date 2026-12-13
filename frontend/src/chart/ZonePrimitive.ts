import type {
  ISeriesPrimitive,
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  SeriesAttachedParameter,
  Time,
} from 'lightweight-charts';
import type { ChartZone } from '../types';

class ZonePaneRenderer implements IPrimitivePaneRenderer {
  private readonly zones: ChartZone[];
  private readonly priceToCoordinate: (price: number) => number | null;

  constructor(zones: ChartZone[], priceToCoordinate: (price: number) => number | null) {
    this.zones = zones;
    this.priceToCoordinate = priceToCoordinate;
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

        const top = Math.min(yHigh, yLow) * vRatio;
        const bottom = Math.max(yHigh, yLow) * vRatio;
        const height = Math.max(2 * vRatio, bottom - top);

        ctx.save();
        ctx.fillStyle = zone.color;
        ctx.fillRect(0, top, width, height);

        ctx.strokeStyle = zone.borderColor;
        ctx.lineWidth = Math.max(1, vRatio);
        ctx.setLineDash([4 * hRatio, 4 * hRatio]);
        ctx.beginPath();
        ctx.moveTo(0, top);
        ctx.lineTo(width, top);
        ctx.moveTo(0, top + height);
        ctx.lineTo(width, top + height);
        ctx.stroke();

        // Compact left-aligned zone label with subtle dark pill so right-edge candles stay clear
        ctx.setLineDash([]);
        ctx.font = `${Math.round(10 * vRatio)}px "JetBrains Mono", monospace`;
        const padX = 5 * hRatio;
        const padY = 2 * vRatio;
        const labelX = 8 * hRatio;
        const labelY = top + 4 * vRatio;
        const textWidth = ctx.measureText(zone.label).width;
        const textHeight = 11 * vRatio;
        ctx.fillStyle = 'rgba(15, 17, 23, 0.78)';
        ctx.fillRect(labelX - padX, labelY - padY, textWidth + padX * 2, textHeight + padY * 2);
        ctx.fillStyle = zone.borderColor;
        ctx.textAlign = 'left';
        ctx.textBaseline = 'top';
        ctx.fillText(zone.label, labelX, labelY);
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
    const series = this.source.getSeries();
    if (!series) return null;
    return new ZonePaneRenderer(this.source.getZones(), (p) => series.priceToCoordinate(p));
  }
}

/**
 * Renders shaded Fibonacci / Target / Confluence bands behind candlesticks.
 * Follows Echo Analysis Rule 1.1: "Zones, Not Lines".
 */
export class ZonePrimitive implements ISeriesPrimitive<Time> {
  private zones: ChartZone[];
  private attachedParam: SeriesAttachedParameter<Time> | null = null;
  private readonly paneViewsList: ZonePaneView[];

  constructor(zones: ChartZone[] = []) {
    this.zones = zones;
    this.paneViewsList = [new ZonePaneView(this)];
  }

  attached(param: SeriesAttachedParameter<Time>) {
    this.attachedParam = param;
  }

  detached() {
    this.attachedParam = null;
  }

  getSeries() {
    return this.attachedParam?.series ?? null;
  }

  getZones() {
    return this.zones;
  }

  setZones(zones: ChartZone[]) {
    this.zones = zones;
    this.attachedParam?.requestUpdate();
  }

  paneViews() {
    return this.paneViewsList;
  }
}
