// Elite Workshop app. Plain JavaScript, no build step.
// Screens are functions that return HTML; routing is by #hash.
{
const $ = s => document.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const today = () => new Date().toISOString().slice(0, 10);
const weekStart = () => { const d = new Date(); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return d.toISOString().slice(0, 10); };
const fmt = d => d ? new Date(String(d).slice(0, 10) + 'T12:00:00').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' }) : '';
const num = n => Number(n).toLocaleString('en-GB', { maximumFractionDigits: 2 });
const TASKS = ['Drawings', 'CNC', 'Assembly', 'Veneer', 'Spray / lacquer', 'Sanding', 'Fitting', 'Install', 'Other'];
const toast = msg => { const t = $('#toast'); t.textContent = msg; t.classList.add('show'); clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove('show'), 2400); };

let ME = null, PEOPLE = {}, JOBS = [], ITEMS = [], QWAIT = 0, MYPAY = [];
const isAdmin = () => ME?.role === 'admin', isStaff = () => ['admin', 'accounts', 'team', 'design'].includes(ME?.role), isMoney = () => ['admin', 'accounts'].includes(ME?.role);
const gbp = n => '£' + Number(n || 0).toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const nameOf = id => PEOPLE[id]?.full_name || 'Someone';
const jobName = id => { const j = JOBS.find(x => x.id === id); return j ? `${j.code} ${j.name}` : ''; };
const itemName = id => { const i = ITEMS.find(x => x.id === id); return i ? `${i.ref} ${i.name}` : ''; };

async function loadBasics() {
  JOBS = await DB.jobs();
  if (ME.role === 'client') { QWAIT = 0; for (const j of JOBS) QWAIT += (await DB.queries(j.id)).filter(q => q.status !== 'answered').length;
    // Payments only come back for a client Matt has switched money on for (Majestic). Everyone else gets nothing, enforced in the database.
    try { MYPAY = DB.myPayments ? await DB.myPayments() : []; } catch { MYPAY = []; } }
  if (isStaff()) { ITEMS = await DB.allItems(); (await DB.people()).filter(p => !/^(Preview|Workshop Test|Client Test)/.test(p.full_name || '') || p.id === ME.id).forEach(p => PEOPLE[p.id] = p); }
}

// ---------- shared bits ----------
const jobOptions = (sel) => JOBS.filter(j => j.status !== 'done').map(j => `<option value="${j.id}" ${String(sel) === String(j.id) ? 'selected' : ''}>${esc(j.code)} · ${esc(j.name)}</option>`).join('');
const itemOptions = (jobId) => `<option value="">Whole job / general</option>` + ITEMS.filter(i => i.job_id === Number(jobId)).sort((a, b) => a.sort - b.sort).map(i => `<option value="${i.id}">${esc(i.ref)} · ${esc(i.name)}</option>`).join('');
const steps = stage => `<div class="steps" aria-label="Stage ${stage + 1} of ${STAGES.length}">${STAGES.map((_, k) => `<i class="${k <= stage ? 'on' : ''}"></i>`).join('')}</div>`;
const tag = s => `<span class="tag ${esc(s).replace(' ', '-')}">${esc(s)}</span>`;
function wireJobItem(form) { const j = form.querySelector('[name=job_id]'), it = form.querySelector('[name=item_id]'); if (j && it) { const f = () => it.innerHTML = itemOptions(j.value); j.onchange = f; f(); } }
function chipGroup(form, name) { form.querySelectorAll(`[data-chip=${name}]`).forEach(b => b.onclick = () => { form.querySelectorAll(`[data-chip=${name}]`).forEach(x => x.classList.remove('on')); b.classList.add('on'); form.querySelector(`[name=${name}]`).value = b.dataset.v; }); }

// Camera button: opens the phone camera straight away (capture), shows a preview.
const photoField = id => `<label class="btn ghost cam" for="${id}"><span aria-hidden="true">📷</span> Take photo</label>
  <input id="${id}" name="photo" type="file" accept="image/*" capture="environment" class="camin"><img id="${id}-prev" class="photo" alt="" hidden>`;
function wirePhoto(id) { const inp = document.getElementById(id); if (!inp) return;
  inp.onchange = () => { const f = inp.files[0], img = document.getElementById(id + '-prev'), lab = document.querySelector(`label[for=${id}]`);
    if (f) { img.src = URL.createObjectURL(f); img.hidden = false; lab.lastChild.textContent = ' Retake photo'; } }; }

// ---------- password (set from a reset email, or change your own) ----------
let RECOVERING = /type=recovery/.test(location.hash);
const screenPassword = () => `<h1>${RECOVERING ? 'Set a new password' : 'Change password'}</h1><form id="pwf" class="card">
  <label for="p1">New password</label><input id="p1" name="p1" type="password" autocomplete="new-password" minlength="8" required>
  <label for="p2">Type it again</label><input id="p2" name="p2" type="password" autocomplete="new-password" minlength="8" required>
  <button class="btn">Save password</button></form>`;
function bindPassword() { const f = $('#pwf'); f.onsubmit = async e => { e.preventDefault();
  if (f.p1.value !== f.p2.value) return toast("Those don't match");
  try { await DB.setPassword(f.p1.value); toast('Password saved'); RECOVERING = false; history.replaceState(null, '', location.pathname); start(); } catch (err) { toast(err.message); } }; }
DB.onRecovery(() => { RECOVERING = true; $('#tabs').hidden = true; $('#view').innerHTML = screenPassword(); bindPassword(); });

// ---------- login ----------
async function screenLogin() {
  if (!DB.live) return `<h1>Elite Workshop</h1><div class="banner">Demo mode. Nothing is saved online yet, everything stays on this device. Pick someone to see the app as them.</div>
    ${DB.demoPeople.map(p => `<button class="btn ${p.role === 'client' ? 'ghost' : ''}" data-as="${p.id}">${esc(p.full_name)} <span class="small">(${p.role})</span></button>`).join('')}
    <button class="btn ghost" id="resetDemo">Reset demo data</button>`;
  const pv = (window.ELITE_CONFIG || {}).PREVIEW || [];
  const open = pv.length ? `<h1>Elite Workshop</h1><div class="banner">Open preview. Tap a view to see the app as that person, no password needed. Sign out (top right) to switch.</div>
    ${pv.map((p, i) => `<button class="btn ${/client/.test(p[0]) ? 'ghost' : ''}" data-pv="${i}">${esc(p[0])}</button>`).join('')}<h2>Or sign in with your own login</h2>` : '';
  const help = pv.length ? '' : `<h1 style="text-align:center;margin-top:28px">Sign in</h1><p class="muted" style="text-align:center;margin-top:-6px">Use the email and password Matt sent you. You can change your password once you're in.</p>`;
  return `${open}${help}<form id="login" class="card"><label for="em">Email</label><input id="em" name="email" type="email" autocomplete="username" required>
    <label for="pw">Password</label><input id="pw" name="password" type="password" autocomplete="current-password" required>
    <button class="btn">Sign in</button><button type="button" class="btn ghost" id="forgot">Forgotten password</button></form>`;
}
function bindLogin() {
  document.querySelectorAll('[data-as]').forEach(b => b.onclick = async () => { await DB.signIn(b.dataset.as); start(); });
  const r = $('#resetDemo'); if (r) r.onclick = async () => { await DB.reset(); toast('Demo data reset'); };
  document.querySelectorAll('[data-pv]').forEach(b => b.onclick = async () => { const C = window.ELITE_CONFIG, p = C.PREVIEW[Number(b.dataset.pv)];
    try { await DB.signIn(p[1], C.PREVIEW_PW); location.hash = ''; start(); } catch (err) { toast('Could not open: ' + err.message); } });
  const f = $('#login'); if (!f) return;
  f.onsubmit = async e => { e.preventDefault(); const d = new FormData(f);
    try { await DB.signIn(d.get('email'), d.get('password')); start(); } catch (err) { toast('Sign in failed: ' + err.message); } };
  $('#forgot').onclick = async () => { const em = f.email.value; if (!em) return toast('Type your email first');
    try { await DB.resetPassword(em); toast('Check your email for a reset link'); } catch (err) { toast(err.message); } };
}

// ---------- home ----------
async function screenHome() {
  const mine = await DB.hours({ user_id: ME.id, since: weekStart() });
  const week = mine.reduce((a, h) => a + Number(h.hours), 0);
  const myOrders = (await DB.orders({ requested_by: ME.id })).slice(0, 3);
  const open = await DB.issues({ open: true });
  let adminBit = '';
  if (isMoney()) { const pays = await DB.payments({}), dueNow = pays.filter(p => p.status === 'due'), owed = pays.filter(p => p.status === 'invoiced');
    adminBit += `<div class="stat" style="margin-bottom:10px"><a class="card" href="#accounts" style="text-decoration:none;color:inherit"><b>${dueNow.length}</b><span class="small">ready to invoice · ${gbp(dueNow.reduce((x, p) => x + Number(p.amount), 0))}</span></a>
      <a class="card" href="#accounts" style="text-decoration:none;color:inherit"><b>${gbp(owed.reduce((x, p) => x + Number(p.amount), 0))}</b><span class="small">invoiced, awaiting payment</span></a></div>`; }
  if (isAdmin()) { let qa = 0, qo = 0; for (const j of JOBS) { const qs = await DB.queries(j.id); qa += qs.filter(q => q.status === 'answered').length; qo += qs.filter(q => q.status !== 'answered').length; }
    if (qa + qo) adminBit += `<a class="card" href="#job-${JOBS[0].id}" style="display:block;text-decoration:none;color:inherit;margin-bottom:10px"><div class="row"><span><b>Client questions</b><br><span class="small muted">${qa} answered · ${qo} waiting on the client</span></span></div></a>`; }
  if (isAdmin()) { const tk = (await DB.tasks({})).filter(t => t.status !== 'done'), risk = tk.filter(t => t.at_risk).length, late = tk.filter(t => t.due < today()).length;
    adminBit += `<a class="card" href="#work" style="display:block;text-decoration:none;color:inherit;margin-bottom:10px"><div class="row"><span><b>Design and CNC</b><br><span class="small muted">${tk.length} tasks open${late ? ` · ${late} overdue` : ''}</span></span>${risk ? `<span class="tag" style="background:#b3261e;color:#fff">${risk} date${risk > 1 ? 's' : ''} at risk</span>` : ''}</div></a>`; }
  if (isAdmin()) { const offers = (await DB.timeOff({ since: today(), until: addDays(today(), 60) })).filter(t => t.kind === 'overtime' && t.status === 'offered');
    if (offers.length) adminBit += `<a class="card" href="#off" style="display:block;text-decoration:none;color:inherit;margin-bottom:10px"><div class="row"><span><b>${offers.length} overtime offer${offers.length > 1 ? 's' : ''} to answer</b><br><span class="small muted">${offers.slice(0, 3).map(t => `${esc(whoOf(t))} ${span(t)}`).join(' · ')}</span></span><span>›</span></div></a>`; }
  if (isMoney()) adminBit += `<a class="card" href="#report" style="display:block;text-decoration:none;color:inherit;margin-bottom:10px"><div class="row"><span><b>Weekly hours report</b><br><span class="small muted">Per person, per job, general time and missing days</span></span><span>›</span></div></a>`;
  if (isMoney()) { const waiting = await DB.orders({ status: 'requested' });
    adminBit += `<div class="stat"><a class="card" href="#orders" style="text-decoration:none;color:inherit"><b>${waiting.length}</b><span class="small">orders to approve</span></a>
      <a class="card" href="#issue" style="text-decoration:none;color:inherit"><b>${open.length}</b><span class="small">open issues</span></a></div>`; }
  const wk = (await calEvents(today(), addDays(today(), 6))).sort((p, q) => p.d.localeCompare(q.d));
  const byDay = {}; wk.forEach(x => (byDay[x.d] = byDay[x.d] || []).push(x));
  const thisWeek = `<h2>This week</h2><div class="card"><ul class="list">${Object.keys(byDay).length ? Object.entries(byDay).slice(0, 7).map(([d, xs]) => `<li><a class="row" href="#cal-${d.slice(0, 7)}" data-cal="${d}" style="text-decoration:none;color:inherit;align-items:flex-start;justify-content:flex-start;gap:12px"><span class="small" style="flex:0 0 84px;font-weight:600;padding-top:2px">${d === today() ? 'Today' : fmt(d)}</span><span style="flex:1">${xs.map(x => `<span class="wkline"><b class="dot ${x.type}"></b> ${esc(x.text)}</span>`).join('')}</span></a></li>`).join('') : '<li class="muted">Nothing due and nobody off this week.</li>'}</ul></div>`;
  const hr=new Date().getHours(), hi=hr<12?'Morning':hr<17?'Afternoon':'Evening';
  return `<h1>${hi} ${esc((ME.full_name || '').split(' ')[0])}</h1>
    <button class="primary" data-go="hours"><span class="pi">◷</span><span><b>Log today's hours</b><br><span class="small">${num(week)} hours logged this week</span></span><span class="pa">›</span></button>
    <div class="big"><button data-go="order"><span>＋</span>Order</button><button data-go="issue"><span>!</span>Flag issue</button><button data-go="jobs"><span>📷</span>Photo</button></div>
    ${adminBit}
    ${thisWeek}
    <details class="fold"><summary>My orders <b>${myOrders.length}</b></summary>${myOrders.length ? `<ul class="list">${myOrders.map(o => `<li><div class="row"><span>${esc(jobName(o.job_id) || 'Workshop stock')}<br><span class="small muted">${(o.order_lines || []).length} lines · ${fmt(o.created_at)}</span></span>${tag(o.status)}</div></li>`).join('')}</ul>` : `<p class="muted small">No orders yet.</p>`}</details>
    <details class="fold" ${open.length ? 'open' : ''}><summary>Open issues <b class="${open.length ? 'warnc' : ''}">${open.length}</b></summary>${open.length ? `<ul class="list">${open.slice(0, 6).map(i => `<li><div class="row"><span><b>${esc(i.title)}</b><br><span class="small muted">${esc(itemName(i.item_id) || jobName(i.job_id))}</span></span>${tag(i.status)}</div></li>`).join('')}</ul>` : `<p class="muted small">Nothing open.</p>`}</details>`;
}
function bindHome() { document.querySelectorAll('[data-go]').forEach(b => b.onclick = () => location.hash = b.dataset.go);
  document.querySelectorAll('[data-cal]').forEach(l => l.onclick = () => { CALSEL = l.dataset.cal; }); }

