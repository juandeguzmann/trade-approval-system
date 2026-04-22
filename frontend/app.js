const API = 'http://localhost:8000';

let allTrades = [];
let activeFilter = '';
let selectedTradeId = null;
let pendingAction = null;

// Init

function offsetDate(days) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().split('T')[0];
}

function initDates() {
  document.getElementById('f-trade-date').value    = offsetDate(0);
  document.getElementById('f-value-date').value    = offsetDate(2);
  document.getElementById('f-delivery-date').value = offsetDate(10);
}

document.addEventListener('DOMContentLoaded', () => {
  initDates();
  loadTrades();

  document.getElementById('modal').addEventListener('click', e => {
    if (e.target === e.currentTarget) closeModal();
  });
});

// API helper

async function request(method, path, body) {
  const opts = { method, headers: { 'Content-Type': 'application/json' } };
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch(API + path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || 'Request failed');
  return data;
}

// Load & create trades

async function loadTrades() {
  try {
    const url = activeFilter ? `/trades?state=${activeFilter}` : '/trades';
    allTrades = await request('GET', url);
    renderList();
    if (selectedTradeId && allTrades.find(t => t.id === selectedTradeId)) {
      renderDetail(selectedTradeId);
    }
  } catch (e) {
    toast(e.message, 'error');
  }
}

