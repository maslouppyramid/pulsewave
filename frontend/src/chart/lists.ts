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
