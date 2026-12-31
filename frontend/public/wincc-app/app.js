'use strict';
/* ===== 框架：登录凭据、取数、三语、标签页、弹窗 =====
   嵌在 views/Wincc.vue 的 iframe 里，也能单独打开（同一个网址下用同一份登录）。
   下载的离线快照：数据写在 <script id="offlineData"> 里，不联网。 */
const APP = (() => {
  const CODES = ['zh', 'sr', 'en'], LOC = ['zh-CN', 'sr-Latn-RS', 'en-GB'];
  const q = new URLSearchParams(location.search), off = document.getElementById('offlineData');
  const A = { lang: Math.max(0, CODES.indexOf(q.get('lang') || localStorageGet('lang'))), offline: off ? JSON.parse(off.textContent) : null, only: q.get('panel'), /* 只显示这一个数据面板 */
    meta: null, points: [], byId: new Map(), live: { now: 0, sources: [], values: {} }, newest: {}, lost: false, tab: 'flow', pages: {}, leave: null, onLive: null };
  function localStorageGet(k) { try { return localStorage.getItem(k); } catch { return null; } }
  if (A.offline) A.lang = A.offline.lang;
  const $ = s => document.querySelector(s);
  /** 建元素：h('div', {class:'x', onclick:fn}, 子元素…)；文字一律走 textContent，不拼 HTML */
  function h(tag, props = {}, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) { if (v == null || v === false) continue; if (k.startsWith('on')) e[k] = v; else if (k in e && k !== 'list' && k !== 'form') e[k] = v; else e.setAttribute(k === 'class' ? 'class' : k, v === true ? '' : v); if (k === 'class') e.className = v; }
    e.append(...kids.flat().filter(x => x != null && x !== false)); return e;
  }
  const t = (k, v = {}) => (TXT[k]?.[A.lang] ?? k).replace(/\{(\w)\}/g, (_, n) => v[n] ?? '');
  const locale = () => LOC[A.lang], code = () => CODES[A.lang];

  /** 服务器的错误文字 → 三语。没列出的 409 一律当「别人刚改过」 */
  const ERRORS = [[/^wincc view settings were changed/, 'dsConflict'], [/^too many wincc output/, 'ouMany'], [/^invalid wincc push url/, 'ouBadHost'], [/^wincc screen was changed/, 'conflict'], [/^wincc part is in use/, 'pInUse'], [/^wincc part (was changed|not found)/, 'changed'], [/^too many wincc parts/, 'pMany'], [/^invalid wincc part/, 'pInvalid'], [/^feishu is not configured/, 'noFeishu'], [/^wincc report has no active points/, 'rpEmpty'], [/^feishu: some bots failed: (.+)/, 'x_feishuPart'], [/^feishu: delivery failed/, 'x_feishu'], [/^invalid feishu webhook/, 'x_webhook'], [/^too many wincc bots/, 'x_bots'], [/^wincc (bot|screen|source|text) not found|^invalid wincc (bot|source)|^duplicate wincc source/, 'changed'], [/^wincc source code is retired/, 'x_retired'], [/^wincc point source is retired/, 'x_retired'], [/^duplicate wincc trend group/, 'x_groupDup'], [/^too many wincc trend groups/, 'x_groupMany'], [/^wincc (trend group|point) not found/, 'changed'], [/^invalid wincc alarm delay/, 'x_delay'], [/^wincc low limit must be below/, 'x_lohi'], [/^wincc alarm requires a limit/, 'x_nolimit'], [/^wincc screen html exceeds/, 'bgBig'], [/^invalid wincc screen html/, 'bgRead']];
  /** 登录的是谁（令牌里的账号）。别的标签页换了账号，这里就整页重来，不把前一个人选的点存到后一个人名下 */
  const who = () => { const k = localStorageGet('token') || ''; try { return String(JSON.parse(atob(k.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))).sub); } catch { return k; } };
  let me = null;
  async function call(path, opt = {}) {
    if (A.offline) throw Error('offline');
    const now = who(); me ??= now; if (now && me && now !== me) { location.reload(); throw Error(t('changed')); }
    const headers = { Authorization: 'Bearer ' + (localStorageGet('token') || '') };
    if (opt.body) { headers['Content-Type'] = 'application/json'; opt = { ...opt, body: JSON.stringify(opt.body) }; }
    let r; try { r = await fetch('/api/wincc' + path, { signal: AbortSignal.timeout(opt.slow ? 150000 : 8000), ...opt, headers, cache: 'no-store' }); } catch { throw Error(t('netErr')); }
    if (r.ok) return opt.raw ? r : r.status === 204 ? null : r.json();
    if (r.status === 401) { if (parent !== window) parent.postMessage({ type: 'topology-auth' }, location.origin); else location.href = '/login?next=/wincc'; }
    let d = ''; try { d = (await r.json()).detail; } catch { /* 不是 JSON */ }
    const own = ERRORS.find(x => typeof d === 'string' && x[0].test(d)), text = r.status === 403 ? t('noPerm') : own ? t(own[1], { x: own[0].exec(d)[1] }) : r.status === 409 ? t('changed') : typeof d === 'string' && d ? d : 'HTTP ' + r.status;
    throw Object.assign(Error(text), { status: r.status });
  }
  const fail = e => toast(t('failed', { x: e.message }), 6000);
  let toastT; function toast(s, ms = 2500) { const e = $('#toast'); e.textContent = s; e.classList.add('show'); clearTimeout(toastT); toastT = setTimeout(() => e.classList.remove('show'), ms); }

  // ---- 显示用 ----
  const name = o => o ? ((o.data && A.texts ? A.texts.pick(o, 'name_') : '') /* 画面名称也自动翻译 */ || o['name_' + code()] || o.name_zh || o.name_en || o.name_sr || o.alias || o.item_id || o.name || '') : '';
  const pname = p => { const n = name(p); return n === p.item_id ? n : `${n}（${p.item_id}）`; };
  /** 看的时候测点叫什么（「显示设置」里选备注名、位号或两者）；选点、改点仍用 name / pname */
  const pshow = p => { const how = A.disp.get('point_name'); return how === 'tag' ? p.item_id : how === 'both' ? pname(p) : name(p); };
  /** 选点用：带来源代号，两台 WinCC 位号相同也分得清 */
  const pkey = p => `${pname(p)} · ${p.source}`;
  function fmt(v, p, unit = true) {
    if (v == null) return '—';
    if (p?.kind === 'bool') return t(v >= .5 ? 'onT' : 'offT');
    const d = p?.decimals ?? (Math.abs(v) >= 100 ? 1 : 2);
    return v.toLocaleString(locale(), { minimumFractionDigits: p?.decimals ?? 0, maximumFractionDigits: d }) + (unit && p?.unit && A.disp.get('show_unit') ? ' ' + p.unit : '');
  }
  const time = ms => ms ? new Date(ms).toLocaleString(locale(), { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false }) : '—';
  const pct = x => x == null ? '—' : (Math.floor(x * 1000) / 10).toLocaleString(locale()) + '%'; // 往下取：不到 100% 不写成 100%
  const srcOf = c => A.live.sources.find(s => s.code === c);
  /** 一个点现在的值：断线、质量不好时 fresh = false，旧值不当真 */
  function now(id) {
    const p = A.byId.get(id), v = p?.active === false ? null : A.live.values[id], s = p && srcOf(p.source);
    const q = v ? v[1] : null, good = q != null && (q & 192) === 192 && v[0] != null, on = !!s && s.state === 'online' && !A.lost && (A.newest[p.source] - (v?.[2] ?? 0)) <= Math.max(5000, 3 * (s.period_ms || 1000)); // 来源在线、这个点却不再更新（采集端删掉了）也不算新
    return { p, v: v ? v[0] : null, q, at: v ? v[2] : null, good, fresh: good && on, over: good && on && A.live.alarms?.[id] || null, // 已经报警：'hi' / 'lo'，持续够了时间由接收端判定
      out: !good || !on || p.kind === 'bool' ? null : p.hi != null && v[0] > p.hi ? 'hi' : p.lo != null && v[0] < p.lo ? 'lo' : null }; // 此刻越过界限（可能还没到报警时间）
  }

  // ---- 弹窗 ----
  /** dialog(标题, 内容, [[文字, class, 函数返回 false 就不关]…]) */
  function dialog(title, body, buttons) {
    const d = h('dialog', {}, h('h2', {}, title), body), foot = h('div', { class: 'foot' });
    for (const [text, cls, fn] of buttons) foot.append(h('button', { class: cls, type: 'button', onclick: async e => { const b = e.currentTarget; b.disabled = true; try { if (!fn || await fn() !== false) d.close(); } catch (x) { fail(x); } finally { b.disabled = false; } } }, text));
    d.append(foot); d.onclose = () => d.remove(); document.body.append(d); d.showModal(); return d;
  }
  /** 确认框：危险操作先停在「取消」 */
  const ask = (text, okText, danger) => new Promise(res => {
    let v = false; const d = dialog(t('title'), h('p', {}, text), [[t('cancel'), '', () => {}], [okText || t('ok'), danger ? 'danger' : 'primary', () => { v = true; }]]);
    d.addEventListener('close', () => res(v)); d.querySelectorAll('.foot button')[danger ? 0 : 1].focus();
  });
  /** 导出、导入以前先问服务器：核对权限并留痕（/api/transfers），没有权限会抛错 */
  const transfer = kind => call('/../transfers', { method: 'POST', body: { kind } });
  /** 存文件。安卓 App 里没存成会抛错：先备份再删除、覆盖的地方一定要 await */
  async function download(nameText, data, type) { const b = data instanceof Blob ? data : new Blob([data], { type }); let save; try { save = window.top.__wrSave; } catch { /* 被别的网站嵌着 */ } if (save) return save(b, nameText); if (/WorkRecordApp\//.test(navigator.userAgent)) throw Error(t('appSave')); const u = URL.createObjectURL(b), a = h('a', { href: u, download: nameText }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 10000); }
  const stamp = () => { const d = new Date(), z = n => String(n).padStart(2, '0'); return `${d.getFullYear()}${z(d.getMonth() + 1)}${z(d.getDate())}_${z(d.getHours())}${z(d.getMinutes())}`; };

  /** 数字输入：小数点、小数逗号都认（塞语用逗号）；写不对就标红、不保存。onnum(数 或 null) */
  function number(value, onnum, { min = -Infinity, max = Infinity, int = false, required = false, ...more } = {}) {
    const box = h('input', { type: 'text', inputMode: 'decimal', autocomplete: 'off', value: value ?? '', ...more });
    if (value != null) box.value = String(value).replace('.', A.lang === 1 ? ',' : '.');
    box.oninput = () => box.setCustomValidity('');
    box.onchange = () => { const s = box.value.trim().replace(',', '.'), n = s === '' ? null : /^-?\d+(\.\d+)?$/.test(s) ? +s : NaN, bad = n === null ? required : !(n >= min && n <= max) || (int && !Number.isInteger(n)); box.setCustomValidity(bad ? t('badNumber') : ''); if (bad) box.reportValidity(); else onnum(n); };
    return box;
  }
  /** 保存前：里面所有数字、选点框都检查一遍 */
  const valid = el => { for (const i of el.querySelectorAll('input')) { if (i.inputMode === 'decimal') i.onchange(); if (!i.reportValidity()) return false; } return true; };

  // ---- 选点：输入框 + 候选；onpick(点id 或 null) ----
  /** 能选来用的点：没停用、来源没删 */
  const usable = p => p.active && !p.source_deleted;
  function picker(id, onpick, opt = {}) { // opt.all = 已删来源的点也能选（查历史曲线）
    const pool = () => opt.all ? A.points : A.points.filter(usable);
    const box = h('input', { list: opt.all ? 'pointListAll' : 'pointList', value: id && A.byId.has(id) ? pkey(A.byId.get(id)) : '', placeholder: opt.placeholder || t('pickPoint'), 'aria-label': opt.label || t('pickPoint'), autocomplete: 'off' });
    let many = false; const find = s => { const k = s.trim().toLowerCase(); if (!k) return null; const only = f => { const m = pool().filter(f); if (m.length > 1) many = true; return m.length === 1 ? m[0] : undefined; }; many = false; return only(p => pkey(p).toLowerCase() === k) || only(p => [p.item_id, name(p), pname(p)].some(x => x.toLowerCase() === k)); };
    box.onchange = () => { const p = find(box.value); box.setCustomValidity(p === undefined ? t(many ? 'whichSource' : 'badPoint') : ''); if (p === undefined) { box.reportValidity(); return; } onpick(p ? p.id : null); if (opt.clear) box.value = ''; };
    box.oninput = () => { box.setCustomValidity(''); if (pool().some(p => pkey(p) === box.value)) box.onchange(); };
    return box;
  }
  function fillPoints() { A.byId = new Map(A.points.map(p => [p.id, p])); const opts = a => a.map(p => h('option', { value: pkey(p) })); $('#pointList').replaceChildren(...opts(A.points.filter(usable))); $('#pointListAll').replaceChildren(...opts(A.points)); }

  // ---- 顶栏 ----
  const TABS = () => A.offline ? ['flow', 'list'] : [...A.disp.tabs(), ...(A.meta.can_edit ? ['display'] : []), ...(A.meta.is_admin ? ['settings'] : [])];
  function drawTabs() { $('#tabs').replaceChildren(...TABS().map(k => h('button', { role: 'tab', 'aria-selected': String(k === A.tab), onclick: () => go(k) }, t(k)))); document.title = t('title'); document.documentElement.lang = locale(); const kb = $('#keysBtn'); if (kb) { kb.title = t('kb'); kb.setAttribute('aria-label', t('kb')); } }
  const srcEls = new Map();
  function drawSources() {
    const box = $('#sources'), list = A.live.sources;
    if (srcEls.size !== list.length || list.some(s => !srcEls.has(s.code))) { srcEls.clear(); box.replaceChildren(...list.map(s => { const e = h('span', {}, h('i', { class: 'dot' }), h('span')); srcEls.set(s.code, e); return e; })); }
    for (const s of list) {
      const e = srcEls.get(s.code), st = A.lost ? 'lostS' : s.state, nm = A.meta.sources.find(x => x.code === s.code)?.name || t('source', { x: s.code });
      e.firstChild.className = 'dot ' + st; const text = `${nm} · ${t('st_' + st)}${!['never', 'lostS'].includes(st) ? ' · ' + pct(s.completeness) : ''}`; e.lastChild.textContent = text;
      const skew = Math.abs(s.clock_offset || 0) > 10000 && t('skew', { x: Math.round(Math.abs(s.clock_offset) / 1000) }); if (skew) e.lastChild.textContent = text + ' · ' + skew;
      e.title = [s.error, t('lastAt', { x: time(s.last_at) }), t('complete', { x: pct(s.completeness) })].filter(Boolean).join('\n');
    }
    const n = $('#notice'); n.hidden = !(A.lost || A.offline); n.textContent = A.offline ? t('htmlHint', { x: time(A.live.now) }) + (A.lost ? ' · ' + t('lost') : '') : A.lost ? t('lost') : '';
  }
  A.nav = 0;
  async function go(tab, arg) {
    if (A.leave && !await A.leave()) return;
    if (tab !== 'flow') A.leaveFull?.(); // 全屏只给工艺流程图
    if (tab === 'trend') A.twin?.close(); const refocus = A.kb.keep();
    A.cleanup?.(); A.cleanup = A.leave = A.onLive = A.onPoints = A.onTexts = null; A.tab = tab; drawTabs(); refocus(); const nav = ++A.nav, here = () => nav === A.nav && !A.denied, v = $('#view'); v.className = ''; v.replaceChildren();
    // here()：等服务器回答时用户已经切走了，旧页面就不能再画
    try { await A.pages[tab](v, arg, here); if (here()) refocus(); } catch (e) { if (!here()) return; v.replaceChildren(h('div', { class: 'empty' }, t('failed', { x: e.message }), h('div', { class: 'row' }, h('button', { onclick: () => go(tab, arg) }, t('retry'))))); }
  }

  const refresh = () => { newest(); drawSources(); A.tail?.(); A.twin?.live(); A.faults?.live(); /* 离线快照里没有 */ A.onLive?.(); A.panel.live(); };
  /** 看门狗：请求卡住、电脑睡眠后醒来，旧数据超过 10 秒就不再当真 */
  function watchdog() { if (!A.lost && !A.denied && A.okAt && Date.now() - A.okAt > 10000) { A.lost = true; refresh(); } }
  /** 权限被收回：清掉页面上和内存里的数据 */
  function deny() { A.leaveFull?.(); A.twin?.close(); A.denied = true; A.leave = A.onLive = A.onPoints = A.relang = A.onTexts = null; A.cleanup?.(); A.cleanup = null; A.points = []; A.live = { now: 0, sources: [], values: {} }; A.forgetTail?.(); A.disp.forget(); A.faults?.clear(); A.flow.forget(); fillPoints(); srcEls.clear(); document.querySelectorAll('dialog').forEach(x => x.close()); $('#sources').replaceChildren(); $('#tabs').replaceChildren(); $('#notice').hidden = true; const v = $('#view'); v.className = ''; v.replaceChildren(h('div', { class: 'empty' }, t('noPerm'))); }

  A.deny = deny;

  // ---- 实时：2 秒一次；页面看不见时不取 ----
  let busy = false;
  async function tick() {
    if (busy || document.hidden || A.denied) return; busy = true; let again = false;
    try {
      const l = await call('/live'); if (A.denied) return; /* 等回答时权限被收回了 */ A.lost = false; A.okAt = Date.now(); A.live = l; refresh(); // 先把断线、坏质量画出来，别等下面取点表
      // 别人改了名称、单位、限值，或采集端加了点、改了类型：最多 1 分钟跟上
      const age = Date.now() - (A.pointsAt || 0); if (age > 60000 || (age > 15000 && Object.keys(l.values).some(id => !A.byId.has(+id)))) { const old = JSON.stringify(A.points); await loadPoints(); A.disp.renew().catch(e => { if (e.status === 403) deny(); }); /* 不等它，别耽误实时数据 */ if (JSON.stringify(A.points) !== old) { again = true; A.onPoints?.(); A.twin?.redraw(); } }
    } catch (e) { if (e.status === 403) { deny(); return; } A.lost = true; again = true; } finally { busy = false; }
    if (again) refresh();
  }
  /** 每个来源最新的采样时间（采集机的钟），用来看出单个点停更 */
  function newest() { A.newest = {}; for (const [id, v] of Object.entries(A.live.values)) { const c = A.byId.get(+id)?.source; if (c) A.newest[c] = Math.max(A.newest[c] || 0, v[2]); } }
  async function loadPoints() { const got = await call('/points'); if (A.denied) throw Error(t('noPerm')); A.points = got; A.pointsAt = Date.now(); fillPoints(); }
  function setLang(l) { const i = CODES.indexOf(l); if (i < 0 || i === A.lang) return; A.lang = i; if (!A.meta || A.denied) return; fillPoints(); drawTabs(); srcEls.clear(); drawSources(); Promise.resolve(A.relang ? A.relang() : go(A.tab)).then(() => { A.panel.redraw(); A.twin?.redraw(); }); /* 开着的弹窗：等画面重新取完再换 */ }

  async function start() {
    const v = $('#view'); v.replaceChildren(h('div', { class: 'empty' }, t('loading')));
    try {
      if (A.offline) { A.meta = { can_edit: false, is_admin: false, ...A.offline.meta }; A.points = A.offline.points; A.live = A.offline.live; A.lost = !!A.offline.lost; await A.disp.load(); fillPoints(); newest(); }
      else { [A.meta] = await Promise.all([call('/meta'), loadPoints(), A.disp.load()]); await A.loadGroups(); await tick(); if (A.denied) return; setInterval(tick, 2000); setInterval(watchdog, 1000); document.addEventListener('visibilitychange', () => { watchdog(); tick(); }); }
    } catch (e) { v.replaceChildren(h('div', { class: 'empty' }, t('failed', { x: e.message }), h('div', { class: 'row' }, h('button', { onclick: start }, t('retry'))))); return; }
    drawSources(); if (A.only == null) { go(A.offline ? 'flow' : A.disp.tabs()[0]); return; }
    try { await A.panel.alone(v, A.only); } catch (e) { v.replaceChildren(h('div', { class: 'empty' }, t('failed', { x: e.message }), h('div', { class: 'row' }, h('button', { onclick: () => location.reload() }, t('retry'))))); }
  }
  return Object.assign(A, { $, h, t, locale, code, call, fail, toast, name, pname, pshow, drawTabs, fmt, time, pct, now, dialog, ask, transfer, download, stamp, picker, usable, number, valid, pkey, go, loadPoints, fillPoints, setLang, start, dirty: () => !!A.isDirty?.() });
})();
window.winccApp = APP; // 外层页面（views/Wincc.vue）用：换语言、离开前检查
