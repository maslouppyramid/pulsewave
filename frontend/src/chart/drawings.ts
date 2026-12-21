import type { CandlePoint } from '../types';
import type { IChartApi, ISeriesApi, IPrimitivePaneRenderer, Logical } from 'lightweight-charts';

export const tools = {
  trend: ['Trend line', 2],
  ray: ['Ray', 2],
  horizontal: ['Horizontal line', 1],
  vertical: ['Vertical line', 1],
  channel: ['Parallel channel', 3],
  box: ['Rectangle', 2],
  fib: ['Fibonacci retracement', 2],
  extension: ['Fibonacci extension', 3],
  ruler: ['Measure', 2],
  text: ['Text note', 1],
  long: ['Long position', 3],
  short: ['Short position', 3],
} as const;
export type Tool = keyof typeof tools;
export type Anchor = { date: string; price: number };
export type DrawingStyle = {
  width?: number;
  style?: 'solid' | 'dashed' | 'dotted';
  opacity?: number;
  fill?: number;
  extend?: 'none' | 'left' | 'right' | 'both';
  labels?: boolean;
  font?: number;
};
export type DrawingBar = CandlePoint | { time: string };
export type Drawing = DrawingStyle & {
  id: string;
  tool: Tool;
  points: Anchor[];
  color: string;
  note?: string;
  locked?: boolean;
  hidden?: boolean;
};
export type XY = { x: number; y: number };
export function validDrawing(d: Drawing) {
  return (
    d &&
    Object.hasOwn(tools, d.tool) &&
    typeof d.id === 'string' &&
    /^#[0-9a-f]{6}$/i.test(d.color) &&
    Array.isArray(d.points) &&
    d.points.length === tools[d.tool][1] &&
    d.points.every((p) => p && typeof p.date === 'string' && Number.isFinite(p.price)) &&
    (d.note === undefined || typeof d.note === 'string')
  );
}

export function rewardRatio(side: 'long' | 'short', entry: number, stop: number, target: number) {
  const dir = side === 'long' ? 1 : -1;
  const risk = (entry - stop) * dir,
    reward = (target - entry) * dir;
  return risk > 0 && reward > 0 ? reward / risk : null;
}
export function levels(a: number, b: number, origin?: number) {
  const ratios =
    origin === undefined
      ? [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1]
      : [0, 0.618, 1, 1.272, 1.618, 2, 2.618];
  return ratios.map((ratio) => ({
    ratio,
    price: origin === undefined ? b + (a - b) * ratio : origin + (b - a) * ratio,
  }));
}
export function snapPrice(bar: CandlePoint, price: number) {
  return [bar.open, bar.high, bar.low, bar.close].reduce((best, v) =>
    Math.abs(v - price) < Math.abs(best - price) ? v : best,
  );
}
export function translate(
  points: Anchor[],
  bars: DrawingBar[],
  shift: number,
  delta: number,
  log: boolean,
) {
  const indices = points.map((p) => bars.findIndex((b) => b.time === p.date));
  const offset = Math.max(
    -Math.min(...indices),
    Math.min(bars.length - 1 - Math.max(...indices), shift),
  );
  return points.map((p, i) => ({
    date: bars[indices[i] + offset].time,
    price: log ? p.price * delta : p.price + delta,
  }));
}

// Take a snapshot of the chart's coordinate transform after each native redraw.
// No animation loop or additional market data. Coordinates stay valid after teardown.
export type View = {
  left: number;
  width: number;
  height: number;
  x0: number;
  dx: number;
  y0: number;
  y1: number;
  log: boolean;
  priceAt: (y: number) => number;
  pixelAt: (price: number) => number;
};
export function observeChart(
  chart: IChartApi,
  series: ISeriesApi<'Candlestick'>,
  update: (v: View) => void,
) {
  let last = '',
    alive = true;
  const renderer: IPrimitivePaneRenderer = {
    draw() {
      const axis = chart.timeScale(),
        scale = series.priceScale();
      const x0 = axis.logicalToCoordinate(0 as Logical),
        x1 = axis.logicalToCoordinate(1 as Logical);
      const { width, height } = chart.paneSize(0);
      if (!width || !height || x0 === null || x1 === null || x1 === x0) return;
      const y0 = series.coordinateToPrice(0),
        y1 = series.coordinateToPrice(height);
      if (y0 === null || y1 === null || y0 === y1) return;
      const v = {
        x0,
        dx: x1 - x0,
        left: chart.priceScale('left').width(),
        width,
        height,
        y0,
        y1,
        log: scale.options().mode === 1,
        priceAt: (y: number) => (alive ? (series.coordinateToPrice(y) ?? 0) : 0),
        pixelAt: (p: number) => (alive ? (series.priceToCoordinate(p) ?? 0) : 0),
      };
      const key = JSON.stringify(v);
      if (last !== key) {
        last = key;
        update(v);
      }
    },
  };
  const views = [{ renderer: () => renderer }];
  series.attachPrimitive({
    paneViews: () => views,
    detached: () => {
      alive = false;
    },
  });
}
export type Attach = (chart: IChartApi, series: ISeriesApi<'Candlestick'>) => void;
export function project(view: View, bars: DrawingBar[]) {
  const { x0, dx, pixelAt: y, priceAt } = view;
  const index = (date: string) => bars.findIndex((b) => b.time === date);
  const screen = (p: Anchor) => ({ x: x0 + dx * index(p.date), y: y(p.price) });
  const anchor = (p: XY, snap = false): Anchor => {
    const bar = bars[Math.max(0, Math.min(bars.length - 1, Math.round((p.x - x0) / dx)))];
    const price = priceAt(p.y);
    return { date: bar.time, price: snap && 'open' in bar ? snapPrice(bar, price) : price };
  };
  return { index, y, screen, anchor };
}
