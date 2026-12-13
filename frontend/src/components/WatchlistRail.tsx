import { useState } from 'react';
import { ChevronLeft, ChevronRight, Plus, RotateCcw, Sparkles, X } from 'lucide-react';
import type { IndexTickerRow, TimeframeKey } from '../types';

interface WatchlistRailProps {
  watchlist: string[];
  rows: IndexTickerRow[];
  selectedTicker: string;
  timeframe: TimeframeKey;
  collapsed: boolean;
  onToggleCollapse: () => void;
  onSelectTicker: (ticker: string) => void;
  onAddTicker: (sym: string) => void;
  onRemoveTicker: (sym: string) => void;
  onResetWatchlist: () => void;
}

export function WatchlistRail({
  watchlist,
  rows,
  selectedTicker,
  timeframe,
  collapsed,
  onToggleCollapse,
  onSelectTicker,
  onAddTicker,
  onRemoveTicker,
  onResetWatchlist,
}: WatchlistRailProps) {
  const [input, setInput] = useState('');
  const rowMap = new Map(rows.map((r) => [r.ticker, r]));

  if (collapsed) {
    return (
      <aside className="flex w-10 shrink-0 flex-col items-center border-r border-[#252a38] bg-[#151821] py-2">
        <button
          type="button"
          onClick={onToggleCollapse}
          title="Expand Watchlist"
          className="rounded p-1.5 text-slate-400 hover:bg-[#1e2433] hover:text-slate-100 cursor-pointer"
        >
          <ChevronRight className="h-4 w-4" />
        </button>
      </aside>
    );
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;
    onAddTicker(input);
    setInput('');
  };

  return (
    <aside className="flex w-56 shrink-0 flex-col border-r border-[#252a38] bg-[#151821]">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[#252a38] px-3 py-2.5">
        <div className="flex items-center gap-1.5">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Watchlist
          </span>
          <span className="font-mono-num text-[10px] text-slate-500">↑/↓</span>
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={onResetWatchlist}
            title="Reset default watchlist"
            className="rounded p-1 text-slate-500 hover:bg-[#1e2433] hover:text-slate-200 cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onToggleCollapse}
            title="Collapse Watchlist"
            className="rounded p-1 text-slate-500 hover:bg-[#1e2433] hover:text-slate-200 cursor-pointer"
          >
            <ChevronLeft className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Inline Add */}
      <form onSubmit={handleSubmit} className="flex items-center gap-1 border-b border-[#252a38] p-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value.toUpperCase())}
          placeholder="+ Add ticker"
          maxLength={10}
          className="min-w-0 flex-1 rounded border border-[#252a38] bg-[#0f1117] px-2 py-1 text-xs font-mono-num uppercase text-slate-200 placeholder-slate-500 focus:border-emerald-500/60 focus:outline-none"
        />
        <button
          type="submit"
          title="Add ticker"
          className="rounded border border-[#252a38] bg-[#1b202c] p-1 text-slate-300 hover:bg-[#252c3d] cursor-pointer"
        >
          <Plus className="h-3.5 w-3.5" />
        </button>
      </form>

      {/* Ticker list */}
      <div className="flex-1 overflow-y-auto divide-y divide-[#1d2230]">
        {watchlist.map((sym) => {
          const row = rowMap.get(sym);
          const active = sym === selectedTicker;
          const tf = row?.timeframes[timeframe];
          const pos = (row?.change_pct ?? 0) >= 0;

          return (
            <div
              key={sym}
              onClick={() => onSelectTicker(sym)}
              className={`group flex items-center justify-between px-3 py-2.5 cursor-pointer transition-colors ${
                active
                  ? 'bg-[#1d2434] border-l-2 border-l-emerald-400 pl-[10px]'
                  : 'hover:bg-[#1a1f2c]'
              }`}
            >
              <div className="min-w-0">
                <div className="flex items-center gap-1.5">
                  <span className="font-mono-num text-xs font-semibold text-slate-100">
                    {sym}
                  </span>
                  {tf?.a_plus_setup && (
                    <Sparkles className="h-3 w-3 text-emerald-400" />
                  )}
                </div>
                <div className="truncate text-[10px] text-slate-400 mt-0.5">
                  {tf ? tf.packages.pkg1_elliott_wave.badge : 'Pending sync'}
                </div>
              </div>

              <div className="flex items-center gap-1.5">
                {row && tf && (
                  <div className="text-right font-mono-num">
                    <div className="text-xs text-slate-200">${row.price.toFixed(2)}</div>
                    <div className="flex items-center justify-end gap-1.5">
                      <span className={`text-[10px] ${pos ? 'text-emerald-400' : 'text-red-400'}`}>
                        {pos ? '+' : ''}
                        {row.change_pct.toFixed(1)}%
                      </span>
                      <span
                        className={`rounded px-1 text-[10px] font-semibold ${
                          tf.confluence.bullish === tf.confluence.total
                            ? 'bg-emerald-500/20 text-emerald-300'
                            : tf.confluence.bullish > 0
                              ? 'bg-amber-500/15 text-amber-300'
                              : 'bg-[#0f1117] text-slate-500'
                        }`}
                      >
                        {tf.confluence.bullish}/{tf.confluence.total}
                      </span>
                    </div>
                  </div>
                )}
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onRemoveTicker(sym);
                  }}
                  title={`Remove ${sym}`}
                  className="rounded p-0.5 text-slate-500 opacity-0 group-hover:opacity-100 hover:bg-red-500/15 hover:text-red-400 cursor-pointer"
                >
                  <X className="h-3 w-3" />
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </aside>
  );
}
