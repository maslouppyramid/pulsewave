import test from 'node:test';
import assert from 'node:assert/strict';
import { compute, defaults, isStudy, studyKinds } from '../src/chart/indicators.ts';

const bars = Array.from({ length: 120 }, (_, i) => {
  const close = i + 10;
  return Object.freeze({
    time: new Date(Date.UTC(2024, 0, i + 1)).toISOString().slice(0, 10),
    open: close - 0.5,
    high: close + 1,
    low: close - 1,
    close,
    volume: 100 + i,
  });
});
const bench = bars.map((b, i) => ({ time: b.time, value: 100 + i }));
function values(kind, extra = {}) {
  return compute(bars, { ...defaults(kind, bars[0].time), ...extra }, bench).map((p) => p.values);
}
test('all plots warm up and adding later candles never changes historical values', () => {
  for (const kind of studyKinds) {
    const s = defaults(kind, bars[0].time);
    assert.ok(isStudy(s), kind);
    const full = compute(bars, s, bench);
    const early = compute(bars.slice(0, 100), s, bench.slice(0, 100));
    full.forEach((p, i) => {
      assert.ok(Number.isFinite(p.values.at(-1)), kind + ' ' + p.name);
      assert.deepEqual(p.values.slice(0, 100), early[i].values, kind);
    });
  }
});
test('volume studies use only post-anchor volume and respect zero volume', () => {
  const [vwap] = values('AVWAP', { anchor: bars[2].time });
  assert.ok(Number.isNaN(vwap[1]));
  assert.equal(vwap[2], 12);
  assert.equal(vwap[3], (12 * 102 + 13 * 103) / 205);
  assert.ok(values('AVWAP', { anchor: '2020-01-01' })[0].every(Number.isNaN));
  const zeros = bars.map((b) => ({ ...b, volume: 0 }));
  assert.ok(compute(zeros, defaults('AVWAP', zeros[0].time))[0].values.every(Number.isNaN));
  assert.equal(values('OBV')[0][2], 203);
  assert.equal(values('Volume')[0][2], 102);
});
test('Wilder smoothing, true range and directional movement on an increasing price series', () => {
  const [adx, positive, negative] = values('ADX');
  assert.equal(adx.findIndex(Number.isFinite), 27);
  assert.equal(adx[27], 100);
  assert.equal(positive[27], 50);
  assert.equal(negative[27], 0);
  assert.equal(values('ATR')[0][13], 2);
  assert.equal(values('RSI')[0][14], 100);
  const [trend] = values('Supertrend');
  assert.equal(trend[9], 25);
  assert.equal(trend[16], 20);
  const closes = [2, 4, 5, 4].map((close) => ({ close }));
  assert.equal(compute(closes, { ...defaults('RSI'), period: 3 })[0].values[3], 75);
});
test('cloud displacements, population deviation, MACD signals and flat stochastic', () => {
  const [conv, base, a, b] = values('Ichimoku');
  assert.equal(conv[8], 14);
  assert.equal(base[25], 22.5);
  assert.equal(a[51], (conv[25] + base[25]) / 2);
  assert.equal(b[77], 35.5);
  const [basis, upper, lower] = values('BB', { period: 3 });
  assert.equal(basis[2], 11);
  assert.equal(upper[2], 11 + 2 * Math.sqrt(2 / 3));
  assert.equal(lower[2], 11 - 2 * Math.sqrt(2 / 3));
  const [line, signal, hist] = values('MACD');
  assert.equal(signal.findIndex(Number.isFinite), 33);
  assert.equal(hist[40], line[40] - signal[40]);
  assert.ok(Math.abs(line.at(-1) - 7) < 0.01);
  const [k, d] = values('StochRSI');
  assert.equal(k[29], 50);
  assert.equal(d[31], 50);
});
test('RS uses benchmark dates and invalid settings are rejected', () => {
  const [rs] = compute(bars, defaults('RS'), [bench[7]]);
  assert.ok(Number.isNaN(rs.values[0]));
  assert.equal(rs.values[7], 107);
  assert.ok(!isStudy({ ...defaults('MACD'), slow: 12 }));
  assert.ok(!isStudy({ ...defaults('ADX'), signal: -1 }));
  assert.ok(!isStudy({ ...defaults('BB'), factor: 0 }));
  assert.ok(!isStudy({ ...defaults('RSI'), width: 7 }));
});
