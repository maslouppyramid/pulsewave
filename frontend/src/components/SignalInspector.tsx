import { WaveCountPanel } from './WaveCountPanel';
import { useState } from 'react';
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  History,
  ShieldAlert,
  Sparkles,
  Target,
  XCircle,
} from 'lucide-react';
import type {
  BacktestSignal,
  PackageId,
  PackageVariantData,
  StatusType,
  WaveCycleItem,
} from '../types';
export type InspectorTab = 'legacy' | 'live' | 'history';

interface SignalInspectorProps {
  timeframe: 'daily' | 'weekly';
  through?: string;
  version?: string;
  ticker: string;
  activePackage: PackageId;
  variant: PackageVariantData | null;
  inspectorTab: InspectorTab;
  onInspectorTabChange: (t: InspectorTab) => void;
  isolatedCycleId: number | null;
  selectedTradeId: number | null;
  onSelectCycle: (cycle: WaveCycleItem) => void;
  onSelectTrade: (trade: BacktestSignal) => void;
}

function statusBadgeStyle(status: StatusType, aPlus?: boolean): string {
  if (aPlus) return 'border-emerald-400/50 bg-emerald-500/20 text-emerald-300';
  if (status === 'bullish') return 'border-emerald-500/35 bg-emerald-500/15 text-emerald-300';
  if (status === 'bearish') return 'border-red-500/35 bg-red-500/15 text-red-300';
  return 'border-amber-500/35 bg-amber-500/15 text-amber-300';
}

function fmtPrice(v: number | null | undefined): string {
  return v !== null && v !== undefined ? `$${v.toFixed(2)}` : '—';
}

function fmtZone(zone: [number, number] | null | undefined, fallback: number | null | undefined): string {
  if (zone && zone.length === 2) {
    return `$${zone[0].toFixed(2)} – $${zone[1].toFixed(2)}`;
  }
  return fmtPrice(fallback);
}

