import { esc, fmtPct, fmtPrice } from './ui.js';
import { initSnow } from './snow.js';
import { renderPulseView } from './views/pulse.js';
import { renderFlowsView } from './views/flows.js';
import { renderThemesView } from './views/themes.js';
import { renderRegimeView } from './views/regime.js';
import { renderFtdView } from './views/ftd.js';
import { renderCatalystsView } from './views/catalysts.js';
import { renderOptionsView } from './views/options.js';

const NAV_ITEMS = [
  {
    id: 'pulse',
    label: 'Pulse',
    title: 'Market Pulse',
    subtitle: 'Daily breadth, EMA participation, and theme rotation.',
    icon: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h4l3-7 4 14 3-7h4"/></svg>`,
  },
  {
    id: 'flows',
    label: 'Flows',
    title: 'ETF Flows (% Change)',
    subtitle: 'Daily, weekly, monthly, and YTD % performance with top 5 liquid holdings.',
    icon: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h10M4 12h16M4 17h7"/></svg>`,
  },
  {
    id: 'themes',
    label: 'Themes',
    title: 'Hottest Themes',
    subtitle: 'Leading and lagging themes with top 5 most liquid single-stock holdings.',
    icon: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l2.6 5.3L20 9.1l-4 3.9.9 5.5L12 16l-4.9 2.5.9-5.5-4-3.9 5.4-.8z"/></svg>`,
  },
  {
    id: 'options',
    label: 'Options',
    title: 'Unusual Options Flow',
    subtitle: 'Large premium sweeps & high Vol/OI prints (15m delayed OPRA via Alpaca).',
    icon: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2L3 14h7l-1 8 10-12h-7l1-8z"/></svg>`,
  },
  {
    id: 'catalysts',
    label: 'Catalysts',
    title: 'Catalysts for the Week Ahead',
    subtitle: 'Daily macro releases (CPI, PCE, GDP), buyback windows, and key earnings.',
    icon: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/></svg>`,
  },
  {
    id: 'regime',
    label: 'Regime',
    title: 'Macro Regime',
    subtitle: 'Policy stance, 1–10 inflation heat, and Polymarket / Kalshi Fed odds.',
    icon: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/></svg>`,
  },
  {
    id: 'ftd',
    label: 'FTD',
    title: 'IXIC Follow-Through Day',
    subtitle: "O'Neil checklist tracking Nasdaq Composite regime shifts and distribution days.",
    icon: `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3 8-8"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>`,
  },
];

const state = {
  tab: 'pulse',
  data: null,
  pulseThemeTf: '1D',
  pulseSort: 'desc',
  showAllPulseThemes: false,
  flowsTf: '1D',
  flowsGroup: 'both',
  flowsSort: 'desc',
  themesTf: '1D',
  themesSort: 'desc',
  showAllThemesTab: false,
  catFilter: 'all',
  showAddCatalyst: false,
  optScope: 'all',
  optFilter: 'all',
  optSort: 'default',
  optSearch: '',
  syncTab: 'tickers',
  moversFilter: 'all',
  moversSort: 'default', // 'default' | 'chg_1d_desc/asc' | 'adr_pct_desc/asc' | 'rvol_desc/asc' | 'rsi_14_desc/asc'
};

function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => {
    el.hidden = true;
  }, 3200);
}

function renderNav() {
  const isFtdGreen = Boolean(state.data?.ftd?.primary?.is_green);
  document.getElementById('topNav').innerHTML = NAV_ITEMS.map(
    (n) => `
      <button class="nav-item ${state.tab === n.id ? 'active' : ''}" data-tab="${n.id}">
        <span>${n.label}</span>
        ${n.id === 'ftd' && isFtdGreen ? '<span class="nav-dot" title="FTD Confirmed"></span>' : ''}
      </button>
    `
  ).join('');

  document.getElementById('mobileDock').innerHTML = NAV_ITEMS.map(
    (n) => `
      <button class="dock-btn ${state.tab === n.id ? 'active' : ''}" data-tab="${n.id}">
        ${n.icon}
        <span>${n.label}</span>
      </button>
    `
  ).join('');

  const cur = NAV_ITEMS.find((x) => x.id === state.tab) || NAV_ITEMS[0];
  document.getElementById('pageTitle').textContent = cur.title;
  document.getElementById('pageSubtitle').textContent = cur.subtitle;
}

