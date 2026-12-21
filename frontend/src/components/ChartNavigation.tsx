import { useEffect, useImperativeHandle, useState, type Ref, type RefObject } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  Maximize,
  Minimize,
  Minus,
  Plus,
  Scan,
  PanelRight,
  PanelLeft,
} from 'lucide-react';
import type { IChartApi } from 'lightweight-charts';
import type { CandlePoint, TimeframeKey } from '../types';
import { fitHistory, withSpace, moveView, periods, periodRange } from '../chart/navigation';

const volume = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 2 });
export type Cursor = (index: number | null) => void;

// Keep pointer motion isolated from the chart and the signal inspector.
export function CandleReadout({ bars, cursor }: { bars: CandlePoint[]; cursor: Ref<Cursor> }) {
  const [hovered, setHovered] = useState<number | null>(null);
  useImperativeHandle(cursor, () => setHovered, []);
  const i = hovered !== null && bars[hovered] ? hovered : bars.length - 1;
  const b = bars[i];
  if (!b) return null;
  if (hovered === -1)
    return (
      <div
        id="candle-readout"
        className="px-3 py-1.5 border-b border-[#252a38] text-[11px] font-mono-num text-slate-400"
      >
        Projection area · No price data
      </div>
    );
  const prev = bars[i - 1]?.close;
  const pct = prev ? (100 * (b.close - prev)) / prev : null;
  const color = b.close >= b.open ? 'text-emerald-400' : 'text-red-400';
  return (
    <div
      id="candle-readout"
      className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-1.5 border-b border-[#252a38] text-[11px] font-mono-num text-slate-400"
    >
      <time className="text-slate-200">{b.time}</time>
      {(['open', 'high', 'low', 'close'] as const).map((k) => (
        <span key={k} title={k}>
          {k[0].toUpperCase()} <span className={color}>{b[k].toFixed(2)}</span>
        </span>
      ))}
      <span
        title="Change from previous close"
        className={pct === null ? '' : pct >= 0 ? 'text-emerald-400' : 'text-red-400'}
      >
        {pct === null ? '—' : (pct >= 0 ? '+' : '') + pct.toFixed(2) + '%'}
      </span>
      <span title={b.volume.toLocaleString('en-US')}>
        Vol <span className="text-slate-200">{volume.format(b.volume)}</span>
      </span>
    </div>
  );
}

export interface Panels {
  railCollapsed: boolean;
  priceOnly?: boolean;
  inspectorCollapsed: boolean;
  toggleRail: () => void;
  toggleInspector: () => void;
}

interface NavigationProps extends Panels {
  selectedRange: Ref<(period: string) => void>;
  chartRef: RefObject<IChartApi | null>;
  section: RefObject<HTMLElement | null>;
  bars: CandlePoint[];
  timeframe: TimeframeKey;
  toggleClean: () => void;
  onTimeframeChange: (tf: TimeframeKey) => void;
}
export function ChartNavigation({
  selectedRange,
  chartRef,
  section,
  bars,
  timeframe,
  toggleClean,
  onTimeframeChange,
  railCollapsed,
  inspectorCollapsed,
  priceOnly,
  toggleRail,
  toggleInspector,
}: NavigationProps) {
  const [full, setFull] = useState(false);
  const [selected, setSelected] = useState<string>('');
  const weekly = timeframe === 'weekly';
  const ranges = periods.map((label) => ({ label, range: periodRange(bars, label, weekly) }));

  useEffect(() => {
    const sync = () => setFull(document.fullscreenElement === section.current);
    document.addEventListener('fullscreenchange', sync);
    return () => document.removeEventListener('fullscreenchange', sync);
  }, [section]);
  function fullscreen() {
    if (document.fullscreenElement) void document.exitFullscreen();
    else if (full) setFull(false);
    else if (section.current?.requestFullscreen) {
      section.current.requestFullscreen().catch(() => setFull(true));
    } else setFull(true);
  }
  function adjust(factor: number, shift = 0) {
    if (chartRef.current) moveView(chartRef.current, bars.length, factor, shift);
  }
  function auto() {
    chartRef.current?.priceScale('right').setAutoScale(true);
  }
  function reset() {
    auto();
    if (chartRef.current) fitHistory(chartRef.current, bars.length);
  }
  useEffect(() => {
    const el = section.current;
    el?.classList.toggle('chart-full', full);
    return () => el?.classList.remove('chart-full');
  }, [full, section]);

  useEffect(() => {
    const keydown = (e: KeyboardEvent) => {
      if (
        e.ctrlKey ||
        e.metaKey ||
        e.altKey ||
        e.defaultPrevented ||
        document.querySelector('dialog[open]') ||
        (e.target instanceof HTMLElement &&
          e.target.closest('input,textarea,select,[contenteditable=true]'))
      )
        return;
      const keys: Record<string, () => void> = {
        f: fullscreen,
        c: toggleClean,
        d: () => onTimeframeChange('daily'),
        w: () => onTimeframeChange('weekly'),
        '=': () => adjust(0.8),
        '+': () => adjust(0.8),
        '-': () => adjust(1.25),
        arrowleft: () => adjust(1, -0.15),
        arrowright: () => adjust(1, 0.15),
        '0': reset,
        a: auto,
        '[': toggleRail,
        ']': () => {
          if (!priceOnly) toggleInspector();
        },
      };
      if (full && e.key === 'Escape') {
        setFull(false);
        return;
      }
      const action = keys[e.key.toLowerCase()];
      if (action) {
        e.preventDefault();
        action();
      }
    };
    window.addEventListener('keydown', keydown);
    return () => window.removeEventListener('keydown', keydown);
  });

  useImperativeHandle(selectedRange, () => setSelected, []);
  const controls = [
    ['Pan left (←)', ArrowLeft, () => adjust(1, -0.15)],
    ['Zoom out (−)', Minus, () => adjust(1.25)],
    ['Zoom in (+)', Plus, () => adjust(0.8)],
    ['Pan right (→)', ArrowRight, () => adjust(1, 0.15)],
    ['Fit all prices and dates (0)', Scan, reset],
  ] as const;
  return (
    <footer className="chart-nav">
      <div>
        {ranges.map(({ label, range }) => (
          <button
            key={label}
            disabled={!range}
            aria-pressed={selected === label}
            title={
              !range
                ? !weekly && (label === '3Y' || label === '5Y')
                  ? 'Switch to weekly for longer history'
                  : 'Insufficient history'
                : label === 'All'
                  ? 'All loaded candles'
                  : label + ' ending at the latest candle'
            }
            onClick={() => {
              if (range) {
                auto();
                chartRef.current?.timeScale().setVisibleLogicalRange(withSpace(range)!);
              }
            }}
          >
            {label}
          </button>
        ))}
      </div>
      <div>
        {controls.map(([title, Icon, action]) => (
          <button key={title} title={title} aria-label={title} onClick={action}>
            <Icon size={14} />
          </button>
        ))}
        <button title="Auto-fit price axis (A)" onClick={auto}>
          Auto
        </button>
      </div>
      <div>
        {!full && (
          <>
            <button
              title="Toggle watchlist ([)"
              aria-label="Toggle watchlist"
              aria-pressed={!railCollapsed}
              onClick={toggleRail}
            >
              <PanelLeft size={15} />
            </button>
            {!priceOnly && (
              <button
                title="Toggle inspector (])"
                aria-label="Toggle inspector"
                aria-pressed={!inspectorCollapsed}
                onClick={toggleInspector}
              >
                <PanelRight size={15} />
              </button>
            )}
          </>
        )}
        <button title="Fullscreen (F)" aria-label="Fullscreen" aria-pressed={full} onClick={fullscreen}>
          {full ? <Minimize size={15} /> : <Maximize size={15} />}
        </button>
      </div>
    </footer>
  );
}
