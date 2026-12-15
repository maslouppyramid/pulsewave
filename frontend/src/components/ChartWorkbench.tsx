import { useEffect, useRef, useState } from 'react';
import {
  CandlestickSeries,
  ColorType,
  CrosshairMode,
  HistogramSeries,
  LineSeries,
  LineStyle,
  PriceScaleMode,
  createChart,
  type IChartApi,
  type Time,
} from 'lightweight-charts';
import { Compass, GitFork, Layers, LayoutGrid, RotateCcw, SlidersHorizontal, TrendingUp } from 'lucide-react';
import { MacroGeometryPrimitive } from '../chart/MacroGeometryPrimitive';
import { WaveOverlayPrimitive } from '../chart/WaveOverlayPrimitive';
import { ZonePrimitive } from '../chart/ZonePrimitive';
import type {
  BacktestSignal,
  DegreeMode,
  PackageId,
  PackageVariantData,
  SensitivityKey,
  TickerPayload,
  TimeframeKey,
} from '../types';

export interface ChartFocusRange {
  from: string;
  to: string;
  label: string;
}

interface ChartWorkbenchProps {
  tickerData: TickerPayload | null;
  loading: boolean;
  timeframe: TimeframeKey;
  onTimeframeChange: (tf: TimeframeKey) => void;
  activePackage: PackageId;
  onActivePackageChange: (pkg: PackageId) => void;
  activeVariant: PackageVariantData | null;
  sensitivity: SensitivityKey;
  onSensitivityChange: (s: SensitivityKey) => void;
  allowDiagonalOverlap: boolean;
  onAllowDiagonalChange: (v: boolean) => void;
  degreeMode: DegreeMode;
  onDegreeModeChange: (m: DegreeMode) => void;
  showBacktestSignals: boolean;
  onShowBacktestSignalsChange: (v: boolean) => void;
  isolatedCycleId: number | null;
  selectedTrade: BacktestSignal | null;
  focusRange: ChartFocusRange | null;
  onClearFocus: () => void;
}