// ---------- hours ----------
// Time goes against a job, or against "General Elite" (admin, receipts, invoices, workshop jobs).
// Whatever title someone types is kept, and their most used titles come back as quick picks next time.
const GENERAL = ['Admin', 'Scanning receipts', 'Sorting invoices', 'Ordering', 'Quoting', 'Workshop clean / maintenance'];
const jobLabel = h => h.job_id ? (itemName(h.item_id) || jobName(h.job_id)) : 'General Elite';
function usualTitles(rows, general) {           // most used first, then most recent
  const c = {}, last = {};
  rows.filter(h => !!h.job_id === !general && h.task).forEach((h, i) => { const t = h.task.trim(); c[t] = (c[t] || 0) + 1; if (!(t in last)) last[t] = i; });
  return Object.keys(c).sort((x, y) => c[y] - c[x] || last[x] - last[y]);
}
let MYHOURS = [];
const titleChips = general => { const mine = usualTitles(MYHOURS, general), base = general ? GENERAL : TASKS.filter(t => t !== 'Other');
  const list = [...mine, ...base.filter(t => !mine.some(m => m.toLowerCase() === t.toLowerCase()))].slice(0, 12);
  return list.map(t => `<button type="button" class="chip ${mine.includes(t) ? 'mine' : ''}" data-title="${esc(t)}">${esc(t)}</button>`).join(''); };
async function screenHours() {
  MYHOURS = await DB.hours({ user_id: ME.id, limit: 400 });
  const mine = MYHOURS.slice(0, 15), startGeneral = ME.role === 'accounts';
  let team = '';
  if (isMoney()) { const all = await DB.hours({ since: weekStart() }); const by = {}, gen = {};
    all.forEach(h => { by[h.user_id] = (by[h.user_id] || 0) + Number(h.hours); if (!h.job_id) gen[h.task] = (gen[h.task] || 0) + Number(h.hours); });
    team = `<a class="btn ghost" href="#report" style="text-align:center;text-decoration:none">Full weekly report</a><h2>Team this week</h2><div class="card"><ul class="list">${Object.keys(by).length ? Object.entries(by).map(([u, h]) => `<li class="row"><span>${esc(nameOf(u))}</span><b>${num(h)} h</b></li>`).join('') : '<li class="muted">No hours logged yet this week.</li>'}</ul></div>`
      + (Object.keys(gen).length ? `<h2>General Elite time this week</h2><div class="card"><ul class="list">${Object.entries(gen).sort((x, y) => y[1] - x[1]).map(([t, h]) => `<li class="row"><span>${esc(t)}</span><b>${num(h)} h</b></li>`).join('')}</ul></div>` : ''); }
  return `<h1>Log hours</h1><form id="hf" class="card">
    <label for="hj">Job</label><select id="hj" name="job_id"><option value="" ${startGeneral ? 'selected' : ''}>General Elite (not a job)</option>${jobOptions(startGeneral ? '' : JOBS.find(j => j.status !== 'done')?.id)}</select>
    <div id="hiw"><label for="hi">Item</label><select id="hi" name="item_id"></select></div>
    <label for="hd">Date</label><input id="hd" name="work_date" type="date" value="${today()}" required>
    <label>Hours</label><input type="hidden" name="hours" value="8"><div class="chips">${[1, 2, 4, 6, 7.5, 8, 9, 10].map(h => `<button type="button" class="chip ${h === 8 ? 'on' : ''}" data-chip="hours" data-v="${h}">${h}</button>`).join('')}</div>
    <label for="ht">What on</label><input id="ht" name="task" list="htl" maxlength="80" autocomplete="off" placeholder="Pick one below or type your own" required>
    <datalist id="htl">${usualTitles(MYHOURS, true).concat(usualTitles(MYHOURS, false)).map(t => `<option value="${esc(t)}">`).join('')}</datalist>
    <div class="chips" id="htc"></div><p class="small muted" id="hth"></p>
    <label for="hn">Note <span class="muted small">(optional)</span></label><input id="hn" name="note" placeholder="e.g. curved ends, second coat">
    <button class="btn">Save hours</button></form>
    <h2>My recent hours</h2><div class="card"><ul class="list">${mine.length ? mine.map(h => `<li><div class="row"><span><b>${num(h.hours)} h</b> ${esc(h.task)}<br><span class="small muted">${fmt(h.work_date)} · ${esc(jobLabel(h))}</span></span>
      ${h.work_date >= weekStart() ? `<button class="btn small ghost" data-del="${h.id}" aria-label="Delete">Delete</button>` : ''}</div></li>`).join('') : '<li class="muted">Nothing logged yet.</li>'}</ul></div>${team}`;
}
function bindHours() {
  const f = $('#hf'), j = f.querySelector('[name=job_id]'), t = $('#ht');
  wireJobItem(f); chipGroup(f, 'hours');
  const sync = () => { const general = !j.value; $('#hiw').hidden = general;
    $('#htc').innerHTML = titleChips(general);
    $('#hth').textContent = general ? 'Type a title for anything not on a job. It gets saved as one of your quick picks.' : '';
    $('#htc').querySelectorAll('[data-title]').forEach(b => b.onclick = () => { t.value = b.dataset.title;
      $('#htc').querySelectorAll('.chip').forEach(x => x.classList.toggle('on', x === b)); }); };
  const jc = j.onchange; j.onchange = () => { jc && jc(); sync(); }; sync();
  t.oninput = () => $('#htc').querySelectorAll('.chip').forEach(x => x.classList.toggle('on', x.dataset.title === t.value.trim()));
  f.onsubmit = async e => { e.preventDefault(); const d = Object.fromEntries(new FormData(f)); const task = (d.task || '').trim().replace(/\s+/g, ' ');
    if (!task) return toast('Say what you worked on');
    // reuse the exact spelling of a title they've used before
    const known = usualTitles(MYHOURS, !d.job_id).find(x => x.toLowerCase() === task.toLowerCase());
    try { await DB.addHours({ job_id: d.job_id ? Number(d.job_id) : null, item_id: d.job_id && d.item_id ? Number(d.item_id) : null, work_date: d.work_date, hours: Number(d.hours), task: known || task, note: d.note });
      toast(`${d.hours} hours saved`); route(); } catch (err) { toast(err.message); } };
  document.querySelectorAll('[data-del]').forEach(b => b.onclick = async () => { await DB.deleteHours(Number(b.dataset.del)); toast('Deleted'); route(); });
}

// ---------- calendar: job dates, days off, overtime, design deadlines ----------
let CALSEL = null;
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
async function calEvents(from, to) {
  const ev = [], add = (d, type, text, sub, href) => { if (d && d >= from && d <= to) ev.push({ d, type, text, sub, href }); };
  ITEMS.forEach(i => { const j = JOBS.find(x => x.id === i.job_id); if (!j || j.status === 'done') return;
    add(i.target_date, 'job', `${i.ref} finish`, `${j.code} ${j.name}`, `#job-${j.id}`);
    add(i.client_date, 'job', `${i.ref} ${/BA|Majestic/i.test(j.client || '') ? 'BA collect' : 'client date'}`, `${j.code} ${j.name}`, `#job-${j.id}`); });
  (await DB.timeOff({ since: from, until: to })).forEach(t => {
    for (let d = t.start_date > from ? t.start_date : from; d <= t.end_date && d <= to; d = addDays(d, 1)) {
      const w = new Date(d + 'T12:00:00').getDay(); if (t.kind === 'leave' && (w === 0 || w === 6)) continue;
      if (t.kind === 'leave') add(d, 'off', `${whoOf(t)} off${t.part !== 'full' ? ' ' + t.part.toUpperCase() : ''}`, t.reason + (t.note ? ' · ' + t.note : ''), '#off');
      else if (t.status !== 'not needed') add(d, t.status === 'agreed' ? 'ot' : 'otq', `${whoOf(t)} overtime${t.hours ? ' ' + num(t.hours) + ' h' : ''}`, t.status === 'agreed' ? 'Agreed' : 'Offered, waiting for Matt', '#off'); } });
  try { (await DB.tasks(isAdmin() ? {} : { assignee: ME.id })).filter(t => t.status !== 'done').forEach(t => add(t.due, 'design', t.title, `${nameOf(t.assignee)} · ${itemName(t.item_id) || jobName(t.job_id)}`, '#work')); } catch {}
  return ev;
}
async function screenCal(ym) {
  const now = today(); ym = ym || now.slice(0, 7);
  const first = ym + '-01', y = Number(ym.slice(0, 4)), m = Number(ym.slice(5, 7));
  const start = addDays(first, -((new Date(first + 'T12:00:00').getDay() + 6) % 7));
  const last = addDays(`${m === 12 ? y + 1 : y}-${String(m === 12 ? 1 : m + 1).padStart(2, '0')}-01`, -1);
  const end = addDays(last, (7 - new Date(last + 'T12:00:00').getDay()) % 7);
  const ev = await calEvents(start, end);
  if (!CALSEL || CALSEL.slice(0, 7) !== ym) CALSEL = now.slice(0, 7) === ym ? now : first;
  const prev = `${m === 1 ? y - 1 : y}-${String(m === 1 ? 12 : m - 1).padStart(2, '0')}`, next = `${m === 12 ? y + 1 : y}-${String(m === 12 ? 1 : m + 1).padStart(2, '0')}`;
  let cells = ''; for (let d = start; d <= end; d = addDays(d, 1)) { const e = ev.filter(x => x.d === d), types = [...new Set(e.map(x => x.type))];
    cells += `<button type="button" class="cd ${d.slice(0, 7) !== ym ? 'out' : ''} ${d === now ? 'today' : ''} ${d === CALSEL ? 'sel' : ''}" data-day="${d}"><span>${Number(d.slice(8))}</span><i>${types.map(t => `<b class="dot ${t}"></b>`).join('')}</i></button>`; }
  const dayEv = ev.filter(x => x.d === CALSEL), order = { job: 0, design: 1, off: 2, ot: 3, otq: 4 };
  dayEv.sort((p, q) => order[p.type] - order[q.type]);
  return `<div class="calhead"><a class="btn small ghost" href="#cal-${prev}" aria-label="Previous month">‹</a><h1>${MONTHS[m - 1]} ${y}</h1><a class="btn small ghost" href="#cal-${next}" aria-label="Next month">›</a></div>
    <div class="card cal"><div class="cw">${DAYS.map(d => `<span>${d[0]}</span>`).join('')}</div><div class="cg">${cells}</div>
    <p class="legend small"><b class="dot job"></b>Jobs <b class="dot design"></b>Design <b class="dot off"></b>Off <b class="dot ot"></b>Overtime</p></div>
    <h2>${fmt(CALSEL)}</h2><div class="card"><ul class="list">${dayEv.length ? dayEv.map(x => `<li><a class="row" href="${x.href}" style="text-decoration:none;color:inherit"><span><b class="dot ${x.type}"></b> <b>${esc(x.text)}</b><br><span class="small muted">${esc(x.sub)}</span></span><span>›</span></a></li>`).join('') : '<li class="muted">Nothing on.</li>'}</ul></div>
    <a class="btn ghost" href="#off" style="text-align:center;text-decoration:none">Add time off or overtime</a>`;
}
function bindCal() { document.querySelectorAll('[data-day]').forEach(b => b.onclick = () => { CALSEL = b.dataset.day;
  const ym = CALSEL.slice(0, 7); if (location.hash !== '#cal-' + ym) location.hash = 'cal-' + ym; else route(); }); }

