import type { CandlePoint, LinePoint } from '../types';

export const indicators = {
  EMA: ['Exponential moving average', 'Trend', 9, '#38bdf8'],
  SMA: ['Simple moving average', 'Trend', 50, '#fbbf24'],
  BB: ['Bollinger Bands', 'Volatility', 20, '#60a5fa'],
  Supertrend: ['Supertrend', 'Trend', 10, '#34d399'],
  Ichimoku: ['Ichimoku Cloud', 'Trend', 9, '#38bdf8'],
  AVWAP: ['Anchored VWAP', 'Volume', 0, '#fbbf24'],
  Volume: ['Volume', 'Volume', 0, '#10b981'],
  RSI: ['Relative strength index', 'Momentum', 14, '#c4b5fd'],
  MACD: ['Moving average convergence divergence', 'Momentum', 12, '#38bdf8'],
  StochRSI: ['Stochastic RSI', 'Momentum', 14, '#38bdf8'],
  ATR: ['Average true range', 'Volatility', 14, '#fbbf24'],
  ADX: ['Average directional index / DMI', 'Trend', 14, '#c4b5fd'],
  OBV: ['On-balance volume', 'Volume', 0, '#2dd4bf'],
  RS: ['Relative strength vs SPY', 'Momentum', 0, '#38bdf8'],
} as const;
export type Kind = keyof typeof indicators;
export const studyKinds = Object.keys(indicators) as Kind[];
export type Study = {
  kind: Kind;
  visible: boolean;
  period: number;
  color: string;
  width?: 0.5 | 1 | 1.5 | 2 | 3 | 4;
  style?: 'solid' | 'dashed' | 'dotted';
  opacity?: number;
  accent?: string;
  negative?: string;
  slow?: number;
  signal?: number;
  smooth?: number;
  factor?: number;
  offset?: number;
  anchor?: string;
  separate?: boolean;
  wilder?: boolean;
};
export function defaults(kind: Kind, anchor = ''): Study {
  const [, , period, color] = indicators[kind];
  const extra: Partial<Record<Kind, Partial<Study>>> = {
    RSI: { wilder: true },
    BB: { factor: 2 },
    Supertrend: { factor: 3, negative: '#fb7185' },
    Ichimoku: { slow: 26, signal: 52, offset: 26, accent: '#fbbf24', negative: '#fb7185' },
    MACD: { slow: 26, signal: 9, accent: '#fbbf24' },
    StochRSI: { slow: 14, smooth: 3, signal: 3, accent: '#fbbf24' },
    ADX: { signal: 14, accent: '#34d399', negative: '#fb7185' },
    AVWAP: { anchor },
    Volume: { negative: '#ef4444', separate: false },
  };
  return { kind, visible: true, period, color, width: 1, style: 'solid', opacity: 100, ...extra[kind] };
}
const integer = (v: unknown, min = 1) =>
  typeof v === 'number' && Number.isInteger(v) && v >= min && v <= 500;
const hex = (c: unknown) => typeof c === 'string' && /^#[0-9a-f]{6}$/i.test(c);
export function isStudy(s: Study): boolean {
  if (!s || !studyKinds.includes(s.kind) || typeof s.visible !== 'boolean' || !hex(s.color))
    return false;
  const def = defaults(s.kind);
  if (def.period ? !integer(s.period, 2) : s.period !== 0) return false;
  if (s.width !== undefined && ![0.5, 1, 1.5, 2, 3, 4].includes(s.width)) return false;
  if (s.style !== undefined && !['solid', 'dotted', 'dashed'].includes(s.style)) return false;
  if (s.opacity !== undefined && (!Number.isInteger(s.opacity) || s.opacity < 0 || s.opacity > 100))
    return false;
  if ((def.accent && !hex(s.accent)) || (def.negative && !hex(s.negative))) return false;
  for (const field of ['slow', 'signal', 'smooth', 'offset'] as const)
    if (def[field] && !integer(s[field])) return false;
  if (def.factor && !(Number.isFinite(s.factor) && s.factor! >= 0.1 && s.factor! <= 100)) return false;
  if (s.kind === 'AVWAP')
    return (
      typeof s.anchor === 'string' &&
      /^\d{4}-\d\d-\d\d$/.test(s.anchor) &&
      Number.isFinite(Date.parse(s.anchor))
    );
  if (s.kind === 'MACD') return s.period < s.slow!;
  return true;
}
export function studyLabel(s: Study) {
  return [s.kind, s.period || null, s.slow, s.smooth, s.signal, s.factor, s.offset, s.anchor]
    .filter(Boolean)
    .join(' ');
}
export function separate(s: Study) {
  return s.kind === 'Volume'
    ? !!s.separate
    : ['RSI', 'MACD', 'ATR', 'StochRSI', 'ADX', 'OBV', 'RS'].includes(s.kind);
}

