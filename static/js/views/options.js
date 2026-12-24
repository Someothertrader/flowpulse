import { esc, fmtPrice } from '../ui.js';

function fmtPrem(v) {
  const n = Number(v || 0);
  const abs = Math.abs(n);
  const sign = n < 0 ? '-' : '';
  if (abs >= 1_000_000_000) return `${sign}$${(abs / 1_000_000_000).toFixed(2)}B`;
  if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
  if (abs >= 1_000) return `${sign}$${(abs / 1_000).toFixed(0)}K`;
  return `${sign}$${abs.toFixed(0)}`;
}

function orderBadge(orderType) {
  if (orderType === 'SWEEP') return '<span class="opt-type-pill sweep">SWEEP</span>';
  if (orderType === 'SPLIT') return '<span class="opt-type-pill split">SPLIT</span>';
  return '<span class="opt-type-pill block">BLOCK</span>';
}

function renderNetFlowChart(symbol, history, liveEntry) {
  const pts = Array.isArray(history) ? [...history] : [];
  if (!pts.length && liveEntry) {
    pts.push({
      label_et: 'Now',
      call_prem: liveEntry.call_prem || 0,
      put_prem: liveEntry.put_prem || 0,
      net_prem: (liveEntry.call_prem || 0) - (liveEntry.put_prem || 0),
      vol_cp_ratio: liveEntry.vol_cp_ratio || 1,
    });
  }
  const latest = pts[pts.length - 1] || { call_prem: 0, put_prem: 0, net_prem: 0, vol_cp_ratio: 1 };
  const net = Number(latest.net_prem ?? (latest.call_prem - latest.put_prem));
  const netPos = net >= 0;

  if (pts.length < 2) {
    const cP = Number(latest.call_prem || 0);
    const pP = Number(latest.put_prem || 0);
    const tot = Math.max(1, cP + pP);
    const cW = Math.round((cP / tot) * 100);
    const pW = 100 - cW;
    return `
      <div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;padding:6px 0">
        <div style="min-width:170px">
          <div class="section-sub" style="font-size:10.5px">NET FLOW (${esc(symbol)})</div>
          <div class="num ${netPos ? 'pos' : 'neg'}" style="font-size:22px;font-weight:700;letter-spacing:-0.02em">${netPos ? '+' : ''}${fmtPrem(net)}</div>
          <div class="section-sub num" style="font-size:10.5px">Vol C/P: <strong>${latest.vol_cp_ratio ?? '—'}x</strong></div>
        </div>
        <div style="flex:1;min-width:240px">
          <div style="display:flex;height:14px;border-radius:4px;overflow:hidden;border:1px solid var(--border);background:rgba(255,255,255,0.03)">
            <div style="width:${cW}%;background:var(--green);opacity:0.85"></div>
            <div style="width:${pW}%;background:var(--red);opacity:0.85"></div>
          </div>
          <div class="breadth-foot" style="margin-top:6px;font-size:11px">
            <span class="pos">Calls ${fmtPrem(cP)} (${cW}%)</span>
            <span class="neg">Puts ${fmtPrem(pP)} (${pW}%)</span>
          </div>
          <div class="section-sub" style="font-size:10.5px;margin-top:4px">
            Recording 15-min full-chain snapshots into SQLite — the intraday Net Flow curve draws automatically as new snapshots arrive.
          </div>
        </div>
      </div>
    `;
  }

  const W = 760;
  const H = 128;
  const padX = 12;
  const padY = 14;
  const vals = pts.map((p) => Number(p.net_prem ?? (p.call_prem - p.put_prem)));
  const maxAbs = Math.max(1, ...vals.map((v) => Math.abs(v)));
  const yOf = (v) => padY + ((maxAbs - v) / (2 * maxAbs)) * (H - 2 * padY);
  const xOf = (i) => padX + (i / Math.max(1, pts.length - 1)) * (W - 2 * padX);
  const zeroY = yOf(0);
  const coords = pts.map((_, i) => `${xOf(i).toFixed(1)},${yOf(vals[i]).toFixed(1)}`);
  const linePath = `M ${coords.join(' L ')}`;
  const areaPath = `M ${xOf(0).toFixed(1)},${zeroY.toFixed(1)} L ${coords.join(' L ')} L ${xOf(pts.length - 1).toFixed(1)},${zeroY.toFixed(1)} Z`;
  const stroke = netPos ? '#4fd1c5' : '#d46a70';
  const fill = netPos ? 'rgba(79,209,197,0.14)' : 'rgba(212,106,112,0.14)';
  const cP = Number(latest.call_prem || 0);
  const pP = Number(latest.put_prem || 0);
  const cW = Math.round((cP / Math.max(1, cP + pP)) * 100);

  return `
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;gap:10px;flex-wrap:wrap">
      <div class="inline-row" style="gap:14px">
        <div>
          <span class="section-sub" style="font-size:10.5px">NET (${esc(symbol)}): </span>
          <strong class="num ${netPos ? 'pos' : 'neg'}" style="font-size:15px">${netPos ? '+' : ''}${fmtPrem(net)}</strong>
        </div>
        <span class="num pos" style="font-size:11.5px">C ${fmtPrem(cP)} (${cW}%)</span>
        <span class="num neg" style="font-size:11.5px">P ${fmtPrem(pP)} (${100 - cW}%)</span>
        <span class="section-sub num" style="font-size:11px">Vol C/P <strong>${latest.vol_cp_ratio ?? '—'}x</strong></span>
      </div>
      <span class="section-sub num" style="font-size:10.5px">${pts.length} snapshots · ${esc(pts[0].label_et)} → ${esc(pts[pts.length - 1].label_et)} ET</span>
    </div>
    <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:128px;display:block;overflow:visible">
      <line x1="${padX}" y1="${zeroY.toFixed(1)}" x2="${W - padX}" y2="${zeroY.toFixed(1)}" stroke="rgba(255,255,255,0.16)" stroke-dasharray="3 3" stroke-width="1" />
      <text x="${padX}" y="11" fill="#71717a" font-size="9.5" font-family="Inter, sans-serif">+${fmtPrem(maxAbs)}</text>
      <text x="${padX}" y="${H - 3}" fill="#71717a" font-size="9.5" font-family="Inter, sans-serif">-${fmtPrem(maxAbs)}</text>
      <path d="${areaPath}" fill="${fill}" />
      <path d="${linePath}" fill="none" stroke="${stroke}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" />
      <circle cx="${xOf(pts.length - 1).toFixed(1)}" cy="${yOf(vals[vals.length - 1]).toFixed(1)}" r="3.5" fill="${stroke}" />
    </svg>
  `;
}

