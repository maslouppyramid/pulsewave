import type { CandlePoint } from '../types';
import type { IChartApi } from 'lightweight-charts';

export const periods = ['1M', '3M', '6M', 'YTD', '1Y', '3Y', '5Y', 'All'] as const;
export type Period = (typeof periods)[number];
type Range = { from: number; to: number };

// Anchor to the last published bar, even on weekends and stale snapshots.
// Clamp month ends (e.g. March 31 -> February 28/29) in UTC.
export function periodRange(bars: CandlePoint[], period: Period, weekly: boolean): Range | null {
  if (!bars.length) return null;
  const end = bars[bars.length - 1].time;
  const start = new Date(end);
  if (period === 'All') return { from: -0.5, to: bars.length - 0.5 };
  if (period === 'YTD') start.setUTCMonth(0, 1);
  else {
    const day = start.getUTCDate();
    const months = Number(period[0]) * (period.endsWith('Y') ? 12 : 1);
    start.setUTCMonth(start.getUTCMonth() - months, 1);
    const last = new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + 1, 0));
    start.setUTCDate(Math.min(day, last.getUTCDate()));
  }
  // Allow for market holidays and the rolling 260-week chart window.
  const tolerance = (weekly ? 14 : 4) * 86400000;
  if (Date.parse(bars[0].time) > start.getTime() + tolerance) return null;
  const date = start.toISOString().slice(0, 10);
  const first = bars.findIndex((b) => b.time >= date);
  return { from: Math.max(0, first) - 0.5, to: bars.length - 0.5 };
}

export function moveView(chart: IChartApi, size: number, factor: number, shift = 0) {
  const axis = chart.timeScale();
  const range = axis.getVisibleLogicalRange();
  if (!range) return;
  const width = range.to - range.from;
  const next = Math.min(size + 20, Math.max(3, width * factor));
  // Keep the latest candle in view when zooming at the right edge.
  const anchor = range.to < size - 1 ? 0.5 : Math.max(0.5, (size - 1 - range.from) / width);
  const to = range.to + (next - width) * (1 - anchor) + width * shift;
  const right = Math.max(Math.min(size - 1, next - 1), Math.min(size - 1 + next * 0.25, to));
  axis.setVisibleLogicalRange({ from: right - next, to: right });
}

export function withSpace(range: Range | null) {
  if (!range) return null;
  return { ...range, to: range.to + Math.max(2, Math.ceil((range.to - range.from) * 0.18)) };
}
export function fitHistory(chart: IChartApi, size: number) {
  if (size) chart.timeScale().setVisibleLogicalRange(withSpace({ from: -0.5, to: size - 0.5 })!);
}
export function rememberView(chart: IChartApi, key: string, size: number) {
  const axis = chart.timeScale();
  try {
    const view = JSON.parse(sessionStorage.getItem(key) || 'null') as Range | null;
    if (view && Number.isFinite(view.from) && Number.isFinite(view.to) && view.to > view.from) {
      axis.setVisibleLogicalRange(view);
    } else fitHistory(chart, size);
  } catch {
    fitHistory(chart, size);
  }
  function save() {
    const range = axis.getVisibleLogicalRange();
    if (!range) return;
    try {
      sessionStorage.setItem(key, JSON.stringify(range));
    } catch {
      /* storage disabled */
    }
  }
  window.addEventListener('pagehide', save);
  return () => {
    window.removeEventListener('pagehide', save);
    save();
  };
}
