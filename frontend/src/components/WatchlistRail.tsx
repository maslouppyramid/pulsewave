import { useEffect, useMemo, useRef, useState, type DragEvent } from 'react';
import {
  BriefcaseBusiness,
  Check,
  ChevronDown,
  ChevronLeft,
  Ellipsis,
  FolderPlus,
  Plus,
  Search,
  Star,
  X,
  ArrowDownUp,
  Flag,
  Layers3,
} from 'lucide-react';
import type { IndexTickerRow, TimeframeKey } from '../types';
import type { useWatchlist } from '../hooks/useWatchlist';
import { importCsv, type Quote } from '../chart/history';
import { PORTFOLIO_ID, PORTFOLIO_LIMIT, isPortfolioName } from '../chart/lists';
import './watchlist.css';

type Props = {
  lists: ReturnType<typeof useWatchlist>;
  rows: IndexTickerRow[];
  extras: Quote[];
  onImport: (q: Quote) => void;
  onOrder: (symbols: string[]) => void;
  selectedTicker: string;
  timeframe: TimeframeKey;
  onToggleCollapse: () => void;
  onSelectTicker: (s: string) => void;
};
const colors = {
  Red: '#fb758a',
  Orange: '#f9ab55',
  Green: '#45d4aa',
  Blue: '#6faeff',
  Purple: '#b39bfc',
};
const tabs = [
  ['all', 'All', Layers3],
  ['favorites', 'Favorites', Star],
  ['portfolio', 'Portfolio', BriefcaseBusiness],
] as const;
type Mode =
  | 'New list'
  | 'Rename list'
  | 'Delete list'
  | 'New group'
  | 'Rename group'
  | 'Delete group'
  | 'Reset list';
