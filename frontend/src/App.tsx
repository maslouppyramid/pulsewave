import { useCallback, useEffect, useMemo, useState } from 'react';
import { ChartWorkbench, type ChartFocusRange } from './components/ChartWorkbench';
import { ConfluenceMatrix } from './components/ConfluenceMatrix';
import { SignalInspector, type InspectorTab } from './components/SignalInspector';
import { TopNav } from './components/TopNav';
import { WatchlistRail } from './components/WatchlistRail';
import { useWatchlist } from './hooks/useWatchlist';
import type {
  BacktestSignal,
  DegreeMode,
  IndexPayload,
  PackageId,
  PackageVariantData,
  SensitivityKey,
  TickerPayload,
  TimeframeKey,
  ViewMode,
  WaveCycleItem,
} from './types';

export default function App() {
  const [indexData, setIndexData] = useState<IndexPayload | null>(null);
  const [indexError, setIndexError] = useState<string | null>(null);
  const [view, setView] = useState<ViewMode>('matrix');
  const [timeframe, setTimeframe] = useState<TimeframeKey>('daily');
  const [selectedTicker, setSelectedTicker] = useState<string>('OSS');
  const [activePackage, setActivePackage] = useState<PackageId>('pkg1_elliott_wave');
  const [sensitivity, setSensitivity] = useState<SensitivityKey>('medium');
  const [allowDiagonalOverlap, setAllowDiagonalOverlap] = useState(false);
  const [degreeMode, setDegreeMode] = useState<DegreeMode>('active_sub');
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>('live');
  const [showBacktestSignals, setShowBacktestSignals] = useState(false);
  const [railCollapsed, setRailCollapsed] = useState(false);

  const [focusRange, setFocusRange] = useState<ChartFocusRange | null>(null);
  const [isolatedCycleId, setIsolatedCycleId] = useState<number | null>(null);
  const [selectedTrade, setSelectedTrade] = useState<BacktestSignal | null>(null);

  const [tickerCache, setTickerCache] = useState<Record<string, TickerPayload>>({});
  const [loadingTicker, setLoadingTicker] = useState(false);

  const defaultGroups = useMemo(() => {
    if (indexData?.groups && indexData.groups.length > 0) return indexData.groups;
    if (indexData?.watchlist && indexData.watchlist.length > 0) {
      return [{ id: 'default', name: 'Watchlist', tickers: indexData.watchlist }];
    }
    return [];
  }, [indexData]);

  const {
    groups,
    tickers: watchlist,
    createGroup,
    renameGroup,
    deleteGroup,
    addTicker,
    removeTicker,
    moveTicker,
    resetWatchlist,
    exportWatchlistJson,
  } = useWatchlist(defaultGroups);

  // Auto-sync Backtest overlay visibility with Inspector tab (clean Live view by default!)
  const handleInspectorTabChange = useCallback((nextTab: InspectorTab) => {
    setInspectorTab(nextTab);
    setShowBacktestSignals(nextTab === 'history');
    if (nextTab === 'live') {
      setSelectedTrade(null);
      setIsolatedCycleId(null);
      setFocusRange(null);
    }
  }, []);

  // Reset chart isolation/zoom when switching ticker, timeframe, sensitivity, or package
  useEffect(() => {
    setFocusRange(null);
    setIsolatedCycleId(null);
    setSelectedTrade(null);
  }, [selectedTicker, timeframe, sensitivity, allowDiagonalOverlap, activePackage]);

  // Load master index.json
  useEffect(() => {
    let cancelled = false;
    fetch('./data/index.json')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status} loading index.json`);
        return res.json() as Promise<IndexPayload>;
      })
      .then((data) => {
        if (cancelled) return;
        setIndexData(data);
        if (data.watchlist.length > 0) {
          setSelectedTicker((prev) =>
            data.watchlist.includes(prev) ? prev : data.watchlist[0],
          );
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setIndexError(err instanceof Error ? err.message : 'Failed to load EOD index');
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Load selected ticker JSON on demand (cached in memory)
  useEffect(() => {
    if (!selectedTicker || tickerCache[selectedTicker]) return;
    const isSynced = indexData?.tickers.some((t) => t.ticker === selectedTicker);
    if (!isSynced) return;

    let cancelled = false;
    setLoadingTicker(true);
    fetch(`./data/${selectedTicker}.json`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<TickerPayload>;
      })
      .then((payload) => {
        if (!cancelled) {
          setTickerCache((prev) => ({ ...prev, [selectedTicker]: payload }));
        }
      })
      .catch(() => {
        // ticker may be newly added locally before next pipeline sync
      })
      .finally(() => {
        if (!cancelled) setLoadingTicker(false);
      });

    return () => {
      cancelled = true;
    };
  }, [indexData, selectedTicker, tickerCache]);

  const handleOpenTicker = useCallback((ticker: string, pkg?: PackageId) => {
    setSelectedTicker(ticker);
    if (pkg) setActivePackage(pkg);
    setView('workbench');
  }, []);

  const handleSelectCycle = useCallback(
    (cyc: WaveCycleItem) => {
      if (isolatedCycleId === cyc.cycle_id) {
        setIsolatedCycleId(null);
        setFocusRange(null);
        return;
      }
      setSelectedTrade(null);
      setIsolatedCycleId(cyc.cycle_id);
      setFocusRange({
        from: cyc.start_date,
        to: cyc.end_date,
        label: `Cycle #${cyc.cycle_id}`,
      });
    },
    [isolatedCycleId],
  );

  const handleSelectTrade = useCallback(
    (trade: BacktestSignal) => {
      if (selectedTrade?.id === trade.id) {
        setSelectedTrade(null);
        setFocusRange(null);
        return;
      }
      setIsolatedCycleId(null);
      setSelectedTrade(trade);
      setShowBacktestSignals(true);
      setFocusRange({
        from: trade.entry_date,
        to: trade.exit_date,
        label: `${trade.badge} ${trade.entry_date}`,
      });
    },
    [selectedTrade],
  );

  const handleClearFocus = useCallback(() => {
    setFocusRange(null);
    setIsolatedCycleId(null);
    setSelectedTrade(null);
  }, []);

  // Keyboard shortcuts in Chart Workbench: 1 / 6 for packages, ArrowUp / ArrowDown for watchlist
  useEffect(() => {
    if (view !== 'workbench') return;
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return;

      if (e.key === '1') {
        setActivePackage('pkg1_elliott_wave');
      } else if (e.key === '6') {
        setActivePackage('pkg6_relative_strength');
      } else if (e.key === 'Escape') {
        handleClearFocus();
      } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        if (watchlist.length === 0) return;
        e.preventDefault();
        const idx = watchlist.indexOf(selectedTicker);
        const delta = e.key === 'ArrowDown' ? 1 : -1;
        const nextIdx = (idx + delta + watchlist.length) % watchlist.length;
        setSelectedTicker(watchlist[nextIdx]);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [handleClearFocus, selectedTicker, view, watchlist]);

  const activeTickerData = tickerCache[selectedTicker] ?? null;

  const activeVariant: PackageVariantData | null = useMemo(() => {
    if (!activeTickerData) return null;
    const pkg = activeTickerData.timeframes[timeframe]?.packages[activePackage];
    if (!pkg) return null;
    if (activePackage === 'pkg1_elliott_wave' && pkg.variants) {
      const key = `${sensitivity}_${allowDiagonalOverlap ? 'diag' : 'strict'}`;
      return pkg.variants[key] ?? pkg;
    }
    return pkg;
  }, [activePackage, activeTickerData, allowDiagonalOverlap, sensitivity, timeframe]);

  if (indexError) {
    return (
      <div className="flex h-screen items-center justify-center bg-[#0f1117] p-6 text-center">
        <div className="max-w-md rounded-lg border border-red-500/35 bg-[#151821] p-5 space-y-2">
          <h1 className="text-sm font-semibold text-red-300">Unable to load PulseWave EOD Data</h1>
          <p className="text-xs text-slate-400">{indexError}</p>
          <p className="font-mono-num text-[11px] text-slate-500">
            Run: python backend/run_pipeline.py
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-[#0f1117] text-[#e6edf3]">
      <TopNav
        view={view}
        onViewChange={setView}
        generatedAt={indexData?.generated_at ?? ''}
        dataSource={indexData?.data_source ?? ''}
        tickerCount={watchlist.length}
        selectedTicker={selectedTicker}
      />

      {view === 'matrix' ? (
        <ConfluenceMatrix
          rows={indexData?.tickers ?? []}
          groups={groups}
          backtestAggregates={indexData?.backtest_aggregates?.[timeframe]}
          timeframe={timeframe}
          onTimeframeChange={setTimeframe}
          onSelectTicker={handleOpenTicker}
          onCreateGroup={createGroup}
          onRenameGroup={renameGroup}
          onDeleteGroup={deleteGroup}
          onAddTicker={(sym, gid) => {
            addTicker(sym, gid);
          }}
          onRemoveTicker={removeTicker}
          onMoveTicker={moveTicker}
          onResetWatchlist={resetWatchlist}
          onExportWatchlist={exportWatchlistJson}
        />
      ) : (
        <div className="flex min-h-0 flex-1 flex-col lg:flex-row overflow-hidden">
          <WatchlistRail
            groups={groups}
            rows={indexData?.tickers ?? []}
            selectedTicker={selectedTicker}
            timeframe={timeframe}
            collapsed={railCollapsed}
            onToggleCollapse={() => setRailCollapsed((c) => !c)}
            onSelectTicker={(sym) => setSelectedTicker(sym)}
            onCreateGroup={createGroup}
            onAddTicker={(sym, gid) => {
              const added = addTicker(sym, gid);
              if (added) setSelectedTicker(added);
            }}
            onRemoveTicker={removeTicker}
            onResetWatchlist={resetWatchlist}
          />
          <ChartWorkbench
            tickerData={activeTickerData}
            loading={loadingTicker}
            timeframe={timeframe}
            onTimeframeChange={setTimeframe}
            activePackage={activePackage}
            onActivePackageChange={setActivePackage}
            activeVariant={activeVariant}
            sensitivity={sensitivity}
            onSensitivityChange={setSensitivity}
            allowDiagonalOverlap={allowDiagonalOverlap}
            onAllowDiagonalChange={setAllowDiagonalOverlap}
            degreeMode={degreeMode}
            onDegreeModeChange={setDegreeMode}
            showBacktestSignals={showBacktestSignals}
            onShowBacktestSignalsChange={setShowBacktestSignals}
            isolatedCycleId={isolatedCycleId}
            selectedTrade={selectedTrade}
            focusRange={focusRange}
            onClearFocus={handleClearFocus}
          />
          <SignalInspector
            ticker={selectedTicker}
            activePackage={activePackage}
            variant={activeVariant}
            inspectorTab={inspectorTab}
            onInspectorTabChange={handleInspectorTabChange}
            isolatedCycleId={isolatedCycleId}
            selectedTradeId={selectedTrade?.id ?? null}
            onSelectCycle={handleSelectCycle}
            onSelectTrade={handleSelectTrade}
          />
        </div>
      )}
    </div>
  );
}