// ---------- time off and overtime ----------
// Not a request system: people just log when they're off, so Matt can plan jobs around it.
// Overtime: anyone can offer or ask for extra hours; Matt marks it agreed or not needed.
const LEAVE_WHY = ['Holiday', 'Appointment', 'Personal', 'Away', 'Other'], OT_WHY = ['Weekend', 'Evening', 'Early start', 'Other'];
const whoOf = t => t.user_id ? nameOf(t.user_id) : (t.person_name || t.person_email);
const span = t => t.start_date === t.end_date ? fmt(t.start_date) + (t.part !== 'full' ? ' ' + t.part.toUpperCase() : '') : `${fmt(t.start_date)} to ${fmt(t.end_date)}`;
const workdays = t => { let n = 0; for (let d = t.start_date; d <= t.end_date; d = addDays(d, 1)) { const w = new Date(d + 'T12:00:00').getDay(); if (w && w < 6) n++; } return t.part !== 'full' ? n / 2 : n; };
const offOn = (list, uid, d) => list.find(t => t.kind === 'leave' && t.user_id === uid && t.start_date <= d && t.end_date >= d);
let OFFKIND = 'leave';
async function screenOff() {
  const list = await DB.timeOff({ since: today(), until: addDays(today(), 120) });
  const staff = Object.values(PEOPLE).filter(p => ['admin', 'accounts', 'team', 'design'].includes(p.role)).sort((x, y) => (x.full_name || '').localeCompare(y.full_name || ''));
  const row = t => { const mine = t.user_id === ME.id, ot = t.kind === 'overtime';
    return `<li><div class="row"><span><b>${esc(whoOf(t))}</b> ${esc(t.reason)}${ot && t.hours ? ` · ${num(t.hours)} h` : ''}<br><span class="small muted">${span(t)}${!ot ? ` · ${num(workdays(t))} working day${workdays(t) === 1 ? '' : 's'}` : ''}${t.note ? ' · ' + esc(t.note) : ''}</span></span>
      <span class="acts">${ot ? tag(t.status) : ''}${ot && isAdmin() && t.status !== 'agreed' ? `<button class="btn small" data-ot="${t.id}" data-s="agreed">Agree</button>` : ''}${ot && isAdmin() && t.status === 'offered' ? `<button class="btn small ghost" data-ot="${t.id}" data-s="not needed">Not needed</button>` : ''}${mine || isAdmin() ? `<button class="btn small ghost" data-deloff="${t.id}">Remove</button>` : ''}</span></div></li>`; };
  const leave = list.filter(t => t.kind === 'leave'), ot = list.filter(t => t.kind === 'overtime' && t.status !== 'not needed');
  return `<h1>Time off and overtime</h1><p class="muted">Put your days off in here so jobs can be planned around them. No need to wait for a yes.</p>
    <div class="seg"><button type="button" class="chip ${OFFKIND === 'leave' ? 'on' : ''}" data-kind="leave">Time off</button><button type="button" class="chip ${OFFKIND === 'overtime' ? 'on' : ''}" data-kind="overtime">Overtime</button></div>
    <form id="of" class="card">
      ${isAdmin() ? `<label for="ow">Who</label><select id="ow" name="user_id">${staff.map(p => `<option value="${p.id}" ${p.id === ME.id ? 'selected' : ''}>${esc(p.full_name)}</option>`).join('')}</select>` : ''}
      <div class="two"><div><label for="o1">${OFFKIND === 'leave' ? 'First day off' : 'Date'}</label><input id="o1" name="start_date" type="date" value="${today()}" required></div>
      <div><label for="o2">${OFFKIND === 'leave' ? 'Last day off' : 'To (if more than one day)'}</label><input id="o2" name="end_date" type="date" value="${today()}" required></div></div>
      ${OFFKIND === 'leave' ? `<label>Whole day or half</label><input type="hidden" name="part" value="full"><div class="chips">${[['full', 'Whole day'], ['am', 'Morning'], ['pm', 'Afternoon']].map(([v, l]) => `<button type="button" class="chip ${v === 'full' ? 'on' : ''}" data-chip="part" data-v="${v}">${l}</button>`).join('')}</div>`
        : `<label>Hours</label><input type="hidden" name="hours" value="8"><div class="chips">${[2, 3, 4, 6, 8, 10].map(h => `<button type="button" class="chip ${h === 8 ? 'on' : ''}" data-chip="hours" data-v="${h}">${h}</button>`).join('')}</div>`}
      <label>What for</label><input type="hidden" name="reason" value=""><div class="chips">${(OFFKIND === 'leave' ? LEAVE_WHY : OT_WHY).map(r => `<button type="button" class="chip" data-chip="reason" data-v="${r}">${r}</button>`).join('')}</div>
      <label for="on">Note <span class="muted small">(optional)</span></label><input id="on" name="note" placeholder="${OFFKIND === 'leave' ? 'e.g. dentist 2pm, back by 3' : 'e.g. can do Saturday on B58'}">
      <button class="btn">${OFFKIND === 'leave' ? 'Save time off' : 'Save overtime'}</button></form>
    <h2>Who's off, next 4 months</h2><div class="card"><ul class="list">${leave.length ? leave.map(row).join('') : '<li class="muted">Nobody has booked anything.</li>'}</ul></div>
    <h2>Overtime</h2><div class="card"><ul class="list">${ot.length ? ot.map(row).join('') : '<li class="muted">No overtime offered or asked for.</li>'}</ul></div>`;
}
function bindOff() {
  document.querySelectorAll('[data-kind]').forEach(b => b.onclick = () => { OFFKIND = b.dataset.kind; route(); });
  const f = $('#of'); ['part', 'hours', 'reason'].forEach(n => f.querySelector(`[name=${n}]`) && chipGroup(f, n));
  const a = f.start_date, z = f.end_date; a.onchange = () => { if (z.value < a.value) z.value = a.value; };
  f.onsubmit = async e => { e.preventDefault(); const d = Object.fromEntries(new FormData(f));
    if (!d.reason) return toast('Pick what it\'s for'); if (d.end_date < d.start_date) return toast('Last day is before the first day');
    const t = { kind: OFFKIND, user_id: d.user_id || ME.id, start_date: d.start_date, end_date: d.end_date, reason: d.reason, note: d.note,
      part: OFFKIND === 'leave' && d.start_date === d.end_date ? d.part : 'full', hours: OFFKIND === 'overtime' ? Number(d.hours) : null };
    if (isAdmin() && OFFKIND === 'overtime' && t.user_id !== ME.id) t.status = 'agreed';   // Matt booking someone in for overtime
    try { await DB.addTimeOff(t); toast('Saved'); route(); } catch (err) { toast(err.message); } };
  document.querySelectorAll('[data-ot]').forEach(b => b.onclick = async () => { await DB.setTimeOffStatus(Number(b.dataset.ot), b.dataset.s); toast(b.dataset.s === 'agreed' ? 'Agreed' : 'Marked not needed'); route(); });
  document.querySelectorAll('[data-deloff]').forEach(b => b.onclick = async () => { await DB.deleteTimeOff(Number(b.dataset.deloff)); toast('Removed'); route(); });
}

