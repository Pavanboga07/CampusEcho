/* =====================================================
   app.js — NKOCOE AIDS Communication Dashboard
   ===================================================== */

const API = 'http://localhost:8001';
let token = localStorage.getItem('token') || null;

/* ── HELPERS ──────────────────────────────────────── */
function el(id) { return document.getElementById(id); }

function showToast(msg, type = 'success') {
  const t = el('toast');
  t.textContent = msg;
  t.className = `toast toast-${type}`;
  t.classList.remove('hidden');
  setTimeout(() => t.classList.add('hidden'), 3000);
}

async function apiFetch(path, opts = {}) {
  const headers = { 'Content-Type': 'application/json', ...(opts.headers || {}) };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(`${API}${path}`, { ...opts, headers });
  if (res.status === 401) { logout(); return null; }
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    // FastAPI validation errors: detail is an array of {loc, msg, type}
    if (Array.isArray(err.detail)) {
      const msg = err.detail.map(e => `${e.loc?.slice(-1)[0] || 'field'}: ${e.msg}`).join(', ');
      throw new Error(msg);
    }
    throw new Error(err.detail || `Error ${res.status}`);
  }
  return res.json();
}

function formatDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
}

function formatTime(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
}

function eventBadge(type) {
  const map = { exam: 'badge-exam', assignment: 'badge-assign', notice: 'badge-notice' };
  return `<span class="badge ${map[type] || 'badge-other'}">${type}</span>`;
}

function channelBadge(ch) {
  return ch === 'telegram'
    ? '<span class="badge badge-tg">Telegram</span>'
    : '<span class="badge badge-email">Email</span>';
}

