import { useMemo, useState } from 'react';
import {
  ArrowUpDown,
  Download,
  Plus,
  RotateCcw,
  Search,
  Sparkles,
  X,
} from 'lucide-react';
import type {
  IndexTickerRow,
  PackageId,
  StatusType,
  TimeframeKey,
} from '../types';

interface ConfluenceMatrixProps {
  rows: IndexTickerRow[];
  watchlist: string[];
  timeframe: TimeframeKey;
  onTimeframeChange: (tf: TimeframeKey) => void;
  onSelectTicker: (ticker: string, pkg?: PackageId) => void;
  onAddTicker: (sym: string) => void;
  onRemoveTicker: (sym: string) => void;
  onResetWatchlist: () => void;
  onExportWatchlist: () => void;
}

type SortKey = 'confluence' | 'change' | 'rs' | 'ticker';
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
  rows,
  watchlist,
  timeframe,
  onTimeframeChange,
  onSelectTicker,
  onAddTicker,
  onRemoveTicker,
  onResetWatchlist,
  onExportWatchlist,
}: ConfluenceMatrixProps) {
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState<SortKey>('confluence');
  const [newTicker, setNewTicker] = useState('');

  const rowMap = useMemo(() => {
    const m = new Map<string, IndexTickerRow>();
    for (const r of rows) m.set(r.ticker, r);
    return m;
  }, [rows]);

  const filtered = useMemo(() => {
    const q = search.trim().toUpperCase();
    const list = watchlist
      .filter((sym) => !q || sym.includes(q))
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

    list.sort((a, b) => {
      if (!a.row && !b.row) return a.sym.localeCompare(b.sym);
      if (!a.row) return 1;
      if (!b.row) return -1;
      const tfA = a.row.timeframes[timeframe];
      const tfB = b.row.timeframes[timeframe];
      if (sortBy === 'confluence') {
        if (tfB.a_plus_setup !== tfA.a_plus_setup) return tfB.a_plus_setup ? 1 : -1;
        const diff = tfB.confluence.bullish - tfA.confluence.bullish;
        if (diff !== 0) return diff;
        return (tfA.rs_rank ?? 999) - (tfB.rs_rank ?? 999);
      }
      if (sortBy === 'rs') {
        return (tfA.rs_rank ?? 999) - (tfB.rs_rank ?? 999);
      }
      if (sortBy === 'change') {
        return b.row.change_pct - a.row.change_pct;
      }
      return a.sym.localeCompare(b.sym);
    });
    return list;
  }, [rowMap, search, sortBy, statusFilter, timeframe, watchlist]);

  const summaryStats = useMemo(() => {
    let bullish = 0;
    let aPlus = 0;
    let exhaustion = 0;
    for (const sym of watchlist) {
      const r = rowMap.get(sym);
      if (!r) continue;
      const tf = r.timeframes[timeframe];
      if (tf.confluence.bullish === tf.confluence.total) bullish += 1;
      if (tf.a_plus_setup) aPlus += 1;
      if (tf.packages.pkg1_elliott_wave.badge.includes('Exhaustion')) exhaustion += 1;
    }
    return { bullish, aPlus, exhaustion };
  }, [rowMap, timeframe, watchlist]);

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTicker.trim()) return;
    onAddTicker(newTicker);
    setNewTicker('');
  };

  return (
    <main className="flex-1 overflow-y-auto px-4 py-5 sm:px-6">
      <div className="mx-auto max-w-7xl space-y-4">
        {/* Top Title + Summary Strip */}
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="text-lg font-semibold tracking-tight text-slate-100">
              Confluence Matrix
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Phase 1 Active Packages: Elliott Wave &amp; Trend Structure (Pkg 1) and Relative Strength vs SPY (Pkg 6).
              Click any row or signal badge to launch the Chart Workbench.
            </p>
          </div>
          <div className="flex items-center gap-2 font-mono-num text-xs">
            <div className="rounded-md border border-[#252a38] bg-[#151821] px-3 py-1.5">
              <span className="text-slate-500 mr-2">FULL CONFLUENCE</span>
              <span className="text-emerald-400 font-semibold">{summaryStats.bullish}</span>
            </div>
            <div className="rounded-md border border-[#252a38] bg-[#151821] px-3 py-1.5">
              <span className="text-slate-500 mr-2">A+ SETUPS</span>
              <span className="text-emerald-300 font-semibold">{summaryStats.aPlus}</span>
            </div>
            <div className="rounded-md border border-[#252a38] bg-[#151821] px-3 py-1.5">
              <span className="text-slate-500 mr-2">W5 ALERTS</span>
              <span className="text-red-400 font-semibold">{summaryStats.exhaustion}</span>
            </div>
          </div>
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
                className="w-36 rounded-md border border-[#252a38] bg-[#0f1117] py-1.5 pl-8 pr-2.5 text-xs text-slate-200 placeholder-slate-500 focus:border-slate-500 focus:outline-none"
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

          {/* Watchlist inline controls */}
          <div className="flex flex-wrap items-center gap-2">
            <form onSubmit={handleAdd} className="flex items-center gap-1">
              <input
                id="matrix-add-ticker-input"
                type="text"
                value={newTicker}
                onChange={(e) => setNewTicker(e.target.value.toUpperCase())}
                placeholder="+ Add ticker"
                maxLength={10}
                className="w-28 rounded-md border border-[#252a38] bg-[#0f1117] px-2.5 py-1.5 text-xs font-mono-num uppercase text-slate-200 placeholder-slate-500 focus:border-emerald-500/60 focus:outline-none"
              />
              <button
                id="matrix-add-ticker-btn"
                type="submit"
                className="inline-flex items-center gap-1 rounded-md border border-[#252a38] bg-[#1b202c] px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-[#252c3d] cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
                Add
              </button>
            </form>
            <button
              type="button"
              onClick={onResetWatchlist}
              title="Reset to default 12-ticker watchlist"
              className="inline-flex items-center gap-1 rounded-md border border-[#252a38] bg-[#0f1117] px-2.5 py-1.5 text-xs text-slate-400 hover:text-slate-200 cursor-pointer"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset
            </button>
            <button
              type="button"
              onClick={onExportWatchlist}
              title="Download watchlist.json for the next Tiingo EOD pipeline run"
              className="inline-flex items-center gap-1 rounded-md border border-[#252a38] bg-[#0f1117] px-2.5 py-1.5 text-xs text-slate-300 hover:text-white cursor-pointer"
            >
              <Download className="h-3.5 w-3.5" />
              Export watchlist.json
            </button>
          </div>
        </div>

        {/* Matrix Table */}
        <div className="overflow-x-auto rounded-lg border border-[#252a38] bg-[#151821]">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[#252a38] bg-[#12151e] text-[11px] font-medium uppercase tracking-wider text-slate-400">
                <th className="py-2.5 pl-4 pr-3">Ticker</th>
                <th className="py-2.5 px-3 text-right">Price &amp; Chg</th>
                <th className="py-2.5 px-3 text-center">Confluence</th>
                <th className="py-2.5 px-3">Pkg 1 · Elliott Wave</th>
                <th className="py-2.5 px-3 text-right">Pkg 1 Backtest (0-LA)</th>
                <th className="py-2.5 px-3">Pkg 6 · Relative Strength</th>
                <th className="py-2.5 px-3 text-right">Mansfield RS</th>
                <th className="py-2.5 px-3 text-right">52W High</th>
                <th className="py-2.5 pl-2 pr-4 text-right w-10"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1e2330] text-sm">
              {filtered.map(({ sym, row }) => {
                if (!row) {
                  return (
                    <tr
                      key={sym}
                      className="group hover:bg-[#1a1f2c]/60 transition-colors"
                    >
                      <td className="py-3 pl-4 pr-3 font-mono-num font-semibold text-slate-300">
                        {sym}
                      </td>
                      <td colSpan={7} className="py-3 px-3 text-xs text-slate-500">
                        Pending next EOD sync — export{' '}
                        <span className="font-mono-num text-slate-400">watchlist.json</span> and
                        run pipeline to fetch Tiingo history.
                      </td>
                      <td className="py-3 pl-2 pr-4 text-right">
                        <button
                          type="button"
                          onClick={() => onRemoveTicker(sym)}
                          title={`Remove ${sym}`}
                          className="rounded p-1 text-slate-500 opacity-0 group-hover:opacity-100 hover:bg-red-500/15 hover:text-red-400 transition-all cursor-pointer"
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
                    key={sym}
                    onClick={() => onSelectTicker(sym, 'pkg1_elliott_wave')}
                    className="group hover:bg-[#1a1f2c]/80 transition-colors cursor-pointer"
                  >
                    <td className="py-3 pl-4 pr-3">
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
                    <td className="py-3 px-3 text-right font-mono-num">
                      <div className="text-slate-100 font-medium">${row.price.toFixed(2)}</div>
                      <div
                        className={`text-[11px] ${
                          posChg ? 'text-emerald-400' : 'text-red-400'
                        }`}
                      >
                        {posChg ? '+' : ''}
                        {row.change_pct.toFixed(2)}%
                      </div>
                    </td>
                    <td className="py-3 px-3 text-center">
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
                    <td className="py-3 px-3">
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
                    <td className="py-3 px-3 text-right font-mono-num text-xs">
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
                            {tf.pkg1_backtest.long_trades}L / {tf.pkg1_backtest.warning_signals}W
                          </div>
                        </div>
                      ) : (
                        <span className="text-slate-500">—</span>
                      )}
                    </td>
                    <td className="py-3 px-3">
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
                    <td className="py-3 px-3 text-right font-mono-num text-xs">
                      <span
                        className={
                          (tf.mansfield_rs ?? 0) >= 0 ? 'text-emerald-400' : 'text-red-400'
                        }
                      >
                        {tf.mansfield_rs !== null
                          ? `${tf.mansfield_rs >= 0 ? '+' : ''}${tf.mansfield_rs.toFixed(1)}`
                          : '—'}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-right font-mono-num text-xs text-slate-300">
                      {tf.dist_52w_high_pct !== null ? `${tf.dist_52w_high_pct.toFixed(1)}%` : '—'}
                    </td>
                    <td className="py-3 pl-2 pr-4 text-right">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onRemoveTicker(sym);
                        }}
                        title={`Remove ${sym}`}
                        className="rounded p-1 text-slate-500 opacity-0 group-hover:opacity-100 hover:bg-red-500/15 hover:text-red-400 transition-all cursor-pointer"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </main>
  );
}
