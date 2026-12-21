import { useEffect, useImperativeHandle, useMemo, useRef, useState, type Ref } from 'react';
import { ChartNoAxesCombined, ChevronDown, Eye, EyeOff, Plus, Search, Trash2, X } from 'lucide-react';
import type { TimeframeDataset, CandlePoint } from '../types';
import {
  compute,
  defaults,
  indicators,
  isStudy,
  separate,
  studyKinds,
  studyLabel,
  type Kind,
  type Study,
} from '../chart/indicators';
import type { RenderStudy } from '../chart/layers';
import type { Cursor } from './ChartNavigation';

const key = 'pulsewave.studies.v2';
export function useStudies(frame: Pick<TimeframeDataset,'candles'> & Partial<Pick<TimeframeDataset,'packages'>> | null) {
  const [studies, setStudies] = useState<Study[]>(() => {
    const volume = defaults('Volume');
    try {
      const stored = localStorage.getItem(key);
      const list = JSON.parse(stored ?? localStorage.getItem('pulsewave.studies.v1') ?? '[]');
      if (Array.isArray(list)) return [...(stored ? [] : [volume]), ...list.filter(isStudy)];
    } catch {
      /* session only */
    }
    return [volume];
  });
  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(studies));
    } catch {
      /* session only */
    }
  }, [studies]);
  const layers = useMemo<RenderStudy[]>(
    () =>
      studies.map((study) => {
        const plots =
          frame && study.visible
            ? compute(frame.candles, study, frame.packages?.pkg6_relative_strength.overlays.rs_line)
            : [];
        const missing = plots.filter((p) => !p.values.some(Number.isFinite));
        const warning = !missing.length
          ? undefined
          : study.kind === 'AVWAP'
            ? 'Choose a date within this chart with volume'
            : study.kind === 'RS'
              ? 'SPY comparison unavailable'
              : 'Too few bars for ' + missing.map((p) => p.name).join(', ');
        return { study, plots, warning };
      }),
    [frame, studies],
  );
  const update = (index: number, s: Study) =>
    setStudies((prev) => prev.map((old, i) => (i === index ? s : old)));
  return { layers, setStudies, update };
}
type Model = ReturnType<typeof useStudies>;
const notes: Partial<Record<Kind, string>> = {
  AVWAP:
    'Bar estimate using (high + low + close) / 3 weighted by volume, from the first bar dated on or after your anchor. Weekly uses whole weekly bars.',
  Ichimoku:
    'Conversion and base lines with projected spans, clipped to published dates. No lagging line.',
  RS: 'Price relative to SPY, indexed to 100 at the Package 6 baseline.',
  OBV: 'Cumulative signed volume, starting at zero on the first loaded bar.',
  MACD: 'Fast and slow EMAs, signal EMA and a positive / negative histogram.',
  ADX: 'Wilder smoothing with positive and negative directional movement.',
};
function Settings({
  study: s,
  bars,
  save,
}: {
  study: Study;
  bars: CandlePoint[];
  save: (s: Study) => void;
}) {
  const [draft, set] = useState(s);
  const patch = (v: Partial<Study>) => set((old) => ({ ...old, ...v }));
  const valid = isStudy(draft);
  const number = (
    field: 'period' | 'slow' | 'signal' | 'factor' | 'offset' | 'smooth',
    label: string,
  ) => {
    if (s[field] === undefined) return null;
    return (
      <label>
        {label}
        <input
          type="number"
          required
          min={field === 'factor' ? 0.1 : field === 'period' ? 2 : 1}
          max={field === 'factor' ? 100 : 500}
          step={field === 'factor' ? 0.1 : 1}
          value={draft[field] || ''}
          onChange={(e) => patch({ [field]: Number(e.target.value) })}
        />
      </label>
    );
  };
  const color = (field: 'color' | 'accent' | 'negative', title: string) =>
    draft[field] && (
      <label>
        {title}
        <input type="color" value={draft[field]} onChange={(e) => patch({ [field]: e.target.value })} />
      </label>
    );
  return (
    <form
      className="pw-settings"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) save({ ...draft, visible: s.visible });
      }}
    >
      {notes[s.kind] && <p>{notes[s.kind]}</p>}
      <div className="pw-fields">
        {!!s.period &&
          number(
            'period',
            (
              {
                MACD: 'Fast',
                ADX: 'DI period',
                Ichimoku: 'Conversion',
                StochRSI: 'RSI period',
              } as Partial<Record<Kind, string>>
            )[s.kind] ?? 'Period',
          )}
        {number('slow', s.kind === 'MACD' ? 'Slow' : s.kind === 'Ichimoku' ? 'Base' : 'Stoch period')}
        {number('smooth', 'Smooth K')}
        {number(
          'signal',
          s.kind === 'Ichimoku'
            ? 'Span B'
            : s.kind === 'StochRSI'
              ? 'Smooth D'
              : s.kind === 'ADX'
                ? 'ADX smoothing'
                : 'Signal',
        )}
        {number('factor', s.kind === 'BB' ? 'Std deviations' : 'Multiplier')}
        {number('offset', 'Displacement')}
        {s.kind === 'AVWAP' && (
          <label className="col-span-2">
            Anchor date
            <input
              required
              type="date"
              value={draft.anchor}
              min={bars[0]?.time}
              max={bars.at(-1)?.time}
              onChange={(e) => patch({ anchor: e.target.value })}
            />
          </label>
        )}
        {s.kind === 'Volume' && (
          <label>
            Position
            <select
              aria-label="Position"
              value={draft.separate ? 'pane' : 'price'}
              onChange={(e) => patch({ separate: e.target.value === 'pane' })}
            >
              <option value="price">Overlay</option>
              <option value="pane">Pane</option>
            </select>
          </label>
        )}
        {s.kind === 'RSI' && (
          <label>
            Initialization
            <select
              value={draft.wilder ? 'wilder' : 'legacy'}
              onChange={(e) => patch({ wilder: e.target.value === 'wilder' })}
            >
              <option value="wilder">Wilder</option>
              <option value="legacy">Phase 2A</option>
            </select>
          </label>
        )}
        {s.kind !== 'Volume' && (
          <label>
            Line width
            <select
              aria-label="Line width"
              value={draft.width ?? 1}
              onChange={(e) => patch({ width: Number(e.target.value) as Study['width'] })}
            >
              {[0.5, 1, 1.5, 2, 3, 4].map((w) => (
                <option key={w} value={w}>
                  {w} px
                </option>
              ))}
            </select>
          </label>
        )}
        {s.kind !== 'Volume' && (
          <label>
            Line type
            <select
              aria-label="Line type"
              value={draft.style ?? 'solid'}
              onChange={(e) => patch({ style: e.target.value as Study['style'] })}
            >
              <option value="solid">Solid</option>
              <option value="dashed">Dashed</option>
              <option value="dotted">Dotted</option>
            </select>
          </label>
        )}
        {color('color', s.kind === 'Volume' || s.kind === 'Supertrend' ? 'Up' : 'Primary')}
        {color(
          'accent',
          s.kind === 'ADX'
            ? '+DI'
            : s.kind === 'Ichimoku'
              ? 'Base line'
              : s.kind === 'StochRSI'
                ? 'D line'
                : 'Signal line',
        )}
        {color('negative', s.kind === 'ADX' ? '−DI' : s.kind === 'Ichimoku' ? 'Span B' : 'Down')}
      </div>
      <div className="flex items-center gap-3 mb-3">
        <label htmlFor="study-opacity">Opacity</label>
        <input
          className="flex-1 min-w-0 accent-emerald-400"
          id="study-opacity"
          type="range"
          min="0"
          max="100"
          step="5"
          value={draft.opacity ?? 100}
          onChange={(e) => patch({ opacity: Number(e.target.value) })}
        />
        <output className="font-mono-num text-right w-10">{draft.opacity ?? 100}%</output>
        <svg width="60" height="16" aria-label="Style preview">
          <path
            d="M0 8H60"
            stroke={draft.color}
            strokeOpacity={(draft.opacity ?? 100) / 100}
            strokeWidth={s.kind === 'Volume' ? 8 : (draft.width ?? 1)}
            strokeDasharray={
              draft.style === 'dashed' ? '6 4' : draft.style === 'dotted' ? '1 3' : undefined
            }
          />
        </svg>
      </div>
      {!valid && (
        <p className="text-amber-300">
          {s.kind === 'MACD' && draft.period >= draft.slow!
            ? 'Fast must be shorter than slow.'
            : 'Check input values.'}
        </p>
      )}
      <div className="flex justify-between items-center">
        <button type="button" onClick={() => set(defaults(s.kind, bars[0]?.time))}>
          Reset settings
        </button>
        <button disabled={!valid} className="pw-apply">
          Apply
        </button>
      </div>
    </form>
  );
}

