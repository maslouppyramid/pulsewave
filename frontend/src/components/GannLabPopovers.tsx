import { Crosshair, Maximize2, X } from 'lucide-react';
import {
  formatGannPrice,
  SQ9_TIER_META,
  type GannSquareComputedData,
  type GannSquareProjectionMode,
  type GannSquareSettings,
  type GannSquareWidthMode,
  type Sq9ComputedData,
  type Sq9Settings,
  type Sq9Tier,
} from '../chart/gannLabMath';

function ToggleSwitch({
  id,
  checked,
  onChange,
  accentClass = 'bg-amber-500',
}: {
  id: string;
  checked: boolean;
  onChange: () => void;
  accentClass?: string;
}) {
  return (
    <button
      id={id}
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={onChange}
      className={`relative inline-flex h-4 w-7 shrink-0 items-center rounded-full transition-colors cursor-pointer ${
        checked ? accentClass : 'bg-slate-700'
      }`}
    >
      <span
        className={`inline-block h-3 w-3 transform rounded-full bg-white transition-transform ${
          checked ? 'translate-x-3.5' : 'translate-x-0.5'
        }`}
      />
    </button>
  );
}

// ---------------------------------------------------------------------------
// Square of 9 Popover
// ---------------------------------------------------------------------------

interface SquareOf9PopoverProps {
  enabled: boolean;
  onToggleEnabled: () => void;
  settings: Sq9Settings;
  onChange: (next: Sq9Settings) => void;
  data: Sq9ComputedData | null;
  isPicking: boolean;
  onStartPick: () => void;
  onClose: () => void;
}

