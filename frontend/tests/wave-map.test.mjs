import assert from 'node:assert/strict';
import test from 'node:test';
import { chartMap, explain } from '../src/chart/waveMap.ts';

const map = { forms:['impulse','zigzag'], legs:3, anchors:[{}, {price:16.13}], direction:'down', cycles:[] };
test('competing counts refer to Wave 1, never the old trade stop', () => {
  const old = { wave_map:map, trade_plan:{}, backtest:{}, overlays:{price_lines:[{price:30}],zones:[{}],ema_50:[{}]} };
  const shown = chartMap(old);
  assert.match(explain(map),/below \$16.13/);
  assert.match(explain({...map,direction:'up'}),/above \$16.13/);
  assert.equal(shown.overlays.price_lines[0].price,16.13);
  assert.equal(shown.overlays.ema_50,old.overlays.ema_50);
  assert.equal(shown.overlays.zones,undefined);
  assert.equal(shown.trade_plan,undefined);
  assert.equal(shown.backtest,undefined);
  assert.equal(old.overlays.price_lines[0].price,30);
  assert.deepEqual(chartMap({...old,wave_map:{...map,forms:['zigzag']}}).overlays.price_lines,[]);
});
test('earlier snapshots remain readable',()=>{
  const old={overlays:{}};
  assert.equal(chartMap(old),old);
});