// ---------- weekly hours report (Matt and Chris) ----------
// Per person per day, per job and item, general Elite time, and missing working days.
const addDays = (iso, n) => { const d = new Date(iso + 'T12:00:00'); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10); };
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
async function screenReport(ws) {
  ws = ws || weekStart(); const we = addDays(ws, 6), days = DAYS.map((_, i) => addDays(ws, i));
  const hrs = await DB.hours({ since: ws, until: we, limit: 5000 }), offs = await DB.timeOff({ since: ws, until: we });
  const staff = Object.values(PEOPLE).filter(p => ['admin', 'accounts', 'team', 'design'].includes(p.role) || hrs.some(h => h.user_id === p.id))
    .sort((a, b) => (a.full_name || '').localeCompare(b.full_name || ''));
  const cell = (u, d) => hrs.filter(h => h.user_id === u && h.work_date === d).reduce((x, h) => x + Number(h.hours), 0);
  const total = hrs.reduce((x, h) => x + Number(h.hours), 0);
  const missing = [];
  const grid = `<div class="card scroll"><table class="grid"><thead><tr><th></th>${days.map((d, i) => `<th>${DAYS[i]}<br><span class="small muted">${d.slice(8)}</span></th>`).join('')}<th>Total</th></tr></thead><tbody>
    ${staff.map(p => { let t = 0; const miss = [];
      const tds = days.map((d, i) => { const v = cell(p.id, d), lv = offOn(offs, p.id, d); t += v; const gap = !v && !lv && i < 5 && d <= today() && p.role === 'team'; if (gap) miss.push(DAYS[i]);
        return `<td class="${gap ? 'gap' : lv && !v ? 'off' : ''}">${v ? num(v) : gap ? '!' : lv ? (lv.part === 'full' ? 'Off' : lv.part.toUpperCase()) : ''}</td>`; }).join('');
      if (miss.length) missing.push(`<li class="row"><span>${esc(p.full_name)}</span><span class="small">${miss.join(', ')}</span></li>`);
      return `<tr><th>${esc(p.full_name)}</th>${tds}<td><b>${num(t)}</b></td></tr>`; }).join('')}
    <tr class="tot"><th>Total</th>${days.map(d => `<td>${num(hrs.filter(h => h.work_date === d).reduce((x, h) => x + Number(h.hours), 0)) || ''}</td>`).join('')}<td><b>${num(total)}</b></td></tr></tbody></table></div>`;
  // jobs and items
  const jobIds = [...new Set(hrs.filter(h => h.job_id).map(h => h.job_id))];
  let jobsHtml = '';
  for (const jid of jobIds) { const jh = hrs.filter(h => h.job_id === jid), all = isAdmin() ? await DB.hours({ job_id: jid, limit: 5000 }) : [];
    const keys = [...new Set(jh.map(h => h.item_id || 0))];
    jobsHtml += `<div class="card"><div class="row"><b>${esc(jobName(jid))}</b><b>${num(jh.reduce((x, h) => x + Number(h.hours), 0))} h</b></div><table class="grid left"><thead><tr><th>Item</th><th>Hours</th><th>Days</th>${isAdmin() ? '<th>Used to date</th>' : ''}</tr></thead><tbody>
      ${keys.map(k => { const ih = jh.filter(h => (h.item_id || 0) === k).reduce((x, h) => x + Number(h.hours), 0), it = ITEMS.find(i => i.id === k);
        let used = ''; if (isAdmin()) { const u = all.filter(h => (h.item_id || 0) === k).reduce((x, h) => x + Number(h.hours), 0) / HOURS_PER_DAY;
          used = `<td class="${it && it.days_priced && u > it.days_priced ? 'over' : ''}">${num(u)}${it && it.days_priced ? ` of ${num(it.days_priced)}` : ''} days</td>`; }
        return `<tr><th>${esc(it ? it.ref + ' ' + it.name : 'Whole job / general')}</th><td>${num(ih)}</td><td>${num(ih / HOURS_PER_DAY)}</td>${used}</tr>`; }).join('')}</tbody></table></div>`; }
  // general Elite time
  const gen = hrs.filter(h => !h.job_id), gt = {};
  gen.forEach(h => { gt[h.task] = gt[h.task] || { h: 0, who: {} }; gt[h.task].h += Number(h.hours); gt[h.task].who[h.user_id] = (gt[h.task].who[h.user_id] || 0) + Number(h.hours); });
  const genHtml = Object.keys(gt).length ? `<div class="card"><ul class="list">${Object.entries(gt).sort((x, y) => y[1].h - x[1].h).map(([t, v]) => `<li><div class="row"><span>${esc(t)}<br><span class="small muted">${Object.entries(v.who).map(([u, h]) => `${esc(nameOf(u))} ${num(h)} h`).join(' · ')}</span></span><b>${num(v.h)} h</b></div></li>`).join('')}</ul></div>` : '<div class="card muted">No general Elite time this week.</div>';
  return `<div class="row noprint"><a class="btn small ghost" href="#report-${addDays(ws, -7)}">‹ Previous</a>${ws < weekStart() ? `<a class="btn small ghost" href="#report-${addDays(ws, 7)}">Next ›</a>` : ''}</div>
    <h1>Weekly hours</h1><p class="muted">${fmt(ws)} to ${fmt(we)} · ${num(total)} hours · ${num(total / HOURS_PER_DAY)} days</p>
    <h2>Per person, per day</h2>${grid}<p class="small muted">! = no hours logged on a working day (workshop team). Off = booked time off.</p>
    <h2>Time off and overtime</h2>${offs.length ? `<div class="card"><ul class="list">${offs.map(o => `<li class="row"><span>${esc(whoOf(o))} · ${esc(o.kind === 'leave' ? o.reason : 'Overtime ' + o.reason)}</span><span class="small">${span(o)}${o.kind === 'overtime' ? ' · ' + esc(o.status) : ''}</span></li>`).join('')}</ul></div>` : '<div class="card muted">Nobody off this week.</div>'}
    <h2>Missing days</h2>${missing.length ? `<div class="card"><ul class="list">${missing.join('')}</ul></div>` : '<div class="card muted">Everyone has logged every working day so far.</div>'}
    <h2>Jobs and items</h2>${jobsHtml || '<div class="card muted">No job hours this week.</div>'}
    <h2>General Elite time</h2>${genHtml}
    <button class="btn ghost noprint" id="printRep">Save as PDF / print</button>`;
}
function bindReport() { const b = $('#printRep'); if (b) b.onclick = () => window.print(); }

// ---------- order materials ----------
// Job material lists come from the Google Sheet the old Elite Orders app used
// (columns: job, job name, item, qty, unit, type order/check/stock, note, section).
// Claude keeps that sheet up to date from each quote. Orders are saved in the app for
// approval, and also posted to the Netlify form so the usual order email still arrives.
let CART = [], EXTRAS = [], SHEET = null, WHEN = 'This week';
const WHENS = ['ASAP', 'This week', 'Next week'];
function loadSheet() {
  if (SHEET) return Promise.resolve(SHEET);
  const id = (window.ELITE_CONFIG || {}).ORDER_SHEET_ID;
  const cached = () => { let r = []; try { r = JSON.parse(localStorage.getItem('elite-sheet') || '[]'); } catch {} return r.length || DB.live ? r : DEMO_SHEET; };
  if (!id) return Promise.resolve(SHEET = cached());
  return new Promise(res => {
    const done = rows => { SHEET = rows; res(rows); };
    const t = setTimeout(() => done(cached()), 8000);
    window.__sheetCb = resp => { clearTimeout(t); try {
      const cols = resp.table.cols.map(c => (c.label || '').trim().toLowerCase());
      const rows = resp.table.rows.map(r => { const o = {}; r.c.forEach((c, i) => o[cols[i]] = c ? (c.f ?? c.v ?? '') : '');
        return { job: String(o['job'] || '').trim(), jobName: String(o['job name'] || '').trim(), item: String(o['item'] || '').trim(), qty: Number(o['qty']) || 0,
          unit: String(o['unit'] || '').trim(), type: String(o['type'] || 'order').trim().toLowerCase(), note: String(o['note'] || '').trim(), section: String(o['section'] || '').trim() }; })
        .filter(r => r.job && r.item);
      try { localStorage.setItem('elite-sheet', JSON.stringify(rows)); } catch {}
      done(rows); } catch { done(cached()); } };
    const sc = document.createElement('script');
    sc.src = `https://docs.google.com/spreadsheets/d/${id}/gviz/tq?tqx=responseHandler:__sheetCb&headers=1&t=${Date.now()}`;
    sc.onerror = () => { clearTimeout(t); done(cached()); }; document.body.appendChild(sc);
  });
}
async function screenOrder() {
  const [mats, rows] = await Promise.all([DB.materials(), loadSheet()]); screenOrder.mats = mats;
  const mine = await DB.orders({ requested_by: ME.id });
  return `<h1>Order materials</h1><form id="of">
    <div class="card"><label for="oj" style="margin-top:0">Job</label><select id="oj" name="job_id"><option value="">Workshop stock</option>${jobOptions(JOBS[0]?.id)}</select>
    <label>Needed by</label><div class="chips">${WHENS.map(w => `<button type="button" class="chip ${w === WHEN ? 'on' : ''}" data-when="${w}">${w}</button>`).join('')}</div></div>
    <div id="joblist"></div>
    <div class="card"><label style="margin-top:0">Common materials, tap to add</label><div class="chips">${mats.map(m => `<button type="button" class="chip" data-mat="${m.id}">${esc(m.name)}</button>`).join('')}</div>
    <label for="ox">Something else</label><div class="row"><input id="ox" placeholder="e.g. 4 x 2m oak lipping"><button type="button" class="btn small" id="addx" style="margin:0">Add</button></div>
    <div id="cart" style="margin-top:12px"></div>
    <label for="onote">Note <span class="muted small">(optional)</span></label><input id="onote" placeholder="e.g. grommets in black, deliver to workshop"></div>
    <p class="small muted" id="osum"></p><button class="btn">Send for approval</button></form>
    <h2>My orders</h2><div class="card"><ul class="list">${mine.length ? mine.map(o => `<li><div class="row"><span>${esc(jobName(o.job_id) || 'Workshop stock')}<br><span class="small muted">${(o.order_lines || []).map(l => `${num(l.qty)} × ${esc(l.description)}`).join(', ')}</span></span>${tag(o.status)}</div></li>`).join('') : '<li class="muted">No orders yet.</li>'}</ul></div>`;
}
// The job's own list from the sheet, with Need / Got it like the old app.
function drawJobList() {
  const box = $('#joblist'), sel = $('#oj'), job = JOBS.find(j => String(j.id) === sel.value);
  const code = job ? job.code : 'STOCK';
  CART = CART.filter(l => !l.fromSheet);
  const rows = (SHEET || []).filter(r => r.job.toUpperCase() === code.toUpperCase() || (job && r.job === `${job.code} ${job.name}`));
  if (!rows.length) { box.innerHTML = ''; drawCart(); return; }
  rows.forEach(r => CART.push({ fromSheet: true, material_id: null, description: r.item, unit: r.unit || 'each', qty: r.qty, need: code !== 'STOCK' && r.type === 'order', note: r.note, section: r.section || ({ order: 'To order for this job', check: 'Check, usually in stock', stock: 'Workshop stock, only if low' }[r.type] || 'Other'), type: r.type }));
  const secs = [...new Set(CART.filter(l => l.fromSheet).map(l => l.section))];
  box.innerHTML = secs.map(sec => `<div class="card"><h2 style="margin-top:0">${esc(sec)}</h2>${CART.map((l, k) => [l, k]).filter(([l]) => l.fromSheet && l.section === sec).map(([l, k]) => `
    <div class="line" style="grid-template-columns:minmax(0,1fr)"><div><b>${esc(l.description)}</b>${l.note ? `<br><span class="small muted">${esc(l.note)}</span>` : ''}</div>
    <div class="row"><span class="chips"><button type="button" class="chip ${l.need ? 'on' : ''}" data-need="${k}" data-v="1">Need</button><button type="button" class="chip ${!l.need ? 'on' : ''}" data-need="${k}" data-v="0">Got it</button></span>
    <span class="stepper"><button type="button" data-q="${k}" data-d="-1" aria-label="Less">−</button><b>${num(l.qty)}</b><button type="button" data-q="${k}" data-d="1" aria-label="More">+</button><span class="small muted">${esc(l.unit)}</span></span></div></div>`).join('')}</div>`).join('');
  box.querySelectorAll('[data-need]').forEach(b => b.onclick = () => { CART[b.dataset.need].need = b.dataset.v === '1'; drawJobList.keep(); });
  box.querySelectorAll('[data-q]').forEach(b => b.onclick = () => { const l = CART[b.dataset.q]; l.qty = Math.max(0, l.qty + Number(b.dataset.d)); if (Number(b.dataset.d) > 0) l.need = true; drawJobList.keep(); });
  drawCart();
}
drawJobList.keep = () => { const keep = CART.filter(l => l.fromSheet).map(l => ({ need: l.need, qty: l.qty })); drawJobList(); CART.filter(l => l.fromSheet).forEach((l, i) => Object.assign(l, keep[i])); redrawJobState(); };
function redrawJobState() { // refresh toggles and quantities without rebuilding from the sheet
  const box = $('#joblist'); box.querySelectorAll('[data-need]').forEach(b => b.classList.toggle('on', CART[b.dataset.need].need === (b.dataset.v === '1')));
  box.querySelectorAll('.stepper b').forEach(el => { const k = el.previousElementSibling.dataset.q; el.textContent = num(CART[k].qty); }); drawCart(); }
