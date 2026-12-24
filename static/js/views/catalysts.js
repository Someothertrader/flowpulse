import { esc } from '../ui.js';

function impactPill(impact) {
  const imp = (impact || 'medium').toLowerCase();
  const cls = imp === 'high' ? 'imp-high' : imp === 'medium' ? 'imp-med' : 'imp-low';
  return `<span class="imp-pill ${cls}">${esc(imp.toUpperCase())}</span>`;
}

function kindTag(kind) {
  const k = (kind || 'event').toLowerCase();
  const map = { macro: 'Macro', earnings: 'Earnings', buyback: 'Buyback (Corp / Fed)', event: 'Event' };
  return `<span class="src-badge">${map[k] || 'Event'}</span>`;
}

export function renderCatalystsView(data, state) {
  const cat = data.catalysts || { days: [], source: 'demo' };
  const filter = state.catFilter || 'all';
  const showAdd = Boolean(state.showAddCatalyst);
  const srcBadge =
    cat.source === 'live'
      ? '<span class="src-badge imported">Live Calendar</span>'
      : '<span class="src-badge imported">Verified</span>';

  const dayColumns = (cat.days || [])
    .map((day) => {
      const items = (day.items || []).filter((it) => filter === 'all' || it.kind === filter);
      const rowsHtml = items.length
        ? items
            .map(
              (it) => `
                <div class="cat-item ${it.impact === 'high' ? 'high' : ''} ${(it.detail || '').includes('INFLATION') || /cpi|pce|ppi|inflation/i.test(it.title || '') ? 'inflation' : ''}">
                  <div class="cat-item-top">
                    <div class="inline-row" style="justify-content:flex-start;gap:6px">
                      ${impactPill(it.impact)}
                      ${(it.detail || '').includes('INFLATION') || /cpi|pce|ppi|inflation/i.test(it.title || '') ? '<span class="imp-pill imp-high" style="background:rgba(212,106,112,0.18);color:#f0b0b4">INFLATION</span>' : ''}
                      ${kindTag(it.kind)}
                    </div>
                    <span class="cat-time num">${esc(it.time_et || 'TBD')}</span>
                  </div>
                  <div class="cat-title ${it.symbol ? 'clickable' : ''}" ${it.symbol ? `data-open-chart="${esc(it.symbol)}"` : ''}>
                    ${esc(it.title)}
                  </div>
                  ${it.detail ? `<div class="section-sub" style="margin-top:3px">${esc(it.detail)}</div>` : ''}
                  ${
                    it.source === 'custom'
                      ? `<button class="cat-del" data-del-cat="${it.id}" title="Remove">Remove</button>`
                      : ''
                  }
                </div>
              `
            )
            .join('')
        : `<div class="cat-empty">No ${filter === 'all' ? '' : filter + ' '}events logged</div>`;

      return `
        <div class="cat-day-col">
          <div class="cat-day-head">
            <span class="cat-day-name">${esc(day.day_name)}</span>
            <span class="cat-day-date num">${esc(day.display)}</span>
          </div>
          <div class="cat-day-body">${rowsHtml}</div>
        </div>
      `;
    })
    .join('');

  const addFormHtml = showAdd
    ? `
      <div class="card">
        <div class="section-title" style="margin-bottom:12px">Add Catalyst / Earnings / Buyback</div>
        <form id="addCatalystForm">
          <div class="form-grid">
            <div class="field">
              <label>Date</label>
              <input class="input" type="date" name="dt" value="${esc(cat.week_start || '')}" required />
            </div>
            <div class="field">
              <label>Time (ET / BMO / AMC)</label>
              <input class="input" type="text" name="time_et" placeholder="08:30 ET or AMC" />
            </div>
            <div class="field">
              <label>Type</label>
              <select class="input" name="kind">
                <option value="macro">Macro (Inflation / Fed / BOJ)</option>
                <option value="earnings">Earnings</option>
                <option value="buyback">Buybacks (Corp Stock / Fed Bond)</option>
                <option value="event">Other Event</option>
              </select>
            </div>
            <div class="field">
              <label>Impact</label>
              <select class="input" name="impact">
                <option value="high">High</option>
                <option value="medium" selected>Medium</option>
                <option value="low">Low</option>
              </select>
            </div>
            <div class="field">
              <label>Ticker (optional)</label>
              <input class="input" type="text" name="symbol" placeholder="NVDA" />
            </div>
            <div class="field">
              <label>Title</label>
              <input class="input" type="text" name="title" placeholder="CPI Release / MU Earnings" required />
            </div>
          </div>
          <div class="field" style="margin-top:10px">
            <label>Notes / Read-through (optional)</label>
            <input class="input" type="text" name="detail" placeholder="Est +0.2% MoM · watch yields & QQQ" />
          </div>
          <div class="inline-row" style="margin-top:12px;justify-content:flex-end">
            <button type="button" class="btn-subtle" id="cancelCatBtn">Cancel</button>
            <button type="submit" class="btn-primary sm">Add to Week</button>
          </div>
        </form>
      </div>
    `
    : '';

  return `
    <div class="card" style="padding:14px 18px">
      <div class="inline-row" style="gap:10px">
        <div class="inline-row" style="justify-content:flex-start;gap:10px">
          <div class="seg-group">
            ${[
              ['all', 'All'],
              ['macro', 'Red Folder'],
              ['earnings', 'Earnings'],
              ['buyback', 'Buybacks (Corp/Fed)'],
            ]
              .map(([k, lbl]) => `<button class="pill-tab ${filter === k ? 'active' : ''}" data-cat-filter="${k}">${lbl}</button>`)
              .join('')}
          </div>
          ${srcBadge}
        </div>
        <div class="inline-row" style="gap:8px">
          <span class="section-sub num">${esc(cat.week_start || '')} → ${esc(cat.week_end || '')}</span>
          <button class="btn-subtle" id="toggleAddCatBtn">+ Add Event</button>
        </div>
      </div>
    </div>
    ${addFormHtml}
    <div class="cat-grid">${dayColumns}</div>
  `;
}
