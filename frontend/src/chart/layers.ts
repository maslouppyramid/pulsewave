import { LineSeries, LineStyle, type IChartApi, type Time } from 'lightweight-charts';
import type { CandlePoint } from '../types';
import { points, type Study } from './indicators';

export function mountStudies(chart: IChartApi, bars: CandlePoint[], studies: Study[]) {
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
      oscillator ? 1 : 0,
    );
    line.setData(points(bars, s).map((p) => ({ time: p.time as Time, value: p.value })));
    return line;
  });
  const index = active.findIndex((s) => s.kind === 'RSI');
  if (index >= 0) {
    chart.panes()[1].setStretchFactor(0.32);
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
