import {
  moveSymbol,
  moveGroup,
  PORTFOLIO_ID,
  addToPortfolio,
  portfolioSymbols,
  readBook,
  type Book,
  isPortfolioName,
  mergePortfolio,
} from '../chart/lists';
import { useCallback, useEffect, useMemo, useState } from 'react';
import type { WatchlistGroup } from '../types';

const STORAGE_KEY = 'pulsewave.watchlist.groups.v3';

function slugify(name: string): string {
  const base = name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
  return base || 'group';
}

export function useWatchlist(defaultGroups: WatchlistGroup[]) {
  const bookKey = 'pulsewave.lists.v2';
  const [failed, setFailed] = useState(false);
  const [book, setBook] = useState<Book>(() => {
    try {
      const saved = JSON.parse(
        localStorage.getItem(bookKey) ?? localStorage.getItem('pulsewave.lists.v1') ?? 'null',
      );
      if (saved?.lists) return readBook(saved);
      const legacy = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '[]');
      if (Array.isArray(legacy)) return readBook(null, legacy);
    } catch {
      /* use defaults */
    }
    return readBook(null);
  });
  const isPortfolio = book.active === PORTFOLIO_ID;
  const portfolioGroups = book.lists.find((l) => l.id === PORTFOLIO_ID)!.groups;
  const portfolio = useMemo(() => portfolioSymbols(portfolioGroups), [portfolioGroups]);
  const list = book.lists.find((l) => l.id === book.active)!;
  const groups = list.groups.length ? list.groups : defaultGroups;
  useEffect(() => {
    if (!book.lists[0].groups.length && !defaultGroups.length) return;
    try {
      localStorage.setItem(bookKey, JSON.stringify(book));
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }, [book, defaultGroups]);
  const patch = useCallback((changes: Partial<Book>) => setBook((b) => ({ ...b, ...changes })), []);
  const persist = useCallback(
    (groups: WatchlistGroup[]) =>
      setBook((b) => ({ ...b, lists: b.lists.map((l) => (l.id === b.active ? { ...l, groups } : l)) })),
    [],
  );
  function newList(name: string) {
    if (isPortfolioName(name)) return;
    const id = crypto.randomUUID?.() ?? String(Date.now());
    patch({
      active: id,
      lists: [...book.lists, { id, name, groups: [{ id: 'general', name: 'General', tickers: [] }] }],
    });
  }
  function renameList(name: string) {
    if (isPortfolio || isPortfolioName(name)) return;
    patch({ lists: book.lists.map((l) => (l === list ? { ...l, name } : l)) });
  }
  function deleteList() {
    if (!isPortfolio && list.id !== 'main')
      patch({ active: 'main', lists: book.lists.filter((l) => l !== list) });
  }
  function toggle(key: 'favorites' | 'portfolio', sym: string) {
    if (key === 'favorites') {
      const old = book.favorites;
      patch({ favorites: old.includes(sym) ? old.filter((t) => t !== sym) : [...old, sym] });
      return;
    }
    const groups = portfolio.has(sym)
      ? portfolioGroups.map((g) => ({ ...g, tickers: g.tickers.filter((t) => t !== sym) }))
      : addToPortfolio(portfolioGroups, sym);
    patch({ lists: book.lists.map((l) => (l.id === PORTFOLIO_ID ? { ...l, groups } : l)) });
  }
  function importPortfolio(data: unknown) {
    if (!isPortfolio) return;
    const next = mergePortfolio(portfolioGroups, data);
    persist(next);
    return portfolioSymbols(next).size - portfolio.size;
  }
  function reorder(id: string, target: string) {
    persist(moveGroup(groups, id, target));
  }
  const tickers = useMemo(() => {
    const seen = new Set<string>();
    const flat: string[] = [];
    for (const g of groups) {
      for (const t of g.tickers) {
        if (!seen.has(t)) {
          seen.add(t);
          flat.push(t);
        }
      }
    }
    return flat;
  }, [groups]);

  const createGroup = useCallback(
    (rawName: string): string | null => {
      const name = rawName.trim();
      if (!name) return null;
      const baseId = slugify(name);
      let id = baseId;
      let suffix = 2;
      while (groups.some((g) => g.id === id)) {
        id = `${baseId}-${suffix++}`;
      }
      persist([...groups, { id, name, tickers: [] }]);
      return id;
    },
    [groups, persist],
  );

  const renameGroup = useCallback(
    (groupId: string, newName: string) => {
      const trimmed = newName.trim();
      if (!trimmed) return;
      persist(groups.map((g) => (g.id === groupId ? { ...g, name: trimmed } : g)));
    },
    [groups, persist],
  );

  const deleteGroup = useCallback(
    (groupId: string) => {
      if (groups.length <= 1) return;
      persist(groups.filter((g) => g.id !== groupId));
    },
    [groups, persist],
  );

  const addTicker = useCallback(
    (raw: string, targetGroupId?: string): string | null => {
      const sym = raw
        .trim()
        .toUpperCase()
        .replace(/[^A-Z0-9.-]/g, '');
      if (!sym || groups.length === 0) return null;
      const gid =
        targetGroupId && groups.some((g) => g.id === targetGroupId) ? targetGroupId : groups[0].id;
      if (isPortfolio) {
        const next = addToPortfolio(groups, sym, gid);
        if (next === groups) return null;
        persist(next);
        return sym;
      }
      const next = groups.map((g) => {
        if (g.id !== gid) return g;
        if (g.tickers.includes(sym)) return g;
        return { ...g, tickers: [...g.tickers, sym] };
      });
      persist(next);
      return sym;
    },
    [groups, persist, isPortfolio],
  );

  const removeTicker = useCallback(
    (sym: string, groupId?: string) => {
      const next = groups.map((g) => {
        if (groupId && g.id !== groupId) return g;
        return { ...g, tickers: g.tickers.filter((t) => t !== sym) };
      });
      persist(next);
    },
    [groups, persist],
  );

  const moveTicker = useCallback(
    (sym: string, from: string, to: string, before?: string) =>
      persist(moveSymbol(groups, sym, from, to, before)),
    [groups, persist],
  );

  const resetWatchlist = useCallback(() => {
    if (list.id === 'main') persist(defaultGroups);
  }, [defaultGroups, persist, list.id]);

  const exportWatchlistJson = useCallback(() => {
    const payload = { groups };
    const blob = new Blob([JSON.stringify(payload, null, 2) + '\n'], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = isPortfolio ? 'portfolio.json' : 'watchlist.json';
    a.click();
    URL.revokeObjectURL(url);
  }, [groups, isPortfolio]);

  return {
    groups,
    isPortfolio,
    portfolio,
    importPortfolio,
    book,
    list,
    patch,
    newList,
    renameList,
    deleteList,
    toggle,
    reorder,
    failed,
    tickers,
    createGroup,
    renameGroup,
    deleteGroup,
    addTicker,
    removeTicker,
    moveTicker,
    resetWatchlist,
    exportWatchlistJson,
  };
}
