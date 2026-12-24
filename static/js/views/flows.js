import { esc, fmtPct, fmtPrice, getTfField, sparkSvg } from '../ui.js';

function buildHoldingsStrip(leaders) {
  if (!leaders || !leaders.length) return '';
  const top5 = leaders.slice(0, 5);
  return `
    <div class="holdings-strip">
      <span class="holdings-lbl">Top Holdings</span>
      <div class="holdings-chips">
        ${top5
          .map(
            (p) => `
              <button class="holding-chip ${p.is_best ? 'best' : ''}" data-open-chart="${esc(p.symbol)}" title="${esc(p.symbol)} · rVol ${p.rvol ?? '—'}x · Avg $Vol ${p.dollar_vol_m ? '$' + p.dollar_vol_m + 'M' : '—'}">
                <span class="h-sym">${p.is_best ? '<span class="best-dot"></span>' : ''}${esc(p.symbol)}</span>
                <span class="num ${p.chg_1d >= 0 ? 'pos' : 'neg'}">${fmtPct(p.chg_1d)}</span>
              </button>
            `
          )
          .join('')}
      </div>
    </div>
  `;
}

function buildFlowList(items, tf, sortDir, showHoldings = false) {
  const chgField = getTfField(tf, 'chg');
  const sorted = [...items].sort((a, b) => {
    const diff = Number(b[chgField] ?? 0) - Number(a[chgField] ?? 0);
    return sortDir === 'asc' ? -diff : diff;
  });
  const maxAbs = Math.max(0.5, ...sorted.map((x) => Math.abs(Number(x[chgField] ?? 0))));

  return sorted
    .map((x) => {
      const chgVal = Number(x[chgField] ?? 0);
      const chg1d = Number(x.chg_1d ?? 0);
      const widthPct = Math.min(48, (Math.abs(chgVal) / maxAbs) * 48);
      const isPos = chgVal >= 0;
      const hasHoldings = showHoldings && x.leaders && x.leaders.length > 0;
      return `
        <div class="flow-item-wrap">
          <div class="flow-row" data-open-chart="${esc(x.symbol)}">
            <div class="flow-sym-col">
              <div class="flow-sym">
                <span>${esc(x.symbol)}</span>
                ${x.is_custom ? '<span class="src-badge imported">TV</span>' : ''}
              </div>
              <div class="flow-name">${esc(x.name)}</div>
            </div>
            <div class="hide-md">${sparkSvg(x.spark, isPos)}</div>
            <div class="num muted" style="font-size:12.5px">$${fmtPrice(x.price)}</div>
            <div class="diverging-wrap">
              <div class="diverging-mid"></div>
              <div class="diverging-bar ${isPos ? 'pos-b' : 'neg-b'}" style="width:${widthPct}%"></div>
            </div>
            <div class="num ${isPos ? 'pos' : 'neg'}" style="text-align:right;font-weight:700;font-size:13px">
              ${fmtPct(chgVal)}
            </div>
            <div class="num hide-md muted" style="text-align:right;font-size:11.5px">
              ${tf === '1D' ? `rVol ${x.rvol ?? '—'}x` : `1D <span class="${chg1d >= 0 ? 'pos' : 'neg'}">${fmtPct(chg1d)}</span>`}
            </div>
          </div>
          ${hasHoldings ? buildHoldingsStrip(x.leaders) : ''}
        </div>
      `;
    })
    .join('');
}

export function renderFlowsView(data, state) {
  const tf = state.flowsTf || '1D';
  const group = state.flowsGroup || 'both';
  const sortDir = state.flowsSort || 'desc';
  const tfLabel = tf === '1D' ? 'Daily' : tf === '1W' ? 'Weekly' : tf === '1M' ? 'Monthly' : 'YTD';

  const tfButtons = ['1D', '1W', '1M', 'YTD']
    .map((t) => `<button class="pill-tab ${tf === t ? 'active' : ''}" data-flows-tf="${t}">${t === '1D' ? 'Daily' : t === '1W' ? 'Weekly' : t === '1M' ? 'Monthly' : 'YTD'}</button>`)
    .join('');

  const groupButtons = [
    ['both', 'All'],
    ['thematics', 'Thematic ETFs'],
    ['sectors', 'Sector ETFs'],
  ]
    .map(([k, lbl]) => `<button class="pill-tab ${group === k ? 'active' : ''}" data-flows-group="${k}">${lbl}</button>`)
    .join('');

  const sortButtons = [
    ['desc', 'Gainers ↓'],
    ['asc', 'Losers ↑'],
  ]
    .map(([k, lbl]) => `<button class="pill-tab ${sortDir === k ? 'active' : ''}" data-flows-sort="${k}">${lbl}</button>`)
    .join('');

  const thematicCard =
    group === 'both' || group === 'thematics'
      ? `
        <div class="card">
          <div class="section-header">
            <div>
              <div class="section-title">Thematic ETFs · ${tfLabel} % Change</div>
              <div class="section-sub">Centered at 0.00% · showing the Top 5 most liquid &amp; best-acting single stocks under each theme</div>
            </div>
            <a class="btn-subtle" href="/api/export/watchlist?scope=thematics&target=tradingview">Export TV List</a>
          </div>
          <div class="flow-list">${buildFlowList(data.thematics || [], tf, sortDir, true)}</div>
        </div>
      `
      : '';

  const sectorCard =
    group === 'both' || group === 'sectors'
      ? `
        <div class="card">
          <div class="section-header">
            <div>
              <div class="section-title">Sector ETFs · ${tfLabel} % Change</div>
              <div class="section-sub">All 11 SPDR S&amp;P 500 sectors ranked by ${tfLabel.toLowerCase()} % performance</div>
            </div>
            <a class="btn-subtle" href="/api/export/watchlist?scope=sectors&target=tradingview">Export TV List</a>
          </div>
          <div class="flow-list">${buildFlowList(data.sectors || [], tf, sortDir, false)}</div>
        </div>
      `
      : '';

  return `
    <div class="card" style="padding:14px 18px">
      <div class="inline-row" style="gap:10px">
        <div class="seg-group">${tfButtons}</div>
        <div class="inline-row" style="gap:8px">
          <div class="seg-group">${sortButtons}</div>
          <div class="seg-group">${groupButtons}</div>
        </div>
      </div>
    </div>
    ${thematicCard}
    ${sectorCard}
  `;
}