export function ChartWorkbench({
  tickerData,
  loading,
  timeframe,
  onTimeframeChange,
  activePackage,
  onActivePackageChange,
  activeVariant,
  sensitivity,
  onSensitivityChange,
  allowDiagonalOverlap,
  onAllowDiagonalChange,
  degreeMode,
  onDegreeModeChange,
  showBacktestSignals,
  onShowBacktestSignalsChange,
  isolatedCycleId,
  selectedTrade,
  focusRange,
  onClearFocus,
}: ChartWorkbenchProps) {
  const mainContainerRef = useRef<HTMLDivElement | null>(null);
  const rsContainerRef = useRef<HTMLDivElement | null>(null);
  const chartApiRef = useRef<IChartApi | null>(null);

  const [showEmas, setShowEmas] = useState(true);
  const [showPastCycles, setShowPastCycles] = useState(true);
  const [showMacroFibs, setShowMacroFibs] = useState<boolean>(() => {
    try {
      return localStorage.getItem('pulsewave.chart.showMacroFibs') === '1';
    } catch {
      return false;
    }
  });
  const [showGannFan, setShowGannFan] = useState<boolean>(() => {
    try {
      return localStorage.getItem('pulsewave.chart.showGannFan') === '1';
    } catch {
      return false;
    }
  });
  const [showGannSquare, setShowGannSquare] = useState<boolean>(() => {
    try {
      return localStorage.getItem('pulsewave.chart.showGannSquare') === '1';
    } catch {
      return false;
    }
  });

  const toggleMacroFibs = () => {
    setShowMacroFibs((prev) => {
      const next = !prev;
      try {
        localStorage.setItem('pulsewave.chart.showMacroFibs', next ? '1' : '0');
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  const toggleGannFan = () => {
    setShowGannFan((prev) => {
      const next = !prev;
      try {
        localStorage.setItem('pulsewave.chart.showGannFan', next ? '1' : '0');
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  const toggleGannSquare = () => {
    setShowGannSquare((prev) => {
      const next = !prev;
      try {
        localStorage.setItem('pulsewave.chart.showGannSquare', next ? '1' : '0');
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  const tfData = tickerData?.timeframes[timeframe] ?? null;
  const macroGeometry = tfData?.shared_overlays?.macro_geometry ?? null;
  const hasMacroGeometry = Boolean(macroGeometry?.available);
  const hasGannSquare = Boolean(macroGeometry?.gann_square?.available);
  const isPkg1 = activePackage === 'pkg1_elliott_wave';
  const isPkg6 = activePackage === 'pkg6_relative_strength';

  // Main Candlestick + Volume + Shared Macro Geometry + Package Overlays Chart
  useEffect(() => {
    const container = mainContainerRef.current;
    if (!container || !tfData || !activeVariant) return;

    const useLog = isPkg1 ? activeVariant.scale_mode === 'log' : timeframe === 'weekly';
    const chart: IChartApi = createChart(container, {
      layout: {
        background: { type: ColorType.Solid, color: '#0f1117' },
        textColor: '#94a3b8',
        fontFamily: '"JetBrains Mono", ui-monospace, monospace',
        fontSize: 11,
      },
      grid: {
        vertLines: { color: '#171b26' },
        horzLines: { color: '#171b26' },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: '#475569', labelBackgroundColor: '#1e2433' },
        horzLine: { color: '#475569', labelBackgroundColor: '#1e2433' },
      },
      rightPriceScale: {
        borderColor: '#252a38',
        mode: useLog ? PriceScaleMode.Logarithmic : PriceScaleMode.Normal,
        scaleMargins: { top: 0.15, bottom: 0.22 },
      },
      timeScale: {
        borderColor: '#252a38',
        rightOffset: 10,
        barSpacing: timeframe === 'weekly' ? 8 : 6,
      },
      autoSize: true,
    });
    chartApiRef.current = chart;

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: '#10b981',
      downColor: '#ef4444',
      borderUpColor: '#10b981',
      borderDownColor: '#ef4444',
      wickUpColor: '#10b981',
      wickDownColor: '#ef4444',
    });

    const candleTimes = tfData.candles.map((c) => c.time);
    candleSeries.setData(
      tfData.candles.map((c) => ({
        time: c.time as Time,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      })),
    );

    const volumeSeries = chart.addSeries(HistogramSeries, {
      priceFormat: { type: 'volume' },
      priceScaleId: 'volume',
      priceLineVisible: false,
      lastValueVisible: false,
    });
    chart.priceScale('volume').applyOptions({
      scaleMargins: { top: 0.84, bottom: 0 },
    });
    volumeSeries.setData(
      tfData.candles.map((c) => ({
        time: c.time as Time,
        value: c.volume,
        color: c.close >= c.open ? 'rgba(16, 185, 129, 0.22)' : 'rgba(239, 68, 68, 0.22)',
      })),
    );

    const overlays = activeVariant.overlays;

    // Shared Long-Term Macro Geometry Layer (renders underneath candles & package overlays on ALL packages)
    if ((showMacroFibs || showGannFan || showGannSquare) && macroGeometry?.available) {
      const macroPrimitive = new MacroGeometryPrimitive(
        {
          geometry: macroGeometry,
          showMacroFibs,
          showGannFan,
          showGannSquare,
        },
        candleTimes,
      );
      candleSeries.attachPrimitive(macroPrimitive);
    }

    // EMAs (50 / 200) on Package 1
    if (isPkg1 && showEmas) {
      if (overlays.ema_50 && overlays.ema_50.length > 0) {
        const ema50 = chart.addSeries(LineSeries, {
          color: 'rgba(56, 189, 248, 0.45)',
          lineWidth: 1,
          priceLineVisible: false,
          lastValueVisible: false,
          crosshairMarkerVisible: false,
        });
        ema50.setData(overlays.ema_50.map((p) => ({ time: p.time as Time, value: p.value })));
      }
      if (overlays.ema_200 && overlays.ema_200.length > 0) {
        const ema200 = chart.addSeries(LineSeries, {
          color: 'rgba(245, 158, 11, 0.55)',
          lineWidth: 2,
          priceLineVisible: false,
          lastValueVisible: false,
          crosshairMarkerVisible: false,
        });
        ema200.setData(overlays.ema_200.map((p) => ({ time: p.time as Time, value: p.value })));
      }
    }

    if (isPkg1) {
      const cycles = overlays.wave_cycles ?? [];
      const isolatedCycle =
        isolatedCycleId !== null
          ? cycles.find((c) => c.cycle_id === isolatedCycleId) ?? null
          : null;

      // Time-bounded Fib Zones + Close-Based Invalidation Line:
      // If a past cycle is isolated, show THAT cycle's historical Fib zones;
      // if a backtest trade is selected, hide active live zones so the Trade Audit Bracket stands out cleanly!
      const displayZones = selectedTrade
        ? []
        : isolatedCycle && isolatedCycle.status !== 'active'
          ? (isolatedCycle.fib_zones ?? [])
          : (overlays.zones ?? []);

      const displayLines =
        selectedTrade || (isolatedCycle && isolatedCycle.status !== 'active')
          ? []
          : (overlays.price_lines ?? []);

      const zonePrimitive = new ZonePrimitive(displayZones, displayLines);
      candleSeries.attachPrimitive(zonePrimitive);

      // Two-degree Macro + Nested Subwaves + Cycle Dividers/Banners + Optional Backtest Trade Bracket
      const wavePrimitive = new WaveOverlayPrimitive(
        {
          cycles,
          degreeMode,
          showPastCycles,
          isolatedCycleId,
          showBacktestSignals,
          backtestSignals: activeVariant.backtest?.signals ?? [],
          selectedTrade,
        },
        candleTimes,
      );
      candleSeries.attachPrimitive(wavePrimitive);
    } else if (overlays.price_lines) {
      // Package 6 horizontal 52W High reference line
      for (const pl of overlays.price_lines) {
        candleSeries.createPriceLine({
          price: pl.price,
          color: pl.color,
          lineWidth: 1,
          lineStyle: LineStyle.Dotted,
          axisLabelVisible: true,
          title: pl.title,
        });
      }
    }

    chart.timeScale().fitContent();

    return () => {
      chartApiRef.current = null;
      chart.remove();
    };
  }, [
    activeVariant,
    degreeMode,
    isPkg1,
    isolatedCycleId,
    macroGeometry,
    selectedTrade,
    showBacktestSignals,
    showEmas,
    showGannFan,
    showGannSquare,
    showMacroFibs,
    showPastCycles,
    tfData,
    timeframe,
  ]);

  // Smoothly zoom chart to isolated cycle or audited backtest trade
  useEffect(() => {
    const chart = chartApiRef.current;
    if (!chart || !tfData) return;
    if (!focusRange) {
      chart.timeScale().fitContent();
      return;
    }
    const times = tfData.candles.map((c) => c.time);
    const pad = timeframe === 'weekly' ? 8 : 22;
    const rawFrom = times.findIndex((t) => t >= focusRange.from);
    const fromIdx = Math.max(0, (rawFrom === -1 ? 0 : rawFrom) - pad);
    const rawTo = times.findIndex((t) => t >= focusRange.to);
    const toIdx = Math.min(
      times.length - 1,
      (rawTo === -1 ? times.length - 1 : rawTo) + pad,
    );
    if (fromIdx < toIdx && times[fromIdx] && times[toIdx]) {
      try {
        chart.timeScale().setVisibleRange({
          from: times[fromIdx] as Time,
          to: times[toIdx] as Time,
        });
      } catch {
        chart.timeScale().fitContent();
      }
    }
  }, [focusRange, tfData, timeframe]);

  // Package 6 Dedicated Lower Relative Strength & Mansfield RS Chart
  useEffect(() => {
    const container = rsContainerRef.current;
    if (!container || !tfData || !activeVariant || !isPkg6) return;

    const overlays = activeVariant.overlays;
    const chart: IChartApi = createChart(container, {
      layout: {
        background: { type: ColorType.Solid, color: '#0f1117' },
        textColor: '#94a3b8',
        fontFamily: '"JetBrains Mono", ui-monospace, monospace',
        fontSize: 10,
      },
      grid: {
        vertLines: { color: '#171b26' },
        horzLines: { color: '#171b26' },
      },
      rightPriceScale: { borderColor: '#252a38' },
      timeScale: { borderColor: '#252a38', rightOffset: 8 },
      autoSize: true,
    });

    if (overlays.mansfield_rs && overlays.mansfield_rs.length > 0) {
      const mf = chart.addSeries(HistogramSeries, {
        priceScaleId: 'right',
        priceLineVisible: false,
      });
      mf.setData(
        overlays.mansfield_rs.map((p) => ({
          time: p.time as Time,
          value: p.value,
          color: p.value >= 0 ? 'rgba(16, 185, 129, 0.55)' : 'rgba(239, 68, 68, 0.5)',
        })),
      );
      mf.createPriceLine({
        price: 0,
        color: '#64748b',
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: false,
        title: 'SPY Baseline',
      });
    }

    if (overlays.rs_line && overlays.rs_line.length > 0) {
      const rs = chart.addSeries(LineSeries, {
        color: '#38bdf8',
        lineWidth: 2,
        priceScaleId: 'left',
        priceLineVisible: false,
      });
      chart.priceScale('left').applyOptions({
        visible: true,
        borderColor: '#252a38',
      });
      rs.setData(overlays.rs_line.map((p) => ({ time: p.time as Time, value: p.value })));
    }

    if (overlays.rs_ma && overlays.rs_ma.length > 0) {
      const rsMa = chart.addSeries(LineSeries, {
        color: '#f59e0b',
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        priceScaleId: 'left',
        priceLineVisible: false,
        lastValueVisible: false,
      });
      rsMa.setData(overlays.rs_ma.map((p) => ({ time: p.time as Time, value: p.value })));
    }

    chart.timeScale().fitContent();
    return () => {
      chart.remove();
    };
  }, [activeVariant, isPkg6, tfData]);

  const posChg = (tickerData?.change_pct ?? 0) >= 0;

  return (
    <section className="flex min-w-0 flex-1 flex-col bg-[#0f1117]">
      {/* Chart Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#252a38] bg-[#151821] px-4 py-2">
        <div className="flex items-center gap-3 min-w-0">
          {tickerData && (
            <div className="flex items-baseline gap-2.5 shrink-0">
              <h1 className="font-mono-num text-base font-bold text-slate-100">
                {tickerData.ticker}
              </h1>
              <span className="font-mono-num text-sm font-semibold text-slate-200">
                ${tickerData.price.toFixed(2)}
              </span>
              <span
                className={`font-mono-num text-xs font-medium ${
                  posChg ? 'text-emerald-400' : 'text-red-400'
                }`}
              >
                {posChg ? '+' : ''}
                {tickerData.change_pct.toFixed(2)}%
              </span>
            </div>
          )}

          {/* M / W / D Switcher */}
          <div className="flex shrink-0 items-center rounded-md border border-[#252a38] bg-[#0f1117] p-0.5">
            <button
              type="button"
              disabled
              title="Monthly timeframe unlocks in Phase 3"
              className="rounded px-2 py-0.5 text-xs font-mono-num text-slate-600 cursor-not-allowed"
            >
              M
            </button>
            <button
              id="workbench-tf-weekly"
              type="button"
              onClick={() => onTimeframeChange('weekly')}
              className={`rounded px-2 py-0.5 text-xs font-mono-num font-medium cursor-pointer ${
                timeframe === 'weekly'
                  ? 'bg-[#1e2433] text-slate-100'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              W
            </button>
            <button
              id="workbench-tf-daily"
              type="button"
              onClick={() => onTimeframeChange('daily')}
              className={`rounded px-2 py-0.5 text-xs font-mono-num font-medium cursor-pointer ${
                timeframe === 'daily'
                  ? 'bg-[#1e2433] text-slate-100'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              D
            </button>
          </div>

          {/* Shared Cross-Package Macro Geometry Toggles (works in Pkg 1, Pkg 6 & future packages) */}
          <div className="flex shrink-0 items-center gap-1">
            <button
              id="workbench-toggle-macro-fibs"
              type="button"
              disabled={!hasMacroGeometry}
              onClick={toggleMacroFibs}
              title={
                hasMacroGeometry
                  ? `Toggle Long-Term Macro Log-Fibs, Fib Speed Fan & Symmetrical Channel · ${macroGeometry?.anchor_summary ?? ''}`
                  : 'Insufficient history for 6Y Macro Fibs'
              }
              className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium transition-colors ${
                !hasMacroGeometry
                  ? 'border-[#252a38] bg-[#0f1117] text-slate-600 cursor-not-allowed'
                  : showMacroFibs
                    ? 'border-violet-400/50 bg-violet-500/20 text-violet-200 cursor-pointer'
                    : 'border-[#252a38] bg-[#0f1117] text-slate-400 hover:text-slate-200 cursor-pointer'
              }`}
            >
              <GitFork className="h-3 w-3" />
              <span>Macro Fibs</span>
            </button>
            <button
              id="workbench-toggle-gann-fan"
              type="button"
              disabled={!hasMacroGeometry}
              onClick={toggleGannFan}
              title={
                hasMacroGeometry
                  ? `Toggle Symmetrical Gann Fan Angles (1x1, 2x1, 1x2, 1x4) · ${macroGeometry?.anchor_summary ?? ''}`
                  : 'Insufficient history for 6Y Gann Fan'
              }
              className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium transition-colors ${
                !hasMacroGeometry
                  ? 'border-[#252a38] bg-[#0f1117] text-slate-600 cursor-not-allowed'
                  : showGannFan
                    ? 'border-amber-400/50 bg-amber-500/20 text-amber-200 cursor-pointer'
                    : 'border-[#252a38] bg-[#0f1117] text-slate-400 hover:text-slate-200 cursor-pointer'
              }`}
            >
              <Compass className="h-3 w-3" />
              <span>Gann Fan</span>
            </button>
            <button
              id="workbench-toggle-gann-square"
              type="button"
              disabled={!hasGannSquare}
              onClick={toggleGannSquare}
              title={
                hasGannSquare
                  ? `Toggle Gann Square (Price 8ths × Time Cycles & X-Symmetry) · ${macroGeometry?.anchor_summary ?? ''}${
                      macroGeometry?.gann_square?.next_turn
                        ? ` · Next time turn ${macroGeometry.gann_square.next_turn.label} in ${macroGeometry.gann_square.next_turn.bars_ahead} ${timeframe === 'weekly' ? 'wks' : 'bars'}`
                        : ''
                    }`
                  : 'Insufficient history for Gann Square'
              }
              className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium transition-colors ${
                !hasGannSquare
                  ? 'border-[#252a38] bg-[#0f1117] text-slate-600 cursor-not-allowed'
                  : showGannSquare
                    ? 'border-teal-400/50 bg-teal-500/20 text-teal-200 cursor-pointer'
                    : 'border-[#252a38] bg-[#0f1117] text-slate-400 hover:text-slate-200 cursor-pointer'
              }`}
            >
              <LayoutGrid className="h-3 w-3" />
              <span>Gann Square</span>
            </button>
          </div>

          {focusRange && (
            <button
              id="workbench-reset-zoom"
              type="button"
              onClick={onClearFocus}
              className="inline-flex items-center gap-1 rounded-md border border-sky-500/40 bg-sky-500/15 px-2 py-0.5 text-[11px] text-sky-300 hover:bg-sky-500/25 cursor-pointer truncate max-w-[210px]"
            >
              <RotateCcw className="h-3 w-3 shrink-0" />
              <span className="truncate">Reset · {focusRange.label}</span>
            </button>
          )}
        </div>

        {/* Eligible Package Tabs */}
        <div className="flex shrink-0 items-center gap-1.5">
          <button
            id="workbench-pkg-1"
            type="button"
            onClick={() => onActivePackageChange('pkg1_elliott_wave')}
            className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
              isPkg1
                ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                : 'border-[#252a38] bg-[#0f1117] text-slate-400 hover:text-slate-200'
            }`}
          >
            <Layers className="h-3.5 w-3.5" />
            <span>1 · Elliott Wave</span>
          </button>
          <button
            id="workbench-pkg-6"
            type="button"
            onClick={() => onActivePackageChange('pkg6_relative_strength')}
            className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
              isPkg6
                ? 'border-sky-500/40 bg-sky-500/15 text-sky-300'
                : 'border-[#252a38] bg-[#0f1117] text-slate-400 hover:text-slate-200'
            }`}
          >
            <TrendingUp className="h-3.5 w-3.5" />
            <span>6 · Relative Strength</span>
          </button>
        </div>
      </div>

      {/* Slim Package-Specific Context Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#252a38] bg-[#12151e] px-4 py-1.5 text-xs">
        {isPkg1 ? (
          <>
            <div className="flex flex-wrap items-center gap-2.5">
              {/* 3-Way Elliott Wave Degree Switcher */}
              <div className="flex items-center gap-1.5">
                <span className="text-[11px] text-slate-400">Degree:</span>
                <div className="flex items-center rounded border border-[#252a38] bg-[#0f1117] p-0.5">
                  {(
                    [
                      ['macro', 'Macro'],
                      ['active_sub', 'Macro + Active Sub'],
                      ['all_sub', 'All Sub'],
                    ] as Array<[DegreeMode, string]>
                  ).map(([mode, lbl]) => (
                    <button
                      key={mode}
                      id={`pkg1-degree-${mode}`}
                      type="button"
                      onClick={() => onDegreeModeChange(mode)}
                      className={`rounded px-2 py-0.5 text-[11px] cursor-pointer whitespace-nowrap ${
                        degreeMode === mode
                          ? 'bg-[#1e2433] text-emerald-300 font-medium'
                          : 'text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {lbl}
                    </button>
                  ))}
                </div>
              </div>

              {/* Active Pivot Sensitivity */}
              <div className="flex items-center gap-1">
                <SlidersHorizontal className="h-3 w-3 text-slate-500" />
                <div className="flex items-center rounded border border-[#252a38] bg-[#0f1117] p-0.5">
                  {(['tight', 'medium', 'wide'] as SensitivityKey[]).map((s) => (
                    <button
                      key={s}
                      id={`pkg1-sens-${s}`}
                      type="button"
                      onClick={() => onSensitivityChange(s)}
                      className={`rounded px-1.5 py-0.5 text-[10px] capitalize cursor-pointer ${
                        sensitivity === s
                          ? 'bg-[#1e2433] text-slate-100 font-medium'
                          : 'text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>

              <label className="inline-flex items-center gap-1 text-[11px] text-slate-300 cursor-pointer select-none">
                <input
                  id="pkg1-past-cycles-toggle"
                  type="checkbox"
                  checked={showPastCycles}
                  onChange={(e) => setShowPastCycles(e.target.checked)}
                  className="h-3 w-3 rounded border-[#252a38] bg-[#0f1117] accent-slate-400"
                />
                Past Cycles
              </label>

              <label className="inline-flex items-center gap-1 text-[11px] text-emerald-300 cursor-pointer select-none">
                <input
                  id="pkg1-backtest-markers-toggle"
                  type="checkbox"
                  checked={showBacktestSignals}
                  onChange={(e) => onShowBacktestSignalsChange(e.target.checked)}
                  className="h-3 w-3 rounded border-[#252a38] bg-[#0f1117] accent-emerald-500"
                />
                Backtest
              </label>

              <label className="inline-flex items-center gap-1 text-[11px] text-slate-400 cursor-pointer select-none">
                <input
                  id="pkg1-diagonal-toggle"
                  type="checkbox"
                  checked={allowDiagonalOverlap}
                  onChange={(e) => onAllowDiagonalChange(e.target.checked)}
                  className="h-3 w-3 rounded border-[#252a38] bg-[#0f1117] accent-emerald-500"
                />
                Diag
              </label>

              <label className="inline-flex items-center gap-1 text-[11px] text-slate-400 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={showEmas}
                  onChange={(e) => setShowEmas(e.target.checked)}
                  className="h-3 w-3 rounded border-[#252a38] bg-[#0f1117] accent-sky-500"
                />
                EMA
              </label>
            </div>

            <div className="flex items-center gap-2.5 text-[10px] font-mono-num text-slate-400 whitespace-nowrap">
              <span>
                <strong className="text-slate-200 uppercase">
                  {activeVariant?.scale_mode ?? 'linear'}
                </strong>
              </span>
              <span className="text-emerald-400">○ Start</span>
              <span className="text-sky-400">◆ End</span>
              <span className="text-slate-200">[(I–V)] Macro</span>
              <span className="text-sky-300">1–5 / a–c Sub</span>
            </div>
          </>
        ) : (
          <div className="flex w-full items-center justify-between gap-4 text-[11px] text-slate-400">
            <span className="truncate">
              Benchmark: <strong className="font-mono-num text-slate-200">SPY</strong> · RS Line (left) &amp; Mansfield RS (right)
            </span>
            <div className="flex shrink-0 items-center gap-3 font-mono-num whitespace-nowrap">
              <span className="text-sky-400">― RS Line</span>
              <span className="text-amber-400">--- RS MA</span>
              <span className="text-emerald-400">▮ Mansfield &gt; 0</span>
            </div>
          </div>
        )}
      </div>

      {/* Chart Canvas Area */}
      <div className="relative flex min-h-0 flex-1 flex-col">
        {loading || !tickerData ? (
          <div className="flex flex-1 items-center justify-center text-xs text-slate-400">
            {loading ? 'Loading EOD chart data...' : 'Select a synced ticker from the watchlist.'}
          </div>
        ) : (
          <>
            <div
              ref={mainContainerRef}
              className={`w-full ${isPkg6 ? 'h-[62%]' : 'h-full'} min-h-[300px]`}
            />
            {isPkg6 && (
              <div className="flex h-[38%] min-h-[165px] flex-col border-t border-[#252a38]">
                <div className="flex items-center justify-between bg-[#12151e] px-3 py-1 text-[10px] font-mono-num text-slate-400">
                  <span>RELATIVE STRENGTH VS SPY &amp; MANSFIELD RS</span>
                  <span>
                    RANK #{String(activeVariant?.metrics.rs_rank ?? '—')} /{' '}
                    {String(activeVariant?.metrics.rs_rank_total ?? '—')}
                  </span>
                </div>
                <div ref={rsContainerRef} className="w-full flex-1" />
              </div>
            )}
          </>
        )}
      </div>
    </section>
  );
}