export function Indicators({ layers, setStudies, update, bars }: Model & { bars: CandlePoint[] }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [query, search] = useState('');
  const [active, edit] = useState<number | null>(null);
  const results = studyKinds.filter((kind) =>
    [kind, ...indicators[kind]].join(' ').toLowerCase().includes(query.trim().toLowerCase()),
  );
  function select(index: number) {
    edit(index);
    requestAnimationFrame(() =>
      dialog.current?.querySelector('#study-' + index)?.scrollIntoView({ block: 'nearest' }),
    );
  }
  function add(kind: Kind) {
    const s = defaults(kind, bars[0]?.time);
    const count = layers.filter((l) => l.study.kind === kind).length;
    if (count && kind === 'EMA') s.period = 21;
    if (count) s.color = ['#fb7185', '#facc15', '#22d3ee'][(count - 1) % 3];
    setStudies((prev) => [...prev, s]);
    select(layers.length);
  }
  const visible = layers.filter((l) => l.study.visible).length;
  return (
    <>
      <button
        type="button"
        id="studies"
        onClick={() => {
          search('');
          edit(null);
          dialog.current?.showModal();
          dialog.current?.querySelector('input')?.focus();
        }}
        className="flex items-center gap-1 rounded border border-slate-700 px-2 py-1 text-xs text-sky-300 hover:bg-slate-800 cursor-pointer"
      >
        <ChartNoAxesCombined size={14} /> Indicators {visible || ''}
      </button>
      <dialog ref={dialog} className="pw-library" aria-label="Chart indicators">
        <header>
          <ChartNoAxesCombined className="text-emerald-400" size={21} />
          <strong>Indicators</strong>
          <span className="ml-auto text-xs text-slate-400">{bars.length} bars</span>
          <button aria-label="Close indicators" onClick={() => dialog.current?.close()}>
            <X size={18} />
          </button>
        </header>
        <div className="pw-columns">
          <div className="pw-picker">
            <label className="pw-search">
              <Search size={15} />
              <input
                type="search"
                aria-label="Search indicators"
                placeholder="Search name or category"
                value={query}
                onChange={(e) => search(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && results.length === 1) add(results[0]);
                }}
              />
            </label>
            <div className="overflow-auto">
              {results.map((kind) => (
                <button
                  className="pw-option"
                  key={kind}
                  onClick={() => add(kind)}
                  aria-label={'Add ' + kind}
                >
                  <strong>{kind}</strong>
                  <small>{indicators[kind][0]}</small>
                  <Plus size={15} />
                </button>
              ))}
              {!results.length && <p className="p-4 text-slate-400">No matching indicators</p>}
            </div>
          </div>
          <div className="pw-list">
            <h3>
              On chart <span>{layers.length}</span>
            </h3>
            {!layers.length && (
              <p className="text-slate-400 px-4">Choose an indicator to add it here.</p>
            )}
            {layers.map(({ study: s, warning }, i) => (
              <div id={'study-' + i} key={i} className="pw-entry">
                <div className="pw-row">
                  <button
                    className="flex-1 min-w-0"
                    aria-expanded={active === i}
                    onClick={() => (active === i ? edit(null) : select(i))}
                  >
                    <span className="size-2 rounded-full shrink-0" style={{ background: s.color }} />
                    <span className={'truncate ' + (s.visible ? '' : 'text-slate-500')}>
                      {studyLabel(s)}
                    </span>
                    <small>{separate(s) ? 'Pane' : 'Price'}</small>
                    <ChevronDown size={13} className={active === i ? 'rotate-180' : ''} />
                  </button>
                  <button
                    aria-label={(s.visible ? 'Hide ' : 'Show ') + studyLabel(s)}
                    onClick={() => update(i, { ...s, visible: !s.visible })}
                  >
                    {s.visible ? <Eye size={15} /> : <EyeOff size={15} />}
                  </button>
                  <button
                    aria-label={'Remove ' + studyLabel(s)}
                    onClick={() => {
                      edit(null);
                      setStudies((prev) => prev.filter((_, j) => i !== j));
                    }}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
                {warning && <p className="text-amber-300 pb-2 px-3 text-[11px]">{warning}</p>}
                {active === i && (
                  <Settings
                    key={studyLabel(s)}
                    study={s}
                    bars={bars}
                    save={(next) => {
                      update(i, next);
                      edit(null);
                    }}
                  />
                )}
              </div>
            ))}
          </div>
        </div>
        <footer>
          <span>Saved in this browser. Package rules stay unchanged.</span>
          <button
            className="pw-apply"
            onClick={() => {
              const form = dialog.current?.querySelector('form');
              if (form) {
                if (!form.reportValidity() || form.querySelector('button:disabled')) return;
                form.requestSubmit();
              }
              dialog.current?.close();
            }}
          >
            Done
          </button>
        </footer>
      </dialog>
    </>
  );
}

