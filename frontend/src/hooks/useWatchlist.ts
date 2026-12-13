import { useCallback, useEffect, useState } from 'react';

const STORAGE_KEY = 'pulsewave.watchlist.v1';

export function useWatchlist(defaultTickers: string[]) {
  const [tickers, setTickers] = useState<string[]>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0) {
          return parsed.map((t) => String(t).trim().toUpperCase()).filter(Boolean);
        }
      }
    } catch {
      // ignore storage errors
    }
    return defaultTickers;
  });

  useEffect(() => {
    if (tickers.length === 0 && defaultTickers.length > 0) {
      setTickers(defaultTickers);
    }
  }, [defaultTickers, tickers.length]);

  const persist = useCallback((next: string[]) => {
    setTickers(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // ignore storage errors
    }
  }, []);

  const addTicker = useCallback(
    (raw: string): string | null => {
      const sym = raw.trim().toUpperCase().replace(/[^A-Z0-9.-]/g, '');
      if (!sym) return null;
      if (!tickers.includes(sym)) {
        persist([...tickers, sym]);
      }
      return sym;
    },
    [persist, tickers],
  );

  const removeTicker = useCallback(
    (sym: string) => {
      const next = tickers.filter((t) => t !== sym);
      persist(next);
    },
    [persist, tickers],
  );

  const resetWatchlist = useCallback(() => {
    persist(defaultTickers);
  }, [defaultTickers, persist]);

  const exportWatchlistJson = useCallback(() => {
    const blob = new Blob([JSON.stringify(tickers, null, 2) + '\n'], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'watchlist.json';
    a.click();
    URL.revokeObjectURL(url);
  }, [tickers]);

  return {
    tickers,
    addTicker,
    removeTicker,
    resetWatchlist,
    exportWatchlistJson,
  };
}