function wanted() { return CART.filter(l => !l.fromSheet || (l.need && l.qty > 0)); }
function drawCart() {
  const extra = CART.map((l, k) => [l, k]).filter(([l]) => !l.fromSheet);
  $('#cart').innerHTML = extra.length ? extra.map(([l, k]) => `<div class="line"><span>${esc(l.description)}<br><span class="small muted">${esc(l.unit)}</span></span>
    <div class="stepper"><button type="button" data-cq="${k}" data-d="-1" aria-label="Less">−</button><b>${num(l.qty)}</b><button type="button" data-cq="${k}" data-d="1" aria-label="More">+</button></div>
    <button type="button" class="btn small ghost" data-rm="${k}" style="margin:0" aria-label="Remove">✕</button></div>`).join('') : '';
  document.querySelectorAll('[data-cq]').forEach(b => b.onclick = () => { const l = CART[b.dataset.cq]; l.qty = Math.max(1, l.qty + Number(b.dataset.d)); drawCart(); });
  document.querySelectorAll('[data-rm]').forEach(b => b.onclick = () => { CART.splice(Number(b.dataset.rm), 1); drawCart(); });
  const n = wanted().length; const s = $('#osum'); if (s) s.textContent = n ? `${n} thing${n > 1 ? 's' : ''} to order` : 'Tap Need, or add materials, to build the order';
}
function netlifyNotify(fields) { return; // Local isolation: no external notifications.
 // keeps the old order email working when hosted on Netlify
  if (!/netlify\.app$|elitebespokeinteriors/.test(location.hostname)) return;
  fetch('/', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ 'form-name': 'order', ...fields }).toString() }).catch(() => {});
}
function bindOrder() {
  CART = []; const f = $('#of');
  $('#oj').onchange = drawJobList; drawJobList();
  document.querySelectorAll('[data-when]').forEach(b => b.onclick = () => { WHEN = b.dataset.when; document.querySelectorAll('[data-when]').forEach(x => x.classList.toggle('on', x === b)); });
  document.querySelectorAll('[data-mat]').forEach(b => b.onclick = () => { const m = screenOrder.mats.find(x => x.id === Number(b.dataset.mat));
    const ex = CART.find(l => !l.fromSheet && l.material_id === m.id); if (ex) ex.qty++; else CART.push({ material_id: m.id, description: m.name, unit: m.unit, qty: 1 }); drawCart(); });
  $('#addx').onclick = () => { const v = $('#ox').value.trim(); if (!v) return; CART.push({ material_id: null, description: v, unit: 'each', qty: 1 }); $('#ox').value = ''; drawCart(); };
  f.onsubmit = async e => { e.preventDefault(); const lines = wanted(); if (!lines.length) return toast('Nothing to order yet');
    const jobId = $('#oj').value ? Number($('#oj').value) : null, have = CART.filter(l => l.fromSheet && !l.need).map(l => l.description);
    const note = [$('#onote').value, `Needed: ${WHEN}`, have.length ? `Already have: ${have.join(', ')}` : ''].filter(Boolean).join(' · ');
    try { await DB.addOrder({ job_id: jobId, needed_by: null, note }, lines.map(l => ({ material_id: l.material_id || null, description: l.description, qty: l.qty, unit: l.unit })));
      netlifyNotify({ subject: `ORDER ${jobName(jobId) || 'Workshop stock'} - ${ME.full_name}`, job: jobName(jobId) || 'Workshop stock', requested_by: ME.full_name, needed_by: WHEN,
        order_list: lines.map(l => `${l.description} x ${l.qty} ${l.unit}`).join('\n'), already_have: have.join('\n'), notes: $('#onote').value });
      toast('Order sent to Matt'); route(); } catch (err) { toast(err.message); } };
}

// ---------- approve orders (admin) ----------
async function screenOrders() {
  const all = await DB.orders({});
  const group = s => all.filter(o => o.status === s);
  const card = o => `<div class="card"><div class="row"><span><b>${esc(jobName(o.job_id) || 'Workshop stock')}</b><br><span class="small muted">${esc(nameOf(o.requested_by))} · ${fmt(o.created_at)}${o.needed_by ? ` · needed ${fmt(o.needed_by)}` : ''}</span></span>${tag(o.status)}</div>
    <ul class="list" style="margin-top:8px">${(o.order_lines || []).map(l => `<li>${num(l.qty)} × ${esc(l.description)} <span class="muted small">${esc(l.unit)}</span></li>`).join('')}</ul>
    ${o.note ? `<p class="small">${esc(o.note)}</p>` : ''}
    ${o.status === 'requested' ? `<button class="btn small green" data-st="approved" data-o="${o.id}">Approve</button><button class="btn small red" data-st="rejected" data-o="${o.id}">Reject</button>` : ''}
    ${o.status === 'approved' ? `<button class="btn small" data-st="ordered" data-o="${o.id}">Mark ordered</button><button class="btn small ghost" data-copy="${o.id}">Copy list</button>` : ''}
    ${o.status === 'ordered' ? `<button class="btn small green" data-st="delivered" data-o="${o.id}">Mark delivered</button>` : ''}</div>`;
  screenOrders.all = all;
  return `<h1>Orders</h1><a class="btn ghost" href="#order" style="text-align:center;text-decoration:none">Raise an order</a>
    <h2>To approve</h2>${group('requested').map(card).join('') || '<p class="muted">Nothing waiting.</p>'}
    <h2>Approved, to order</h2>${group('approved').map(card).join('') || '<p class="muted">None.</p>'}
    <h2>On order</h2>${group('ordered').map(card).join('') || '<p class="muted">None.</p>'}
    <h2>Recently delivered</h2>${group('delivered').slice(0, 5).map(card).join('') || '<p class="muted">None.</p>'}`;
}
function bindOrders() {
  document.querySelectorAll('[data-st]').forEach(b => b.onclick = async () => { await DB.setOrderStatus(Number(b.dataset.o), b.dataset.st, ME.id); toast('Order ' + b.dataset.st); route(); });
  document.querySelectorAll('[data-copy]').forEach(b => b.onclick = async () => { const o = screenOrders.all.find(x => x.id === Number(b.dataset.copy));
    const txt = `${jobName(o.job_id) || 'Workshop stock'}\n` + o.order_lines.map(l => `${l.qty} x ${l.description} (${l.unit})`).join('\n');
    try { await navigator.clipboard.writeText(txt); toast('Copied, paste into the supplier email'); } catch { toast('Copy not allowed here'); } });
}

// ---------- issues ----------
async function screenIssue() {
  const open = await DB.issues({ open: true });
  const photos = await Promise.all(open.map(i => i.photo_path ? DB.photoUrl(i.photo_path).catch(() => '') : ''));
  return `<h1>Flag an issue</h1><form id="if" class="card">
    <label for="ij">Job</label><select id="ij" name="job_id" required>${jobOptions()}</select>
    <label for="ii">Item</label><select id="ii" name="item_id"></select>
    <label for="it">What's wrong</label><input id="it" name="title" required placeholder="e.g. veneer short for B58 feet">
    <label for="idt">More detail <span class="muted small">(optional)</span></label><textarea id="idt" name="detail"></textarea>
    <label>Photo <span class="muted small">(optional)</span></label>${photoField('ip')}
    ${isAdmin() ? `<label style="display:flex;gap:10px;align-items:center;font-weight:500"><input type="checkbox" name="client_visible" style="width:24px;min-height:24px"> Show this to the client</label>` : ''}
    <button class="btn">Send</button></form>
    <h2>Open issues</h2>${open.length ? open.map((i, k) => `<div class="card"><div class="row"><span><b>${esc(i.title)}</b><br><span class="small muted">${esc(itemName(i.item_id) || jobName(i.job_id))} · ${esc(nameOf(i.raised_by))} · ${fmt(i.created_at)}</span></span>${tag(i.status)}</div>
      ${i.detail ? `<p class="small">${esc(i.detail)}</p>` : ''}${photos[k] ? `<img class="photo" src="${esc(photos[k])}" alt="Issue photo">` : ''}
      ${i.status === 'open' ? `<button class="btn small" data-is="in hand" data-i="${i.id}">I'm on it</button>` : ''}<button class="btn small green" data-is="closed" data-i="${i.id}">Sorted</button></div>`).join('') : '<p class="muted">Nothing open.</p>'}`;
}
function bindIssue() {
  const f = $('#if'); wireJobItem(f); wirePhoto('ip');
  f.onsubmit = async e => { e.preventDefault(); const d = new FormData(f); const file = d.get('photo');
    try { await DB.addIssue({ job_id: Number(d.get('job_id')), item_id: d.get('item_id') ? Number(d.get('item_id')) : null, title: d.get('title'), detail: d.get('detail'), client_visible: d.get('client_visible') === 'on' }, file && file.size ? file : null);
      toast('Issue sent'); route(); } catch (err) { toast(err.message); } };
  document.querySelectorAll('[data-is]').forEach(b => b.onclick = async () => { await DB.setIssueStatus(Number(b.dataset.i), b.dataset.is); toast('Updated'); route(); });
}

