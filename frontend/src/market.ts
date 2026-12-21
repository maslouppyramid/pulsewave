import type {
  IndexPayload,
  PackageId,
  Snapshot,
  TickerPayload,
  TimeframeKey,
} from './types';

export const packages = {
  pkg1_elliott_wave: { shortcut: '1', name: 'Elliott Wave' },
  pkg6_relative_strength: { shortcut: '6', name: 'Relative Strength' },
} as const;
export const packageIds = Object.keys(packages) as PackageId[];

export function chartRoute(hash: string) {
  const [path, search] = hash.split('?');
  const match = /^#\/chart\/([A-Z0-9.-]+)$/i.exec(path);
  if (!match) return null;
  const params = new URLSearchParams(search);
  return {
    ticker: match[1].toUpperCase(),
    timeframe: (params.get('tf') === 'weekly' ? 'weekly' : 'daily') as TimeframeKey,
    pkg: packageIds.find((id) => packages[id].shortcut === params.get('pkg')) ?? packageIds[0],
  };
}

function embedded(name: string): string | null {
  if (typeof document === 'undefined') return null;
  return document.getElementById('market-' + name)?.textContent ?? null;
}

// Use the original complete ticker payload. A direct ticker page already
// contains the same JSON, before the app runs. Only user navigation cancels it.
async function readJson<T>(name: string, signal?: AbortSignal, release?: string): Promise<T> {
  const data = embedded(name);
  if (data) return JSON.parse(data) as T;
  const version = release ? '?v=' + encodeURIComponent(release) : '';
  const response = await fetch('./data/' + encodeURIComponent(name) + '.json' + version, { signal });
  if (!response.ok) throw Error('HTTP ' + response.status);
  return response.json();
}

function validateSnapshot(snapshot?: Snapshot) {
  if (
    snapshot &&
    (snapshot.schema !== 2 ||
      !snapshot.id ||
      !snapshot.through ||
      !Number.isFinite(Date.parse(snapshot.next_close)) ||
      packageIds.some((id) => !snapshot.packages?.[id]?.version))
  ) {
    throw Error('Unsupported snapshot. Refresh to load the latest dashboard.');
  }
}

// Older snapshots have no manifest. Never infer the strategy version from the app build.
export const market = {
  async index() {
    const data = await readJson<IndexPayload>('index');
    validateSnapshot(data.snapshot);
    if (
      !data.watchlist?.length ||
      !data.tickers?.length ||
      data.watchlist.some(
        (t) =>
          !data.tickers.some(
            (r) =>
              r.ticker === t &&
              r.last_bar_date &&
              (!data.snapshot || r.last_bar_date === data.snapshot.through) &&
              packageIds.every(
                (id) => r.timeframes?.daily?.packages?.[id] && r.timeframes?.weekly?.packages?.[id],
              ),
          ),
      )
    ) {
      throw Error('Incomplete watchlist snapshot.');
    }
    return data;
  },
  async ticker(symbol: string, index: IndexPayload, signal?: AbortSignal) {
    const data = await readJson<TickerPayload>(symbol, signal, index.snapshot?.id);
    validateSnapshot(data.snapshot);
    const row = index.tickers.find((t) => t.ticker === symbol);
    if (
      data.ticker !== symbol ||
      data.snapshot?.id !== index.snapshot?.id ||
      data.data_source !== index.data_source ||
      data.last_bar_date !== row?.last_bar_date ||
      data.timeframes?.daily?.candles?.at(-1)?.time !== data.last_bar_date ||
      (['daily', 'weekly'] as const).some(
        (tf) =>
          !data.timeframes[tf]?.candles?.length ||
          packageIds.some((id) => !data.timeframes[tf]?.packages?.[id]),
      )
    ) {
      throw Error('Chart and dashboard snapshots differ. Refresh to load the latest data.');
    }
    return data;
  },
};
