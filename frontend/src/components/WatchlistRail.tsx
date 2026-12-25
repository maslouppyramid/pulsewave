import { useState } from 'react';
import {
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  FolderPlus,
  Plus,
  RotateCcw,
  Sparkles,
  X,
} from 'lucide-react';
import type { IndexTickerRow, TimeframeKey, WatchlistGroup } from '../types';

interface WatchlistRailProps {
  groups: WatchlistGroup[];
  rows: IndexTickerRow[];
  selectedTicker: string;
  timeframe: TimeframeKey;
  collapsed: boolean;
  onToggleCollapse: () => void;
  onSelectTicker: (ticker: string) => void;
  onCreateGroup: (name: string) => string | null;
  onAddTicker: (sym: string, groupId?: string) => void;
  onRemoveTicker: (sym: string, groupId?: string) => void;
  onResetWatchlist: () => void;
}

export function WatchlistRail({
  groups,
  rows,
  selectedTicker,
  timeframe,
  collapsed,
  onToggleCollapse,
  onSelectTicker,
  onCreateGroup,
  onAddTicker,
  onRemoveTicker,
  onResetWatchlist,
}: WatchlistRailProps) {
  const [input, setInput] = useState('');
  const [targetGroupId, setTargetGroupId] = useState('');
  const [addingGroup, setAddingGroup] = useState(false);
  const [groupName, setGroupName] = useState('');
  const [collapsedGroups, setCollapsedGroups] = useState<Record<string, boolean>>({});

  const rowMap = new Map(rows.map((r) => [r.ticker, r]));
  const effectiveGroupId =
    targetGroupId && groups.some((g) => g.id === targetGroupId)
      ? targetGroupId
      : (groups[0]?.id ?? '');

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
    onAddTicker(input, effectiveGroupId);
    setInput('');
  };

  const handleCreateGroup = (e: React.FormEvent) => {
    e.preventDefault();
    if (!groupName.trim()) return;
    const id = onCreateGroup(groupName);
    if (id) setTargetGroupId(id);
    setGroupName('');
    setAddingGroup(false);
  };

  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-[#252a38] bg-[#151821]">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[#252a38] px-3 py-2.5">
        <div className="flex items-center gap-1.5">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Watchlist
          </span>
          <span className="font-mono-num text-[10px] text-slate-500">↑/↓</span>
        </div>
        <div className="flex items-center gap-0.5">
          <button
            type="button"
            onClick={() => setAddingGroup((v) => !v)}
            title="New category"
            className="rounded p-1 text-slate-500 hover:bg-[#1e2433] hover:text-slate-200 cursor-pointer"
          >
            <FolderPlus className="h-3.5 w-3.5" />
          </button>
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

      {/* Optional inline New Category form */}
      {addingGroup && (
        <form
          onSubmit={handleCreateGroup}
          className="flex items-center gap-1 border-b border-[#252a38] bg-[#12151e] p-2"
        >
          <input
            type="text"
            autoFocus
            value={groupName}
            onChange={(e) => setGroupName(e.target.value)}
            placeholder="New category..."
            maxLength={24}
            className="min-w-0 flex-1 rounded border border-emerald-500/45 bg-[#0f1117] px-2 py-1 text-xs text-slate-100 placeholder-slate-500 focus:outline-none"
          />
          <button
            type="submit"
            className="rounded border border-emerald-500/40 bg-emerald-500/15 px-2 py-1 text-[11px] font-medium text-emerald-300 cursor-pointer"
          >
            Add
          </button>
        </form>
      )}

      {/* Inline Add Ticker with target category */}
      <form onSubmit={handleSubmit} className="space-y-1.5 border-b border-[#252a38] p-2">
        <div className="flex items-center gap-1">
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
        </div>
        <select
          aria-label="Category for new ticker"
          value={effectiveGroupId}
          onChange={(e) => setTargetGroupId(e.target.value)}
          className="w-full rounded border border-[#252a38] bg-[#0f1117] px-2 py-1 text-[11px] text-slate-400 focus:outline-none cursor-pointer"
        >
          {groups.map((g) => (
            <option key={g.id} value={g.id} className="bg-[#151821]">
              {g.name}
            </option>
          ))}
        </select>
      </form>

      {/* Collapsible Category List */}
      <div className="flex-1 overflow-y-auto">
        {groups.map((group) => {
          const isGroupCollapsed = Boolean(collapsedGroups[group.id]);
          return (
            <div key={group.id} className="border-b border-[#1d2230]">
              <button
                type="button"
                onClick={() =>
                  setCollapsedGroups((prev) => ({ ...prev, [group.id]: !prev[group.id] }))
                }
                className="flex w-full items-center justify-between bg-[#12151e] px-2.5 py-1.5 text-left hover:bg-[#181d29] cursor-pointer"
              >
                <span className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400 truncate">
                  {isGroupCollapsed ? (
                    <ChevronRight className="h-3 w-3 shrink-0" />
                  ) : (
                    <ChevronDown className="h-3 w-3 shrink-0" />
                  )}
                  <span className="truncate">{group.name}</span>
                </span>
                <span className="font-mono-num text-[10px] text-slate-500">
                  {group.tickers.length}
                </span>
              </button>

              {!isGroupCollapsed && (
                <div className="divide-y divide-[#1a1f2b]">
                  {group.tickers.map((sym) => {
                    const row = rowMap.get(sym);
                    const active = sym === selectedTicker;
                    const tf = row?.timeframes[timeframe];
                    const pos = (row?.change_pct ?? 0) >= 0;

                    return (
                      <div
                        key={`${group.id}-${sym}`}
                        onClick={() => onSelectTicker(sym)}
                        className={`group flex items-center justify-between px-3 py-2 cursor-pointer transition-colors ${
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
                            {!tf?.wave_count && tf?.a_plus_setup && (
                              <Sparkles className="h-3 w-3 text-emerald-400" />
                            )}
                          </div>
                          <div className="truncate text-[10px] text-slate-400 mt-0.5">
                            {tf ? tf.wave_count?.label ?? tf.packages.pkg1_elliott_wave.badge : 'Pending sync'}
                          </div>
                        </div>

                        <div className="flex items-center gap-1">
                          {row && tf && (
                            <div className="text-right font-mono-num">
                              <div className="text-xs text-slate-200">${row.price.toFixed(2)}</div>
                              <div className="flex items-center justify-end gap-1">
                                <span
                                  className={`text-[10px] ${
                                    pos ? 'text-emerald-400' : 'text-red-400'
                                  }`}
                                >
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
                              onRemoveTicker(sym, group.id);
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
              )}
            </div>
          );
        })}
      </div>
    </aside>
  );
}
