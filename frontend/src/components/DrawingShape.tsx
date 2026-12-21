import { dash } from './PenSettings';
import { levels, project, rewardRatio, type Drawing, type View, type XY } from '../chart/drawings';
import type { DrawingBar } from '../chart/drawings';

type Props = { drawing: Drawing; bars: DrawingBar[]; view: View; active: boolean; draft?: boolean };
const money = (n: number) => n.toFixed(Math.abs(n) < 1 ? 4 : 2);
export function DrawingShape({ drawing: d, view, bars, active, draft = false }: Props) {
  const { index, y, screen } = project(view, bars);
  if (d.hidden || d.points.some((p) => index(p.date) < 0)) return null;
  const pts = d.points.map(screen);
  const [a, b, c] = pts,
    [start, end, third] = d.points;
  const { width, height } = view;
  const pen = d.width ?? 1,
    font = d.font ?? 12;
  const pattern = dash(d.style, pen);
  const leftward = d.extend === 'left' || d.extend === 'both',
    rightward = d.extend === 'right' || d.extend === 'both';
  const line = (p: XY, q: XY, color = d.color, dashed = false) => (
    <>
      <line
        x1={p.x}
        y1={p.y}
        x2={q.x}
        y2={q.y}
        stroke="transparent"
        strokeWidth={11}
        className="hit-line"
      />
      <line
        x1={p.x}
        y1={p.y}
        x2={q.x}
        y2={q.y}
        stroke={color}
        strokeWidth={pen}
        strokeLinecap="round"
        strokeDasharray={dashed && d.tool !== 'ruler' ? '5 4' : pattern}
      />
    </>
  );
  const label = (p: XY, str: string, color = d.color) => {
    if (d.labels === false && d.tool !== 'text') return null;
    const w = Math.min(width, Math.max(38, str.length * font * 0.612 + 12));
    return (
      <g
        transform={`translate(${Math.max(0, Math.min(width - w, p.x))},${Math.max(0, Math.min(height - font - 8, p.y - font / 2 - 4))})`}
        className="hit-label"
      >
        <rect width={w} height={font + 8} rx={4} fill="#101724" stroke={color} strokeOpacity=".52" />
        <text x={6} y={font + 2} fill={color} fontSize={font} fontFamily="monospace">
          {str}
        </text>
      </g>
    );
  };
  const box = (p: XY, q: XY, color: string) => (
    <rect
      className="hit-fill"
      x={Math.min(p.x, q.x)}
      y={Math.min(p.y, q.y)}
      width={Math.abs(q.x - p.x)}
      height={Math.abs(q.y - p.y)}
      fill={color}
      fillOpacity={(d.fill ?? 15) / 100}
      strokeWidth={pen}
      strokeDasharray={pattern}
      strokeLinecap="round"
      stroke={color}
    />
  );
  function shape() {
    if (pts.every((p) => p.x < 0) || pts.every((p) => p.x > width)) {
      if (!leftward && !rightward && !['ray', 'horizontal', 'extension', 'channel'].includes(d.tool))
        return null;
    }
    if (d.tool === 'text') return label(a, d.note || 'Text');
    if (d.tool === 'horizontal' && (a.y < 0 || a.y > height)) return null;
    if (d.tool === 'horizontal')
      return (
        <>
          {line({ x: 0, y: a.y }, { x: width, y: a.y })}
          {label({ x: width, y: a.y }, money(start.price))}
        </>
      );
    if (d.tool === 'vertical')
      return (
        <>
          {line({ x: a.x, y: 0 }, { x: a.x, y: height })}
          {label({ x: a.x, y: height }, start.date)}
        </>
      );
    if (!b) return null;
    const dx = b.x - a.x,
      dy = b.y - a.y;
    function extend(p: XY, q: XY) {
      const [l, r] = p.x <= q.x ? [p, q] : [q, p];
      const at = (x: number) => ({ x, y: l.y + ((x - l.x) * dy) / dx });
      return [leftward && dx && l.x > 0 ? at(0) : l, rightward && dx && r.x < width ? at(width) : r];
    }
    switch (d.tool) {
      case 'trend': {
        const [l, r] = extend(a, b);
        return line(l, r);
      }
      case 'ray': {
        const factor =
          (2 * (width + height + Math.abs(a.x) + Math.abs(a.y))) / (Math.hypot(dx, dy) || 1);
        return line(a, { x: a.x + dx * factor, y: a.y + dy * factor });
      }
      case 'box':
        return box(a, b, d.color);
      case 'channel': {
        if (!c) return line(a, b);
        const [l, r] = extend(a, b),
          [u, v] = extend(c, { x: c.x + dx, y: c.y + dy });
        return (
          <>
            <polygon
              className="hit-fill"
              points={[l, r, v, u].map((p) => p.x + ',' + p.y).join(' ')}
              fill={d.color}
              fillOpacity={(d.fill ?? 8) / 100}
            />
            {line(l, r)}
            {line(u, v)}
            {line(
              { x: (l.x + u.x) / 2, y: (l.y + u.y) / 2 },
              { x: (r.x + v.x) / 2, y: (r.y + v.y) / 2 },
              d.color,
              true,
            )}
          </>
        );
      }
      case 'ruler': {
        const change = end.price - start.price;
        const pct = start.price ? (change / start.price) * 100 : 0;
        const count = Math.abs(index(end.date) - index(start.date));
        return (
          <>
            {box(a, b, d.color)}
            {line(a, b, d.color, true)}
            {label(
              { x: a.x + dx / 2 - 65, y: Math.min(a.y, b.y) - 13 },
              `${money(change)} (${pct.toFixed(2)}%) · ${count} bars`,
            )}
          </>
        );
      }
      case 'fib':
      case 'extension': {
        if (d.tool === 'extension' && !c) return line(a, b);
        const left = c ? c.x : leftward ? 0 : Math.min(a.x, b.x),
          right = c || rightward ? width : Math.max(a.x, b.x);
        return (
          <>
            {line(a, b, d.color, true)}
            {c && line(b, c, d.color, true)}
            {levels(start.price, end.price, third?.price).map(({ ratio, price }) => {
              const py = y(price),
                color = ratio === 0.618 || ratio === 1.618 ? '#fbbf24' : d.color;
              return (
                <g key={ratio}>
                  {line({ x: left, y: py }, { x: right, y: py }, color)}
                  {d.labels !== false && py >= 0 && py <= height && (
                    <text
                      x={left + 3}
                      y={py - 4}
                      fontSize={font}
                      fontFamily="monospace"
                      fill={color}
                      stroke="#0f1117"
                      strokeWidth={3}
                      paintOrder="stroke"
                    >
                      {ratio} · {money(price)}
                    </text>
                  )}
                </g>
              );
            })}
          </>
        );
      }
      case 'long':
      case 'short': {
        const x = c?.x ?? b.x;
        const ratio = third && rewardRatio(d.tool, start.price, end.price, third.price);
        const good = '#34d399',
          bad = '#fb7185';
        return (
          <>
            {box(a, { x, y: b.y }, bad)}
            {c && box(a, c, good)}
            {line({ x: a.x, y: b.y }, { x, y: b.y }, bad)}
            {line(a, { x, y: a.y })}
            {c && label(c, 'Target ' + money(third.price), good)}
            {label({ x: a.x, y: b.y }, 'Stop ' + money(end.price), bad)}
            {label(
              a,
              (d.tool === 'long' ? 'Long ' : 'Short ') +
                money(start.price) +
                (ratio ? ' · ' + ratio.toFixed(2) + 'R' : ''),
              '#e2e8f0',
            )}
          </>
        );
      }
      default:
        return line(a, b);
    }
  }
  return (
    <g
      data-drawing={d.id}
      data-kind={d.tool}
      className={draft ? 'draft' : d.locked ? 'locked' : 'editable'}
    >
      <g opacity={(d.opacity ?? 100) / 100}>{shape()}</g>
      {(active || draft) &&
        pts.map((p, i) => (
          <circle
            key={i}
            data-handle={i}
            cx={p.x}
            cy={p.y}
            r={5}
            fill={d.locked ? '#475569' : '#101724'}
            stroke={d.color}
            strokeWidth={2}
          />
        ))}
    </g>
  );
}
