import { esc, fmtPct, fmtPrice } from '../ui.js';

export function renderFtdView(data) {
  const f = data.ftd?.primary || {};
  const isGreen = Boolean(f.is_green);
  const badgeCls = isGreen ? 'green-bg' : f.status === 'INVALIDATED' ? 'red-bg' : '';

  const checksHtml = (f.checklist || [])
    .map(
      (c) => `
        <div class="check-item ${c.passed ? 'passed' : ''}">
          <div class="check-icon">${c.passed ? '✓' : '·'}</div>
          <div style="flex:1;min-width:0">
            <div style="font-weight:600;font-size:13px;color:${c.passed ? '#f0fdf4' : 'var(--text)'}">${esc(c.label)}</div>
            <div class="section-sub">${esc(c.detail)}</div>
          </div>
        </div>
      `
    )
    .join('');

  return `
    <div class="ftd-banner ${isGreen ? 'is-green' : ''}">
      <div>
        <div class="inline-row" style="justify-content:flex-start;gap:10px;margin-bottom:6px">
          <span class="ftd-status-badge ${badgeCls}">${isGreen ? '● GREEN' : '● WATCHING'} · ${esc(f.status_label || '—')}</span>
          <span class="src-badge imported">Live · ONEQ (IXIC)</span>
        </div>
        <div class="section-title" style="font-size:21px">Nasdaq Composite (IXIC / ONEQ)</div>
        <div class="section-sub" style="margin-top:4px">
          ONEQ Close <strong style="color:var(--text)">$${fmtPrice(f.price)}</strong> (${fmtPct(f.chg_1d)}) · Day 1: ${esc(f.day1_date || '—')} (Low $${fmtPrice(f.day1_low)}) · Off peak: ${fmtPct(f.drawdown_from_peak_pct)}
        </div>
      </div>
      <div style="text-align:right">
        <div class="section-sub">Rally Attempt</div>
        <div class="kpi-big num ${isGreen ? 'green' : 'amber'}" style="margin-top:2px">Day ${f.day_count ?? '—'}</div>
        <button class="btn-subtle" style="margin-top:6px" data-open-chart="ONEQ">Expand Chart</button>
      </div>
    </div>

    <div class="card">
      <div class="section-header">
        <div>
          <div class="section-title">William O'Neil FTD Checklist</div>
          <div class="section-sub">Live-synced via ONEQ (tracks Nasdaq Composite 1:1 on Alpaca). Turns green when Day 1 holds, Day 4+ is reached, and gain &ge; +1.25% prints on higher volume.</div>
        </div>
      </div>
      <div class="check-list">${checksHtml}</div>
    </div>

    <div class="card" style="padding:0;overflow:hidden">
      <div class="section-header" style="padding:16px 20px;border-bottom:1px solid var(--border)">
        <div>
          <div class="section-title">Live Chart · NASDAQ:ONEQ (IXIC Proxy)</div>
          <div class="section-sub">TradingView restricts raw <code>IXIC</code> in free embeds — <code>ONEQ</code> tracks Nasdaq Composite 1:1 with solid white up / hollow grey down, white/grey volume, extended hours &amp; 8/21/50/200 EMAs</div>
        </div>
      </div>
      <div style="height:500px;width:100%;background:#000">
        <iframe style="width:100%;height:100%;border:0;background:#000" src="/chart.html?symbol=NASDAQ%3AONEQ"></iframe>
      </div>
    </div>
  `;
}
