export type TimeframeKey = 'daily' | 'weekly';
export type StatusType = 'bullish' | 'neutral' | 'bearish';
export type PackageId = keyof typeof import('./market').packages;
export type SensitivityKey = 'tight' | 'medium' | 'wide';
export type ViewMode = 'matrix' | 'workbench';

export interface CandlePoint {
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface LinePoint {
  time: string;
  value: number;
}

export interface ChartMarker {
  time: string;
  position: 'aboveBar' | 'belowBar';
  color: string;
  shape: 'arrowUp' | 'arrowDown' | 'circle' | 'square';
  text: string;
}

export type DegreeMode = 'macro' | 'active_sub' | 'all_sub';

export interface ChartZone {
  label: string;
  low: number;
  high: number;
  color: string;
  borderColor: string;
  kind: 'target' | 'support' | 'confluence' | 'htf';
  start_time?: string;
  end_time?: string;
}

export interface ChartPriceLine {
  price: number;
  title: string;
  color: string;
  lineStyle: 'solid' | 'dashed' | 'dotted';
  start_time?: string;
}

export interface RuleCheck {
  label: string;
  passed: boolean;
  detail?: string;
}

export interface Levels {
  target: number | null;
  target_zone: [number, number] | null;
  support: number | null;
  support_zone: [number, number] | null;
  invalidation: number | null;
  invalidation_basis: string;
}

export interface Scorecard {
  title: string;
  score: number;
  total: number;
  threshold_alert: string | null;
  items: RuleCheck[];
}

export interface PreBuyCategory {
  category: string;
  items: RuleCheck[];
}

export interface CommentaryBlock {
  phase_label: string;
  reminder: string;
  warning: string | null;
  action_plan: string[];
  failed_level_protocol: string | null;
}

export interface MacroWavePoint {
  time: string;
  price: number;
  kind: 'low' | 'high';
  label: string;
  anchor?: 'start' | 'end' | 'invalidated' | 'developing';
}

export interface SubwavePoint {
  time: string;
  price: number;
  kind: 'low' | 'high';
  label: string;
  is_vertex?: boolean;
}

interface WavePartition {
  kind?: 'impulse' | 'abc';
  indices?: number[];
  reason?: string;
}
export interface SubwaveLeg {
  subdivision?: WavePartition & { children?: (WavePartition & { part: number })[] };
  parent_label: string;
  is_motive: boolean;
  points: SubwavePoint[];
}

export interface WaveCycleItem {
  cycle_id: number;
  kind: string;
  label: string;
  banner_label?: string;
  start_date: string;
  end_date: string;
  start_price: number;
  end_price: number;
  change_pct: number;
  rules_passed: number;
  rules_total: number;
  fib_summary: string;
  status: 'completed' | 'invalidated' | 'active';
  lead_in?: MacroWavePoint[];
  context_points?: MacroWavePoint[];
  shared_label?: string;
  macro_points?: MacroWavePoint[];
  subwaves?: SubwaveLeg[];
  fib_zones?: ChartZone[];
}

export interface BacktestSummary {
  long_trades: number;
  long_wins: number;
  long_losses: number;
  win_rate_pct: number | null;
  avg_return_pct: number | null;
  avg_r: number | null;
  profit_factor: number | null;
  avg_mfe_pct: number | null;
  avg_mae_pct: number | null;
  warning_signals: number;
  warnings_accurate: number;
  warning_accuracy_pct: number | null;
  avg_drawdown_avoided_pct: number | null;
}

export interface BacktestSignal {
  id: number;
  kind: 'long' | 'warning';
  signal_date: string;
  entry_date: string;
  exit_date: string;
  badge: string;
  entry_price: number;
  invalidation: number | null;
  target: number | null;
  exit_price: number;
  return_pct: number;
  r_multiple: number | null;
  mfe_pct: number | null;
  mae_pct: number | null;
  outcome: string;
  won: boolean;
  bars_held: number;
}

export interface BacktestPayload {
  methodology: string;
  window_start: string | null;
  window_end: string | null;
  summary: BacktestSummary;
  signals: BacktestSignal[];
  markers: ChartMarker[];
}

export interface PackageOverlays {
  zigzag?: LinePoint[];
  past_zigzag?: LinePoint[];
  active_zigzag?: LinePoint[];
  wave_cycles?: WaveCycleItem[];
  active_start_date?: string | null;
  markers?: ChartMarker[];
  past_markers?: ChartMarker[];
  backtest_markers?: ChartMarker[];
  zones?: ChartZone[];
  price_lines?: ChartPriceLine[];
  ema_50?: LinePoint[];
  ema_200?: LinePoint[];
  ema_9?: LinePoint[];
  ema_21?: LinePoint[];
  rs_line?: LinePoint[];
  rs_ma?: LinePoint[];
  mansfield_rs?: LinePoint[];
}

export interface TradePlan {
  strategy_profile: string;
  action: 'BUY_STOP' | 'ENTER_LONG' | 'TAKE_PROFIT_WARN' | 'WAIT_CONFIRMATION' | 'AVOID';
  entry_trigger: number | null;
  entry_rule: string;
  stop_price: number | null;
  partial_15r_price: number | null;
  target_price: number | null;
  reward_risk_ratio: number | null;
  exit_rule: string;
  active_gates: RuleCheck[];
  primary_scenario: string;
  alternate_scenario: string;
}

export interface PackageVariantData {
  wave_map?: import('./chart/waveMap').WaveMap;
  status: StatusType;
  badge: string;
  a_plus_setup: boolean;
  wave_phase: string | null;
  correction_type: string | null;
  alternation_note: string | null;
  scale_mode: 'log' | 'linear' | null;
  title: string;
  summary: string;
  levels: Levels;
  rules: RuleCheck[];
  metrics: Record<string, unknown>;
  scorecards: Record<string, Scorecard>;
  pre_buy_checklist: PreBuyCategory[];
  commentary: CommentaryBlock | null;
  wave_history?: WaveCycleItem[];
  backtest?: BacktestPayload | null;
  trade_plan?: TradePlan | null;
  overlays: PackageOverlays;
}

export interface PackageResult extends PackageVariantData {
  package_id: PackageId;
  package_num: number;
  name: string;
  variants?: Record<string, PackageVariantData> | null;
}

export interface MacroFibLevel {
  ratio: number;
  label: string;
  price: number;
  kind: 'retrace' | 'extreme' | 'extension';
  emphasis: boolean;
  start_time: string;
}

export interface GeometryPoint {
  time: string;
  price: number;
}

export interface GeometryRay {
  label: string;
  multiplier?: number;
  emphasis?: boolean;
  active_price: number;
  projected_price: number;
  points: GeometryPoint[];
}

export interface GeometryFan {
  id: string;
  kind: 'fib_fan' | 'gann_fan';
  direction: 'up' | 'down';
  secondary: boolean;
  label: string;
  anchor_a: GeometryPoint;
  anchor_b: GeometryPoint;
  rays: GeometryRay[];
}

export interface SymmetricalChannel {
  direction: 'up' | 'down';
  upper: GeometryRay;
  median: GeometryRay;
  lower: GeometryRay;
}

export interface GannSquarePriceLevel {
  ratio: number;
  label: string;
  price: number;
  emphasis: boolean;
  start_time: string;
  end_time: string;
}

export interface GannSquareTimeLine {
  ratio: number;
  label: string;
  time: string;
  future_bars: number;
  emphasis: boolean;
}

export interface GannSquareDiagonal {
  kind: 'primary' | 'diamond' | 'mirror' | 'mirror_sub';
  points: GeometryPoint[];
  projected_price: number | null;
}

export interface GannSquareOverlay {
  available: boolean;
  box_start_time?: string;
  box_end_time?: string;
  extended_end_time?: string;
  price_low?: number;
  price_high?: number;
  span_bars?: number;
  has_mirror?: boolean;
  next_turn?: { label: string; bars_ahead: number } | null;
  price_levels?: GannSquarePriceLevel[];
  time_lines?: GannSquareTimeLine[];
  diagonals?: GannSquareDiagonal[];
}

export interface MacroGeometryOverlay {
  available: boolean;
  anchor_summary?: string;
  macro_fibs?: {
    horizontal_levels: MacroFibLevel[];
    fib_fans: GeometryFan[];
    channel: SymmetricalChannel | null;
  };
  gann_fans?: GeometryFan[];
  gann_square?: GannSquareOverlay | null;
}

export interface TimeframeDataset {
  candles: CandlePoint[];
  confluence: {
    bullish: number;
    total: number;
  };
  shared_overlays?: {
    macro_geometry?: MacroGeometryOverlay;
  };
  packages: Record<PackageId, PackageResult>;
}

export interface Snapshot {
  schema: number;
  id: string;
  calendar: string;
  through: string;
  next_close: string;
  revision: string;
  packages: Record<PackageId, {name: string; version: string; timeframes: TimeframeKey[]}>;
}

export interface TickerPayload {
  snapshot?: Snapshot;
  ticker: string;
  data_source: string;
  last_bar_date: string;
  price: number;
  change_pct: number;
  ma_hierarchy: Record<string, number | null>;
  timeframes: Record<TimeframeKey, TimeframeDataset>;
}

export interface IndexPackageSummary {
  status: StatusType;
  badge: string;
  a_plus_setup?: boolean;
  rs_rank?: number;
}

export interface WatchlistGroup {
  id: string;
  name: string;
  tickers: string[];
}

export interface BacktestAggregateStats {
  long_trades: number;
  long_wins: number;
  win_rate_pct: number | null;
  avg_return_pct: number | null;
  avg_r: number | null;
  profit_factor: number | null;
  warning_signals: number;
  warnings_accurate: number;
  warning_accuracy_pct: number | null;
}

export interface IndexTimeframeSummary {
  wave_count?: import('./chart/waveMap').WaveCount;
  confluence: {
    bullish: number;
    total: number;
  };
  a_plus_setup: boolean;
  wave_phase: string | null;
  rs_rank: number | null;
  mansfield_rs: number | null;
  dist_52w_high_pct: number | null;
  pkg1_backtest?: {
    long_trades: number;
    long_wins?: number;
    win_rate_pct: number | null;
    avg_return_pct?: number | null;
    avg_r: number | null;
    profit_factor?: number | null;
    warning_signals: number;
    warnings_accurate?: number;
    warning_accuracy_pct: number | null;
  };
  packages: Record<PackageId, IndexPackageSummary>;
}

export interface IndexTickerRow {
  ticker: string;
  group_id?: string;
  group_name?: string;
  price: number;
  change_pct: number;
  last_bar_date: string;
  timeframes: Record<TimeframeKey, IndexTimeframeSummary>;
}

export interface IndexPayload {
  snapshot?: Snapshot;
  generated_at: string;
  data_source: string;
  phase: number;
  benchmark: string;
  groups?: WatchlistGroup[];
  watchlist: string[];
  backtest_aggregates?: Record<
    TimeframeKey,
    {
      all: BacktestAggregateStats;
      by_group: Record<string, BacktestAggregateStats>;
    }
  >;
  eligible_packages: Record<string, PackageId[]>;
  tickers: IndexTickerRow[];
}
