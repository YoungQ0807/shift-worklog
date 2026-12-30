'use strict';
/* ===== 列表、曲线、报警记录、报表、设置 ===== */
(() => {
  const A = APP, { h, t } = A;
  const srcName = c => A.meta.sources.find(s => s.code === c)?.name || t('source', { x: c });
  const select = (opts, val, fn, more = {}) => h('select', { ...more, onchange: e => fn(e.target.value) }, opts.map(([k, l]) => h('option', { value: k, selected: k === val }, l)));

  // ---- 列表 ----
  const L = { q: '', src: '', bad: false, off: false, sel: new Set(), selOff: new Set() }; // off = 看停用的点，勾选另记一份
  const picked = () => L.off ? L.selOff : L.sel;
  A.pages.list = v => {
    let limit = 200, rows = new Map();
    const count = h('span', { class: 'muted' }), body = h('tbody'), more = h('button', { onclick: () => { limit += 200; build(); } }, t('loadMore')), trend = h('button', { class: 'primary', onclick: () => { if (picked().size > 8) A.toast(t('max8')); else A.go('trend', [...picked()]); } }), offBtn = h('button', { onclick: () => setActive().catch(A.fail) });
    const all = h('input', { type: 'checkbox', 'aria-label': t('pickAll'), title: t('pickAll'), onchange: e => { for (const id of rows.keys()) picked()[e.target.checked ? 'add' : 'delete'](id); build(); } });
    const q = h('input', { type: 'search', placeholder: t('search'), 'aria-label': t('search'), value: L.q, oninput: e => { L.q = e.target.value; limit = 200; build(); } });
    const head = [!A.offline && all, t('comment'), t('tag'), t('value'), t('quality'), t('time'), t('sources'), A.meta.can_edit && ''].filter(x => x !== false);
    v.append(h('div', { class: 'row gap' }, q, select([['', t('all')], ...A.meta.sources.map(s => [s.code, srcName(s.code)])], L.src, x => { L.src = x; build(); }, { 'aria-label': t('sources') }), h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: L.bad, onchange: e => { L.bad = e.target.checked; build(); } }), t('onlyBad')), !A.offline && h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: L.off, onchange: e => { L.off = e.target.checked; limit = 200; build(); } }), t('showOff')), count, h('span', { class: 'grow' }), !A.offline && h('button', { onclick: () => A.vars.save(match()) }, t('vExport')), A.meta.can_edit && !A.offline && [h('button', { onclick: () => A.vars.open(() => { if (body.isConnected) build(); }) }, t('vImport')), offBtn], !A.offline && trend),
      h('div', { class: 'scroll' }, h('table', {}, h('thead', {}, h('tr', {}, head.map((x, i) => h('th', { class: x === t('value') ? 'num' : '' }, x)))), body)), h('div', { class: 'row', style: 'margin-top:10px' }, more));
    const problem = n => !n.fresh || n.over || n.out;
    const match = () => { const k = L.q.trim().toLowerCase(); return pool().filter(p => (!L.src || p.source === L.src) && (!k || [p.item_id, p.alias, p.name_zh, p.name_sr, p.name_en].some(s => s && s.toLowerCase().includes(k))) && (L.off || !L.bad || problem(A.now(p.id)))); };
    const pool = () => A.points.filter(p => L.off ? !p.active && !p.source_deleted : A.usable(p));
    const shownSel = () => [...rows.keys()].filter(id => picked().has(id)); // 停用、恢复只管表格里看得见的
    const showSel = () => {
      const s = picked(), ids = [...rows.keys()]; trend.textContent = t('showSel', { x: s.size }); trend.disabled = !s.size; offBtn.disabled = !shownSel().length; offBtn.textContent = t(L.off ? 'turnOn' : 'turnOff');
      all.checked = ids.length > 0 && ids.every(id => s.has(id)); all.indeterminate = !all.checked && ids.some(id => s.has(id));
    };
    /** 停用 / 恢复勾选的点：停用后不显示、不记录、不报警，历史还在 */
    async function setActive() {
      const on = L.off, s = picked(), ids = shownSel(); if (!ids.length) return;
      if (!on && !await A.ask(t('turnOffAsk', { x: ids.length }), t('turnOff'), true)) return;
      await A.call('/points', { method: 'PUT', slow: true, body: ids.map(id => ({ id, active: on })) }); ids.forEach(id => s.delete(id)); await A.loadPoints(); if (body.isConnected) build(); A.toast(t('saved'));
    }
    function build() {
      const m = match(); rows = new Map(); count.textContent = t('shown', { a: Math.min(limit, m.length), b: pool().length }); more.hidden = m.length <= limit;
      body.replaceChildren(...m.slice(0, limit).map(p => {
        const c = { val: h('td', { class: 'num' }), q: h('td'), at: h('td', { class: 'nw' }) };
        c.tr = h('tr', {}, !A.offline && h('td', {}, h('input', { type: 'checkbox', 'aria-label': A.pname(p), checked: picked().has(p.id), onchange: e => { picked()[e.target.checked ? 'add' : 'delete'](p.id); showSel(); } })), h('td', {}, A.name(p)), h('td', { class: 'tagcode' }, p.item_id), c.val, c.q, c.at, h('td', { class: 'nw' }, srcName(p.source)), A.meta.can_edit && h('td', {}, h('button', { onclick: () => editPoint(p, build) }, t('editR'))));
        rows.set(p.id, c); return c.tr;
      })); fill(); showSel();
    }
    function fill() { for (const [id, c] of rows) { const n = A.now(id), k = n.q == null ? 'none' : !n.fresh && n.good ? 'none' : n.good ? 'good' : (n.q & 192) === 64 ? 'unc' : 'bad', lim = n.over || n.out, key = [n.v, n.q, n.at, k, n.over, n.out].join(); if (c.key === key) continue; c.key = key; c.val.textContent = n.fresh || n.v == null ? A.fmt(n.v, n.p) : `(${A.fmt(n.v, n.p)})`; c.tr.className = n.fresh ? '' : 'bad'; c.q.replaceChildren(h('span', { class: 'pill ' + (n.over ? 'bad' : lim ? 'warn' : { good: 'good', bad: 'bad', unc: 'warn', none: '' }[k]) }, lim ? t('e_' + lim) : k === 'none' && n.q != null ? t('st_stale') : t('q_' + k))); c.at.textContent = A.time(n.at); } }
    build(); A.onPoints = build; A.onLive = () => { if (L.bad && !L.off) { const now = match().slice(0, limit).map(p => p.id).join(); if (now !== [...rows.keys()].join()) { build(); return; } } fill(); };
  };
  function editPoint(p, done) {
    const o = { ...p }, id = k => 'pt_' + k, lab = k => h('label', { htmlFor: id(k) }, t({ name_zh: 'cZh', name_sr: 'cSr', name_en: 'cEn' }[k] || k)), inp = (k, more = {}) => [lab(k), h('input', { id: id(k), value: o[k] ?? '', maxLength: 120, ...more, oninput: e => { o[k] = e.target.value.trim(); } })], nmb = (k, more = {}) => [lab(k), A.number(o[k], x => { o[k] = x; }, { id: id(k), ...more })];
    /** 界限 + 持续多少秒才报警 */
    const lim = k => { const [l, box] = nmb(k); return [l, h('div', { class: 'limitRow' }, box, h('span', {}, t('lasting')), A.number(o[k + '_delay'] ?? 5, x => { o[k + '_delay'] = x; }, { class: 'sec', min: 0, max: 3600, int: true, required: true, 'aria-label': `${t(k)} · ${t('lasting')} ${t('secThen')}` }), h('span', {}, t('secThen')))]; };
    const err = h('div', { class: 'err' }), NM = ['name_zh', 'name_sr', 'name_en'], again = h('input', { type: 'checkbox', checked: NM.some(k => p[k]) }); /* 打开时没有备注就不清空别的语言，可能刚有人填了 */
    const box = h('div', {}, h('p', { class: 'muted tagcode', style: 'margin-bottom:10px' }, p.item_id), h('div', { class: 'form' }, h('span'), h('p', { class: 'muted' }, t('cHint')), inp('name_zh'), inp('name_sr'), inp('name_en'), NM.some(k => p[k]) && [h('span'), h('label', { class: 'check' }, again, t('cAgain'))], inp('unit', { maxLength: 30 }), p.kind !== 'bool' && [...nmb('decimals', { min: 0, max: 6, int: true, required: true }), ...lim('lo'), ...lim('hi'), h('span'), h('p', { class: 'muted' }, t('delayHint')), h('span'), h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: o.alarm, onchange: e => { o.alarm = e.target.checked; } }), t('alarmOn'))]), err);
    A.dialog(t('editPoint'), box, [[t('cancel'), '', null], [t('save'), 'primary', async () => {
        err.textContent = ''; if (!A.valid(box)) return false;
        const ch = { id: p.id }; for (const k of ['name_zh', 'name_sr', 'name_en', 'unit', 'decimals', 'lo', 'hi', 'lo_delay', 'hi_delay', 'alarm']) if ((o[k] ?? null) !== (p[k] ?? null)) ch[k] = o[k] ?? null;
        const mine = NM.filter(k => k in ch), redo = again.checked && mine.length === 1 && ch[mine[0]];
        if (redo) { await A.loadPoints(); if (NM.some(k => A.byId.get(p.id)?.[k] !== p[k])) { err.textContent = t('cChanged'); done(); return false; } } // 要清空另外两种，先看有没有人刚改过
        if (redo) for (const k of NM) if (k !== mine[0]) ch[k] = ''; // 空着的由服务器翻译
        const lims = 'lo' in ch || 'hi' in ch || 'alarm' in ch; // 以前存的界限不合规矩，也不挡着改名称
        if (lims && o.lo != null && o.hi != null && o.lo >= o.hi) { err.textContent = t('x_lohi'); return false; }
        if (lims && p.kind !== 'bool' && o.alarm && o.lo == null && o.hi == null) { err.textContent = t('x_nolimit'); return false; }
        if (Object.keys(ch).length > 1) { await A.call('/points', { method: 'PUT', slow: true, body: [ch] }); await A.loadPoints(); done(); A.toast(t('saved')); }
      }]]);
  }

  // ---- 曲线 ----
  const T = { ids: [], span: 3600e3, start: null, end: null, follow: true, group: null };
  // 曲线组和上次看的点跟账号走，换电脑也一样
  let groups = [], lastSaved = '', lastTimer = 0;
  const lastBody = () => ({ point_ids: T.ids, span: T.span / 1000 });
  let lastBusy = false;
  /** 一次只发一个，发完再看有没有更新的；失败 10 秒后再试 */
  async function saveLast() {
    clearTimeout(lastTimer); lastTimer = 0; if (lastBusy) return; lastBusy = true;
    try { for (let s; (s = JSON.stringify(lastBody())) !== lastSaved;) { await A.call('/trend-groups/last', { method: 'PUT', keepalive: true, body: JSON.parse(s) }); lastSaved = s; } }
    catch (e) { if (e.status !== 403 && e.status !== 401) lastTimer = setTimeout(saveLast, 10000); } finally { lastBusy = false; }
  }
  const saveSoon = () => { clearTimeout(lastTimer); lastTimer = setTimeout(saveLast, 1000); };
  addEventListener('pagehide', () => { if (lastTimer) saveLast(); });
  /** 打开页面时读一次；读不到不挡着看数据 */
  A.loadGroups = async () => {
    try { const r = await A.call('/trend-groups'); groups = r.groups; if (r.last) { T.ids = r.last.point_ids.filter(i => A.byId.has(i)); T.span = r.last.span * 1000; L.sel = new Set(T.ids.filter(i => A.usable(A.byId.get(i)))); } lastSaved = JSON.stringify(lastBody()); } catch { /* 下次打开再读 */ }
  };
  const SPANS = [['h1', 3600e3], ['h8', 8 * 3600e3], ['h24', 86400e3], ['d7', 7 * 86400e3], ['d30', 30 * 86400e3]];
  A.pages.trend = async (v, ids, here) => {
    if (ids) { T.ids = ids.slice(0, 8); T.group = null; } T.ids = T.ids.filter(i => A.byId.has(i));
    const lanes = h('div'), chips = h('div', { class: 'chips' }), info = h('span', { class: 'muted' }), view = { start: 0, end: 0, hover: null }; let cur = [], seq = 0, lastAt = 0;
    const local = ms => { const d = new Date(ms - new Date(ms).getTimezoneOffset() * 60000); return d.toISOString().slice(0, 16); };
    const from = h('input', { type: 'datetime-local', 'aria-label': t('from') }), to = h('input', { type: 'datetime-local', 'aria-label': t('to') });
    const spans = SPANS.map(([k, ms]) => h('button', { onclick: () => { T.span = ms; T.follow = true; saveSoon(); load(); } }, t(k)));
    const add = A.picker(null, id => { if (id == null || T.ids.includes(id)) return; if (T.ids.length >= 8) { A.toast(t('max8')); return; } setIds([...T.ids, id]); }, { clear: true, all: true, placeholder: t('addPoint'), label: t('addPoint') }); // 已删来源的历史也能查
    const setIds = x => { T.ids = x; L.sel = new Set(x.filter(i => A.usable(A.byId.get(i)))); saveSoon(); load(); };
    // ---- 曲线组 ----
    let boxKey = ''; const box = h('div', { class: 'row gap' }), group = () => groups.find(g => g.id === T.group);
    function drawGroups() {
      if (!group()) T.group = null; const g = group(), same = g && g.span * 1000 === T.span && g.point_ids.join() === T.ids.join();
      const key = JSON.stringify([groups, T.group, T.ids, T.span]); if (key === boxKey) return; boxKey = key; // 自动刷新时不重画，免得正在点的下拉框被关掉
      box.replaceChildren(h('b', {}, t('groups')), select([['', t(groups.length ? 'pickGroup' : 'noGroups')], ...groups.map(x => [String(x.id), x.name])], String(T.group ?? ''), x => {
        const n = groups.find(y => String(y.id) === x); T.group = n?.id ?? null; if (!n) { drawGroups(); return; }
        T.span = n.span * 1000; T.follow = true; setIds(n.point_ids.filter(i => A.byId.has(i)));
      }, { 'aria-label': t('groups'), class: 'groupPick', disabled: !groups.length }),
      h('button', { disabled: !T.ids.length, onclick: () => groupForm() }, t('groupNew')), h('button', { disabled: !g || same || !T.ids.length, onclick: () => putGroup(g, g.name).then(() => A.toast(t('saved'))).catch(A.fail) }, t('groupUpdate')),
      h('button', { disabled: !g, onclick: () => groupForm(g) }, t('rename')), h('button', { class: 'danger', disabled: !g, onclick: () => delGroup(g).catch(A.fail) }, t('del')));
    }
    const sortGroups = () => { groups.sort((a, b) => a.name.localeCompare(b.name, A.locale())); if (here()) drawGroups(); };
    async function putGroup(g, name, body = lastBody()) { const was = T.group, r = await A.call('/trend-groups' + (g ? '/' + g.id : ''), { method: g ? 'PUT' : 'POST', body: { ...body, name } }); groups = [...groups.filter(x => x.id !== r.id), r]; if (T.group === was) T.group = r.id; sortGroups(); }
    async function delGroup(g) { if (!await A.ask(t('delGroup', { x: g.name }), t('del'), true)) return; await A.call('/trend-groups/' + g.id, { method: 'DELETE' }); groups = groups.filter(x => x.id !== g.id); sortGroups(); }
    /** 存成新组，或只改名（不动组里的点） */
    function groupForm(g) {
      const err = h('div', { class: 'err' }), name = h('input', { value: g?.name || '', maxLength: 60, 'aria-label': t('name'), style: 'width:100%', placeholder: t('groupHint') }); let d;
      const save = async () => { err.textContent = ''; const n = name.value.trim(); if (!n) { err.textContent = t('needName'); return false; } try { await putGroup(g, n, g ? {} : undefined); A.toast(t('saved')); } catch (e) { err.textContent = e.message; return false; } };
      d = A.dialog(t(g ? 'rename' : 'groupNew'), h('div', {}, name, err), [[t('cancel'), '', null], [t('save'), 'primary', save]]);
      name.onkeydown = e => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); d.querySelector('.foot .primary').click(); } }; name.focus();
    }
    const csvBtn = h('button', { disabled: true, onclick: () => csv().catch(A.fail) }, t('csv'));
    v.append(box, h('div', { class: 'row gap' }, add, spans, h('span', { class: 'row' }, from, '–', to, h('button', { onclick: () => { const a = new Date(from.value).getTime(), b = new Date(to.value).getTime(); if (!(a < b)) { A.toast(t('badRange')); return; } T.start = a; T.end = b; T.follow = false; load(); } }, t('show'))), h('span', { class: 'grow' }), info, csvBtn), h('div', { class: 'gap row' }, chips), lanes);
    let got = null; // 屏幕上这份曲线的点、时间和步长，导出就用它
    async function csv() { if (!got) return; const r = await A.call(`/export.csv?points=${got.ids}&start=${Math.round(got.start)}&end=${Math.round(got.end)}&step=${got.step}`, { raw: true, slow: true }); A.download(`WinCC_${A.stamp()}.csv`, await r.blob()); }
    async function load() {
      const my = ++seq; lastAt = Date.now(); drawGroups(); spans.forEach((b, i) => b.classList.toggle('on', T.follow && SPANS[i][1] === T.span));
      const end = T.follow ? (A.live.now || Date.now()) : T.end, start = T.follow ? end - T.span : T.start; if (document.activeElement !== from && document.activeElement !== to) { from.value = local(start); to.value = local(end); }
      chips.replaceChildren(...T.ids.map(id => h('span', { class: 'chip' }, A.name(A.byId.get(id)), h('button', { 'aria-label': t('del') + ' ' + A.name(A.byId.get(id)), onclick: () => setIds(T.ids.filter(x => x !== id)) }, '×'))));
      const want = [T.ids, T.follow ? T.span : [T.start, T.end]].join('|'); if (got?.key !== want) { got = null; csvBtn.disabled = true; }
      if (!T.ids.length) { cur = []; info.textContent = ''; lanes.replaceChildren(h('div', { class: 'empty' }, t('noTrend'))); view.start = start; view.end = end; return; }
      let r; try { r = await A.call(`/trend?points=${T.ids}&start=${Math.round(start)}&end=${Math.round(end)}&max=1500`); } catch (e) { if (my === seq && here()) A.fail(e); return; }
      if (my !== seq || !here()) return; view.start = start; view.end = end; const step = r.step; got = { key: want, ids: T.ids.join(), start, end, step }; csvBtn.disabled = false;
      info.textContent = r.step < 60 ? t('stepS', { x: r.step }) : r.step < 3600 ? t('stepM', { x: r.step / 60 }) : t('stepH', { x: r.step / 3600 });
      if (cur.map(c => c.id).join() !== T.ids.join()) { cur = T.ids.map(lane); lanes.replaceChildren(...cur.map(c => c.box)); }
      for (const c of cur) c.series = r.series.find(s => s.id === c.id) || { t: [], avg: [], min: [], max: [] }; paint();
    }
    function lane(id) {
      const p = A.byId.get(id), read = h('span', { class: 'read' }), canvas = h('canvas', { role: 'img', 'aria-label': A.pname(p) });
      const c = { id, p, read, canvas, bool: p.kind === 'bool', lo: p.lo, hi: p.hi, loName: t('lo'), hiName: t('hi'), empty: t('noData'), fmt: x => A.fmt(x, p, false), series: { t: [], avg: [], min: [], max: [] } };
      canvas.onpointermove = e => { view.hover = CHART.timeAt(canvas, e, view); paint(); }; canvas.onpointerleave = () => { view.hover = null; paint(); };
      c.box = h('div', { class: 'lane' }, h('div', { class: 'laneHead' }, h('b', {}, A.name(p)), h('span', { class: 'muted' }, [p.unit, srcName(p.source)].filter(Boolean).join(' · ')), h('span', { class: 'grow' }), read), canvas); return c;
    }
    function paint() {
      for (const c of cur) {
        CHART.draw(c, view, A.locale()); const s = c.series; let i = view.hover != null && s.t.length ? CHART.near(s.t, view.hover) : -1; if (i < 0) for (i = s.t.length - 1; i >= 0 && s.avg[i] == null; i--);
        c.read.textContent = i < 0 ? '' : `${A.time(s.t[i])}   ` + (s.avg[i] == null ? t('noData') : c.bool ? (s.avg[i] > 0 && s.avg[i] < 1 ? `${t('onT')} ${A.pct(s.avg[i])}` : A.fmt(s.avg[i], c.p)) : got?.step !== 1 ? `${t('avg')} ${A.fmt(s.avg[i], c.p)}   ${t('min')} ${c.fmt(s.min[i])}   ${t('max')} ${c.fmt(s.max[i])}` : A.fmt(s.avg[i], c.p));
      }
    }
    const ro = new ResizeObserver(paint); ro.observe(lanes); A.cleanup = () => { ro.disconnect(); if (lastTimer) saveLast(); }; A.onPoints = () => { T.ids = T.ids.filter(i => A.byId.has(i)); cur = []; load(); };
    A.onLive = () => { if (T.follow && T.ids.length && view.hover == null && Date.now() - lastAt > Math.max(5000, T.span / 720)) load(); };
    if (ids) saveSoon();
    await load();
  };

  // ---- 报警记录 ----
  // 三页：WinCC 当前故障、故障历史、本系统的超限和断线。没接 WinCC 故障消息时先看后一页
  let evTab = null;
  A.pages.events = async (v, arg, here) => {
    if (arg) evTab = arg; const F = A.faults, tab = evTab || (F.used() ? 'now' : 'own'), KEYS = ['now', 'hist', 'own'], box = h('div'); let stop = null, turn = 0;
    const btns = KEYS.map(k => h('button', { role: 'tab', type: 'button', onclick: () => pick(k) }, t('ev_' + k)));
    async function pick(k, first) {
      stop?.(); stop = null; if (!first) evTab = k; const mine = ++turn; btns.forEach((b, i) => { b.setAttribute('aria-selected', String(KEYS[i] === k)); b.tabIndex = KEYS[i] === k ? 0 : -1; }); box.replaceChildren();
      const ok = () => here() && mine === turn;
      if (k === 'now') { if (F.used()) stop = F.now(box); else { box.append(h('div', { class: 'empty' }, t('fNone'))); const wait = F.onLive = () => { if (F.used()) pick('now', first); }; stop = () => { if (F.onLive === wait) F.onLive = null; }; } } else if (k === 'hist') stop = F.history(box, ok); else try { await own(box, ok); } catch (e) { if (ok()) box.replaceChildren(h('div', { class: 'empty' }, t('failed', { x: e.message }), h('div', { class: 'row' }, h('button', { onclick: () => pick(k) }, t('retry'))))); }
    }
    v.append(h('div', { class: 'pnTabs', role: 'tablist', onkeydown: e => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!d) return; e.preventDefault(); const i = (btns.indexOf(document.activeElement) + d + 3) % 3; pick(KEYS[i]); btns[i].focus(); } }, btns), box);
    A.cleanup = () => { turn++; stop?.(); }; await pick(tab, true);
  };
  async function own(v, here) {
    const rows = await A.call('/events?limit=200'); if (!here()) return;
    if (A.meta.is_admin) v.append(h('div', { class: 'row gap' }, h('button', { onclick: () => A.go('settings', 'bots') }, t('botsBtn'))));
    if (!rows.length) { v.append(h('div', { class: 'empty' }, t('noEvents'))); return; }
    v.append(h('div', { class: 'scroll' }, h('table', {}, h('thead', {}, h('tr', {}, [t('time'), t('event'), t('name'), t('value'), t('limit'), t('lasted')].map((x, i) => h('th', { class: i > 2 ? 'num' : '' }, x)))), h('tbody', {}, rows.map(e => { const p = A.byId.get(e.point_id); return h('tr', {}, h('td', { class: 'nw' }, A.time(e.at)), h('td', {}, h('span', { class: 'pill ' + (['online', 'normal'].includes(e.kind) ? 'good' : 'bad') }, t('e_' + e.kind))), h('td', {}, p ? A.pname(p) : srcName(e.source)), h('td', { class: 'num' }, e.value == null ? '' : A.fmt(e.value, p)), h('td', { class: 'num' }, e.limit == null ? '' : A.fmt(e.limit, p)), h('td', { class: 'num' }, e.duration_s == null ? '' : t('nSec', { x: e.duration_s }))); })))));
  }

  // ---- 报表 ----
  A.pages.reports = async (v, _, here) => {
    let { rev, items: list } = await A.call('/reports'); if (!here()) return; const edit = A.meta.can_edit;
    const put = async next => { ({ rev, items: list } = await A.call('/reports', { method: 'PUT', body: { rev, items: next } })); A.toast(t('saved')); if (here()) draw(); };
    const draw = () => v.replaceChildren(...[!A.meta.feishu_ready && h('p', { class: 'muted' }, t('noFeishu')), edit && h('div', { class: 'row gap' }, h('button', { class: 'primary', onclick: () => form(null) }, t('newReport'))), !list.length && h('div', { class: 'empty' }, t('noReports')),
      ...list.map(r => h('div', { class: 'card' }, h('div', { class: 'row' }, h('b', { class: 'grow' }, r.name), h('span', { class: 'pill ' + (r.enabled ? 'good' : '') }, t(r.enabled ? 'enabled' : 'offT')), h('span', { class: 'muted' }, `${t('k_' + r.kind)} · ${r.kind === 'shift' ? t('afterShift') : r.time} · ${t('nPts', { x: r.point_ids.length })}${r.feishu ? ' · ' + t('toFeishu') : ''}${r.ai ? ' · AI' : ''}`)),
        h('div', { class: 'row', style: 'margin-top:8px' }, h('button', { onclick: () => preview(r).catch(A.fail) }, t('preview')), edit && [h('button', { disabled: !A.meta.feishu_ready, onclick: async () => { if (await A.ask(t('sendAsk', { x: r.name }), t('sendNow'))) try { await A.call(`/reports/${r.id}/send`, { method: 'POST', signal: AbortSignal.timeout(r.ai ? 520000 : 60000) }); A.toast(t('sent')); } catch (e) { A.fail(e); } } }, t('sendNow')), h('button', { onclick: () => form(r) }, t('editR')), h('button', { class: 'danger', onclick: async () => { if (await A.ask(t('delReport', { x: r.name }), t('del'), true)) put(list.filter(x => x !== r)).catch(A.fail); } }, t('del'))])))].filter(Boolean));
    async function preview(r) {
      const d = await A.call(`/reports/${r.id}/preview`, { slow: true }), pt = x => A.byId.get(x.point_id) || { kind: x.kind, unit: x.unit };
      const columns = ['name', 'arrivalRate', 'validRate', 'reportQuality', 'avg', 'min', 'max', 'last', 'runH', 'starts'];
      const num = value => h('td', { class: 'num' }, value);
      const rows = d.rows.map(x => {
        const reason = x.quality_status === 'mixed' ? [t('reportQ_missing'), t('reportQ_bad')].join(' · ') : t('reportQ_' + x.quality_status);
        const status = x.analysis_allowed ? reason : t('insufficient') + ' · ' + reason;
        const sw = x.kind === 'bool';
        return h('tr', {}, h('td', {}, x.name), num(A.pct(x.arrival_rate)), num(A.pct(x.valid_rate)),
          h('td', { style: 'white-space:normal;min-width:12em' }, h('span', { class: x.analysis_allowed ? '' : 'pill warn', style: 'white-space:normal;display:inline' }, status)),
          [x.avg, x.min, x.max].map(n => num(sw ? '' : A.fmt(n, pt(x)))), num(A.fmt(x.last, pt(x))),
          num(sw ? x.run_hours?.toLocaleString(A.locale(), { maximumFractionDigits: 1 }) ?? '—' : ''),
          num(sw ? x.starts ?? '—' : ''));
      });
      const box = h('div', {}, h('p', { class: 'muted', style: 'margin-bottom:8px' }, `${A.time(d.start)} – ${A.time(d.end)}`),
        h('div', { class: 'scroll' }, h('table', {}, h('thead', {}, h('tr', {}, columns.map(k =>
          h('th', { style: 'white-space:normal' }, t(k))))), h('tbody', {}, rows))));
      const out = h('div', { class: 'aiOut' }), go = h('button', { disabled: !A.meta.ai_ready, onclick: async () => {
        go.disabled = true; out.replaceChildren(h('p', { class: 'muted' }, t('aiBusy')));
        try { const a = await A.call(`/reports/${r.id}/ai`, { method: 'POST', signal: AbortSignal.timeout(260000) }); out.replaceChildren(h('b', {}, t('aiTitle')), h('p', {}, t('aiSkipped', { x: a.skipped })), a.summary && h('p', {}, a.summary), h('ul', {}, a.items.map(x => h('li', {}, x))), a.sent && h('details', {}, h('summary', {}, t('aiSent')), h('pre', {}, JSON.stringify(a.sent, null, 1)))); }
        catch { out.replaceChildren(h('p', { class: 'err' }, t('aiFail'))); } finally { go.disabled = false; }
      } }, t('aiTry'));
      if (edit) box.append(h('div', { class: 'row', style: 'margin-top:12px' }, go, h('span', { class: 'muted' }, t(A.meta.ai_ready ? 'aiHint' : 'noAi'))), out);
      A.dialog(d.title, box, [[t('close'), '', null]]).style.width = 'min(900px,96vw)';
    }
    function form(r) {
      const o = r ? structuredClone(r) : { name: '', kind: 'daily', time: '07:30', lang: A.code(), point_ids: [], feishu: A.meta.feishu_ready, enabled: true, ai: false }, chips = h('div', { class: 'chips' }), at = h('input', { type: 'time', value: o.time, onchange: e => { o.time = e.target.value; } });
      const show = () => chips.replaceChildren(...o.point_ids.map(id => h('span', { class: 'chip' }, A.name(A.byId.get(id)) || '#' + id, h('button', { type: 'button', 'aria-label': t('del'), onclick: () => { o.point_ids = o.point_ids.filter(x => x !== id); show(); } }, '×'))));
      const kind = () => { at.disabled = o.kind === 'shift'; }; const chk = (k, l) => [h('span'), h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: o[k], onchange: e => { o[k] = e.target.checked; } }), t(l))];
      A.dialog(t(r ? 'editR' : 'newReport'), h('div', { class: 'form' }, h('label', {}, t('name')), h('input', { value: o.name, maxLength: 80, 'aria-label': t('name'), oninput: e => { o.name = e.target.value.trim(); } }), h('label', {}, t('kind')), select(['shift', 'daily', 'weekly', 'monthly'].map(k => [k, t('k_' + k)]), o.kind, x => { o.kind = x; kind(); }, { 'aria-label': t('kind') }), h('label', {}, t('sendAt')), at, h('label', {}, t('lang')), select([['zh', '中文'], ['sr', 'Srpski'], ['en', 'English']], o.lang, x => { o.lang = x; }, { 'aria-label': t('lang') }), h('label', {}, t('points')), A.picker(null, id => { if (id != null && !o.point_ids.includes(id)) { o.point_ids.push(id); show(); } }, { clear: true, placeholder: t('addPoint') }), h('span'), chips, chk('feishu', 'toFeishu'), chk('ai', 'aiAdd'), h('span'), h('p', { class: 'muted' }, t('aiHint')), chk('enabled', 'enabled')),
        [[t('cancel'), '', null], [t('save'), 'primary', async () => { if (!o.name) { A.toast(t('needName')); return false; } if (!o.point_ids.length) { A.toast(t('needPoints')); return false; } await put(r ? list.map(x => x === r ? o : x) : [...list, o]); }]]); show(); kind();
    }
    draw();
  };

  // ---- 设置（管理员） ----
  const size = b => { if (b == null) return '—'; const g = b / 2 ** 30; return g >= 1 ? g.toLocaleString(A.locale(), { maximumFractionDigits: 1 }) + ' GB' : (b / 2 ** 20).toLocaleString(A.locale(), { maximumFractionDigits: 0 }) + ' MB'; };
  A.pages.settings = async (v, arg, here) => {
    const [old, bots0] = await Promise.all([A.call('/settings', { slow: true }), A.call('/bots')]); if (!here()) return; const o = structuredClone(old), src = h('tbody');
    const num = (k, min, max) => A.number(o[k], x => { o[k] = x; }, { id: 's_' + k, min, max, int: true, required: true }), row = (l, el) => [h('label', { htmlFor: el.id }, t(l)), el];
    /** 为什么没数据：每 5 秒问一次接收服务。只写已保存的来源 */
    let diag = [], diagBad = false; const diagRows = new Map(), WARN = ['disabled', 'no_key'];
    const diagRow = s => { if (!old.sources.some(x => x.code === s.code)) return null; const c = h('td', { colSpan: 6, class: 'diag' }); diagRows.set(s.code, c); return h('tr', { class: 'diagRow' }, c); };
    function fillDiag() {
      for (const [code, c] of diagRows) {
        const d = diag.find(x => x.code === code), r = d?.reason; if (diagBad || !d) { c.key = ''; c.replaceChildren(h('div', {}, diagBad ? t('dg_fail') : '')); continue; }
        const text = !r ? t('dg_ok', { x: A.time(d.last_at) }) : t('dg_' + r, { x: d.detail || '', c: code, i: saved(code)?.allowed_ip || '', p: old.port }), key = r + text; if (c.key === key) continue; c.key = key;
        c.replaceChildren(h('div', {}, h('span', { class: 'pill ' + (!r ? 'good' : WARN.includes(r) ? 'warn' : 'bad') }, t(!r ? 'dgGood' : WARN.includes(r) ? 'dgOff' : 'dgBad')), ' ', h('span', {}, text)));
      }
    }
    async function loadDiag() { if (document.hidden) return; try { const r = await A.call('/sources/diagnostics'); if (here()) { diag = r; diagBad = false; fillDiag(); } } catch (e) { if (!here()) return; if (e.status === 403) { A.meta.is_admin = false; A.go('flow'); return; } diag = []; diagBad = true; fillDiag(); } }
    const drawSrc = () => { diagRows.clear(); src.replaceChildren(...o.sources.flatMap(s => [srcRow(s), diagRow(s)]).filter(Boolean)); fillDiag(); };
    const srcRow = s => (h('tr', { class: saved(s.code) ? 'srcRow' : '' }, h('td', {}, h('b', {}, s.code)), h('td', {}, h('input', { value: s.name || '', maxLength: 60, 'aria-label': t('name'), onchange: e => { s.name = e.target.value.trim(); } })), h('td', {}, h('input', { value: s.allowed_ip || '', placeholder: '192.0.2.10', 'aria-label': t('allowedIp'), onchange: e => { s.allowed_ip = e.target.value.trim(); } })), h('td', { class: 'nw' }, h('span', { class: 'pill ' + (s.has_key ? 'good' : 'warn') }, t(s.has_key ? 'hasKey' : 'noKey')), ' ', h('button', { disabled: !old.sources.some(x => x.code === s.code), onclick: e => { const b = e.currentTarget; b.disabled = true; makeKey(s).catch(A.fail).finally(() => { b.disabled = false; }); } }, t('makeKey'))), h('td', {}, h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: s.enabled, onchange: e => { s.enabled = e.target.checked; } }), t('enabled'))), h('td', {}, h('button', { class: 'danger', 'aria-label': `${t('del')} ${s.code}`, onclick: () => delSrc(s).catch(A.fail) }, t('del')))));
    const saved = c => old.sources.find(x => x.code === c);
    async function delSrc(s) { if (saved(s.code) && !await A.ask(t('delSource', { x: srcName(s.code) }), t('del'), true)) return; o.sources = o.sources.filter(x => x !== s); drawSrc(); if (saved(s.code)) A.toast(t('needSave'), 5000); }
    /** 加来源：用过的代号不给新来源用（会和旧数据混在一起），只能「恢复」 */
    function addSrc() {
      const has = c => o.sources.some(s => s.code === c), back = [...old.sources.map(s => ({ ...s })), ...old.retired_sources].filter(s => !has(s.code)), free = [...'ABCDEFGHIJKLMNOPQRSTUVWXYZ'].find(c => !has(c) && !back.some(s => s.code === c));
      const put = s => { o.sources.push(s); o.sources.sort((a, b) => a.code < b.code ? -1 : 1); drawSrc(); }, fresh = () => put({ code: free, name: '', allowed_ip: '', enabled: true, has_key: false });
      if (!back.length) { if (free) fresh(); return; }
      let pick = back[0].code; const opts = [...back.map(s => [s.code, t('restoreSrc', { x: `${s.code}${s.name ? ' ' + s.name : ''}` })]), ...(free ? [['', t('newSrc', { x: free })]] : [])];
      A.dialog(t('addSource'), h('div', {}, select(opts, pick, x => { pick = x; }, { 'aria-label': t('addSource'), style: 'width:100%' }), h('p', { class: 'muted', style: 'margin-top:10px' }, t('restoreHint'))), [[t('cancel'), '', null], [t('ok'), 'primary', () => { const s = back.find(x => x.code === pick); if (s) put({ allowed_ip: '', enabled: true, has_key: false, ...s }); else fresh(); }]]);
    }
    async function makeKey(s) {
      if (s.has_key && !await A.ask(t('makeKeyAsk', { x: s.code }), t('makeKey'), true)) return; const { key } = await A.call(`/sources/${s.code}/key`, { method: 'POST' }); s.has_key = true; drawSrc();
      const box = h('input', { value: key, readOnly: true, class: 'tagcode', style: 'width:100%', onfocus: e => e.target.select(), 'aria-label': t('key') });
      A.dialog(`${t('key')} · ${srcName(s.code)}`, h('div', {}, h('p', { style: 'margin-bottom:10px' }, t('keyOnce')), box), [[t('copyKey'), '', async () => { box.select(); try { await navigator.clipboard.writeText(key); } catch { document.execCommand('copy'); } A.toast(t('copied')); return false; }], [t('close'), 'primary', null]]);
    }
    async function save() {
      const less = (k, a = o[k] || Infinity, b = old[k] || Infinity) => a < b; if (['sec_days', 'minute_days', 'hour_days', 'alarm_days'].some(k => less(k)) && !await A.ask(t('shorter'), t('save'), true)) return;
      const { usage, retired_sources, ...body } = o, restore_codes = o.sources.map(s => s.code).filter(c => old.retired_sources.some(x => x.code === c)); await A.call('/settings', { method: 'PUT', slow: true, body: { ...body, restore_codes, sources: o.sources.map(({ has_key, ...s }) => s) } }); A.meta = await A.call('/meta'); await A.loadPoints(); A.toast(t('saved')); if (here()) A.go('settings');
    }
    // 额外的飞书机器人：每次改动马上保存，和上面的「保存」无关
    let bots = bots0; const botCard = h('div', { class: 'card' }), KINDS = ['limit', 'offline', 'disk'];
    const putBots = async items => { bots = await A.call('/bots', { method: 'PUT', body: { rev: bots.rev, items } }); if (here()) drawBots(); A.toast(t('saved')); };
    const plain = ({ url_hint, has_secret, ...b }) => b, codes = b => b.sources.length ? b.sources.map(srcName).join(' / ') : t('allSrc');
    const drawBots = () => botCard.replaceChildren(h('h2', {}, t('bots')), h('p', { class: 'muted', style: 'margin-bottom:8px' }, t('botsHint')),
      ...(bots.items.length ? [h('div', { class: 'scroll' }, h('table', {}, h('tbody', {}, bots.items.map(b => h('tr', {}, h('td', {}, h('b', {}, b.name), h('br'), h('span', { class: 'muted' }, b.url_hint)), h('td', {}, h('span', { class: 'pill ' + (b.enabled ? 'good' : '') }, t(b.enabled ? 'enabled' : 'offT'))), h('td', { class: 'muted' }, `${codes(b)} · ${b.kinds.map(k => t('bk_' + k)).join(' / ')}`),
        h('td', { class: 'nw right' }, h('button', { onclick: e => { const x = e.currentTarget; x.disabled = true; A.call(`/bots/${b.id}/test`, { method: 'POST', slow: true }).then(() => A.toast(t('sent'))).catch(A.fail).finally(() => { x.disabled = false; }); } }, t('botTest')), ' ', h('button', { onclick: () => botForm(b) }, t('editR')), ' ', h('button', { class: 'danger', onclick: async () => { if (await A.ask(t('delBot', { x: b.name }), t('del'), true)) putBots(bots.items.filter(x => x !== b).map(plain)).catch(A.fail); } }, t('del'))))))))] : []),
      h('div', { class: 'row', style: 'margin-top:10px' }, h('button', { disabled: bots.items.length >= 10, onclick: () => botForm(null) }, t('addBot'))));
    function botForm(b) {
      const f = b ? structuredClone(plain(b)) : { name: '', enabled: true, lang: A.code(), sources: [], kinds: ['limit', 'offline'] }, err = h('div', { class: 'err' }); let url = '', secret = '', clear = false;
      const tick = (list, x, l) => h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: list().includes(x), onchange: e => { const a = list(); if (e.target.checked) a.push(x); else a.splice(a.indexOf(x), 1); } }), l), src = [...new Set([...A.meta.sources.map(s => s.code), ...f.sources])];
      const sec = h('input', { value: '', autocomplete: 'off', placeholder: b?.has_secret ? t('keepAs') : t('optional'), 'aria-label': t('botSecret'), oninput: e => { secret = e.target.value.trim(); } });
      A.dialog(t(b ? 'editR' : 'addBot'), h('div', {}, h('div', { class: 'form' }, h('label', {}, t('name')), h('input', { value: f.name, maxLength: 80, 'aria-label': t('name'), oninput: e => { f.name = e.target.value.trim(); } }),
        h('label', {}, t('botUrl')), h('input', { value: '', autocomplete: 'off', placeholder: b ? t('keepAs') + ' ' + b.url_hint : 'https://open.feishu.cn/open-apis/bot/v2/hook/…', 'aria-label': t('botUrl'), oninput: e => { url = e.target.value.trim(); } }),
        h('label', {}, t('botSecret')), sec, b?.has_secret && [h('span'), h('label', { class: 'check' }, h('input', { type: 'checkbox', onchange: e => { clear = e.target.checked; sec.disabled = clear; } }), t('botClear'))],
        h('label', {}, t('botKinds')), h('div', { class: 'row' }, KINDS.map(k => tick(() => f.kinds, k, t('bk_' + k)))), h('label', {}, t('sources')), h('div', {}, h('div', { class: 'row' }, src.map(c => tick(() => f.sources, c, srcName(c)))), h('small', { class: 'muted' }, t('botSrcHint'))),
        h('label', {}, t('lang')), select([['zh', '中文'], ['sr', 'Srpski'], ['en', 'English']], f.lang, x => { f.lang = x; }, { 'aria-label': t('lang') }), h('span'), h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: f.enabled, onchange: e => { f.enabled = e.target.checked; } }), t('enabled'))), err),
        [[t('cancel'), '', null], [t('save'), 'primary', async () => {
          err.textContent = !f.name ? t('needName') : !b && !url ? t('x_webhook') : !f.kinds.length ? t('botNoKind') : ''; if (err.textContent) return false;
          const n = { ...f, ...(url ? { url } : {}), ...(clear ? { secret: '' } : secret ? { secret } : {}) }; try { await putBots(b ? bots.items.map(x => x === b ? n : plain(x)) : [...bots.items.map(plain), n]); } catch (e) { err.textContent = e.message; return false; }
        }]]);
    }
    const u = o.usage || {}, use = (u.sec_bytes || 0) + (u.minute_bytes || 0) + (u.hour_bytes || 0);
    v.append(h('div', { class: 'card' }, h('h2', {}, t('sources')), h('div', { class: 'scroll' }, h('table', {}, h('thead', {}, h('tr', {}, [t('code'), t('name'), t('allowedIp'), t('key'), '', ''].map(x => h('th', {}, x)))), src)), h('div', { class: 'row', style: 'margin-top:10px' }, h('button', { onclick: addSrc }, t('addSource')), row('port', num('port', 1024, 65535)))),
      h('div', { class: 'card' }, h('h2', {}, t('keep')), h('div', { class: 'form' }, row('keepSec', num('sec_days', 1, 365)), row('keepMin', num('minute_days', 1, 3650)), row('keepHour', num('hour_days', 0, 36500)), row('keepAlarm', num('alarm_days', 1, 3650))), h('p', { class: 'muted' }, t('usage', { a: size(use), b: size(u.disk_free) }))),
      h('div', { class: 'card' }, h('h2', {}, t('events')), h('div', { class: 'row' }, h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: o.alarm_feishu, onchange: e => { o.alarm_feishu = e.target.checked; } }), t('alarmFeishu')), select([['zh', '中文'], ['sr', 'Srpski'], ['en', 'English']], o.alarm_lang, x => { o.alarm_lang = x; }, { 'aria-label': t('lang') }))),
      h('div', { class: 'row gap' }, h('button', { class: 'primary', onclick: e => { const b = e.currentTarget; if (!A.valid(v)) return; b.disabled = true; save().catch(A.fail).finally(() => { b.disabled = false; }); } }, t('save'))), botCard);
    drawSrc(); drawBots(); loadDiag(); const dgTimer = setInterval(loadDiag, 5000); A.cleanup = () => clearInterval(dgTimer); if (arg === 'bots') botCard.scrollIntoView({ block: 'center' });
  };
})();