function updateModeBadges() {
  const isLive = state.data?.data_mode?.mode === 'live';
  const chip = document.getElementById('headerModeChip');
  chip.classList.toggle('live', isLive);
  chip.textContent = isLive ? 'Live' : 'Demo';
  updateAutoChip();
}

function updateAutoChip() {
  const btn = document.getElementById('autoRefreshBtn');
  if (!btn) return;
  const ar = state.data?.auto_refresh || {};
  btn.classList.toggle('on', Boolean(ar.enabled));
  if (!ar.enabled) {
    btn.textContent = `Auto ${ar.interval_min || 15}m: Off`;
    return;
  }
  const rem = ar.next_refresh_at ? Math.max(0, Math.round(ar.next_refresh_at - Date.now() / 1000)) : 0;
  const mm = String(Math.floor(rem / 60)).padStart(2, '0');
  const ss = String(rem % 60).padStart(2, '0');
  btn.textContent = `Auto 15m · ${mm}:${ss}`;
}

function renderView() {
  if (!state.data) return;
  renderNav();
  updateModeBadges();
  const c = document.getElementById('viewContainer');
  if (state.tab === 'pulse') c.innerHTML = renderPulseView(state.data, state);
  else if (state.tab === 'flows') c.innerHTML = renderFlowsView(state.data, state);
  else if (state.tab === 'themes') c.innerHTML = renderThemesView(state.data, state);
  else if (state.tab === 'options') c.innerHTML = renderOptionsView(state.data, state);
  else if (state.tab === 'catalysts') c.innerHTML = renderCatalystsView(state.data, state);
  else if (state.tab === 'regime') c.innerHTML = renderRegimeView(state.data, state);
  else if (state.tab === 'ftd') c.innerHTML = renderFtdView(state.data, state);
  bindViewEvents();
}

function findTicker(sym) {
  const up = sym.toUpperCase();
  const pools = [
    state.data?.indices || [],
    state.data?.breadth_etfs || [],
    state.data?.macro || [],
    state.data?.commodities || [],
    state.data?.sectors || [],
    state.data?.thematics || [],
    state.data?.movers || [],
  ];
  for (const p of pools) {
    const hit = p.find((x) => x.symbol.toUpperCase() === up);
    if (hit) return hit;
  }
  return { symbol: up, tv: state.data?.tv_map?.[up] || up, name: up };
}

function openChartDrawer(sym) {
  const item = findTicker(sym);
  document.getElementById('drawerSymbol').textContent = `${item.symbol} — ${item.name || ''}`;
  document.getElementById('drawerSubtitle').textContent = `Price $${fmtPrice(item.price)} (${fmtPct(item.chg_1d)}) · 50 EMA ${item.above_50 ? 'Above' : 'Below'} · 200 EMA ${item.above_200 ? 'Above' : 'Below'}`;

  const hud = [
    ['ADR%', item.adr_pct != null ? `${item.adr_pct}%` : '—'],
    ['%Chg', fmtPct(item.chg_1d)],
    ['Range', item.range_val != null ? fmtPrice(item.range_val) : '—'],
    ['ATR', item.atr_14 != null ? fmtPrice(item.atr_14) : '—'],
    ['rVol', item.rvol != null ? `${item.rvol}x` : '—'],
    ['RSI', item.rsi_14 != null ? item.rsi_14 : '—'],
    ['RSI200', item.rsi_200 != null ? item.rsi_200 : '—'],
    [item.sector || 'Sector', item.sector_chg_1d != null ? fmtPct(item.sector_chg_1d) : '—'],
  ];
  document.getElementById('drawerHud').innerHTML = hud
    .map(([k, v]) => `<div class="hud-cell"><div class="k">${esc(k)}</div><div class="v">${esc(v)}</div></div>`)
    .join('');

  const tvSym = item.tv || state.data?.tv_map?.[item.symbol] || item.symbol;
  const wrap = document.getElementById('tvEmbedWrap');

  // Show live EMA legend bar right above the chart
  const emaLegend = `
    <div class="ema-legend-bar">
      <span><i style="background:#A855F7"></i>8 EMA <strong class="num">${fmtPrice(item.ema8)}</strong></span>
      <span><i style="background:#38BDF8"></i>21 EMA <strong class="num">${fmtPrice(item.ema21)}</strong></span>
      <span><i style="background:#EAB308"></i>50 EMA <strong class="num">${fmtPrice(item.ema50)}</strong></span>
      <span><i style="background:#FFFFFF"></i>200 EMA <strong class="num">${fmtPrice(item.ema200)}</strong></span>
      <span class="ema-candle-key"><em class="ck-up"></em>Up &nbsp;<em class="ck-dn"></em>Down</span>
    </div>
  `;

  wrap.innerHTML = `${emaLegend}<iframe style="width:100%;height:calc(100% - 34px);min-height:460px;border:0;background:#000" src="/chart.html?symbol=${encodeURIComponent(tvSym)}&raw=${encodeURIComponent(item.symbol)}"></iframe>`;
  document.getElementById('chartDrawer').hidden = false;
}