/* ── LOGIN ───────────────────────────────────────── */
el('login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const btn = el('login-btn');
  btn.textContent = 'Signing in…';
  btn.disabled = true;
  const errBox = el('login-error');
  errBox.classList.add('hidden');

  const form = new URLSearchParams();
  form.append('username', el('login-username').value.trim());
  form.append('password', el('login-password').value);

  try {
    const res = await fetch(`${API}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: form,
    });
    if (!res.ok) throw new Error('Invalid credentials');
    const data = await res.json();
    token = data.access_token;
    localStorage.setItem('token', token);
    showApp();
  } catch (err) {
    errBox.textContent = err.message;
    errBox.classList.remove('hidden');
  } finally {
    btn.textContent = 'Sign In';
    btn.disabled = false;
  }
});

function showApp() {
  el('login-screen').classList.add('hidden');
  el('app').classList.remove('hidden');
  navigateTo('dashboard');
}

function logout() {
  token = null;
  localStorage.removeItem('token');
  el('app').classList.add('hidden');
  el('login-screen').classList.remove('hidden');
}

el('logout-btn').addEventListener('click', logout);

/* ── NAVIGATION ──────────────────────────────────── */
const pages = ['dashboard', 'students', 'events', 'rules', 'messages', 'enquiries', 'broadcast'];
const titles = {
  dashboard: 'Dashboard', students: 'Students', events: 'Events',
  rules: 'Automation Rules', messages: 'Message Log', enquiries: 'AI Enquiries',
  broadcast: 'Broadcast Message',
};

function navigateTo(page) {
  pages.forEach(p => {
    el(`page-${p}`).classList.toggle('active', p === page);
    el(`nav-${p}`).classList.toggle('active', p === page);
  });
  el('page-title').textContent = titles[page];
  el('sidebar').classList.remove('open');
  loaders[page]?.();
}

document.querySelectorAll('.nav-item').forEach(link => {
  link.addEventListener('click', e => {
    e.preventDefault();
    navigateTo(link.dataset.page);
  });
});

el('sidebar-toggle').addEventListener('click', () => {
  el('sidebar').classList.toggle('open');
});

/* ── DASHBOARD ───────────────────────────────────── */
async function loadDashboard() {
  try {
    const data = await apiFetch('/dashboard/stats');
    if (!data) return;
    el('kpi-students').textContent = data.total_students ?? 0;
    el('kpi-sent').textContent = data.messages_sent_today ?? 0;
    el('kpi-events').textContent = data.active_events ?? 0;
    el('kpi-enquiries').textContent = data.open_enquiries ?? 0;

    // Upcoming events
    const evList = el('upcoming-events-list');
    if (data.upcoming_events?.length) {
      evList.innerHTML = data.upcoming_events.map(ev => `
        <div class="item-row">
          <div>
            <div class="item-title">${escHtml(ev.title)}</div>
            <div class="item-sub">${formatDate(ev.event_date)}</div>
          </div>
          ${eventBadge(ev.event_type)}
        </div>`).join('');
    } else {
      evList.innerHTML = '<div class="loading-row">No upcoming events</div>';
    }

    // Recent messages
    const msgList = el('recent-messages-list');
    if (data.recent_messages?.length) {
      msgList.innerHTML = data.recent_messages.map(m => `
        <div class="item-row">
          <div>
            <div class="item-title">${escHtml(m.subject || 'Message')}</div>
            <div class="item-sub">${formatTime(m.sent_at)}</div>
          </div>
          <span class="badge ${m.status === 'sent' ? 'badge-ok' : 'badge-fail'}">${m.status}</span>
        </div>`).join('');
    } else {
      msgList.innerHTML = '<div class="loading-row">No messages yet</div>';
    }
  } catch (err) {
    showToast('Dashboard load failed: ' + err.message, 'error');
  }
}

/* ── STUDENTS ─────────────────────────────────────── */
async function loadStudents() {
  const year = el('filter-year').value;
  const url = year ? `/students?year=${year}` : '/students';
  try {
    const students = await apiFetch(url);
    if (!students) return;
    const tbody = el('students-tbody');
    if (!students.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="loading-row">No students found</td></tr>';
      return;
    }
    tbody.innerHTML = students.map(s => `
      <tr>
        <td>${escHtml(s.name || s.full_name)}</td>
        <td>${escHtml(s.email)}</td>
        <td><code>${escHtml(s.roll_number)}</code></td>
        <td>${escHtml(s.year || '—')}</td>
        <td>${s.telegram_chat_id ? '<span class="badge badge-tg">Linked</span>' : '<span style="color:var(--text-muted)">—</span>'}</td>
        <td>
          <button class="btn btn-sm btn-danger" onclick="deleteStudent(${s.id})">Delete</button>
        </td>
      </tr>`).join('');
  } catch (err) {
    showToast('Failed to load students: ' + err.message, 'error');
  }
}

el('filter-year').addEventListener('change', loadStudents);

async function deleteStudent(id) {
  if (!confirm('Delete this student?')) return;
  try {
    await apiFetch(`/students/${id}`, { method: 'DELETE' });
    showToast('Student deleted');
    loadStudents();
  } catch (err) { showToast(err.message, 'error'); }
}

// CSV Import
el('csv-file').addEventListener('change', async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const formData = new FormData();
  formData.append('file', file);
  try {
    const res = await fetch(`${API}/students/import-csv`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: formData,
    });
    const data = await res.json();
    showToast(`Imported ${data.imported} students`);
    loadStudents();
  } catch (err) { showToast('Import failed: ' + err.message, 'error'); }
  e.target.value = '';
});

// Add Student
el('btn-add-student').addEventListener('click', () => {
  openModal('Add Student', `
    <div><label>Full Name</label><input id="s-name" placeholder="e.g. Ravi Kumar" /></div>
    <div><label>Email</label><input id="s-email" type="email" placeholder="ravi@example.com" /></div>
    <div><label>Roll Number</label><input id="s-roll" placeholder="e.g. 2223001" /></div>
    <div><label>Year</label>
      <select id="s-year">
        <option value="FY">FY</option><option value="SY">SY</option>
        <option value="TY">TY</option><option value="BTech">BTech</option>
      </select>
    </div>
    <div><label>Division</label><input id="s-div" placeholder="e.g. A" /></div>
    <div class="modal-footer">
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn btn-primary" onclick="submitAddStudent()">Add Student</button>
    </div>`);
});

async function submitAddStudent() {
  const body = {
    full_name: el('s-name').value.trim(),
    email: el('s-email').value.trim(),
    roll_number: el('s-roll').value.trim(),
    year: el('s-year').value,
    division: el('s-div').value.trim(),
  };
  if (!body.full_name || !body.email || !body.roll_number) {
    showToast('Name, email and roll no. are required', 'error'); return;
  }
  try {
    await apiFetch('/students', { method: 'POST', body: JSON.stringify(body) });
    showToast('Student added!');
    closeModal();
    loadStudents();
  } catch (err) { showToast(err.message, 'error'); }
}

/* ── EVENTS ──────────────────────────────────────── */
async function loadEvents() {
  try {
    const events = await apiFetch('/events');
    if (!events) return;
    const tbody = el('events-tbody');
    if (!events.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="loading-row">No events yet</td></tr>';
      return;
    }
    tbody.innerHTML = events.map(ev => `
      <tr>
        <td>${escHtml(ev.title)}</td>
        <td>${eventBadge(ev.event_type)}</td>
        <td>${formatDate(ev.event_date)}</td>
        <td>${escHtml(ev.target_year || 'All')}</td>
        <td>
          <button class="btn btn-sm btn-danger" onclick="deleteEvent(${ev.id})">Delete</button>
        </td>
      </tr>`).join('');
  } catch (err) { showToast('Failed to load events: ' + err.message, 'error'); }
}

async function deleteEvent(id) {
  if (!confirm('Delete this event?')) return;
  try {
    await apiFetch(`/events/${id}`, { method: 'DELETE' });
    showToast('Event deleted');
    loadEvents();
  } catch (err) { showToast(err.message, 'error'); }
}

el('btn-add-event').addEventListener('click', () => {
  openModal('New Event', `
    <div><label>Title</label><input id="ev-title" placeholder="e.g. Unit Test 1" /></div>
    <div><label>Event Type</label>
      <select id="ev-type">
        <option value="exam">Exam</option>
        <option value="assignment">Assignment</option>
        <option value="notice">Notice</option>
        <option value="other">Other</option>
      </select>
    </div>
    <div><label>Event Date</label><input id="ev-date" type="datetime-local" /></div>
    <div><label>Target Year (leave blank for All)</label>
      <select id="ev-year">
        <option value="">All Years</option>
        <option value="FY">FY</option><option value="SY">SY</option>
        <option value="TY">TY</option><option value="BTech">BTech</option>
      </select>
    </div>
    <div><label>Description</label><textarea id="ev-desc" placeholder="Optional details..."></textarea></div>
    <div class="modal-footer">
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn btn-primary" onclick="submitAddEvent()">Create Event</button>
    </div>`);
});

async function submitAddEvent() {
  const body = {
    title: el('ev-title').value.trim(),
    event_type: el('ev-type').value,
    event_date: el('ev-date').value ? new Date(el('ev-date').value).toISOString() : null,
    target_year: el('ev-year').value || null,
    description: el('ev-desc').value.trim() || null,
  };
  if (!body.title || !body.event_date) { showToast('Title and date required', 'error'); return; }
  try {
    await apiFetch('/events', { method: 'POST', body: JSON.stringify(body) });
    showToast('Event created!');
    closeModal();
    loadEvents();
  } catch (err) { showToast(err.message, 'error'); }
}

/* ── RULES ───────────────────────────────────────── */
async function loadRules() {
  try {
    const rules = await apiFetch('/rules');
    if (!rules) return;
    const container = el('rules-list');
    if (!rules.length) {
      container.innerHTML = '<div class="loading-row">No rules yet. Create your first IF–THEN rule.</div>';
      return;
    }
    container.innerHTML = rules.map(r => `
      <div class="rule-card">
        <div>
          <div class="item-title">${escHtml(r.name)}</div>
          <div class="rule-meta">
            Trigger: <strong>${r.trigger_type}</strong>
            · ${r.trigger_value > 0 ? r.trigger_value + ' day(s)' : 'on day'}
            · Send via: <strong>${r.action}</strong>
            · Filter: <strong>${r.event_type_filter}</strong>
          </div>
        </div>
        <div class="rule-actions">
          <label class="toggle" title="${r.is_active ? 'Disable' : 'Enable'} rule">
            <input type="checkbox" ${r.is_active ? 'checked' : ''} onchange="toggleRule(${r.id}, this.checked)" />
            <span class="toggle-slider"></span>
          </label>
          <button class="btn btn-sm btn-danger" onclick="deleteRule(${r.id})">Delete</button>
        </div>
      </div>`).join('');
  } catch (err) { showToast('Failed to load rules: ' + err.message, 'error'); }
}

async function toggleRule(id, active) {
  try {
    await apiFetch(`/rules/${id}/toggle`, { method: 'PATCH', body: JSON.stringify({ is_active: active }) });
    showToast(`Rule ${active ? 'enabled' : 'disabled'}`);
  } catch (err) { showToast(err.message, 'error'); loadRules(); }
}

async function deleteRule(id) {
  if (!confirm('Delete this rule?')) return;
  try {
    await apiFetch(`/rules/${id}`, { method: 'DELETE' });
    showToast('Rule deleted');
    loadRules();
  } catch (err) { showToast(err.message, 'error'); }
}

el('btn-add-rule').addEventListener('click', () => {
  openModal('New Automation Rule', `
    <div><label>Rule Name</label><input id="r-name" placeholder="e.g. Exam 3-day reminder" /></div>
    <div><label>Trigger</label>
      <select id="r-trigger">
        <option value="days_before">Days Before Event</option>
        <option value="day_of">On Event Day</option>
        <option value="days_after">Days After Event</option>
        <option value="no_telegram">Student Not on Telegram</option>
        <option value="manual">Manual</option>
      </select>
    </div>
    <div><label>Days Offset (e.g. 3 = 3 days before/after)</label><input id="r-days" type="number" value="3" min="0" /></div>
    <div><label>Event Type Filter</label>
      <select id="r-evtype">
        <option value="all">All Events</option>
        <option value="exam">Exam</option>
        <option value="assignment">Assignment</option>
        <option value="notice">Notice</option>
        <option value="holiday">Holiday</option>
        <option value="workshop">Workshop</option>
      </select>
    </div>
    <div><label>Send Via</label>
      <select id="r-channel">
        <option value="send_both">Email + Telegram</option>
        <option value="send_email">Email only</option>
        <option value="send_telegram">Telegram only</option>
      </select>
    </div>
    <div><label>Email Subject (optional)</label><input id="r-subject" placeholder="e.g. Reminder: {event_title}" /></div>
    <div><label>Message Template <small style="color:var(--text-muted)">(use {student_name}, {event_title}, {event_date})</small></label>
      <textarea id="r-template" placeholder="Hi {student_name}, reminder: {event_title} is on {event_date}."></textarea>
    </div>
    <div class="modal-footer">
      <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
      <button class="btn btn-primary" onclick="submitAddRule()">Create Rule</button>
    </div>`);
});

async function submitAddRule() {
  const name = el('r-name').value.trim();
  const template = el('r-template').value.trim();
  if (!name) { showToast('Rule name is required', 'error'); return; }
  if (!template) { showToast('Message template is required', 'error'); return; }

  const body = {
    name,
    trigger_type: el('r-trigger').value,
    trigger_value: parseInt(el('r-days').value) || 1,
    event_type_filter: el('r-evtype').value || 'all',
    action: el('r-channel').value,
    email_subject_template: el('r-subject').value.trim() || null,
    message_template: template,
  };
  try {
    await apiFetch('/rules', { method: 'POST', body: JSON.stringify(body) });
    showToast('Rule created!');
    closeModal();
    loadRules();
  } catch (err) { showToast(err.message, 'error'); }
}

/* ── MESSAGE LOG ─────────────────────────────────── */
async function loadMessages() {
  try {
    const logs = await apiFetch('/dashboard/message-log');
    if (!logs) return;
    const tbody = el('messages-tbody');
    if (!logs.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="loading-row">No messages logged yet</td></tr>';
      return;
    }
    tbody.innerHTML = logs.map(m => `
      <tr>
        <td>${formatTime(m.sent_at)}</td>
        <td>${escHtml(m.student_name || '—')}</td>
        <td>${channelBadge(m.channel)}</td>
        <td>${escHtml(m.subject || '—')}</td>
        <td><span class="badge ${m.status === 'sent' ? 'badge-ok' : 'badge-fail'}">${m.status}</span></td>
      </tr>`).join('');
  } catch (err) { showToast('Failed to load message log: ' + err.message, 'error'); }
}

/* ── ENQUIRIES ───────────────────────────────────── */
async function loadEnquiries() {
  try {
    const enquiries = await apiFetch('/dashboard/enquiries');
    if (!enquiries) return;
    const container = el('enquiries-list');
    if (!enquiries.length) {
      container.innerHTML = '<div class="loading-row">No AI enquiries yet</div>';
      return;
    }
    container.innerHTML = enquiries.map(q => `
      <div class="enquiry-card">
        <div class="enquiry-q">Q: ${escHtml(q.question)}</div>
        <div class="enquiry-a">${escHtml(q.ai_response || 'Pending...')}</div>
        <div class="enquiry-meta">
          <span>${formatTime(q.created_at)}</span>
          <span class="badge ${q.priority === 'high' ? 'badge-exam' : 'badge-ok'}">${q.priority || 'normal'}</span>
        </div>
      </div>`).join('');
  } catch (err) { showToast('Failed to load enquiries: ' + err.message, 'error'); }
}

/* ── MODAL ────────────────────────────────────────── */
function openModal(title, bodyHtml) {
  el('modal-title').textContent = title;
  el('modal-body').innerHTML = bodyHtml;
  el('modal-overlay').classList.remove('hidden');
}

function closeModal() {
  el('modal-overlay').classList.add('hidden');
  el('modal-body').innerHTML = '';
}

el('modal-close').addEventListener('click', closeModal);
el('modal-overlay').addEventListener('click', e => { if (e.target === el('modal-overlay')) closeModal(); });

/* ── XSS PROTECTION ──────────────────────────────── */
function escHtml(str) {
  if (!str) return '';
  return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

/* ── BROADCAST ───────────────────────────────────── */
async function sendBroadcast() {
  const subject = el('bc-subject').value.trim();
  const message = el('bc-message').value.trim();
  const channel = el('bc-channel').value;
  const year_filter = el('bc-year').value;

  if (!message) { showToast('Message cannot be empty', 'error'); return; }
  if (channel !== 'telegram' && !subject) { showToast('Email subject is required for email channel', 'error'); return; }

  const btn = el('bc-send-btn');
  btn.disabled = true;
  btn.textContent = 'Sending...';

  try {
    const res = await apiFetch('/dashboard/broadcast', {
      method: 'POST',
      body: JSON.stringify({ subject: subject || 'Notice', message, channel, year_filter }),
    });
    if (!res) return;

    const resultBox = el('bc-result');
    if (res.status === 'no_students') {
      resultBox.innerHTML = '<strong>No students found</strong> for the selected filter.';
      resultBox.style.borderColor = 'rgba(251,191,36,0.4)';
    } else {
      const tg = res.telegram || {};
      const em = res.email || {};
      resultBox.innerHTML = `
        <strong style="color:var(--accent-green)">Broadcast sent!</strong><br><br>
        <strong>Students targeted:</strong> ${res.students_targeted}<br>
        <strong>Telegram:</strong> ${tg.sent ?? 0} sent, ${tg.failed ?? 0} failed<br>
        <strong>Email:</strong> ${em.sent ?? 0} sent, ${em.failed ?? 0} failed
        ${res.errors?.length ? '<br><br><strong style="color:var(--danger)">Errors:</strong><br>' + res.errors.map(escHtml).join('<br>') : ''}
      `;
      resultBox.style.borderColor = 'rgba(34,211,160,0.25)';
    }
    resultBox.classList.remove('hidden');
    showToast('Broadcast complete!');
  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    btn.disabled = false;
    btn.textContent = '📣 Send Now';
  }
}

/* ── PAGE LOADERS MAP ─────────────────────────────── */
const loaders = {
  dashboard: loadDashboard,
  students: loadStudents,
  events: loadEvents,
  rules: loadRules,
  messages: loadMessages,
  enquiries: loadEnquiries,
  broadcast: () => {},   // no load needed
};

/* ── BOOT ─────────────────────────────────────────── */
if (token) {
  showApp();
} else {
  el('login-screen').classList.remove('hidden');
}
