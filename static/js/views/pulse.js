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

        <div style="font-size:10.5px;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;color:var(--text-dim);margin-bottom:8px">EMA Check</div>
        <div class="rings-row">
          <div class="ring-card">
            ${ringSvg(b.above_50_pct)}
            <div class="ring-meta">
              <div class="lbl">Above 50 EMA</div>
              <div class="val num">${b.above_50_pct}%</div>
              <div class="sub num">${b.above_50_count ?? '—'} of ${b.universe_size ?? '—'}</div>
            </div>
          </div>
          <div class="ring-card">
            ${ringSvg(b.above_200_pct)}
            <div class="ring-meta">
              <div class="lbl">Above 200 EMA</div>
              <div class="val num">${b.above_200_pct}%</div>
              <div class="sub num">${b.above_200_count ?? '—'} of ${b.universe_size ?? '—'}</div>
            </div>
          </div>
        </div>

        <div style="font-size:10.5px;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;color:var(--text-dim);margin:14px 0 6px">Daily Breadth</div>
        <div class="ratio-ledger">
          ${ratioRow({ label: 'Advance vs Decline', left: b.adv, right: b.dec, pct: b.adv_pct, leftLbl: 'Adv', rightLbl: 'Dec' })}
          ${ratioRow({ label: 'From Open', left: b.up_open, right: b.down_open, pct: b.up_open_pct, leftLbl: 'Up', rightLbl: 'Dn' })}
          ${ratioRow({ label: '4% Movers', left: b.up_4, right: b.down_4, pct: b.up_4_pct, leftLbl: '+4%', rightLbl: '-4%' })}
          ${ratioRow({ label: '52W Highs vs Lows (S&P)', left: b.nh, right: b.nl, pct: b.nh_pct, leftLbl: 'High', rightLbl: 'Low' })}
        </div>
        <div class="section-sub" style="margin-top:8px;font-size:10.5px;line-height:1.4">
          Scoped to <strong>503 S&amp;P 500 stocks</strong> (strict 52W breakout highs/lows). Unlike Deepvue's ~6,000-stock all-US feed, small-caps are excluded here — use <strong>Adv/Dec</strong> &amp; <strong>EMA Check</strong> as your primary breadth read.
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