function openMoversDrawer(mode = 'movers') {
  const titleEl = document.getElementById('moversDrawerTitle');
  const bodyEl = document.getElementById('moversDrawerBody');
  if (mode === 'alerts') {
    titleEl.textContent = 'Live TradingView Alerts';
    const alerts = state.data?.alerts || [];
    bodyEl.innerHTML = alerts.length
      ? `<table class="data-table"><thead><tr><th>Symbol</th><th>Signal</th><th>TF</th><th>Price</th><th>Message</th></tr></thead><tbody>${alerts
          .map(
            (a) => `<tr data-open-chart="${esc(a.symbol)}"><td><strong>${esc(a.symbol)}</strong></td><td>${esc(a.signal || a.action)}</td><td>${esc(a.timeframe || '')}</td><td>${fmtPrice(a.price)}</td><td class="muted">${esc(a.message || '')}</td></tr>`
          )
          .join('')}</tbody></table>`
      : `<div class="card"><div class="section-sub">No webhook alerts received yet. Open <strong>Sync → TV Webhook</strong> to connect TradingView alerts.</div></div>`;
    document.getElementById('moversDrawer').hidden = false;
    bodyEl.querySelectorAll('[data-open-chart]').forEach((el) => el.addEventListener('click', () => openChartDrawer(el.dataset.openChart)));
    return;
  }

  titleEl.textContent = 'Daily Movers & DailyStats';
  let rows = [...(state.data?.movers || [])];
  if (state.moversFilter === 'above200') rows = rows.filter((x) => x.above_200);
  if (state.moversFilter === 'above50') rows = rows.filter((x) => x.above_50);
  if (state.moversFilter === 'rvol') rows = rows.filter((x) => (x.rvol || 0) >= 1.2);

  const ms = state.moversSort || 'default';
  if (ms !== 'default') {
    const isAsc = ms.endsWith('_asc');
    const col = ms.replace(/_(asc|desc)$/, '');
    rows.sort((a, b) => {
      const diff = Number(b[col] ?? -9999) - Number(a[col] ?? -9999);
      return isAsc ? -diff : diff;
    });
  }
  const ind = (col) => (ms === `${col}_desc` ? '↓' : ms === `${col}_asc` ? '↑' : '↕');
  const act = (col) => (ms.startsWith(`${col}_`) ? 'active' : '');

  bodyEl.innerHTML = `
    <div class="modal-tabs" style="margin-bottom:12px">
      ${[
        ['all', 'All Movers'],
        ['above200', '> 200 EMA'],
        ['above50', '> 50 EMA'],
        ['rvol', 'High rVol (≥1.2x)'],
      ]
        .map(([k, lbl]) => `<button class="pill-tab ${state.moversFilter === k ? 'active' : ''}" data-mfilter="${k}">${lbl}</button>`)
        .join('')}
      <button class="pill-tab ${ms === 'default' ? 'active' : ''}" data-msort-reset="1" style="margin-left:auto">Default</button>
    </div>
    <div style="overflow-x:auto">
      <table class="data-table">
        <thead>
          <tr>
            <th>Ticker</th>
            <th>Theme</th>
            <th>Price</th>
            <th class="th-sort ${act('chg_1d')}" data-mcycle="chg_1d" title="Tap: Descending → Ascending → Default">1D% <span class="sort-ind">${ind('chg_1d')}</span></th>
            <th class="th-sort ${act('adr_pct')}" data-mcycle="adr_pct" title="Tap: Descending → Ascending → Default">ADR% <span class="sort-ind">${ind('adr_pct')}</span></th>
            <th class="th-sort ${act('rvol')}" data-mcycle="rvol" title="Tap: Descending → Ascending → Default">rVol <span class="sort-ind">${ind('rvol')}</span></th>
            <th class="th-sort ${act('rsi_14')}" data-mcycle="rsi_14" title="Tap: Descending → Ascending → Default">RSI <span class="sort-ind">${ind('rsi_14')}</span></th>
            <th>EMAs</th>
          </tr>
        </thead>
        <tbody>
          ${rows
            .slice(0, 50)
            .map(
              (m) => `
                <tr data-open-chart="${esc(m.symbol)}">
                  <td><strong>${esc(m.symbol)}</strong></td>
                  <td class="muted">${esc(m.theme || '—')}</td>
                  <td>$${fmtPrice(m.price)}</td>
                  <td class="${m.chg_1d >= 0 ? 'pos' : 'neg'}">${fmtPct(m.chg_1d)}</td>
                  <td>${m.adr_pct ?? '—'}%</td>
                  <td>${m.rvol ?? '—'}x</td>
                  <td>${m.rsi_14 ?? '—'}</td>
                  <td><span class="ema-mini ${m.above_200 ? 'ok' : 'bad'}">${m.above_50 && m.above_200 ? '>50/200' : m.above_200 ? '>200' : '<200'}</span></td>
                </tr>
              `
            )
            .join('')}
        </tbody>
      </table>
    </div>
  `;
  bodyEl.querySelectorAll('[data-mfilter]').forEach((b) =>
    b.addEventListener('click', () => {
      state.moversFilter = b.dataset.mfilter;
      openMoversDrawer('movers');
    })
  );
  bodyEl.querySelectorAll('[data-mcycle]').forEach((th) =>
    th.addEventListener('click', () => {
      const col = th.dataset.mcycle;
      const cur = state.moversSort || 'default';
      if (cur === `${col}_desc`) state.moversSort = `${col}_asc`;
      else if (cur === `${col}_asc`) state.moversSort = 'default';
      else state.moversSort = `${col}_desc`;
      openMoversDrawer('movers');
    })
  );
  const resetBtn = bodyEl.querySelector('[data-msort-reset]');
  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      state.moversSort = 'default';
      openMoversDrawer('movers');
    });
  }
  bodyEl.querySelectorAll('[data-open-chart]').forEach((el) => el.addEventListener('click', () => openChartDrawer(el.dataset.openChart)));
  document.getElementById('moversDrawer').hidden = false;
}

