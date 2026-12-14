import { useCallback, useEffect, useMemo, useState } from 'react';
import type { WatchlistGroup } from '../types';

const STORAGE_KEY = 'pulsewave.watchlist.groups.v2';

function slugify(name: string): string {
  const base = name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
  return base || 'group';
}

export function useWatchlist(defaultGroups: WatchlistGroup[]) {
  const [groups, setGroups] = useState<WatchlistGroup[]>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0) {
          return parsed;
        }
      }
    } catch {
      // ignore storage errors
    }
    return defaultGroups;
  });

  // Sync defaults on initial load when localStorage has no saved v2 groups yet
  useEffect(() => {
    if (groups.length === 0 && defaultGroups.length > 0) {
      setGroups(defaultGroups);
    }
  }, [defaultGroups, groups.length]);

  const persist = useCallback((next: WatchlistGroup[]) => {
    setGroups(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // ignore storage errors
    }
  }, []);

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
      const sym = raw.trim().toUpperCase().replace(/[^A-Z0-9.-]/g, '');
      if (!sym || groups.length === 0) return null;
      const gid = targetGroupId && groups.some((g) => g.id === targetGroupId)
        ? targetGroupId
        : groups[0].id;
      const next = groups.map((g) => {
        if (g.id !== gid) return g;
        if (g.tickers.includes(sym)) return g;
        return { ...g, tickers: [...g.tickers, sym] };
      });
      persist(next);
      return sym;
    },
    [groups, persist],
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
    (sym: string, fromGroupId: string, toGroupId: string) => {
      if (fromGroupId === toGroupId) return;
      const next = groups.map((g) => {
        if (g.id === fromGroupId) {
          return { ...g, tickers: g.tickers.filter((t) => t !== sym) };
        }
        if (g.id === toGroupId) {
          return g.tickers.includes(sym) ? g : { ...g, tickers: [...g.tickers, sym] };
        }
        return g;
      });
      persist(next);
    },
    [groups, persist],
  );

  const resetWatchlist = useCallback(() => {
    persist(defaultGroups);
  }, [defaultGroups, persist]);

  const exportWatchlistJson = useCallback(() => {
    const payload = { groups };
    const blob = new Blob([JSON.stringify(payload, null, 2) + '\n'], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'watchlist.json';
    a.click();
    URL.revokeObjectURL(url);
  }, [groups]);

  return {
    groups,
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