async function exportTradeHistory(tradeId) {
  try {
    const history = await request('GET', `/trades/${tradeId}/history`);
    if (!history.length) return toast('No history to export', 'error');

    const headers = ['action', 'user_id', 'state_before', 'state_after', 'notes', 'timestamp'];
    const csv = [
      headers.join(','),
      ...history.map(h => headers.map(k => JSON.stringify(h[k] ?? '')).join(',')),
    ].join('\n');

    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
    a.download = `history_${tradeId.slice(0, 8)}_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
  } catch (e) {
    toast(e.message, 'error');
  }
}

function exportCSV() {
  if (!allTrades.length) return toast('No trades to export', 'error');

  const rows = allTrades.map(t => ({
    id: t.id,
    state: t.state,
    requester_id: t.requester_id,
    approver_id: t.approver_id ?? '',
    version_count: t.version_count,
    ...Object.fromEntries(
      Object.entries(t.details).map(([k, v]) => [`details.${k}`, v ?? ''])
    ),
  }));

  const headers = Object.keys(rows[0]);
  const csv = [
    headers.join(','),
    ...rows.map(r => headers.map(h => JSON.stringify(r[h] ?? '')).join(',')),
  ].join('\n');

  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
  a.download = `trades_${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
}

async function createTrade() {
  const userId = document.getElementById('current-user').value.trim();
  if (!userId) return toast('Set a User ID in the header first', 'error');

  try {
    const trade = await request('POST', '/trades', {
      requester_id:      userId,
      trading_entity:    document.getElementById('f-entity').value,
      counterparty:      document.getElementById('f-counterparty').value,
      direction:         document.getElementById('f-direction').value,
      notional_currency: document.getElementById('f-currency').value,
      notional_amount:   parseFloat(document.getElementById('f-amount').value),
      underlying:        document.getElementById('f-underlying').value.toUpperCase(),
      trade_date:        document.getElementById('f-trade-date').value,
      value_date:        document.getElementById('f-value-date').value,
      delivery_date:     document.getElementById('f-delivery-date').value,
    });
    toast('Trade created', 'success');
    await loadTrades();
    renderDetail(trade.id);
  } catch (e) {
    toast(e.message, 'error');
  }
}

// Filter chips

function setFilter(el, state) {
  document.querySelectorAll('.chip').forEach(c => c.classList.remove('active'));
  el.classList.add('active');
  activeFilter = state;
  loadTrades();
}

// Render trade list

function renderList() {
  const el = document.getElementById('trade-list');

  if (!allTrades.length) {
    el.innerHTML = `<p style="color:var(--text-muted);font-size:13px;text-align:center;padding:32px 0">No trades found</p>`;
    return;
  }

  el.innerHTML = allTrades.map(t => {
    const d      = t.details;
    const active = t.id === selectedTradeId ? 'active' : '';
    return `
      <div class="trade-card ${active}" onclick="renderDetail('${t.id}')">
        <div class="card-top">
          <span class="trade-id">${t.id.slice(0, 8)}…</span>
          <span class="badge badge-${t.state}">${t.state}</span>
        </div>
        <div class="card-body">
          <div>
            <div class="pair">${d.underlying} · ${d.direction}</div>
            <div class="meta">${fmt(d.notional_amount)} ${d.notional_currency} · ${d.trading_entity}</div>
          </div>
        </div>
      </div>`;
  }).join('');
}

// Render detail panel

async function renderDetail(tradeId) {
  selectedTradeId = tradeId;
  renderList();

  let trade, history;
  try {
    [trade, history] = await Promise.all([
      request('GET', `/trades/${tradeId}`),
      request('GET', `/trades/${tradeId}/history`),
    ]);
  } catch (e) {
    toast(e.message, 'error');
    return;
  }

  document.getElementById('empty-state').style.display = 'none';
  const panel = document.getElementById('trade-detail');
  panel.style.display = 'block';

  const d = trade.details;

  panel.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:20px">
      <div>
        <div style="font-size:17px;font-weight:700">${d.underlying} ${d.direction}</div>
        <div style="font-size:11px;color:var(--text-muted);font-family:monospace;margin-top:2px">${trade.id}</div>
      </div>
      <span class="badge badge-${trade.state}" style="font-size:12px;padding:4px 10px">${trade.state}</span>
    </div>

    <div class="detail-section">
      <h3>Trade Details · v${trade.version_count - 1}</h3>
      <div class="detail-grid">
        ${detailRow('Trading Entity', d.trading_entity)}
        ${detailRow('Counterparty',   d.counterparty)}
        ${detailRow('Notional',       `${fmt(d.notional_amount)} ${d.notional_currency}`)}
        ${detailRow('Underlying',     d.underlying)}
        ${detailRow('Trade Date',     d.trade_date)}
        ${detailRow('Value Date',     d.value_date)}
        ${detailRow('Delivery Date',  d.delivery_date)}
        ${detailRow('Strike',         d.strike ?? '—')}
        ${detailRow('Requester',      trade.requester_id)}
        ${detailRow('Approver',       trade.approver_id ?? '—')}
      </div>
    </div>

    <div class="detail-section">
      <h3>Actions</h3>
      <div class="actions-grid">${buildActionButtons(trade)}</div>
    </div>

    ${trade.version_count > 1 ? buildDiffSection(trade) : ''}

    <div class="detail-section">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px">
        <h3 style="margin:0">History</h3>
        <button class="btn btn-ghost btn-sm" onclick="exportTradeHistory('${trade.id}')">Export CSV</button>
      </div>
      ${buildHistoryTable(history)}
    </div>
  `;
}

function detailRow(key, val) {
  return `<div class="detail-row"><span class="key">${key}</span><span class="val">${val}</span></div>`;
}

// Actions

function buildActionButtons(trade) {
  const state = trade.state;
  const id    = trade.id;
  const btns  = [];

  if (state === 'Draft')
    btns.push(btn('primary', 'Submit', `doAction('submit','${id}')`));
  if (state === 'PendingApproval' || state === 'NeedsReapproval')
    btns.push(btn('success', 'Approve', `doAction('approve','${id}')`));
  if (state === 'PendingApproval')
    btns.push(btn('warning', 'Update', `doAction('update','${id}')`));
  if (state === 'Approved')
    btns.push(btn('primary', 'Send to Execute', `doAction('send_to_execute','${id}')`));
  if (state === 'SentToCounterparty')
    btns.push(btn('purple', 'Book', `doAction('book','${id}')`));
  if (!['Executed', 'Cancelled'].includes(state))
    btns.push(btn('danger', 'Cancel', `doAction('cancel','${id}')`));

  return btns.length
    ? btns.join('')
    : `<span style="color:var(--text-muted);font-size:13px">No actions available — trade is ${state.toLowerCase()}</span>`;
}

function btn(variant, label, onclick) {
  return `<button class="btn btn-${variant} btn-sm" onclick="${onclick}">${label}</button>`;
}

// Diff

function buildDiffSection(trade) {
  const v = trade.version_count - 1;
  return `
    <div class="detail-section">
      <h3>Changes · v0 → v${v}</h3>
      <div id="diff-content">
        <button class="btn btn-ghost btn-sm" onclick="loadDiff('${trade.id}', 0, ${v})">Show diff</button>
      </div>
    </div>`;
}

async function loadDiff(tradeId, v1, v2) {
  try {
    const diff = await request('GET', `/trades/${tradeId}/diff?v1=${v1}&v2=${v2}`);
    const keys = Object.keys(diff);
    const el   = document.getElementById('diff-content');

    if (!keys.length) {
      el.innerHTML = `<span style="color:var(--text-muted);font-size:13px">No differences</span>`;
      return;
    }

    el.innerHTML = `
      <table class="diff-table">
        <thead><tr><th>Field</th><th>Before</th><th>After</th></tr></thead>
        <tbody>
          ${keys.map(k => `
            <tr>
              <td>${k}</td>
              <td class="diff-old">${diff[k][0] ?? '—'}</td>
              <td class="diff-new">${diff[k][1] ?? '—'}</td>
            </tr>`).join('')}
        </tbody>
      </table>`;
  } catch (e) {
    toast(e.message, 'error');
  }
}

// History

function buildHistoryTable(history) {
  if (!history.length) {
    return `<span style="color:var(--text-muted);font-size:13px">No history yet</span>`;
  }
  return `
    <table class="history-table">
      <thead><tr><th>Action</th><th>User</th><th>Transition</th><th>Time</th></tr></thead>
      <tbody>
        ${history.map(h => `
          <tr>
            <td>
              <strong>${h.action}</strong>
              ${h.notes ? `<br><span style="color:var(--text-muted)">${h.notes}</span>` : ''}
            </td>
            <td>${h.user_id}</td>
            <td><span style="color:var(--text-muted)">${shortState(h.state_before)}</span> → ${shortState(h.state_after)}</td>
            <td style="color:var(--text-muted)">${fmtTime(h.timestamp)}</td>
          </tr>`).join('')}
      </tbody>
    </table>`;
}

// Modal

function doAction(action, tradeId) {
  pendingAction = { action, tradeId };

  const titles = {
    submit:         'Submit Trade',
    approve:        'Approve Trade',
    cancel:         'Cancel Trade',
    update:         'Update Trade Details',
    send_to_execute: 'Send to Execute',
    book:           'Book Trade',
  };

  document.getElementById('modal-title').textContent = titles[action];
  document.getElementById('modal-body').innerHTML    = buildModalBody(action);
  document.getElementById('modal').classList.add('open');
}

function buildModalBody(action) {
  const currencies = ['EUR','USD','GBP','JPY','CHF','AUD','CAD','NZD','SGD','HKD','NOK','SEK','DKK','CNY','MXN','TRY','ZAR'];

  if (action === 'update') {
    return `
      <p style="font-size:13px;color:var(--text-muted);margin-bottom:12px">Leave fields blank to keep current values.</p>
      <div class="form-group">
        <label>Notional Amount</label>
        <input id="m-amount" type="number" placeholder="e.g. 1200000" />
      </div>
      <div class="form-group">
        <label>Notional Currency</label>
        <select id="m-currency">
          <option value="">— unchanged —</option>
          ${currencies.map(c => `<option>${c}</option>`).join('')}
        </select>
      </div>
      <div class="form-group">
        <label>Underlying</label>
        <input id="m-underlying" type="text" placeholder="e.g. EURUSD" maxlength="6" />
      </div>
      <div class="form-group">
        <label>Value Date</label>
        <input id="m-value-date" type="date" />
      </div>
      <div class="form-group">
        <label>Delivery Date</label>
        <input id="m-delivery-date" type="date" />
      </div>`;
  }

  if (action === 'cancel') {
    return `
      <div class="form-group">
        <label>Reason (optional)</label>
        <input id="m-notes" type="text" placeholder="Reason for cancellation" />
      </div>`;
  }

  if (action === 'book') {
    return `
      <div class="form-group">
        <label>Strike Rate</label>
        <input id="m-strike" type="number" step="0.0001" placeholder="e.g. 1.0850" />
      </div>
      <div class="form-group">
        <label>Notes (optional)</label>
        <input id="m-notes" type="text" placeholder="Execution notes" />
      </div>`;
  }

  const userId = document.getElementById('current-user').value;
  return `<p style="font-size:13px;color:var(--text-muted)">Confirm this action as <strong style="color:var(--text)">${userId}</strong>?</p>`;
}

async function confirmModal() {
  const { action, tradeId } = pendingAction;
  const userId = document.getElementById('current-user').value.trim();
  if (!userId) return toast('Set a User ID first', 'error');

  try {
    let body = { user_id: userId };

    if (action === 'update') {
      const amt = document.getElementById('m-amount')?.value;
      const cur = document.getElementById('m-currency')?.value;
      const und = document.getElementById('m-underlying')?.value;
      const vd  = document.getElementById('m-value-date')?.value;
      const dd  = document.getElementById('m-delivery-date')?.value;
      if (amt) body.notional_amount    = parseFloat(amt);
      if (cur) body.notional_currency  = cur;
      if (und) body.underlying         = und.toUpperCase();
      if (vd)  body.value_date         = vd;
      if (dd)  body.delivery_date      = dd;
    } else if (action === 'book') {
      const strike = document.getElementById('m-strike')?.value;
      if (!strike) return toast('Strike rate is required', 'error');
      body.strike = parseFloat(strike);
      body.notes  = document.getElementById('m-notes')?.value || '';
    } else if (action === 'cancel') {
      body.notes = document.getElementById('m-notes')?.value || '';
    }

    const endpoint = action === 'send_to_execute' ? 'send-to-execute' : action;
    await request('POST', `/trades/${tradeId}/${endpoint}`, body);
    toast(`${action} successful`, 'success');
    closeModal();
    await loadTrades();
  } catch (e) {
    toast(e.message, 'error');
  }
}

function closeModal() {
  document.getElementById('modal').classList.remove('open');
  pendingAction = null;
}

// Utils

function fmt(n) {
  return new Intl.NumberFormat().format(n);
}

function fmtTime(ts) {
  return new Date(ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function shortState(s) {
  const map = {
    Draft: 'Draft', PendingApproval: 'Pending', NeedsReapproval: 'Reapproval',
    Approved: 'Approved', SentToCounterparty: 'Sent', Executed: 'Executed', Cancelled: 'Cancelled',
  };
  return map[s] || s;
}

function toast(msg, type = 'success') {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = `show ${type}`;
  setTimeout(() => el.classList.remove('show'), 3000);
}
