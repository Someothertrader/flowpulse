import { esc, fmtPct, getTfField, sparkSvg } from '../ui.js';

export function renderThemesView(data, state) {
  const tf = state.themesTf || '1D';
  const sortDir = state.themesSort || 'desc';
  const chgField = getTfField(tf, 'chg');

  const sourceList = [...(data.thematics || [])].sort((a, b) => {
    const diff = Number(b[chgField] ?? 0) - Number(a[chgField] ?? 0);
    return sortDir === 'asc' ? -diff : diff;
  });

  const shown = sourceList.slice(0, state.showAllThemesTab ? sourceList.length : 12);

  const cards = shown
    .map((t, idx) => {
      const peers = (t.leaders || []).slice(0, 5);
      const greenCount = peers.filter((p) => (p.chg_1d || 0) >= 0).length;
      const greenPct = peers.length ? Math.round((greenCount / peers.length) * 100) : 0;
      const headlineVal = Number(t[chgField] ?? 0);

      const peersHtml = peers
        .map(
          (p) => `
            <button class="holding-chip ${p.is_best ? 'best' : ''}" data-open-chart="${esc(p.symbol)}" title="${esc(p.symbol)} · rVol ${p.rvol ?? '—'}x · Avg $Vol ${p.dollar_vol_m ? '$' + p.dollar_vol_m + 'M' : '—'}">
              <span class="h-sym">${p.is_best ? '<span class="best-dot"></span>' : ''}${esc(p.symbol)}</span>
              <span class="num ${p.chg_1d >= 0 ? 'pos' : 'neg'}">${fmtPct(p.chg_1d)}</span>
              <span class="h-meta">rV ${p.rvol ?? '—'}x</span>
            </button>
          `
        )
        .join('');

      return `
        <div class="hot-card">
          <div class="hot-head" style="cursor:pointer" data-open-chart="${esc(t.symbol)}">
            <div>
              <div class="inline-row" style="justify-content:flex-start;gap:8px;margin-bottom:6px">
                <span class="hot-rank">${String(idx + 1).padStart(2, '0')} · ${esc(t.symbol)}</span>
                <span class="src-badge">Heat ${t.heat_score}</span>
              </div>
              <div class="hot-title">${esc(t.theme_label || t.name)}</div>
            </div>
            <div style="text-align:right;display:flex;align-items:center;gap:12px">
              ${sparkSvg(t.spark, headlineVal >= 0)}
              <div>
                <div class="num ${headlineVal >= 0 ? 'pos' : 'neg'}" style="font-size:19px;font-weight:700">${fmtPct(headlineVal)}</div>
                <div class="section-sub num">1W ${fmtPct(t.chg_1w)} · 1M ${fmtPct(t.chg_1m)}</div>
              </div>
            </div>
          </div>

          <div class="hot-thesis">${esc(t.thesis || '')}</div>

          <div class="dual-bar" style="height:3px">
            <div class="fill-pos" style="width:${greenPct}%"></div>
          </div>
          <div class="breadth-foot" style="margin-top:-4px">
            <span>Verified Top Holdings · ${greenCount}/${peers.length} Green</span>
            <span class="num">YTD ${fmtPct(t.chg_ytd)}</span>
          </div>

          <div class="holdings-chips">${peersHtml || '<span class="section-sub">Import peer tickers to track leaders</span>'}</div>
        </div>
      `;
    })
    .join('');

  return `
    <div class="card" style="padding:14px 18px">
      <div class="inline-row" style="gap:10px">
        <div class="seg-group">
          ${['1D', '1W', '1M', 'YTD']
            .map((t) => `<button class="pill-tab ${tf === t ? 'active' : ''}" data-themes-tf="${t}">${t === '1D' ? 'Daily' : t === '1W' ? 'Weekly' : t === '1M' ? 'Monthly' : 'YTD'}</button>`)
            .join('')}
        </div>
        <div class="inline-row" style="gap:8px">
          <div class="seg-group">
            <button class="pill-tab ${sortDir === 'desc' ? 'active' : ''}" data-themes-sort="desc">Gainers ↓</button>
            <button class="pill-tab ${sortDir === 'asc' ? 'active' : ''}" data-themes-sort="asc">Losers ↑</button>
          </div>
          <a class="btn-subtle" href="/api/export/watchlist?scope=hottest&target=tradingview">Export Top</a>
        </div>
      </div>
      <div class="section-sub" style="margin-top:10px">
        Each theme highlights its <strong>Top 5 most liquid single-stock holdings</strong> — green dot marks the best-acting liquid leader today.
      </div>
    </div>
    <div class="hot-grid">${cards}</div>
    <div style="text-align:center">
      <button class="btn-subtle" data-toggle-themes-all="1">
        ${state.showAllThemesTab ? 'Show Top 12' : `Show All Themes (${sourceList.length})`}
      </button>
    </div>
  `;
}