// ---------- jobs ----------
async function screenJobs() {
  return `<h1>Jobs</h1>${JOBS.map(j => { const its = ITEMS.filter(i => i.job_id === j.id); const done = its.filter(i => i.stage >= 6).length;
    return `<a class="card" href="#job-${j.id}" style="display:block;text-decoration:none;color:inherit"><div class="row"><span><b>${esc(j.code)} · ${esc(j.name)}</b><br><span class="small muted">${esc(j.client)}</span></span><span class="right small">${done}/${its.length} ready</span></div></a>`; }).join('') || '<p class="muted">No jobs yet.</p>'}`;
}
let OPENITEM = null;
async function screenJob(id) {
  const j = JOBS.find(x => x.id === id); if (!j) return '<p>Job not found.</p>';
  const its = await DB.items(id), hrs = isAdmin() ? await DB.hours({ job_id: id }) : [], ups = await DB.updates(id), qs = isAdmin() ? await DB.queries(id) : [];
  const logged = iid => hrs.filter(h => h.item_id === iid).reduce((a, h) => a + Number(h.hours), 0) / HOURS_PER_DAY;
  const allDocs = DB.documents ? await DB.documents(id) : [];
  const docs = await docsHtml(id, isAdmin() ? 'Shared with the client' : 'For the whole job', null);
  const done = its.filter(i => i.stage >= STAGES.length - 2).length;
  return `<h1>${esc(j.code)} · ${esc(j.name)}</h1><p class="muted" style="margin-top:-6px">${esc(j.client)}</p>${docs}
    <h2>Items <span class="small muted">${done} of ${its.length} ready</span></h2>
    ${its.map(i => { const d = logged(i.id), p = i.days_priced ? Math.min(100, d / i.days_priced * 100) : 0;
      return `<details class="item" data-item="${i.id}" ${OPENITEM === i.id ? 'open' : ''}><summary><span><b>${esc(i.ref)}</b> ${esc(i.name)}<br><span class="small muted">Target ${fmt(i.target_date)}${allDocs.some(d => d.item_id === i.id) ? ' · ▤ drawings' : ''}</span></span>${stagePill(i.stage)}</summary>
      ${steps(i.stage)}<div class="row"><span class="small">Stage ${i.stage + 1} of ${STAGES.length}<br><span class="muted">Client date ${fmt(i.client_date)}</span></span><span class="stepper"><button data-stg="${i.id}" data-to="${i.stage - 1}" ${i.stage <= 0 ? 'disabled' : ''} aria-label="Back a stage">‹</button><button data-stg="${i.id}" data-to="${i.stage + 1}" ${i.stage >= STAGES.length - 1 ? 'disabled' : ''} aria-label="Next stage">›</button></span></div>
      ${itemDocs(allDocs, i.id)}<label class="btn small ghost" for="snap-${i.id}" style="margin-top:10px"><span aria-hidden="true">📷</span> Add a progress photo</label><input id="snap-${i.id}" data-snap="${i.id}" type="file" accept="image/*" capture="environment" class="camin">
      ${isAdmin() && i.days_priced ? `<div class="small muted" style="margin-top:8px">${num(d)} of ${num(i.days_priced)} days used</div><div class="bar"><i class="${d > i.days_priced ? 'over' : ''}" style="width:${p}%"></i></div>` : ''}</details>`; }).join('')}
    ${qs.length ? `<details class="fold" ${OPENQS ? 'open' : ''}><summary>Questions with the client <b>${qs.filter(q => q.status === 'answered').length}/${qs.length}</b></summary>${qs.map(q => qCard(q, false)).join('')}</details>` : ''}
    <h2>Updates</h2>
    <details class="fold post"><summary>＋ Post an update</summary><form id="uf"><label for="ub" style="margin-top:4px">What's happened</label><textarea id="ub" name="body" required placeholder="e.g. B58 carcass assembled, curved ends formed"></textarea>
      <label>Photo <span class="muted small">(optional)</span></label>${photoField('up')}
      ${isAdmin() ? `<label style="display:flex;gap:10px;align-items:center;font-weight:500"><input type="checkbox" name="client_visible" checked style="width:24px;min-height:24px"> Client can see this</label>` : `<p class="small muted">Only the Elite team sees this. Matt decides what goes to the client.</p>`}
      <button class="btn">Post</button></form></details>
    ${await updatesList(ups.slice(0, 3))}${ups.length > 3 ? `<details class="fold"><summary>Older updates <b>${ups.length - 3}</b></summary>${await updatesList(ups.slice(3))}</details>` : ''}`;
}
async function updatesList(ups) {
  const urls = await Promise.all(ups.map(u => u.photo_path ? DB.photoUrl(u.photo_path).catch(() => '') : ''));
  return ups.length ? ups.map((u, k) => `<div class="card"><span class="small muted">${fmt(u.created_at)}${isStaff() && !u.client_visible ? ' · internal' : ''}</span><p style="margin:4px 0 0">${esc(u.body)}</p>${urls[k] ? `<img class="photo" src="${esc(urls[k])}" alt="Progress photo">` : ''}</div>`).join('') : '<p class="muted">No updates yet.</p>';
}
function bindJob(id) {
  wirePhoto('up');
  document.querySelectorAll('[data-snap]').forEach(inp => inp.onchange = async () => { const f = inp.files[0]; if (!f) return;
    const it = ITEMS.find(x => x.id === Number(inp.dataset.snap)); OPENITEM = it.id; toast('Uploading photo…');
    try { await DB.addUpdate({ job_id: id, item_id: it.id, body: `${it.ref} progress photo`, client_visible: false }, f); toast('Photo saved'); route(); } catch (err) { toast(err.message); } });
  document.querySelectorAll('[data-stg]').forEach(b => b.onclick = async () => { OPENITEM = Number(b.dataset.stg); await DB.setStage(Number(b.dataset.stg), Number(b.dataset.to)); ITEMS = await DB.allItems(); toast('Stage updated'); route(); });
  const f = $('#uf'); if (f) f.onsubmit = async e => { e.preventDefault(); const d = new FormData(f); const file = d.get('photo');
    try { await DB.addUpdate({ job_id: id, body: d.get('body'), client_visible: d.get('client_visible') === 'on' }, file && file.size ? file : null); toast('Posted'); route(); } catch (err) { toast(err.message); } };
}

// ---------- design and CNC work (Adam, Steve; Matt sees everyone's) ----------
async function screenWork() {
  const all = await DB.tasks(isAdmin() ? {} : { assignee: ME.id }); screenWork.all = all;
  const t0 = today(), steve = Object.values(PEOPLE).find(p => /^steve/i.test(p.full_name || ''));
  const card = t => { const late = t.status !== 'done' && t.due < t0;
    return `<div class="card"><div class="row"><span><b>${esc(t.title)}</b><br><span class="small muted">${esc(itemName(t.item_id) || jobName(t.job_id))}${isAdmin() ? ' · ' + esc(nameOf(t.assignee)) : ''}</span></span>
      <span class="right small"><span style="${late ? 'color:#b3261e;font-weight:600' : ''}">${late ? 'Overdue · ' : ''}${fmt(t.due)}</span><br>${tag(t.status)}</span></div>
      ${t.note ? `<p class="small muted" style="margin:6px 0 0">${esc(t.note)}</p>` : ''}
      ${t.at_risk ? `<p class="small" style="margin:6px 0 0;color:#b3261e"><b>Date at risk:</b> ${esc(t.at_risk)}</p>` : ''}
      ${t.status === 'done' ? '' : `<div>${t.status === 'to do' ? `<button class="btn small" data-ts="in progress" data-t="${t.id}">Started</button>` : ''}
        <button class="btn small green" data-ts="done" data-t="${t.id}">Done, with Matt</button>
        ${!isAdmin() ? `<button class="btn small ghost" data-risk="${t.id}">Can't hit this date</button>
          <div id="risk-${t.id}" hidden><label for="rw-${t.id}">What's the problem, and when can you do it?</label><input id="rw-${t.id}" placeholder="e.g. waiting on site sizes, can do Thu 10 Dec"><button class="btn small red" data-risksend="${t.id}">Tell Matt</button></div>` : ''}
        ${isAdmin() && steve && t.assignee !== steve.id ? `<button class="btn small ghost" data-give="${t.id}">Give to Steve</button>` : ''}</div>`}</div>`; };
  const open = all.filter(t => t.status !== 'done'), done = all.filter(t => t.status === 'done');
  const brief = all.some(t => t.job_id === 1 && t.status !== 'done') ? `<div class="card"><b>York House brief</b><p class="small" style="margin:4px 0 0">Dropbox › 051 GIC York House - BA Joinery › design › 051_GIC_Design_Brief.pdf. Save your packs and CNC files in the item folders there. Approval packs go to Matt, never straight to BA.</p></div>` : '';
  return `<h1>${isAdmin() ? 'Design and CNC' : 'My work'}</h1>${brief}
    <h2>To do</h2>${open.map(card).join('') || '<p class="muted">Nothing on the list.</p>'}
    <h2>Done</h2>${done.slice(0, 10).map(card).join('') || '<p class="muted">Nothing yet.</p>'}`;
}
function bindWork() {
  document.querySelectorAll('[data-ts]').forEach(b => b.onclick = async () => { await DB.updateTask(Number(b.dataset.t), { status: b.dataset.ts }); toast(b.dataset.ts === 'done' ? 'Nice one, Matt can see it' : 'Updated'); route(); });
  document.querySelectorAll('[data-risk]').forEach(b => b.onclick = () => { const d = document.getElementById('risk-' + b.dataset.risk); d.hidden = !d.hidden; });
  document.querySelectorAll('[data-risksend]').forEach(b => b.onclick = async () => { const t = screenWork.all.find(x => x.id === Number(b.dataset.risksend)), why = document.getElementById('rw-' + t.id).value.trim();
    if (!why) return toast('Say what the problem is and when you can do it');
    try { await DB.updateTask(t.id, { at_risk: why }); await DB.addIssue({ job_id: t.job_id, item_id: t.item_id, title: `Date at risk: ${t.title} (due ${fmt(t.due)})`, detail: `${nameOf(t.assignee)}: ${why}`, client_visible: false }, null);
      toast('Matt has been told'); route(); } catch (err) { toast(err.message); } });
  document.querySelectorAll('[data-give]').forEach(b => b.onclick = async () => { const steve = Object.values(PEOPLE).find(p => /^steve/i.test(p.full_name || ''));
    await DB.updateTask(Number(b.dataset.give), { assignee: steve.id, status: 'to do' }); toast('Given to Steve'); route(); });
}

// ---------- accounts (Matt and Chris) ----------
const TRIG = p => p.trigger_type === 'order' ? 'With order' : p.trigger_type === 'stage' ? `When ${itemName(p.item_id).split(' ')[0] || 'item'} reaches ${STAGES[p.trigger_stage] || ''}` : p.trigger_type === 'date' ? `On ${fmt(p.due_date)}` : 'When marked due';
async function screenAccounts() {
  const pays = await DB.payments({}); screenAccounts.pays = pays;
  const today_ = today(); pays.forEach(p => { if (p.trigger_type === 'date' && p.status === 'scheduled' && p.due_date && p.due_date <= today_) p._dateDue = true; });
  const sum = arr => arr.reduce((x, p) => x + Number(p.amount), 0);
  const due = pays.filter(p => p.status === 'due' || p._dateDue), inv = pays.filter(p => p.status === 'invoiced'), paid = pays.filter(p => p.status === 'paid');
  const card = p => `<div class="card"><div class="row"><span><b>${esc(p.label)}</b><br><span class="small muted">${esc(jobName(p.job_id))} · ${esc(TRIG(p))}</span></span><span class="right"><b>${gbp(p.amount)}</b><br><span class="small muted">+VAT ${gbp(p.amount * p.vat_rate / 100)}</span></span></div>
    ${p.invoice_ref ? `<p class="small" style="margin:6px 0 0">Invoice ${esc(p.invoice_ref)}${p.invoiced_at ? ' · ' + fmt(p.invoiced_at) : ''}${p.paid_at ? ' · paid ' + fmt(p.paid_at) : ''}</p>` : ''}
    ${p.status === 'due' || p._dateDue ? `<div class="row" style="margin-top:8px"><input data-ref="${p.id}" placeholder="Invoice no. e.g. EBI-2026-051-01" style="flex:1"><button class="btn small" data-inv="${p.id}" style="margin:0">Mark invoiced</button></div>` : ''}
    ${p.status === 'invoiced' ? `<button class="btn small green" data-paid="${p.id}">Mark paid</button>` : ''}
    ${p.status === 'scheduled' && !p._dateDue ? `<button class="btn small ghost" data-due="${p.id}">Make due now</button>` : ''}</div>`;
  const jobs = [...new Set(pays.map(p => p.job_id))];
  return `<h1>Accounts</h1>
    <div class="stat"><div class="card"><b>${gbp(sum(due))}</b><span class="small">ready to invoice</span></div><div class="card"><b>${gbp(sum(inv))}</b><span class="small">invoiced, not paid</span></div></div>
    <h2>Ready to invoice</h2>${due.map(card).join('') || '<p class="muted">Nothing due right now.</p>'}
    <h2>Invoiced, awaiting payment</h2>${inv.map(card).join('') || '<p class="muted">None.</p>'}
    <h2>Payment schedules</h2>${jobs.map(j => { const ps = pays.filter(p => p.job_id === j), tot = sum(ps), got = sum(ps.filter(p => p.status === 'paid'));
      return `<div class="card"><div class="row"><b>${esc(jobName(j))}</b><span class="right">${gbp(got)} of ${gbp(tot)} paid</span></div><div class="bar"><i style="width:${tot ? got / tot * 100 : 0}%"></i></div>
      <ul class="list" style="margin-top:8px">${ps.map(p => `<li><div class="row"><span>${esc(p.label)}<br><span class="small muted">${esc(TRIG(p))}</span></span><span class="right">${gbp(p.amount)}<br>${tag(p._dateDue ? 'due' : p.status)}</span></div></li>`).join('')}</ul></div>`; }).join('') || '<p class="muted">No schedules yet.</p>'}
    ${isAdmin() ? `<h2>Add a payment</h2><form id="pf" class="card">
      <label for="pj">Job</label><select id="pj" name="job_id">${jobOptions()}</select>
      <label for="pl">What for</label><input id="pl" name="label" required placeholder="e.g. Stage 2 payment, carcasses complete">
      <label for="pa">Amount ex VAT (£)</label><input id="pa" name="amount" type="number" step="0.01" min="0" required inputmode="decimal">
      <label for="pt">Becomes due</label><select id="pt" name="trigger_type"><option value="order">Straight away (with order)</option><option value="stage">When an item reaches a stage</option><option value="date">On a date</option><option value="manual">When I mark it due</option></select>
      <div id="pstage" hidden><label for="pi">Item</label><select id="pi" name="item_id"></select><label for="ps">Stage</label><select id="ps" name="trigger_stage">${STAGES.map((s, k) => `<option value="${k}" ${k === 5 ? 'selected' : ''}>${s}</option>`).join('')}</select></div>
      <div id="pdate" hidden><label for="pd">Date</label><input id="pd" name="due_date" type="date"></div>
      <button class="btn">Add to schedule</button></form>` : ''}`;
}
function bindAccounts() {
  document.querySelectorAll('[data-inv]').forEach(b => b.onclick = async () => { const ref = document.querySelector(`[data-ref="${b.dataset.inv}"]`).value.trim();
    if (!ref) return toast('Add the invoice number first'); await DB.updatePayment(Number(b.dataset.inv), { status: 'invoiced', invoice_ref: ref, invoiced_at: today() }); toast('Marked invoiced'); route(); });
  document.querySelectorAll('[data-paid]').forEach(b => b.onclick = async () => { await DB.updatePayment(Number(b.dataset.paid), { status: 'paid', paid_at: today() }); toast('Marked paid'); route(); });
  document.querySelectorAll('[data-due]').forEach(b => b.onclick = async () => { await DB.updatePayment(Number(b.dataset.due), { status: 'due', due_date: today() }); toast('Now due'); route(); });
  const f = $('#pf'); if (!f) return;
  const t = f.querySelector('[name=trigger_type]'), j = f.querySelector('[name=job_id]'), it = f.querySelector('[name=item_id]');
  const sync = () => { $('#pstage').hidden = t.value !== 'stage'; $('#pdate').hidden = t.value !== 'date';
    it.innerHTML = ITEMS.filter(i => i.job_id === Number(j.value)).map(i => `<option value="${i.id}">${esc(i.ref)} · ${esc(i.name)}</option>`).join(''); };
  t.onchange = sync; j.onchange = sync; sync();
  f.onsubmit = async e => { e.preventDefault(); const d = Object.fromEntries(new FormData(f));
    const p = { job_id: Number(d.job_id), label: d.label, amount: Number(d.amount), trigger_type: d.trigger_type };
    if (d.trigger_type === 'stage') { if (!d.item_id) return toast('Pick the item'); p.item_id = Number(d.item_id); p.trigger_stage = Number(d.trigger_stage); }
    if (d.trigger_type === 'date') { if (!d.due_date) return toast('Pick the date'); p.due_date = d.due_date; }
    try { await DB.addPayment(p); toast('Added'); route(); } catch (err) { toast(err.message); } };
}

