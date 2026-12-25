import type { MacroWavePoint, PackageVariantData, WaveCycleItem } from '../types';

export interface WaveCount {
  version: string;
  asof: string;
  label: string;
  direction?: 'up' | 'down';
  status: 'competing' | 'candidate' | 'subdivided' | 'unresolved';
  reason: string;
  matched: number;
  legs: number;
  alignment?: string;
  forms: string[];
  anchors: (MacroWavePoint & {
    confirmed: string;
    session?: string;
    child?: { kind?: string; reason?: string };
  })[];
}

export type WaveMap = WaveCount & {
  cycles: WaveCycleItem[];
  daily_move?: { label: string; reason: string; points: MacroWavePoint[] } | null;
};

export const stage = {
  competing: 'Competing',
  candidate: 'Outline only',
  subdivided: 'Subdivided',
  unresolved: 'Unresolved',
};

export function boundary(c: WaveCount) {
  if (c.legs !== 3 || !c.forms.includes('impulse')) return;
  return c.anchors[1];
}

export function explain(c: WaveCount) {
  const p = boundary(c);
  if (p) return 'Wave 4 must stay ' + (c.direction === 'down' ? 'below' : 'above') +
    ' $' + p.price.toFixed(2) + ' for the standard impulse to survive.';
  if (c.reason) return c.reason;
  if (c.status === 'competing') return 'The same pivots fit multiple counts. A later turn may separate them.';
  if (c.status === 'unresolved') return 'Waiting for a count that covers the whole move.';
  return c.status === 'subdivided' ? 'Every leg has a matching daily subdivision.' :
    'The weekly outline is possible. Some daily subdivisions remain unverified.';
}

// Count mode can never inherit orders, targets or markers from the legacy replay.
export function chartMap(v: PackageVariantData): PackageVariantData {
  const map = v.wave_map;
  if (!map) return v;
  const p = boundary(map);
  const cycles = map.cycles.map(c => {
    if (c.status !== 'active' || !map.daily_move) return c;
    const fixed = c.macro_points?.filter(p=>p.anchor !== 'developing') ?? [];
    return { ...c, macro_points: [...fixed, ...map.daily_move.points], end_date: map.daily_move.points.at(-1)!.time };
  });
  return {
    ...v,
    backtest: undefined,
    trade_plan: undefined,
    wave_history: [...map.cycles].reverse(),
    overlays: {
      wave_cycles: cycles,
      ema_50: v.overlays.ema_50,
      ema_200: v.overlays.ema_200,
      price_lines: p ? [{
        title: 'W4 overlap', start_time: map.cycles.at(-1)?.macro_points?.[3]?.time,
        price: p.price, color: '#fbbf24', lineStyle: 'dashed',
      }] : [],
    },
  };
}
