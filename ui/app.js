'use strict';

const TOKEN = new URLSearchParams(location.hash.slice(1)).get('t') || '';
const STORES = [
  { key: 'all', label: 'All', color: '#9aa0ab' },
  { key: 'Steam', label: 'Steam', color: 'var(--steam)' },
  { key: 'Epic', label: 'Epic', color: 'var(--epic)' },
  { key: 'Riot', label: 'Riot', color: 'var(--riot)' },
  { key: 'PC', label: 'PC', color: 'var(--pc)' },
];
const storeColor = (s) => (STORES.find((x) => x.key === s) || STORES[0]).color;
const $ = (id) => document.getElementById(id);

const state = { games: [], hidden: [], stats: {}, store: 'all', sort: 'recent', query: '', featured: null };

/* ---------- api ---------- */
async function api(path, method = 'GET') {
  const res = await fetch(path, { method, headers: { 'X-Token': TOKEN } });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || `HTTP ${res.status}`);
  return body;
}

/* ---------- helpers ---------- */
function ago(ts) {
  if (!ts) return '';
  const s = Date.now() / 1000 - ts;
  if (s < 90) return 'just now';
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  const d = Math.round(s / 86400);
  return d === 1 ? 'yesterday' : `${d} days ago`;
}
function isLight(hex) {
  const n = parseInt(hex.slice(1), 16);
  const [r, g, b] = [n >> 16, (n >> 8) & 255, n & 255];
  return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255 > 0.55;
}
const lastPlayed = (g) => (state.stats[g.id] || {}).last || 0;
const plays = (g) => (state.stats[g.id] || {}).plays || 0;
const initials = (name) => name.split(/[\s:]+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const PLAY_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"/></svg>';

function visibleGames() {
  const q = state.query.trim().toLowerCase();
  const list = state.games.filter((g) =>
    (state.store === 'all' || g.store === state.store) && (!q || g.name.toLowerCase().includes(q)));
  const byName = (a, b) => a.name.localeCompare(b.name);
  return [...list].sort(state.sort === 'az' ? byName : (a, b) => (lastPlayed(b) - lastPlayed(a)) || byName(a, b));
}

/* ---------- hero ---------- */
function setHero(g, kicker) {
  if (!g) return;
  state.featured = g;
  const bg = $('heroBg');
  const img = g.art.hero || g.art.cover || g.art.icon;
  bg.classList.toggle('icon-mode', !g.art.hero && !g.art.cover);
  bg.style.backgroundImage = img ? `url("/art/${img}")` : 'none';
  document.documentElement.style.setProperty('--accent', g.accent);
  document.documentElement.style.setProperty('--on-accent', isLight(g.accent) ? '#0b0c10' : '#ffffff');
  const logo = $('heroLogo');
  logo.hidden = !g.art.logo;
  if (g.art.logo) { logo.src = `/art/${g.art.logo}`; logo.alt = g.name; }
  $('heroTitle').hidden = !!g.art.logo;
  $('heroTitle').textContent = g.name;
  $('heroKicker').textContent = kicker;
  const meta = $('heroMeta');
  meta.replaceChildren();
  const badge = el('span', null, g.store);
  badge.style.color = storeColor(g.store);
  meta.append(badge);
  if (lastPlayed(g)) meta.append(el('span', null, `· played ${ago(lastPlayed(g))}`), el('span', null, `· ${plays(g)}×`));
  else meta.append(el('span', null, '· not played from here yet'));
  $('heroPlay').querySelector('span').textContent = `Play ${g.name.length > 22 ? '' : g.name}`.trim();
}

function defaultHero() {
  const recent = [...state.games].sort((a, b) => lastPlayed(b) - lastPlayed(a))[0];
  if (recent && lastPlayed(recent)) setHero(recent, 'Last played');
  else setHero(state.games.find((g) => g.art.hero) || state.games[0], 'Featured');
}

/* ---------- grid ---------- */
function coverFor(g) {
  const cover = el('div', 'cover');
  if (g.art.cover || g.art.hero) {
    const img = el('img');
    img.src = `/art/${g.art.cover || g.art.hero}`; img.alt = ''; img.loading = 'lazy'; img.decoding = 'async';
    cover.append(img);
  } else if (g.art.icon) {
    cover.classList.add('icon');
    const img = el('img');
    img.src = `/art/${g.art.icon}`; img.alt = '';
    if (g.name === 'Minecraft') img.classList.add('pixel');
    cover.append(img);
  } else {
    cover.classList.add('icon', 'letters');
    cover.append(el('span', null, initials(g.name)));
  }
  const badge = el('div', 'badge', g.store);
  badge.style.setProperty('--c', storeColor(g.store));
  const overlay = el('div', 'play-overlay');
  overlay.innerHTML = `<i>${PLAY_SVG}</i>`;
  cover.append(badge, overlay);
  return cover;
}

function cardFor(g) {
  const card = el('button', 'card');
  card.type = 'button';
  card.dataset.id = g.id;
  card.setAttribute('role', 'listitem');
  card.setAttribute('aria-label', `Play ${g.name}`);
  card.style.setProperty('--glow', g.accent);
  const sub = lastPlayed(g) ? `Played ${ago(lastPlayed(g))}` : g.store;
  card.append(coverFor(g), el('div', 'name', g.name), el('div', 'sub', sub));
  card.addEventListener('click', () => launch(g, card));
  card.addEventListener('mouseenter', () => setHero(g, g.store));
  card.addEventListener('focus', () => setHero(g, g.store));
  return card;
}

function render() {
  const list = visibleGames();
  $('grid').replaceChildren(...list.map(cardFor));
  $('empty').hidden = list.length > 0;
  $('emptyQ').textContent = state.query;
  renderChips();
}

function renderChips() {
  const counts = state.games.reduce((acc, g) => ({ ...acc, [g.store]: (acc[g.store] || 0) + 1 }), {});
  const chips = STORES.filter((s) => s.key === 'all' || counts[s.key]).map((s) => {
    const b = el('button', `chip${state.store === s.key ? ' on' : ''}`);
    b.type = 'button';
    const dot = el('span', 'dot'); dot.style.setProperty('--c', s.color);
    b.append(dot, el('span', null, s.label), el('span', 'n', String(s.key === 'all' ? state.games.length : counts[s.key])));
    b.addEventListener('click', () => { state.store = s.key; render(); });
    return b;
  });
  $('chips').replaceChildren(...chips);
}

function renderHidden() {
  if (!state.hidden.length) return;
  $('hiddenBox').hidden = false;
  $('hiddenSummary').textContent = `${state.hidden.length} file${state.hidden.length > 1 ? 's' : ''} in the folder not shown`;
  $('hiddenList').replaceChildren(...state.hidden.map((h) => {
    const li = el('li');
    li.append(el('b', null, h.file), document.createTextNode(` — ${h.why}`));
    return li;
  }));
}

/* ---------- actions ---------- */
let toastTimer;
function toast(msg, isErr = false) {
  const t = $('toast');
  t.textContent = msg;
  t.classList.toggle('err', isErr);
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 2600);
}

