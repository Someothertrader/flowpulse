// Shared formatting & minimal original UI components (B&W + selective signal color)

export function fmtPrice(v) {
  if (v == null || Number.isNaN(Number(v))) return '—';
  const n = Number(v);
  if (Math.abs(n) >= 1000) return n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return n.toFixed(2);
}

export function fmtPct(v, showSign = true) {
  if (v == null || Number.isNaN(Number(v))) return '—';
  const n = Number(v);
  const sign = showSign && n > 0 ? '+' : '';
  return `${sign}${n.toFixed(2)}%`;
}

export function fmtFlow(v) {
  if (v == null || Number.isNaN(Number(v))) return '—';
  const n = Number(v);
  const sign = n > 0 ? '+' : n < 0 ? '-' : '';
  const abs = Math.abs(n);
  if (abs >= 1000) return `${sign}$${(abs / 1000).toFixed(2)}B`;
  return `${sign}$${abs.toFixed(0)}M`;
}

export function esc(str) {
  return String(str ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

export function sparkSvg(values, isPos = true) {
  if (!values || values.length < 2) return '';
  const w = 62;
  const h = 24;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = Math.max(0.0001, max - min);
  const pts = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * w;
      const y = h - 2 - ((v - min) / span) * (h - 4);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
  const stroke = isPos ? '#4fd1c5' : '#d46a70';
  return `<svg class="spark-svg" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><polyline fill="none" stroke="${stroke}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" points="${pts}"/></svg>`;
}

export function ringSvg(pct) {
  const p = Math.max(0, Math.min(100, Number(pct || 0)));
  const r = 21;
  const circ = 2 * Math.PI * r;
  const dash = (p / 100) * circ;
  const color = p >= 50 ? '#4fd1c5' : '#d46a70';
  return `
    <svg class="ring-svg" viewBox="0 0 54 54">
      <circle cx="27" cy="27" r="${r}" fill="none" stroke="rgba(255,255,255,0.1)" stroke-width="4" />
      <circle cx="27" cy="27" r="${r}" fill="none" stroke="${color}" stroke-width="4" stroke-linecap="round" stroke-dasharray="${dash.toFixed(1)} ${circ.toFixed(1)}" />
    </svg>
  `;
}

function renderSampleChips(sample) {
  if (!sample) return '';
  const row = (lbl, list, isPos) => {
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
      : `<span class="section-sub" style="font-size:10.5px">None</span>`;
    return `
      <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:6px">
        <span style="font-size:10px;font-weight:600;color:var(--text-dim);min-width:86px">${esc(lbl)}</span>
        <div style="display:flex;gap:5px;flex-wrap:wrap">${chips}</div>
      </div>
    `;
  };
  return `<div style="margin-top:6px;padding-top:6px;border-top:1px solid var(--border)">${row(sample.pos_lbl, sample.pos, true)}${row(sample.neg_lbl, sample.neg, false)}</div>`;
}

export function ratioRow({ id, label, left, right, pct, leftLbl = 'Up', rightLbl = 'Down', info = '', sample = null, expanded = false }) {
  const p = Math.max(0, Math.min(100, Number(pct ?? 50)));
  const cls = p >= 55 ? 'ok' : p <= 45 ? 'bad' : '';
  const txtCls = p >= 55 ? 'pos' : p <= 45 ? 'neg' : '';
  const clickable = Boolean(id && info);
  return `
    <div class="ratio-wrap ${expanded ? 'open' : ''}">
      <div class="ratio-item ${clickable ? 'clickable' : ''}" ${clickable ? `data-breadth-info="${esc(id)}" title="Tap for explanation & top 5 stocks"` : ''}>
        <div>
          <div class="ratio-name">${esc(label)}${clickable ? ' <span class="info-dot">i</span>' : ''}</div>
          <div class="ratio-sub">${Number(left || 0).toLocaleString()} ${esc(leftLbl)} / ${Number(right || 0).toLocaleString()} ${esc(rightLbl)}</div>
        </div>
        <div class="ratio-track">
          <div class="ratio-fill ${cls}" style="width:${p}%"></div>
          <div class="ratio-mid-tick"></div>
        </div>
        <div class="ratio-num ${txtCls}">${p}%</div>
      </div>
      ${clickable && expanded ? `<div class="breadth-explain"><div>${esc(info)}</div>${renderSampleChips(sample)}</div>` : ''}
    </div>
  `;
}

export function getTfField(tf, type = 'chg') {
  const map = {
    '1D': type === 'chg' ? 'chg_1d' : 'flow_1d_m',
    '1W': type === 'chg' ? 'chg_1w' : 'flow_1w_m',
    '1M': type === 'chg' ? 'chg_1m' : 'flow_1m_m',
    'YTD': type === 'chg' ? 'chg_ytd' : 'flow_ytd_m',
  };
  return map[tf] || map['1D'];
}
