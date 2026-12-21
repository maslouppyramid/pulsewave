import {PORTFOLIO_ID,PORTFOLIO_LIMIT,type Watchlist} from '../chart/lists';
import { useMemo, useState } from 'react';
import {
  ArrowUpDown,
  ChevronDown,
  ChevronRight,
  Download,
  FolderPlus,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import type {
  BacktestAggregateStats,
  IndexTickerRow,
  PackageId,
  StatusType,
  TimeframeKey,
  WatchlistGroup,
} from '../types';

interface ConfluenceMatrixProps {
  activeList: string;
  watchlists: Watchlist[];
  onListChange:(id:string)=>void;
  extras: {ticker:string;last_bar_date:string;data_source:string}[];
  rows: IndexTickerRow[];
  groups: WatchlistGroup[];
  backtestAggregates?: {
    all: BacktestAggregateStats;
    by_group: Record<string, BacktestAggregateStats>;
  };
  timeframe: TimeframeKey;
  onTimeframeChange: (tf: TimeframeKey) => void;
  onSelectTicker: (ticker: string, pkg?: PackageId) => void;
  onCreateGroup: (name: string) => string | null;
  onRenameGroup: (groupId: string, newName: string) => void;
  onDeleteGroup: (groupId: string) => void;
  onAddTicker: (sym: string, groupId?: string) => string|null;
  onRemoveTicker: (sym: string, groupId?: string) => void;
  onMoveTicker: (sym: string, fromGroupId: string, toGroupId: string) => void;
  onResetWatchlist: () => void;
  onExportWatchlist: () => void;
}

type SortKey = 'confluence' | 'backtest' | 'change' | 'rs' | 'ticker';
type StatusFilter = 'all' | StatusType;

function statusPillClasses(status: StatusType, aPlus?: boolean): string {
  if (aPlus) {
    return 'bg-emerald-500/20 text-emerald-300 border-emerald-400/50 ring-1 ring-emerald-500/25';
  }
  switch (status) {
    case 'bullish':
      return 'bg-emerald-500/12 text-emerald-300 border-emerald-500/30 hover:bg-emerald-500/20';
    case 'bearish':
      return 'bg-red-500/12 text-red-300 border-red-500/30 hover:bg-red-500/20';
    default:
      return 'bg-amber-500/12 text-amber-300 border-amber-500/30 hover:bg-amber-500/20';
  }
}

export function ConfluenceMatrix({
  rows,extras,activeList,watchlists,onListChange,
  groups,
  backtestAggregates,
  timeframe,
  onTimeframeChange,
  onSelectTicker,
  onCreateGroup,
  onRenameGroup,
  onDeleteGroup,
  onAddTicker,
  onRemoveTicker,
  onMoveTicker,
  onResetWatchlist,
  onExportWatchlist,
}: ConfluenceMatrixProps) {
  const [activeGroupId, setActiveGroupId] = useState<string>('all');
  const [collapsedGroups, setCollapsedGroups] = useState<Record<string, boolean>>({});
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState<SortKey>('confluence');

  const isPortfolio=activeList===PORTFOLIO_ID;
  const [addError,setAddError]=useState('');
  const [newTicker, setNewTicker] = useState('');
  const [targetGroupId, setTargetGroupId] = useState<string>('');
  const [creatingGroup, setCreatingGroup] = useState(false);
  const [newGroupName, setNewGroupName] = useState('');
  const [renamingGroupId, setRenamingGroupId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState('');

  const rowMap = useMemo(() => {
    const m = new Map<string, IndexTickerRow>();
    for (const r of rows) m.set(r.ticker, r);
    return m;
  }, [rows]);

  const effectiveTargetGroup =
    targetGroupId && groups.some((g) => g.id === targetGroupId)
      ? targetGroupId
      : activeGroupId !== 'all' && groups.some((g) => g.id === activeGroupId)
        ? activeGroupId
        : (groups[0]?.id ?? '');

  const visibleGroups = useMemo(() => {
    const selected =
      activeGroupId === 'all' ? groups : groups.filter((g) => g.id === activeGroupId);
    const q = search.trim().toUpperCase();

    return selected.map((group) => {
      const items = group.tickers
        .filter((sym) => !q || sym.includes(q) || group.name.toUpperCase().includes(q))
        .map((sym) => ({ sym, row: rowMap.get(sym) ?? null }))
        .filter(({ row }) => {
          if (statusFilter === 'all' || !row) return true;
          const tf = row.timeframes[timeframe];
          const statuses = [
            tf.packages.pkg1_elliott_wave.status,
            tf.packages.pkg6_relative_strength.status,
          ];
          return statuses.includes(statusFilter);
        });

      items.sort((a, b) => {
        if (!a.row && !b.row) return a.sym.localeCompare(b.sym);
        if (!a.row) return 1;
        if (!b.row) return -1;
        const tfA = a.row.timeframes[timeframe];
        const tfB = b.row.timeframes[timeframe];
        if (sortBy === 'confluence') {
          if (tfB.a_plus_setup !== tfA.a_plus_setup) return tfB.a_plus_setup ? 1 : -1;
          const diff = tfB.confluence.bullish - tfA.confluence.bullish;
          if (diff !== 0) return diff;
          return (tfB.pkg1_backtest?.avg_r ?? -99) - (tfA.pkg1_backtest?.avg_r ?? -99);
        }
        if (sortBy === 'backtest') {
          return (tfB.pkg1_backtest?.avg_r ?? -99) - (tfA.pkg1_backtest?.avg_r ?? -99);
        }
        if (sortBy === 'rs') {
          return (tfA.rs_rank ?? 999) - (tfB.rs_rank ?? 999);
        }
        if (sortBy === 'change') {
          return b.row.change_pct - a.row.change_pct;
        }
        return a.sym.localeCompare(b.sym);
      });

      return { group, items };
    });
  }, [activeGroupId, groups, rowMap, search, sortBy, statusFilter, timeframe]);

  // Compute dynamic backtest aggregate for whichever category (or All) is active
  const activeStats = useMemo(() => {
    if (backtestAggregates) {
      if (activeGroupId === 'all') return backtestAggregates.all;
      if (backtestAggregates.by_group[activeGroupId]) {
        return backtestAggregates.by_group[activeGroupId];
      }
    }
    // Dynamic fallback for custom/reorganized user groups
    let longTrades = 0;
    let longWins = 0;
    let warnSigs = 0;
    let warnAcc = 0;
    const rVals: number[] = [];
    for (const { items } of visibleGroups) {
      for (const { row } of items) {
        const bt = row?.timeframes[timeframe].pkg1_backtest;
        if (!bt) continue;
        longTrades += bt.long_trades;
        longWins += bt.long_wins ?? Math.round(((bt.win_rate_pct ?? 0) / 100) * bt.long_trades);
        warnSigs += bt.warning_signals;
        warnAcc +=
          bt.warnings_accurate ??
          Math.round(((bt.warning_accuracy_pct ?? 0) / 100) * bt.warning_signals);
        if (bt.avg_r !== null && bt.long_trades > 0) rVals.push(bt.avg_r);
      }
    }
    return {
      long_trades: longTrades,
      long_wins: longWins,
      win_rate_pct: longTrades > 0 ? (longWins / longTrades) * 100 : null,
      avg_return_pct: null,
      avg_r: rVals.length > 0 ? rVals.reduce((a, b) => a + b, 0) / rVals.length : null,
      profit_factor: null,
      warning_signals: warnSigs,
      warnings_accurate: warnAcc,
      warning_accuracy_pct: warnSigs > 0 ? (warnAcc / warnSigs) * 100 : null,
    };
  }, [activeGroupId, backtestAggregates, timeframe, visibleGroups]);

  const totalUniqueTickers = useMemo(() => {
    const s = new Set<string>();
    for (const g of groups) for (const t of g.tickers) s.add(t);
    return s.size;
  }, [groups]);

  const handleAddTicker = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTicker.trim()) return;
    if(!/^[A-Z0-9][A-Z0-9.-]*$/.test(newTicker.trim())){setAddError('Enter one ticker symbol.');return}
    if(!onAddTicker(newTicker,effectiveTargetGroup)){
      setAddError(isPortfolio && groups.some(g=>g.tickers.includes(newTicker.trim()))?'Already in Portfolio.':'Portfolio full. Remove a ticker first.');
      return;
    }
    setAddError('');
    setNewTicker('');
  };

  const handleCreateGroup = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newGroupName.trim()) return;
    const createdId = onCreateGroup(newGroupName);
    if (createdId) {
      setActiveGroupId(createdId);
      setTargetGroupId(createdId);
    }
    setNewGroupName('');
    setCreatingGroup(false);
  };

  const handleCommitRename = (groupId: string) => {
    if (renameValue.trim()) {
      onRenameGroup(groupId, renameValue);
    }
    setRenamingGroupId(null);
    setRenameValue('');
  };

  const toggleCollapse = (gid: string) => {
    setCollapsedGroups((prev) => ({ ...prev, [gid]: !prev[gid] }));
  };

  return (
    <main className="flex-1 overflow-y-auto px-4 py-5 sm:px-6">
      <div className="mx-auto max-w-7xl space-y-4">
        {/* Top Title + Dynamic Walk-Forward Aggregate Strip */}
        <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="text-lg font-semibold tracking-tight text-slate-100">
              Confluence Matrix
              <select className="ml-3 rounded-md border border-[#30394a] bg-[#151821] px-2 py-1 text-sm" aria-label="Watchlist" value={activeList} onChange={e=>onListChange(e.target.value)}>
              {watchlists.map(l=><option key={l.id} value={l.id}>{l.name}</option>)}
              </select>
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              {isPortfolio?`${totalUniqueTickers} / ${PORTFOLIO_LIMIT} tickers · Package 1 statistics cover displayed symbols with backtests.`:'Organize tickers into categories and click a row to inspect the chart.'}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 font-mono-num text-xs">
            <div className="rounded-md border border-[#252a38] bg-[#151821] px-2.5 py-1.5">
              <span className="text-slate-500 mr-1.5">0-LA LONGS</span>
              <span className="text-slate-100 font-semibold">{activeStats.long_trades}</span>
            </div>
            <div className="rounded-md border border-[#252a38] bg-[#151821] px-2.5 py-1.5">
              <span className="text-slate-500 mr-1.5">WIN RATE</span>
              <span className="text-emerald-400 font-semibold">
                {activeStats.win_rate_pct !== null ? `${activeStats.win_rate_pct.toFixed(1)}%` : '—'}
              </span>
            </div>
            <div className="rounded-md border border-[#252a38] bg-[#151821] px-2.5 py-1.5">
              <span className="text-slate-500 mr-1.5">AVG R</span>
              <span
                className={
                  (activeStats.avg_r ?? 0) >= 0
                    ? 'text-emerald-400 font-semibold'
                    : 'text-red-400 font-semibold'
                }
              >
                {activeStats.avg_r !== null
                  ? `${activeStats.avg_r >= 0 ? '+' : ''}${activeStats.avg_r.toFixed(2)}R`
                  : '—'}
              </span>
            </div>
            {activeStats.profit_factor !== null && (
              <div className="rounded-md border border-[#252a38] bg-[#151821] px-2.5 py-1.5">
                <span className="text-slate-500 mr-1.5">PF</span>
                <span className="text-sky-300 font-semibold">
                  {activeStats.profit_factor.toFixed(2)}
                </span>
              </div>
            )}
            <div className="rounded-md border border-[#252a38] bg-[#151821] px-2.5 py-1.5">
              <span className="text-slate-500 mr-1.5">WARNS ACC</span>
              <span className="text-amber-300 font-semibold">
                {activeStats.warning_accuracy_pct !== null
                  ? `${activeStats.warning_accuracy_pct.toFixed(0)}% (${activeStats.warning_signals})`
                  : '—'}
              </span>
            </div>
          </div>
        </div>

        {/* Category / Group Filter Pills + New Group Creator */}
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            id="matrix-group-all"
            type="button"
            onClick={() => setActiveGroupId('all')}
            className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
              activeGroupId === 'all'
                ? 'border-emerald-500/45 bg-emerald-500/15 text-emerald-300'
                : 'border-[#252a38] bg-[#151821] text-slate-400 hover:text-slate-200'
            }`}
          >
            All Categories{' '}
            <span className="ml-1 font-mono-num text-[10px] opacity-80">{totalUniqueTickers}</span>
          </button>

          {groups.map((g) => (
            <button
              key={g.id}
              id={`matrix-group-${g.id}`}
              type="button"
              onClick={() => setActiveGroupId(g.id)}
              className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                activeGroupId === g.id
                  ? 'border-sky-500/45 bg-sky-500/15 text-sky-300'
                  : 'border-[#252a38] bg-[#151821] text-slate-400 hover:text-slate-200'
              }`}
            >
              {g.name}{' '}
              <span className="ml-1 font-mono-num text-[10px] opacity-75">{g.tickers.length}</span>
            </button>
          ))}

          {creatingGroup ? (
            <form onSubmit={handleCreateGroup} className="flex items-center gap-1">
              <input
                id="matrix-new-group-input"
                type="text"
                autoFocus
                value={newGroupName}
                onChange={(e) => setNewGroupName(e.target.value)}
                placeholder="Category name..."
                maxLength={28}
                className="w-36 rounded-md border border-emerald-500/50 bg-[#0f1117] px-2.5 py-1 text-xs text-slate-100 placeholder-slate-500 focus:outline-none"
              />
              <button
                id="matrix-create-group-confirm"
                type="submit"
                className="rounded-md bg-emerald-500/20 border border-emerald-500/40 px-2.5 py-1 text-xs font-medium text-emerald-300 hover:bg-emerald-500/30 cursor-pointer"
              >
                Create
              </button>
              <button
                type="button"
                onClick={() => {
                  setCreatingGroup(false);
                  setNewGroupName('');
                }}
                className="rounded-md border border-[#252a38] px-2 py-1 text-xs text-slate-400 hover:text-slate-200 cursor-pointer"
              >
                Cancel
              </button>
            </form>
          ) : (
            <button
              id="matrix-new-group-btn"
              type="button"
              onClick={() => setCreatingGroup(true)}
              className="inline-flex items-center gap-1 rounded-md border border-dashed border-[#343d52] bg-[#0f1117] px-2.5 py-1.5 text-xs text-slate-400 hover:border-slate-400 hover:text-slate-200 cursor-pointer"
            >
              <FolderPlus className="h-3.5 w-3.5" />
              New Category
            </button>
          )}
        </div>

        {/* Controls Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#252a38] bg-[#151821] p-3">
          <div className="flex flex-wrap items-center gap-2">
            {/* Timeframe Pills */}
            <div className="flex items-center rounded-md bg-[#0f1117] p-0.5 border border-[#252a38]">
              <button
                type="button"
                disabled
                title="Monthly timeframe unlocks in Phase 3"
                className="rounded px-2.5 py-1 text-xs font-medium text-slate-600 cursor-not-allowed"
              >
                Monthly
              </button>
              <button
                id="matrix-tf-weekly"
                type="button"
                onClick={() => onTimeframeChange('weekly')}
                className={`rounded px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  timeframe === 'weekly'
                    ? 'bg-[#1e2433] text-slate-100'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Weekly
              </button>
              <button
                id="matrix-tf-daily"
                type="button"
                onClick={() => onTimeframeChange('daily')}
                className={`rounded px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  timeframe === 'daily'
                    ? 'bg-[#1e2433] text-slate-100'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Daily
              </button>
            </div>

            {/* Status Filter */}
            <div className="flex items-center rounded-md bg-[#0f1117] p-0.5 border border-[#252a38]">
              {(['all', 'bullish', 'neutral', 'bearish'] as StatusFilter[]).map((st) => (
                <button
                  key={st}
                  type="button"
                  onClick={() => setStatusFilter(st)}
                  className={`rounded px-2.5 py-1 text-xs font-medium capitalize transition-colors cursor-pointer ${
                    statusFilter === st
                      ? 'bg-[#1e2433] text-slate-100'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {st}
                </button>
              ))}
            </div>

            {/* Search */}
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
              <input
                id="matrix-search-input"
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter ticker..."
                className="w-32 rounded-md border border-[#252a38] bg-[#0f1117] py-1.5 pl-8 pr-2.5 text-xs text-slate-200 placeholder-slate-500 focus:border-slate-500 focus:outline-none"
              />
            </div>

            {/* Sort */}
            <div className="flex items-center gap-1.5 rounded-md border border-[#252a38] bg-[#0f1117] px-2.5 py-1.5 text-xs text-slate-400">
              <ArrowUpDown className="h-3.5 w-3.5 text-slate-500" />
              <select
                id="matrix-sort-select"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as SortKey)}
                className="bg-transparent text-xs text-slate-200 focus:outline-none cursor-pointer"
              >
                <option value="confluence" className="bg-[#151821]">
                  Confluence Score
                </option>
                <option value="backtest" className="bg-[#151821]">
                  Pkg 1 Avg R
                </option>
                <option value="rs" className="bg-[#151821]">
                  RS Rank vs SPY
                </option>
                <option value="change" className="bg-[#151821]">
                  % Change
                </option>
                <option value="ticker" className="bg-[#151821]">
                  Ticker A–Z
                </option>
              </select>
            </div>
          </div>

          {/* Add ticker to chosen category + Reset / Export */}
          <div className="flex flex-wrap items-center gap-2">
            <form onSubmit={handleAddTicker} className="flex items-center gap-1">
              <input
                id="matrix-add-ticker-input"
                type="text"
                value={newTicker}
                onChange={(e) => {setAddError('');setNewTicker(e.target.value.toUpperCase())}}
                placeholder="+ Ticker"
                maxLength={10}
                className="w-24 rounded-md border border-[#252a38] bg-[#0f1117] px-2.5 py-1.5 text-xs font-mono-num uppercase text-slate-200 placeholder-slate-500 focus:border-emerald-500/60 focus:outline-none"
              />
              <select
                aria-label="Target category"
                value={effectiveTargetGroup}
                onChange={(e) => setTargetGroupId(e.target.value)}
                className="rounded-md border border-[#252a38] bg-[#0f1117] px-2 py-1.5 text-xs text-slate-300 focus:outline-none cursor-pointer max-w-[140px]"
              >
                {groups.map((g) => (
                  <option key={g.id} value={g.id} className="bg-[#151821]">
                    {g.name}
                  </option>
                ))}
              </select>
              <button
                id="matrix-add-ticker-btn"
                type="submit"
                className="inline-flex items-center gap-1 rounded-md border border-[#252a38] bg-[#1b202c] px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-[#252c3d] cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
                Add
              </button>
            </form>
            {addError&&<span role="alert" className="text-xs text-amber-300">{addError}</span>}
            {activeList==='main'&&<button
              type="button"
              onClick={onResetWatchlist}
              title="Reset to default categorized watchlist"
              className="inline-flex items-center gap-1 rounded-md border border-[#252a38] bg-[#0f1117] px-2.5 py-1.5 text-xs text-slate-400 hover:text-slate-200 cursor-pointer"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset
            </button>}
            <button
              type="button"
              onClick={onExportWatchlist}
              title="Download this list and its groups"
              className="inline-flex items-center gap-1 rounded-md border border-[#252a38] bg-[#0f1117] px-2.5 py-1.5 text-xs text-slate-300 hover:text-white cursor-pointer"
            >
              <Download className="h-3.5 w-3.5" />
              Export {isPortfolio?'portfolio.json':'watchlist.json'}
            </button>
          </div>
        </div>

        {/* Categorized Matrix Sections */}
        <div className="space-y-3">
          {visibleGroups.map(({ group, items }) => {
            const isCollapsed = Boolean(collapsedGroups[group.id]);
            const groupBt = backtestAggregates?.by_group[group.id];
            const isRenaming = renamingGroupId === group.id;

            return (
              <div
                key={group.id}
                className="overflow-hidden rounded-lg border border-[#252a38] bg-[#151821]"
              >
                {/* Category Section Header */}
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#252a38] bg-[#12151e] px-4 py-2">
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => toggleCollapse(group.id)}
                      className="text-slate-400 hover:text-slate-100 cursor-pointer"
                    >
                      {isCollapsed ? (
                        <ChevronRight className="h-4 w-4" />
                      ) : (
                        <ChevronDown className="h-4 w-4" />
                      )}
                    </button>

                    {isRenaming ? (
                      <form
                        onSubmit={(e) => {
                          e.preventDefault();
                          handleCommitRename(group.id);
                        }}
                        className="flex items-center gap-1.5"
                      >
                        <input
                          type="text"
                          autoFocus
                          value={renameValue}
                          onChange={(e) => setRenameValue(e.target.value)}
                          onBlur={() => handleCommitRename(group.id)}
                          className="rounded border border-sky-500/60 bg-[#0f1117] px-2 py-0.5 text-xs font-semibold text-slate-100 focus:outline-none"
                        />
                      </form>
                    ) : (
                      <button
                        type="button"
                        onClick={() => toggleCollapse(group.id)}
                        className="text-xs font-semibold uppercase tracking-wider text-slate-200 hover:text-white cursor-pointer"
                      >
                        {group.name}
                      </button>
                    )}

                    <span className="rounded bg-[#1e2433] px-1.5 py-0.5 font-mono-num text-[10px] text-slate-400">
                      {items.length}
                    </span>

                    {groupBt && groupBt.long_trades > 0 && (
                      <span className="hidden sm:inline-flex items-center gap-2 ml-2 font-mono-num text-[11px] text-slate-400">
                        <span className="text-[#252a38]">|</span>
                        <span>
                          0-LA:{' '}
                          <strong
                            className={
                              (groupBt.avg_r ?? 0) >= 0 ? 'text-emerald-400' : 'text-red-400'
                            }
                          >
                            {groupBt.win_rate_pct?.toFixed(0)}% win ·{' '}
                            {(groupBt.avg_r ?? 0) >= 0 ? '+' : ''}
                            {(groupBt.avg_r ?? 0).toFixed(2)}R
                          </strong>{' '}
                          ({groupBt.long_trades}L
                          {groupBt.profit_factor !== null ? ` · PF ${groupBt.profit_factor.toFixed(2)}` : ''})
                        </span>
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      title={`Rename ${group.name}`}
                      onClick={() => {
                        setRenamingGroupId(group.id);
                        setRenameValue(group.name);
                      }}
                      className="rounded p-1 text-slate-500 hover:bg-[#1e2433] hover:text-slate-200 cursor-pointer"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    {groups.length > 1 && (
                      <button
                        type="button"
                        title={`Delete category ${group.name}`}
                        onClick={() => {
                          if (activeGroupId === group.id) setActiveGroupId('all');
                          onDeleteGroup(group.id);
                        }}
                        className="rounded p-1 text-slate-500 hover:bg-red-500/15 hover:text-red-400 cursor-pointer"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                </div>

                {/* Group Table */}
                {!isCollapsed && (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse">
                      <thead>
                        <tr className="border-b border-[#1e2330] bg-[#141720] text-[10px] font-medium uppercase tracking-wider text-slate-500">
                          <th className="py-2 pl-4 pr-3">Ticker</th>
                          <th className="py-2 px-3 text-right">Price &amp; Chg</th>
                          <th className="py-2 px-3 text-center">Confluence</th>
                          <th className="py-2 px-3">Pkg 1 · Elliott Wave</th>
                          <th className="py-2 px-3 text-right">Pkg 1 Backtest (0-LA)</th>
                          <th className="py-2 px-3">Pkg 6 · Relative Strength</th>
                          <th className="py-2 px-3 text-right">52W High</th>
                          <th className="py-2 pl-2 pr-4 text-right w-32">Manage</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#1e2330] text-sm">
                        {items.length === 0 ? (
                          <tr>
                            <td colSpan={8} className="py-4 px-4 text-xs text-slate-500">
                              No tickers in <strong className="text-slate-400">{group.name}</strong>{' '}
                              matching current filters. Use <strong>+ Ticker</strong> above to add one.
                            </td>
                          </tr>
                        ) : (
                          items.map(({ sym, row }) => {
                            if (!row) {
                              const chart=extras.find(x=>x.ticker===sym);
                              return (
                                <tr
                                  key={`${group.id}-${sym}`}
                                  className="group hover:bg-[#1a1f2c]/60 transition-colors"
                                >
                                  <td className="py-2.5 pl-4 pr-3 font-mono-num font-semibold text-slate-300">
                                    {sym}
                                  </td>
                                  <td colSpan={6} className="py-2.5 px-3 text-xs text-slate-500">
                                    {chart?<button onClick={()=>onSelectTicker(sym)} className="text-sky-300">{chart.data_source} · {chart.last_bar_date} · Open chart →</button>:<>Pending next EOD sync — export{' '}
                                    <span className="font-mono-num text-slate-400">watchlist.json</span>{' '}
                                    and run pipeline to fetch Tiingo history.</>}
                                  </td>
                                  <td className="py-2.5 pl-2 pr-4 text-right">
                                    <button
                                      type="button"
                                      onClick={() => onRemoveTicker(sym, group.id)}
                                      title={`Remove ${sym}`}
                                      className="rounded p-1 text-slate-500 hover:bg-red-500/15 hover:text-red-400 cursor-pointer"
                                    >
                                      <X className="h-3.5 w-3.5" />
                                    </button>
                                  </td>
                                </tr>
                              );
                            }

                            const tf = row.timeframes[timeframe];
                            const p1 = tf.packages.pkg1_elliott_wave;
                            const p6 = tf.packages.pkg6_relative_strength;
                            const posChg = row.change_pct >= 0;

                            return (
                              <tr
                                key={`${group.id}-${sym}`}
                                onClick={() => onSelectTicker(sym, 'pkg1_elliott_wave')}
                                className="group hover:bg-[#1a1f2c]/80 transition-colors cursor-pointer"
                              >
                                <td className="py-2.5 pl-4 pr-3">
                                  <div className="flex items-center gap-2">
                                    <span className="font-mono-num font-semibold text-slate-100">
                                      {sym}
                                    </span>
                                    {tf.a_plus_setup && (
                                      <span className="inline-flex items-center gap-1 rounded border border-emerald-400/50 bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                                        <Sparkles className="h-2.5 w-2.5" />
                                        A+
                                      </span>
                                    )}
                                  </div>
                                </td>
                                <td className="py-2.5 px-3 text-right font-mono-num">
                                  <div className="text-slate-100 font-medium">
                                    ${row.price.toFixed(2)}
                                  </div>
                                  <div
                                    className={`text-[11px] ${
                                      posChg ? 'text-emerald-400' : 'text-red-400'
                                    }`}
                                  >
                                    {posChg ? '+' : ''}
                                    {row.change_pct.toFixed(2)}%
                                  </div>
                                </td>
                                <td className="py-2.5 px-3 text-center">
                                  <span
                                    className={`inline-flex items-center justify-center rounded-md border px-2 py-0.5 font-mono-num text-xs font-semibold ${
                                      tf.confluence.bullish === tf.confluence.total
                                        ? 'border-emerald-500/35 bg-emerald-500/15 text-emerald-300'
                                        : tf.confluence.bullish > 0
                                          ? 'border-amber-500/35 bg-amber-500/12 text-amber-300'
                                          : 'border-[#2c3345] bg-[#0f1117] text-slate-400'
                                    }`}
                                  >
                                    {tf.confluence.bullish}/{tf.confluence.total}
                                  </span>
                                </td>
                                <td className="py-2.5 px-3">
                                  <button
                                    type="button"
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      onSelectTicker(sym, 'pkg1_elliott_wave');
                                    }}
                                    className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${statusPillClasses(
                                      p1.status,
                                      p1.a_plus_setup,
                                    )}`}
                                  >
                                    {p1.badge}
                                  </button>
                                </td>
                                <td className="py-2.5 px-3 text-right font-mono-num text-xs">
                                  {tf.pkg1_backtest && tf.pkg1_backtest.long_trades > 0 ? (
                                    <div>
                                      <span
                                        className={
                                          (tf.pkg1_backtest.avg_r ?? 0) >= 0
                                            ? 'text-emerald-400 font-medium'
                                            : 'text-red-400 font-medium'
                                        }
                                      >
                                        {tf.pkg1_backtest.win_rate_pct?.toFixed(0)}% ·{' '}
                                        {(tf.pkg1_backtest.avg_r ?? 0) >= 0 ? '+' : ''}
                                        {(tf.pkg1_backtest.avg_r ?? 0).toFixed(2)}R
                                      </span>
                                      <div className="text-[10px] text-slate-500">
                                        {tf.pkg1_backtest.long_trades}L /{' '}
                                        {tf.pkg1_backtest.warning_signals}W
                                      </div>
                                    </div>
                                  ) : (
                                    <span className="text-slate-500">—</span>
                                  )}
                                </td>
                                <td className="py-2.5 px-3">
                                  <button
                                    type="button"
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      onSelectTicker(sym, 'pkg6_relative_strength');
                                    }}
                                    className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${statusPillClasses(
                                      p6.status,
                                    )}`}
                                  >
                                    <span>{p6.badge}</span>
                                    {tf.rs_rank && (
                                      <span className="font-mono-num text-[10px] opacity-75">
                                        #{tf.rs_rank}
                                      </span>
                                    )}
                                  </button>
                                </td>
                                <td className="py-2.5 px-3 text-right font-mono-num text-xs text-slate-300">
                                  {tf.dist_52w_high_pct !== null
                                    ? `${tf.dist_52w_high_pct.toFixed(1)}%`
                                    : '—'}
                                </td>
                                <td
                                  className="py-2.5 pl-2 pr-4 text-right"
                                  onClick={(e) => e.stopPropagation()}
                                >
                                  <div className="inline-flex items-center justify-end gap-1 opacity-0 group-hover:opacity-100 focus-within:opacity-100 transition-opacity">
                                    {groups.length > 1 && (
                                      <select
                                        aria-label={`Move ${sym} to category`}
                                        value={group.id}
                                        onChange={(e) =>
                                          onMoveTicker(sym, group.id, e.target.value)
                                        }
                                        className="rounded border border-[#252a38] bg-[#0f1117] px-1.5 py-0.5 text-[10px] text-slate-300 focus:outline-none cursor-pointer max-w-[92px]"
                                      >
                                        {groups.map((dest) => (
                                          <option
                                            key={dest.id}
                                            value={dest.id}
                                            className="bg-[#151821]"
                                          >
                                            {dest.name}
                                          </option>
                                        ))}
                                      </select>
                                    )}
                                    <button
                                      type="button"
                                      onClick={() => onRemoveTicker(sym, group.id)}
                                      title={`Remove ${sym} from ${group.name}`}
                                      className="rounded p-1 text-slate-500 hover:bg-red-500/15 hover:text-red-400 cursor-pointer"
                                    >
                                      <X className="h-3.5 w-3.5" />
                                    </button>
                                  </div>
                                </td>
                              </tr>
                            );
                          })
                        )}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </main>
  );
}
