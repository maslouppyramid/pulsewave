import type { PackageVariantData, TimeframeDataset, IndexPayload, PackageId, Snapshot, TickerPayload, TimeframeKey } from './types';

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

export type ChartData = Omit<TickerPayload, 'timeframes'> & {tf: TimeframeKey; frame: TimeframeDataset};

async function request<T>(url: string, signal?: AbortSignal, immutable = false): Promise<T> {
  const controller = new AbortController();
  const abort = () => controller.abort();
  if (signal?.aborted) throw Error('Cancelled');
  signal?.addEventListener('abort', abort, {once:true});
  const timer = setTimeout(abort, immutable ? 4500 : 8500);
  try {
    const res = await fetch(url, {
      signal: controller.signal,
      cache: immutable ? 'force-cache' : 'no-cache',
    });
    if (!res.ok) throw Error('HTTP ' + res.status);
    return (await res.json()) as T;
  } catch (err) {
    if (controller.signal.aborted) throw Error('Data request timed out.');
    throw err;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', abort);
  }
}

function fetchJson<T>(name: string, signal?: AbortSignal): Promise<T> {
  return request('./data/' + encodeURIComponent(name) + '.json', signal);
}

function embeddedIndex() {
  return typeof document !== 'undefined' && document.getElementById('market-index')?.textContent;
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
    const embedded = embeddedIndex();
    const data: IndexPayload = embedded ? JSON.parse(embedded) : await fetchJson<IndexPayload>('index');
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
    const data = await fetchJson<TickerPayload>(symbol, signal);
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

  async chart(symbol: string, index: IndexPayload, tf: TimeframeKey, key: string, signal: AbortSignal): Promise<ChartData> {
    const id = index.snapshot?.id;
    if (id && embeddedIndex()) {
      const prefix = './charts/' + id + '/' + encodeURIComponent(symbol) + '-' + tf;
      const sibling = new AbortController();
      const stop = () => sibling.abort();
      signal.addEventListener('abort', stop, {once:true});
      try {
        type Extra = {id:string; symbol:string; tf:string; key:string; variant:PackageVariantData};
        const [data, extra] = await Promise.all([
          request<ChartData>(prefix + '.json', sibling.signal, true),
          key === 'medium_strict' ? undefined :
            request<Extra>(prefix + '-' + key + '.json', sibling.signal, true),
        ]);
        const row = index.tickers.find(t => t.ticker === symbol);
        if (data.snapshot?.id !== id || data.ticker !== symbol || data.tf !== tf ||
            data.last_bar_date !== row?.last_bar_date || data.data_source !== index.data_source ||
            !data.frame.candles.length || packageIds.some(pkg => !data.frame.packages[pkg]) ||
            (tf === 'daily' && data.frame.candles.at(-1)?.time !== data.last_bar_date)) {
          throw Error('Unexpected chart data');
        }
        if (extra) {
          if (extra.id !== id || extra.symbol !== symbol || extra.tf !== tf || extra.key !== key || !extra.variant)
            throw Error('Unexpected variant');
          data.frame.packages.pkg1_elliott_wave.variants = {[key]: extra.variant};
        }
        return data;
      } catch (error) {
        if (signal.aborted) throw error;
        // A missing or stalled compact file can still be recovered from the complete ticker.
      } finally {
        stop();
        signal.removeEventListener('abort', stop);
      }
    }
    const {timeframes, ...header} = await market.ticker(symbol, index, signal);
    return {...header, tf, frame:timeframes[tf]};
  },
};
