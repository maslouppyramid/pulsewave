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

test('a slow ticker is still accepted after all former timeouts', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const packages = { pkg1_elliott_wave: {}, pkg6_relative_strength: {} };
  const frame = { packages, candles: [{ time: '2026-12-18' }] };
  const data = {
    ticker: 'AMD', last_bar_date: '2026-12-18', data_source: 'tiingo',
    timeframes: { daily: frame, weekly: frame },
  };
  const index = { tickers: [data], data_source: 'tiingo' };
  let finish;
  const request = t.mock.method(globalThis, 'fetch', (url, { signal }) =>
    new Promise((resolve, reject) => {
      assert.equal(url, './data/AMD.json');
      signal.addEventListener('abort', () => reject(Error('aborted')));
      finish = () => resolve({ ok: true, json: async () => data });
    }),
  );
  const result = market.ticker('AMD', index, new AbortController().signal);
  t.mock.timers.tick(15000);
  finish();
  assert.deepEqual(await result, data);
  assert.equal(request.mock.callCount(), 1);
  const controller = new AbortController();
  const cancelled = market.ticker('AMD', index, controller.signal);
  controller.abort();
  await assert.rejects(cancelled, /aborted/);
  assert.equal(request.mock.callCount(), 2);
});

test('a direct page works offline with both timeframes and every Elliott setting', async (t) => {
  const { readFileSync } = await import('node:fs');
  const read = (name) => readFileSync(new URL('../public/data/' + name + '.json', import.meta.url), 'utf8');
  const data = { 'market-index': read('index'), 'market-AAPL': read('AAPL') };
  globalThis.document = { getElementById: (id) => ({ textContent: data[id] }) };
  t.after(() => { delete globalThis.document; });
  const fetch = t.mock.method(globalThis, 'fetch', () => { throw Error('offline'); });
  const result = await market.ticker('AAPL', await market.index());
  assert.deepEqual(result, JSON.parse(data['market-AAPL']));
  assert.equal(fetch.mock.callCount(), 0);
});

test('quick ranges use calendar boundaries, published dates and the available history', async () => {
  const { periodRange } = await import('../src/chart/navigation.ts');
  const bars = ['2023-08-07','2024-01-02','2024-02-28','2024-02-29','2024-03-31'].map(time => ({time}));
  assert.deepEqual(periodRange(bars, '1M', false), { from: 2.5, to: 4.5 });
  assert.deepEqual(periodRange(bars, 'YTD', false), { from: 0.5, to: 4.5 });
  assert.equal(periodRange(bars, '1Y', false), null);
  assert.equal(periodRange([], 'All', false), null);
  const weekly = [{time:'2021-12-31'}, {time:'2026-12-18'}];
  assert.deepEqual(periodRange(weekly, '5Y', true), periodRange(weekly, 'All', true));
});

test('zoom keeps the last candle visible at the right edge and pan stops before empty space', async () => {
  const { moveView } = await import('../src/chart/navigation.ts');
  let range = {from: 179, to: 199};
  const chart = { timeScale: () => ({
    getVisibleLogicalRange: () => range,
    setVisibleLogicalRange: next => { range = next; },
  }) };
  moveView(chart, 200, 0.8);
  assert.deepEqual(range, {from: 183, to: 199});
  for(let i=0;i<100;i++) moveView(chart, 200, 1, -0.2);
  assert.ok(range.from <= 0 && range.to > 0);
  for(let i=0;i<100;i++) moveView(chart, 200, 1, 0.2);
  assert.ok(range.from < 199 && range.to >= 199);
});
