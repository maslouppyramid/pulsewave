import { Check, SlidersHorizontal } from 'lucide-react';
import { type DrawingStyle, type Tool } from '../chart/drawings';

export type Pen = DrawingStyle & { color: string };
const palette = ['#65b5ff', '#8b93ff', '#c59aff', '#f78099', '#ffb466', '#f6d365', '#4adeaa', '#e2e8f0'];
export const penKey = (tool: Tool) => 'pulsewave.drawing.pen.v1.' + tool;
export function readPen(tool: Tool): Pen {
  try {
    const p = JSON.parse(localStorage.getItem(penKey(tool)) ?? 'null');
    if (p && /^#[0-9a-f]{6}$/i.test(p.color)) return penOf(p);
  } catch {
    /* Private browsing */
  }
  return { color: palette[0], width: 1, opacity: 95, fill: 12, style: 'solid' };
}
export function penOf({ color, width, opacity, fill, style, font, extend, labels }: Pen): Pen {
  return { color, width, opacity, fill, style, font, extend, labels };
}
export function dash(pattern: Pen['style'], width = 1) {
  return pattern === 'dashed' ? '7 5' : pattern === 'dotted' ? '0.1 ' + (3 + width) : undefined;
}
function Sample({ pen }: { pen: Pen }) {
  return (
    <svg width="38" height="16" aria-hidden="true">
      <line
        x1="2"
        y1="8"
        x2="36"
        y2="8"
        stroke={pen.color}
        strokeLinecap="round"
        strokeWidth={pen.width ?? 1}
        strokeDasharray={dash(pen.style, pen.width)}
        opacity={(pen.opacity ?? 100) / 100}
      />
    </svg>
  );
}
export function PenButton({ pen, onClick }: { pen: Pen; onClick: () => void }) {
  return (
    <button
      aria-label="Drawing style"
      title="Drawing style"
      className="pw-style-button"
      onClick={onClick}
    >
      <Sample pen={pen} />
      <SlidersHorizontal size={14} />
    </button>
  );
}
export function PenSettings({
  pen,
  tool,
  change,
  apply,
  cancel,
}: {
  pen: Pen;
  tool: Tool;
  change: (p: Pen) => void;
  apply: () => void;
  cancel: () => void;
}) {
  const patch = (patch: Partial<Pen>) => change({ ...pen, ...patch });
  const slider = (name: string, key: 'opacity' | 'fill', fallback: number) => (
    <label>
      <span>{name}</span>
      <input
        aria-label={name}
        type="range"
        min={key === 'fill' ? 0 : 5}
        max="100"
        step="1"
        value={pen[key] ?? fallback}
        onChange={(e) => patch({ [key]: e.target.valueAsNumber })}
      />
      <output>{pen[key] ?? fallback}%</output>
    </label>
  );
  const note = tool === 'text';
  return (
    <div className="pw-pen" role="group" aria-label="Drawing appearance">
      <header>
        <strong>Appearance</strong>
        <Sample pen={pen} />
      </header>
      <div className="pw-palette">
        {palette.map((c) => (
          <button key={c} aria-label={c} style={{ background: c }} onClick={() => patch({ color: c })}>
            {pen.color === c && <Check size={14} color="#0e1824" />}
          </button>
        ))}
        <input
          aria-label="Drawing color"
          title="Custom color"
          type="color"
          value={pen.color}
          onChange={(e) => patch({ color: e.target.value })}
        />
      </div>
      {!note && (
        <>
          <label>
            Line type
            <span>
              {(['solid', 'dashed', 'dotted'] as const).map((style) => (
                <button
                  title={style}
                  aria-label={style}
                  key={style}
                  aria-pressed={(pen.style ?? 'solid') === style}
                  onClick={() => patch({ style })}
                >
                  <Sample pen={{ color: '#cbd5e1', width: 1.5, style }} />
                </button>
              ))}
            </span>
          </label>
          <label>
            Width
            <span>
              {[0.5, 1, 1.5, 2, 3].map((width) => (
                <button
                  key={width}
                  aria-label={width + ' px'}
                  aria-pressed={(pen.width ?? 1) === width}
                  onClick={() => patch({ width })}
                >
                  {width}
                </button>
              ))}
            </span>
          </label>
        </>
      )}
      {slider('Opacity', 'opacity', 100)}
      {['box', 'channel', 'ruler', 'long', 'short'].includes(tool) &&
        slider('Fill', 'fill', tool === 'channel' ? 8 : 15)}
      {['trend', 'fib', 'channel'].includes(tool) && (
        <label>
          Extend
          <span>
            {(['none', 'left', 'right', 'both'] as const).map((extend) => (
              <button
                key={extend}
                aria-pressed={(pen.extend ?? 'none') === extend}
                onClick={() => patch({ extend })}
              >
                {extend}
              </button>
            ))}
          </span>
        </label>
      )}
      {!['trend', 'channel', 'box', 'ray'].includes(tool) && (
        <label>
          {note ? 'Text size' : 'Labels'}
          <span>
            {!note && (
              <button aria-pressed={pen.labels === false} onClick={() => patch({ labels: false })}>
                Off
              </button>
            )}
            {[10, 12, 14, 16].map((font) => (
              <button
                aria-pressed={(pen.font ?? 12) === font && pen.labels !== false}
                key={font}
                onClick={() => patch({ font, labels: true })}
              >
                {font}
              </button>
            ))}
          </span>
        </label>
      )}
      <footer>
        <button onClick={cancel}>Cancel</button>
        <button className="pw-apply" onClick={apply}>
          Apply style
        </button>
      </footer>
    </div>
  );
}
