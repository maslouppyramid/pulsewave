import { boundary, explain, stage, type WaveMap } from '../chart/waveMap';
import type { WaveCycleItem } from '../types';

const price = (n: number) => '$' + n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
const short = (label: string) => label || '·';

export function WaveCountPanel({ map, ticker, daily, selected, select }: {
  map: WaveMap; ticker: string; daily: boolean; selected: number | null; select: (c: WaveCycleItem) => void;
}) {
  const last = map.anchors.at(-1);
  const alternative = boundary(map);
  const past = map.cycles.filter(c => c.status !== 'active').reverse();
  return (
    <section data-testid="wave-map" className="space-y-4 text-xs leading-relaxed text-slate-300">
      <div className="space-y-1.5">
        <div className="flex items-center justify-between gap-2 text-[11px] uppercase tracking-wider text-slate-400">
          <span>{ticker} · Week of {map.asof}</span>
          <span className={map.status === 'subdivided' ? 'text-emerald-300' : 'text-amber-300'}>{stage[map.status]}</span>
        </div>
        <h2 className="text-lg text-white font-semibold">{map.label}{map.direction && (map.direction === 'up' ? ' ↑' : ' ↓')}</h2>
        {alternative && <p>{map.direction === 'down'
          ? 'The low could end a correction. It could also be Wave 3 down, followed by a rebound and another decline.'
          : 'The high could end a corrective rally. It could also be Wave 3 up, followed by a pullback and another advance.'}</p>}
        <p className="text-sky-200">{explain(map)}</p>
        {last && <p className="text-slate-400">The last {last.kind} at {price(last.price)} was recognized on {last.confirmed}. The dashed tail is still developing.</p>}
      </div>
      {daily && map.daily_move && <div className="border-l-2 border-sky-400 pl-3">
        <h3 className="font-semibold text-sky-200">Daily since {last?.session} · {map.daily_move.label}</h3>
        <p>{map.daily_move.reason || 'The small d labels follow the developing daily move from the last weekly turn.'}</p>
      </div>}
      {map.legs > 0 && <>
        <section className="rounded-lg border border-[#30394c] bg-[#10141e] px-3 py-2">
          <div className="grid grid-cols-[1fr_2fr_2fr_2fr] gap-1 text-[10px] uppercase text-slate-400">
            <span>Turn</span><span>Week end</span><span>Session</span><span className="text-right">Price</span>
          </div>
          {map.anchors.map(p => <div key={p.time} className="grid grid-cols-[1fr_2fr_2fr_2fr] gap-1 border-t border-[#252a38] py-1.5 tabular-nums text-[11px]" title={'Weekly confirmation ' + p.confirmed}>
            <b className="text-sky-300">{short(p.label)}</b><span>{p.time}</span><span>{p.session || '—'}</span>
            <span className="text-right text-white">{price(p.price)}</span>
          </div>)}
        </section>
        <section className="space-y-2">
          <h3 className="font-semibold text-white">Daily subdivisions · {map.matched} of {map.legs} legs fit</h3>
          {map.alignment ? <p>{map.alignment}.</p> : map.anchors.slice(1).map((p,i) =>
            <div key={p.time} className="flex gap-2">
              <b className="shrink-0 text-slate-400">{p.label || 'Leg ' + (i+1)}</b>
              <span className={p.child?.kind ? 'text-emerald-300' : ''}>
                {p.child?.reason || (p.child?.kind === 'impulse' ? 'Five-wave subdivision' : 'Three-wave subdivision')}
              </span>
            </div>)}
          <p className="text-slate-400">{daily ? 'Labels on daily candles use the same weekly turns. Later sessions cannot confirm a new weekly turn yet.' :
            'Switch to Daily for the smaller moves inside each weekly leg.'} The count describes price structure. It has no entry order or tested win rate.</p>
        </section>
      </>}
      {!!past.length && <details className="border-t border-[#30394c] pt-3">
        <summary className="cursor-pointer text-sky-300">Earlier weekly paths ({past.length})</summary>
        <p className="mt-2 text-slate-400">Reconstructed at this cutoff. Select a path to inspect it.</p>
        {past.map(c => <button key={c.cycle_id} onClick={() => select(c)} type="button" aria-pressed={selected === c.cycle_id}
          className="block w-full border-b border-[#252a38] py-2 text-left hover:text-white aria-pressed:text-emerald-300">
          <span className="block">{c.start_date} → {c.end_date} · {c.label}</span>
          <span className="text-[11px]">{c.macro_points?.map(p=>price(p.price)).join(' → ')}</span>
          {c.kind === 'unresolved' && <span className="block text-slate-400">{c.fib_summary}</span>}
        </button>)}
      </details>}
    </section>
  );
}
