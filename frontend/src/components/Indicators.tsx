import { useEffect, useRef, useState } from 'react';
import { Plus, X, ChartNoAxesCombined } from 'lucide-react';
import { indicators, isStudy, studyKinds, type Study } from '../chart/indicators';

const key = 'pulsewave.studies.v1';

export function useStudies() {
  const [studies, setStudies] = useState<Study[]>(() => {
    try {
      const stored = JSON.parse(localStorage.getItem(key) || '[]');
      if (Array.isArray(stored)) return stored.filter(isStudy);
    } catch {
      /* optional browser storage */
    }
    return [];
  });
  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(studies));
    } catch {
      /* session only */
    }
  }, [studies]);
  return { studies, setStudies };
}

export function Indicators({
  studies,
  setStudies,
  bars,
}: ReturnType<typeof useStudies> & { bars: number }) {
  const [kind, setKind] = useState<Study['kind']>('EMA');
  const [period, setPeriod] = useState('9');
  const dialog = useRef<HTMLDialogElement>(null);
  const update = (i: number, patch: Partial<Study>) =>
    setStudies(studies.map((s, j) => (j === i ? { ...s, ...patch } : s)));
  const add = () => {
    const study = {
      kind,
      period: Number(period),
      visible: true,
      color: studies.some((s) => s.color === indicators[kind].color) ? '#fb7185' : indicators[kind].color,
    };
    if (!isStudy(study)) return;
    setStudies([...studies, study]);
    if (kind === 'EMA' && period === '9') setPeriod('21');
  };
  return (
    <>
      <button
        type="button"
        id="studies"
        onClick={() => dialog.current?.showModal()}
        className="flex items-center gap-1 rounded border border-slate-700 px-2 py-1 text-xs text-sky-300 hover:bg-slate-800"
      >
        <ChartNoAxesCombined size={14} /> Indicators {studies.filter((s) => s.visible).length || ''}
      </button>
      <dialog
        ref={dialog}
        aria-label="Chart indicators"
        className="m-auto w-[390px] rounded-xl border border-slate-700 bg-[#151821] p-5 text-xs text-slate-200 shadow-xl backdrop:bg-black/35"
      >
        <div className="mb-2 flex items-center justify-between">
          <strong className="text-sm">Chart indicators</strong>
          <button onClick={() => dialog.current?.close()} aria-label="Close indicators">
            <X size={18} />
          </button>
        </div>
        <p className="mb-4 text-slate-400">
          Uses the {bars} published bars. These settings only change the chart.
        </p>
        <form
          className="flex items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            add();
          }}
        >
          <select
            aria-label="Indicator"
            className="rounded bg-slate-800 p-2"
            value={kind}
            onChange={(e) => {
              const k = e.target.value as Study['kind'];
              setKind(k);
              setPeriod(String(indicators[k].period));
            }}
          >
            {studyKinds.map((k) => (
              <option key={k} value={k} title={indicators[k].name}>
                {k}
              </option>
            ))}
          </select>
          <input
            type="number"
            aria-label="Period"
            required
            min={2}
            max={500}
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            className="w-20 rounded bg-slate-800 p-2"
          />
          <button className="flex items-center gap-1 rounded bg-sky-400 px-3 py-2 font-medium text-slate-950">
            <Plus size={14} />
            Add
          </button>
        </form>
        <div className="mt-4 max-h-64 overflow-y-auto">
          {studies.map((s, i) => (
            <div key={i} className="flex items-center gap-3 border-t border-slate-700 py-3">
              <label className="flex flex-1 items-center gap-2">
                <input
                  type="checkbox"
                  checked={s.visible}
                  onChange={() => update(i, { visible: !s.visible })}
                />
                {s.kind} {s.period}
              </label>
              {bars < s.period + Number(s.kind === 'RSI') && (
                <span className="text-amber-300">Too few bars</span>
              )}
              <input
                type="color"
                className="w-7"
                aria-label={s.kind + ' color'}
                value={s.color}
                onChange={(e) => update(i, { color: e.target.value })}
              />
              <button
                aria-label={'Remove ' + s.kind + ' ' + s.period}
                onClick={() => setStudies(studies.filter((_, j) => i !== j))}
              >
                <X size={15} />
              </button>
            </div>
          ))}
        </div>
        <div className="mt-4 flex items-center justify-between">
          <button className="text-slate-400" onClick={() => setStudies([])}>
            Clear custom indicators
          </button>
          <button className="rounded bg-slate-700 px-3 py-2" onClick={() => dialog.current?.close()}>
            Done
          </button>
        </div>
      </dialog>
    </>
  );
}
