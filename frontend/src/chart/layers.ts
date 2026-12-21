import {
  HistogramSeries,
  LineSeries,
  LineStyle,
  PriceScaleMode,
  type IChartApi,
  type LineWidth,
  type Time,
  type IPrimitivePaneRenderer,
  type ISeriesApi,
} from 'lightweight-charts';
import type { CandlePoint, PackageOverlays } from '../types';
import { tint, separate, studyLabel, type Plot, type Study } from './indicators';

// Draw in chart coordinates so the cloud follows zoom, resize and log scaling.
function cloud(
  chart: IChartApi,
  line: ISeriesApi<'Line'>,
  bars: CandlePoint[],
  a: Plot,
  b: Plot,
  opacity = 100,
) {
  const renderer: IPrimitivePaneRenderer = {
    draw(target) {
      target.useMediaCoordinateSpace(({ context: ctx }) => {
        ctx.save();
        let last: [number, number, number] | null = null;
        for (let i = 0; i < bars.length; i++) {
          if (!Number.isFinite(a.values[i]) || !Number.isFinite(b.values[i])) continue;
          const x = chart.timeScale().timeToCoordinate(bars[i].time as Time);
          const y1 = line.priceToCoordinate(a.values[i]),
            y2 = line.priceToCoordinate(b.values[i]);
          if (x === null || y1 === null || y2 === null) continue;
          if (last) {
            ctx.fillStyle = tint((y1 <= y2 ? a.color : b.color) + '30', opacity);
            ctx.beginPath();
            ctx.moveTo(last[0], last[1]);
            ctx.lineTo(x, y1);
            ctx.lineTo(x, y2);
            ctx.lineTo(last[0], last[2]);
            ctx.closePath();
            ctx.fill();
          }
          last = [x, y1, y2];
        }
        ctx.restore();
      });
    },
  };
  const views = [{ renderer: () => renderer, zOrder: () => 'bottom' as const }];
  line.attachPrimitive({ paneViews: () => views });
}

export type RenderStudy = { study: Study; plots: Plot[]; warning?: string };
export function mountStudies(
  chart: IChartApi,
  bars: CandlePoint[],
  studies: RenderStudy[],
  sizes: Map<Study, number>,
) {
  const disposers: (() => void)[] = [];
  const panes = new Map<Study, number>();
  let volume = false;
  for (const { study: s, plots, warning } of studies) {
    if (!s.visible || warning) continue;
    const pane = separate(s) ? chart.panes().length : 0;
    const overlayVolume = s.kind === 'Volume' && !pane;
    if (overlayVolume) volume = true;
    plots.forEach((plot, j) => {
      const data = plot.values.flatMap((value, i) =>
        Number.isFinite(value)
          ? [
              {
                time: bars[i].time as Time,
                value,
                ...(plot.colors ? { color: tint(plot.colors[i], s.opacity) } : {}),
              },
            ]
          : [],
      );
      if (!data.length) return;
      const opts = {
        title: j === 0 && !overlayVolume ? studyLabel(s) : '',
        priceLineVisible: false,
        lastValueVisible: !overlayVolume && j === 0,
        color: tint(plot.color, s.opacity),
        ...(overlayVolume ? { priceScaleId: 'volume' } : {}),
        ...(s.kind === 'Volume' || s.kind === 'OBV' ? { priceFormat: { type: 'volume' as const } } : {}),
      };
      const series = plot.bars
        ? chart.addSeries(HistogramSeries, opts, pane)
        : chart.addSeries(
            LineSeries,
            {
              ...opts, // The canvas renderer scales fractional CSS widths by pixel ratio.
              lineWidth: (s.width ?? 1) as LineWidth,
              lineStyle:
                s.style === 'dotted'
                  ? LineStyle.Dotted
                  : s.style === 'dashed'
                    ? LineStyle.Dashed
                    : LineStyle.Solid,
              crosshairMarkerVisible: j === 0,
            },
            pane,
          );
      series.setData(data);
      if (pane)
        series
          .priceScale()
          .applyOptions({ mode: PriceScaleMode.Normal, scaleMargins: { top: 0.13, bottom: 0.13 } });
      if (overlayVolume) series.priceScale().applyOptions({ scaleMargins: { top: 0.84, bottom: 0 } });
      if (s.kind === 'Ichimoku' && j === 0)
        cloud(chart, series as ISeriesApi<'Line'>, bars, plots[2], plots[3], s.opacity);
      for (const price of plot.guides ?? [])
        series.createPriceLine({
          price,
          color: tint('#64748b', s.opacity),
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: false,
        });
      disposers.push(() => chart.removeSeries(series));
    });
    if (pane && chart.panes()[pane]) {
      panes.set(s, pane);
      chart.panes()[pane].setStretchFactor(sizes.get(s) ?? 0.38);
    }
  }
  chart.priceScale('right').applyOptions({ scaleMargins: { top: 0.15, bottom: volume ? 0.22 : 0.09 } });
  return () => {
    sizes.clear();
    for (const [s, i] of panes) sizes.set(s, chart.panes()[i].getStretchFactor());
    for (const dispose of disposers.reverse()) dispose();
  };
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