async function openSyncModal(tab = 'tickers') {
  state.syncTab = tab;
  document.querySelectorAll('[data-sync-tab]').forEach((b) => b.classList.toggle('active', b.dataset.syncTab === tab));
  const body = document.getElementById('syncModalBody');
  const res = await fetch('/api/integrations');
  const info = await res.json();

  if (tab === 'tickers') {
    body.innerHTML = `
      <div class="section-sub" style="margin-bottom:10px">
        In TradingView: right-click any Watchlist → <strong>Export list</strong>, then paste below (supports <code>###SECTION</code> headers &amp; <code>EXCHANGE:SYMBOL</code>). Also accepts Deepvue CSV/TSV exports.
      </div>
      <div class="field" style="margin-bottom:10px">
        <label>Import As</label>
        <select class="input" id="importCategory">
          <option value="thematic">Thematic ETFs / Theme Rotation</option>
          <option value="stock">Stock / Leader Universe</option>
        </select>
      </div>
      <textarea class="textarea" id="importText" placeholder="###CYBERSECURITY&#10;NASDAQ:BUG, NASDAQ:CIBR, NASDAQ:CRWD, NASDAQ:PANW, NASDAQ:OKTA"></textarea>
      <div class="inline-row" style="margin-top:12px">
        <span class="section-sub">Saved custom tickers: <strong>${info.custom_tickers?.length || 0}</strong></span>
        <button class="btn-primary sm" id="runImportBtn">Import Tickers</button>
      </div>
    `;
    document.getElementById('runImportBtn').addEventListener('click', async () => {
      const text = document.getElementById('importText').value;
      const category = document.getElementById('importCategory').value;
      const r = await fetch('/api/import', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, category }),
      });
      const out = await r.json();
      state.data = out.dashboard;
      renderView();
      toast(`Imported ${out.imported} tickers (${out.format}). Click Refresh to pull live bars.`);
      document.getElementById('syncModal').hidden = true;
    });
  } else if (tab === 'breadth') {
    const bo = info.breadth_override || {};
    body.innerHTML = `
      <div class="section-sub" style="margin-bottom:10px">
        Optional: override the computed universe with full exchange-wide breadth counts (e.g., from Deepvue or TradingView).
      </div>
      <form id="breadthForm">
        <div class="form-grid">
          <div class="field"><label>New Highs</label><input class="input num" name="nh" type="number" value="${bo.nh ?? ''}" placeholder="125" /></div>
          <div class="field"><label>New Lows</label><input class="input num" name="nl" type="number" value="${bo.nl ?? ''}" placeholder="187" /></div>
          <div class="field"><label>Advance</label><input class="input num" name="adv" type="number" value="${bo.adv ?? ''}" placeholder="3535" /></div>
          <div class="field"><label>Decline</label><input class="input num" name="dec" type="number" value="${bo.dec ?? ''}" placeholder="2111" /></div>
          <div class="field"><label>Up from Open</label><input class="input num" name="up_open" type="number" value="${bo.up_open ?? ''}" placeholder="3799" /></div>
          <div class="field"><label>Down from Open</label><input class="input num" name="down_open" type="number" value="${bo.down_open ?? ''}" placeholder="1847" /></div>
          <div class="field"><label>Up on Vol</label><input class="input num" name="up_vol" type="number" value="${bo.up_vol ?? ''}" placeholder="511" /></div>
          <div class="field"><label>Down on Vol</label><input class="input num" name="down_vol" type="number" value="${bo.down_vol ?? ''}" placeholder="134" /></div>
          <div class="field"><label>Up 4%</label><input class="input num" name="up_4" type="number" value="${bo.up_4 ?? ''}" placeholder="849" /></div>
          <div class="field"><label>Down 4%</label><input class="input num" name="down_4" type="number" value="${bo.down_4 ?? ''}" placeholder="516" /></div>
          <div class="field"><label>Above 50 EMA %</label><input class="input num" name="above_50_pct" type="number" step="0.1" value="${bo.above_50_pct ?? ''}" placeholder="54.2" /></div>
          <div class="field"><label>Above 200 EMA %</label><input class="input num" name="above_200_pct" type="number" step="0.1" value="${bo.above_200_pct ?? ''}" placeholder="61.0" /></div>
        </div>
        <div class="inline-row" style="margin-top:14px">
          <button type="button" class="btn-subtle" id="clearBreadthBtn">Use Computed Universe</button>
          <button type="submit" class="btn-primary sm">Save Override</button>
        </div>
      </form>
    `;
    document.getElementById('clearBreadthBtn').addEventListener('click', async () => {
      const r = await fetch('/api/breadth', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ enabled: false }) });
      state.data = (await r.json()).dashboard;
      renderView();
      toast('Switched back to computed universe breadth.');
      document.getElementById('syncModal').hidden = true;
    });
    document.getElementById('breadthForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const payload = { enabled: true };
      for (const [k, v] of fd.entries()) {
        if (v !== '') payload[k] = Number(v);
      }
      const r = await fetch('/api/breadth', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
      state.data = (await r.json()).dashboard;
      renderView();
      toast('Saved breadth override.');
      document.getElementById('syncModal').hidden = true;
    });
  } else if (tab === 'keys') {
    const dot = (ok) => `<span class="src-badge ${ok ? 'imported' : ''}">${ok ? 'Connected' : 'Not Set'}</span>`;
    body.innerHTML = `
      <div class="section-sub" style="margin-bottom:12px">
        API keys live strictly in a private local file on your Mac (never exposed to the browser):
      </div>
      <div class="code-box" style="margin-bottom:12px">/Users/feloarce/.gemini/antigravity/scratch/flowpulse/.env</div>
      <div class="ratio-ledger">
        <div class="ratio-item" style="grid-template-columns:1fr auto">
          <div><div class="ratio-name">Alpaca Market Data &amp; 15m OPRA Options</div><div class="ratio-sub">ALPACA_API_KEY + ALPACA_SECRET_KEY (free Paper account)</div></div>
          ${dot(info.alpaca_configured)}
        </div>
        <div class="ratio-item" style="grid-template-columns:1fr auto">
          <div><div class="ratio-name">FRED Inflation (CPI / Core CPI / PCE / Core PCE)</div><div class="ratio-sub">Auto-pulls from public FRED CSV even with no key (FRED_API_KEY optional)</div></div>
          <span class="src-badge imported">Auto Ready</span>
        </div>
        <div class="ratio-item" style="grid-template-columns:1fr auto">
          <div><div class="ratio-name">Polymarket &amp; Kalshi Fed Odds</div><div class="ratio-sub">Public no-auth endpoints</div></div>
          <span class="src-badge imported">No Key Needed</span>
        </div>
        <div class="ratio-item" style="grid-template-columns:1fr auto">
          <div><div class="ratio-name">Finnhub Earnings Calendar (Optional)</div><div class="ratio-sub">FINNHUB_API_KEY</div></div>
          ${dot(info.finnhub_configured)}
        </div>
      </div>
    `;
  } else {
    body.innerHTML = `
      <div class="section-sub" style="margin-bottom:10px">
        Point any TradingView Alert's <strong>Webhook URL</strong> here (via <code>ngrok http 8090</code> or cloud host) to stream alerts live:
      </div>
      <div class="code-box">${esc(info.webhook_endpoint)}</div>
      <div class="section-sub" style="margin:12px 0 6px">Alert Message JSON Template:</div>
      <div class="code-box">{
  "symbol": "{{ticker}}",
  "action": "breakout",
  "signal": "Box Breakout",
  "price": "{{close}}",
  "timeframe": "{{interval}}",
  "message": "Closed above box ceiling on volume"
}</div>
    `;
  }

  document.getElementById('syncModal').hidden = false;
}