// ---------- drawings and videos shared on a job ----------
const docTiles = ds => `<div class="tiles">` + ds.map(d => d.kind === 'video'
    ? `<details class="tile vidtile"><summary><span class="ti">▶</span><b>${esc(d.title)}</b><span class="small muted">Video</span></summary><video class="doc" controls playsinline preload="none" poster="${esc(d.url.replace(/\.mp4$/, '-poster.jpg'))}" src="${esc(d.url)}"></video>${d.note ? `<p class="small muted" style="margin:6px 0 0">${esc(d.note)}</p>` : ''}</details>`
    : `<a class="tile" href="${esc(d.url)}" target="_blank" rel="noopener"><span class="ti">▤</span><b>${esc(d.title)}</b><span class="small muted">PDF</span></a>`).join('') + `</div>`;
// which: undefined = every document on the job, null = job-level only (not tied to an item)
async function docsHtml(jobId, head = 'Drawings and video', which) {
  let ds = DB.documents ? await DB.documents(jobId) : [];
  if (which === null) ds = ds.filter(d => !d.item_id);
  if (!ds.length) return '';
  return `<h2>${head}</h2>` + docTiles(ds);
}
const itemDocs = (ds, itemId) => { const x = ds.filter(d => d.item_id === itemId); return x.length ? `<details class="more idocs"><summary>▤ Drawings and video (${x.length})</summary>${docTiles(x)}</details>` : ''; };
const stagePill = s => `<span class="pill s${Math.min(s, 7)}">${esc(STAGES[s])}</span>`;

// ---------- technical queries (client answers, Matt sees replies) ----------
const qCard = (q, answerable) => `<div class="card" id="q-${q.id}"><div class="row"><span><b>${esc(q.ref)}</b> ${esc(q.topic)}</span>${tag(q.status)}</div>
  ${q.img ? `<a href="${esc(q.img)}" target="_blank" rel="noopener"><img class="photo" src="${esc(q.img)}" alt="Drawing extract for ${esc(q.ref)}"></a>` : ''}
  ${q.video ? `<details class="vid"><summary>▶ Watch the video for this question</summary><video controls playsinline preload="none" poster="${esc(q.video.replace(/\.mp4$/, '-poster.jpg'))}" src="${esc(q.video)}"></video></details>` : ''}
  <p class="small" style="margin:8px 0 0"><b>On the drawing.</b> ${esc(q.drawn)}</p>
  <p class="small" style="margin:6px 0 0"><b>Our assumption.</b> ${esc(q.assumption)}</p>
  <p style="margin:6px 0 0"><b>Question.</b> ${esc(q.question)}</p>
  ${q.status === 'answered' ? `<div class="banner" style="margin-top:10px"><b>Answer</b>${q.answered_at ? ` · ${fmt(q.answered_at)}` : ''}<br>${esc(q.response)}</div>` : ''}
  ${answerable && q.status !== 'answered' ? `<label for="qa-${q.id}">Your answer</label><textarea id="qa-${q.id}" placeholder="Type your answer, or tap Agreed if our assumption is right"></textarea>
    <button class="btn small green" data-qagree="${q.id}">Agreed</button><button class="btn small" data-qsend="${q.id}">Send answer</button>` : ''}</div>`;
let QIDX = 0;
const qOne = (q, k, n) => `<div class="card qone" id="q-${q.id}">
  <div class="row"><span class="small muted">Question ${k + 1} of ${n}</span><span class="small muted">${esc(q.ref)}</span></div>
  <h2 style="margin:6px 0 10px">${esc(q.topic)}</h2>
  ${q.img ? `<a href="${esc(q.img)}" target="_blank" rel="noopener"><img class="photo" src="${esc(q.img)}" alt="Drawing extract for ${esc(q.ref)}"></a>` : ''}
  ${q.video ? `<details class="vid"><summary>▶ Watch the clip</summary><video controls playsinline preload="none" poster="${esc(q.video.replace(/\.mp4$/, '-poster.jpg'))}" src="${esc(q.video)}"></video></details>` : ''}
  <p class="qq">${esc(q.question)}</p>
  <div class="assume"><span class="small muted">We're assuming</span><br>${esc(q.assumption)}</div>
  <details class="more"><summary>What's on the drawing</summary><p class="small" style="margin:6px 0 0">${esc(q.drawn)}</p></details>
  <label for="qa-${q.id}">Add a note <span class="muted small">(optional)</span></label><textarea id="qa-${q.id}" placeholder="Anything to add, or your answer if it's different"></textarea>
  <div class="two"><button class="btn green" data-qagree="${q.id}">Agreed</button><button class="btn ghost" data-qsend="${q.id}">Send my answer</button></div>
  ${n > 1 ? `<div class="row qnav"><button class="btn small ghost" data-qnav="-1" ${k === 0 ? 'disabled' : ''}>‹ Back</button><button class="btn small ghost" data-qnav="1" ${k >= n - 1 ? 'disabled' : ''}>Skip for now ›</button></div>` : ''}</div>`;
async function screenQuestions() {
  if (!JOBS.length) return `<h1>Questions</h1><p class="muted">No projects shared with you yet.</p>`;
  let out = '';
  for (const j of JOBS) { const qs = await DB.queries(j.id); if (!qs.length) continue;
    const open = qs.filter(q => q.status !== 'answered'), done = qs.filter(q => q.status === 'answered');
    QIDX = Math.max(0, Math.min(QIDX, open.length - 1));
    const pct = Math.round(done.length / qs.length * 100);
    out += `<h1>${esc(j.name)}</h1>
      <div class="qprog"><div class="row small"><span>${done.length} of ${qs.length} answered</span><span>${open.length ? `${open.length} to go` : 'All done'}</span></div><div class="bar"><i style="width:${pct}%"></i></div></div>
      ${open.length ? qOne(open[QIDX], QIDX, open.length) : `<div class="card"><b>All answered, thank you.</b><p class="small muted" style="margin:4px 0 0">We'll let you know if anything else comes up.</p></div>`}
      ${done.length ? `<details class="fold"><summary>Answered <b>${done.length}</b></summary>${done.map(q => qCard(q, false)).join('')}</details>` : ''}
      ${await docsHtml(j.id, 'Drawings and full video')}`; }
  return out || `<h1>Questions</h1><p class="muted">No questions at the moment.</p>`;
}
function bindQuestions() {
  const send = async (id, text) => { try { await DB.answerQuery(id, text); QWAIT = Math.max(0, QWAIT - 1); toast(QWAIT ? `Thanks, sent to Elite. ${QWAIT} to go` : 'Thanks, all answered'); await route(); } catch (err) { toast(err.message); } };
  document.querySelectorAll('[data-qagree]').forEach(b => b.onclick = () => { const t = document.getElementById('qa-' + b.dataset.qagree).value.trim(); send(Number(b.dataset.qagree), t ? 'Agreed. ' + t : 'Agreed'); });
  document.querySelectorAll('[data-qsend]').forEach(b => b.onclick = () => { const t = document.getElementById('qa-' + b.dataset.qsend).value.trim(); if (!t) return toast('Type your answer in the note box first'); send(Number(b.dataset.qsend), t); });
  document.querySelectorAll('[data-qnav]').forEach(b => b.onclick = () => { QIDX += Number(b.dataset.qnav); route(); });
}

// ---------- client progress ----------
async function screenProgress() {
  if (!JOBS.length) return `<h1>Progress</h1><p class="muted">No projects shared with you yet.</p>`;
  let out = '';
  for (const j of JOBS) { const allDocs = DB.documents ? await DB.documents(j.id) : [], its = await DB.clientItems(j.id), ups = await DB.updates(j.id), waiting = (await DB.queries(j.id)).filter(q => q.status !== 'answered').length;
    out += `<h1>${esc(j.name)}</h1>${waiting ? `<a class="banner warn" href="#questions" style="display:block;text-decoration:none;color:inherit"><b>${waiting} question${waiting > 1 ? 's' : ''} waiting for you</b><br><span class="small">Tap to answer</span></a>` : ''}
      ${its.map(i => `<div class="card"><div class="row"><span><b>${esc(i.ref)}</b> ${esc(i.name)}</span><span class="right small">Ready ${fmt(i.client_date || i.target_date)}</span></div>${steps(i.stage)}<span class="small">${esc(STAGES[i.stage])}</span>${itemDocs(allDocs, i.id)}</div>`).join('')}
      ${await docsHtml(j.id, 'For the whole job', null)}
      ${ups.length ? `<h2>Latest update</h2>${await updatesList(ups.slice(0, 1))}${ups.length > 1 ? `<details class="fold"><summary>Older updates <b>${ups.length - 1}</b></summary>${await updatesList(ups.slice(1))}</details>` : ''}` : ''}`; }
  return out;
}

// ---------- client payments (only for clients Matt has switched money on for) ----------
async function screenMoney() {
  const pays = MYPAY, sum = arr => arr.reduce((x, p) => x + Number(p.amount), 0);
  const when = p => p.status === 'paid' ? `Paid ${fmt(p.paid_at)}` : p.status === 'invoiced' ? `Invoiced${p.invoiced_at ? ' ' + fmt(p.invoiced_at) : ''}, awaiting payment` : p.status === 'due' ? 'Due now' : p.item_ref ? `Due when ${p.item_ref} is signed off at trial assembly, before collection` : 'Scheduled';
  const lbl = p => p.status === 'paid' ? 'paid' : p.status === 'invoiced' ? 'invoiced' : p.status === 'due' ? 'due' : 'scheduled';
  const jobs = [...new Set(pays.map(p => p.job_id))];
  if (!jobs.length) return `<h1>Payments</h1><p class="muted">Nothing to show yet.</p>`;
  return `<h1>Payments</h1><p class="muted" style="margin-top:-6px">All figures ex VAT, VAT shown underneath. Nothing leaves our workshop until it's paid.</p>` + jobs.map(j => {
    const ps = pays.filter(p => p.job_id === j), tot = sum(ps), got = sum(ps.filter(p => p.status === 'paid')), now = ps.filter(p => p.status === 'due' || p.status === 'invoiced');
    return `<h2>${esc(ps[0].job_name)}</h2>
      <div class="stat"><div class="card"><b>${gbp(got)}</b><span class="small">paid so far</span></div><div class="card"><b>${gbp(sum(now))}</b><span class="small">due now</span></div></div>
      <div class="card"><div class="row"><b>${gbp(got)} of ${gbp(tot)} paid</b><span class="right small">${gbp(tot - got)} to go</span></div><div class="bar"><i style="width:${tot ? got / tot * 100 : 0}%"></i></div>
      <ul class="list" style="margin-top:8px">${ps.map(p => `<li><div class="row"><span>${esc(p.label)}<br><span class="small muted">${esc(when(p))}${p.invoice_ref ? ' · Invoice ' + esc(p.invoice_ref) : ''}</span></span><span class="right">${gbp(p.amount)}<br><span class="small muted">+VAT ${gbp(p.amount * p.vat_rate / 100)}</span><br>${tag(lbl(p))}</span></div></li>`).join('')}</ul></div>`; }).join('')
    + `<p class="small muted">Any questions on payments, just give Matt a call.</p>`;
}

