import { esc, fmtPct, fmtPrice, getTfField, ratioRow, ringSvg, sparkSvg } from '../ui.js';

export function renderPulseView(data, state) {
  // 1. Major ETFs Ribbon — strictly SPY, QQQ, IWM, EWY
  const order = ['SPY', 'QQQ', 'IWM', 'EWY'];
  const tapeHtml = order
    .map((sym) => (data.indices || []).find((x) => x.symbol === sym))
    .filter(Boolean)
    .map((x) => {
      const pos = x.chg_1d >= 0;
      const emaTxt = x.above_200 ? (x.above_50 ? '>50/200' : '>200') : '<200';
      return `
        <div class="tape-cell" data-open-chart="${esc(x.symbol)}">
          <div class="tape-top">
            <span class="tape-sym">${esc(x.short)}</span>
            <span class="ema-mini ${x.above_200 ? 'ok' : 'bad'}">${emaTxt}</span>
          </div>
          <div class="tape-mid">
            <div>
              <div class="tape-price num">$${fmtPrice(x.price)}</div>
              <div class="tape-chg num ${pos ? 'pos' : 'neg'}">${fmtPct(x.chg_1d)}</div>
            </div>
            ${sparkSvg(x.spark, pos)}
          </div>
        </div>
      `;
    })
    .join('');

  // 2. Daily 2-Minute Pulse Summary
  const ftd = data.ftd?.primary || {};
  const reg = data.regime || {};
  const b = data.breadth || {};
  const samples = b.samples || {};
  const emaSampleHtml = (key) => {
    const sm = samples[key];
    if (!sm) return '';
    const mk = (lbl, list, isPos) => {
      const chips = (list || []).length
        ? list
            .map(
              (s) =>
                `<button class="holding-chip" style="padding:2px 7px;font-size:10.5px" data-open-chart="${esc(s.symbol)}" title="Open ${esc(s.symbol)} chart">
                  <span class="h-sym">${esc(s.symbol)}</span>
                  <span class="num ${isPos ? 'pos' : 'neg'}">${s.val >= 0 ? '+' : ''}${Number(s.val).toFixed(1)}%</span>
                </button>`
            )
            .join('')
        : '<span class="section-sub" style="font-size:10.5px">None</span>';
      return `<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:6px"><span style="font-size:10px;font-weight:600;color:var(--text-dim);min-width:86px">${esc(lbl)}</span><div style="display:flex;gap:5px;flex-wrap:wrap">${chips}</div></div>`;
    };
    return `<div style="margin-top:6px;padding-top:6px;border-top:1px solid var(--border)">${mk(sm.pos_lbl, sm.pos, true)}${mk(sm.neg_lbl, sm.neg, false)}</div>`;
  };
  const topTheme = (data.hottest_themes || [])[0];
  const topThemeName = topTheme ? `${topTheme.theme_label || topTheme.name} (${fmtPct(topTheme.chg_1d)})` : '—';

  const breadthSrc =
    b.source === 'imported'
      ? '<span class="src-badge imported">Imported</span>'
      : `<span class="src-badge">${esc(b.universe_label ? `${b.universe_label} · ${b.universe_size || 0}` : `${b.universe_size || 0} Stocks`)}</span>`;

  const tf = state.pulseThemeTf || '1D';
  const sortDir = state.pulseSort || 'desc';
  const chgField = getTfField(tf, 'chg');
  const sortedThemes = [...(data.thematics || [])].sort((a, z) => {
    const diff = Number(z[chgField] ?? 0) - Number(a[chgField] ?? 0);
    return sortDir === 'asc' ? -diff : diff;
  });
  const limit = state.showAllPulseThemes ? sortedThemes.length : 10;
  const shown = sortedThemes.slice(0, limit);

  const leaderRows = shown
    .map((t, i) => {
      const val = Number(t[chgField] ?? 0);
      const isPos = val >= 0;
      const idx = String(i + 1).padStart(2, '0');
      return `
        <div class="leader-row" data-open-chart="${esc(t.symbol)}">
          <span class="leader-idx">${idx}</span>
          <div style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
            <span class="leader-name">${esc(t.name)}</span>
            <span class="leader-sym">${esc(t.symbol)}</span>
          </div>
          ${sparkSvg(t.spark, isPos)}
          <span class="leader-chg ${isPos ? 'pos' : 'neg'}">${fmtPct(val)}</span>
        </div>
      `;
    })
    .join('');

  return `
    <div style="display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin-bottom:2px;padding:0 2px;flex-wrap:wrap">
      <div>
        <div style="font-family:var(--font-display);font-size:18px;font-weight:700;letter-spacing:-0.02em;color:var(--text)">Market Pulse</div>
        <div style="font-size:12px;color:var(--text-dim);margin-top:2px">Daily breadth &middot; EMA check &middot; Market overview</div>
      </div>
      <div class="verdict-links">
        <button class="btn-subtle" data-nav-jump="ftd">FTD Checklist</button>
        <button class="btn-subtle" data-nav-jump="regime">Macro Regime</button>
      </div>
    </div>

    <div class="tape-ribbon" style="grid-template-columns: repeat(4, minmax(0, 1fr))">${tapeHtml}</div>

    <div class="verdict-strip">
      <div class="verdict-text">
        <span class="verdict-dot ${ftd.is_green ? 'ok' : ''}"></span>
        <strong>${esc(ftd.status_label || 'Monitoring')}</strong> on IXIC (Day ${ftd.day_count ?? '—'}) ·
        <strong>${b.above_50_pct}%</strong> above 50 EMA ·
        <strong>${esc(reg.stance || 'Neutral')}</strong> (Heat ${reg.inflation?.score ?? '—'}/10) ·
        Leading: <strong>${esc(topThemeName)}</strong>
      </div>
    </div>

    <div class="pulse-grid">
      <div class="card">
        <div class="section-header" style="margin-bottom:14px">
          <div>
            <div class="section-title">Daily Breadth &amp; EMA Check</div>
            <div class="section-sub">Clean price-based participation across the S&amp;P 500</div>
          </div>
          ${breadthSrc}
        </div>

        <div style="font-size:10.5px;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;color:var(--text-dim);margin-bottom:8px">EMA Check <span style="text-transform:none;letter-spacing:0;opacity:0.75">· tap any metric to explain</span></div>
        <div class="rings-row">
          <div class="ring-card clickable ${state.openBreadthInfo === 'ema50' ? 'open' : ''}" data-breadth-info="ema50" title="Tap for explanation">
            ${ringSvg(b.above_50_pct)}
            <div class="ring-meta">
              <div class="lbl">Above 50 EMA <span class="info-dot">i</span></div>
              <div class="val num">${b.above_50_pct}%</div>
              <div class="sub num">${b.above_50_count ?? '—'} of ${b.universe_size ?? '—'}</div>
            </div>
          </div>
          <div class="ring-card clickable ${state.openBreadthInfo === 'ema200' ? 'open' : ''}" data-breadth-info="ema200" title="Tap for explanation">
            ${ringSvg(b.above_200_pct)}
            <div class="ring-meta">
              <div class="lbl">Above 200 EMA <span class="info-dot">i</span></div>
              <div class="val num">${b.above_200_pct}%</div>
              <div class="sub num">${b.above_200_count ?? '—'} of ${b.universe_size ?? '—'}</div>
            </div>
          </div>
        </div>
        ${state.openBreadthInfo === 'ema50' ? `<div class="breadth-explain" style="margin-top:8px"><div><strong>Above 50 EMA (Intermediate Trend):</strong> Percentage of all 503 S&amp;P 500 stocks closing above their 50-day EMA. Under 30% = washed out / early bounce zone; 40–60% = choppy or rotating; 60%+ = healthy swing uptrend.</div>${emaSampleHtml('ema50')}</div>` : ''}
        ${state.openBreadthInfo === 'ema200' ? `<div class="breadth-explain" style="margin-top:8px"><div><strong>Above 200 EMA (Long-Term Regime):</strong> Percentage of S&amp;P 500 stocks above their 200-day EMA. Above 60% signals a durable bull market; dropping under 45% warns of broad structural weakness beneath the indexes.</div>${emaSampleHtml('ema200')}</div>` : ''}

        <div style="font-size:10.5px;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;color:var(--text-dim);margin:14px 0 6px">Daily Breadth</div>
        <div class="ratio-ledger">
          ${ratioRow({
            id: 'adv',
            label: 'Advance vs Decline',
            left: b.adv,
            right: b.dec,
            pct: b.adv_pct,
            leftLbl: 'Adv',
            rightLbl: 'Dec',
            sample: samples.adv,
            expanded: state.openBreadthInfo === 'adv',
            info: 'Counts how many of the 503 S&P 500 stocks closed green vs red today (pure price, 100% accurate). 65%+ = broad buying day; 35% or lower = broad selling. Watch if indexes rise while Adv/Dec lags — that flags narrow mega-cap leadership.',
          })}
          ${ratioRow({
            id: 'open',
            label: 'From Open',
            left: b.up_open,
            right: b.down_open,
            pct: b.up_open_pct,
            leftLbl: 'Up',
            rightLbl: 'Dn',
            sample: samples.open,
            expanded: state.openBreadthInfo === 'open',
            info: 'Compares each stock’s closing price to its OWN opening price today (ignores overnight gaps). High % means buyers stepped in intraday; low % means gaps got sold into the close.',
          })}
          ${ratioRow({
            id: 'vol',
            label: 'On Volume',
            left: b.up_vol,
            right: b.down_vol,
            pct: b.up_vol_pct,
            leftLbl: 'Up',
            rightLbl: 'Dn',
            sample: samples.vol,
            expanded: state.openBreadthInfo === 'vol',
            info: 'Stocks closing green vs red on above-average relative volume (rVol ≥ 1.05x). Shows where real conviction and institutional activity happened today. Note: uses free Alpaca IEX volume, so treat as a directional pulse rather than full consolidated exchange volume.',
          })}
          ${ratioRow({
            id: 'm4',
            label: '4% Movers',
            left: b.up_4,
            right: b.down_4,
            pct: b.up_4_pct,
            leftLbl: '+4%',
            rightLbl: '-4%',
            sample: samples.m4,
            expanded: state.openBreadthInfo === 'm4',
            info: 'Tracks explosive thrust — S&P 500 stocks gaining ≥ +4% vs falling ≤ -4% today (Stockbee-style breadth thrust). Sustained clusters of +4% movers often appear at the start of strong swing rallies.',
          })}
          ${ratioRow({
            id: 'nhnl',
            label: '52W Highs vs Lows (S&P)',
            left: b.nh,
            right: b.nl,
            pct: b.nh_pct,
            leftLbl: 'High',
            rightLbl: 'Low',
            sample: samples.nhnl,
            expanded: state.openBreadthInfo === 'nhnl',
            info: 'Strict 52-week breakout count: stocks whose intraday high broke above their prior 251 sessions’ high vs broke below their prior 251 sessions’ low. Scoped to 503 S&P 500 large-caps only — Deepvue scans ~6,000+ US stocks including small-caps, so raw counts will naturally differ.',
          })}
        </div>

        ${
          (data.breadth_etfs || []).length
            ? `<div style="font-size:10.5px;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;color:var(--text-dim);margin:14px 0 8px">Market Overview · Equal Weight</div>
               <div class="ema-breadth-grid">
                ${(data.breadth_etfs || [])
                  .map(
                    (be) => `
                      <div class="ema-breadth-box" style="cursor:pointer" data-open-chart="${esc(be.symbol)}">
                        <div class="inline-row">
                          <span class="lbl">${esc(be.symbol)} · ${esc(be.name)}</span>
                          <span class="num ${be.chg_1d >= 0 ? 'pos' : 'neg'}" style="font-size:12px;font-weight:700">${fmtPct(be.chg_1d)}</span>
                        </div>
                        <div class="section-sub num" style="margin-top:4px">$${fmtPrice(be.price)} · 1W ${fmtPct(be.chg_1w)} · 1M ${fmtPct(be.chg_1m)}</div>
                      </div>
                    `
                  )
                  .join('')}
              </div>`
            : ''
        }
      </div>

      <div class="card">
        <div class="section-header" style="gap:8px">
          <div>
            <div class="section-title">Theme Rotation</div>
            <div class="section-sub">Ranked thematic ETFs with 22d trendline (SMH only for semis)</div>
          </div>
          <div class="inline-row" style="gap:6px">
            <div class="seg-group">
              <button class="pill-tab ${sortDir === 'desc' ? 'active' : ''}" data-pulse-sort="desc">Gainers ↓</button>
              <button class="pill-tab ${sortDir === 'asc' ? 'active' : ''}" data-pulse-sort="asc">Losers ↑</button>
            </div>
            <div class="seg-group">
              ${['1D', '1W', '1M', 'YTD']
                .map((t) => `<button class="pill-tab ${tf === t ? 'active' : ''}" data-pulse-tf="${t}">${t}</button>`)
                .join('')}
            </div>
          </div>
        </div>
        <div class="leader-list">${leaderRows}</div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-top:12px">
          <button class="btn-subtle" data-toggle-all-themes="1">
            ${state.showAllPulseThemes ? 'Show Top 10' : `Show All (${sortedThemes.length})`}
          </button>
          <button class="btn-subtle" data-nav-jump="flows">Open Full Flows →</button>
        </div>
      </div>
    </div>
  `;
}