function goToTab(tabId) {
  state.tab = tabId;
  renderView();
  window.scrollTo({ top: 0, behavior: 'auto' });
}

function bindViewEvents() {
  document.querySelectorAll('[data-open-chart]').forEach((el) =>
    el.addEventListener('click', (e) => {
      e.stopPropagation();
      openChartDrawer(el.dataset.openChart);
    })
  );
  document.querySelectorAll('[data-breadth-info]').forEach((el) =>
    el.addEventListener('click', () => {
      const id = el.dataset.breadthInfo;
      state.openBreadthInfo = state.openBreadthInfo === id ? null : id;
      renderView();
    })
  );

  document.querySelectorAll('[data-pulse-tf]').forEach((el) =>
    el.addEventListener('click', () => {
      state.pulseThemeTf = el.dataset.pulseTf;
      renderView();
    })
  );
  document.querySelectorAll('[data-pulse-sort]').forEach((el) =>
    el.addEventListener('click', () => {
      state.pulseSort = el.dataset.pulseSort;
      renderView();
    })
  );
  document.querySelectorAll('[data-toggle-all-themes]').forEach((el) =>
    el.addEventListener('click', () => {
      state.showAllPulseThemes = !state.showAllPulseThemes;
      renderView();
    })
  );
  document.querySelectorAll('[data-flows-tf]').forEach((el) =>
    el.addEventListener('click', () => {
      state.flowsTf = el.dataset.flowsTf;
      renderView();
    })
  );
  document.querySelectorAll('[data-flows-group]').forEach((el) =>
    el.addEventListener('click', () => {
      state.flowsGroup = el.dataset.flowsGroup;
      renderView();
    })
  );
  document.querySelectorAll('[data-flows-sort]').forEach((el) =>
    el.addEventListener('click', () => {
      state.flowsSort = el.dataset.flowsSort;
      renderView();
    })
  );
  document.querySelectorAll('[data-themes-tf]').forEach((el) =>
    el.addEventListener('click', () => {
      state.themesTf = el.dataset.themesTf;
      renderView();
    })
  );
  document.querySelectorAll('[data-themes-sort]').forEach((el) =>
    el.addEventListener('click', () => {
      state.themesSort = el.dataset.themesSort;
      renderView();
    })
  );
  document.querySelectorAll('[data-toggle-themes-all]').forEach((el) =>
    el.addEventListener('click', () => {
      state.showAllThemesTab = !state.showAllThemesTab;
      renderView();
    })
  );
  document.querySelectorAll('[data-cat-filter]').forEach((el) =>
    el.addEventListener('click', () => {
      state.catFilter = el.dataset.catFilter;
      renderView();
    })
  );
  document.querySelectorAll('[data-del-cat]').forEach((el) =>
    el.addEventListener('click', async () => {
      const r = await fetch(`/api/catalysts/delete/${el.dataset.delCat}`, { method: 'POST', body: '{}' });
      state.data = (await r.json()).dashboard;
      renderView();
      toast('Removed event.');
    })
  );
  const toggleAddCatBtn = document.getElementById('toggleAddCatBtn');
  if (toggleAddCatBtn) {
    toggleAddCatBtn.addEventListener('click', () => {
      state.showAddCatalyst = !state.showAddCatalyst;
      renderView();
    });
  }
  const cancelCatBtn = document.getElementById('cancelCatBtn');
  if (cancelCatBtn) {
    cancelCatBtn.addEventListener('click', () => {
      state.showAddCatalyst = false;
      renderView();
    });
  }
  const addCatForm = document.getElementById('addCatalystForm');
  if (addCatForm) {
    addCatForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const body = {};
      for (const [k, v] of fd.entries()) body[k] = v;
      const r = await fetch('/api/catalysts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      state.data = (await r.json()).dashboard;
      state.showAddCatalyst = false;
      renderView();
      toast('Added catalyst to the week ahead.');
    });
  }

  document.querySelectorAll('[data-opt-view]').forEach((el) =>
    el.addEventListener('click', () => {
      state.optView = el.dataset.optView;
      renderView();
    })
  );
  document.querySelectorAll('[data-opt-dte]').forEach((el) =>
    el.addEventListener('click', () => {
      state.optDte = el.dataset.optDte;
      renderView();
    })
  );
  document.querySelectorAll('[data-opt-chart-sym]').forEach((el) =>
    el.addEventListener('click', () => {
      state.optChartSym = el.dataset.optChartSym;
      renderView();
    })
  );
  document.querySelectorAll('[data-opt-scope]').forEach((el) =>
    el.addEventListener('click', () => {
      state.optScope = el.dataset.optScope;
      state.optSearch = '';
      renderView();
    })
  );
  document.querySelectorAll('[data-opt-pick]').forEach((el) =>
    el.addEventListener('click', () => {
      const sym = el.dataset.optPick;
      state.optChartSym = sym;
      state.optScope = 'etfs';
      state.optSearch = state.optSearch === sym ? '' : sym;
      renderView();
    })
  );
  document.querySelectorAll('[data-opt-pick-any]').forEach((el) =>
    el.addEventListener('click', () => {
      const sym = el.dataset.optPickAny;
      state.optView = 'hot';
      state.optScope = 'all';
      state.optSearch = sym;
      renderView();
    })
  );
  document.querySelectorAll('[data-opt-filter]').forEach((el) =>
    el.addEventListener('click', () => {
      state.optFilter = el.dataset.optFilter;
      renderView();
    })
  );
  document.querySelectorAll('[data-opt-sort]').forEach((el) =>
    el.addEventListener('click', () => {
      state.optSort = el.dataset.optSort;
      renderView();
    })
  );
  document.querySelectorAll('[data-opt-cycle]').forEach((el) =>
    el.addEventListener('click', () => {
      const col = el.dataset.optCycle; // 'date' or 'prem'
      const cur = state.optSort || 'default';
      if (cur === `${col}_desc`) state.optSort = `${col}_asc`;
      else if (cur === `${col}_asc`) state.optSort = 'default';
      else state.optSort = `${col}_desc`;
      renderView();
    })
  );
  const optSearch = document.getElementById('optSearchInput');
  if (optSearch) {
    optSearch.addEventListener('input', (e) => {
      state.optSearch = e.target.value;
      const pos = e.target.selectionStart;
      renderView();
      const next = document.getElementById('optSearchInput');
      if (next) {
        next.focus();
        next.setSelectionRange(pos, pos);
      }
    });
  }
  document.querySelectorAll('[data-copy-occ]').forEach((el) =>
    el.addEventListener('click', async (e) => {
      e.stopPropagation();
      const occ = el.dataset.copyOcc;
      try {
        await navigator.clipboard.writeText(occ);
        toast(`Copied ${occ} — paste in Thinkorswim/Webull/Barchart to verify.`);
      } catch {
        toast(`Contract: ${occ}`);
      }
    })
  );
  document.querySelectorAll('[data-stop-prop]').forEach((el) =>
    el.addEventListener('click', (e) => e.stopPropagation())
  );

  const keysBtn = document.getElementById('openKeysFromOptBtn');
  if (keysBtn) keysBtn.addEventListener('click', () => openSyncModal('keys'));

  document.querySelectorAll('[data-nav-jump]').forEach((el) =>
    el.addEventListener('click', () => goToTab(el.dataset.navJump))
  );

  const infForm = document.getElementById('inflationForm');
  if (infForm) {
    infForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const body = {};
      for (const [k, v] of fd.entries()) body[k] = v;
      const r = await fetch('/api/inflation', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      state.data = (await r.json()).dashboard;
      renderView();
      toast('Updated Inflation Heat rating.');
    });
  }
}

