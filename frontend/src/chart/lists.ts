import type { WatchlistGroup } from '../types';

export function moveSymbol(
  groups: WatchlistGroup[],
  ticker: string,
  source: string,
  target: string,
  before?: string,
) {
  if (
    !groups.some((g) => g.id === target) ||
    !groups.some((g) => g.id === source && g.tickers.includes(ticker)) ||
    (ticker === before && source === target)
  )
    return groups;
  return groups.map((g) => {
    if (g.id !== source && g.id !== target) return g;
    const tickers = g.tickers.filter((t) => t !== ticker);
    if (g.id === target) {
      const index = before ? tickers.indexOf(before) : -1;
      tickers.splice(index < 0 ? tickers.length : index, 0, ticker);
    }
    return { ...g, tickers };
  });
}
export function moveGroup(groups: WatchlistGroup[], id: string, target: string) {
  const from = groups.findIndex((g) => g.id === id),
    to = groups.findIndex((g) => g.id === target);
  if (from < 0 || to < 0 || from === to) return groups;
  const result = [...groups];
  result.splice(to, 0, ...result.splice(from, 1));
  return result;
}

export const PORTFOLIO_ID = 'portfolio';
export const PORTFOLIO_LIMIT = 50;
export type Watchlist = { id: string; name: string; groups: WatchlistGroup[] };
export type Book = {
  active: string;
  lists: Watchlist[];
  favorites: string[];
  flags: Record<string, string>;
};

export function isPortfolioName(name: string) {
  return name.trim().toLowerCase() === 'portfolio';
}

// Version 1 kept membership in a separate array. Only the permanent list owns it now.
export function readBook(
  saved: (Book & { portfolio?: string[] }) | null,
  legacy: WatchlistGroup[] = [],
): Book {
  const main = { id: 'main', name: 'Watchlist', groups: legacy };
  const lists = saved?.lists?.some((l) => l.id === 'main') ? saved.lists : [main];
  const portfolio = lists.find((l) => l.id === PORTFOLIO_ID) ?? {
    id: PORTFOLIO_ID,
    name: 'Portfolio',
    groups: [{ id: 'daily', name: 'Daily review', tickers: [...new Set(saved?.portfolio ?? [])] }],
  };
  const others = lists
    .filter((l) => l.id !== PORTFOLIO_ID)
    .map((l) => (isPortfolioName(l.name) ? { ...l, name: l.name + ' (custom)' } : l));
  others.splice(1, 0, portfolio);
  return {
    lists: others,
    active: saved && others.some((l) => l.id === saved.active) ? saved.active : 'main',
    favorites: saved?.favorites ?? [],
    flags: saved?.flags ?? {},
  };
}

export function portfolioSymbols(groups: WatchlistGroup[]) {
  return new Set(groups.flatMap((g) => g.tickers));
}

export function addToPortfolio(groups: WatchlistGroup[], ticker: string, groupId = groups[0]?.id) {
  const current = portfolioSymbols(groups);
  if (
    !ticker ||
    current.has(ticker) ||
    current.size >= PORTFOLIO_LIMIT ||
    !groups.some((g) => g.id === groupId)
  )
    return groups;
  return groups.map((g) => (g.id === groupId ? { ...g, tickers: [...g.tickers, ticker] } : g));
}

// Import is additive. Preserve the local category of any existing ticker and reject
// the entire file on malformed input or overflow.
export function mergePortfolio(groups: WatchlistGroup[], data: unknown) {
  const incoming = (data as { groups?: unknown })?.groups;
  if (!Array.isArray(incoming) || !incoming.length)
    throw Error('Choose an exported portfolio JSON file.');
  const next = groups.map((g) => ({ ...g, tickers: [...g.tickers] }));
  const existing = portfolioSymbols(next);
  for (const g of incoming) {
    if (
      !g ||
      typeof g.name !== 'string' ||
      !g.name.trim() ||
      g.name.length > 80 ||
      !Array.isArray(g.tickers)
    )
      throw Error('Invalid group in portfolio file.');
    let dest = next.find((x) => x.name === g.name);
    for (const t of g.tickers) {
      if (typeof t !== 'string' || !/^[A-Z0-9][A-Z0-9.-]{0,14}$/.test(t))
        throw Error('Invalid ticker in portfolio file.');
      if (existing.has(t)) continue;
      if (existing.size >= PORTFOLIO_LIMIT)
        throw Error('Import exceeds the 50 ticker limit. No changes made.');
      if (!dest) {
        let i = next.length;
        while (next.some((x) => x.id === 'import-' + i)) i++;
        dest = { id: 'import-' + i, name: g.name, tickers: [] };
        next.push(dest);
      }
      dest.tickers.push(t);
      existing.add(t);
    }
  }
  return next;
}
