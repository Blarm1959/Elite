// Data layer. The screens only talk to `DB`, so the app runs the same way
// against Supabase (live) or the built-in demo store (no setup needed).
const STAGES = ['Order confirmed','Drawings and 3D model','Approval','Making','Finishing','Trial assembly and sign-off','Ready to collect','Collected'];
const HOURS_PER_DAY = 8;

function makeSupabaseDB(url, key) {
  const sb = window.supabase.createClient(url, key);
  const q = async p => { const { data, error } = await p; if (error) throw new Error(error.message); return data; };
  return {
    live: true,
    async session() { return (await sb.auth.getSession()).data.session; },
    async signIn(email, password) { await q(sb.auth.signInWithPassword({ email, password })); },
    async signOut() { await sb.auth.signOut(); },
    async resetPassword(email) { await q(sb.auth.resetPasswordForEmail(email, { redirectTo: location.origin + location.pathname })); },
    onRecovery(cb) { sb.auth.onAuthStateChange(ev => { if (ev === 'PASSWORD_RECOVERY') cb(); }); },
    async setPassword(pw) { await q(sb.auth.updateUser({ password: pw })); },
    async me() { const s = await this.session(); if (!s) return null;
      const p = await q(sb.from('profiles').select('*').eq('id', s.user.id).maybeSingle());
      return p ? { ...p, email: s.user.email } : { id: s.user.id, role: 'pending', full_name: s.user.email, email: s.user.email }; },
    people: () => q(sb.from('profiles').select('id,full_name,role').order('full_name')),
    jobs: () => q(sb.from('jobs').select('*').order('code', { ascending: false })),
    items: jobId => q(sb.from('items').select('*').eq('job_id', jobId).order('sort')),
    clientItems: jobId => q(sb.from('client_items').select('*').eq('job_id', jobId).order('sort')),
    allItems: () => q(sb.from('items').select('*').order('sort')),
    setStage: (id, stage) => q(sb.from('items').update({ stage }).eq('id', id)),
    hours: f => { let r = sb.from('hours').select('*').order('work_date', { ascending: false }).order('created_at', { ascending: false }).limit(f.limit || 200);
      if (f.user_id) r = r.eq('user_id', f.user_id); if (f.job_id) r = r.eq('job_id', f.job_id); if (f.since) r = r.gte('work_date', f.since); if (f.until) r = r.lte('work_date', f.until); return q(r); },
    addHours: h => q(sb.from('hours').insert(h)),
    deleteHours: id => q(sb.from('hours').delete().eq('id', id)),
    materials: () => q(sb.from('materials').select('*').eq('active', true).order('name')),
    orders: f => { let r = sb.from('orders').select('*, order_lines(*)').order('created_at', { ascending: false }).limit(100);
      if (f.requested_by) r = r.eq('requested_by', f.requested_by); if (f.status) r = r.eq('status', f.status); return q(r); },
    async addOrder(o, lines) { const row = await q(sb.from('orders').insert(o).select().single());
      await q(sb.from('order_lines').insert(lines.map(l => ({ ...l, order_id: row.id })))); return row; },
    setOrderStatus: (id, status, me) => q(sb.from('orders').update({ status, approved_by: me, updated_at: new Date().toISOString() }).eq('id', id)),
    issues: f => { let r = sb.from('issues').select('*').order('created_at', { ascending: false }).limit(100);
      if (f.job_id) r = r.eq('job_id', f.job_id); if (f.open) r = r.neq('status', 'closed'); return q(r); },
    async addIssue(i, file) { if (file) i.photo_path = await this.upload(file); return q(sb.from('issues').insert(i)); },
    setIssueStatus: (id, status) => q(sb.from('issues').update({ status }).eq('id', id)),
    updates: jobId => q(sb.from('updates').select('*').eq('job_id', jobId).order('created_at', { ascending: false }).limit(50)),
    async addUpdate(u, file) { if (file) u.photo_path = await this.upload(file); return q(sb.from('updates').insert(u)); },
    payments: f => { let r = sb.from('payments').select('*').order('job_id').order('sort'); if (f && f.job_id) r = r.eq('job_id', f.job_id); return q(r); },
    addPayment: p => q(sb.from('payments').insert(p)),
    queries: jobId => q(sb.from('queries').select('*').eq('job_id', jobId).order('sort')),
    // Client payments: only returns rows for clients Matt has switched money on for (job_access.sees_money), and leaves out internal notes.
    myPayments: () => q(sb.rpc('my_payments')),
    documents: jobId => q(sb.from('documents').select('*').eq('job_id', jobId).order('sort')),
    // Clients answer through a database function, so they can only fill in the answer and nothing else.
    answerQuery: (id, response) => q(sb.rpc('answer_query', { qid: id, answer: response })),
    timeOff: f => { let r = sb.from('time_off').select('*').neq('status', 'cancelled').order('start_date');
      if (f.since) r = r.gte('end_date', f.since); if (f.until) r = r.lte('start_date', f.until); if (f.user_id) r = r.eq('user_id', f.user_id); return q(r); },
    addTimeOff: t => q(sb.from('time_off').insert(t)),
    setTimeOffStatus: (id, status) => q(sb.from('time_off').update({ status }).eq('id', id)),
    deleteTimeOff: id => q(sb.from('time_off').delete().eq('id', id)),
    tasks: f => { let r = sb.from('tasks').select('*').order('due'); if (f && f.assignee) r = r.eq('assignee', f.assignee); return q(r); },
    updateTask: (id, patch) => q(sb.from('tasks').update(patch).eq('id', id)),
    updatePayment: (id, patch) => q(sb.from('payments').update(patch).eq('id', id)),
    async upload(file) { const path = `${Date.now()}-${Math.random().toString(36).slice(2)}.${(file.name.split('.').pop() || 'jpg').toLowerCase()}`;
      await q(sb.storage.from('photos').upload(path, file, { contentType: file.type })); return path; },
    async photoUrl(path) { const d = await q(sb.storage.from('photos').createSignedUrl(path, 3600)); return d.signedUrl; }
  };
}

