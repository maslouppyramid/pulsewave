import type { SubwaveLeg, WaveCycleItem } from '../types';

// An index always refers to the original path, even when the viewport is clipped.
function partition(path: number[], start: number, end: number, size: number) {
  return path.length === size + 1 && path[0] === start && path.at(-1) === end &&
    path.every((j, i) => Number.isInteger(j) && (!i || j > path[i - 1]));
}

export function subcount(leg: SubwaveLeg) {
  const count = leg.subdivision;
  const expected = leg.is_motive ? ['1', '2', '3', '4', '5'] : ['a', 'b', 'c'];
  const path = count?.indices ?? leg.points.map((_, i) => i);
  if (count && (count.reason || !count.indices || count.kind !== (leg.is_motive ? 'impulse' : 'abc'))) return null;
  if (!partition(path, 0, leg.points.length - 1, expected.length) ||
      !leg.points[0].is_vertex || !leg.points.at(-1)?.is_vertex ||
      !leg.points.slice(1, -1).every((p, i) => !p.is_vertex && p.label === (expected[path.indexOf(i + 1) - 1] ?? '')))
    return null;
  return expected;
}

export function childAt(leg: SubwaveLeg, part: number) {
  const indices = leg.subdivision?.indices;
  const child = leg.subdivision?.children?.find(c => c.part === part);
  if (!indices || !child?.indices || child.reason || part < 1 || part >= indices.length) return;
  const impulse = part % 2 === 1;
  const marks = impulse ? ['i','ii','iii','iv','v'] : ['a','b','c'];
  if (child.kind !== (impulse ? 'impulse' : 'abc') ||
      !partition(child.indices, indices[part-1], indices[part], marks.length)) return;
  return { indices: child.indices, marks, impulse };
}

const types: Record<string, string> = {
  advance_1: 'Rally (I)',
  advance_3: 'A–B–C ↑',
  impulse_5: 'Impulse I–V',
  correction_1: 'Decline [A]',
  correction_abc: 'A–B–C ↓',
  complex_wxy: 'W–X–Y',
  failed_w1: 'Failed (I)',
  unresolved: 'Unresolved',
};

export function cycleName(c: WaveCycleItem) {
  return 'C' + c.cycle_id + ' · ' + (types[c.kind] || c.label || c.kind);
}

export function parentFlag(c: WaveCycleItem) {
  return c.status === 'invalidated' ? '✕' : c.kind === 'unresolved' ? '?' : '';
}

export function legSummary(leg: SubwaveLeg) {
  const count = subcount(leg);
  if (count) return (count.length === 5 ? '1–5' : 'a–b–c') + ' candidate';
  return 'Unresolved';
}

export function visibleCycles(cycles: WaveCycleItem[], past: boolean, isolated: number | null) {
  if (past) return cycles;
  return cycles
    .filter((c) => c.status === 'active' || c.cycle_id === isolated)
    .map((c) => ({ ...c, lead_in: undefined }));
}

// Describe the entire interval, so a crosshair need not hit a tiny pivot.
// On a shared boundary prefer the ending leg, unless a cycle is isolated.
export function waveAt(cycles: WaveCycleItem[], day: string, isolated: number | null) {
  const inside = (c: WaveCycleItem) => c.start_date <= day && day <= c.end_date;
  const cycle = cycles.find((c) => c.cycle_id === isolated && inside(c)) ?? cycles.find(inside);
  if (!cycle) {
    const link = cycles.find((c) => c.lead_in?.length && c.lead_in[0].time <= day && day < c.start_date);
    return link ? 'Link to C' + link.cycle_id + ' · No wave count' : 'No wave count on this bar';
  }
  const title = cycle.label ? 'C' + cycle.cycle_id + ' · ' + cycle.label : cycleName(cycle);
  if (cycle.kind === 'unresolved' && cycle.fib_summary) return title + ' · ' + cycle.fib_summary;
  const points = cycle.macro_points ?? [];
  const end = points.find((p, i) => i > 0 && p.time >= day);
  const wick = cycle.context_points?.some((p) => p.time === day) ? ' · Separate wick' : '';
  if (!end || end.anchor === 'developing') return title + ' · Developing' + wick;
  const macro = title.endsWith(' ' + end.label) ? title : title + ' · ' + end.label;
  const leg = cycle.subwaves?.find((l) => l.points.at(-1)?.time === end.time);
  if (!leg) return macro + ' · Macro only' + wick;
  if (day <= leg.points[0].time) return macro + ' · Start · ' + legSummary(leg) + wick;
  const i = leg.points.findIndex((p) => p.time >= day);
  const count = subcount(leg);
  if (!count) return macro + ' · Unresolved · ' + (leg.subdivision?.reason ?? 'No complete subdivision') + wick;
  const path = leg.subdivision?.indices ?? leg.points.map((_,j) => j);
  const part = path.findIndex((j,k) => k > 0 && j >= i);
  if (part < 1) return macro + wick;
  const child = childAt(leg, part);
  const why = leg.subdivision?.children?.find(c => c.part === part)?.reason;
  const endHere = leg.points[path[part]].time === day;
  const finer = child?.indices.findIndex((j,k) => k > 0 && j >= i);
  const detail = child && finer && finer > 0 ? ' · Inside ' + count[part-1] + '.' + child.marks[finer-1]
    : why ? ' · Smaller count unresolved · ' + why : '';
  return macro + ' · ' + legSummary(leg) + ' · Wave ' + count[part - 1] + parentFlag(cycle)
    + (endHere ? ' ends here' : '') + detail + wick;
}