export function renderOptionsView(data, state) {
  const opt = data.options_flow || {
    prints: [],
    hot_contracts: [],
    ticker_pulse: [],
    major_summary: [],
    etf_history: {},
    major_etfs: ['SPY', 'QQQ', 'IWM', 'SMH', 'CIBR'],
    source: 'demo',
    summary_mode: 'sampled_prints',
  };
  const viewMode = state.optView || 'tape'; // 'tape' | 'hot' | 'tickers'
  const scope = state.optScope || 'all'; // 'all' | 'etfs' | 'stocks'
  const majorSet = new Set(opt.major_etfs || ['SPY', 'QQQ', 'IWM', 'SMH', 'CIBR']);
  const filter = state.optFilter || 'all'; // 'all' | 'sweeps' | 'otm' | 'calls' | 'puts' | '500k' | 'whale'
  const dteFilter = state.optDte || 'all'; // 'all' | 'weekly' | 'swing' | 'long'
  const sortBy = state.optSort || 'default';
  const search = (state.optSearch || '').trim().toUpperCase();
  const chartSym = state.optChartSym || 'SPY';

  let rows = [...(opt.prints || [])];
  if (scope === 'etfs') rows = rows.filter((r) => majorSet.has(r.symbol));
  if (scope === 'stocks') rows = rows.filter((r) => !majorSet.has(r.symbol));
  if (filter === 'sweeps') rows = rows.filter((r) => r.order_type === 'SWEEP');
  if (filter === 'calls') rows = rows.filter((r) => r.opt_type === 'CALL');
  if (filter === 'puts') rows = rows.filter((r) => r.opt_type === 'PUT');
  if (filter === 'otm') rows = rows.filter((r) => Number(r.otm_pct || 0) >= 0);
  if (filter === '500k') rows = rows.filter((r) => Number(r.premium || 0) >= 500_000);
  if (filter === 'whale') rows = rows.filter((r) => r.is_whale || Number(r.premium || 0) >= 1_000_000);
  if (dteFilter === 'weekly') rows = rows.filter((r) => r.dte !== null && r.dte <= 7);
  if (dteFilter === 'swing') rows = rows.filter((r) => r.dte !== null && r.dte >= 8 && r.dte <= 45);
  if (dteFilter === 'long') rows = rows.filter((r) => r.dte !== null && r.dte >= 46);
  if (search) rows = rows.filter((r) => r.symbol.includes(search));

  if (sortBy === 'date_desc') rows.sort((a, b) => String(b.seen_at || '').localeCompare(String(a.seen_at || '')));
  else if (sortBy === 'date_asc') rows.sort((a, b) => String(a.seen_at || '').localeCompare(String(b.seen_at || '')));
  else if (sortBy === 'prem_desc') rows.sort((a, b) => Number(b.premium || 0) - Number(a.premium || 0));
  else if (sortBy === 'prem_asc') rows.sort((a, b) => Number(a.premium || 0) - Number(b.premium || 0));
  else if (sortBy === 'otm') rows.sort((a, b) => Number(b.otm_pct || 0) - Number(a.otm_pct || 0));
  else rows.sort((a, b) => Number(b.premium || 0) - Number(a.premium || 0));

  const dateArrow = sortBy === 'date_desc' ? '↓' : sortBy === 'date_asc' ? '↑' : '↕';
  const premArrow = sortBy === 'prem_desc' ? '↓' : sortBy === 'prem_asc' ? '↑' : '↕';
  const dateActive = sortBy.startsWith('date_');
  const premActive = sortBy.startsWith('prem_');

  const srcBadge =
    opt.source === 'live'
      ? '<span class="src-badge imported">OPRA Clustered Flow</span>'
      : '<span class="src-badge">Demo Examples</span>';

  const topHot = (opt.hot_contracts || [])[0];
  const topHotLabel = topHot
    ? `${topHot.symbol} $${fmtPrice(topHot.strike).replace('.00', '')}${topHot.opt_type === 'CALL' ? 'C' : 'P'}`
    : opt.top_symbol || '—';

  const liveChartEntry = (opt.major_summary || []).find((m) => m.symbol === chartSym);
  const netChartHtml = renderNetFlowChart(chartSym, (opt.etf_history || {})[chartSym], liveChartEntry);

  // Build Main Table HTML depending on viewMode ('tape' | 'hot' | 'tickers')
  let tableCardHtml = '';
  if (viewMode === 'tape') {
    const tableRows = rows.length
      ? rows
          .map((r) => {
            const isCall = r.opt_type === 'CALL';
            const whale = r.is_whale || r.premium >= 1_000_000;
            const dateParts = String(r.seen_at || '—').split(' ');
            const purchDate = dateParts[0] || '—';
            const purchTime = dateParts.slice(1).join(' ');
            const yahooUrl = `https://finance.yahoo.com/quote/${encodeURIComponent(r.symbol)}/options/`;
            return `
              <tr data-open-chart="${esc(r.symbol)}">
                <td style="padding-left:16px">
                  <div class="inline-row" style="justify-content:flex-start;gap:6px">
                    <strong>${esc(r.symbol)}</strong>
                    ${orderBadge(r.order_type)}
                    ${whale ? '<span class="whale-pill">WHALE</span>' : ''}
                  </div>
                  <div class="section-sub" style="font-size:10.5px">${esc(r.side_note || 'OPRA')}</div>
                </td>
                <td>
                  <div class="num" style="font-weight:600;font-size:12px">${esc(purchDate)}</div>
                  <div class="section-sub num" style="font-size:10.5px">${esc(purchTime)}</div>
                </td>
                <td>
                  <span class="opt-side ${isCall ? 'call' : 'put'}">${isCall ? 'CALL' : 'PUT'}</span>
                  <strong class="num" style="margin-left:6px">$${fmtPrice(r.strike).replace('.00', '')}</strong>
                </td>
                <td class="num muted">
                  <div>${esc(r.expiry)}</div>
                  <div class="section-sub" style="font-size:10px">${r.dte !== null && r.dte !== undefined ? `${r.dte}d` : '—'}</div>
                </td>
                <td class="num"><strong class="${isCall ? 'pos' : 'neg'}">${fmtPrem(r.premium)}</strong></td>
                <td class="num">${Number(r.volume).toLocaleString()} @ $${fmtPrice(r.price)}</td>
                <td class="num muted">${r.otm_pct >= 0 ? `+${r.otm_pct}%` : `${r.otm_pct}%`} OTM</td>
                <td>
                  <div class="inline-row" style="justify-content:flex-start;gap:6px">
                    <button class="btn-subtle" style="padding:3px 8px;font-size:10.5px" data-copy-occ="${esc(r.contract)}" title="Copy OCC contract code ${esc(r.contract)}">Copy OCC</button>
                    <a class="btn-subtle" style="padding:3px 8px;font-size:10.5px" href="${yahooUrl}" target="_blank" rel="noopener" data-stop-prop="1">Verify ↗</a>
                  </div>
                </td>
              </tr>
            `;
          })
          .join('')
      : `<tr><td colspan="8" style="text-align:center;padding:24px;color:var(--text-dim)">No prints match this filter.</td></tr>`;

    tableCardHtml = `
      <table class="data-table">
        <thead>
          <tr>
            <th style="padding-left:16px">Ticker &amp; Type</th>
            <th class="th-sort ${dateActive ? 'active' : ''}" data-opt-cycle="date" title="Tap to cycle: Descending → Ascending → Default">Purchased (ET) <span class="sort-ind">${dateArrow}</span></th>
            <th>Contract</th>
            <th>Expiry / DTE</th>
            <th class="th-sort ${premActive ? 'active' : ''}" data-opt-cycle="prem" title="Tap to cycle: Descending → Ascending → Default">Flow $ <span class="sort-ind">${premArrow}</span></th>
            <th>Size @ VWAP</th>
            <th>Moneyness</th>
            <th>Verify</th>
          </tr>
        </thead>
        <tbody>${tableRows}</tbody>
      </table>
    `;
  } else if (viewMode === 'hot') {
    let hots = [...(opt.hot_contracts || [])];
    if (scope === 'etfs') hots = hots.filter((r) => majorSet.has(r.symbol));
    if (scope === 'stocks') hots = hots.filter((r) => !majorSet.has(r.symbol));
    if (filter === 'calls') hots = hots.filter((r) => r.opt_type === 'CALL');
    if (filter === 'puts') hots = hots.filter((r) => r.opt_type === 'PUT');
    if (filter === 'sweeps') hots = hots.filter((r) => r.sweep_count > 0);
    if (filter === 'otm') hots = hots.filter((r) => Number(r.otm_pct || 0) >= 0);
    if (filter === '500k') hots = hots.filter((r) => Number(r.total_prem || 0) >= 500_000);
    if (filter === 'whale') hots = hots.filter((r) => r.is_whale);
    if (dteFilter === 'weekly') hots = hots.filter((r) => r.dte !== null && r.dte <= 7);
    if (dteFilter === 'swing') hots = hots.filter((r) => r.dte !== null && r.dte >= 8 && r.dte <= 45);
    if (dteFilter === 'long') hots = hots.filter((r) => r.dte !== null && r.dte >= 46);
    if (search) hots = hots.filter((r) => r.symbol.includes(search));

    if (sortBy === 'hits_desc') hots.sort((a, b) => Number(b.hit_count || 0) - Number(a.hit_count || 0) || Number(b.total_prem || 0) - Number(a.total_prem || 0));
    else if (sortBy === 'hits_asc') hots.sort((a, b) => Number(a.hit_count || 0) - Number(b.hit_count || 0) || Number(a.total_prem || 0) - Number(b.total_prem || 0));
    else if (sortBy === 'prem_asc') hots.sort((a, b) => Number(a.total_prem || 0) - Number(b.total_prem || 0));
    else if (sortBy === 'otm') hots.sort((a, b) => Number(b.otm_pct || 0) - Number(a.otm_pct || 0));
    else if (sortBy === 'date_desc') hots.sort((a, b) => String(b.latest_seen || '').localeCompare(String(a.latest_seen || '')));
    else if (sortBy === 'date_asc') hots.sort((a, b) => String(a.latest_seen || '').localeCompare(String(b.latest_seen || '')));
    else hots.sort((a, b) => Number(b.total_prem || 0) - Number(a.total_prem || 0));

    const hitsArrow = sortBy === 'hits_desc' ? '↓' : sortBy === 'hits_asc' ? '↑' : '↕';
    const hitsActive = sortBy.startsWith('hits_');

    const hotRows = hots.length
      ? hots
          .map((h) => {
            const isCall = h.opt_type === 'CALL';
            const yahooUrl = `https://finance.yahoo.com/quote/${encodeURIComponent(h.symbol)}/options/`;
            return `
              <tr data-open-chart="${esc(h.symbol)}">
                <td style="padding-left:16px">
                  <div class="inline-row" style="justify-content:flex-start;gap:6px">
                    <strong>${esc(h.symbol)}</strong>
                    ${h.hit_count >= 2 ? `<span class="opt-type-pill sweep">${h.hit_count}x HIT</span>` : ''}
                    ${h.is_whale ? '<span class="whale-pill">WHALE</span>' : ''}
                  </div>
                  <div class="section-sub num" style="font-size:10.5px">${h.sweep_count ? `${h.sweep_count} sweeps · ` : ''}${esc(h.latest_seen)}</div>
                </td>
                <td>
                  <span class="opt-side ${isCall ? 'call' : 'put'}">${isCall ? 'CALL' : 'PUT'}</span>
                  <strong class="num" style="margin-left:6px">$${fmtPrice(h.strike).replace('.00', '')}</strong>
                </td>
                <td class="num muted">${esc(h.expiry)} <span class="section-sub">(${h.dte ?? '—'}d)</span></td>
                <td class="num"><strong class="${isCall ? 'pos' : 'neg'}">${fmtPrem(h.total_prem)}</strong></td>
                <td class="num">${Number(h.total_vol).toLocaleString()} @ $${fmtPrice(h.avg_price)}</td>
                <td class="num muted">${h.otm_pct >= 0 ? `+${h.otm_pct}%` : `${h.otm_pct}%`} OTM</td>
                <td>
                  <div class="inline-row" style="justify-content:flex-start;gap:6px">
                    <button class="btn-subtle" style="padding:3px 8px;font-size:10.5px" data-copy-occ="${esc(h.contract)}">Copy OCC</button>
                    <a class="btn-subtle" style="padding:3px 8px;font-size:10.5px" href="${yahooUrl}" target="_blank" rel="noopener" data-stop-prop="1">Verify ↗</a>
                  </div>
                </td>
              </tr>
            `;
          })
          .join('')
      : `<tr><td colspan="7" style="text-align:center;padding:24px;color:var(--text-dim)">No hot contracts match this filter.</td></tr>`;

    tableCardHtml = `
      <table class="data-table">
        <thead>
          <tr>
            <th class="th-sort ${hitsActive ? 'active' : ''}" data-opt-cycle="hits" style="padding-left:16px" title="Tap to cycle: Descending → Ascending → Default">Contract Heat <span class="sort-ind">${hitsArrow}</span></th>
            <th>Strike</th>
            <th>Expiry (DTE)</th>
            <th class="th-sort ${premActive ? 'active' : ''}" data-opt-cycle="prem" title="Tap to cycle: Descending → Ascending → Default">Total $ <span class="sort-ind">${premArrow}</span></th>
            <th>Total Vol @ Avg</th>
            <th>Moneyness</th>
            <th>Verify</th>
          </tr>
        </thead>
        <tbody>${hotRows}</tbody>
      </table>
    `;
  } else {
    let tks = [...(opt.ticker_pulse || [])];
    if (scope === 'etfs') tks = tks.filter((r) => majorSet.has(r.symbol));
    if (scope === 'stocks') tks = tks.filter((r) => !majorSet.has(r.symbol));
    if (filter === 'calls') tks = tks.filter((r) => Number(r.call_pct || 0) >= 55);
    if (filter === 'puts') tks = tks.filter((r) => Number(r.call_pct || 0) <= 45);
    if (filter === 'sweeps') tks = tks.filter((r) => Number(r.sweep_count || 0) > 0);
    if (filter === 'whale') tks = tks.filter((r) => Number(r.whale_count || 0) > 0);
    if (search) tks = tks.filter((r) => r.symbol.includes(search));

    const tkRows = tks.length
      ? tks
          .map((t) => {
            const netPos = t.net_prem >= 0;
            return `
              <tr data-opt-pick-any="${esc(t.symbol)}">
                <td style="padding-left:16px">
                  <div class="inline-row" style="justify-content:flex-start;gap:6px">
                    <strong>${esc(t.symbol)}</strong>
                    ${t.sweep_count ? `<span class="opt-type-pill sweep">${t.sweep_count} sweeps</span>` : ''}
                  </div>
                  <div class="section-sub num" style="font-size:10.5px">${t.print_count} prints · ${t.whale_count} whales</div>
                </td>
                <td style="min-width:140px">
                  <div class="dual-bar" style="height:6px">
                    <div class="fill-pos" style="width:${t.call_pct}%"></div>
                  </div>
                  <div class="breadth-foot" style="font-size:10px;margin-top:2px">
                    <span class="pos">${t.call_pct}% C</span>
                    <span class="neg">${100 - t.call_pct}% P</span>
                  </div>
                </td>
                <td class="num pos">${fmtPrem(t.call_prem)}</td>
                <td class="num neg">${fmtPrem(t.put_prem)}</td>
                <td class="num"><strong class="${netPos ? 'pos' : 'neg'}">${netPos ? '+' : ''}${fmtPrem(t.net_prem)}</strong></td>
                <td class="num muted">${esc(t.top_strike || '—')}</td>
              </tr>
            `;
          })
          .join('')
      : `<tr><td colspan="6" style="text-align:center;padding:24px;color:var(--text-dim)">No tickers match this filter.</td></tr>`;

    tableCardHtml = `
      <table class="data-table">
        <thead>
          <tr>
            <th style="padding-left:16px">Ticker</th>
            <th>Call vs Put Lean</th>
            <th>Sampled Calls</th>
            <th>Sampled Puts</th>
            <th>Net Sampled $</th>
            <th>Biggest Strike</th>
          </tr>
        </thead>
        <tbody>${tkRows}</tbody>
      </table>
    `;
  }

  return `
    <div class="tape-ribbon" style="grid-template-columns: repeat(5, minmax(0, 1fr))">
      <div class="tape-cell" style="cursor:default">
        <div class="tape-sym">Sampled Call Blocks</div>
        <div class="tape-price num pos">${fmtPrem(opt.total_call_prem)}</div>
      </div>
      <div class="tape-cell" style="cursor:default">
        <div class="tape-sym">Sampled Put Blocks</div>
        <div class="tape-price num neg">${fmtPrem(opt.total_put_prem)}</div>
      </div>
      <div class="tape-cell" style="cursor:default">
        <div class="tape-sym">Sweeps / Splits</div>
        <div class="tape-price num">${opt.sweep_count ?? 0} <span class="section-sub" style="font-size:13px">/ ${opt.split_count ?? 0}</span></div>
      </div>
      <div class="tape-cell" style="cursor:default">
        <div class="tape-sym">Whales ($1M+)</div>
        <div class="tape-price num amber">${opt.whale_count ?? 0}</div>
      </div>
      <div class="tape-cell" data-open-chart="${esc(topHot ? topHot.symbol : opt.top_symbol)}">
        <div class="tape-sym">Hottest Contract</div>
        <div class="tape-price" style="font-size:16px">${esc(topHotLabel)}</div>
      </div>
    </div>

    <div class="card" style="padding:14px 18px">
      <div class="section-header" style="margin-bottom:12px">
        <div>
          <div class="section-title">Major ETF Call vs Put Flow <span class="src-badge ${opt.summary_mode === 'full_chain' ? 'imported' : ''}" style="margin-left:8px;vertical-align:middle">${opt.summary_mode === 'full_chain' ? 'Full Chain (ATM ±15%, 0–60d)' : 'Sampled Prints'}</span></div>
          <div class="section-sub">Unbiased daily volume across <strong>every</strong> contract — shows both <strong>Dollar $</strong> and <strong>Contract Vol C/P</strong></div>
        </div>
        <div class="seg-group">
          ${(opt.major_etfs || ['SPY', 'QQQ', 'IWM', 'SMH', 'CIBR'])
            .map((s) => `<button class="pill-tab ${chartSym === s ? 'active' : ''}" data-opt-chart-sym="${s}">${s}</button>`)
            .join('')}
        </div>
      </div>
      <div class="tape-ribbon" style="grid-template-columns: repeat(5, minmax(0, 1fr))">
        ${(opt.major_summary || [])
          .map(
            (m) => `
              <div class="tape-cell" data-opt-pick="${esc(m.symbol)}" title="Filter table & chart to ${esc(m.symbol)} — ${Number(m.contracts_scanned || 0).toLocaleString()} contracts scanned">
                <div class="tape-top">
                  <span class="tape-sym">${esc(m.symbol)}</span>
                  <span class="src-badge">${Number(m.contracts_scanned || m.print_count || 0).toLocaleString()} cts</span>
                </div>
                <div class="dual-bar" style="height:5px;margin:4px 0">
                  <div class="fill-pos" style="width:${m.call_pct}%"></div>
                </div>
                <div class="breadth-foot" style="margin-top:0;font-size:10.5px">
                  <span class="pos">C ${fmtPrem(m.call_prem)} (${m.call_pct}%)</span>
                  <span class="neg">P ${fmtPrem(m.put_prem)}</span>
                </div>
                <div class="section-sub num" style="margin-top:3px;font-size:10px">
                  Vol C/P: <strong class="${(m.vol_cp_ratio ?? 1) >= 1 ? 'pos' : 'neg'}">${m.vol_cp_ratio ?? '—'}x</strong> · $ C/P: <strong>${m.cp_ratio ?? '—'}x</strong>
                </div>
              </div>
            `
          )
          .join('')}
      </div>
      <div style="margin-top:12px;padding-top:12px;border-top:1px solid var(--border)">
        ${netChartHtml}
      </div>
    </div>

    <div class="card" style="padding:14px 18px">
      <div class="inline-row" style="gap:10px;flex-wrap:wrap">
        <div class="seg-group">
          ${[
            ['tape', 'Flow Tape'],
            ['hot', 'Hot Contracts'],
            ['tickers', 'Ticker Pulse'],
          ]
            .map(([k, lbl]) => `<button class="pill-tab ${viewMode === k ? 'active' : ''}" data-opt-view="${k}">${lbl}</button>`)
            .join('')}
        </div>
        <div class="seg-group">
          ${[
            ['all', 'All'],
            ['etfs', 'Major ETFs'],
            ['stocks', 'Single Stocks'],
          ]
            .map(([k, lbl]) => `<button class="pill-tab ${scope === k ? 'active' : ''}" data-opt-scope="${k}">${lbl}</button>`)
            .join('')}
        </div>
        <div class="seg-group">
          ${[
            ['all', 'All DTE'],
            ['weekly', '0–7d'],
            ['swing', '8–45d'],
            ['long', '46d+'],
          ]
            .map(([k, lbl]) => `<button class="pill-tab ${dteFilter === k ? 'active' : ''}" data-opt-dte="${k}">${lbl}</button>`)
            .join('')}
        </div>
        ${srcBadge}
      </div>

      <div class="inline-row" style="gap:10px;margin-top:10px;flex-wrap:wrap">
        <div class="seg-group">
          ${[
            ['all', 'All'],
            ['sweeps', 'Sweeps'],
            ['otm', 'OTM'],
            ['calls', 'Calls'],
            ['puts', 'Puts'],
            ['500k', '$500K+'],
            ['whale', '$1M+ Whale'],
          ]
            .map(([k, lbl]) => `<button class="pill-tab ${filter === k ? 'active' : ''}" data-opt-filter="${k}">${lbl}</button>`)
            .join('')}
        </div>
        <div class="inline-row" style="gap:8px">
          <input class="input" id="optSearchInput" placeholder="Filter ticker…" value="${esc(state.optSearch || '')}" style="width:128px;padding:6px 10px;font-size:12px" />
          <div class="seg-group">
            ${[
              ['default', 'Default'],
              ['prem_desc', 'Flow ↓'],
              ['date_desc', 'Newest ↓'],
              ['otm', 'OTM ↓'],
            ]
              .map(([k, lbl]) => `<button class="pill-tab ${sortBy === k ? 'active' : ''}" data-opt-sort="${k}">${lbl}</button>`)
              .join('')}
          </div>
        </div>
      </div>

      <div class="section-sub" style="margin-top:9px;font-size:11px;line-height:1.45">
        <strong>Legend:</strong> <span class="opt-type-pill sweep">SWEEP</span> multi-exchange fill (&le;2s) &middot; <span class="opt-type-pill split">SPLIT</span> same-venue multi-leg (&le;2s) &middot; <span class="opt-type-pill block">BLOCK</span> standalone large print. Delayed OPRA data omits bid/ask side &amp; OI — read <strong>Vol C/P</strong> alongside <strong>$ C/P</strong> above and use <strong>Copy OCC / Verify ↗</strong> to double-check any strike.
      </div>
    </div>

    <div class="card" style="padding:0;overflow:hidden">
      <div style="overflow-x:auto">
        ${tableCardHtml}
      </div>
    </div>
  `;
}
