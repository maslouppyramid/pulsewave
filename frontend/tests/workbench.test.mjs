import test from 'node:test';
import assert from 'node:assert/strict';
import { futureDates } from '../src/chart/projection.ts';
import { project, translate } from '../src/chart/drawings.ts';
import { periodRange, withSpace } from '../src/chart/navigation.ts';
import { moveGroup, moveSymbol } from '../src/chart/lists.ts';
import { csvRows, historyChart } from '../src/chart/history.ts';

test('projection slots include no price or volume, skip exchange holidays and allow free placement with magnet', () => {
  const daily = futureDates('2026-12-24', false);
  assert.equal(daily.length, 504);
  assert.deepEqual(daily[0], { time: '2026-12-28' });
  assert.ok(daily.every((b) => Object.keys(b).length === 1));
  const weekly = futureDates('2026-12-18', true);
  assert.equal(weekly.length, 104);
  assert.equal(weekly[1].time, '2027-01-01');
  const bars = [{ time: '2026-12-24', open: 95, low: 90, high: 120, close: 98 }];
  const timeline = [...bars, ...daily];
  const mapping = project({ x0: 0, dx: 10, pixelAt: (p) => p, priceAt: (y) => y }, timeline);
  const a = mapping.anchor({ x: 10, y: 110 }, true);
  assert.deepEqual(a, { date: '2026-12-28', price: 110 });
  assert.deepEqual(mapping.screen(a), { x: 10, y: 110 });
  assert.deepEqual(translate([a], timeline, 1, 3, false), [{ date: '2026-12-29', price: 113 }]);
  const range = periodRange(bars, 'All', false);
  assert.equal(range.to, 0.5);
  assert.ok(withSpace(range).to > range.to);
  assert.equal(bars.length, 1);
});
test('custom order, cross-group moves and group order preserve inputs and avoid duplicates', () => {
  const groups = [
    { id: 'a', tickers: ['NVDA', 'AMD'] },
    { id: 'b', tickers: ['AMD', 'ADI'] },
  ];
  assert.deepEqual(moveSymbol(groups, 'AMD', 'a', 'a', 'NVDA')[0].tickers, ['AMD', 'NVDA']);
  assert.deepEqual(
    moveSymbol(groups, 'AMD', 'a', 'b').map((g) => g.tickers),
    [['NVDA'], ['ADI', 'AMD']],
  );
  assert.deepEqual(moveGroup(groups, 'a', 'b'), [groups[1], groups[0]]);
  assert.deepEqual(groups[0].tickers, ['NVDA', 'AMD']);
});
test('chart-only history sorts rows, aggregates price and volume, and supplies no Package results', () => {
  const rows = csvRows(
    'Date,Open,High,Low,Close,Volume\n2026-10-09,10,20,5,15,1\n2026-10-12,16,20,15,18,3\n2026-10-08,8,12,6,10,2',
  );
  const chart = historyChart('TEST', rows, 'CSV');
  assert.equal(chart.timeframes.weekly.candles.length, 2);
  assert.deepEqual(chart.timeframes.weekly.candles[0], {
    time: '2026-10-09',
    open: 8,
    high: 20,
    low: 5,
    close: 15,
    volume: 3,
  });
  assert.equal(chart.timeframes.daily.candles[0].close, 10);
  assert.equal(chart.timeframes.weekly.packages, undefined);
  assert.equal(chart.last_bar_date, '2026-10-12');
  assert.throws(() => historyChart('TEST', [rows[0], rows[0]], 'CSV'));
  assert.throws(() => historyChart('TEST', [rows[0], ['2026-10-12', 3, 1, 2, 4, 2]], 'CSV'));
  assert.throws(() => csvRows('date,close'));
});