// NaN denotes a warm-up bar. Keep indices aligned across chained calculations.
function mean(a: number[], n: number) {
  let sum = 0,
    count = 0;
  return a.map((x, i) => {
    if (Number.isFinite(x)) {
      sum += x;
      count++;
    }
    if (i >= n && Number.isFinite(a[i - n])) {
      sum -= a[i - n];
      count--;
    }
    return count === n ? sum / n : NaN;
  });
}
function smooth(a: number[], n: number, wilder = false) {
  let prev = NaN,
    count = 0,
    sum = 0;
  return a.map((x) => {
    if (!Number.isFinite(x)) return NaN;
    count++;
    if (wilder && count <= n) {
      sum += x;
      prev = sum / count;
    } else prev = count === 1 ? x : prev + (x - prev) * (wilder ? 1 / n : 2 / (n + 1));
    return count < n ? NaN : prev;
  });
}
function rsi(close: number[], n: number, standard = true) {
  // Preserve the first-change initialization of saved Phase 2A charts.
  if (!standard) {
    let u = 0,
      d = 0;
    return close.map((x, i) => {
      if (!i) return NaN;
      const delta = x - close[i - 1];
      u += (Math.max(delta, 0) - u) / (i === 1 ? 1 : n);
      d += (Math.max(-delta, 0) - d) / (i === 1 ? 1 : n);
      return i < n ? NaN : u + d === 0 ? 50 : (100 * u) / (u + d);
    });
  }
  const changes = close.map((x, i) => x - close[i - 1]);
  const up = smooth(
    changes.map((x) => Math.max(x, 0)),
    n,
    true,
  );
  const down = smooth(
    changes.map((x) => Math.max(-x, 0)),
    n,
    true,
  );
  return up.map((u, i) => (u + down[i] === 0 ? 50 : (100 * u) / (u + down[i])));
}
function extremes(values: number[], i: number, n: number, highest: boolean) {
  if (i < n - 1) return NaN;
  const window = values.slice(i + 1 - n, i + 1);
  return highest ? Math.max(...window) : Math.min(...window);
}
export type Plot = {
  name: string;
  values: number[];
  color: string;
  bars?: boolean;
  guides?: number[];
  colors?: string[];
};
export function compute(bars: CandlePoint[], s: Study, rs: LinePoint[] = []): Plot[] {
  const c = bars.map((b) => b.close),
    n = s.period;
  const plot = (name: string, values: number[], color = s.color, opts: Partial<Plot> = {}): Plot => ({
    name,
    values,
    color,
    ...opts,
  });
  switch (s.kind) {
    case 'EMA':
      return [plot('EMA', smooth(c, n))];
    case 'SMA':
      return [plot('SMA', mean(c, n))];
    case 'RSI':
      return [plot('RSI', rsi(c, n, !!s.wilder), s.color, { guides: [30, 70] })];
    case 'Volume':
      return [
        plot(
          'Volume',
          bars.map((b) => b.volume),
          s.color,
          {
            bars: true,
            colors: bars.map(
              (b) => (b.close >= b.open ? s.color : s.negative!) + (s.separate ? 'aa' : '40'),
            ),
          },
        ),
      ];
    case 'RS': {
      const byDate = new Map(rs.map((p) => [p.time, p.value]));
      return [
        plot(
          'RS / SPY',
          bars.map((b) => byDate.get(b.time) ?? NaN),
        ),
      ];
    }
    case 'OBV': {
      let v = 0;
      return [
        plot(
          'OBV',
          bars.map((b, i) => (v += i ? Math.sign(b.close - c[i - 1]) * b.volume : 0)),
        ),
      ];
    }
    case 'AVWAP': {
      let pv = 0,
        v = 0;
      return [
        plot(
          'AVWAP',
          bars.map((b) => {
            if (b.time < s.anchor! || s.anchor! < bars[0].time) return NaN;
            pv += ((b.high + b.low + b.close) / 3) * b.volume;
            v += b.volume;
            return v ? pv / v : NaN;
          }),
        ),
      ];
    }
    case 'BB': {
      const basis = mean(c, n);
      const deviation = basis.map((m, i) =>
        i < n - 1
          ? NaN
          : s.factor! * Math.sqrt(c.slice(i + 1 - n, i + 1).reduce((v, x) => v + (x - m) ** 2, 0) / n),
      );
      return [
        plot('Basis', basis),
        plot(
          'Upper',
          basis.map((m, i) => m + deviation[i]),
        ),
        plot(
          'Lower',
          basis.map((m, i) => m - deviation[i]),
        ),
      ];
    }
    case 'MACD': {
      const fast = smooth(c, n),
        slow = smooth(c, s.slow!);
      const macd = fast.map((x, i) => x - slow[i]),
        signal = smooth(macd, s.signal!);
      const hist = macd.map((x, i) => x - signal[i]);
      return [
        plot('MACD', macd, s.color, { guides: [0] }),
        plot('Signal', signal, s.accent),
        plot('Histogram', hist, s.color, {
          bars: true,
          colors: hist.map((x) => (x >= 0 ? '#14b8a688' : '#fb718588')),
        }),
      ];
    }
    case 'StochRSI': {
      const r = rsi(c, n);
      const k = mean(
        r.map((x, i) => {
          const hi = extremes(r, i, s.slow!, true),
            lo = extremes(r, i, s.slow!, false);
          return hi === lo ? 50 : (100 * (x - lo)) / (hi - lo);
        }),
        s.smooth!,
      );
      return [plot('%K', k, s.color, { guides: [20, 80] }), plot('%D', mean(k, s.signal!), s.accent)];
    }
    case 'Ichimoku': {
      const h = bars.map((b) => b.high),
        l = bars.map((b) => b.low);
      const mid = (i: number, p: number) => (extremes(h, i, p, true) + extremes(l, i, p, false)) / 2;
      const conv = c.map((_, i) => mid(i, n)),
        base = c.map((_, i) => mid(i, s.slow!));
      // Project only onto published dates. No synthetic future bars or back-shifted closes.
      return [
        plot('Conversion', conv),
        plot('Base', base, s.accent),
        plot(
          'Span A',
          c.map((_, i) => (conv[i - s.offset!] + base[i - s.offset!]) / 2),
          '#34d399',
        ),
        plot(
          'Span B',
          c.map((_, i) => mid(i - s.offset!, s.signal!)),
          s.negative,
        ),
      ];
    }
  }
  const tr = bars.map(
    (b, i) => Math.max(b.high, c[i - 1] ?? b.high) - Math.min(b.low, c[i - 1] ?? b.low),
  );
  const atr = smooth(tr, n, true);
  if (s.kind === 'ATR') return [plot('ATR', atr)];
  if (s.kind === 'Supertrend') {
    let upper = NaN,
      lower = NaN,
      bull = false;
    const colors: string[] = [];
    const line = bars.map((b, i) => {
      const mid = (b.high + b.low) / 2,
        delta = s.factor! * atr[i];
      upper = upper < mid + delta && c[i - 1] <= upper ? upper : mid + delta;
      lower = lower > mid - delta && c[i - 1] >= lower ? lower : mid - delta;
      if (i >= n) bull = bull ? b.close >= lower : b.close > upper;
      colors.push(bull ? s.color : s.negative!);
      return bull ? lower : upper;
    });
    return [plot('Supertrend', line, s.color, { colors })];
  }
  // Directional movement starts on the second candle.
  tr[0] = NaN;
  const range = smooth(tr, n, true);
  const di = (positive: boolean) =>
    smooth(
      bars.map((b, i) => {
        if (!i) return NaN;
        const up = b.high - bars[i - 1].high,
          down = bars[i - 1].low - b.low;
        return positive ? (up > down && up > 0 ? up : 0) : down > up && down > 0 ? down : 0;
      }),
      n,
      true,
    ).map((x, i) => (range[i] === 0 ? 0 : (100 * x) / range[i]));
  const plus = di(true),
    minus = di(false);
  const dx = plus.map((x, i) =>
    x + minus[i] === 0 ? 0 : (100 * Math.abs(x - minus[i])) / (x + minus[i]),
  );
  return [
    plot('ADX', smooth(dx, s.signal!, true), s.color, { guides: [25] }),
    plot('+DI', plus, s.accent),
    plot('−DI', minus, s.negative),
  ];
}
export function points(bars: CandlePoint[], s: Study) {
  return compute(bars, s)[0].values.flatMap((value, i) =>
    Number.isFinite(value) ? [{ time: bars[i].time, value }] : [],
  );
}

// Layer opacity multiplies the built-in transparency of volume and MACD bars.
export function tint(hex: string, opacity = 100) {
  const alpha = hex.length === 9 ? parseInt(hex.slice(7), 16) : 255;
  return (
    hex.slice(0, 7) +
    Math.round((alpha * opacity) / 100)
      .toString(16)
      .padStart(2, '0')
  );
}