// ---------- Demo store: same functions, data kept in this browser ----------
function makeDemoDB() {
  const KEY = 'elite-demo-v7';
  const people = [
    { id: 'u-matt', full_name: 'Matt', role: 'admin', email: 'matt@demo' },
    { id: 'u-jason', full_name: 'Jason', role: 'team', email: 'jason@demo' },
    { id: 'u-john', full_name: 'John', role: 'team', email: 'john@demo' },
    { id: 'u-carlo', full_name: 'Carlo', role: 'team', email: 'carlo@demo' },
    { id: 'u-adam', full_name: 'Adam', role: 'design', email: 'adam@demo' },
    { id: 'u-steve', full_name: 'Steve', role: 'design', email: 'steve@demo' },
    { id: 'u-ba', full_name: 'BA Joinery (client view)', role: 'client', email: 'ba@demo' },
    { id: 'u-chris', full_name: 'Chris', role: 'accounts', email: 'chris@demo' },
    { id: 'u-sam', full_name: 'Sam (client view)', role: 'client', email: 'sam@demo' }];
  const seed = () => ({ n: 100, user: null,
    jobs: [{ id: 1, code: '051', name: 'GIC York House', client: 'BA Joinery via Majestic', status: 'live' }, { id: 2, code: '044', name: 'Broomfield Ride', client: 'Fiona Brass Interiors', status: 'live' }],
    access: [{ job_id: 1, user_id: 'u-sam' }, { job_id: 1, user_id: 'u-ba' }],
    items: [['B58','Reception coffee bar','2026-12-10','2026-12-12',10.5,1],['B66','Café dry servery','2027-01-06','2027-01-08',21,0],
      ['B73-75','Tropical planters (3)','2027-01-13','2027-01-15',14,0],['B72','Straight planters (6)','2027-01-16','2027-01-19',25.5,0],
      ['B71','Curved corner planter','2027-01-15','2027-01-19',13.25,0]].map((v, i) => ({ id: i + 1, job_id: 1, ref: v[0], name: v[1], target_date: v[2], client_date: v[3], days_priced: v[4], stage: v[5], sort: i })),
    // Technical queries for the client to answer (B58, from 051_B58_Technical_Queries.pdf)
    queries: [
      ["Door build-up", "The typical door detail shows 10mm honeycomb, 10mm stone and a further 20mm of stone with R20 edges, around 40mm in all. The door/worktop edge detail and the general notes show 10mm stone on 10mm honeycomb, around 20mm.", "We're setting out the carcass for a 20mm door, as per the general notes.", "Please confirm the finished door thickness and build-up. If it's 40mm, the carcass front line moves back 20mm."],
      ["Doors hung by GD Stone", "Four stone doors at 600 x 724, each on three Tiomos 155° half overlay hinges with 2mm plates.", "The doors are not in our scope. The unit goes to GD Stone, who fit the stone and hang and adjust the doors. We supply the unit with the hinge mounting plates fitted to the carcass, and the 12 hinges loose for GD Stone. Transport from our workshop to GD Stone is by BA.", "Please confirm GD Stone will hang the doors. As the door weights sit with them, can they confirm three hinges per door before we drill the carcass?"],
      ["Services route", "Services are shown within the carcass, coming up through the left foot, but no route, grommet or access is detailed.", "Services run up the hollow centre of the left foot and through a grommet in the base deck into the Scanomat bay. The foot centre is 750mm from the left end, central on the depth.", "Please confirm the floor box position and which services come through: power only, or water and drain for the Scanomat too."],
      ["Sockets in the Scanomat bay", "Two 13A double sockets and a 32A commando with isolator (by others) are drawn on the back panel of the Scanomat bay. No back boxes are shown.", "We recess them in back boxes behind the back panel, so they don't reduce the Scanomat depth. We form the apertures and the void.", "Please confirm the socket type, back box depth and positions, and who fits them."],
      ["Feet construction", "The feet are drawn as an 18mm MDF radial framework, 550 diameter and 160 high, faced in J1.", "We'd build them as CNC-cut MDF rings, stacked and dowelled, wrapped in one layer of 6mm flexible MDF, then J1 veneer with the joint on the inside face. Same finished size, with a truer round for the veneer.", "Please confirm this method is acceptable."],
      ["J1 fire rating", "B58 lists J1 smoked oak at 5% sheen to sample 03. The planter drawings (B71, B72, B73 to B75) give the same J1 as FR rated with Envirograf.", "We finish J1 the same across all items so it matches.", "Does J1 on the B58 feet need to be FR rated with Envirograf as well?"],
      ["Scanomat bay", "Checked against EQ13 on equipment schedule 09004 rev C03: minimum cabinet 560W x 575D x 680H.", "Our bay is 574W x 601D x 694H inside, so it fits with the ventilation cut-outs as drawn.", "Please confirm the Scanomat model hasn't changed, as the clearances are tight."],
      ["Potted inserts", "24 M4 potted threaded inserts in the honeycomb backs. The drawing says the spec is TBC and they might be by GD Stone.", "GD Stone fit the inserts and the hinges to the doors. We only fit the mounting plates to the carcass.", "Please confirm who fits the inserts and their spec."]]
      .map((v, i) => ({ id: i + 1, job_id: 1, item_id: 1, ref: 'B58-TQ-0' + (i + 1), topic: v[0], drawn: v[1], assumption: v[2], question: v[3], img: 'tq/b58-tq' + (i + 1) + '.jpg', video: ({ 1: 's08', 2: 's08', 3: 's06', 4: 's06', 7: 's04', 8: 's08' }[i + 1] ? 'files/b58/b58-' + { 1: 's08', 2: 's08', 3: 's06', 4: 's06', 7: 's04', 8: 's08' }[i + 1] + '.mp4' : null), drawing: 'tq/b58-marked.jpg', status: 'open', response: '', answered_by: null, answered_at: null, sort: i })),
    documents: [{ id: 1, job_id: 1, item_id: 1, title: 'B58 drawing pack P3', kind: 'pdf', url: 'files/b58/b58-drawings-P3.pdf', note: '11 sheets: GA, elevations, plans, sections, details, Scanomat bay, construction breakdown and 3D views', client_visible: true, sort: 1 },
      { id: 2, job_id: 1, item_id: 1, title: 'B58 model walk-through', kind: 'video', url: 'files/b58/b58-walkthrough.mp4', note: '2 minute run through of model R00_02 and the open questions', client_visible: true, sort: 2 }],
    hours: [], orders: [], issues: [], photos: {},
    payments: [{ id: 1, job_id: 1, item_id: null, label: 'Deposit 50% with order, incl. B66 fridge at cost', amount: 31274.5, vat_rate: 20, trigger_type: 'order', trigger_stage: null, status: 'due', due_date: '2026-11-27', sort: 0, notes: '' }]
      .concat([['B58', 3896, 1], ['B66', 6706, 2], ['B73-75', 4831, 3], ['B72', 11136, 4], ['B71', 4269.5, 5]].map((v, k) => ({ id: k + 2, job_id: 1, item_id: v[2], label: v[0] + ' balance before collection', amount: v[1], vat_rate: 20, trigger_type: 'stage', trigger_stage: 5, status: 'scheduled', sort: k + 1, notes: '' }))),
    updates: [{ id: 1, job_id: 1, item_id: null, body: 'Order confirmed by BA. B58 design starts this weekend.', client_visible: true, created_at: '2026-11-27T10:00:00Z' }],
    // Design and CNC tasks from the York House brief (051 design folder in Dropbox)
    timeoff: [{ id: 901, user_id: 'u-jason', kind: 'leave', reason: 'Holiday', start_date: '2026-12-22', end_date: '2026-12-22', part: 'full', status: 'booked', note: '' },
      { id: 902, user_id: 'u-john', kind: 'leave', reason: 'Away', start_date: '2026-12-03', end_date: '2026-12-09', part: 'full', status: 'booked', note: '' },
      { id: 903, user_id: 'u-jason', kind: 'overtime', reason: 'Weekend', start_date: '2026-12-06', end_date: '2026-12-06', part: 'full', status: 'offered', note: 'Can work this weekend' }],
    tasks: [['u-adam',1,'B58 approval pack, 2D shop drawings and 3D','2026-11-30','Our CNC model and B58 DXFs are in elite pricing / 3D models'],
      ['u-adam',1,'B58 nesting and CNC files','2026-12-02','Veneer lands 3 Dec'],
      ['u-adam',4,'B72 approval pack','2026-12-07','Site sizes from BA on 3 Dec'],['u-adam',3,'B73-75 approval pack','2026-12-08','J11 fluted panels arrive 18 Dec'],
      ['u-adam',2,'B66 approval pack','2026-12-09','Handle detail still with BA, model carcasses first'],['u-adam',null,'Brass capping and angle setting out for the fabricator','2026-12-11','B71, B72, B73-75'],
      ['u-adam',4,'B72 nesting and CNC files','2026-12-11',''],['u-adam',5,'B71 approval pack','2026-12-11','Made to BA template, issued 9 Dec'],
      ['u-adam',3,'B73-75 nesting and CNC files','2026-12-14',''],['u-adam',2,'B66 nesting and CNC files','2026-12-15',''],['u-adam',5,'B71 nesting and CNC files','2026-12-16',''],
      ['u-adam',null,'Planter box drawings and liner templates for BA','2026-12-18','From the approved planter models'],
      ['u-steve',null,'Send Matt your free days for the next three weeks','2026-11-27','So you can come in and run the CNC if needed'],
      ['u-steve',1,'On standby to run the CNC for B58','2026-12-02','Matt will confirm if he needs you']]
      .map((v, i) => ({ id: i + 1, job_id: 1, assignee: v[0], item_id: v[1], title: v[2], due: v[3], note: v[4], status: 'to do', at_risk: '' })),
    materials: ['18mm MR MDF 2440x1220|sheet|Lathams','25mm MR MDF 2440x1220|sheet|Lathams','18mm Egger MFC (state decor)|sheet|Lathams','8mm bendy MDF|sheet|Lathams',
      '6mm bendy MDF|sheet|Lathams','16mm oak veneered MDF|sheet|Capital Crispin','Edgebanding (state Ostermann code)|roll|Ostermann','Blum soft-close hinges|each|Häfele',
      'Soft-close runners (pair)|pair|Häfele','PVA / contact adhesive|tin|Screwfix','Screws and fixings|box|Screwfix','Lacquer (state product)|tin|Morrells','Sanding discs (state grit)|box|Protrade']
      .map((m, i) => { const [name, unit, supplier] = m.split('|'); return { id: i + 1, name, unit, supplier, active: true }; }) });
  let s; try { s = JSON.parse(localStorage.getItem(KEY)) || seed(); } catch { s = seed(); }
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch {} };
  const id = () => ++s.n, now = () => new Date().toISOString(), copy = x => JSON.parse(JSON.stringify(x));
  const role = () => (people.find(p => p.id === s.user) || {}).role;
  const canSee = jobId => role() !== 'client' || s.access.some(a => a.job_id === jobId && a.user_id === s.user);
  return {
    live: false, people: async () => copy(people), demoPeople: people,
    async session() { return s.user ? { user: { id: s.user } } : null; },
    async signIn(asId) { s.user = asId; save(); }, async signOut() { s.user = null; save(); }, async resetPassword() {}, onRecovery() {}, async setPassword() {},
    async me() { return copy(people.find(p => p.id === s.user) || null); },
    async reset() { s = seed(); save(); },
    jobs: async () => copy(s.jobs.filter(j => canSee(j.id))),
    items: async jobId => role() === 'client' ? [] : copy(s.items.filter(i => i.job_id === jobId).sort((a, b) => a.sort - b.sort)),
    clientItems: async jobId => canSee(jobId) ? copy(s.items.filter(i => i.job_id === jobId).sort((a, b) => a.sort - b.sort).map(({ days_priced, ...r }) => r)) : [],
    allItems: async () => copy(s.items),
    async setStage(itemId, stage) { s.items.find(i => i.id === itemId).stage = stage;
      s.payments.forEach(p => { if (p.item_id === itemId && p.trigger_type === 'stage' && p.status === 'scheduled' && p.trigger_stage <= stage) { p.status = 'due'; p.due_date = new Date().toISOString().slice(0, 10); } }); save(); },
    async payments(f) { return ['admin', 'accounts'].includes(role()) ? copy(s.payments.filter(p => !f || !f.job_id || p.job_id === f.job_id)) : []; },
    async myPayments() { return s.user === 'u-sam' ? copy(s.payments.map(p => ({ ...p, job_name: 'GIC York House', item_ref: (s.items.find(i => i.id === p.item_id) || {}).ref, notes: undefined }))) : []; },
    async addPayment(p) { const row = { id: id(), status: 'scheduled', vat_rate: 20, notes: '', sort: 99, ...p }; if (row.trigger_type === 'order') { row.status = 'due'; row.due_date = row.due_date || new Date().toISOString().slice(0, 10); } s.payments.push(row); save(); },
    async updatePayment(pid, patch) { Object.assign(s.payments.find(p => p.id === pid), patch); save(); },
    async hours(f) { return copy(s.hours.filter(h => (!f.user_id || h.user_id === f.user_id) && (!f.job_id || h.job_id === f.job_id) && (!f.since || h.work_date >= f.since) && (!f.until || h.work_date <= f.until))
      .sort((a, b) => b.work_date.localeCompare(a.work_date) || b.created_at.localeCompare(a.created_at)).slice(0, f.limit || 200)); },
    async addHours(h) { s.hours.push({ id: id(), user_id: s.user, created_at: now(), note: '', ...h }); save(); },
    async deleteHours(hid) { s.hours = s.hours.filter(h => h.id !== hid); save(); },
    materials: async () => copy(s.materials),
    async orders(f) { return copy(s.orders.filter(o => (!f.requested_by || o.requested_by === f.requested_by) && (!f.status || o.status === f.status)).sort((a, b) => b.created_at.localeCompare(a.created_at))); },
    async addOrder(o, lines) { const oid = id(); s.orders.push({ id: oid, requested_by: s.user, status: 'requested', created_at: now(), updated_at: now(), note: '', ...o, order_lines: lines.map(l => ({ id: id(), order_id: oid, ...l })) }); save(); },
    async setOrderStatus(oid, status) { const o = s.orders.find(x => x.id === oid); o.status = status; o.approved_by = s.user; o.updated_at = now(); save(); },
    async issues(f) { return copy(s.issues.filter(i => (!f.job_id || i.job_id === f.job_id) && (!f.open || i.status !== 'closed') && (role() !== 'client' || i.client_visible)).sort((a, b) => b.created_at.localeCompare(a.created_at))); },
    async addIssue(i, file) { if (file) i.photo_path = await this.upload(file); s.issues.push({ id: id(), raised_by: s.user, status: 'open', created_at: now(), detail: '', client_visible: false, ...i }); save(); },
    async setIssueStatus(iid, status) { s.issues.find(i => i.id === iid).status = status; save(); },
    async updates(jobId) { return copy(s.updates.filter(u => u.job_id === jobId && (role() !== 'client' || u.client_visible)).sort((a, b) => b.created_at.localeCompare(a.created_at))); },
    async addUpdate(u, file) { if (file) u.photo_path = await this.upload(file); s.updates.push({ id: id(), created_at: now(), created_by: s.user, client_visible: true, ...u }); save(); },
    async documents(jobId) { return canSee(jobId) ? copy((s.documents || []).filter(x => x.job_id === jobId && (role() !== 'client' || x.client_visible)).sort((a, b) => a.sort - b.sort)) : []; },
    async queries(jobId) { return canSee(jobId) ? copy((s.queries || []).filter(q => q.job_id === jobId).sort((a, b) => a.sort - b.sort)) : []; },
    async answerQuery(qid, response) { const q = s.queries.find(x => x.id === qid); Object.assign(q, { response, status: 'answered', answered_by: s.user, answered_at: now() });
      s.updates.push({ id: id(), job_id: q.job_id, item_id: q.item_id, body: `${(people.find(p => p.id === s.user) || {}).full_name || 'Client'} answered ${q.ref} (${q.topic}): ${response}`, client_visible: false, created_at: now(), created_by: s.user }); save(); },
    async timeOff(f) { return copy((s.timeoff || []).filter(t => t.status !== 'cancelled' && (!f.since || t.end_date >= f.since) && (!f.until || t.start_date <= f.until) && (!f.user_id || t.user_id === f.user_id)).sort((a, b) => a.start_date.localeCompare(b.start_date))); },
    async addTimeOff(t) { s.timeoff = s.timeoff || []; const admin = role() === 'admin';
      s.timeoff.push({ id: id(), part: 'full', note: '', reason: '', created_at: now(), ...t, status: t.kind === 'leave' ? 'booked' : (admin && t.status === 'agreed' ? 'agreed' : 'offered') }); save(); },
    async setTimeOffStatus(tid, status) { const t = (s.timeoff || []).find(x => x.id === tid); if (t) t.status = status; save(); },
    async deleteTimeOff(tid) { s.timeoff = (s.timeoff || []).filter(x => x.id !== tid); save(); },
    async tasks(f) { return copy((s.tasks || []).filter(t => !f || !f.assignee || t.assignee === f.assignee).sort((a, b) => a.due.localeCompare(b.due))); },
    async updateTask(tid, patch) { Object.assign(s.tasks.find(t => t.id === tid), patch); save(); },
    upload: file => new Promise(res => { const r = new FileReader(); r.onload = () => { const k = 'p' + id(); s.photos[k] = r.result; save(); res(k); }; r.readAsDataURL(file); }),
    photoUrl: async path => s.photos[path] || ''
  };
}

