import { PenButton, PenSettings, penOf, readPen, penKey, type Pen } from './PenSettings';
import { useEffect, useImperativeHandle, useRef, useState, type Ref, type PointerEvent } from 'react';
import {
  MousePointer2,
  Slash,
  MoveUpRight,
  Minus,
  MoveVertical,
  ChartNoAxesCombined,
  Square,
  ChartNoAxesGantt,
  ChartSpline,
  Ruler,
  Type,
  TrendingUp,
  TrendingDown,
  Magnet,
  Undo2,
  Redo2,
  Eye,
  EyeOff,
  Lock,
  Unlock,
  Trash2,
  X,
  Pencil,
  List,
} from 'lucide-react';
import type { DrawingBar } from '../chart/drawings';
import {
  observeChart,
  tools,
  project,
  translate,
  validDrawing,
  type Tool,
  type Drawing,
  type Anchor,
  type Attach,
  type View,
  type XY,
} from '../chart/drawings';
import { DrawingShape } from './DrawingShape';

const icons = {
  trend: Slash,
  ray: MoveUpRight,
  horizontal: Minus,
  vertical: MoveVertical,
  channel: ChartNoAxesCombined,
  box: Square,
  fib: ChartNoAxesGantt,
  extension: ChartSpline,
  ruler: Ruler,
  text: Type,
  long: TrendingUp,
  short: TrendingDown,
};

type Drag = { start: XY; source?: Drawing; handle?: number; pointer: number };
type Props = { attach: Ref<Attach>; bars: DrawingBar[]; storage: string; busy: boolean };
const distance = (p: XY, q: XY) => Math.hypot(p.x - q.x, p.y - q.y);
function read(key: string): Drawing[] {
  try {
    const data = JSON.parse(localStorage.getItem(key) ?? '[]');
    if (Array.isArray(data)) return data.filter(validDrawing);
  } catch {
    /* storage optional */
  }
  return [];
}
function invalid(tool: Tool, points: Anchor[]) {
  const [a, b, c] = points;
  if (!b) return '';
  if (a.date === b.date && ['fib', 'box', 'channel'].includes(tool))
    return 'Choose a different end date';
  if (tool === 'long' || tool === 'short') {
    const sign = tool === 'long' ? 1 : -1;
    if (c && a.date === c.date) return 'Choose a different end date';
    if ((a.price - b.price) * sign <= 0)
      return 'Stop must be ' + (sign === 1 ? 'below' : 'above') + ' entry';
    if (c && (c.price - a.price) * sign <= 0)
      return 'Target must be ' + (sign === 1 ? 'above' : 'below') + ' entry';
  }
  return '';
}
function promptFor(tool: Tool, n: number) {
  if (tool === 'long' || tool === 'short')
    return ['Set entry', 'Set stop', 'Set target and end date'][n];
  if (tool === 'channel') return ['Start channel', 'Set direction', 'Place parallel edge'][n];
  if (tool === 'extension') return ['Start swing', 'End swing', 'Set projection origin'][n];
  return tools[tool][1] === 1 ? 'Click to place' : n ? 'Set end point' : 'Click or drag to start';
}