async function launch(g, card) {
  card?.classList.add('launching');
  setTimeout(() => card?.classList.remove('launching'), 1900);
  toast(`Launching ${g.name}…`);
  try {
    const { stat } = await api(`/api/launch/${encodeURIComponent(g.id)}`, 'POST');
    state.stats = { ...state.stats, [g.id]: stat };
  } catch (err) {
    toast(`Couldn't start ${g.name}: ${err.message}`, true);
  }
}

/* ---------- keyboard ---------- */
function columns() {
  const cards = [...$('grid').children];
  if (cards.length < 2) return 1;
  const top = cards[0].offsetTop;
  const idx = cards.findIndex((c) => c.offsetTop !== top);
  return idx === -1 ? cards.length : idx;
}

document.addEventListener('keydown', (e) => {
  const search = $('search');
  const cards = [...$('grid').children];
  const i = cards.indexOf(document.activeElement);
  const moves = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: columns(), ArrowUp: -columns() };
  if (i >= 0 && e.key in moves) {
    e.preventDefault();
    const next = cards[Math.max(0, Math.min(cards.length - 1, i + moves[e.key]))];
    next.focus(); next.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    return;
  }
  if (document.activeElement === search) {
    if (e.key === 'Enter' && cards[0]) cards[0].click();
    if (e.key === 'ArrowDown' && cards[0]) { e.preventDefault(); cards[0].focus(); }
    if (e.key === 'Escape') { search.value = ''; state.query = ''; render(); }
    return;
  }
  if (e.key.length === 1 && !e.ctrlKey && !e.altKey && !e.metaKey) search.focus();
  if (e.key === 'Escape') { search.value = ''; state.query = ''; render(); defaultHero(); }
});

/* ---------- boot ---------- */
async function boot() {
  try {
    const data = await api('/api/games');
    Object.assign(state, { games: data.games, hidden: data.hidden || [], stats: data.stats || {} });
  } catch (err) {
    $('grid').replaceChildren(el('p', 'empty', `Couldn't load games (${err.message}). Close this window and open it again.`));
    return;
  }
  render();
  renderHidden();
  defaultHero();
  $('heroPlay').addEventListener('click', () => {
    const g = state.featured;
    if (g) launch(g, document.querySelector(`.card[data-id="${CSS.escape(g.id)}"]`));
  });
  $('grid').addEventListener('mouseleave', () => { if (document.activeElement === document.body) defaultHero(); });
  $('search').addEventListener('input', (e) => { state.query = e.target.value; render(); });
  document.querySelectorAll('.seg button').forEach((b) => b.addEventListener('click', () => {
    state.sort = b.dataset.sort;
    document.querySelectorAll('.seg button').forEach((x) => x.classList.toggle('on', x === b));
    render();
  }));
  $('openFolder').addEventListener('click', () => api('/api/open-folder', 'POST').catch(() => toast('Could not open the folder', true)));
  setInterval(() => api('/api/ping', 'POST').catch(() => {}), 10000);
  api('/api/ping', 'POST').catch(() => {});
}

boot();
