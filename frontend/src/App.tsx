import { chartMap } from './chart/waveMap';
import { market, chartRoute, packageIds, packages } from './market';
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
  const [initial] = useState(() => {
    const symbol = document.body.dataset.ticker;
    return chartRoute(location.hash || (symbol ? '#/chart/' + symbol + '?tf=weekly' : ''));
  });
  const [tickerError, setTickerError] = useState('');
  const [view, setView] = useState<ViewMode>(initial ? 'workbench' : 'matrix');
  const [timeframe, setTimeframe] = useState<TimeframeKey>(initial?.timeframe ?? 'daily');
  const [selectedTicker, setSelectedTicker] = useState<string>(initial?.ticker ?? 'OSS');
  const [activePackage, setActivePackage] = useState<PackageId>(initial?.pkg ?? 'pkg1_elliott_wave');
  const [sensitivity, setSensitivity] = useState<SensitivityKey>('medium');
  const [allowDiagonalOverlap, setAllowDiagonalOverlap] = useState(false);
  const [degreeMode, setDegreeMode] = useState<DegreeMode>('active_sub');
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>('live');
  const [showBacktestSignals, setShowBacktestSignals] = useState(false);
  const [railCollapsed, setRailCollapsed] = useState(() => window.innerWidth < (initial?.pkg === 'pkg1_elliott_wave' ? 1260 : 1024));
  const [inspectorCollapsed, setInspectorCollapsed] = useState(() => window.innerWidth < 1260 && initial?.pkg !== 'pkg1_elliott_wave');
  const toggleRail = () => {
    if (window.innerWidth < 1260) setInspectorCollapsed(true);
    setRailCollapsed(value => !value);
  };
  const toggleInspector = () => {
    if (window.innerWidth < 1260) setRailCollapsed(true);
    setInspectorCollapsed(value => !value);
  };

  const [focusRange, setFocusRange] = useState<ChartFocusRange | null>(null);
  const [isolatedCycleId, setIsolatedCycleId] = useState<number | null>(null);
  const [selectedTrade, setSelectedTrade] = useState<BacktestSignal | null>(null);

  const [tickerCache, setTickerCache] = useState<Record<string, TickerPayload>>({});
  const [retry, setRetry] = useState(0);
  const activeTickerData = tickerCache[selectedTicker] ?? null;
  const directPage = indexData?.watchlist.includes(selectedTicker) && document.getElementById('market-index')
    ? `./${selectedTicker}.html#/chart/${selectedTicker}?tf=${timeframe}&pkg=${packages[activePackage].shortcut}`
    : undefined;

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
    setSelectedTrade(null);
    setIsolatedCycleId(null);
    setFocusRange(null);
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
    market.index()
      .then((data) => {
        if (cancelled) return;
        setIndexData(data);
        if (!initial && data.watchlist.length > 0) {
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

  useEffect(() => {
    const navigate = () => {
      const route = chartRoute(location.hash);
      setView(route ? 'workbench' : 'matrix');
      if (route) {
        setSelectedTicker(route.ticker);
        setTimeframe(route.timeframe);
        setActivePackage(route.pkg);
      }
    };
    window.addEventListener('hashchange', navigate);
    return () => window.removeEventListener('hashchange', navigate);
  }, []);

  useEffect(() => {
    if (!indexData) return;
    const hash = view === 'matrix' ? '#/matrix'
      : `#/chart/${selectedTicker}?tf=${timeframe}&pkg=${packages[activePackage].shortcut}`;
    if (location.hash !== hash) history.replaceState(null, '', hash);
  }, [indexData, view, selectedTicker, timeframe, activePackage]);

  // Keep the loading state tied to the selected chart. Cancel obsolete downloads.
  useEffect(() => {
    setTickerError('');
    if (view !== 'workbench' || !indexData || activeTickerData) return;
    if (!indexData.watchlist.includes(selectedTicker)) {
      setTickerError(selectedTicker + ' is outside the published universe.');
      return;
    }
    const controller = new AbortController();
    market.ticker(selectedTicker, indexData, controller.signal)
      .then(data => {
        if (!controller.signal.aborted) setTickerCache(prev => ({...prev, [selectedTicker]:data}));
      })
      .catch((error: Error) => {
        if (!controller.signal.aborted) setTickerError(error.message);
      });
    return () => controller.abort();
  }, [indexData, view, selectedTicker, activeTickerData, retry]);

  const handleOpenTicker = useCallback((ticker: string, pkg?: PackageId) => {
    setSelectedTicker(ticker);
    if (pkg) setActivePackage(pkg);
    if (pkg === 'pkg1_elliott_wave') {
      setSensitivity('medium');
      setAllowDiagonalOverlap(false);
      handleInspectorTabChange('live');
      setInspectorCollapsed(false);
      if (window.innerWidth < 1260) setRailCollapsed(true);
    }
    setView('workbench');
  }, [handleInspectorTabChange]);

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
      if (e.ctrlKey || e.metaKey || e.altKey || document.querySelector("dialog[open]")) return;
      const target = e.target as HTMLElement | null;
      if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return;

      const pkg = packageIds.find(id => packages[id].shortcut === e.key);
      if (pkg) {
        setActivePackage(pkg);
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



  const activeVariant: PackageVariantData | null = useMemo(() => {
    if (!activeTickerData) return null;
    const pkg = activeTickerData.timeframes[timeframe].packages[activePackage];
    if (!pkg) return null;
    if (activePackage === 'pkg1_elliott_wave' && pkg.variants) {
      const key = `${sensitivity}_${allowDiagonalOverlap ? 'diag' : 'strict'}`;
      return pkg.variants[key] ?? pkg;
    }
    return pkg;
  }, [activePackage, activeTickerData, allowDiagonalOverlap, sensitivity, timeframe]);

  const mapped = activePackage === 'pkg1_elliott_wave' && inspectorTab === 'live' && !!activeVariant?.wave_map;
  const chartVariant = useMemo(() => mapped && activeVariant ? chartMap(activeVariant) : activeVariant,
    [mapped, activeVariant]);

  if (indexError) {
    return (
      <div className="flex h-screen items-center justify-center bg-[#0f1117] p-6 text-center">
        <div className="max-w-md rounded-lg border border-red-500/35 bg-[#151821] p-5 space-y-2">
          <h1 className="text-sm font-semibold text-red-300">Unable to load PulseWave EOD Data</h1>
          <p className="text-xs text-slate-400">{indexError}</p>
          <p className="font-mono-num text-[11px] text-slate-500">
            <button onClick={() => location.reload()} className="text-sky-300 underline">Reload dashboard</button>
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
        index={indexData}
        generatedAt={indexData?.generated_at ?? ''}
        dataSource={indexData?.data_source ?? ''}
        tickerCount={watchlist.length}
        selectedTicker={selectedTicker}
      />

      {tickerError && view === 'workbench' && (
        <div role="alert" className="px-4 py-2 text-xs text-amber-300">
          {selectedTicker} · {tickerError}
          {indexData?.watchlist.includes(selectedTicker) && <>
            <button className="ml-3 text-sky-300 underline" onClick={() => setRetry(n => n+1)}>Retry chart</button>
            <button className="ml-3 text-sky-300 underline" onClick={() => location.reload()}>Reload dashboard</button>
          </>}
        </div>
      )}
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
        <div className="flex min-h-0 flex-1 overflow-hidden relative">
          <div className={railCollapsed ? 'hidden' : 'flex max-lg:absolute max-lg:inset-y-0 max-lg:left-0 max-lg:z-50'}>
          <WatchlistRail
            groups={groups}
            rows={indexData?.tickers ?? []}
            selectedTicker={selectedTicker}
            timeframe={timeframe}
            collapsed={railCollapsed}
            onToggleCollapse={toggleRail}
            onSelectTicker={(sym) => {
              setSelectedTicker(sym);
              if (window.innerWidth < 1024) setRailCollapsed(true);
            }}
            onCreateGroup={createGroup}
            onAddTicker={(sym, gid) => {
              const added = addTicker(sym, gid);
              if (added) setSelectedTicker(added);
            }}
            onRemoveTicker={removeTicker}
            onResetWatchlist={resetWatchlist}
          />
          </div>
          <ChartWorkbench
            panels={{railCollapsed, inspectorCollapsed, toggleRail, toggleInspector}}
            tickerData={activeTickerData}
            directPage={directPage}
            loading={!activeTickerData && !tickerError}
            timeframe={timeframe}
            onTimeframeChange={setTimeframe}
            activePackage={activePackage}
            onActivePackageChange={setActivePackage}
            activeVariant={chartVariant}
            sensitivity={sensitivity}
            onSensitivityChange={setSensitivity}
            allowDiagonalOverlap={allowDiagonalOverlap}
            onAllowDiagonalChange={setAllowDiagonalOverlap}
            degreeMode={degreeMode}
            onDegreeModeChange={setDegreeMode}
            showBacktestSignals={showBacktestSignals}
            onShowBacktestSignalsChange={on => {
              if (mapped && on) {
                handleInspectorTabChange('history');
                setInspectorCollapsed(false);
              } else setShowBacktestSignals(on);
            }}
            isolatedCycleId={isolatedCycleId}
            selectedTrade={selectedTrade}
            focusRange={focusRange}
            onClearFocus={handleClearFocus}
          />
          {!inspectorCollapsed && <div className="flex max-lg:absolute max-lg:inset-y-0 max-lg:right-0 max-lg:z-50 max-lg:w-[min(100%,410px)] max-lg:pt-7 max-lg:bg-[#151821]">
            <button onClick={toggleInspector} className="lg:hidden absolute top-1 right-3 text-xs text-sky-300">Close inspector</button>
          <SignalInspector timeframe={timeframe}
            through={activeTickerData?.timeframes[timeframe].candles.at(-1)?.time}
            version={activeTickerData?.snapshot?.packages[activePackage].version}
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
          </div>}
        </div>
      )}
    </div>
  );
}