export function StudyReadout({
  layers,
  update,
  cursor,
}: Pick<Model, 'layers' | 'update'> & { cursor: Ref<Cursor> }) {
  const [index, hover] = useState<number | null>(null);
  useImperativeHandle(cursor, () => hover, []);
  if (!layers.some((l) => l.study.visible)) return null;
  return (
    <div className="flex gap-3 border-b border-slate-800 px-3 py-1 text-[11px] overflow-x-auto shrink-0">
      {layers.map(({ study: s, plots, warning }, i) => {
        if (!s.visible) return null;
        const values = plots.map((p) => p.values[index ?? p.values.length - 1]);
        const format = (x: number) =>
          !Number.isFinite(x)
            ? '—'
            : Math.abs(x) >= 100000
              ? x.toLocaleString('en-US', { notation: 'compact', maximumFractionDigits: 2 })
              : x.toFixed(2);
        return (
          <button
            key={i}
            className="whitespace-nowrap cursor-pointer hover:underline"
            style={{ color: s.color }}
            title={
              warning ??
              'Click to hide · ' + plots.map((p, j) => p.name + ' ' + format(values[j])).join(' · ')
            }
            onClick={() => update(i, { ...s, visible: false })}
          >
            ● {studyLabel(s)}{' '}
            <span className={warning ? 'text-amber-300' : 'text-slate-300 font-mono-num'}>
              {warning ??
                plots.map((plot, j) => (
                  <span
                    key={plot.name}
                    title={plot.name}
                    style={{
                      color: j
                        ? (plot.colors?.[index ?? plot.values.length - 1] ?? plot.color)
                        : undefined,
                    }}
                  >
                    {j > 0 ? '  ' : ''}
                    {format(values[j])}
                  </span>
                ))}
            </span>
          </button>
        );
      })}
    </div>
  );
}