export function DrawingTools({ attach, bars, storage, busy }: Props) {
  const [view, setView] = useState<View>();
  useImperativeHandle(attach, () => (chart, series) => observeChart(chart, series, setView), []);
  const [items, setItems] = useState(() => read(storage));
  const before = useRef<Drawing[][]>([]),
    after = useRef<Drawing[][]>([]);
  const [tool, setTool] = useState<Tool | null>(null),
    [pending, setPending] = useState<Anchor[]>([]);
  const [preview, show] = useState<Anchor | null>(null),
    [moving, move] = useState<Drawing | null>(null);
  const [selected, select] = useState<string | null>(null),
    [hidden, hide] = useState(false),
    [magnet, snap] = useState(false);
  const [list, setList] = useState(false),
    [warning, warn] = useState(''),
    [failed, setFailed] = useState(false);
  const [pen, setPen] = useState(() => readPen('trend'));
  const [editing, edit] = useState<Pen | null>(null);
  const [note, write] = useState<Drawing | null>(null);
  const drag = useRef<Drag | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const focused = items.find((d) => d.id === selected);
  const map = view ? project(view, bars) : null;
  function store(next: Drawing[]) {
    setItems(next);
    try {
      localStorage.setItem(storage, JSON.stringify(next));
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }
  function commit(next: Drawing[]) {
    before.current = [...before.current.slice(-49), items];
    after.current = [];
    store(next);
  }
  function update(d: Drawing) {
    commit(items.map((item) => (item.id === d.id ? d : item)));
  }
  function cancel() {
    edit(null);
    drag.current = null;
    setTool(null);
    setPending([]);
    show(null);
    move(null);
    select(null);
    setList(false);
    warn('');
  }
  function step(redo = false) {
    const stack = redo ? after : before,
      other = redo ? before : after;
    const next = stack.current.pop();
    if (!next) return;
    other.current.push(items);
    store(next);
    cancel();
  }
  function remove() {
    if (focused && !focused.locked) {
      commit(items.filter((item) => item !== focused));
      cancel();
    }
  }
  useEffect(() => {
    if (busy) cancel();
  }, [busy]);
  useEffect(() => {
    if (note && !dialog.current?.open) dialog.current?.showModal();
  }, [note]);
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (
        document.querySelector('dialog[open]') ||
        (e.key !== 'Escape' &&
          e.target instanceof HTMLElement &&
          e.target.closest('input,textarea,select,[contenteditable=true]'))
      )
        return;
      if (editing) {
        if (e.key === 'Escape') {
          e.preventDefault();
          e.stopPropagation();
          edit(null);
        }
        return;
      }
      if (e.key === 'Escape' && (tool || selected || list)) {
        e.preventDefault();
        e.stopPropagation();
        cancel();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        step(e.shiftKey);
      } else if ((e.key === 'Delete' || e.key === 'Backspace') && focused) {
        e.preventDefault();
        remove();
      }
    }
    window.addEventListener('keydown', key, true);
    return () => window.removeEventListener('keydown', key, true);
  });
  useEffect(() => {
    if (!selected) return;
    function outside(e: globalThis.PointerEvent) {
      if (e.target instanceof Element && e.target.closest('.tv-lightweight-charts')) cancel();
    }
    window.addEventListener('pointerdown', outside, true);
    return () => window.removeEventListener('pointerdown', outside, true);
  }, [selected]);
  function start(kind: Tool | null) {
    cancel();
    hide(false);
    if (kind) setPen(readPen(kind));
    setTool(kind);
  }
  function place(points: Anchor[]) {
    if (!tool) return;
    const problem = invalid(tool, points);
    if (problem) {
      if (!pending.length) setPending(points.slice(0, -1));
      warn(problem);
      return;
    }
    warn('');
    if (points.length < tools[tool][1]) {
      setPending(points);
      show(null);
      return;
    }
    if (tool === 'long' || tool === 'short') points[1] = { ...points[1], date: points[0].date };
    const item: Drawing = { tool, points, ...pen, id: crypto.randomUUID?.() ?? String(Date.now()) };
    cancel();
    if (tool === 'text') write(item);
    else {
      commit([...items, item]);
      select(item.id);
    }
  }
  function position(e: PointerEvent<SVGSVGElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    return { x: e.clientX - rect.left, y: e.clientY - rect.top };
  }
  function down(e: PointerEvent<SVGSVGElement>) {
    if (editing) {
      edit(null);
      return;
    }
    if (!map || e.button !== 0 || busy || drag.current) return;
    const el = e.target as SVGElement;
    const id = el.closest('[data-drawing]')?.getAttribute('data-drawing');
    const source = items.find((d) => d.id === id);
    if (!tool && !source) return;
    e.preventDefault();
    e.stopPropagation();
    setList(false);
    if (!tool && source) {
      warn('');
      select(source.id);
      if (source.locked) return;
    }
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = {
      start: position(e),
      source: tool ? undefined : source,
      pointer: e.pointerId,
      handle: el.dataset.handle === undefined ? undefined : Number(el.dataset.handle),
    };
  }
  function shifted(d: Drag, p: XY) {
    const source = d.source!;
    const to = map!.anchor(p, magnet);
    let points: Anchor[];
    if (d.handle !== undefined) points = source.points.map((a, i) => (i === d.handle ? to : a));
    else {
      const from = map!.anchor(d.start);
      const shift = map!.index(to.date) - map!.index(from.date);
      const log = !!view?.log && from.price > 0 && to.price > 0;
      points = translate(
        source.points,
        bars,
        shift,
        log ? to.price / from.price : to.price - from.price,
        log,
      );
    }
    if (source.tool === 'long' || source.tool === 'short')
      points[1] = { ...points[1], date: points[0].date };
    return { ...source, points };
  }
  function pointerMove(e: PointerEvent<SVGSVGElement>) {
    if (!map || busy) return;
    const d = drag.current,
      p = position(e);
    if (d && d.pointer !== e.pointerId) return;
    if (d?.source) {
      if (distance(p, d.start) > 2) move(shifted(d, p));
    } else if (tool) {
      if (d && tools[tool][1] > 1 && !pending.length && distance(p, d.start) > 5)
        setPending([map.anchor(d.start, magnet)]);
      show(map.anchor(p, magnet));
    }
  }
  function up(e: PointerEvent<SVGSVGElement>) {
    const d = drag.current;
    if (!map || !d || d.pointer !== e.pointerId) return;
    const p = position(e);
    drag.current = null;
    move(null);
    if (d.source) {
      if (distance(p, d.start) > 2) {
        const next = shifted(d, p),
          problem = invalid(next.tool, next.points);
        if (!problem) update(next);
        warn(problem);
      }
    } else if (tool) {
      const first =
        !pending.length && tools[tool][1] > 1 && distance(p, d.start) > 5
          ? [map.anchor(d.start, magnet)]
          : pending;
      place([...first, map.anchor(p, magnet)]);
    }
  }
  const cursor = map && preview ? map.screen(preview) : null;
  const draft = preview ? [...pending, preview] : pending;
  const barButton = (
    label: string,
    Icon: typeof Slash,
    fn: () => void,
    active = false,
    disabled = false,
  ) => (
    <button
      type="button"
      key={label}
      title={label}
      aria-label={label}
      aria-pressed={active}
      disabled={disabled}
      onClick={fn}
    >
      <Icon size={16} />
    </button>
  );
  const firstFuture = bars.findIndex((b) => !('open' in b));
  const edge = view && firstFuture >= 0 ? view.x0 + (firstFuture - 0.5) * view.dx : Infinity;
  const clipped = focused && map && focused.points.some((p) => map.index(p.date) < 0);
  return (
    <>
      <div className="pw-tools" aria-label="Drawing tools" role="toolbar">
        {barButton('Select and pan', MousePointer2, () => start(null), !tool)}
        {(Object.keys(tools) as Tool[]).map((t) =>
          barButton(tools[t][0], icons[t], () => start(tool === t ? null : t), tool === t, busy),
        )}
        <hr />
        {barButton('Snap to candle OHLC', Magnet, () => snap(!magnet), magnet)}
        {barButton('Undo drawing', Undo2, () => step(), false, !before.current.length)}
        {barButton('Redo drawing', Redo2, () => step(true), false, !after.current.length)}
        {barButton(
          hidden ? 'Show drawings' : 'Hide drawings',
          hidden ? EyeOff : Eye,
          () => {
            cancel();
            hide(!hidden);
          },
          hidden,
        )}
        {barButton(
          'Drawing list',
          List,
          () => {
            cancel();
            setList(!list);
          },
          list,
        )}
      </div>
      {view && map && !busy && !hidden && (
        <svg
          className={'pw-drawing-plane ' + (tool ? 'placing' : '')}
          width={view.width}
          height={view.height}
          style={{ left: 36 + view.left }}
          onPointerDown={down}
          onPointerMove={pointerMove}
          onPointerUp={up}
          onPointerCancel={cancel}
          onPointerLeave={() => {
            if (!drag.current) show(null);
          }}
        >
          {edge < view.width && (
            <g pointerEvents="none">
              <rect
                x={edge}
                width={view.width - edge}
                height={view.height}
                fill="#77aefa"
                opacity=".035"
              />
              <path
                d={`M${edge} 0 V${view.height}`}
                stroke="#95a9ce"
                strokeOpacity=".32"
                strokeDasharray="3 5"
              />
            </g>
          )}
          {items.map((item) => (
            <DrawingShape
              key={item.id}
              drawing={
                moving?.id === item.id
                  ? moving
                  : editing && focused === item
                    ? { ...item, ...editing }
                    : item
              }
              active={selected === item.id}
              bars={bars}
              view={view}
            />
          ))}
          {tool && draft.length > 0 && (
            <DrawingShape
              draft
              drawing={{ id: 'draft', tool, points: draft, ...(editing ?? pen) }}
              bars={bars}
              view={view}
              active
            />
          )}
          {tool && cursor && preview && (
            <g pointerEvents="none">
              <path
                d={`M0 ${cursor.y}H${view.width} M${cursor.x} 0V${view.height}`}
                fill="none"
                stroke="#94a3b8"
                strokeOpacity=".5"
                strokeDasharray="3 4"
              />
              <g
                transform={`translate(${Math.max(0, cursor.x + (cursor.x + 162 > view.width ? -158 : 12))},${cursor.y + 30 > view.height ? cursor.y - 30 : cursor.y + 10})`}
              >
                <rect
                  width="146"
                  height="21"
                  rx="4"
                  fill="#1d2939"
                  stroke={magnet ? '#34d399' : '#536480'}
                />
                <text x="7" y="14" fill="#e2e8f0" fontFamily="monospace" fontSize="11">
                  {preview.date} · {preview.price.toFixed(2)}
                </text>
              </g>
            </g>
          )}
        </svg>
      )}
      {list && (
        <div className="pw-objects">
          <div className="flex justify-between items-center p-2">
            Drawings · {items.length}
            {barButton('Close list', X, cancel)}
          </div>
          {!items.length && <p className="p-2 text-slate-400">No drawings on this chart.</p>}
          {items.map((d, i) => (
            <div className="flex items-center" key={d.id}>
              <button
                className="flex-1 text-left truncate"
                onClick={() => {
                  hide(false);
                  setList(false);
                  select(d.id);
                }}
              >
                {i + 1}. {d.note || tools[d.tool][0]}
              </button>
              {barButton(d.hidden ? 'Show drawing' : 'Hide drawing', d.hidden ? EyeOff : Eye, () =>
                update({ ...d, hidden: !d.hidden }),
              )}
              {barButton(d.locked ? 'Unlock' : 'Lock', d.locked ? Lock : Unlock, () =>
                update({ ...d, locked: !d.locked }),
              )}
            </div>
          ))}
        </div>
      )}
      {(tool || focused) && !moving && (
        <div
          className="pw-draw-options"
          style={{ '--available': (view?.height ?? 500) - 68 + 'px' } as React.CSSProperties}
        >
          <span>{tool ? tools[tool][0] : focused && tools[focused.tool][0]}</span>
          {tool && <span className="text-slate-400">{promptFor(tool, pending.length)}</span>}
          {!focused?.locked && (
            <PenButton
              pen={editing ?? focused ?? pen}
              onClick={() => edit(editing ? null : penOf(focused ?? pen))}
            />
          )}
          {editing && (tool || focused) && (
            <PenSettings
              pen={editing}
              tool={tool ?? focused!.tool}
              change={edit}
              cancel={() => edit(null)}
              apply={() => {
                if (focused) update({ ...focused, ...editing });
                setPen(editing);
                try {
                  localStorage.setItem(penKey(tool ?? focused!.tool), JSON.stringify(editing));
                } catch {
                  setFailed(true);
                }
                edit(null);
              }}
            />
          )}
          {focused && !editing && (
            <>
              {focused.tool === 'text' &&
                !focused.locked &&
                barButton('Edit text', Pencil, () => write(focused))}
              {barButton(
                focused.locked ? 'Unlock drawing' : 'Lock drawing',
                focused.locked ? Lock : Unlock,
                () => update({ ...focused, locked: !focused.locked }),
                !!focused.locked,
              )}
              {barButton(
                focused.hidden ? 'Show drawing' : 'Hide drawing',
                focused.hidden ? EyeOff : Eye,
                () => update({ ...focused, hidden: !focused.hidden }),
              )}
              {barButton('Delete drawing', Trash2, remove, false, !!focused.locked)}
            </>
          )}
          {barButton('Dismiss (Esc)', X, cancel)}
        </div>
      )}
      {(failed || warning || clipped) && (
        <div className="absolute bottom-8 left-12 pointer-events-none text-amber-300 bg-slate-950 px-2 py-1 text-xs z-20">
          {failed
            ? 'Storage unavailable · changes are temporary'
            : warning || 'Anchor outside loaded history'}
        </div>
      )}
      <dialog ref={dialog} className="pw-note" onClose={() => write(null)}>
        {note && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const value = String(new FormData(e.currentTarget).get('note')).trim();
              if (!value) return;
              const next = { ...note, note: value };
              if (items.some((d) => d.id === note.id)) update(next);
              else commit([...items, next]);
              select(next.id);
              dialog.current?.close();
            }}
          >
            <label>
              Chart note
              <input name="note" autoFocus required maxLength={80} defaultValue={note.note} />
            </label>
            <div className="flex justify-between">
              <button type="button" onClick={() => dialog.current?.close()}>
                Cancel
              </button>
              <button className="pw-apply">Save note</button>
            </div>
          </form>
        )}
      </dialog>
    </>
  );
}
