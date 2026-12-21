import { HistogramSeries, LineSeries, LineStyle, type IChartApi, type Time } from 'lightweight-charts';
import type { CandlePoint, PackageOverlays } from '../types';
import { points, type Study } from './indicators';

export function mountStudies(chart: IChartApi, bars: CandlePoint[], studies: Study[], rsiPane: number) {
  const active = studies.filter((s) => s.visible && bars.length >= s.period + Number(s.kind === 'RSI'));
  const series = active.map((s) => {
    const oscillator = s.kind === 'RSI';
    const line = chart.addSeries(
      LineSeries,
      {
        title: s.kind + ' ' + s.period,
        color: s.color,
        lineWidth: 1,
        priceLineVisible: false,
        lastValueVisible: true,
      },
      oscillator ? rsiPane : 0,
    );
    line.setData(points(bars, s).map((p) => ({ time: p.time as Time, value: p.value })));
    return line;
  });
  const index = active.findIndex((s) => s.kind === 'RSI');
  if (index >= 0) {
    chart.panes()[rsiPane].setStretchFactor(0.32);
    for (const price of [30, 70])
      series[index].createPriceLine({
        price,
        color: '#64748b',
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: false,
      });
  }
  return () => series.forEach((s) => chart.removeSeries(s));
}

// Native panes share one timeline, cursor and zoom. Reserve pane 1 only if
// relative strength is actually available (short histories may have no data).
export function mountRelativeStrength(chart: IChartApi, overlays: PackageOverlays) {
  const { mansfield_rs, rs_line, rs_ma } = overlays;
  if (!mansfield_rs?.length && !rs_line?.length && !rs_ma?.length) return;
  if (mansfield_rs?.length) {
    const mf = chart.addSeries(HistogramSeries, { priceLineVisible: false }, 1);
    mf.setData(
      mansfield_rs.map((p) => ({
        time: p.time as Time,
        value: p.value,
        color: p.value >= 0 ? 'rgba(16,185,129,0.55)' : 'rgba(239,68,68,0.5)',
      })),
    );
    mf.createPriceLine({
      price: 0,
      color: '#64748b',
      lineWidth: 1,
      lineStyle: LineStyle.Dashed,
      axisLabelVisible: false,
      title: 'SPY Baseline',
    });
  }
  for (const points of [rs_line, rs_ma]) {
    if (!points?.length) continue;
    const average = points === rs_ma;
    const line = chart.addSeries(
      LineSeries,
      {
        priceScaleId: 'left',
        color: average ? '#f59e0b' : '#38bdf8',
        lineWidth: average ? 1 : 2,
        lineStyle: average ? LineStyle.Dashed : LineStyle.Solid,
        lastValueVisible: !average,
        priceLineVisible: false,
      },
      1,
    );
    line.priceScale().applyOptions({ visible: true, borderColor: '#252a38' });
    line.setData(points.map((p) => ({ time: p.time as Time, value: p.value })));
  }
  chart.panes()[1].setStretchFactor(0.48);
}
