import { useState, useEffect } from 'react';
import { Activity, BarChart3, Grid2x2, AlertTriangle } from 'lucide-react';
import type { IndexPayload, ViewMode } from '../types';

interface TopNavProps {
  index: IndexPayload | null;
  view: ViewMode;
  onViewChange: (v: ViewMode) => void;
  generatedAt: string;
  dataSource: string;
  tickerCount: number;
  selectedTicker: string;
  chartOnly?: {data_source:string;last_bar_date:string};
}

export function TopNav({
  index,
  view,
  onViewChange,
  generatedAt,
  dataSource,
  tickerCount,
  selectedTicker,chartOnly,
}: TopNavProps) {
  const formattedDate = generatedAt
    ? new Date(generatedAt).toLocaleString(undefined, {
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      })
    : '—';

  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const interval = window.setInterval(() => setNow(Date.now()), 60000);
    return () => window.clearInterval(interval);
  }, []);
  const snap = index?.snapshot;
  const through = chartOnly?.last_bar_date ?? snap?.through ?? index?.tickers.map(t => t.last_bar_date).sort()[0];
  const status = chartOnly?chartOnly.data_source:!index ? 'Loading' : !snap ? 'Unverified' :
    now >= Date.parse(snap.next_close) ? 'Stale' : 'EOD';
  const isDemo = dataSource === 'demo_synthetic';

  return (
    <header className="shrink-0 border-b border-[#252a38] bg-[#151821]">
      <div className="flex h-13 items-center justify-between px-4 gap-4">
        {/* Brand */}
        <div className="flex items-center gap-6">
          <button
            id="nav-brand-home"
            type="button"
            onClick={() => onViewChange('matrix')}
            className="flex items-center gap-2.5 text-left group cursor-pointer"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-emerald-500/15 border border-emerald-500/30 text-emerald-400">
              <Activity className="h-4 w-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold tracking-tight text-slate-100">
                  PulseWave
                </span>
                <span className="rounded bg-[#1e2433] px-1.5 py-0.5 text-[10px] font-medium text-slate-400 font-mono-num">
                  PHASE 1
                </span>
              </div>
              <p className="text-[11px] text-slate-500 leading-none mt-0.5">
                Multi-Timeframe TA Platform
              </p>
            </div>
          </button>

          {/* Primary Navigation */}
          <nav className="flex items-center gap-1 rounded-lg bg-[#0f1117] p-1 border border-[#252a38]">
            <button
              id="nav-view-matrix"
              type="button"
              onClick={() => onViewChange('matrix')}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                view === 'matrix'
                  ? 'bg-[#1e2433] text-slate-100'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Grid2x2 className="h-3.5 w-3.5" />
              Confluence Matrix
            </button>
            <button
              id="nav-view-workbench"
              type="button"
              onClick={() => onViewChange('workbench')}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                view === 'workbench'
                  ? 'bg-[#1e2433] text-slate-100'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <BarChart3 className="h-3.5 w-3.5" />
              Chart Workbench
              {selectedTicker && (
                <span className="ml-1 rounded bg-[#0f1117] px-1.5 py-0.5 text-[10px] font-mono-num text-emerald-400">
                  {selectedTicker}
                </span>
              )}
            </button>
          </nav>
        </div>

        {/* Right status strip */}
        <div className="flex items-center gap-3 text-xs">
          {isDemo && (
            <div
              title="Generated via --demo synthetic data. Add a valid TIINGO_API_KEY and re-run backend/run_pipeline.py for live EOD data."
              className="hidden md:flex items-center gap-1.5 rounded-md border border-amber-500/35 bg-amber-500/10 px-2.5 py-1 text-[11px] text-amber-300"
            >
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
              <span>Demo EOD Data</span>
            </div>
          )}
          <div className="hidden sm:flex items-center gap-2 text-slate-400 font-mono-num text-[11px]">
            <span className="text-slate-500">WATCHLIST</span>
            <span className="text-slate-200">{tickerCount}</span>
            <span className="text-[#252a38]">|</span>
            <span className={status === 'EOD' ? 'text-emerald-300' : 'text-amber-300'}
              title={chartOnly?'Historical prices only':`Generated ${formattedDate} · ${dataSource} · ${snap?.revision ?? 'No manifest'}`}>
              {status} {through}
            </span>
            {!chartOnly&&<span className="text-slate-300">P1 {snap?.packages.pkg1_elliott_wave.version ?? 'legacy'}</span>}
          </div>
        </div>
      </div>
      {index && <div className="sm:hidden px-3 pb-2 text-xs text-amber-300">
        {status} {through} {!chartOnly&&<>· P1 {snap?.packages.pkg1_elliott_wave.version ?? 'legacy'}</>}
      </div>}
    </header>
  );
}