export function SquareOf9Popover({
  enabled,
  onToggleEnabled,
  settings,
  onChange,
  data,
  isPicking,
  onStartPick,
  onClose,
}: SquareOf9PopoverProps) {
  const wheelCx = 84;
  const wheelCy = 84;
  const wheelR = 54;
  const angleRad = (((data?.wheelAngleDeg ?? 0) - 90) * Math.PI) / 180;
  const ptrX = wheelCx + wheelR * Math.cos(angleRad);
  const ptrY = wheelCy + wheelR * Math.sin(angleRad);

  const tierEntries: Array<{ key: keyof Pick<Sq9Settings, 'showFull' | 'showHalf' | 'showQuarter' | 'showMinor'>; tier: Sq9Tier }> = [
    { key: 'showFull', tier: 'full' },
    { key: 'showHalf', tier: 'half' },
    { key: 'showQuarter', tier: 'quarter' },
    { key: 'showMinor', tier: 'minor' },
  ];

  return (
    <div
      id="sq9-popover"
      className="absolute left-3 top-3 z-30 flex max-h-[calc(100%-24px)] w-[312px] flex-col overflow-hidden rounded-lg border border-[#2b3344] bg-[#0f1117]/95 shadow-2xl backdrop-blur-md"
    >
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[#252a38] bg-[#151821] px-3 py-2">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-amber-200">Square of 9</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-[10px] text-slate-400">On chart</span>
          <ToggleSwitch
            id="sq9-popover-onchart"
            checked={enabled}
            onChange={onToggleEnabled}
            accentClass="bg-amber-500"
          />
          <button
            id="sq9-popover-close"
            type="button"
            onClick={onClose}
            className="rounded p-0.5 text-slate-400 hover:bg-[#1e2433] hover:text-slate-100 cursor-pointer"
            title="Close panel"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Scrollable Body */}
      <div className="space-y-3 overflow-y-auto p-3 text-[11px] text-slate-300">
        {/* Anchor To */}
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-slate-400">
            <span>Anchor to</span>
            {data && (
              <span className="font-mono-num text-amber-300">
                ${formatGannPrice(data.pivotPrice)}
                {data.pivotTime ? ` · ${data.pivotTime}` : ''}
              </span>
            )}
          </div>
          <div className="grid grid-cols-3 gap-1 rounded border border-[#252a38] bg-[#151821] p-0.5">
            {(
              [
                ['atl', 'All-Time Low'],
                ['ath', 'All-Time High'],
                ['manual', 'Manual'],
              ] as const
            ).map(([mode, lbl]) => (
              <button
                key={mode}
                type="button"
                onClick={() => onChange({ ...settings, anchorMode: mode })}
                className={`rounded px-1.5 py-1 text-[10px] font-medium transition-colors cursor-pointer ${
                  settings.anchorMode === mode
                    ? 'bg-amber-500/20 text-amber-200 border border-amber-400/40'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {lbl}
              </button>
            ))}
          </div>

          {settings.anchorMode === 'manual' && (
            <div className="flex items-center gap-1.5 pt-1">
              <input
                id="sq9-manual-price"
                type="number"
                step="any"
                min="0"
                placeholder="Pivot price"
                value={settings.manualPrice ?? ''}
                onChange={(e) => {
                  const val = Number.parseFloat(e.target.value);
                  onChange({
                    ...settings,
                    manualPrice: Number.isFinite(val) && val > 0 ? val : null,
                    manualIdx: null,
                    manualTime: null,
                  });
                }}
                className="w-28 rounded border border-[#252a38] bg-[#151821] px-2 py-1 font-mono-num text-[11px] text-slate-100 focus:border-amber-400/60 focus:outline-none"
              />
              <button
                id="sq9-pick-pivot"
                type="button"
                onClick={onStartPick}
                className={`inline-flex flex-1 items-center justify-center gap-1 rounded border px-2 py-1 text-[10px] font-medium cursor-pointer ${
                  isPicking
                    ? 'border-amber-400 bg-amber-500/25 text-amber-200'
                    : 'border-[#252a38] bg-[#151821] text-slate-300 hover:border-amber-400/50 hover:text-amber-200'
                }`}
              >
                <Crosshair className="h-3 w-3" />
                <span>{isPicking ? 'Click candle...' : 'Pick on chart'}</span>
              </button>
            </div>
          )}
        </div>

        {/* Scale & Line Options */}
        <div className="space-y-2 rounded-md border border-[#252a38] bg-[#151821]/70 p-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[10px] uppercase tracking-wider text-slate-400">Scale</span>
            <div className="flex items-center gap-0.5 rounded border border-[#252a38] bg-[#0f1117] p-0.5">
              {(
                [
                  ['auto', 'Auto'],
                  ['log', 'Log'],
                  ['linear', 'Linear'],
                ] as const
              ).map(([mode, lbl]) => (
                <button
                  key={mode}
                  id={`sq9-scale-${mode}`}
                  type="button"
                  onClick={() => onChange({ ...settings, scaleMode: mode })}
                  className={`rounded px-2 py-0.5 text-[10px] cursor-pointer ${
                    settings.scaleMode === mode
                      ? 'bg-[#1e2433] text-amber-200 font-medium'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {lbl}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center justify-between gap-2">
            <span className="text-[10px] text-slate-400">Max cycles</span>
            <div className="flex items-center gap-2">
              <input
                type="range"
                min={1}
                max={60}
                value={settings.maxCycles}
                onChange={(e) =>
                  onChange({ ...settings, maxCycles: Number.parseInt(e.target.value, 10) || 40 })
                }
                className="w-28 accent-amber-500"
              />
              <span className="w-7 text-right font-mono-num text-[10px] text-slate-200">
                {settings.maxCycles}
              </span>
            </div>
          </div>

          <div className="flex items-center justify-between gap-2 pt-0.5">
            <label className="inline-flex items-center gap-1.5 text-[11px] text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={settings.showLabels}
                onChange={(e) => onChange({ ...settings, showLabels: e.target.checked })}
                className="h-3 w-3 rounded accent-amber-500"
              />
              Show labels
            </label>
            <div className="flex items-center gap-1.5">
              <span className="text-[10px] text-slate-400">Width</span>
              <select
                value={settings.lineWidth}
                onChange={(e) =>
                  onChange({
                    ...settings,
                    lineWidth: Number.parseInt(e.target.value, 10) as 1 | 2 | 3 | 4,
                  })
                }
                className="rounded border border-[#252a38] bg-[#0f1117] px-1.5 py-0.5 font-mono-num text-[10px] text-slate-200"
              >
                <option value={1}>1px</option>
                <option value={2}>2px</option>
                <option value={3}>3px</option>
                <option value={4}>4px</option>
              </select>
            </div>
          </div>

          {/* 4 Level Tier Checkboxes */}
          <div className="space-y-1 border-t border-[#252a38] pt-2">
            {tierEntries.map(({ key, tier }) => {
              const meta = SQ9_TIER_META[tier];
              return (
                <label
                  key={key}
                  className="flex items-center justify-between text-[11px] text-slate-300 cursor-pointer hover:text-white"
                >
                  <span className="inline-flex items-center gap-2">
                    <input
                      id={`sq9-tier-${tier}`}
                      type="checkbox"
                      checked={settings[key]}
                      onChange={(e) => onChange({ ...settings, [key]: e.target.checked })}
                      className="h-3 w-3 rounded accent-amber-500"
                    />
                    <span
                      className="inline-block h-2 w-3 rounded-sm border"
                      style={{
                        backgroundColor: meta.dashed ? 'transparent' : meta.color,
                        borderColor: meta.color,
                        borderStyle: meta.dashed ? 'dashed' : 'solid',
                      }}
                    />
                    <span>{meta.name}</span>
                  </span>
                  <span className="font-mono-num text-[10px] text-slate-500">{meta.sub}</span>
                </label>
              );
            })}
          </div>
        </div>

        {/* SVG Wheel */}
        {data && (
          <div className="rounded-md border border-[#252a38] bg-[#151821]/70 p-2.5 text-center">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              Where price sits on the wheel
            </div>
            <div className="mt-1 flex justify-center">
              <svg width="168" height="168" viewBox="0 0 168 168" aria-label="Square of 9 Wheel">
                <circle
                  cx={wheelCx}
                  cy={wheelCy}
                  r={wheelR}
                  fill="none"
                  stroke="#3A5670"
                  strokeWidth="1.5"
                />
                {/* 8 Radial Ticks */}
                {[0, 1, 2, 3, 4, 5, 6, 7].map((idx) => {
                  const deg = idx * 45;
                  const rad = ((deg - 90) * Math.PI) / 180;
                  const isCardinal = idx % 2 === 0;
                  const rIn = isCardinal ? wheelR - 7 : wheelR - 4;
                  const rOut = wheelR + 4;
                  return (
                    <line
                      key={idx}
                      x1={wheelCx + rIn * Math.cos(rad)}
                      y1={wheelCy + rIn * Math.sin(rad)}
                      x2={wheelCx + rOut * Math.cos(rad)}
                      y2={wheelCy + rOut * Math.sin(rad)}
                      stroke={isCardinal ? '#92A6BA' : '#3A5670'}
                      strokeWidth={isCardinal ? '1.5' : '1'}
                    />
                  );
                })}
                {/* Cardinal Labels */}
                <text x={wheelCx} y={18} textAnchor="middle" fill="#94a3b8" fontSize="9">
                  0
                </text>
                <text x={wheelCx + wheelR + 14} y={wheelCy + 3} textAnchor="middle" fill="#94a3b8" fontSize="9">
                  2/8
                </text>
                <text x={wheelCx} y={wheelCy + wheelR + 17} textAnchor="middle" fill="#94a3b8" fontSize="9">
                  4/8
                </text>
                <text x={wheelCx - wheelR - 14} y={wheelCy + 3} textAnchor="middle" fill="#94a3b8" fontSize="9">
                  6/8
                </text>
                {/* 0-cycle ring */}
                <circle
                  cx={wheelCx}
                  cy={wheelCy - wheelR}
                  r="3.5"
                  fill="#0f1117"
                  stroke="#D9A441"
                  strokeWidth="1.5"
                />
                {/* Current price pointer */}
                <line
                  x1={wheelCx}
                  y1={wheelCy}
                  x2={ptrX}
                  y2={ptrY}
                  stroke="#D9A441"
                  strokeWidth="2"
                />
                <circle cx={ptrX} cy={ptrY} r="4" fill="#D9A441" />
                <circle cx={wheelCx} cy={wheelCy} r="2.5" fill="#f8fafc" />
              </svg>
            </div>
            <div className="font-mono-num text-[10px] text-slate-300">{data.positionSummary}</div>
          </div>
        )}

        {/* Level Ladder */}
        {data && (data.ladderAbove.length > 0 || data.ladderBelow.length > 0) && (
          <div className="rounded-md border border-[#252a38] bg-[#151821]/70 p-2">
            <div className="mb-1.5 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              <span>Level ladder</span>
              <span className="font-mono-num text-slate-500">
                {data.isLog ? '1.05ⁿ Log' : '√P ± 0.125'}
              </span>
            </div>
            <div className="max-h-40 space-y-0.5 overflow-y-auto pr-1 font-mono-num text-[10px]">
              {data.ladderAbove.map((lv) => (
                <div
                  key={`ab-${lv.step}`}
                  className="flex items-center justify-between rounded px-1.5 py-0.5 hover:bg-[#1e2433]"
                >
                  <span className="inline-flex items-center gap-1.5 text-slate-300">
                    <span
                      className="inline-block h-1.5 w-2.5 rounded-sm"
                      style={{ backgroundColor: lv.color }}
                    />
                    {lv.label}
                  </span>
                  <span className="text-slate-200">${formatGannPrice(lv.price)}</span>
                  <span className="w-14 text-right text-emerald-400">+{lv.pctDist.toFixed(1)}%</span>
                </div>
              ))}
              <div className="my-1 flex items-center justify-between rounded border border-amber-500/30 bg-amber-500/10 px-1.5 py-0.5 text-amber-200">
                <span>Current</span>
                <span>${formatGannPrice(data.currentPrice)}</span>
                <span className="w-14 text-right">0.0%</span>
              </div>
              {data.ladderBelow.map((lv) => (
                <div
                  key={`bl-${lv.step}`}
                  className="flex items-center justify-between rounded px-1.5 py-0.5 hover:bg-[#1e2433]"
                >
                  <span className="inline-flex items-center gap-1.5 text-slate-300">
                    <span
                      className="inline-block h-1.5 w-2.5 rounded-sm"
                      style={{ backgroundColor: lv.color }}
                    />
                    {lv.label}
                  </span>
                  <span className="text-slate-200">${formatGannPrice(lv.price)}</span>
                  <span className="w-14 text-right text-red-400">{lv.pctDist.toFixed(1)}%</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Gann Square Popover
// ---------------------------------------------------------------------------

interface GannSquarePopoverProps {
  enabled: boolean;
  onToggleEnabled: () => void;
  settings: GannSquareSettings;
  onChange: (next: GannSquareSettings) => void;
  data: GannSquareComputedData | null;
  isPicking: boolean;
  onStartPick: () => void;
  onFitSquare: () => void;
  onClose: () => void;
}

export function GannSquarePopover({
  enabled,
  onToggleEnabled,
  settings,
  onChange,
  data,
  isPicking,
  onStartPick,
  onFitSquare,
  onClose,
}: GannSquarePopoverProps) {
  return (
    <div
      id="gann-square-popover"
      className="absolute left-3 top-3 z-30 flex max-h-[calc(100%-24px)] w-[320px] flex-col overflow-hidden rounded-lg border border-[#2b3344] bg-[#0f1117]/95 shadow-2xl backdrop-blur-md"
    >
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[#252a38] bg-[#151821] px-3 py-2">
        <span className="text-xs font-semibold text-teal-200">Gann Square</span>
        <div className="flex items-center gap-2">
          <span className="text-[10px] text-slate-400">On chart</span>
          <ToggleSwitch
            id="gsq-popover-onchart"
            checked={enabled}
            onChange={onToggleEnabled}
            accentClass="bg-teal-500"
          />
          <button
            id="gsq-popover-close"
            type="button"
            onClick={onClose}
            className="rounded p-0.5 text-slate-400 hover:bg-[#1e2433] hover:text-slate-100 cursor-pointer"
            title="Close panel"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Scrollable Body */}
      <div className="space-y-3 overflow-y-auto p-3 text-[11px] text-slate-300">
        {/* Anchor To */}
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-slate-400">
            <span>Anchor low</span>
            {data && (
              <span className="font-mono-num text-teal-300">
                ${formatGannPrice(data.anchor.price)} · {data.anchor.time}
              </span>
            )}
          </div>
          <div className="flex items-center gap-1.5">
            <div className="grid flex-1 grid-cols-2 gap-1 rounded border border-[#252a38] bg-[#151821] p-0.5">
              <button
                type="button"
                onClick={() =>
                  onChange({
                    ...settings,
                    anchorMode: 'atl',
                    manualIdx: null,
                    manualTime: null,
                    manualPrice: null,
                  })
                }
                className={`rounded px-2 py-1 text-[10px] font-medium cursor-pointer ${
                  settings.anchorMode === 'atl'
                    ? 'border border-teal-400/40 bg-teal-500/20 text-teal-200'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                All-Time Low
              </button>
              <button
                id="gsq-pick-low"
                type="button"
                onClick={onStartPick}
                className={`inline-flex items-center justify-center gap-1 rounded px-2 py-1 text-[10px] font-medium cursor-pointer ${
                  isPicking || settings.anchorMode === 'manual'
                    ? 'border border-teal-400/40 bg-teal-500/20 text-teal-200'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <Crosshair className="h-3 w-3" />
                <span>{isPicking ? 'Click low...' : 'Pick low'}</span>
              </button>
            </div>
          </div>
        </div>

        {/* Dimensions & Projection */}
        <div className="space-y-2 rounded-md border border-[#252a38] bg-[#151821]/70 p-2.5">
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="mb-1 block text-[10px] text-slate-400">Width (bars)</label>
              <select
                id="gsq-width-select"
                value={settings.widthMode}
                onChange={(e) =>
                  onChange({ ...settings, widthMode: e.target.value as GannSquareWidthMode })
                }
                className="w-full rounded border border-[#252a38] bg-[#0f1117] px-2 py-1 font-mono-num text-[10px] text-slate-200"
              >
                <option value="auto">Automatic ({data?.widthBars ?? 360})</option>
                <option value="90">90 bars</option>
                <option value="180">180 bars</option>
                <option value="360">360 bars</option>
                <option value="720">720 bars</option>
                <option value="1440">1440 bars</option>
                <option value="2880">2880 bars</option>
                <option value="custom">Custom</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-[10px] text-slate-400">Price per bar</label>
              <select
                id="gsq-rate-select"
                value={settings.pricePerBarMode}
                onChange={(e) => onChange({ ...settings, pricePerBarMode: e.target.value })}
                className="w-full rounded border border-[#252a38] bg-[#0f1117] px-2 py-1 font-mono-num text-[10px] text-slate-200"
              >
                <option value="auto">Auto ({data?.autoPricePerBar ?? 'fit'})</option>
                {(data?.presetRates ?? []).map((r) => (
                  <option key={r} value={String(r)}>
                    {r} / bar
                  </option>
                ))}
                <option value="manual">Manual</option>
              </select>
            </div>
          </div>

          {settings.widthMode === 'custom' && (
            <div className="flex items-center justify-between gap-2">
              <span className="text-[10px] text-slate-400">Custom bars</span>
              <input
                type="number"
                min={10}
                max={20000}
                value={settings.customWidth}
                onChange={(e) =>
                  onChange({
                    ...settings,
                    customWidth: Math.max(10, Number.parseInt(e.target.value, 10) || 180),
                  })
                }
                className="w-28 rounded border border-[#252a38] bg-[#0f1117] px-2 py-0.5 font-mono-num text-[10px] text-slate-100"
              />
            </div>
          )}

          {settings.pricePerBarMode === 'manual' && (
            <div className="flex items-center justify-between gap-2">
              <span className="text-[10px] text-slate-400">Manual rate ($/bar)</span>
              <input
                type="number"
                step="any"
                min="0.0001"
                value={settings.manualPricePerBar}
                onChange={(e) =>
                  onChange({
                    ...settings,
                    manualPricePerBar: Math.max(0.0001, Number.parseFloat(e.target.value) || 1),
                  })
                }
                className="w-28 rounded border border-[#252a38] bg-[#0f1117] px-2 py-0.5 font-mono-num text-[10px] text-slate-100"
              />
            </div>
          )}

          {/* Layer Checkboxes */}
          <div className="grid grid-cols-2 gap-x-2 gap-y-1.5 border-t border-[#252a38] pt-2">
            {(
              [
                ['showFanLines', 'Fan lines'],
                ['showArcs', 'Arcs'],
                ['showGrid', 'Grid (5×5)'],
                ['showCornerNumbers', 'Corner numbers'],
                ['showAngleNames', 'Angle names'],
              ] as const
            ).map(([key, lbl]) => (
              <label
                key={key}
                className="inline-flex items-center gap-1.5 text-[11px] text-slate-300 cursor-pointer hover:text-white"
              >
                <input
                  id={`gsq-opt-${key}`}
                  type="checkbox"
                  checked={settings[key]}
                  onChange={(e) => onChange({ ...settings, [key]: e.target.checked })}
                  className="h-3 w-3 rounded accent-teal-500"
                />
                <span>{lbl}</span>
              </label>
            ))}
          </div>

          {/* Angles follow + Fit */}
          <div className="flex items-center justify-between gap-2 border-t border-[#252a38] pt-2">
            <select
              id="gsq-projection-select"
              value={settings.angleProjection}
              onChange={(e) =>
                onChange({
                  ...settings,
                  angleProjection: e.target.value as GannSquareProjectionMode,
                })
              }
              title="Only matters on Log axis: True angles curve on Log; Screen box keeps straight geometry"
              className="flex-1 rounded border border-[#252a38] bg-[#0f1117] px-2 py-1 text-[10px] text-slate-200"
            >
              <option value="auto">Angles: Automatic</option>
              <option value="true_angles">True angles (both axes)</option>
              <option value="screen_box">Screen box (both axes)</option>
            </select>
            <button
              id="gsq-fit-square"
              type="button"
              onClick={onFitSquare}
              className="inline-flex items-center gap-1 rounded border border-teal-500/40 bg-teal-500/15 px-2 py-1 text-[10px] font-medium text-teal-200 hover:bg-teal-500/25 cursor-pointer"
            >
              <Maximize2 className="h-3 w-3" />
              <span>Fit square</span>
            </button>
          </div>
        </div>

        {/* Angle Analysis Readout */}
        {data && (
          <div className="rounded-md border border-[#252a38] bg-[#151821]/70 p-2">
            <div className="mb-1 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              <span>Where price sits on angles</span>
              <span className="font-mono-num text-teal-300">{data.avgRatioLabel}</span>
            </div>
            <div className="mb-2 flex flex-wrap items-center gap-1.5 font-mono-num text-[10px]">
              {data.nearestSupport && (
                <span className="rounded border border-emerald-500/35 bg-emerald-500/10 px-1.5 py-0.5 text-emerald-300">
                  Sup: {data.nearestSupport.label} (${formatGannPrice(data.nearestSupport.currentPrice)})
                </span>
              )}
              {data.nearestResistance && (
                <span className="rounded border border-red-500/35 bg-red-500/10 px-1.5 py-0.5 text-red-300">
                  Res: {data.nearestResistance.label} (${formatGannPrice(data.nearestResistance.currentPrice)})
                </span>
              )}
            </div>
            <div className="max-h-44 space-y-0.5 overflow-y-auto pr-1 font-mono-num text-[10px]">
              {data.angles.map((ang) => {
                const pos = ang.pctDist >= 0;
                const priceTxt =
                  ang.currentPrice >= 1_000_000
                    ? `$${(ang.currentPrice / 1_000_000).toFixed(2)}M`
                    : `$${formatGannPrice(ang.currentPrice)}`;
                const absPct = Math.abs(ang.pctDist);
                const sign = pos ? '+' : '-';
                const pctTxt =
                  absPct >= 1_000_000
                    ? `${sign}${(absPct / 1_000_000).toFixed(1)}M%`
                    : absPct >= 10_000
                      ? `${sign}${(absPct / 1_000).toFixed(0)}k%`
                      : `${sign}${absPct.toFixed(1)}%`;
                return (
                  <div
                    key={ang.label}
                    className={`flex items-center justify-between gap-2 rounded px-1.5 py-0.5 hover:bg-[#1e2433] ${
                      ang.primary ? 'bg-[#1e2433]/60 font-semibold' : ''
                    }`}
                  >
                    <span className="inline-flex items-center gap-1.5 text-slate-200 shrink-0">
                      <span
                        className="inline-block h-1.5 w-2.5 rounded-sm"
                        style={{ backgroundColor: ang.color }}
                      />
                      {ang.label}
                    </span>
                    <span className="truncate text-slate-300">{priceTxt}</span>
                    <span className={`w-16 shrink-0 text-right ${pos ? 'text-red-400' : 'text-emerald-400'}`}>
                      {pctTxt}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