// ---------- routing ----------
const TABS = {
  admin: [['home', '⌂', 'Home'], ['cal', '▦', 'Calendar'], ['hours', '◷', 'Hours'], ['orders', '＋', 'Orders'], ['accounts', '£', 'Money'], ['jobs', '▤', 'Jobs']],
  accounts: [['home', '⌂', 'Home'], ['orders', '＋', 'Orders'], ['accounts', '£', 'Accounts'], ['hours', '◷', 'Hours'], ['cal', '▦', 'Calendar'], ['jobs', '▤', 'Jobs']],
  team: [['home', '⌂', 'Home'], ['cal', '▦', 'Calendar'], ['hours', '◷', 'Hours'], ['jobs', '▤', 'Jobs']],
  design: [['work', '✎', 'My work'], ['hours', '◷', 'Hours'], ['issue', '!', 'Issue'], ['cal', '▦', 'Calendar'], ['jobs', '▤', 'Jobs']],
  client: [['progress', '▤', 'Progress'], ['questions', '?', 'Questions']]
};
async function route() {
  const view = $('#view'); let h = location.hash.slice(1) || (ME.role === 'client' ? 'progress' : ME.role === 'design' ? 'work' : 'home');
  if (ME.role === 'client' && h !== 'questions' && h !== 'password' && !(h === 'money' && MYPAY.length)) h = 'progress';
  if (h === 'orders' && !isMoney()) h = 'order';
  if (h === 'accounts' && !isMoney()) h = 'home';
  const tabs = (TABS[ME.role] || []).concat(ME.role === 'client' && MYPAY.length ? [['money', '£', 'Payments']] : []);
  $('#tabs').hidden = tabs.length < 2; $('#tabs').style.setProperty('--n', tabs.length);
  $('#tabs').innerHTML = tabs.map(t => `<a href="#${t[0]}" class="${h === t[0] || (t[0] === 'jobs' && h.startsWith('job-')) || (t[0] === 'cal' && (h.startsWith('cal') || h === 'off')) ? 'on' : ''}"><span>${t[1]}</span>${t[2]}${t[0] === 'questions' && QWAIT ? `<i class="badge">${QWAIT}</i>` : ''}</a>`).join('');
  try {
    if (h.startsWith('cal') && isStaff()) { view.innerHTML = await screenCal(h.slice(4) || null); bindCal(); }
    else if (h.startsWith('report') && isMoney()) { view.innerHTML = await screenReport(h.slice(7) || null); bindReport(); }
    else if (h.startsWith('job-')) { const id = Number(h.slice(4)); view.innerHTML = await screenJob(id); bindJob(id); OPENQS = false; }
    else { const s = { home: [screenHome, bindHome], hours: [screenHours, bindHours], order: [screenOrder, bindOrder], orders: [screenOrders, bindOrders], issue: [screenIssue, bindIssue], accounts: [screenAccounts, bindAccounts], work: [screenWork, bindWork], questions: [screenQuestions, bindQuestions], money: [screenMoney, () => {}], password: [screenPassword, bindPassword], off: [screenOff, bindOff], jobs: [screenJobs, () => {}], progress: [screenProgress, () => {}] }[h] || [screenHome, bindHome];
      view.innerHTML = await s[0](); s[1]();
      if (DB.live && h !== 'password') view.insertAdjacentHTML('beforeend', '<p class="pad small"><a href="#password">Change password</a></p>'); }
  } catch (err) { view.innerHTML = `<div class="banner">Something went wrong: ${esc(err.message)}</div>`; }
  window.scrollTo(0, 0);
}
async function start() {
  const view = $('#view');
  // Personal links: ?u=email&k=key signs that person in, then the app remembers them on this device.
  const qp = new URLSearchParams(location.search);
  if (DB.live && qp.get('u') && qp.get('k')) {
    let cur = null; try { cur = await DB.me(); } catch {}
    if (!cur || (cur.email || '').toLowerCase() !== qp.get('u').toLowerCase()) {
      try { await DB.signOut(); await DB.signIn(qp.get('u'), qp.get('k')); } catch (err) { toast('That link did not work, ask Matt for a new one'); } }
    // keep the link in the address bar and the app manifest, so "Add to Home Screen" opens them straight in
    try { const m = { name: 'Elite Workshop', short_name: 'Elite', start_url: location.origin + location.pathname + location.search, display: 'standalone',
      background_color: '#262633', theme_color: '#262633', icons: [{ src: location.origin + location.pathname.replace(/[^/]*$/, '') + 'icon-192.png', sizes: '192x192', type: 'image/png' }, { src: location.origin + location.pathname.replace(/[^/]*$/, '') + 'icon-512.png', sizes: '512x512', type: 'image/png' }] };
      const l = document.querySelector('link[rel=manifest]');
      // iPhone ignores a data: manifest and would save the bare address, so drop the manifest there and Add to Home Screen keeps this link
      const ios = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
      if (l) { if (ios) l.remove(); else l.href = 'data:application/manifest+json,' + encodeURIComponent(JSON.stringify(m)); } } catch {}
    try { localStorage.setItem('elite-link', location.search); } catch {}
  } else if (DB.live) {
    // opened without the link (old home screen icon, bare address): use the saved link if this device has one
    let cur = null; try { cur = await DB.me(); } catch {}
    let saved = ''; try { saved = localStorage.getItem('elite-link') || ''; } catch {}
    const sp = new URLSearchParams(saved);
    if (!cur && sp.get('u') && sp.get('k')) { try { await DB.signIn(sp.get('u'), sp.get('k')); } catch {} }
  }
  try { ME = await DB.me(); } catch { ME = null; }
  if (RECOVERING) { if (!ME) return; $('#tabs').hidden = true; view.innerHTML = screenPassword(); bindPassword(); return; }
  const who = $('#who');
  if (!ME) { who.hidden = true; $('#tabs').hidden = true; view.innerHTML = await screenLogin(); bindLogin(); return; }
  who.hidden = false; who.textContent = (ME.full_name || 'Me') + ' · Sign out';
  who.onclick = async () => { await DB.signOut(); location.hash = ''; start(); };
  if (ME.role === 'pending') { $('#tabs').hidden = true; view.innerHTML = `<h1>Nearly there</h1><p>Your login works. Matt just needs to switch your access on, then reopen the app.</p>`; return; }
  await loadBasics(); await route(); nudgeQuestions(); nudgeAnswers();
}
// Matt gets a pop-up when clients have answered questions since he last looked (remembered on this device).
let OPENQS = false;
async function nudgeAnswers() {
  if (!isAdmin()) return;
  let seen = ''; try { seen = localStorage.getItem('answers-seen') || ''; } catch {}
  const fresh = [];
  for (const j of JOBS) (await DB.queries(j.id)).filter(q => q.status === 'answered' && (q.answered_at || '') > seen).forEach(q => fresh.push({ ...q, job: j }));
  if (!fresh.length) return;
  fresh.sort((x, y) => (y.answered_at || '').localeCompare(x.answered_at || ''));
  const mark = () => { try { localStorage.setItem('answers-seen', fresh[0].answered_at || new Date().toISOString()); } catch {} };
  const m = document.createElement('div'); m.className = 'modal';
  m.innerHTML = `<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="an-h"><div class="qn-num" style="background:#2e7d4f;color:#fff">${fresh.length}</div>
    <h2 id="an-h">${fresh.length === 1 ? 'A question has' : fresh.length + ' questions have'} been answered</h2>
    <ul class="list" style="text-align:left;margin:8px 0 0">${fresh.slice(0, 3).map(q => `<li><b>${esc(q.ref)}</b> ${esc(q.topic)}<br><span class="small muted">${esc((q.response || '').slice(0, 90))}${(q.response || '').length > 90 ? '…' : ''}</span></li>`).join('')}${fresh.length > 3 ? `<li class="small muted">and ${fresh.length - 3} more</li>` : ''}</ul>
    <button class="btn" id="an-go">See the answers</button><button class="btn ghost" id="an-later">Later</button></div>`;
  document.body.appendChild(m);
  m.querySelector('#an-go').onclick = () => { mark(); m.remove(); OPENQS = true; location.hash = 'job-' + fresh[0].job.id; };
  m.querySelector('#an-later').onclick = () => { mark(); m.remove(); };
  m.onclick = e => { if (e.target === m) { mark(); m.remove(); } };
}
// Clients get a pop-up when questions are waiting: once per visit, and again whenever the number goes up.
function nudgeQuestions() {
  if (ME.role !== 'client' || !QWAIT || location.hash === '#questions') return;
  let seen = 0; try { seen = Number(sessionStorage.getItem('q-nudge') || 0); } catch {}
  if (seen && seen >= QWAIT) return;
  try { sessionStorage.setItem('q-nudge', String(QWAIT)); } catch {}
  const m = document.createElement('div'); m.className = 'modal';
  m.innerHTML = `<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="qn-h"><div class="qn-num">${QWAIT}</div>
    <h2 id="qn-h">${QWAIT === 1 ? 'A question is' : QWAIT + ' questions are'} waiting for you</h2>
    <p>We need your answers to finish the drawings and keep your dates. Most just need a tap on <b>Agreed</b>, and most have a short video showing that part of the model.</p>
    <button class="btn" id="qn-go">Answer now</button><button class="btn ghost" id="qn-later">Later</button></div>`;
  document.body.appendChild(m);
  const close = () => m.remove();
  m.querySelector('#qn-go').onclick = () => { close(); location.hash = 'questions'; };
  m.querySelector('#qn-later').onclick = close;
  m.onclick = e => { if (e.target === m) close(); };
}
window.addEventListener('hashchange', () => ME && !RECOVERING && route());

start();
}
