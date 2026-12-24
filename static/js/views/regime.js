import { esc, fmtPct, fmtPrice } from '../ui.js';

function renderOddsCard(obj, titleFallback) {
  if (!obj) return '';
  const liveTag = obj.live
    ? '<span class="src-badge imported">Live</span>'
    : '<span class="src-badge">Demo</span>';
  const rows = (obj.outcomes || [])
    .map(
      (o) => `
        <div class="odds-row">
          <div class="odds-head">
            <span>${esc(o.label)}</span>
            <span class="num" style="font-weight:600">${Number(o.prob).toFixed(1)}%</span>
          </div>
          <div class="odds-bar"><div class="odds-fill" style="width:${Math.min(100, o.prob)}%"></div></div>
        </div>
      `
    )
    .join('');

  return `
    <div class="card">
      <div class="section-header">
        <div>
          <div class="section-title">${esc(obj.source || titleFallback)}</div>
          <div class="section-sub">${esc(obj.event_title || '')}${obj.end_date ? ` · ${esc(obj.end_date)}` : ''}</div>
        </div>
        ${liveTag}
      </div>
      <div style="margin-top:8px">${rows}</div>
    </div>
  `;
}

export function renderRegimeView(data) {
  const reg = data.regime || {};
  const inf = reg.inflation || { score: 5, label: 'Contained', inputs: {} };
  const inp = inf.inputs || {};
  const odds = reg.rate_odds || {};
  const sum = reg.odds_summary || { hike: 0, hold: 0, cut: 0 };

  const stanceCls = reg.hawk_score >= 60 ? 'neg' : reg.hawk_score <= 40 ? 'green' : '';
  const heatCls = inf.score >= 8 ? 'hot' : inf.score >= 5 ? 'warm' : 'cool';

  const segs = Array.from({ length: 10 }, (_, i) => {
    const on = i < inf.score;
    return `<div class="heat-seg ${on ? `on ${heatCls}` : ''}"></div>`;
  }).join('');

  const macroTiles = (data.macro || [])
    .map(
      (m) => `
        <div class="macro-tile" data-open-chart="${esc(m.symbol)}">
          <div class="section-sub">${esc(m.short)}</div>
          <div class="num" style="font-size:17px;font-weight:700;margin-top:2px">${fmtPrice(m.price)}</div>
          <div class="num ${m.chg_1d >= 0 ? 'pos' : 'neg'}" style="font-size:12px;font-weight:600;margin-top:2px">${fmtPct(m.chg_1d)} <span class="muted">1D</span></div>
          <div class="num muted" style="font-size:11px;margin-top:1px">1M ${fmtPct(m.chg_1m)}</div>
        </div>
      `
    )
    .join('');

  const commodityTiles = (data.commodities || [])
    .map(
      (m) => `
        <div class="macro-tile" data-open-chart="${esc(m.symbol)}">
          <div class="section-sub">${esc(m.short)}</div>
          <div class="num" style="font-size:16px;font-weight:700;margin-top:2px">${fmtPrice(m.price)}</div>
          <div class="num ${m.chg_1d >= 0 ? 'pos' : 'neg'}" style="font-size:12px;font-weight:600;margin-top:2px">${fmtPct(m.chg_1d)} <span class="muted">1D</span></div>
          <div class="num muted" style="font-size:11px;margin-top:1px">1M ${fmtPct(m.chg_1m)}</div>
        </div>
      `
    )
    .join('');

  return `
    <div class="regime-hero">
      <div class="card">
        <div class="section-sub">Policy Regime</div>
        <div class="kpi-big ${stanceCls}">${esc(reg.stance || 'Neutral')}</div>
        <div class="ratio-track" style="margin-top:16px">
          <div class="ratio-fill ${reg.hawk_score >= 60 ? 'bad' : reg.hawk_score <= 40 ? 'ok' : ''}" style="width:${reg.hawk_score || 50}%"></div>
          <div class="ratio-mid-tick"></div>
        </div>
        <div class="breadth-foot" style="margin-top:10px"><span>Dovish</span><span>${reg.hawk_score ?? 50}/100</span><span>Hawkish</span></div>
      </div>

      <div class="card">
        <div class="inline-row">
          <span class="section-sub">Inflation Heat</span>
          <span class="src-badge">${esc(inf.label)}</span>
        </div>
        <div class="kpi-big ${heatCls === 'hot' ? 'neg' : heatCls === 'warm' ? 'amber' : 'pos'}">${inf.score} <span style="font-size:16px;color:var(--text-dim)">/ 10</span></div>
        <div class="heat-meter">${segs}</div>
        <div class="breadth-foot"><span>Cool (1)</span><span>Avg YoY ${inf.avg_yoy}%</span><span>Hot (10)</span></div>
      </div>

      <div class="card">
        <div class="section-sub">Blended Next FOMC Odds (Poly + Kalshi)</div>
        <div class="kpi-big ${(sum.dominant_label === 'Hike') ? 'neg' : (sum.dominant_label === 'Cut') ? 'pos' : ''}" style="font-size:24px;margin-top:8px">${esc(sum.dominant_label || 'Hold')} ${sum.dominant_pct ?? sum.hold}%</div>
        <div class="breadth-foot" style="margin-top:14px">
          <span class="neg">Hike ${sum.hike}%</span>
          <span class="muted">Hold ${sum.hold}%</span>
          <span class="pos">Cut ${sum.cut}%</span>
        </div>
        <div class="section-sub" style="margin-top:10px">VIX/VIX3M ${reg.vix_ratio} (${esc(reg.vix_state)}) · Risk ${reg.risk_score}/100</div>
      </div>
    </div>

    <div class="odds-grid">
      ${renderOddsCard(odds.polymarket, 'Polymarket')}
      ${renderOddsCard(odds.kalshi, 'Kalshi')}
    </div>

    <div class="card">
      <div class="section-header">
        <div>
          <div class="section-title">Inflation Telemetry (Auto-Synced from US BLS)</div>
          <div class="section-sub">${esc(inp.as_of || 'Auto BLS CPI')} — automatically recalculates the 1–10 Heat Score on every refresh</div>
        </div>
        <span class="src-badge imported">${inp.source === 'manual' ? 'Manual' : 'Auto BLS'}</span>
      </div>
      <div class="macro-grid" style="grid-template-columns: repeat(5, minmax(0, 1fr)); margin-top: 14px">
        <div class="macro-tile" style="cursor:default"><div class="section-sub">CPI YoY</div><div class="kpi-big num" style="font-size:20px;margin-top:4px">${esc(inp.cpi_yoy)}%</div></div>
        <div class="macro-tile" style="cursor:default"><div class="section-sub">Core CPI YoY</div><div class="kpi-big num" style="font-size:20px;margin-top:4px">${esc(inp.core_cpi_yoy)}%</div></div>
        <div class="macro-tile" style="cursor:default"><div class="section-sub">CPI MoM</div><div class="kpi-big num" style="font-size:20px;margin-top:4px">${esc(inp.cpi_mom)}%</div></div>
        <div class="macro-tile" style="cursor:default"><div class="section-sub">PCE YoY</div><div class="kpi-big num" style="font-size:20px;margin-top:4px">${esc(inp.pce_yoy)}%</div></div>
        <div class="macro-tile" style="cursor:default"><div class="section-sub">Core PCE YoY</div><div class="kpi-big num" style="font-size:20px;margin-top:4px">${esc(inp.core_pce_yoy)}%</div></div>
      </div>
      <details style="margin-top:12px">
        <summary class="section-sub" style="cursor:pointer;user-select:none">Optional manual override (not required)</summary>
        <form id="inflationForm" style="margin-top:12px">
          <div class="form-grid">
            <div class="field"><label>CPI YoY (%)</label><input class="input num" name="cpi_yoy" type="number" step="0.1" value="${esc(inp.cpi_yoy)}" /></div>
            <div class="field"><label>Core CPI YoY (%)</label><input class="input num" name="core_cpi_yoy" type="number" step="0.1" value="${esc(inp.core_cpi_yoy)}" /></div>
            <div class="field"><label>CPI MoM (%)</label><input class="input num" name="cpi_mom" type="number" step="0.05" value="${esc(inp.cpi_mom)}" /></div>
            <div class="field"><label>PCE YoY (%)</label><input class="input num" name="pce_yoy" type="number" step="0.1" value="${esc(inp.pce_yoy)}" /></div>
            <div class="field"><label>Core PCE YoY (%)</label><input class="input num" name="core_pce_yoy" type="number" step="0.1" value="${esc(inp.core_pce_yoy)}" /></div>
            <div class="field"><label>As Of / Label</label><input class="input" name="as_of" type="text" value="${esc(inp.as_of || '')}" /></div>
          </div>
          <div class="inline-row" style="margin-top:10px;justify-content:flex-end">
            <button type="submit" class="btn-subtle">Apply Override</button>
          </div>
        </form>
      </details>
    </div>

    <div class="card">
      <div class="section-header" style="margin-bottom:12px">
        <div>
          <div class="section-title">Metrics (Macro Signals)</div>
          <div class="section-sub">DXY, HYG vs LQD 1M (${reg.credit_spread_1m >= 0 ? '+' : ''}${reg.credit_spread_1m}%), TLT, US10Y, VIX &amp; VIX3M</div>
        </div>
      </div>
      <div class="macro-grid" style="grid-template-columns: repeat(3, minmax(0, 1fr))">${macroTiles}</div>
    </div>

    ${
      commodityTiles
        ? `<div class="card">
            <div class="section-header" style="margin-bottom:12px">
              <div>
                <div class="section-title">Commodities, Futures &amp; Crypto</div>
                <div class="section-sub">BTC, ETH, ZEC, Gold (GC1!), Silver, USOIL &amp; NAS100</div>
              </div>
            </div>
            <div class="macro-grid" style="grid-template-columns: repeat(4, minmax(0, 1fr))">${commodityTiles}</div>
          </div>`
        : ''
    }
  `;
}
