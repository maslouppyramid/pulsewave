import type { CandlePoint } from '../types';

export interface AnchorPoint {
  idx: number;
  time: string;
  price: number;
}

export type PriceAxisOverride = 'auto' | 'log' | 'linear';

// ---------------------------------------------------------------------------
// Shared Anchor & Formatting Helpers
// ---------------------------------------------------------------------------

export function findAllTimeLow(candles: CandlePoint[]): AnchorPoint {
  let bestIdx = 0;
  let bestPrice = Number.POSITIVE_INFINITY;
  for (let i = 0; i < candles.length; i++) {
    const lo = candles[i].low;
    if (lo > 0 && lo < bestPrice) {
      bestPrice = lo;
      bestIdx = i;
    }
  }
  if (!Number.isFinite(bestPrice) || candles.length === 0) {
    return { idx: 0, time: '', price: 1 };
  }
  return { idx: bestIdx, time: candles[bestIdx].time, price: bestPrice };
}

export function findAllTimeHigh(candles: CandlePoint[]): AnchorPoint {
  let bestIdx = 0;
  let bestPrice = 0;
  for (let i = 0; i < candles.length; i++) {
    const hi = candles[i].high;
    if (hi > bestPrice) {
      bestPrice = hi;
      bestIdx = i;
    }
  }
  if (bestPrice <= 0 || candles.length === 0) {
    return { idx: 0, time: '', price: 1 };
  }
  return { idx: bestIdx, time: candles[bestIdx].time, price: bestPrice };
}