type Menu = { name: Mode | 'Manage list' | 'Symbol'; group?: string; ticker?: string; value?: string };
const money = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export function WatchlistRail({
  lists,
  rows,
  extras,
  onOrder,
  onImport,
  selectedTicker,
  timeframe,
  onToggleCollapse,
  onSelectTicker,
}: Props) {
  const { book, groups, list, patch, toggle } = lists;
  const [query, search] = useState('');
  const [tab, view] = useState<'all' | 'favorites'>('all');
  const { isPortfolio, portfolio: members } = lists;
  const full = members.size >= PORTFOLIO_LIMIT;
  const [browse, browsing] = useState(false);
  const lastList = useRef('main');
  const input = useRef<HTMLInputElement>(null);
  const [notice, notify] = useState('');
  const [menuError, setMenuError] = useState('');
  const [sort, order] = useState<'manual' | 'gainers' | 'losers' | 'name'>('manual');
  const [collapsed, fold] = useState<string[]>([]);
  const [target, to] = useState('');
  const [menu, open] = useState<Menu | null>(null);
  const [error, report] = useState('');
  const [drop, highlight] = useState('');
  const drag = useRef<{ group: string; ticker?: string } | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const rail = useRef<HTMLDivElement>(null);
  const q = query.trim().toUpperCase();
  const gid = groups.find((g) => g.id === target)?.id ?? groups[0]?.id;
  const market = useMemo(() => new Map(rows.map((row) => [row.ticker, row])), [rows]);
  const quotes = useMemo(
    () => new Map<string, Quote | IndexTickerRow>([...extras, ...rows].map((r) => [r.ticker, r])),
    [rows, extras],
  );
  const matches = useMemo(
    () =>
      [...new Set([...quotes.keys(), ...lists.tickers])]
        .filter((t) => t.includes(q))
        .sort((a, b) => Number(b.startsWith(q)) - Number(a.startsWith(q)) || a.localeCompare(b)),
    [q, quotes, lists.tickers],
  );
  const picking = isPortfolio && (browse || !!q);
  const searching = picking || !!q;
  const sections = searching
    ? [{ id: 'search', name: 'Search results', tickers: matches }]
    : tab === 'all'
      ? groups
      : [
          {
            id: tab,
            name: 'Favorites',
            tickers: book[tab],
          },
        ];
  const manual = !searching && tab === 'all' && sort === 'manual';
  function sorted(syms: string[]) {
    if (sort === 'manual') return syms;
    if (sort === 'name') return [...syms].sort();
    return [...syms].sort((a, b) => {
      const x = quotes.get(a)?.change_pct,
        y = quotes.get(b)?.change_pct;
      if (x === undefined || y === undefined) return Number(x === undefined) - Number(y === undefined);
      return (x - y) * (sort === 'gainers' ? -1 : 1);
    });
  }
  const visible = sections.map((g) => ({
    ...g,
    tickers: sorted(g.tickers),
    closed: !searching && tab === 'all' && collapsed.includes(g.id),
  }));
  const sequence = [...new Set(visible.flatMap((g) => (g.closed ? [] : g.tickers)))].join(',');
  useEffect(() => {
    onOrder(sequence ? sequence.split(',') : []);
  }, [sequence, onOrder]);
  useEffect(() => {
    const el = rail.current?.querySelector<HTMLElement>('[aria-current=true]');
    el?.scrollIntoView({ block: 'nearest' });
  }, [selectedTicker, tab, list.id]);
  useEffect(() => {
    setMenuError('');
    const el = dialog.current;
    if (menu) {
      el?.showModal();
      el?.querySelector('input')?.focus();
    } else el?.close();
  }, [menu]);
  function choose(sym: string) {
    browsing(false);
    onSelectTicker(sym);
    search('');
    report('');
  }
  function add(sym: string) {
    if (!lists.addTicker(sym, gid)) return;
    view('all');
    fold(collapsed.filter((x) => x !== gid));
    if (picking) {
      search('');
      input.current?.focus();
      rail.current?.scrollTo(0, 0);
    } else choose(sym);
  }
  function switchList(id: string) {
    if (!isPortfolio) lastList.current = list.id;
    patch({ active: id });
    resetView();
  }
  function changeTab(key: (typeof tabs)[number][0]) {
    if (key === 'portfolio') {
      switchList(PORTFOLIO_ID);
      return;
    }
    if (isPortfolio)
      switchList(book.lists.some((l) => l.id === lastList.current) ? lastList.current : 'main');
    view(key);
  }
  function finishPicking() {
    browsing(false);
    search('');
    report('');
    input.current?.blur();
  }
  function resetView() {
    browsing(false);
    notify('');
    view('all');
    search('');
    fold([]);
    to('');
    order('manual');
    report('');
  }
  function start(e: DragEvent, group: string, ticker?: string) {
    drag.current = { group, ticker };
    e.dataTransfer.setData('text/plain', ticker ?? group);
    e.dataTransfer.effectAllowed = 'move';
  }
  function handlers(group: string, ticker?: string) {
    return {
      draggable: manual,
      onDragStart: (e: DragEvent) => start(e, group, ticker),
      onDragEnd: () => {
        drag.current = null;
        highlight('');
      },
      onDragOver: (e: DragEvent) => {
        if (manual && drag.current) {
          e.preventDefault();
          highlight(group + (ticker ?? ''));
        }
      },
      onDrop: (e: DragEvent) => {
        e.preventDefault();
        const source = drag.current;
        if (manual && source) {
          if (source.ticker) lists.moveTicker(source.ticker, source.group, group, ticker);
          else lists.reorder(source.group, group);
        }
        highlight('');
        drag.current = null;
      },
    };
  }
  const selected = menu?.ticker ?? '';
  const favorite = book.favorites.includes(selected),
    portfolio = members.has(selected);
  const group = groups.find((g) => g.id === menu?.group);
  const confirm = menu?.name.startsWith('Delete') || menu?.name === 'Reset list';
  function submit(name: string) {
    if (!confirm && !name) return;
    if ((menu?.name === 'New list' || menu?.name === 'Rename list') && isPortfolioName(name)) {
      setMenuError('Portfolio is already available in the list menu.');
      return;
    }
    switch (menu?.name) {
      case 'New list':
        lists.newList(name);
        resetView();
        break;
      case 'Rename list':
        lists.renameList(name);
        break;
      case 'Delete list':
        lists.deleteList();
        resetView();
        break;
      case 'Reset list':
        lists.resetWatchlist();
        resetView();
        break;
      case 'New group':
        to(lists.createGroup(name) ?? '');
        view('all');
        search('');
        break;
      case 'Rename group':
        lists.renameGroup(group!.id, name);
        break;
      case 'Delete group':
        lists.deleteGroup(group!.id);
        break;
    }
    open(null);
  }
  return (
    <aside className="pw-rail">
      <header>
        <select
          aria-label="Watchlist"
          value={list.id}
          onChange={(e) => {
            switchList(e.target.value);
          }}
        >
          {book.lists.map((l) => (
            <option key={l.id} value={l.id}>
              {l.name}
            </option>
          ))}
        </select>
        <button aria-label="New list" title="New list" onClick={() => open({ name: 'New list' })}>
          <Plus size={16} />
        </button>
        <button
          aria-label="Manage list"
          title="Manage list"
          onClick={() => open({ name: 'Manage list' })}
        >
          <Ellipsis size={16} />
        </button>
        <button aria-label="Collapse watchlist" onClick={onToggleCollapse}>
          <ChevronLeft size={16} />
        </button>
      </header>
      <div className="pw-search">
        <Search size={15} />
        <input
          ref={input}
          aria-label="Find symbol"
          placeholder={isPortfolio ? 'Find a ticker for Portfolio' : 'Find or add a symbol'}
          value={query}
          onChange={(e) => {
            search(e.target.value);
            notify('');
            report('');
          }}
          onKeyDown={(e) => {
            if (e.key === 'Escape') finishPicking();
            if (e.key === 'Enter' && q && matches.length) {
              if (picking && matches[0] === q && !members.has(q) && !full) add(q);
              else choose(matches[0]);
            }
          }}
        />
        {q && (
          <button onClick={() => search('')} aria-label="Clear search">
            <X size={14} />
          </button>
        )}
      </div>
      {isPortfolio && (
        <div className="pw-portfolio">
          <div>
            <strong>
              {members.size} / {PORTFOLIO_LIMIT}
            </strong>{' '}
            tickers
          </div>
          {picking ? (
            <button onClick={finishPicking}>
              <Check size={14} />
              Done
            </button>
          ) : (
            <button
              onClick={() => {
                browsing(true);
                notify('');
                input.current?.focus();
                rail.current?.scrollTo(0, 0);
              }}
              disabled={full}
            >
              <Plus size={14} />
              Add tickers
            </button>
          )}
        </div>
      )}
      {notice && (
        <div role="status" className="pw-notice">
          {notice}
        </div>
      )}
      {isPortfolio && full && (
        <div role="status" className="pw-notice">
          Portfolio full. Remove a ticker to add another.
        </div>
      )}
      {searching ? (
        <div className="pw-target">
          Add to
          <select aria-label="Add to group" value={gid} onChange={(e) => to(e.target.value)}>
            {groups.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </select>
        </div>
      ) : (
        <nav>
          {tabs.map(([key, label, Icon]) => (
            <button
              key={key}
              aria-pressed={isPortfolio ? key === 'portfolio' : tab === key}
              onClick={() => changeTab(key)}
            >
              <Icon size={12} />
              {label}
            </button>
          ))}
        </nav>
      )}
      {q && !(picking && full) && !quotes.has(q) && /^[A-Z0-9][A-Z0-9.-]{0,14}$/.test(q) && (
        <div className="pw-import">
          <label>
            Import daily CSV for {q}
            <input
              className="sr-only"
              type="file"
              accept=".csv,text/csv"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                e.target.value = '';
                if (!file) return;
                try {
                  const quote = importCsv(q, await file.text());
                  onImport(quote);
                  add(q);
                } catch (err) {
                  report(err instanceof Error ? err.message : 'Invalid file');
                }
              }}
            />
          </label>
          <small>Date, Open, High, Low, Close, Volume · YYYY-MM-DD · Saved in this browser</small>
        </div>
      )}
      {(lists.failed || error) && (
        <p role="alert">
          {lists.failed ? 'Storage full or unavailable. List edits are temporary.' : error}
        </p>
      )}
      <div className="pw-sort">
        <ArrowDownUp size={12} />
        <select
          aria-label="Sort symbols"
          value={sort}
          onChange={(e) => {
            order(e.target.value as typeof sort);
            e.target.blur();
          }}
        >
          <option value="manual">Custom order</option>
          <option value="gainers">Top gainers</option>
          <option value="losers">Top losers</option>
          <option value="name">Symbol A–Z</option>
        </select>
        {!searching && tab === 'all' && (
          <button onClick={() => open({ name: 'New group' })} aria-label="New group" title="New group">
            <FolderPlus size={14} />
          </button>
        )}
      </div>
      <div className="pw-scroll" ref={rail}>
        {visible.map((g) => (
          <div key={g.id}>
            <div
              className="pw-category"
              data-drop={drop === g.id}
              {...handlers(g.id)}
              title={manual ? 'Drag to reorder groups or drop a ticker here' : ''}
            >
              <button
                disabled={searching || tab !== 'all'}
                onClick={() =>
                  fold(g.closed ? collapsed.filter((x) => x !== g.id) : [...collapsed, g.id])
                }
              >
                {!searching && tab === 'all' && (
                  <ChevronDown size={13} style={{ transform: g.closed ? 'rotate(-90deg)' : '' }} />
                )}
                <span>{g.name}</span>
                <small>{g.tickers.length}</small>
              </button>
              {!searching && tab === 'all' && (
                <button
                  aria-label={'Manage ' + g.name}
                  onClick={() => open({ name: 'Rename group', group: g.id, value: g.name })}
                >
                  <Ellipsis size={14} />
                </button>
              )}
            </div>
            {!g.closed &&
              g.tickers.map((sym) => {
                const r = quotes.get(sym),
                  tf = market.get(sym)?.timeframes[timeframe],
                  fav = book.favorites.includes(sym);
                const added = picking
                  ? members.has(sym)
                  : groups.find((item) => item.id === gid)?.tickers.includes(sym);
                const badge =
                  tf?.packages.pkg1_elliott_wave.badge ??
                  (r && 'data_source' in r ? r.data_source + ' · ' + r.last_bar_date : 'Import CSV');
                return (
                  <div
                    className="pw-symbol"
                    key={sym}
                    {...handlers(g.id, sym)}
                    data-drop={drop === g.id + sym}
                    aria-current={selectedTicker === sym}
                  >
                    <button
                      onClick={() => toggle('favorites', sym)}
                      aria-label={'Favorite ' + sym}
                      aria-pressed={fav}
                    >
                      <Star size={12} fill={fav ? 'currentColor' : 'none'} />
                    </button>
                    <button className="pw-open" onClick={() => choose(sym)} title={sym + ' · ' + badge}>
                      <strong>
                        <span>{sym}</span>
                        {book.flags[sym] && (
                          <Flag size={11} color={book.flags[sym]} fill={book.flags[sym]} />
                        )}
                        {tf?.a_plus_setup && <span className="text-emerald-400">✦</span>}
                      </strong>
                      <span>{r ? '$' + money.format(r.price) : '—'}</span>
                      <small>
                        {badge}
                        {tf && ' · ' + tf.confluence.bullish + '/' + tf.confluence.total}
                      </small>
                      {r && (
                        <small className={r.change_pct >= 0 ? 'positive' : 'negative'}>
                          {r.change_pct > 0 ? '+' : ''}
                          {r.change_pct.toFixed(2)}%
                        </small>
                      )}
                    </button>
                    {searching ? (
                      <button
                        className={picking ? 'pw-pick' : ''}
                        title={
                          picking
                            ? added
                              ? 'Already in Portfolio'
                              : full
                                ? 'Portfolio full'
                                : 'Add to Portfolio'
                            : added
                              ? 'Already in group'
                              : 'Add to group'
                        }
                        aria-label={
                          picking
                            ? added
                              ? sym + ' in Portfolio'
                              : 'Add ' + sym + ' to Portfolio'
                            : 'Add ' + sym
                        }
                        disabled={added || (picking && full)}
                        onClick={() => add(sym)}
                      >
                        {added ? <Check size={14} /> : <Plus size={16} />}
                      </button>
                    ) : (
                      <>
                        {isPortfolio && (
                          <button
                            className="pw-remove"
                            aria-label={'Remove ' + sym + ' from Portfolio'}
                            title="Remove from Portfolio"
                            onClick={() => {
                              lists.removeTicker(sym, g.id);
                              notify('');
                            }}
                          >
                            <X size={14} />
                          </button>
                        )}
                        <button
                          title="Flag, portfolio or move"
                          aria-label={'Manage ' + sym}
                          onClick={() =>
                            open({
                              name: 'Symbol',
                              group: tab === 'all' ? g.id : undefined,
                              ticker: sym,
                            })
                          }
                        >
                          <Ellipsis size={14} />
                        </button>
                      </>
                    )}
                  </div>
                );
              })}
            {!g.closed && !g.tickers.length && (
              <div className="pw-empty">
                {q ? (
                  'No saved charts match.'
                ) : isPortfolio ? (
                  <div className="pw-empty-portfolio">
                    <BriefcaseBusiness size={21} />
                    <strong>{members.size ? 'Empty group' : 'Your daily review list'}</strong>
                    {!full && (
                      <>
                        {!members.has(selectedTicker) && quotes.has(selectedTicker) && (
                          <button
                            onClick={() => {
                              lists.addTicker(selectedTicker, g.id);
                              notify('');
                            }}
                          >
                            <Plus size={13} />
                            Add {selectedTicker}
                          </button>
                        )}
                        <button
                          onClick={() => {
                            to(g.id);
                            browsing(true);
                            input.current?.focus();
                          }}
                        >
                          Browse tickers
                        </button>
                      </>
                    )}
                  </div>
                ) : tab === 'favorites' ? (
                  'Star a symbol to keep it here.'
                ) : (
                  'Search above to add symbols.'
                )}
              </div>
            )}
          </div>
        ))}
      </div>
      <dialog
        ref={dialog}
        className="pw-list-menu"
        onCancel={() => open(null)}
        onClick={(e) => {
          if (e.target === dialog.current) open(null);
        }}
      >
        {menu && (
          <div key={menu.name}>
            <header>
              <strong>{selected || menu.name}</strong>
              <button aria-label="Close" onClick={() => open(null)}>
                <X size={16} />
              </button>
            </header>
            {menuError && <p role="alert">{menuError}</p>}
            {menu.name === 'Manage list' && isPortfolio ? (
              <>
                <button onClick={() => open({ name: 'New group' })}>New group</button>
                <button
                  onClick={() => {
                    lists.exportWatchlistJson();
                    open(null);
                  }}
                >
                  Export portfolio.json
                </button>
                <label className="pw-restore">
                  Import portfolio JSON
                  <input
                    type="file"
                    className="sr-only"
                    accept=".json,application/json"
                    onChange={async (e) => {
                      const file = e.target.files?.[0];
                      e.target.value = '';
                      if (!file) return;
                      try {
                        const count = lists.importPortfolio(JSON.parse(await file.text()));
                        notify(
                          count ? 'Added ' + count + ' tickers.' : 'All tickers already in Portfolio.',
                        );
                        open(null);
                      } catch (err) {
                        setMenuError(err instanceof Error ? err.message : 'Invalid portfolio file.');
                      }
                    }}
                  />
                </label>
                <small>
                  Import adds missing tickers and keeps existing groups. Save an export to move your list
                  to another download or browser.
                </small>
              </>
            ) : menu.name === 'Manage list' ? (
              <>
                <button onClick={() => open({ name: 'Rename list', value: list.name })}>
                  Rename list
                </button>
                <button
                  onClick={() => {
                    lists.exportWatchlistJson();
                    open(null);
                  }}
                >
                  Export watchlist JSON
                </button>
                <button
                  className="danger"
                  onClick={() =>
                    open({ name: list.id === 'main' ? 'Reset list' : 'Delete list', value: list.name })
                  }
                >
                  {list.id === 'main' ? 'Reset list' : 'Delete list'}
                </button>
              </>
            ) : menu.name === 'Symbol' ? (
              <>
                <div className="pw-flags">
                  {Object.entries(colors).map(([name, color]) => (
                    <button
                      key={name}
                      title={name}
                      aria-label={name + ' flag'}
                      aria-pressed={book.flags[selected] === color}
                      onClick={() => patch({ flags: { ...book.flags, [selected]: color } })}
                    >
                      <Flag size={16} fill={color} color={color} />
                    </button>
                  ))}
                  <button
                    aria-label="Clear flag"
                    onClick={() => patch({ flags: { ...book.flags, [selected]: '' } })}
                  >
                    <X size={15} />
                  </button>
                </div>
                <button onClick={() => toggle('favorites', selected)}>
                  {favorite ? 'Remove from favorites' : 'Add to favorites'}
                </button>
                <button
                  disabled={!portfolio && full}
                  onClick={() => {
                    toggle('portfolio', selected);
                    open(null);
                  }}
                >
                  {portfolio
                    ? 'Remove from portfolio'
                    : full
                      ? 'Portfolio full (50)'
                      : 'Add to portfolio'}
                </button>
                {group && groups.length > 1 && (
                  <select
                    aria-label="Move to group"
                    value=""
                    onChange={(e) => {
                      lists.moveTicker(selected, group.id, e.target.value);
                      open(null);
                    }}
                  >
                    <option disabled value="">
                      Move to group…
                    </option>
                    {groups
                      .filter((g) => g !== group)
                      .map((g) => (
                        <option key={g.id} value={g.id}>
                          {g.name}
                        </option>
                      ))}
                  </select>
                )}
                {group && !isPortfolio && (
                  <button
                    className="danger"
                    onClick={() => {
                      lists.removeTicker(selected, group.id);
                      open(null);
                    }}
                  >
                    Remove from {group.name}
                  </button>
                )}
              </>
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  submit(String(new FormData(e.currentTarget).get('name') ?? '').trim());
                }}
              >
                {confirm ? (
                  <p>
                    {menu.name} “{menu.value}”? This replaces or removes its current groups or symbols.
                    Chart data and drawings are kept.
                  </p>
                ) : (
                  <input
                    name="name"
                    aria-label="Name"
                    placeholder="Name"
                    defaultValue={menu.value}
                    maxLength={40}
                    required
                    autoFocus
                  />
                )}
                <footer>
                  {menu.name === 'Rename group' && groups.length > 1 ? (
                    <button
                      type="button"
                      className="danger"
                      onClick={() => open({ ...menu, name: 'Delete group' })}
                    >
                      Delete group
                    </button>
                  ) : (
                    <button type="button" onClick={() => open(null)}>
                      Cancel
                    </button>
                  )}
                  <button className="pw-apply">{confirm ? 'Confirm' : 'Save'}</button>
                </footer>
              </form>
            )}
          </div>
        )}
      </dialog>
    </aside>
  );
}