export function SignalInspector({
  timeframe, through, version,
  ticker,
  activePackage,
  variant,
  inspectorTab: tab,
  onInspectorTabChange: setTab,
  isolatedCycleId,
  selectedTradeId,
  onSelectCycle,
  onSelectTrade,
}: SignalInspectorProps) {
  const [checklistOpen, setChecklistOpen] = useState(true);

  if (!variant) {
    return (
      <aside className="flex w-96 shrink-0 flex-col border-l border-[#252a38] bg-[#151821] p-4 text-xs text-slate-400">
        Select a ticker to inspect active technical signals.
      </aside>
    );
  }

  const isPkg1 = activePackage === 'pkg1_elliott_wave';
  const w5Card = variant.scorecards.wave5_exhaustion;
  const entryCard = variant.scorecards.entry_reaction;
  const aPlusCard = variant.scorecards.a_plus;
  const commentary = variant.commentary;
  const waveHistory = variant.wave_history ?? [];
  const backtest = variant.backtest ?? null;
  const map = isPkg1 ? variant.wave_map : undefined;
  const btSum = backtest?.summary ?? null;

  return (
    <aside className="flex w-full lg:w-[410px] shrink-0 flex-col border-l border-[#252a38] bg-[#151821] overflow-hidden">
      <div className="flex justify-between border-b border-[#252a38] px-3 py-1 text-[11px] text-slate-400">
        <span>Last bar {through}</span>
        <span>{map && tab === 'live' ? 'Weekly map ' + map.version : (isPkg1 ? 'Elliott Wave' : 'Watchlist RS') + ' · ' + (version ?? 'legacy')}</span>
      </div>
      {/* Top Tab Bar for Package 1 (Live Setup vs Past Waves & Backtest) */}
      {isPkg1 && (
        <div className="shrink-0 flex items-center gap-1 border-b border-[#252a38] bg-[#12151e] px-3 py-2">
          <button
            id="inspector-tab-live"
            type="button"
            onClick={() => setTab('live')}
            className={`flex-1 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
              tab === 'live'
                ? 'bg-[#1e2433] text-slate-100'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            {map ? 'Count' : 'Live Setup'}
          </button>
          {map && <button type="button" id="inspector-tab-legacy" onClick={() => setTab('legacy')}
            className={`flex-1 rounded-md py-1.5 text-xs cursor-pointer ${tab === 'legacy' ? 'bg-[#1e2433] text-white' : 'text-slate-400'}`}>v1.2 setup</button>}
          <button
            id="inspector-tab-history"
            type="button"
            onClick={() => setTab('history')}
            className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
              tab === 'history'
                ? 'bg-[#1e2433] text-emerald-300'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <History className="h-3.5 w-3.5" />
            <span>{map ? 'v1.2 history' : 'Past Waves & Backtest'}</span>
            {!map && btSum && (
              <span className="rounded bg-[#0f1117] px-1.5 py-0.5 font-mono-num text-[10px] text-slate-300">
                {btSum.long_trades + btSum.warning_signals}
              </span>
            )}
          </button>
        </div>
      )}

      <div className="flex-1 overflow-y-auto space-y-4 p-4">
        {map && tab !== 'live' && <p className="text-xs text-amber-300">Legacy v1.2 chart and simulation. These results belong to the earlier rules.</p>}
        {map && tab === 'live' ? <WaveCountPanel map={map} ticker={ticker} daily={timeframe === 'daily'}
          selected={isolatedCycleId} select={onSelectCycle}/> : isPkg1 && tab === 'history' ? (
          <>
            {/* Walk-Forward Backtest Summary Card */}
            <div className="rounded-lg border border-[#252a38] bg-[#0f1117] p-3 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-200">
                  Walk-Forward Backtest · {ticker}
                </span>
                <span className="font-mono-num text-[10px] text-emerald-400">
                  ZERO LOOKAHEAD
                </span>
              </div>
              {backtest && (
                <p className="text-[11px] leading-relaxed text-slate-400">
                  {backtest.methodology}{' '}
                  {backtest.window_start && backtest.window_end && (
                    <span className="font-mono-num text-slate-300">
                      ({backtest.window_start} → {backtest.window_end})
                    </span>
                  )}
                </p>
              )}

              {!map && btSum && (
                <div className="grid grid-cols-3 gap-2 font-mono-num">
                  <MetricTile
                    label="LONG WIN RATE"
                    value={
                      btSum.win_rate_pct !== null
                        ? `${btSum.win_rate_pct.toFixed(0)}% (${btSum.long_wins}/${btSum.long_trades})`
                        : '0 trades'
                    }
                    accent={
                      btSum.win_rate_pct !== null
                        ? btSum.win_rate_pct >= 50
                          ? 'text-emerald-400'
                          : 'text-amber-300'
                        : undefined
                    }
                  />
                  <MetricTile
                    label="AVG RETURN"
                    value={
                      btSum.avg_return_pct !== null
                        ? `${btSum.avg_return_pct >= 0 ? '+' : ''}${btSum.avg_return_pct.toFixed(1)}%`
                        : '—'
                    }
                    accent={
                      btSum.avg_return_pct !== null
                        ? btSum.avg_return_pct >= 0
                          ? 'text-emerald-400'
                          : 'text-red-400'
                        : undefined
                    }
                  />
                  <MetricTile
                    label="AVG R / PF"
                    value={
                      btSum.avg_r !== null
                        ? `${btSum.avg_r >= 0 ? '+' : ''}${btSum.avg_r.toFixed(2)}R`
                        : '—'
                    }
                    accent={
                      btSum.avg_r !== null
                        ? btSum.avg_r >= 0
                          ? 'text-emerald-400'
                          : 'text-red-400'
                        : undefined
                    }
                  />
                  <MetricTile
                    label="PROFIT FACTOR"
                    value={btSum.profit_factor !== null ? btSum.profit_factor.toFixed(2) : '—'}
                  />
                  <MetricTile
                    label="AVG MFE / MAE"
                    value={
                      btSum.avg_mfe_pct !== null && btSum.avg_mae_pct !== null
                        ? `+${btSum.avg_mfe_pct.toFixed(0)}% / ${btSum.avg_mae_pct.toFixed(0)}%`
                        : '—'
                    }
                  />
                  <MetricTile
                    label="WARN ACCURACY"
                    value={
                      btSum.warning_accuracy_pct !== null
                        ? `${btSum.warning_accuracy_pct.toFixed(0)}% (${btSum.warnings_accurate}/${btSum.warning_signals})`
                        : '0 warns'
                    }
                    accent={
                      btSum.warning_accuracy_pct !== null && btSum.warning_accuracy_pct >= 65
                        ? 'text-amber-300'
                        : undefined
                    }
                  />
                </div>
              )}
            </div>

            {/* Historical Walk-Forward Signals Ledger */}
            <div className="rounded-lg border border-[#252a38] bg-[#0f1117] p-3 space-y-2">
              <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <span>Walk-Forward Signal Log</span>
                <span className="text-[10px] font-normal text-slate-500">Click to audit trade bracket</span>
              </div>
              {backtest && backtest.signals.length > 0 ? (
                <div className="space-y-1.5 max-h-72 overflow-y-auto pr-1">
                  {backtest.signals.map((sig) => {
                    const isLong = sig.kind === 'long';
                    const posRet = sig.return_pct >= 0;
                    const selected = selectedTradeId === sig.id;
                    return (
                      <button
                        key={sig.id}
                        type="button"
                        onClick={() => onSelectTrade(sig)}
                        className={`w-full text-left rounded border px-2.5 py-2 transition-colors cursor-pointer ${
                          selected
                            ? 'border-sky-400 bg-sky-500/12'
                            : 'border-[#1e2433] bg-[#151821] hover:border-slate-500/70'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-1.5 min-w-0">
                            <span
                              className={`inline-block h-2 w-2 rounded-full shrink-0 ${
                                isLong
                                  ? sig.won
                                    ? 'bg-emerald-400'
                                    : 'bg-red-400'
                                  : sig.won
                                    ? 'bg-amber-400'
                                    : 'bg-slate-500'
                              }`}
                            />
                            <span className="text-xs font-medium text-slate-100 truncate">
                              {sig.badge}
                            </span>
                            <span className="font-mono-num text-[10px] text-slate-500">
                              {sig.entry_date}
                            </span>
                          </div>
                          <span
                            className={`font-mono-num text-xs font-semibold shrink-0 ${
                              isLong
                                ? posRet
                                  ? 'text-emerald-400'
                                  : 'text-red-400'
                                : sig.won
                                  ? 'text-amber-300'
                                  : 'text-slate-400'
                            }`}
                          >
                            {isLong
                              ? `${posRet ? '+' : ''}${sig.return_pct.toFixed(1)}%`
                              : sig.mfe_pct !== null && sig.mfe_pct > 0
                                ? `-${sig.mfe_pct.toFixed(0)}% drop`
                                : `${sig.return_pct >= 0 ? '+' : ''}${sig.return_pct.toFixed(1)}%`}
                          </span>
                        </div>
                        <div className="mt-1 flex items-center justify-between font-mono-num text-[10px] text-slate-400">
                          <span>
                            ${sig.entry_price.toFixed(2)} → ${sig.exit_price.toFixed(2)}
                            {sig.invalidation ? ` (inv $${sig.invalidation.toFixed(2)})` : ''}
                          </span>
                          <span className="text-slate-300">
                            {sig.outcome}
                            {sig.r_multiple !== null
                              ? ` · ${sig.r_multiple >= 0 ? '+' : ''}${sig.r_multiple.toFixed(2)}R`
                              : ''}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              ) : (
                <div className="text-xs text-slate-500 py-2">
                  No actionable setups fired in this lookback window under current sensitivity.
                </div>
              )}
            </div>

            {/* Historical Wave Cycles Audit Log */}
            <div className="rounded-lg border border-[#252a38] bg-[#0f1117] p-3 space-y-2">
              <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <span>Detected Macro Cycles ({waveHistory.length})</span>
                <span className="text-[10px] font-normal text-slate-500">Click to isolate &amp; show Fibs</span>
              </div>
              <div className="space-y-1.5 max-h-72 overflow-y-auto pr-1">
                {waveHistory.map((cyc) => {
                  const isolated = isolatedCycleId === cyc.cycle_id;
                  return (
                    <button
                      key={cyc.cycle_id}
                      type="button"
                      onClick={() => onSelectCycle(cyc)}
                      className={`w-full text-left rounded border px-2.5 py-2 transition-colors cursor-pointer ${
                        isolated
                          ? 'border-sky-400 bg-sky-500/14'
                          : cyc.status === 'active'
                            ? 'border-emerald-500/40 bg-emerald-500/8 hover:border-emerald-400/70'
                            : cyc.status === 'invalidated'
                              ? 'border-red-500/25 bg-[#151821] hover:border-red-400/50'
                              : 'border-[#1e2433] bg-[#151821] hover:border-slate-500/70'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-medium text-slate-100 truncate">
                          C{cyc.cycle_id} · {cyc.label}
                        </span>
                        <span
                          className={`font-mono-num text-xs font-semibold shrink-0 ${
                            cyc.change_pct >= 0 ? 'text-emerald-400' : 'text-red-400'
                          }`}
                        >
                          {cyc.change_pct >= 0 ? '+' : ''}
                          {cyc.change_pct.toFixed(1)}%
                        </span>
                      </div>
                      <div className="mt-0.5 flex items-center justify-between font-mono-num text-[10px] text-slate-400">
                        <span>
                          {cyc.start_date} → {cyc.end_date}
                        </span>
                        <span>
                          ${cyc.start_price.toFixed(2)} → ${cyc.end_price.toFixed(2)}
                        </span>
                      </div>
                      <div className="mt-1 flex items-center justify-between text-[10px] text-slate-500">
                        <span className="truncate">{cyc.fib_summary}</span>
                        <span className="font-mono-num text-slate-400 shrink-0 ml-2">
                          Rules {cyc.rules_passed}/{cyc.rules_total}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </>
        ) : (
          <>
            {/* Header & Active Setup Status */}
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Signal Inspector · {ticker}
                </span>
                <div className="flex items-center gap-1.5">
                  {variant.a_plus_setup && (
                    <span className="inline-flex items-center gap-1 rounded border border-emerald-400/50 bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                      <Sparkles className="h-3 w-3" />
                      A+ Setup
                    </span>
                  )}
                  <span
                    className={`rounded-md border px-2 py-0.5 text-[11px] font-semibold ${statusBadgeStyle(
                      variant.status,
                      variant.a_plus_setup,
                    )}`}
                  >
                    {variant.badge}
                  </span>
                </div>
              </div>

              <h2 className="text-sm font-semibold text-slate-100 leading-snug">
                {variant.title}
              </h2>
              <p className="text-xs leading-relaxed text-slate-300">{variant.summary}</p>

              {/* Compact Walk-Forward Confidence Strip on Live Setup Tab */}
              {isPkg1 && btSum && (
                <button
                  type="button"
                  onClick={() => setTab('history')}
                  className="w-full flex items-center justify-between rounded-md border border-[#252a38] bg-[#0f1117] px-2.5 py-1.5 text-[11px] hover:border-emerald-500/40 transition-colors cursor-pointer"
                >
                  <span className="inline-flex items-center gap-1.5 text-slate-400">
                    <History className="h-3.5 w-3.5 text-emerald-400" />
                    Walk-Forward ({waveHistory.length} cycles)
                  </span>
                  <span className="font-mono-num text-slate-200">
                    {btSum.long_trades > 0 && btSum.win_rate_pct !== null
                      ? `${btSum.win_rate_pct.toFixed(0)}% win · ${
                          (btSum.avg_r ?? 0) >= 0 ? '+' : ''
                        }${(btSum.avg_r ?? 0).toFixed(2)}R (${btSum.long_trades})`
                      : `${btSum.warning_signals} warnings`}
                  </span>
                </button>
              )}

              {(variant.correction_type || variant.alternation_note) && (
                <div className="rounded-md border border-[#252a38] bg-[#0f1117] px-2.5 py-2 text-[11px] space-y-1">
                  {variant.correction_type && (
                    <div className="text-slate-300">
                      <span className="text-slate-500">Structure: </span>
                      <span className="font-medium text-sky-300">{variant.correction_type}</span>
                    </div>
                  )}
                  {variant.alternation_note && (
                    <div className="text-slate-400">{variant.alternation_note}</div>
                  )}
                </div>
              )}
            </div>

            {/* Hard Key Levels */}
            <div className="rounded-lg border border-[#252a38] bg-[#0f1117] p-3">
              <div className="mb-2 flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <span className="inline-flex items-center gap-1.5">
                  <Target className="h-3.5 w-3.5 text-emerald-400" />
                  Key Levels
                </span>
                <span className="font-mono-num text-[10px] text-slate-500">
                  CLOSE-BASED INVALIDATION
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2 font-mono-num">
                <div className="rounded border border-[#1e2433] bg-[#151821] p-2">
                  <div className="text-[10px] text-slate-500">TARGET ZONE</div>
                  <div className="mt-0.5 text-xs font-semibold text-emerald-400">
                    {fmtZone(variant.levels.target_zone, variant.levels.target)}
                  </div>
                </div>
                <div className="rounded border border-[#1e2433] bg-[#151821] p-2">
                  <div className="text-[10px] text-slate-500">KEY SUPPORT</div>
                  <div className="mt-0.5 text-xs font-semibold text-sky-300">
                    {fmtZone(variant.levels.support_zone, variant.levels.support)}
                  </div>
                </div>
                <div className="rounded border border-red-500/25 bg-red-500/5 p-2">
                  <div className="text-[10px] text-red-400/80">INVALIDATION</div>
                  <div className="mt-0.5 text-xs font-semibold text-red-400">
                    {fmtPrice(variant.levels.invalidation)}
                  </div>
                </div>
              </div>
            </div>

            {/* Actionable Trade Plan (211-Ticker Benchmark Strategy) */}
            {isPkg1 && variant.trade_plan && (
              <div id="pkg1-trade-plan" className="rounded-lg border border-sky-500/30 bg-[#0f1117] p-3 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-sky-300">
                      Actionable Trade Plan
                    </div>
                    <div className="text-[10px] text-slate-400 truncate">
                      {version === 'v1.2' && variant.trade_plan.strategy_profile?.startsWith('Daily v1.1')
                        ? variant.trade_plan.strategy_profile.replace('Daily v1.1', 'Daily longs v1.1 · warnings v2')
                        : variant.trade_plan.strategy_profile}
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0 font-mono-num">
                    {variant.trade_plan.reward_risk_ratio !== null && (
                      <span className="rounded border border-emerald-500/35 bg-emerald-500/12 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                        {variant.trade_plan.reward_risk_ratio.toFixed(1)}:1 R:R
                      </span>
                    )}
                    <span
                      className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${
                        variant.trade_plan.action === 'ENTER_LONG' || variant.trade_plan.action === 'BUY_STOP'
                          ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                          : variant.trade_plan.action === 'TAKE_PROFIT_WARN' || variant.trade_plan.action === 'AVOID'
                            ? 'border-red-500/40 bg-red-500/15 text-red-300'
                            : 'border-amber-500/40 bg-amber-500/15 text-amber-300'
                      }`}
                    >
                      {variant.trade_plan.action.replace('_', ' ')}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-1.5 font-mono-num text-[11px]">
                  <div className="rounded border border-[#1e2433] bg-[#151821] px-2 py-1.5">
                    <div className="text-[9px] text-slate-500">ENTRY TRIGGER</div>
                    <div className="text-xs font-semibold text-sky-300">
                      {fmtPrice(variant.trade_plan.entry_trigger)}
                    </div>
                  </div>
                  <div className="rounded border border-red-500/20 bg-red-500/5 px-2 py-1.5">
                    <div className="text-[9px] text-red-400/80">CLOSE STOP</div>
                    <div className="text-xs font-semibold text-red-400">
                      {fmtPrice(variant.trade_plan.stop_price)}
                    </div>
                  </div>
                  <div className="rounded border border-[#1e2433] bg-[#151821] px-2 py-1.5">
                    <div className="text-[9px] text-slate-500">+1.5R SCALE (33%)</div>
                    <div className="text-xs font-semibold text-teal-300">
                      {fmtPrice(variant.trade_plan.partial_15r_price)}
                    </div>
                  </div>
                  <div className="rounded border border-emerald-500/20 bg-emerald-500/5 px-2 py-1.5">
                    <div className="text-[9px] text-emerald-400/80">TARGET</div>
                    <div className="text-xs font-semibold text-emerald-400">
                      {fmtPrice(variant.trade_plan.target_price)}
                    </div>
                  </div>
                </div>

                <div className="space-y-1 text-[11px] leading-snug">
                  <div className="text-slate-200">{variant.trade_plan.entry_rule}</div>
                  <div className="text-slate-400">{variant.trade_plan.exit_rule}</div>
                </div>

                {variant.trade_plan.active_gates.length > 0 && (
                  <ul className="space-y-1 border-t border-[#1e2433] pt-2">
                    {variant.trade_plan.active_gates.map((gate) => (
                      <li key={gate.label} className="flex items-start gap-1.5 text-[10px]">
                        {gate.passed ? (
                          <CheckCircle2 className="mt-0.5 h-3 w-3 shrink-0 text-emerald-400" />
                        ) : (
                          <XCircle className="mt-0.5 h-3 w-3 shrink-0 text-amber-400" />
                        )}
                        <div className="min-w-0">
                          <span className={gate.passed ? 'text-slate-200' : 'text-amber-200/90'}>
                            {gate.label}
                          </span>
                          {gate.detail && (
                            <span className="ml-1 text-slate-500">— {gate.detail}</span>
                          )}
                        </div>
                      </li>
                    ))}
                  </ul>
                )}

                <div className="space-y-1 border-t border-[#1e2433] pt-2 text-[10px] leading-snug">
                  <div className="text-emerald-300/90">
                    <span className="font-semibold">Primary: </span>
                    {variant.trade_plan.primary_scenario}
                  </div>
                  <div className="text-red-300/85">
                    <span className="font-semibold">Alternate / Inval: </span>
                    {variant.trade_plan.alternate_scenario}
                  </div>
                </div>
              </div>
            )}

            {/* Wave 5 Exhaustion Scorecard */}
            {w5Card && (
              <div
                className={`rounded-lg border p-3 ${
                  w5Card.threshold_alert
                    ? 'border-red-500/40 bg-red-500/8'
                    : 'border-amber-500/30 bg-amber-500/6'
                }`}
              >
                <div className="mb-2 flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-100">
                    <ShieldAlert className="h-3.5 w-3.5 text-red-400" />
                    {w5Card.title}
                  </span>
                  <span className="font-mono-num text-xs font-bold text-red-300">
                    {w5Card.score}/{w5Card.total}
                  </span>
                </div>
                {w5Card.threshold_alert && (
                  <div className="mb-2 rounded border border-red-500/35 bg-red-500/15 px-2 py-1 text-[11px] font-semibold text-red-200">
                    {w5Card.threshold_alert}
                  </div>
                )}
                <ul className="space-y-1.5">
                  {w5Card.items.map((item) => (
                    <li key={item.label} className="flex items-start gap-2 text-[11px]">
                      {item.passed ? (
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-400" />
                      ) : (
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-600" />
                      )}
                      <div>
                        <div className={item.passed ? 'text-red-200 font-medium' : 'text-slate-400'}>
                          {item.label}
                        </div>
                        {item.detail && <div className="text-[10px] text-slate-500">{item.detail}</div>}
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Context-Aware Playbook Commentary */}
            {commentary && (
              <div className="rounded-lg border border-[#252a38] bg-[#0f1117] p-3 space-y-2">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-300">
                  <BookOpen className="h-3.5 w-3.5 text-amber-400" />
                  {commentary.phase_label}
                </div>
                <blockquote className="border-l-2 border-amber-400/60 pl-2.5 text-[11px] italic text-slate-300 leading-relaxed">
                  “{commentary.reminder}”
                </blockquote>
                {commentary.warning && (
                  <div className="rounded border border-amber-500/35 bg-amber-500/10 px-2.5 py-1.5 text-[11px] font-medium text-amber-200">
                    {commentary.warning}
                  </div>
                )}
                <ul className="space-y-1 text-[11px] text-slate-300 list-disc pl-4">
                  {commentary.action_plan.map((step) => (
                    <li key={step} className="leading-relaxed">
                      {step}
                    </li>
                  ))}
                </ul>
                {commentary.failed_level_protocol && (
                  <div className="rounded border border-[#252a38] bg-[#151821] p-2 text-[11px] text-slate-400">
                    <span className="font-semibold text-red-400">Failed-Level Protocol: </span>
                    {commentary.failed_level_protocol}
                  </div>
                )}
              </div>
            )}

            {/* Predetermined Rule Checks */}
            <div className="rounded-lg border border-[#252a38] bg-[#0f1117] p-3">
              <div className="mb-2 flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <span>Predetermined Rule Checks</span>
                <span className="font-mono-num text-slate-300">
                  {variant.rules.filter((r) => r.passed).length}/{variant.rules.length}
                </span>
              </div>
              <ul className="space-y-2">
                {variant.rules.map((r) => (
                  <li key={r.label} className="flex items-start gap-2 text-xs">
                    {r.passed ? (
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                    ) : (
                      <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-400" />
                    )}
                    <div className="min-w-0">
                      <div className="text-slate-200 leading-snug">{r.label}</div>
                      {r.detail && (
                        <div className="font-mono-num text-[10px] text-slate-500 mt-0.5 break-words">
                          {r.detail}
                        </div>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </div>

            {/* Entry Reaction Scorecard */}
            {isPkg1 && entryCard && (
              <div className="rounded-lg border border-[#252a38] bg-[#0f1117] p-3">
                <div className="mb-1.5 flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  <span>{entryCard.title}</span>
                  <span className="font-mono-num text-emerald-300">
                    {entryCard.score}/{entryCard.total}
                  </span>
                </div>
                {entryCard.threshold_alert && (
                  <div className="mb-2 rounded border border-[#252a38] bg-[#151821] px-2 py-1 text-[11px] text-slate-300">
                    {entryCard.threshold_alert}
                  </div>
                )}
                <ul className="space-y-1.5">
                  {entryCard.items.map((item) => (
                    <li key={item.label} className="flex items-start gap-2 text-[11px]">
                      {item.passed ? (
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                      ) : (
                        <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-600" />
                      )}
                      <div>
                        <div className={item.passed ? 'text-slate-200' : 'text-slate-400'}>
                          {item.label}
                        </div>
                        {item.detail && <div className="text-[10px] text-slate-500">{item.detail}</div>}
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* A+ High-Conviction Setup Criteria */}
            {isPkg1 && aPlusCard && (
              <div className="rounded-lg border border-[#252a38] bg-[#0f1117] p-3">
                <div className="mb-2 flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  <span className="inline-flex items-center gap-1.5">
                    <Sparkles className="h-3.5 w-3.5 text-emerald-400" />
                    {aPlusCard.title}
                  </span>
                  <span className="font-mono-num text-slate-200">
                    {aPlusCard.score}/{aPlusCard.total}
                  </span>
                </div>
                <ul className="space-y-1.5">
                  {aPlusCard.items.map((item) => (
                    <li key={item.label} className="flex items-start gap-2 text-[11px]">
                      {item.passed ? (
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                      ) : (
                        <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-600" />
                      )}
                      <span className={item.passed ? 'text-slate-200' : 'text-slate-400'}>
                        {item.label}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* 4-Category Pre-Buy Checklist */}
            {variant.pre_buy_checklist.length > 0 && (
              <div className="rounded-lg border border-[#252a38] bg-[#0f1117]">
                <button
                  type="button"
                  onClick={() => setChecklistOpen((o) => !o)}
                  className="flex w-full items-center justify-between px-3 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-300 hover:text-white cursor-pointer"
                >
                  <span>4-Category Pre-Buy Checklist</span>
                  {checklistOpen ? (
                    <ChevronDown className="h-3.5 w-3.5" />
                  ) : (
                    <ChevronRight className="h-3.5 w-3.5" />
                  )}
                </button>
                {checklistOpen && (
                  <div className="border-t border-[#252a38] px-3 py-2.5 space-y-3">
                    {variant.pre_buy_checklist.map((cat) => (
                      <div key={cat.category} className="space-y-1">
                        <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                          {cat.category}
                        </div>
                        {cat.items.map((item) => (
                          <div key={item.label} className="flex items-start gap-2 text-[11px]">
                            {item.passed ? (
                              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                            ) : (
                              <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-600" />
                            )}
                            <span className={item.passed ? 'text-slate-200' : 'text-slate-400'}>
                              {item.label}
                            </span>
                          </div>
                        ))}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Key Metrics Snapshot */}
            <div className="rounded-lg border border-[#252a38] bg-[#0f1117] p-3">
              <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Telemetry &amp; Hierarchy
              </div>
              <div className="grid grid-cols-2 gap-2 font-mono-num text-[11px]">
                {isPkg1 ? (
                  <>
                    <MetricTile label="RSI (14)" value={String(variant.metrics.rsi_14 ?? '—')} />
                    <MetricTile
                      label="Confluence"
                      value={`${String(variant.metrics.confluence_count ?? 0)} stacked`}
                    />
                    <MetricTile
                      label="200 WMA"
                      value={fmtPrice(variant.metrics.ma_200_w as number | null)}
                    />
                    <MetricTile
                      label="200 DMA"
                      value={fmtPrice(variant.metrics.ma_200_d as number | null)}
                    />
                    <MetricTile
                      label="50 DMA"
                      value={fmtPrice(variant.metrics.ma_50_d as number | null)}
                    />
                    <MetricTile
                      label="Touches"
                      value={`${String(variant.metrics.touch_count ?? 0)} prior`}
                    />
                  </>
                ) : (
                  <>
                    <MetricTile
                      label="Mansfield RS"
                      value={String(variant.metrics.mansfield_rs ?? '—')}
                    />
                    <MetricTile
                      label="Watchlist Rank"
                      value={`#${String(variant.metrics.rs_rank ?? '—')} / ${String(
                        variant.metrics.rs_rank_total ?? '—',
                      )}`}
                    />
                    <MetricTile
                      label="52W High Dist"
                      value={`${String(variant.metrics.dist_52w_high_pct ?? '—')}%`}
                    />
                    <MetricTile
                      label="3M vs SPY"
                      value={
                        variant.metrics.alpha_3m !== null && variant.metrics.alpha_3m !== undefined
                          ? `${Number(variant.metrics.alpha_3m) >= 0 ? '+' : ''}${String(
                              variant.metrics.alpha_3m,
                            )}%`
                          : '—'
                      }
                    />
                  </>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </aside>
  );
}

function MetricTile({
  label,
  value,
  accent,
}: {
  label: string;
  value: string;
  accent?: string;
}) {
  return (
    <div className="rounded border border-[#1e2433] bg-[#151821] px-2.5 py-1.5">
      <div className="text-[9px] text-slate-500">{label}</div>
      <div className={`text-xs font-medium mt-0.5 ${accent ?? 'text-slate-200'}`}>{value}</div>
    </div>
  );
}
