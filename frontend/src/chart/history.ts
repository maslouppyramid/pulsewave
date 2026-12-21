import type { CandlePoint, TickerPayload, TimeframeKey } from '../types';

type Frame = { candles: CandlePoint[]; packages?: undefined; shared_overlays?: undefined };
export type HistoryChart = Pick<
  TickerPayload,
  'ticker' | 'price' | 'last_bar_date' | 'change_pct' | 'data_source'
> & { snapshot?: undefined; timeframes: Record<TimeframeKey, Frame> };
export type Quote = Omit<HistoryChart, 'snapshot' | 'timeframes'>;
const key = 'pulsewave.csv.v1.';
const archive = 'market-archive-';
export function historyIndex(): Quote[] {
  const quotes: Quote[] = JSON.parse(document.getElementById(archive + 'index')?.textContent ?? '[]');
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (k?.startsWith(key)) quotes.push(JSON.parse(localStorage.getItem(k)!).quote);
    }
  } catch {
    /* storage optional */
  }
  return quotes;
}

function parseRows(rows: unknown[][]): CandlePoint[] {
  if (rows.length < 2) throw Error('Supply at least two daily bars.');
  const dates = new Set<string>();
  return rows
    .map((row, i) => {
      const time = String(row[0]).trim();
      const [open, high, low, close, volume] = row.slice(1).map(Number);
      if (
        !/^\d{4}-\d\d-\d\d$/.test(time) ||
        !Number.isFinite(Date.parse(time)) ||
        new Date(time).toISOString().slice(0, 10) !== time ||
        dates.has(time) ||
        row.length !== 6 ||
        row.some((x) => x == null || String(x).trim() === '') ||
        ![open, high, low, close, volume].every(Number.isFinite) ||
        low <= 0 ||
        low > Math.min(open, close) ||
        high < Math.max(open, close) ||
        volume < 0
      )
        throw Error('Invalid or duplicate daily candle at row ' + (i + 2));
      dates.add(time);
      return { time, open, high, low, close, volume };
    })
    .sort((a, b) => a.time.localeCompare(b.time));
}

export function csvRows(csv: string) {
  const [header, ...rows] = csv.trim().replaceAll('"', '').split(/\r?\n/);
  const fields = header
    .toLowerCase()
    .split(',')
    .map((s) => s.trim());
  const idx = ['date', 'open', 'high', 'low', 'close', 'volume'].map((f) => fields.indexOf(f));
  if (idx.includes(-1)) throw Error('Use a CSV with date, open, high, low, close, volume columns.');
  return rows.map((line) => {
    const parts = line.split(',');
    return idx.map((i) => parts[i]);
  });
}

export function historyChart(ticker: string, rows: unknown[][], data_source: string): HistoryChart {
  const daily = parseRows(rows);
  const weekly: CandlePoint[] = [];
  // Group by week ending Friday, retaining the last actual trade date for partial weeks.
  let previous = '';
  for (const bar of daily) {
    const date = new Date(bar.time);
    date.setUTCDate(date.getUTCDate() + ((12 - date.getUTCDay()) % 7));
    const key = date.toISOString().slice(0, 10);
    const w = weekly.at(-1);
    if (!w || previous !== key) weekly.push({ ...bar });
    else {
      w.time = bar.time;
      w.high = Math.max(w.high, bar.high);
      w.low = Math.min(w.low, bar.low);
      w.close = bar.close;
      w.volume += bar.volume;
    }
    previous = key;
  }
  const last = daily.at(-1)!;
  return {
    ticker,
    data_source,
    price: last.close,
    last_bar_date: last.time,
    change_pct: (last.close / daily.at(-2)!.close - 1) * 100,
    timeframes: { daily: { candles: daily }, weekly: { candles: weekly } },
  };
}

export function importCsv(symbol: string, csv: string) {
  const rows = csvRows(csv);
  const { timeframes, ...quote } = historyChart(symbol, rows, 'CSV');
  try {
    localStorage.setItem(key + symbol, JSON.stringify({ quote, rows }));
  } catch {
    throw Error('Browser storage full or blocked. Try a smaller CSV.');
  }
  return quote;
}
export function localHistory(ticker: string) {
  const raw = document.getElementById(archive + ticker)?.textContent;
  if (raw) return historyChart(ticker, JSON.parse(raw), 'Archive');
  const local = localStorage.getItem(key + ticker);
  return local ? historyChart(ticker, JSON.parse(local).rows, 'CSV') : null;
}
