import test from 'node:test';
import assert from 'node:assert/strict';
import { points, isStudy } from '../src/chart/indicators.ts';
import { chartRoute, market } from '../src/market.ts';

test('weekly deep links preserve Package selection', () => {
  assert.deepEqual(chartRoute('#/chart/aapl?tf=weekly&pkg=6'), {
    ticker: 'AAPL',
    timeframe: 'weekly',
    pkg: 'pkg6_relative_strength',
  });
  assert.equal(chartRoute('#/matrix'), null);
  assert.equal(chartRoute('#/chart/../x'), null);
});

test('indicator warmups and prefix invariance', () => {
  const bars = [2, 4, 5, 4, 8, 12].map((close, i) => Object.freeze({ close, time: String(i) }));
  const study = { period: 3, visible: true, color: '#0f0f0f' };
  for (const kind of ['EMA', 'SMA', 'RSI']) {
    const conf = { ...study, kind };
    assert.ok(isStudy(conf));
    assert.ok(!isStudy({ ...conf, period: 1 }));
    const result = points(bars, conf);
    assert.deepEqual(points(bars.slice(0, -1), conf), result.slice(0, -1));
    if (kind === 'EMA') assert.equal(result[0].value, 4);
    if (kind === 'SMA') assert.equal(result[0].value, 11 / 3);
    if (kind === 'RSI') {
      assert.equal(result[0].time, '3');
      assert.ok(Math.abs(result[0].value - 1000 / 13) < 1e-9);
    }
  }
});

test('reader accepts legacy data but never combines releases', async (t) => {
  const packages = {
    pkg1_elliott_wave: { version: 'v1.2' },
    pkg6_relative_strength: { version: 'unversioned' },
  };
  const snapshot = {
    schema: 2,
    id: 'one',
    through: '2026-12-11',
    next_close: '2026-12-14T21:00:00Z',
    packages,
  };
  const view = { packages, candles: [{ time: snapshot.through }] };
  const row = { ticker: 'OSS', last_bar_date: snapshot.through, timeframes: { weekly: view, daily: view } };
  const index = { tickers: [row], watchlist: ['OSS'], data_source: 'tiingo' };
  const payload = { ...row, data_source: 'tiingo' };
  t.mock.method(globalThis, 'fetch', async (url) => ({
    ok: true,
    json: async () => (url.endsWith('index.json') ? index : payload),
  }));
  assert.equal((await market.ticker('OSS', await market.index())).ticker, 'OSS');
  index.snapshot = snapshot;
  await assert.rejects(market.ticker('OSS', index));
  payload.snapshot = { ...snapshot, id: 'other' };
  await assert.rejects(market.ticker('OSS', index));
  payload.snapshot = snapshot;
  assert.equal((await market.ticker('OSS', index)).snapshot.id, 'one');
  index.snapshot = { ...snapshot, schema: 3 };
  await assert.rejects(market.index());
});

test('chart cancellation stops the active request without downloading the fallback', async t => {
  const controller = new AbortController();
  const request = t.mock.method(globalThis, 'fetch', (_, {signal}) =>
    new Promise((_,reject) => signal.addEventListener('abort', () => reject(Error('aborted')))));
  const result = market.chart('NASA', {}, 'weekly', 'medium_strict', controller.signal);
  controller.abort();
  await assert.rejects(result);
  assert.equal(request.mock.callCount(),1);
});

test('a stalled chart stops loading and can be retried', async t => {
  t.mock.timers.enable({apis:['setTimeout']});
  t.mock.method(globalThis,'fetch', (_, {signal}) =>
    new Promise((_,reject) => signal.addEventListener('abort', () => reject(Error('aborted')))));
  const result = market.chart('NASA', {}, 'weekly', 'medium_strict', new AbortController().signal);
  t.mock.timers.tick(9000);
  await assert.rejects(result,/timed out/);
});