// Sample of the order sheet, shown only in demo mode when the real sheet can't be reached.
const DEMO_SHEET = [{"job": "051", "jobName": "GIC York House", "item": "MR MDF 18mm 2440x1220", "qty": 6, "unit": "sheets", "type": "order", "note": "B58 carcass and substrate", "section": "Boards"}, {"job": "051", "jobName": "GIC York House", "item": "6mm bendy MDF", "qty": 2, "unit": "sheets", "type": "order", "note": "B58 curved ends, 2 layers", "section": "Boards"}, {"job": "051", "jobName": "GIC York House", "item": "Tiomos 155 deg half overlay hinges + plates", "qty": 12, "unit": "each", "type": "order", "note": "B58 stone doors", "section": "Hardware"}, {"job": "051", "jobName": "GIC York House", "item": "M4 brass spreading sleeves", "qty": 48, "unit": "each", "type": "check", "note": "Häfele 051.45.004", "section": "Hardware"}, {"job": "051", "jobName": "GIC York House", "item": "Lamello Clamex P-14", "qty": 40, "unit": "pairs", "type": "stock", "note": "", "section": "Fixings"}, {"job": "051", "jobName": "GIC York House", "item": "Waterborne PU lacquer, 5% sheen FR", "qty": 0, "unit": "L", "type": "check", "note": "Enter litres if short", "section": "Finishing"}, {"job": "044", "jobName": "Broomfield Ride", "item": "Oak veneered board 19mm, 2440x1220, quarter cut book matched", "qty": 11, "unit": "sheets", "type": "order", "note": "Nested on 11 sheets (R00_04)", "section": "Boards"}, {"job": "044", "jobName": "Broomfield Ride", "item": "MR MDF 18mm, 2440x1220", "qty": 2, "unit": "sheets", "type": "check", "note": "Back frame and plinths", "section": "Boards"}, {"job": "044", "jobName": "Broomfield Ride", "item": "Blum TIP-ON for doors + adapter plate, black", "qty": 6, "unit": "each", "type": "order", "note": "One per door", "section": "Hardware"}, {"job": "044", "jobName": "Broomfield Ride", "item": "Shelf studs 5mm", "qty": 16, "unit": "each", "type": "check", "note": "4 adjustable shelves x 4", "section": "Hardware"}, {"job": "044", "jobName": "Broomfield Ride", "item": "Lamello Tenso P-14", "qty": 120, "unit": "pairs", "type": "stock", "note": "", "section": "Fixings"}, {"job": "STOCK", "jobName": "Workshop stock", "item": "Booth floor filters", "qty": 1, "unit": "pack", "type": "stock", "note": "", "section": "Spray booth"}, {"job": "STOCK", "jobName": "Workshop stock", "item": "PPS cups, lids and liners", "qty": 1, "unit": "pack", "type": "stock", "note": "", "section": "Spray consumables"}, {"job": "STOCK", "jobName": "Workshop stock", "item": "Sanding discs 180 grit", "qty": 1, "unit": "box", "type": "stock", "note": "", "section": "Abrasives"}, {"job": "STOCK", "jobName": "Workshop stock", "item": "Lamello Clamex P-14 box", "qty": 1, "unit": "box of 300", "type": "stock", "note": "", "section": "Fixings"}, {"job": "STOCK", "jobName": "Workshop stock", "item": "Screws 4x30", "qty": 1, "unit": "box of 200", "type": "stock", "note": "", "section": "Fixings"}];

const CFG = window.ELITE_CONFIG || {};
const DB = (CFG.SUPABASE_URL && CFG.SUPABASE_ANON_KEY && window.supabase) ? makeSupabaseDB(CFG.SUPABASE_URL, CFG.SUPABASE_ANON_KEY) : makeDemoDB();
