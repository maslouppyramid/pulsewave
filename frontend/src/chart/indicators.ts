import type { CandlePoint } from '../types';

export const indicators = {
  EMA: { name: 'Exponential moving average', period: 9, color: '#38bdf8' },
  SMA: { name: 'Simple moving average', period: 50, color: '#fbbf24' },
  RSI: { name: 'Relative strength index', period: 14, color: '#c4b5fd' },
};
export type Study = {
  kind: keyof typeof indicators;
  period: number;
  color: string;
  visible: boolean;
};

export const studyKinds = Object.keys(indicators) as Study['kind'][];
export function isStudy(s: Study) {
  return (
    s &&
    studyKinds.includes(s.kind) &&
    Number.isInteger(s.period) &&
    s.period >= 2 &&
    s.period <= 500 &&
    /^#[0-9a-f]{6}$/i.test(s.color) &&
    typeof s.visible === 'boolean'
  );
}

// Visual studies run on the published close window. No input or output mutates a Package.
export function points(bars: CandlePoint[], { kind, period }: Study) {
  let sum = 0,
    ema = 0,
    up = 0,
    down = 0;
  const result: { time: string; value: number }[] = [];
  for (let i = 0; i < bars.length; i++) {
    const { close, time } = bars[i];
    let value: number;
    if (kind === 'RSI') {
      if (!i) continue;
      const delta = close - bars[i - 1].close;
      const gain = Math.max(delta, 0),
        loss = Math.max(-delta, 0);
      up = i === 1 ? gain : up + (gain - up) / period;
      down = i === 1 ? loss : down + (loss - down) / period;
      if (i < period) continue;
      value = up + down === 0 ? 50 : (100 * up) / (up + down);
    } else {
      sum += close - (i >= period ? bars[i - period].close : 0);
      ema = i ? ema + ((close - ema) * 2) / (period + 1) : close;
      if (i + 1 < period) continue;
      value = kind === 'SMA' ? sum / period : ema;
    }
    result.push({ time, value });
  }
  return result;
}