async function init() {
  const snow = initSnow(document.getElementById('snowCanvas'));
  const snowBtn = document.getElementById('toggleSnowBtn');
  snowBtn.classList.toggle('active', snow.isEnabled());
  snowBtn.addEventListener('click', () => {
    const on = snow.toggle();
    snowBtn.classList.toggle('active', on);
  });

  ['topNav', 'mobileDock'].forEach((id) => {
    document.getElementById(id).addEventListener('click', (e) => {
      const btn = e.target.closest('[data-tab]');
      if (!btn) return;
      goToTab(btn.dataset.tab);
    });
  });

  document.querySelectorAll('[data-close]').forEach((b) =>
    b.addEventListener('click', () => {
      document.getElementById(b.dataset.close).hidden = true;
    })
  );
  document.querySelectorAll('.modal-backdrop, .drawer-backdrop').forEach((bg) =>
    bg.addEventListener('click', (e) => {
      if (e.target === bg) bg.hidden = true;
    })
  );
  document.querySelectorAll('[data-sync-tab]').forEach((b) =>
    b.addEventListener('click', () => openSyncModal(b.dataset.syncTab))
  );

  document.getElementById('openSyncBtn').addEventListener('click', () => openSyncModal('tickers'));
  document.getElementById('openMoversBtn').addEventListener('click', () => openMoversDrawer('movers'));
  document.getElementById('openAlertsBtn').addEventListener('click', () => {
    document.getElementById('alertDot').hidden = true;
    openMoversDrawer('alerts');
  });

  document.getElementById('autoRefreshBtn').addEventListener('click', async () => {
    const cur = Boolean(state.data?.auto_refresh?.enabled);
    const r = await fetch('/api/auto-refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enabled: !cur, interval_min: 15 }),
    });
    state.data = (await r.json()).dashboard;
    updateAutoChip();
    toast(!cur ? 'Auto-refresh enabled (every 15 minutes).' : 'Auto-refresh paused.');
  });

  document.getElementById('refreshBtn').addEventListener('click', async () => {
    const btn = document.getElementById('refreshBtn');
    btn.classList.add('loading');
    btn.querySelector('span').textContent = 'Syncing…';
    try {
      const r = await fetch('/api/refresh', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
      const out = await r.json();
      state.data = out.dashboard;
      renderView();
      const info = out.refresh || {};
      toast(`Synced ${info.fetched}/${info.total} · Kalshi:${info.kalshi_live ? 'Live' : 'Demo'} · Cats:${info.catalysts_live || 0}`);
    } catch {
      toast('Refresh failed — staying on cached snapshot.');
    } finally {
      btn.classList.remove('loading');
      btn.querySelector('span').textContent = 'Refresh';
    }
  });

  const resp = await fetch('/api/dashboard');
  state.data = await resp.json();
  renderView();
  setInterval(updateAutoChip, 1000);

  try {
    const es = new EventSource('/api/events');
    es.addEventListener('alert', (e) => {
      const alert = JSON.parse(e.data);
      state.data.alerts = [alert, ...(state.data.alerts || [])];
      document.getElementById('alertDot').hidden = false;
      toast(`TV Alert: ${alert.symbol} · ${alert.signal || alert.action}`);
    });
    es.addEventListener('refresh', async () => {
      const fresh = await fetch('/api/dashboard');
      state.data = await fresh.json();
      renderView();
      toast('FlowPulse auto-synced fresh data.');
    });
  } catch {
    // ignore SSE errors
  }
}

init();