export function formatGannPrice(p: number): string {
  if (!Number.isFinite(p)) return '—';
  if (p >= 1000) {
    return p.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  if (p >= 10) return p.toFixed(2);
  if (p >= 1) return p.toFixed(3);
  return p.toFixed(4);
}

// ---------------------------------------------------------------------------
// Square of 9 Math & Settings
// ---------------------------------------------------------------------------

export type Sq9Tier = 'full' | 'half' | 'quarter' | 'minor';

export interface Sq9Settings {
  anchorMode: 'atl' | 'ath' | 'manual';
  manualPrice: number | null;
  manualIdx: number | null;
  manualTime: string | null;
  scaleMode: 'auto' | 'log' | 'linear';
  maxCycles: number;
  showFull: boolean;
  showHalf: boolean;
  showQuarter: boolean;
  showMinor: boolean;
  showLabels: boolean;
  lineWidth: 1 | 2 | 3 | 4;
}

export const DEFAULT_SQ9_SETTINGS: Sq9Settings = {
  anchorMode: 'atl',
  manualPrice: null,
  manualIdx: null,
  manualTime: null,
  scaleMode: 'auto',
  maxCycles: 40,
  showFull: true,
  showHalf: false,
  showQuarter: false,
  showMinor: false,
  showLabels: true,
  lineWidth: 1,
};

export interface Sq9Level {
  step: number;
  price: number;
  tier: Sq9Tier;
  color: string;
  dashed: boolean;
  label: string;
  pctDist: number;
}

export interface Sq9ComputedData {
  pivotPrice: number;
  pivotTime: string | null;
  pivotIdx: number | null;
  isLog: boolean;
  currentPrice: number;
  stepPos: number;
  wheelAngleDeg: number;
  positionSummary: string;
  levels: Sq9Level[];
  ladderAbove: Sq9Level[];
  ladderBelow: Sq9Level[];
}

export const SQ9_TIER_META: Record<
  Sq9Tier,
  { name: string; sub: string; color: string; dashed: boolean }
> = {
  full: { name: 'Full cycles (8/8)', sub: '360°', color: '#A0A0A0', dashed: false },
  half: { name: 'Half cycles (4/8)', sub: '180°', color: '#E2A94E', dashed: false },
  quarter: { name: 'Quarter turns (2/8, 6/8)', sub: '90° / 270°', color: '#6FA8E3', dashed: true },
  minor: { name: 'Minor eighths (1, 3, 5, 7)', sub: '45° steps', color: '#9AA9B8', dashed: true },
};

function formatSq9StepLabel(n: number): string {
  if (n > 0) {
    const c = Math.floor(n / 8);
    const r = n % 8;
    if (r === 0) return `${c} ${c === 1 ? 'cycle' : 'cycles'}`;
    if (c === 0) return `+${r}/8`;
    return `${c}c + ${r}/8`;
  }
  const k = -n;
  const c = Math.floor(k / 8);
  const r = k % 8;
  if (r === 0) return `-${c} ${c === 1 ? 'cycle' : 'cycles'}`;
  if (c === 0) return `-${r}/8`;
  return `-${c}c - ${r}/8`;
}

function sq9TierForStep(n: number): Sq9Tier {
  const rem = ((n % 8) + 8) % 8;
  if (rem === 0) return 'full';
  if (rem === 4) return 'half';
  if (rem === 2 || rem === 6) return 'quarter';
  return 'minor';
}

export function computeSquareOf9(
  candles: CandlePoint[],
  chartUseLog: boolean,
  settings: Sq9Settings,
): Sq9ComputedData | null {
  if (candles.length === 0) return null;
  const currentPrice = candles[candles.length - 1].close;
  if (currentPrice <= 0) return null;

  let pivotPrice: number;
  let pivotIdx: number | null = null;
  let pivotTime: string | null = null;

  if (settings.anchorMode === 'manual' && settings.manualPrice !== null && settings.manualPrice > 0) {
    pivotPrice = settings.manualPrice;
    pivotIdx = settings.manualIdx;
    pivotTime = settings.manualTime;
  } else if (settings.anchorMode === 'ath') {
    const ath = findAllTimeHigh(candles);
    pivotPrice = ath.price;
    pivotIdx = ath.idx;
    pivotTime = ath.time;
  } else {
    const atl = findAllTimeLow(candles);
    pivotPrice = atl.price;
    pivotIdx = atl.idx;
    pivotTime = atl.time;
  }

  if (pivotPrice <= 0) return null;

  const isLog = settings.scaleMode === 'auto' ? chartUseLog : settings.scaleMode === 'log';
  const maxCycles = Math.max(1, Math.min(60, Math.round(settings.maxCycles)));
  const maxSteps = maxCycles * 8;

  const stepPos = isLog
    ? Math.log(currentPrice / pivotPrice) / Math.log(1.05)
    : (Math.sqrt(currentPrice) - Math.sqrt(pivotPrice)) / 0.125;

  const wheelSteps = ((stepPos % 8) + 8) % 8;
  const wheelAngleDeg = (wheelSteps / 8) * 360;

  let positionSummary: string;
  if (stepPos >= 0) {
    const wholeCycles = Math.floor(stepPos / 8);
    const eighths = stepPos - wholeCycles * 8;
    positionSummary = `Price sits at ${wholeCycles}c + ${eighths.toFixed(1)}/8 above the pivot.`;
  } else {
    const cyclesBelow = Math.abs(stepPos) / 8;
    positionSummary = `Price is ${cyclesBelow.toFixed(2)} cycles below the pivot.`;
  }

  const tierEnabled: Record<Sq9Tier, boolean> = {
    full: settings.showFull,
    half: settings.showHalf,
    quarter: settings.showQuarter,
    minor: settings.showMinor,
  };

  // Search from 0 outward AND around currentPrice (so linear multi-100-cycle charts stay populated)
  const centerStep = Math.round(stepPos);
  const loStep = Math.min(-maxSteps, centerStep - maxSteps);
  const hiStep = Math.max(maxSteps, centerStep + maxSteps);
  const sqrtPivot = Math.sqrt(pivotPrice);

  const candidates: Sq9Level[] = [];
  for (let n = loStep; n <= hiStep; n++) {
    if (n === 0) continue;
    // Keep within user's maxCycles range from either pivot or current price
    if (Math.abs(n) > maxSteps && Math.abs(n - centerStep) > 240) continue;
    const tier = sq9TierForStep(n);
    if (!tierEnabled[tier]) continue;

    let price: number;
    if (isLog) {
      price = pivotPrice * Math.pow(1.05, n);
    } else {
      const s = sqrtPivot + n * 0.125;
      if (s <= 0) continue;
      price = s * s;
    }
    if (!Number.isFinite(price) || price <= 0) continue;

    const meta = SQ9_TIER_META[tier];
    candidates.push({
      step: n,
      price,
      tier,
      color: meta.color,
      dashed: meta.dashed,
      label: formatSq9StepLabel(n),
      pctDist: ((price - currentPrice) / currentPrice) * 100,
    });
  }

  // Cap rendered chart levels to nearest 480 around current price
  let renderedLevels = candidates;
  if (candidates.length > 480) {
    renderedLevels = [...candidates]
      .sort((a, b) => Math.abs(a.step - stepPos) - Math.abs(b.step - stepPos))
      .slice(0, 480)
      .sort((a, b) => a.step - b.step);
  }

  // Ladder shows nearest 8 enabled levels above and 8 below current price (regardless of maxCycles cap)
  const above = candidates
    .filter((lv) => lv.price > currentPrice)
    .sort((a, b) => a.price - b.price)
    .slice(0, 8)
    .reverse();

  const below = candidates
    .filter((lv) => lv.price <= currentPrice)
    .sort((a, b) => b.price - a.price)
    .slice(0, 8);

  return {
    pivotPrice,
    pivotTime,
    pivotIdx,
    isLog,
    currentPrice,
    stepPos,
    wheelAngleDeg,
    positionSummary,
    levels: renderedLevels,
    ladderAbove: above,
    ladderBelow: below,
  };
}

// ---------------------------------------------------------------------------
// Gann Square Math & Settings
// ---------------------------------------------------------------------------

export type GannSquareWidthMode =
  | 'auto'
  | '90'
  | '180'
  | '360'
  | '720'
  | '1440'
  | '2880'
  | 'custom';

export type GannSquareProjectionMode = 'auto' | 'true_angles' | 'screen_box';

export interface GannSquareSettings {
  anchorMode: 'atl' | 'manual';
  manualIdx: number | null;
  manualTime: string | null;
  manualPrice: number | null;
  widthMode: GannSquareWidthMode;
  customWidth: number;
  pricePerBarMode: string; // 'auto' | 'manual' | numeric preset string
  manualPricePerBar: number;
  showFanLines: boolean;
  showArcs: boolean;
  showGrid: boolean;
  showCornerNumbers: boolean;
  showAngleNames: boolean;
  angleProjection: GannSquareProjectionMode;
}

export const DEFAULT_GANN_SQUARE_SETTINGS: GannSquareSettings = {
  anchorMode: 'atl',
  manualIdx: null,
  manualTime: null,
  manualPrice: null,
  widthMode: 'auto',
  customWidth: 360,
  pricePerBarMode: 'auto',
  manualPricePerBar: 1,
  showFanLines: true,
  showArcs: true,
  showGrid: true,
  showCornerNumbers: true,
  showAngleNames: false,
  angleProjection: 'auto',
};

export interface GannFanAngleSpec {
  label: string;
  mult: number;
  color: string;
  primary?: boolean;
  currentPrice: number;
  pctDist: number;
}

export interface GannGridLevel {
  fraction: number; // 0.2, 0.4, 0.6, 0.8
  color: string;
  barIdx: number;
  price: number;
}

export interface GannArcSpec {
  bandFraction: number;
  radius: number;
  isSecondLine: boolean;
  color: string;
}

export interface GannSquareComputedData {
  anchor: AnchorPoint;
  widthBars: number;
  pricePerBar: number;
  autoPricePerBar: number;
  presetRates: number[];
  topPrice: number;
  useScreenBox: boolean;
  isCurvedOnAxis: boolean;
  boxVToPrice: (v: number) => number;
  grid: GannGridLevel[];
  angles: GannFanAngleSpec[];
  arcs: GannArcSpec[];
  currentPrice: number;
  avgRisePerBar: number;
  avgRatioLabel: string;
  nearestSupport: GannFanAngleSpec | null;
  nearestResistance: GannFanAngleSpec | null;
}

const WIDTH_PROGRESSION = [90, 180, 360, 720, 1440, 2880, 5760, 11520];
const CLEAN_RATES = [
  0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000,
];
const GRID_FRACTIONS = [0.2, 0.4, 0.6, 0.8];
const GRID_COLORS = ['#FB8C00', '#26C6DA', '#4CAF50', '#1E9E8A'];
const ARC_BANDS = [
  { band: 0.2, r2: Math.hypot(0.2, 0.2), color: '#FB8C00' }, // ~0.2828
  { band: 0.4, r2: Math.hypot(0.4, 0.2), color: '#26C6DA' }, // ~0.4472
  { band: 0.6, r2: Math.hypot(0.6, 0.2), color: '#4CAF50' }, // ~0.6325
  { band: 0.8, r2: Math.hypot(0.8, 0.2), color: '#1E9E8A' }, // ~0.8246
  { band: 1.0, r2: Math.hypot(1.0, 0.2), color: '#2962FF' }, // ~1.0198
];

const FAN_ANGLE_DEFINITIONS: Array<{
  label: string;
  mult: number;
  color: string;
  primary?: boolean;
}> = [
  { label: '8x1', mult: 8, color: '#B39DDB' },
  { label: '5x1', mult: 5, color: '#7E57C2' },
  { label: '4x1', mult: 4, color: '#2962FF' },
  { label: '3x1', mult: 3, color: '#12806F' },
  { label: '2x1', mult: 2, color: '#1E9E8A' },
  { label: '1x1', mult: 1, color: '#4CAF50', primary: true },
  { label: '1x2', mult: 0.5, color: '#26C6DA' },
  { label: '1x3', mult: 1 / 3, color: '#FB8C00' },
  { label: '1x4', mult: 0.25, color: '#78909C' },
  { label: '1x5', mult: 0.2, color: '#E91E63' },
  { label: '1x8', mult: 0.125, color: '#B39DDB' },
];

function computeAutoRate(
  candles: CandlePoint[],
  anchor: AnchorPoint,
  widthBars: number,
  chartUseLog: boolean,
): number {
  let maxHigh = anchor.price * 1.1;
  for (let i = anchor.idx; i < candles.length; i++) {
    if (candles[i].high > maxHigh) maxHigh = candles[i].high;
  }

  if (chartUseLog) {
    const targetTop = Math.max(maxHigh * 1.45, anchor.price * 1.35);
    const rawRate = Math.max(0.005, (targetTop - anchor.price) / widthBars);
    for (const r of CLEAN_RATES) {
      if (r >= rawRate * 0.85) return r;
    }
    return CLEAN_RATES[CLEAN_RATES.length - 1];
  }

  // Linear auto-fit: find slope from anchor where 1x1 line gets the most price touches
  // while keeping box top high enough to cover major swing highs.
  const minRate = Math.max(0.0005, (maxHigh * 0.72 - anchor.price) / widthBars);
  const maxRate = Math.max(minRate * 4, (maxHigh * 3.0 - anchor.price) / widthBars);
  const candidateSet = new Set<number>();
  const barsFromAnchor = Math.max(1, candles.length - 1 - anchor.idx);
  for (let i = anchor.idx + 2; i < candles.length; i++) {
    const dt = i - anchor.idx;
    const sLow = (candles[i].low - anchor.price) / dt;
    const sHigh = (candles[i].high - anchor.price) / dt;
    if (sLow >= minRate && sLow <= maxRate) candidateSet.add(Number(sLow.toPrecision(4)));
    if (sHigh >= minRate && sHigh <= maxRate) candidateSet.add(Number(sHigh.toPrecision(4)));
  }
  const rangeRate = Math.max(minRate, (maxHigh * 1.08 - anchor.price) / Math.max(barsFromAnchor, 10));
  for (const mult of [0.5, 0.75, 1.0, 1.25, 1.5]) {
    const r = rangeRate * mult;
    if (r >= minRate && r <= maxRate) candidateSet.add(Number(r.toPrecision(4)));
  }

  let bestRate = Math.min(maxRate, Math.max(minRate, rangeRate));
  let bestTouches = -1;
  for (const slope of candidateSet) {
    let touches = 0;
    for (let i = anchor.idx + 1; i < candles.length; i++) {
      const lineP = anchor.price + slope * (i - anchor.idx);
      if (candles[i].low <= lineP * 1.015 && candles[i].high >= lineP * 0.985) {
        touches++;
      }
    }
    if (touches > bestTouches) {
      bestTouches = touches;
      bestRate = slope;
    }
  }
  return Number(bestRate.toPrecision(3));
}

export function computeGannSquare(
  candles: CandlePoint[],
  chartUseLog: boolean,
  settings: GannSquareSettings,
): GannSquareComputedData | null {
  if (candles.length < 5) return null;
  const lastIdx = candles.length - 1;
  const currentPrice = candles[lastIdx].close;
  if (currentPrice <= 0) return null;

  let anchor: AnchorPoint;
  if (
    settings.anchorMode === 'manual' &&
    settings.manualIdx !== null &&
    settings.manualIdx >= 0 &&
    settings.manualIdx < candles.length
  ) {
    const idx = settings.manualIdx;
    anchor = {
      idx,
      time: candles[idx].time,
      price: settings.manualPrice !== null && settings.manualPrice > 0 ? settings.manualPrice : candles[idx].low,
    };
  } else {
    anchor = findAllTimeLow(candles);
  }
  if (anchor.price <= 0) return null;

  const barsSinceAnchor = Math.max(1, lastIdx - anchor.idx);
  let widthBars: number;
  if (settings.widthMode === 'auto') {
    widthBars = WIDTH_PROGRESSION[WIDTH_PROGRESSION.length - 1];
    for (const w of WIDTH_PROGRESSION) {
      if (barsSinceAnchor <= 0.8 * w) {
        widthBars = w;
        break;
      }
    }
  } else if (settings.widthMode === 'custom') {
    widthBars = Math.max(10, Math.round(settings.customWidth || 360));
  } else {
    widthBars = Math.max(10, Number.parseInt(settings.widthMode, 10) || 360);
  }

  const autoRate = computeAutoRate(candles, anchor, widthBars, chartUseLog);
  let pricePerBar = autoRate;
  if (settings.pricePerBarMode === 'manual') {
    pricePerBar = Math.max(0.0001, settings.manualPricePerBar || autoRate);
  } else if (settings.pricePerBarMode !== 'auto') {
    const parsed = Number.parseFloat(settings.pricePerBarMode);
    if (Number.isFinite(parsed) && parsed > 0) pricePerBar = parsed;
  }

  // Relevant clean presets near autoRate for dropdown
  const presetRates = CLEAN_RATES.filter((r) => r >= autoRate * 0.08 && r <= autoRate * 12);
  if (presetRates.length < 3) {
    presetRates.push(...CLEAN_RATES.slice(6, 13));
  }
  const uniquePresets = Array.from(new Set(presetRates)).sort((a, b) => a - b);

  const topPrice = anchor.price + widthBars * pricePerBar;
  const useScreenBox =
    chartUseLog &&
    (settings.angleProjection === 'auto' || settings.angleProjection === 'screen_box');
  const isCurvedOnAxis = chartUseLog && !useScreenBox;

  const boxVToPrice = (v: number): number => {
    const safeV = Math.max(0, Math.min(12, v));
    if (useScreenBox) {
      return anchor.price * Math.pow(topPrice / anchor.price, safeV);
    }
    return anchor.price + safeV * (topPrice - anchor.price);
  };

  const grid: GannGridLevel[] = GRID_FRACTIONS.map((f, idx) => ({
    fraction: f,
    color: GRID_COLORS[idx],
    barIdx: anchor.idx + f * widthBars,
    price: boxVToPrice(f),
  }));

  const uNow = barsSinceAnchor / widthBars;
  const angles: GannFanAngleSpec[] = FAN_ANGLE_DEFINITIONS.map((def) => {
    const anglePrice = boxVToPrice(def.mult * uNow);
    return {
      label: def.label,
      mult: def.mult,
      color: def.color,
      primary: def.primary,
      currentPrice: anglePrice,
      pctDist: ((anglePrice - currentPrice) / currentPrice) * 100,
    };
  });

  const arcs: GannArcSpec[] = [];
  for (const band of ARC_BANDS) {
    arcs.push({
      bandFraction: band.band,
      radius: band.band,
      isSecondLine: false,
      color: band.color,
    });
    arcs.push({
      bandFraction: band.band,
      radius: band.r2,
      isSecondLine: true,
      color: band.color,
    });
  }

  const avgRisePerBar = (currentPrice - anchor.price) / barsSinceAnchor;
  const avgRatio = avgRisePerBar / Math.max(pricePerBar, 1e-9);
  const avgRatioLabel =
    avgRatio >= 1
      ? `${avgRatio.toFixed(2)}x1`
      : `1x${(1 / Math.max(avgRatio, 0.01)).toFixed(2)}`;

  const below = angles.filter((a) => a.currentPrice <= currentPrice).sort((a, b) => b.currentPrice - a.currentPrice);
  const above = angles.filter((a) => a.currentPrice > currentPrice).sort((a, b) => a.currentPrice - b.currentPrice);

  return {
    anchor,
    widthBars,
    pricePerBar,
    autoPricePerBar: autoRate,
    presetRates: uniquePresets,
    topPrice,
    useScreenBox,
    isCurvedOnAxis,
    boxVToPrice,
    grid,
    angles,
    arcs,
    currentPrice,
    avgRisePerBar,
    avgRatioLabel,
    nearestSupport: below[0] ?? null,
    nearestResistance: above[0] ?? null,
  };
}
