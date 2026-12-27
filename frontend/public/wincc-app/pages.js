'use strict';
/* ===== 列表、曲线、报警记录、报表、设置 ===== */
(() => {
  const A = APP, { h, t } = A;
  const srcName = c => A.meta.sources.find(s => s.code === c)?.name || t('source', { x: c });
  const select = (opts, val, fn, more = {}) => h('select', { ...more, onchange: e => fn(e.target.value) }, opts.map(([k, l]) => h('option', { value: k, selected: k === val }, l)));

  // ---- 列表 ----
  const L = { q: '', src: '', bad: false, sel: new Set() };
  A.pages.list = v => {
    let limit = 200, rows = new Map();
    const count = h('span', { class: 'muted' }), body = h('tbody'), more = h('button', { onclick: () => { limit += 200; build(); } }, t('loadMore')), trend = h('button', { class: 'primary', onclick: () => A.go('trend', [...L.sel]) });
    const q = h('input', { type: 'search', placeholder: t('search'), 'aria-label': t('search'), value: L.q, oninput: e => { L.q = e.target.value; limit = 200; build(); } });
    const head = [!A.offline && '', t('name'), t('tag'), t('value'), t('quality'), t('time'), t('sources'), A.meta.can_edit && ''].filter(x => x !== false);
    v.append(h('div', { class: 'row gap' }, q, select([['', t('all')], ...A.meta.sources.map(s => [s.code, srcName(s.code)])], L.src, x => { L.src = x; build(); }, { 'aria-label': t('sources') }), h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: L.bad, onchange: e => { L.bad = e.target.checked; build(); } }), t('onlyBad')), count, h('span', { class: 'grow' }), !A.offline && trend),
      h('div', { class: 'scroll' }, h('table', {}, h('thead', {}, h('tr', {}, head.map((x, i) => h('th', { class: x === t('value') ? 'num' : '' }, x)))), body)), h('div', { class: 'row', style: 'margin-top:10px' }, more));
    const problem = n => !n.fresh || n.over || n.out;
    const match = () => { const k = L.q.trim().toLowerCase(); return A.points.filter(p => A.usable(p) && (!L.src || p.source === L.src) && (!k || [p.item_id, p.alias, p.name_zh, p.name_sr, p.name_en].some(s => s && s.toLowerCase().includes(k))) && (!L.bad || problem(A.now(p.id)))); };
    const showSel = () => { trend.textContent = t('showSel', { x: L.sel.size }); trend.disabled = !L.sel.size; };
    function build() {
      const m = match(); rows = new Map(); count.textContent = t('shown', { a: Math.min(limit, m.length), b: A.points.filter(A.usable).length }); more.hidden = m.length <= limit;
      body.replaceChildren(...m.slice(0, limit).map(p => {
        const c = { val: h('td', { class: 'num' }), q: h('td'), at: h('td', { class: 'nw' }) };
        c.tr = h('tr', {}, !A.offline && h('td', {}, h('input', { type: 'checkbox', 'aria-label': A.pname(p), checked: L.sel.has(p.id), onchange: e => { if (e.target.checked && L.sel.size >= 8) { e.target.checked = false; A.toast(t('max8')); return; } L.sel[e.target.checked ? 'add' : 'delete'](p.id); showSel(); } })), h('td', {}, A.name(p)), h('td', { class: 'tagcode' }, p.item_id), c.val, c.q, c.at, h('td', { class: 'nw' }, srcName(p.source)), A.meta.can_edit && h('td', {}, h('button', { onclick: () => editPoint(p, build) }, t('editR'))));
        rows.set(p.id, c); return c.tr;
      })); fill(); showSel();
    }
    function fill() { for (const [id, c] of rows) { const n = A.now(id), k = n.q == null ? 'none' : !n.fresh && n.good ? 'none' : n.good ? 'good' : (n.q & 192) === 64 ? 'unc' : 'bad', lim = n.over || n.out, key = [n.v, n.q, n.at, k, n.over, n.out].join(); if (c.key === key) continue; c.key = key; c.val.textContent = n.fresh || n.v == null ? A.fmt(n.v, n.p) : `(${A.fmt(n.v, n.p)})`; c.tr.className = n.fresh ? '' : 'bad'; c.q.replaceChildren(h('span', { class: 'pill ' + (n.over ? 'bad' : lim ? 'warn' : { good: 'good', bad: 'bad', unc: 'warn', none: '' }[k]) }, lim ? t('e_' + lim) : k === 'none' && n.q != null ? t('st_stale') : t('q_' + k))); c.at.textContent = A.time(n.at); } }
    build(); A.onPoints = build; A.onLive = () => { if (L.bad) { const now = match().slice(0, limit).map(p => p.id).join(); if (now !== [...rows.keys()].join()) { build(); return; } } fill(); };
  };
  function editPoint(p, done) {
    const o = { ...p }, id = k => 'pt_' + k, lab = k => h('label', { htmlFor: id(k) }, t({ name_zh: 'nZh', name_sr: 'nSr', name_en: 'nEn' }[k] || k)), inp = (k, more = {}) => [lab(k), h('input', { id: id(k), value: o[k] ?? '', maxLength: 120, ...more, oninput: e => { o[k] = e.target.value.trim(); } })], nmb = (k, more = {}) => [lab(k), A.number(o[k], x => { o[k] = x; }, { id: id(k), ...more })];
    /** 界限 + 持续多少秒才报警 */
    const lim = k => { const [l, box] = nmb(k); return [l, h('div', { class: 'limitRow' }, box, h('span', {}, t('lasting')), A.number(o[k + '_delay'] ?? 5, x => { o[k + '_delay'] = x; }, { class: 'sec', min: 0, max: 3600, int: true, required: true, 'aria-label': `${t(k)} · ${t('lasting')} ${t('secThen')}` }), h('span', {}, t('secThen')))]; };
    const err = h('div', { class: 'err' });
    const box = h('div', {}, h('p', { class: 'muted tagcode', style: 'margin-bottom:10px' }, p.item_id), h('div', { class: 'form' }, inp('name_zh'), inp('name_sr'), inp('name_en'), inp('unit', { maxLength: 30 }), p.kind !== 'bool' && [...nmb('decimals', { min: 0, max: 6, int: true, required: true }), ...lim('lo'), ...lim('hi'), h('span'), h('p', { class: 'muted' }, t('delayHint')), h('span'), h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: o.alarm, onchange: e => { o.alarm = e.target.checked; } }), t('alarmOn'))]), err);
    A.dialog(t('editPoint'), box, [[t('cancel'), '', null], [t('save'), 'primary', async () => {
        err.textContent = ''; if (!A.valid(box)) return false;
        const ch = { id: p.id }; for (const k of ['name_zh', 'name_sr', 'name_en', 'unit', 'decimals', 'lo', 'hi', 'lo_delay', 'hi_delay', 'alarm']) if ((o[k] ?? null) !== (p[k] ?? null)) ch[k] = o[k] ?? null;
        const lims = 'lo' in ch || 'hi' in ch || 'alarm' in ch; // 以前存的界限不合规矩，也不挡着改名称
        if (lims && o.lo != null && o.hi != null && o.lo >= o.hi) { err.textContent = t('x_lohi'); return false; }
        if (lims && p.kind !== 'bool' && o.alarm && o.lo == null && o.hi == null) { err.textContent = t('x_nolimit'); return false; }
        if (Object.keys(ch).length > 1) { await A.call('/points', { method: 'PUT', body: [ch] }); await A.loadPoints(); done(); A.toast(t('saved')); }
      }]]);
  }

  // ---- 曲线 ----
  const T = { ids: [], span: 3600e3, start: null, end: null, follow: true };
  const SPANS = [['h1', 3600e3], ['h8', 8 * 3600e3], ['h24', 86400e3], ['d7', 7 * 86400e3], ['d30', 30 * 86400e3]];
  A.pages.trend = async (v, ids, here) => {
    if (ids) T.ids = ids.slice(0, 8); T.ids = T.ids.filter(i => A.byId.has(i));
    const lanes = h('div'), chips = h('div', { class: 'chips' }), info = h('span', { class: 'muted' }), view = { start: 0, end: 0, hover: null }; let cur = [], seq = 0, lastAt = 0;
    const local = ms => { const d = new Date(ms - new Date(ms).getTimezoneOffset() * 60000); return d.toISOString().slice(0, 16); };
    const from = h('input', { type: 'datetime-local', 'aria-label': t('from') }), to = h('input', { type: 'datetime-local', 'aria-label': t('to') });
    const spans = SPANS.map(([k, ms]) => h('button', { onclick: () => { T.span = ms; T.follow = true; load(); } }, t(k)));
    const add = A.picker(null, id => { if (id == null || T.ids.includes(id)) return; if (T.ids.length >= 8) { A.toast(t('max8')); return; } T.ids.push(id); L.sel = new Set(T.ids); load(); }, { clear: true, all: true, placeholder: t('addPoint'), label: t('addPoint') }); // 已删来源的历史也能查
    v.append(h('div', { class: 'row gap' }, add, spans, h('span', { class: 'row' }, from, '–', to, h('button', { onclick: () => { const a = new Date(from.value).getTime(), b = new Date(to.value).getTime(); if (!(a < b)) { A.toast(t('badRange')); return; } T.start = a; T.end = b; T.follow = false; load(); } }, t('show'))), h('span', { class: 'grow' }), info, h('button', { onclick: () => csv().catch(A.fail) }, t('csv'))), h('div', { class: 'gap row' }, chips), lanes);
    async function csv() { if (!T.ids.length || !view.end) return; const r = await A.call(`/export.csv?points=${T.ids}&start=${Math.round(view.start)}&end=${Math.round(view.end)}&step=${step || 60}`, { raw: true, slow: true }); A.download(`WinCC_${A.stamp()}.csv`, await r.blob()); }
    let step = 60;
    async function load() {
      const my = ++seq; lastAt = Date.now(); spans.forEach((b, i) => b.classList.toggle('on', T.follow && SPANS[i][1] === T.span));
      const end = T.follow ? (A.live.now || Date.now()) : T.end, start = T.follow ? end - T.span : T.start; if (document.activeElement !== from && document.activeElement !== to) { from.value = local(start); to.value = local(end); }
      chips.replaceChildren(...T.ids.map(id => h('span', { class: 'chip' }, A.name(A.byId.get(id)), h('button', { 'aria-label': t('del') + ' ' + A.name(A.byId.get(id)), onclick: () => { T.ids = T.ids.filter(x => x !== id); L.sel = new Set(T.ids); load(); } }, '×'))));
      if (!T.ids.length) { cur = []; info.textContent = ''; lanes.replaceChildren(h('div', { class: 'empty' }, t('noTrend'))); view.start = start; view.end = end; return; }
      let r; try { r = await A.call(`/trend?points=${T.ids}&start=${Math.round(start)}&end=${Math.round(end)}&max=1500`); } catch (e) { if (my === seq && here()) A.fail(e); return; }
      if (my !== seq || !here()) return; view.start = start; view.end = end; step = r.step;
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
        c.read.textContent = i < 0 ? '' : `${A.time(s.t[i])}   ` + (s.avg[i] == null ? t('noData') : c.bool ? (s.avg[i] > 0 && s.avg[i] < 1 ? `${t('onT')} ${A.pct(s.avg[i])}` : A.fmt(s.avg[i], c.p)) : step > 1 ? `${t('avg')} ${A.fmt(s.avg[i], c.p)}   ${t('min')} ${c.fmt(s.min[i])}   ${t('max')} ${c.fmt(s.max[i])}` : A.fmt(s.avg[i], c.p));
      }
    }
    const ro = new ResizeObserver(paint); ro.observe(lanes); A.cleanup = () => ro.disconnect(); A.onPoints = () => { T.ids = T.ids.filter(i => A.byId.has(i)); cur = []; load(); };
    A.onLive = () => { if (T.follow && T.ids.length && view.hover == null && Date.now() - lastAt > Math.max(5000, T.span / 720)) load(); };
    await load();
  };

  // ---- 报警记录 ----
  A.pages.events = async (v, _, here) => {
    const rows = await A.call('/events?limit=200'); if (!here()) return;
    if (A.meta.is_admin) v.append(h('div', { class: 'row gap' }, h('button', { onclick: () => A.go('settings', 'bots') }, t('botsBtn'))));
    if (!rows.length) { v.append(h('div', { class: 'empty' }, t('noEvents'))); return; }
    v.append(h('div', { class: 'scroll' }, h('table', {}, h('thead', {}, h('tr', {}, [t('time'), t('event'), t('name'), t('value'), t('limit'), t('lasted')].map((x, i) => h('th', { class: i > 2 ? 'num' : '' }, x)))), h('tbody', {}, rows.map(e => { const p = A.byId.get(e.point_id); return h('tr', {}, h('td', { class: 'nw' }, A.time(e.at)), h('td', {}, h('span', { class: 'pill ' + (['online', 'normal'].includes(e.kind) ? 'good' : 'bad') }, t('e_' + e.kind))), h('td', {}, p ? A.pname(p) : srcName(e.source)), h('td', { class: 'num' }, e.value == null ? '' : A.fmt(e.value, p)), h('td', { class: 'num' }, e.limit == null ? '' : A.fmt(e.limit, p)), h('td', { class: 'num' }, e.duration_s == null ? '' : t('nSec', { x: e.duration_s }))); })))));
  };

  // ---- 报表 ----
  A.pages.reports = async (v, _, here) => {
    let { rev, items: list } = await A.call('/reports'); if (!here()) return; const edit = A.meta.can_edit;
    const put = async next => { ({ rev, items: list } = await A.call('/reports', { method: 'PUT', body: { rev, items: next } })); A.toast(t('saved')); if (here()) draw(); };
    const draw = () => v.replaceChildren(...[!A.meta.feishu_ready && h('p', { class: 'muted' }, t('noFeishu')), edit && h('div', { class: 'row gap' }, h('button', { class: 'primary', onclick: () => form(null) }, t('newReport'))), !list.length && h('div', { class: 'empty' }, t('noReports')),
      ...list.map(r => h('div', { class: 'card' }, h('div', { class: 'row' }, h('b', { class: 'grow' }, r.name), h('span', { class: 'pill ' + (r.enabled ? 'good' : '') }, t(r.enabled ? 'enabled' : 'offT')), h('span', { class: 'muted' }, `${t('k_' + r.kind)} · ${r.kind === 'shift' ? t('afterShift') : r.time} · ${t('nPts', { x: r.point_ids.length })}${r.feishu ? ' · ' + t('toFeishu') : ''}${r.ai ? ' · AI' : ''}`)),
        h('div', { class: 'row', style: 'margin-top:8px' }, h('button', { onclick: () => preview(r).catch(A.fail) }, t('preview')), edit && [h('button', { disabled: !A.meta.feishu_ready, onclick: async () => { if (await A.ask(t('sendAsk', { x: r.name }), t('sendNow'))) try { await A.call(`/reports/${r.id}/send`, { method: 'POST', signal: AbortSignal.timeout(r.ai ? 520000 : 60000) }); A.toast(t('sent')); } catch (e) { A.fail(e); } } }, t('sendNow')), h('button', { onclick: () => form(r) }, t('editR')), h('button', { class: 'danger', onclick: async () => { if (await A.ask(t('delReport', { x: r.name }), t('del'), true)) put(list.filter(x => x !== r)).catch(A.fail); } }, t('del'))])))].filter(Boolean));
    async function preview(r) {
      const d = await A.call(`/reports/${r.id}/preview`, { slow: true }), pt = x => A.byId.get(x.point_id) || { kind: x.kind, unit: x.unit };
      const box = h('div', {}, h('p', { class: 'muted', style: 'margin-bottom:8px' }, `${A.time(d.start)} – ${A.time(d.end)}`), h('div', { class: 'scroll' }, h('table', {}, h('thead', {}, h('tr', {}, [t('name'), t('avg'), t('min'), t('max'), t('last'), t('runH'), t('starts'), t('recv')].map((x, i) => h('th', { class: i ? 'num' : '' }, x)))), h('tbody', {}, d.rows.map(x => h('tr', {}, h('td', {}, x.name), x.kind === 'bool' ? [h('td'), h('td'), h('td')] : [x.avg, x.min, x.max].map(n => h('td', { class: 'num' }, A.fmt(n, pt(x)))), h('td', { class: 'num' }, A.fmt(x.last, pt(x))), h('td', { class: 'num' }, x.kind === 'bool' && x.run_hours != null ? x.run_hours.toLocaleString(A.locale(), { maximumFractionDigits: 1 }) : ''), h('td', { class: 'num' }, x.kind === 'bool' ? x.starts ?? '' : ''), h('td', { class: 'num' }, A.pct(x.completeness))))))));
      const out = h('div', { class: 'aiOut' }), go = h('button', { disabled: !A.meta.ai_ready, onclick: async () => {
        go.disabled = true; out.replaceChildren(h('p', { class: 'muted' }, t('aiBusy')));
        try { const a = await A.call(`/reports/${r.id}/ai`, { method: 'POST', signal: AbortSignal.timeout(260000) }); out.replaceChildren(h('b', {}, t('aiTitle')), a.summary && h('p', {}, a.summary), h('ul', {}, a.items.map(x => h('li', {}, x))), h('details', {}, h('summary', {}, t('aiSent')), h('pre', {}, JSON.stringify(a.sent, null, 1)))); }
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
    const drawSrc = () => src.replaceChildren(...o.sources.map(s => h('tr', {}, h('td', {}, h('b', {}, s.code)), h('td', {}, h('input', { value: s.name || '', maxLength: 60, 'aria-label': t('name'), onchange: e => { s.name = e.target.value.trim(); } })), h('td', {}, h('input', { value: s.allowed_ip || '', placeholder: '192.0.2.10', 'aria-label': t('allowedIp'), onchange: e => { s.allowed_ip = e.target.value.trim(); } })), h('td', { class: 'nw' }, h('span', { class: 'pill ' + (s.has_key ? 'good' : 'warn') }, t(s.has_key ? 'hasKey' : 'noKey')), ' ', h('button', { disabled: !old.sources.some(x => x.code === s.code), onclick: e => { const b = e.currentTarget; b.disabled = true; makeKey(s).catch(A.fail).finally(() => { b.disabled = false; }); } }, t('makeKey'))), h('td', {}, h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: s.enabled, onchange: e => { s.enabled = e.target.checked; } }), t('enabled'))), h('td', {}, h('button', { class: 'danger', 'aria-label': `${t('del')} ${s.code}`, onclick: () => delSrc(s).catch(A.fail) }, t('del'))))));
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
      const less = (k, a = o[k] || Infinity, b = old[k] || Infinity) => a < b; if (['sec_days', 'minute_days', 'hour_days'].some(k => less(k)) && !await A.ask(t('shorter'), t('save'), true)) return;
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
      h('div', { class: 'card' }, h('h2', {}, t('keep')), h('div', { class: 'form' }, row('keepSec', num('sec_days', 1, 365)), row('keepMin', num('minute_days', 1, 3650)), row('keepHour', num('hour_days', 0, 36500))), h('p', { class: 'muted' }, t('usage', { a: size(use), b: size(u.disk_free) }))),
      h('div', { class: 'card' }, h('h2', {}, t('events')), h('div', { class: 'row' }, h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: o.alarm_feishu, onchange: e => { o.alarm_feishu = e.target.checked; } }), t('alarmFeishu')), select([['zh', '中文'], ['sr', 'Srpski'], ['en', 'English']], o.alarm_lang, x => { o.alarm_lang = x; }, { 'aria-label': t('lang') }))),
      h('div', { class: 'row gap' }, h('button', { class: 'primary', onclick: e => { const b = e.currentTarget; if (!A.valid(v)) return; b.disabled = true; save().catch(A.fail).finally(() => { b.disabled = false; }); } }, t('save'))), botCard);
    drawSrc(); drawBots(); if (arg === 'bots') botCard.scrollIntoView({ block: 'center' });
  };
})();
