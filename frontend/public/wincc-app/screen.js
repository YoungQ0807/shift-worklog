'use strict';
/* ===== 工艺流程图：看 + 编辑 =====
   画面数据：{w, h, items:[{id,type,x,y,w,h,rot,neat,flip,rev,size,label_zh/sr/en, bind:{run,runBit,on,inv,fault,faultBit,invF,value,mul,level,min,max}}],
   runBit / faultBit：这个点是状态字，只看第几位（0 = 最低位）；mul：显示前乘多少
              pipes:[{id,pts:[[x,y]…],medium,thick,bind:{run,runBit,on,inv}}]}
   wait:{run:['A','位号']…}：文件里有、点表里还没有的信号。显示成「没有数据」；点表里一有这个位号，服务器就换成 bind。
   数据面板（panel.js）：data.panel = 代号，items 多 g / row / col / unit / dec / tab；type = 'button' 的 open = 要弹出的面板代号；data.hidden = true：不列在下拉框、画面按钮里，照样能打开。
   type = 'html' 的是导入底图上的一个元素：el = 它的编号，x/y/w/h 按底图量出来，不能拖。底图正文另外存（backdrop.js）。 */
(() => {
  const A = APP, { h, t } = A, NS = 'http://www.w3.org/2000/svg', SNAP = 10;
  const MEDIA = ['slurry', 'water', 'air', 'reagent', 'solid'];
  const SIG = ['run', 'fault', 'value', 'level'], KEEP = 'wincc_screen';
  let list = null, cur = null, editNext = false; // 所有画面；正在看的；导入后直接进编辑
  let checking = false, checks = new Map(); // 现场核对：画面/设备 → 结果
  try { cur = +localStorage.getItem(KEEP) || null; } catch { /* 浏览器不让存 */ }
  const label = it => A.texts.pick(it, 'label_') || (it.type === 'button' ? t('pnBtn') : ''); // 按钮没写名称就叫「参数」
  /** 译文比原文长：名称的字缩小到几成（最小七成），少压到旁边的东西。读数的字不变 */
  const wide = s => [...s].reduce((n, c) => n + (c > '\u2e80' ? 1 : .56), 0);
  function shrink(it, s) {
    if (it.type === 'button') return Math.min(1, Math.max(.5, (it.w - 12) / (wide(s) * (it.size || 13)))); // 字不能伸到按钮外面
    const own = A.texts.source(it, 'label_', A.code()); if (own == null || own === s) return 1;
    const size = it.size || (it.type === 'text' ? 18 : 13), room = it.type === 'frame' ? it.w - 24 : Math.max(it.w, wide(own) * size) * (it.type === 'text' ? 1 : 1.25);
    return Math.min(1, Math.max(.7, room / (wide(s) * size)));
  }
  const MAX_SIZE = 3000; // 图形宽高上限：拖拽、输入框、读取都用它，不然保存后再打开会变小
  const newId = () => Math.random().toString(36).slice(2, 9);
  // ---- 设备变量和画面上的小面板 ----
  const MAX_VARS = 60, hasVars = type => !['text', 'frame', 'value', 'button', 'lamp', 'html'].includes(type); // 能挂变量的是设备
  const isPile = it => it.type === 'orebin', MAX_PROBES = 12; // 矿仓：勾了「显示」的变量就是物料计，从左到右，画在仓里，不另出小面板
  const onCard = it => isPile(it) ? [] : (it.vars || []).filter(v => v.show), probes = it => (it.vars || []).filter(v => v.show).slice(0, MAX_PROBES);
  const DROP = 25, dropTo = x => Math.round(Math.min(95, Math.max(5, x)) * 10) / 10, where = (v, i, n) => v.pos ?? (i + .5) / n * 100;
  const varName = v => A.texts.pick(v, 'label_') || (A.byId.has(v.point) ? A.name(A.byId.get(v.point)) : v.wait?.[1] || '—');
  /** 变量现在的读数。没接上、断线、质量不好都显示「—」 */
  function reading(v) {
    if (v.point == null || !A.byId.has(v.point)) return { text: '—', na: true };
    const n = A.now(v.point); if (n.p && (v.unit || v.dec != null)) n.p = { ...n.p, unit: v.unit || n.p.unit, decimals: v.dec ?? n.p.decimals };
    return n.fresh ? { text: A.fmt(n.p?.kind === 'bool' ? n.v : n.v * (v.mul ?? 1), n.p), alarm: n.over, out: n.out } : { text: '—', na: true };
  }
  /** 矿仓现在的样子：每支物料计的高度占满仓高度几成；没有数 = null，不当成空的 */
  function heapOf(it) {
    const high = it.high ?? 9, own = probes(it), list = own.map((v, i) => { const r = reading(v); return { u: where(v, i, own.length) / 100, f: r.na ? null : A.now(v.point).v * (v.mul ?? 1) / high, name: varName(v), text: r.text, cls: r.alarm ? 'alarm' : r.out ? 'out' : r.na ? 'na' : '' }; }).sort((a, b) => a.u - b.u);
    const first = own[0]; return { w: it.w, h: it.h, high, slope: Math.tan((it.angle ?? 37) * Math.PI / 180) * (it.span ?? 24) / high, drop: it.drop ?? DROP, empty: t('pileNone'), unit: first && A.disp.get('show_unit') ? first.unit || A.byId.get(first.point)?.unit || '' : '', size: it.size, probes: list };
  }
  const cardAt = it => it.card || { dx: 0, dy: DRAW.foot(it) + 36 };
  /** 小面板的内容；返回 [svg, 宽, 高]。数值那一栏留够宽，数值变化时框不跟着跳 */
  function cardSvg(it) {
    const rows = onCard(it).map(v => [varName(v), reading(v)]), name = Math.max(...rows.map(r => wide(r[0]) * 12)), val = Math.max(72, ...rows.map(r => wide(r[1].text) * 14)), w = Math.round(name + val + 28), hh = rows.length * 20 + 8;
    const esc = x => String(x).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
    return [`<rect class="vbg" width="${w}" height="${hh}" rx="4"/>` + rows.map(([n, r], i) => `<text class="vname" x="8" y="${i * 20 + 19}">${esc(n)}</text><text class="vval${r.alarm ? ' alarm' : r.out ? ' out' : r.na ? ' na' : ''}" x="${w - 8}" y="${i * 20 + 19}" text-anchor="end">${esc(r.text)}</text>`).join(''), w, hh];
  }
  let clipboard = []; // 编辑时复制的设备、管线；换一张画面也能粘贴

  /** 画面数据只认这些字段、数字必须是数字，按白名单重建：从服务器、文件、离线快照来的都先过一遍（会拼进 SVG） */
  function clean(d) {
    const num = (v, def, lo = -20000, hi = 20000) => typeof v === 'number' && Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : def;
    const used = new Set(), id = v => { let k = typeof v === 'string' && /^[\w-]{1,40}$/.test(v) ? v : newId(); while (used.has(k)) k = newId(); used.add(k); return k; };
    const bind = b => { const o = {}; for (const k of ['run', 'fault', 'value', 'level']) if (Number.isInteger(b?.[k])) o[k] = b[k]; for (const k of ['on', 'min', 'max', 'mul']) if (Number.isFinite(b?.[k])) o[k] = b[k]; for (const k of ['runBit', 'faultBit']) if (Number.isInteger(b?.[k]) && b[k] >= 0 && b[k] <= 31) o[k] = b[k]; if (b?.runBit != null && o.runBit == null) delete o.run; if (b?.faultBit != null && o.faultBit == null) delete o.fault; if (b?.mul != null && o.mul == null) delete o.value; if (b?.inv != null && typeof b.inv !== 'boolean') delete o.run; if (b?.invF != null && typeof b.invF !== 'boolean') delete o.fault; /* 位号、系数、反向不对就不绑，不按整个数判断 */ for (const k of ['inv', 'invF']) if (b?.[k] === true) o[k] = true; return o; };
    const wait = (b, w) => { const o = {}; for (const k of SIG) { const g = w?.[k]; if (!Number.isInteger(b?.[k]) && Array.isArray(g) && g.length === 2 && /^[A-Z]$/.test(g[0]) && typeof g[1] === 'string' && g[1] && g[1].length <= 1024) o[k] = [g[0], g[1]]; } const ok = bind({ ...b, run: 1, fault: 1, value: 1, level: 1 }); for (const k of SIG) if (ok[k] == null) delete o[k]; return Object.keys(o).length ? { wait: o } : {}; };
    const okItem = i => DRAW.TYPES.includes(i.type) || A.parts.is(i.type) /* 停用、库里没有的部件也留着 */ || (i.type === 'html' && typeof i.el === 'string' && BACK.WID.test(i.el));
    const arr = a => Array.isArray(a) ? a.filter(x => x && typeof x === 'object') : [];
    const variable = v => { const o = { id: typeof v.id === 'string' && /^[\w-]{1,40}$/.test(v.id) ? v.id : newId() }; for (const c of ['zh', 'sr', 'en']) if (typeof v['label_' + c] === 'string' && v['label_' + c]) o['label_' + c] = v['label_' + c].slice(0, 80); if (Number.isInteger(v.point)) o.point = v.point; else if (Array.isArray(v.wait) && v.wait.length === 2 && /^[A-Z]$/.test(v.wait[0]) && typeof v.wait[1] === 'string' && v.wait[1] && v.wait[1].length <= 1024) o.wait = [v.wait[0], v.wait[1]]; if (typeof v.unit === 'string' && v.unit) o.unit = v.unit.slice(0, 20); if (Number.isInteger(v.dec) && v.dec >= 0 && v.dec <= 6) o.dec = v.dec; if (Number.isFinite(v.mul)) o.mul = v.mul; if (v.show === true) o.show = true; if (Number.isFinite(v.pos) && v.pos >= 0 && v.pos <= 100) o.pos = v.pos; return o; };
    const extra = i => ({ ...(arr(i.vars).length ? { vars: arr(i.vars).slice(0, MAX_VARS).map(variable) } : {}), ...(Number.isFinite(i.card?.dx) && Number.isFinite(i.card?.dy) ? { card: { dx: num(i.card.dx, 0), dy: num(i.card.dy, 0) } } : {}) });
    const key = v => typeof v === 'string' && A.panel.KEY.test(v), nth = v => Number.isInteger(v) && v >= 0 && v <= 200;
    return tidy({ w: num(d?.w, 1500, 300, 6000), h: num(d?.h, 800, 200, 6000), ...(key(d?.panel) ? { panel: d.panel, ...(d.hidden === true ? { hidden: true } : {}) } : {}),
      items: arr(d?.items).filter(okItem).map(i => { const [w, hh] = DRAW.size(i.type), min = i.type === 'html' ? 1 : 20, max = i.type === 'html' ? 6000 : MAX_SIZE, o = { id: id(i.id), type: i.type, x: num(i.x, 0), y: num(i.y, 0), w: num(i.w, w, min, max), h: num(i.h, hh, min, max), bind: bind(i.bind), ...wait(i.bind, i.wait), ...extra(i) }; if (i.type === 'html') o.el = i.el; for (const c of ['zh', 'sr', 'en']) if (typeof i['label_' + c] === 'string') o['label_' + c] = i['label_' + c].slice(0, i.type === 'text' && d.panel ? 200 : 80); /* 面板里的说明文字可以长一点 */ if (typeof i.g === 'string' && /^[\w-]{1,40}$/.test(i.g)) o.g = i.g; for (const k of ['row', 'col']) if (nth(i[k])) o[k] = i[k]; if (typeof i.unit === 'string' && i.unit) o.unit = i.unit.slice(0, 20); if (Number.isInteger(i.dec) && i.dec >= 0 && i.dec <= 6) o.dec = i.dec; if (i.tab === true) o.tab = true; if (key(i.open)) o.open = i.open; if (num(i.rot)) o.rot = num(i.rot, 0, -360, 360); if (num(i.size)) o.size = num(i.size, 13, 8, 80); for (const k of ['flip', 'rev']) if (i[k] === true) o[k] = true; if (i.neat === true && o.rot) o.neat = true; if (isPile(i)) { for (const k of ['rot', 'neat', 'flip', 'rev']) delete o[k]; /* 不能转、不能镜像 */ if (num(i.high)) o.high = num(i.high, 9, .1, 10000); if (Number.isFinite(i.drop)) o.drop = num(i.drop, DROP, 5, 95); if (Number.isFinite(i.span)) o.span = num(i.span, 24, .5, 1000); if (Number.isFinite(i.angle)) o.angle = num(i.angle, 37, 10, 60); } if (DRAW.COLOR.test(i.liquid || '') && typeof i.liquid === 'string') o.liquid = i.liquid.toLowerCase(); return o; }),
      pipes: arr(d?.pipes).map(p => ({ id: id(p.id), pts: arr(p.pts).filter(q => Array.isArray(q) && q.length === 2 && q.every(Number.isFinite)).map(q => [num(q[0]), num(q[1])]), medium: MEDIA.includes(p.medium) ? p.medium : 'slurry', thick: num(p.thick, 8, 2, 40), bind: bind(p.bind), ...wait(p.bind, p.wait) })).filter(p => p.pts.length > 1) });
  }
  /** 数据面板只有三层：标签页 → 分组 → 读数。放错的、指向不存在分组的一律移到最外层，读数不能因此消失 */
  function tidy(d) {
    const of = new Map(d.items.filter(i => i.type === 'frame').map(i => [i.id, i])); for (const i of d.items) if (i.type !== 'frame') delete i.tab;
    for (const i of d.items) if (i.g != null && !(of.has(i.g) && (i.type !== 'frame' || (!i.tab && of.get(i.g).tab)))) delete i.g;
    return d;
  }

  // 状态字取一位：负数按补码算（16 位的字也对），不用位运算符，免得第 31 位变成负数
  const bitOf = (v, n) => Math.floor((((Math.trunc(v) % 2 ** 32) + 2 ** 32) % 2 ** 32) / 2 ** n) % 2 === 1;
  /** 一台设备 / 一条管线现在的状态。断线或质量不好 = na，不沿用旧值装作在运行 */
  function stateOf(it) {
    const b = it.bind || {}, wt = it.wait || {}, bad = id => id != null && !A.now(id).fresh;
    const on = (id, lim, inv, bit) => (A.byId.get(id).kind !== 'bool' && bit != null ? bitOf(A.now(id).v, bit) : A.now(id).v > (A.byId.get(id).kind === 'bool' ? .5 : lim ?? .5)) !== !!inv;
    let state = 'free';
    if (b.fault != null && !bad(b.fault) && on(b.fault, .5, b.invF, b.faultBit)) state = 'fault';
    else if ((b.run != null && bad(b.run)) || (b.fault != null && bad(b.fault)) || wt.run || wt.fault) state = 'na'; // 故障信号收不到，也不能说它运行正常
    else if (b.run != null) state = on(b.run, b.on, b.inv, b.runBit) ? 'run' : 'stop';
    const out = { state, level: null, text: '', flag: state === 'fault' ? '!' : '' };
    if (b.level != null) { if (bad(b.level)) { out.noLevel = true; out.flag ||= '?'; } /* 不知道液位 ≠ 空的 */ else { const lo = b.min ?? 0, hi = b.max ?? 100; out.level = hi > lo ? (A.now(b.level).v - lo) / (hi - lo) : 0; } }
    else if (wt.level) { out.noLevel = true; out.flag ||= '?'; }
    if (isPile(it)) { out.heap = heapOf(it); const p = out.heap.probes; if (p.some(x => x.f == null)) { out.noLevel = true; out.flag ||= '?'; } else if (p.length) out.level = Math.max(...p.map(x => x.f)); out.alarm = p.some(x => x.cls === 'alarm'); }
    if (b.value == null && wt.value) { out.text = out.bare = '—'; out.noValue = true; }
    if (b.value != null) { const n = A.now(b.value); if (n.p && (it.unit || it.dec != null)) n.p = { ...n.p, unit: it.unit || n.p.unit, decimals: it.dec ?? n.p.decimals }; const v = n.p?.kind === 'bool' ? n.v : n.v * (b.mul ?? 1); out.text = n.fresh ? A.fmt(v, n.p) : '—'; out.bare = n.fresh ? A.fmt(v, n.p, false) : '—'; out.noValue = !n.fresh; out.alarm = n.over; out.out = n.fresh && n.out; }
    return out;
  }

  function sampleData() {
    const it = (type, x, y, zh, sr, en, more = {}) => { const [w, hh] = DRAW.size(type); return { id: newId(), type, x, y, w, h: hh, label_zh: zh, label_sr: sr, label_en: en, bind: {}, ...more }; };
    const pp = (medium, ...pts) => ({ id: newId(), pts, medium, thick: 8, bind: {} });
    return { w: 1500, h: 800, items: [
      it('frame', 20, 20, '磨矿', 'Mlevenje', 'Grinding', { w: 760, h: 740 }), it('frame', 800, 20, '浮选和脱水', 'Flotacija i odvodnjavanje', 'Flotation and dewatering', { w: 680, h: 740 }),
      it('bin', 60, 80, '料仓', 'Bunker', 'Ore bin'), it('conveyor', 60, 270, '给料皮带', 'Transporter', 'Feed conveyor'), it('sagmill', 330, 240, '半自磨机', 'SAG mlin', 'SAG mill'), it('sump', 545, 420, '泵池', 'Pumpni sanduk', 'Sump'), it('pump', 555, 590, '渣浆泵', 'Muljna pumpa', 'Slurry pump'), it('cyclone', 670, 90, '旋流器', 'Hidrociklon', 'Cyclone'), it('ballmill', 270, 490, '球磨机', 'Kuglični mlin', 'Ball mill'),
      it('mixer', 840, 90, '搅拌槽', 'Mešalica', 'Conditioner'), it('flotation', 1030, 110, '浮选槽 1', 'Ćelija 1', 'Cell 1'), it('flotation', 1220, 110, '浮选槽 2', 'Ćelija 2', 'Cell 2'), it('thickener', 1090, 390, '浓密机', 'Zgušnjivač', 'Thickener'), it('filterpress', 850, 590, '压滤机', 'Filter presa', 'Filter press'), it('fan', 850, 400, '风机', 'Ventilator', 'Blower'),
      it('value', 60, 440, '给矿量', 'Ulaz rude', 'Feed rate'), it('value', 1330, 340, '底流浓度', 'Gustina', 'Underflow density'),
    ], pipes: [pp('solid', [110, 210], [110, 272]), pp('solid', [280, 290], [340, 290]), pp('slurry', [490, 290], [595, 290], [595, 420]), pp('slurry', [555, 460], [520, 460], [520, 630], [570, 630]), pp('slurry', [582, 592], [582, 582], [660, 582], [660, 120], [675, 120]), pp('slurry', [705, 90], [705, 60], [890, 60], [890, 95]), pp('slurry', [705, 220], [705, 560], [470, 560], [470, 545]), pp('slurry', [940, 180], [1030, 180]), pp('slurry', [1180, 180], [1220, 180]), pp('slurry', [1295, 225], [1295, 330], [1210, 330], [1210, 395]), pp('slurry', [1210, 500], [1210, 640], [1070, 640]), pp('air', [935, 420], [1000, 420], [1000, 260], [1105, 260], [1105, 225])] };
  }

  /** 列在页面上的画面：隐藏的数据面板不列；正在看的那张总要列着，不然下拉框对不上 */
  const listed = () => list.filter(x => !x.data.hidden || x.id === cur);
  const firstId = () => (list.find(x => !x.data.hidden) || list[0])?.id ?? null;
  async function load(here) { const first = !list,  [got] = await Promise.all([A.offline ? A.offline.screens : A.call('/screens'), A.parts.load(), A.texts.renew(), !A.offline && A.only == null && A.disp.load()]); if (!here()) return; if (!A.offline && A.only == null) A.drawTabs(); /* 显示设置可能刚改过 */ list = got.map(s => ({ ...s, data: clean(s.data) })); list.sort((a, b) => a.sort - b.sort || a.id - b.id); if (!list.some(s => s.id === cur && !(first && s.data.hidden) /* 上次看的后来隐藏了，重新打开不停在它上面 */)) cur = firstId(); }

  /** arg：{screen, item} = 打开哪张、定位哪台；keep = 只是换一张看，不重新取全部画面 */
  A.pages.flow = async (v, arg, here) => {
    v.className = 'flush'; if (!list || !(A.offline || arg?.keep)) await load(here);
    if (!here()) return; if (arg?.screen && list.some(s => s.id === arg.screen)) cur = arg.screen;
    try { if (cur) localStorage.setItem(KEEP, cur); } catch { /* 存不了就算了 */ }
    if (checking && !A.offline) { await loadChecks(); if (!here()) return; }
    if (!list.length) { v.className = ''; v.append(h('div', { class: 'empty' }, t(!A.meta.can_edit && A.disp.get('screens') ? 'dsNoScreens' : 'noScreens'), A.meta.can_edit && h('div', { class: 'row' }, A.meta.can_import && h('button', { class: 'primary', onclick: () => A.manage.pick() }, t('importData')), h('button', { onclick: () => create(sampleData()) }, t('sample')), h('button', { onclick: () => create({ w: 1500, h: 800, items: [], pipes: [] }) }, t('newScreen')), A.meta.can_import && h('button', { onclick: () => importNew().catch(A.fail) }, t('bgImport')))), A.meta.can_import && h('p', { class: 'muted' }, t('imHint')), A.meta.can_import && h('p', { class: 'muted' }, t('bgHint'))); if (A.meta.can_edit) A.manage.drop(v); return; }
    if (editNext) { editNext = false; if (A.meta.can_edit && innerWidth > 760) { await edit(v, list.find(x => x.id === cur), here); return; } }
    (list.find(x => x.id === cur).data.panel ? viewPanel : view)(v, here, arg?.item);
  };
  async function loadChecks() { checks = new Map((await A.call('/screens/checks')).map(c => [c.screen_id + '/' + c.item_id, c])); return checks; }
  /** 选一个 HTML / SVG / 图片文件，读好、清洗好 */
  function pickBack() {
    return new Promise(res => {
      const f = h('input', { type: 'file', accept: '.html,.htm,.svg,.png,.jpg,.jpeg,.webp,.bmp,.gif', oncancel: () => res(null), onchange: async () => {
        A.toast(t('loading'), 20000);
        try { const b = await BACK.load(f.files[0]); A.toast(b.lost.script || b.lost.link ? t('bgLost', { x: b.lost.script, y: b.lost.link }) : t('bgOk'), b.lost.link ? 9000 : 4000); res(b); }
        catch (e) { A.toast(TXT[e.message] ? t(e.message) : t('bgRead'), 9000); res(null); }
      } }); f.click();
    });
  }
  /** 文件里写了 data-tag="位号" 或 "A:位号" 的元素自动绑好（data-bind = run / fault / value / level，不写就看点的类型） */
  function autoBind(tags) {
    const out = [];
    for (const g of tags) {
      const m = /^([A-Z]):(.+)$/.exec(g.tag), hit = A.points.filter(p => A.usable(p) && (p.item_id === g.tag || (m && p.source === m[1] && p.item_id === m[2]))); if (hit.length !== 1) continue; // 两个来源都有、又没写来源的不猜
      const k = ['run', 'fault', 'value', 'level'].includes(g.bind) ? g.bind : hit[0].kind === 'bool' ? 'run' : 'value'; out.push({ id: newId(), type: 'html', el: g.el, x: 0, y: 0, w: 1, h: 1, bind: { [k]: hit[0].id } });
    }
    return out;
  }
  async function importNew() { const b = await pickBack(); if (b) await create({ w: b.w, h: b.h, items: autoBind(b.tags), pipes: [] }, b.html, true); }
  /** 底图正文单独取，记在画面上；版本对不上说明刚被别人改过，重新读列表 */
  async function backOf(s) {
    if (!s.has_html) return ''; if (typeof s.html === 'string') return s.html;
    const r = await A.call(`/screens/${s.id}/html`, { slow: true }); if (r.version !== s.version) throw Error(t('changed'));
    return (s.html = r.html);
  }
  async function create(data, html, open) {
    const s = { name_zh: '', name_sr: '', name_en: '' }; if (!await askName(s)) return; if (html) await A.transfer('wincc_import');
    const r = await A.call('/screens', { method: 'POST', slow: true, body: { ...s, sort: (list?.length || 0) + 1, data, ...(html ? { html } : {}) } }).catch(A.fail); if (r) { cur = r.id; editNext = open; await A.go('flow'); }
  }
  function askName(s) {
    return new Promise(res => {
      let ok = false; const f = h('div', { class: 'form' }, ['zh', 'sr', 'en'].map((c, i) => [h('label', { htmlFor: 'n' + c }, t(['nZh', 'nSr', 'nEn'][i])), h('input', { id: 'n' + c, maxLength: 80, value: s['name_' + c] || '', oninput: e => { s['name_' + c] = e.target.value.trim(); } })]).flat());
      A.dialog(t('newScreen'), f, [[t('cancel'), '', null], [t('ok'), 'primary kb-save', () => { if (!s.name_zh && !s.name_sr && !s.name_en) { A.toast(t('needName')); return false; } ok = true; /* 没写的语言留空，服务器会翻译 */ }]]).addEventListener('close', () => res(ok));
    });
  }

  // ---- 画布：平移、缩放（鼠标滚轮 / 两指） ----
  // bound：看画面时只能看画面自己的宽高以内（缩小到整张为止，拖不出去）；编辑时照旧可以拖到外面
  const spun = (it, cx, cy) => it.rot ? `transform="rotate(${it.rot} ${cx} ${cy})"` : '';
  const turn = (deg, x, y, way = 1) => { const a = way * (deg || 0) * Math.PI / 180, c = Math.cos(a), s = Math.sin(a); return [x * c - y * s, x * s + y * c]; };
  function canvas(data, bound) {
    const svg = document.createElementNS(NS, 'svg'), root = document.createElementNS(NS, 'g'); svg.append(root);
    const c = { svg, root, data, box: null, els: new Map(), back: null }, pts = new Map(); let pinch = 0;
    let clip = null; // 看画面时画面外面的东西裁掉（留白处不露出来，也点不到）
    if (bound) { const cp = document.createElementNS(NS, 'clipPath'); cp.id = 'stageClip'; clip = document.createElementNS(NS, 'rect'); cp.append(clip); svg.prepend(cp); root.setAttribute('clip-path', 'url(#stageClip)'); }
    c.fit = () => { c.room = null; c.whole = true; c.box = bound ? [0, 0, data.w, data.h] : [-20, -20, data.w + 40, data.h + 40]; set(); };
    /** 把视野限在画面里：比画面宽（高）的那个方向居中；room = 定位设备时右边 / 下边给小窗让出的像素 */
    function limit() {
      const W = svg.clientWidth, H = svg.clientHeight; if (!W || !H) return;
      const [x, y, w, h] = c.box, min = Math.min(W / data.w, H / data.h), k = c.whole ? min : Math.max(min, Math.min(W / w, H / h)), vw = W / k, vh = H / k;
      const at = (from, all, vis, room) => vis >= all && !room ? (all - vis) / 2 : Math.min(Math.max(0, all - vis) + room / k, Math.max(Math.min(0, (all - vis) / 2), from));
      c.box = [at(x + w / 2 - vw / 2, data.w, vw, c.room?.r || 0), at(y + h / 2 - vh / 2, data.h, vh, c.room?.b || 0), vw, vh]; c.whole = k <= min * 1.001;
    }
    const place = () => { const m = svg.getScreenCTM(), r = svg.getBoundingClientRect(); if (m) c.back?.place([m.a, 0, 0, m.d, m.e - r.x, m.f - r.y]); };
    const set = c.set = () => { if (bound) limit(); svg.setAttribute('viewBox', c.box.join(' ')); place(); };
    const ro = new ResizeObserver(bound ? set : place); ro.observe(svg);
    /** 换底图；元素的位置按这份底图重新量，找不到的元素返回出来 */
    c.setBack = async (stage, html) => {
      c.back?.remove(); c.back = null; const gone = [], my = c.backSeq = (c.backSeq || 0) + 1; if (!html) return gone;
      const b = await BACK.mount(stage, html, data.w, data.h); if (my !== c.backSeq) { b.remove(); return gone; }
      c.back = b; place(); for (const it of data.items) if (it.type === 'html') { const q = b.box(it.el); if (q) Object.assign(it, q); else gone.push(it); } return gone;
    };
    c.at = e => { const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse()); return [p.x, p.y]; };
    c.zoom = (f, x, y) => { const most = bound ? Math.max(data.w, data.h * svg.clientWidth / (svg.clientHeight || 1)) : data.w * 4 /* 整张都看得见时有多宽 */, w = Math.min(most, Math.max(120, c.box[2] * f)); f = w / c.box[2]; c.box = [x - (x - c.box[0]) * f, y - (y - c.box[1]) * f, w, c.box[3] * f]; c.whole = false; set(); };
    /** 转到一台设备：放大到看得清，闪几下。win = 旁边会开小窗，给它留位置 */
    c.goto = (it, win = true) => { const r = c.rect(it), slim = innerWidth <= 760, k = svg.clientHeight / (svg.clientWidth || 1) || .6, w = slim ? Math.max(r.w * 1.7, r.h * 5 / k, 200) : Math.max(r.w * 5, Math.min(data.w, 520)); c.box = [r.x + r.w / 2 - w / 2, r.y + r.h / 2 - w * k * (slim ? .2 : .5), w, w * k]; /* 手机上小窗占下半边，设备放在上面 */ c.whole = false; c.room = !win ? null : slim ? { b: svg.clientHeight * .6 } : { r: 320 }; set(); root.querySelector('.found')?.remove(); const e = document.createElementNS(NS, 'rect'); e.setAttribute('class', 'found'); for (const [a, b] of [['x', r.x - 8], ['y', r.y - 8], ['width', r.w + 16], ['height', r.h + 16], ['rx', 8]]) e.setAttribute(a, b); root.append(e); };
    c.rect = it => { if (!it.pts) { if (!it.rot) return it; const [a, b] = turn(it.rot, it.w / 2, 0), [e, f] = turn(it.rot, 0, it.h / 2), w = 2 * (Math.abs(a) + Math.abs(e)), hh = 2 * (Math.abs(b) + Math.abs(f)); return { x: it.x + (it.w - w) / 2, y: it.y + (it.h - hh) / 2, w, h: hh }; } const x = it.pts.map(p => p[0]), y = it.pts.map(p => p[1]), a = Math.min(...x), b = Math.min(...y); return { x: a, y: b, w: Math.max(...x) - a, h: Math.max(...y) - b }; };
    /** 键盘走到的设备不在视野里：平移过去，不改大小 */
    c.reveal = it => { const r = c.rect(it), [x, y, w, hh] = c.box; if (r.x >= x && r.y >= y && r.x + r.w <= x + w && r.y + r.h <= y + hh) return; c.box = [r.x + r.w / 2 - w / 2, r.y + r.h / 2 - hh / 2, w, hh]; c.room = null; set(); };
    c.step = f => c.zoom(f, c.box[0] + c.box[2] / 2, c.box[1] + c.box[3] / 2);
    svg.addEventListener('wheel', e => { e.preventDefault(); c.zoom(e.deltaY > 0 ? 1.15 : 1 / 1.15, ...c.at(e)); }, { passive: false });
    c.down = e => { pts.set(e.pointerId, [e.clientX, e.clientY]); c.moved = false; pinch = 0; };
    c.move = e => {
      const p = pts.get(e.pointerId); if (!p) return;
      const k = 1 / svg.getScreenCTM().a, dx = e.clientX - p[0], dy = e.clientY - p[1]; if (!c.moved && Math.hypot(dx, dy) < 5 && pts.size === 1) return;
      if (!c.moved) { c.moved = true; try { svg.setPointerCapture(e.pointerId); } catch { /* 已经松开 */ } }
      pts.set(e.pointerId, [e.clientX, e.clientY]);
      if (pts.size === 2) { const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) c.zoom(pinch / d, ...c.at({ clientX: (a[0] + b[0]) / 2, clientY: (a[1] + b[1]) / 2 })); pinch = d; } else { c.box[0] -= dx * k; c.box[1] -= dy * k; set(); }
    };
    c.up = e => { pts.delete(e.pointerId); pinch = 0; };
    c.draw = () => {
      c.els.clear(); c.cards = []; root.replaceChildren(); c.back?.reset(); c.back?.resize(data.w, data.h); clip?.setAttribute('width', data.w); clip?.setAttribute('height', data.h);
      const add = (o, cls, html) => { const g = document.createElementNS(NS, 'g'); g.dataset.id = o.id; g.setAttribute('class', cls); g.innerHTML = html; root.append(g); c.els.set(o.id, g); return g; };
      for (const it of data.items.filter(i => i.type === 'frame')) one(it);
      for (const p of data.pipes) { const g = add(p, `pipeG ${MEDIA.includes(p.medium) ? p.medium : 'slurry'}`, DRAW.pipe(p) + `<path class="pipeHit" d="${DRAW.pipePath(p.pts)}"/>`); g.style.setProperty('--t', p.thick || 8); if (bound && opens(p)) { g.classList.add('dev'); for (const [k, x] of [['tabindex', -1], ['role', 'button'], ['aria-label', kindOf(p)]]) g.setAttribute(k, x); } }
      for (const it of data.items.filter(i => i.type !== 'frame')) one(it);
      for (const it of data.items.filter(i => onCard(i).length)) { const g = document.createElementNS(NS, 'g'), at = cardAt(it); g.dataset.id = it.id; g.setAttribute('class', 'vcard'); g.setAttribute('transform', `translate(${it.x + at.dx} ${it.y + at.dy})`); root.append(g); c.cards.push([it, g]); }
      function one(it) { const g = add(it, 'it', `<rect class="hit" width="${it.w}" height="${it.h}" ${spun(it, it.w / 2, it.h / 2)} ${it.type === 'frame' ? 'style="pointer-events:none"' : ''}/>` + DRAW.item(it, label(it), shrink(it, label(it)))); g.setAttribute('transform', `translate(${it.x} ${it.y})`); g.classList.add('t-' + it.type); if (bound && (it.type === 'button' || opens(it))) for (const [k, x] of [['tabindex', 0], ['role', 'button'], ['aria-label', label(it) || kindOf(it)]]) g.setAttribute(k, x); if (bound && it.type !== 'button' && opens(it)) g.classList.add('dev'); }
      c.refresh();
    };
    c.refresh = () => { for (const [it, g] of c.cards) { const svg_ = cardSvg(it)[0]; if (g.dataset.svg !== svg_) g.innerHTML = g.dataset.svg = svg_; } for (const it of data.items) { const st = stateOf(it); if (it.type === 'button' && it.open && A.panel.bad(it.open)) st.flag = '!'; if (it.type === 'html' && c.back?.apply(it, st)) st.text = ''; DRAW.apply(c.els.get(it.id), st); } for (const p of data.pipes) { const s = stateOf(p).state, g = c.els.get(p.id); for (const k of ['run', 'stop', 'na', 'free']) g.classList.toggle(k, s === k); } };
    c.fit(); return c;
  }

  // ---- 全屏 ----
  // 能用浏览器的真全屏就用（手机顺便锁横屏）。iPhone 网页和安卓 App 外壳不支持，改成铺满页面：
  // 嵌在系统里时由外层 Wincc.vue 铺满，手机竖着拿时它把画面转 90°
  const root = document.documentElement, IN_APP = /WorkRecordApp\//.test(navigator.userAgent);
  let isFull = false, real = false, fsWide = true, fullBtn = null;
  const tell = () => { if (parent !== window) parent.postMessage({ type: 'wincc-full', on: isFull, wide: fsWide }, location.origin); };
  function setFull(on) {
    isFull = on; root.classList.toggle('full', on); if (fullBtn) fullBtn.textContent = t(on ? 'fullExit' : 'full'); if (on) document.querySelector('.screenNav .on')?.scrollIntoView({ block: 'nearest' }); tell();
  }
  async function enterFull() {
    setFull(true); if (IN_APP || !document.fullscreenEnabled) return;
    try { await root.requestFullscreen(); real = true; await orient(); } catch { /* 浏览器不给：保持铺满页面 */ }
  }
  /** 手机真全屏时横竖跟着画面走；宽画面锁不了横屏就退回铺满页面，由外层把画面转过来 */
  async function orient() {
    if (!real || !matchMedia('(pointer:coarse)').matches || Math.min(screen.width, screen.height) >= 600) return;
    try { await screen.orientation.lock(fsWide ? 'landscape' : 'portrait'); }
    catch { if (fsWide && parent !== window) { real = false; document.exitFullscreen().catch(() => {}); } }
  }
  function leaveFull() { if (!isFull) return; real = false; setFull(false); if (document.fullscreenElement) document.exitFullscreen().catch(() => {}); }
  document.addEventListener('fullscreenchange', () => { if (real && !document.fullscreenElement) leaveFull(); }); // 按 Esc 或手机返回退出的
  A.leaveFull = leaveFull;
  // 折叠手机全屏时展开了：里面的大屏横竖都放得下，放开锁住的方向；合上时再按手机处理
  let small = Math.min(screen.width, screen.height) < 600;
  addEventListener('resize', () => { const now = Math.min(screen.width, screen.height) < 600; if (now === small) return; small = now; if (!real) return; if (small) orient(); else try { screen.orientation.unlock(); } catch { /* 不支持锁方向 */ } });

  // ---- 看 ----
  const LEG = [['run', '#7ccf8a'], ['stop', '#c3ccd5'], ['fault', '#f08a8a'], ['na', '#e6eaee']];
  /** 这台设备有哪些信号：[文案, 点编号 或 null, 第几位, 还没接上的 [来源, 位号]] */
  const sigs = it => [['bRun', 'run', it.bind?.runBit], ['bFault', 'fault', it.bind?.faultBit], ['bValue', 'value'], ['bLevel', 'level']].map(([k, s, bit]) => [k, A.byId.has(it.bind?.[s]) ? it.bind[s] : null, bit, it.wait?.[s]]).filter(r => r[1] != null || r[3]);
  const kindOf = it => t(it.pts ? 'pipe' : A.parts.is(it.type) && !A.parts.of(it.type) ? 'partGone' : 't_' + it.type);
  /** 设备怎么称呼：有名称用名称；转换来的画面名称常常写在旁边的文字上，找最近的一段（单位不算），写明是「附近」 */
  function title(s, it) {
    const kind = kindOf(it), own = label(it); if (own) return own; if (it.pts) return kind; let best = null, far = 120;
    for (const x of s.data.items) { if (x.type !== 'text') continue; const w = label(x); if (w.length < 3 || !(/\d/.test(w) || w.length > 3) || (w.includes('/') && w.length < 7)) continue; const d = Math.hypot(Math.max(0, x.x - it.x - it.w, it.x - x.x - x.w), Math.max(0, x.y - it.y - it.h, it.y - x.y - x.h)); if (d < far) { far = d; best = w; } }
    return best ? t('near', { x: kind, y: best }) : kind;
  }
  /** 状态怎么说：阀说打开 / 关闭 */
  const word = it => { const st = shown(it); return t(DRAW.opens(it.type) && (st === 'run' || st === 'stop') ? 'v_' + st : 's_' + st); };
  const opens = it => sigs(it).length > 0 || !!it.vars?.length; // 点了有弹窗
  /** 要到现场核对的：有运行、故障、液位的设备；只显示数值的不算，想核对也能点开记 */
  const meters = it => isPile(it) ? probes(it).map(v => ['pileMeter', A.byId.has(v.point) ? v.point : null, null, v.wait]).filter(r => r[1] != null || r[3]) : [];
  const toCheck = it => sigs(it).some(r => r[0] !== 'bValue') || meters(it).length > 0;
  /** 一张画面里各状态有几台（只有数值、没有运行故障信号的不算；收不到数的算「没有数据」） */
  const parts = s => [...s.data.items, ...s.data.pipes];
  const shown = it => { const st = stateOf(it); if (isPile(it) && st.noLevel && st.state !== 'fault') return 'na'; /* 有物料计没数：不算正常，也不能核对成「一致」 */ return st.state !== 'free' ? st.state : st.noValue || st.noLevel ? 'na' : st.text || st.level != null ? 'live' : 'free'; };
  const count = s => { const n = { run: 0, stop: 0, fault: 0, na: 0, live: 0, free: 0 }; for (const it of parts(s)) n[shown(it)]++; return n; };
  /** 液面现在画在几成高 */
  const full = it => { const l = stateOf(it).level; return l == null ? '—' : Math.round(Math.min(1, Math.max(0, l)) * 100) + '%'; };
  /** 选画面的下拉：流程图和数据面板分开列 */
  function picker(optText) {
    const opt = x => h('option', { value: x.id, selected: x.id === cur }, optText(x)), a = list.filter(x => !x.data.panel), b = listed().filter(x => x.data.panel), opts = new Map(), make = x => { const o = opt(x); opts.set(x, o); return o; };
    const pick = h('select', { class: 'screenPick', 'aria-label': t('flow'), onchange: e => A.go('flow', { screen: +e.target.value, keep: true }) }, b.length ? [a.length > 0 && h('optgroup', { label: t('flow') }, a.map(make)), h('optgroup', { label: t('panels') }, b.map(make))] : a.map(make));
    return [pick, opts];
  }
  let navTop = 0, navFocus = false; // 从按钮换过来的，焦点还给现在这一张； 换画面后保持原来滚到的位置
  /** 大屏全屏时把所有画面摊开成一排排按钮（什么时候显示由 app.css 决定）。数据面板弹出来看，不退出全屏。返回 [元素, 刷新名称和故障数] */
  function screenNav(goto) {
    const cells = [...list.filter(x => !x.data.panel), ...listed().filter(x => x.data.panel)].map(x => { const n = h('span', { class: 'navName' }), f = h('b', { class: 'navFault' }); return { x, n, f, e: h('button', { class: 'navBtn' + (x.data.panel ? ' navPanel' : '') + (x.id === cur ? ' on' : ''), 'aria-current': x.id === cur ? 'page' : null, onclick: () => x.data.panel ? A.panel.open(x.data.panel) : (navFocus = true, goto(x.id)) }, n, f) }; });
    const e = h('nav', { class: 'screenNav', 'aria-label': t('flow'), onscroll: () => { navTop = e.scrollTop; }, onkeydown: ev => { // 方向键只移动焦点，回车才换画面
      const all = cells.map(c => c.e), i = all.indexOf(document.activeElement), cols = all.filter(b => b.offsetTop === all[0].offsetTop).length, to = { ArrowRight: i + 1, ArrowLeft: i - 1, ArrowDown: i + cols, ArrowUp: i - cols, Home: 0, End: all.length - 1 }[ev.key]; if (i < 0 || to == null) return; ev.preventDefault(); all[to]?.focus(); } }, cells.map(c => c.e));
    return [e, faults => { for (const { x, n, f, e } of cells) { const name = A.disp.title(x), bad = x.data.panel ? (A.panel.bad(x.data.panel) ? '!' : '') : String(faults.get(x) || ''); if (n.textContent !== name) n.textContent = name; if (f.textContent !== bad) f.textContent = bad; e.classList.toggle('hot', !!bad); const tip = (x.data.panel ? t('panels') + ' · ' : '') + name + (bad ? ` · ${t('s_fault')} ${bad}` : ''); if (e.title !== tip) { e.title = tip; e.setAttribute('aria-label', tip); } } }];
  }
  /** 隐藏 / 重新显示一张数据面板：只改列不列出来，按钮、网址、找设备照样打开它 */
  async function setHidden(s, on) {
    const data = { ...s.data }; if (on) data.hidden = true; else delete data.hidden;
    await A.call('/screens/' + s.id, { method: 'PUT', slow: true, body: { base_version: s.version, name_zh: s.name_zh || '', name_sr: s.name_sr || '', name_en: s.name_en || '', data } });
    if (on && cur === s.id) cur = list.find(x => x.id !== s.id && !x.data.hidden)?.id ?? cur; // 正在看的就是它：换到别的画面
    A.toast(t(on ? 'pnHidden' : 'pnShown'), on ? 8000 : 4000);
  }
  /** 数据面板当一张画面看 */
  function viewPanel(v, here, focus) {
    if (isFull) leaveFull(); const s = list.find(x => x.id === cur), edits = A.meta.can_edit && !A.offline, box = h('div', { class: 'pn' }), all = listed(), at = all.indexOf(s), hop = d => A.go('flow', { screen: all[(at + d + all.length) % all.length].id, keep: true });
    const flip = async e => { const b = e.currentTarget; b.disabled = true; try { await setHidden(s, !s.data.hidden); if (!here()) return; await A.go('flow'); } catch (x) { b.disabled = false; A.fail(x); } };
    const [pick] = picker(A.disp.title), many = all.length > 1;
    v.replaceChildren(h('div', { class: 'flowBar' }, many && h('button', { title: t('prevScreen'), 'aria-label': t('prevScreen'), onclick: () => hop(-1) }, '‹'), pick, many && h('button', { title: t('nextScreen'), 'aria-label': t('nextScreen'), onclick: () => hop(1) }, '›'), h('span', { class: 'grow' }), h('button', { class: 'findBtn', onclick: () => A.manage.find() }, t('find')),
      !A.offline && h('button', { class: 'hideS', onclick: () => A.panel.link(s.data.panel) }, t('pnEmbed')),
      edits && h('button', { class: 'hideS', title: t('pnHideTip'), onclick: flip }, t(s.data.hidden ? 'pnShow' : 'pnHide')),
      edits && [h('button', { class: 'hideS', onclick: () => edit(v, s, here).catch(A.fail) }, t('edit')), A.meta.can_import && h('button', { class: 'hideS', onclick: () => A.manage.pick() }, t('importData')), h('button', { class: 'hideS', onclick: () => A.manage.open().catch(A.fail) }, t('manage'))]), h('div', { class: 'pnPage' }, box));
    A.panel.mount(box, () => list.find(x => x.id === s.id), focus); A.onTexts = () => A.panel.redraw(); if (edits) A.manage.drop(v);
    const keys = e => { if (e.repeat || e.target.closest?.('input,select,dialog,.twin') || e.ctrlKey || e.metaKey || e.altKey) return; if (e.key === '/') A.manage.find(); else if (e.key === 'PageDown' && many) hop(1); else if (e.key === 'PageUp' && many) hop(-1); else return; e.preventDefault(); };
    addEventListener('keydown', keys); A.cleanup = () => removeEventListener('keydown', keys);
  }
  function view(v, here = () => true, focus = null) {
    const all = listed(), s = all.find(x => x.id === cur), c = canvas(s.data, true), stage = h('div', { class: 'stage' + (A.disp.get('show_labels') ? '' : ' noLabels') + (A.disp.get('show_values') ? '' : ' noValues') }, c.svg), edits = A.meta.can_edit && !A.offline;
    const goto = id => A.go('flow', { screen: id, keep: true }), many = all.length > 1, [nav, renav] = many ? screenNav(goto) : [];
    const hop = d => { const a = nav?.offsetParent ? all.filter(x => !x.data.panel) : all /* 画面摊开时翻页跳过数据面板，不然会退出全屏 */; navFocus = !!document.activeElement?.closest?.('.screenNav'); goto(a[(a.indexOf(s) + d + a.length) % a.length].id); };
    const faults = new Map(), optText = x => { const n = count(x).fault; faults.set(x, n); return A.disp.title(x) + (n ? `  ⚠ ${n}` : ''); }, [pick, opts] = picker(optText);
    // 图例就是计数，点一下在这种状态的设备之间一台台跳
    const turn = {}, nums = {}, legend = h('div', { class: 'legend' }, LEG.map(([k, col]) => h('button', { class: 'leg', title: t('legTip'), onclick: () => { const a = parts(s).filter(i => shown(i) === k); if (!a.length) return; const it = a[turn[k] = ((turn[k] ?? -1) + 1) % a.length]; c.goto(it); show(it); } }, h('i', { style: `background:${col}` }), t('s_' + k), nums[k] = h('b', {}, '0'))));
    const tally = () => { const n = count(s); for (const k in nums) { nums[k].textContent = n[k]; nums[k].parentElement.classList.toggle('hot', k === 'fault' && n[k] > 0); } opts.forEach((o, x) => { const w = optText(x); if (document.activeElement !== pick && o.textContent !== w) o.textContent = w; }); renav?.(faults); };
    const checkBtn = edits && h('button', { class: checking ? 'on ckBtn' : 'ckBtn', title: t('ckTip'), onclick: () => { checking = !checking; A.go('flow', { screen: cur, keep: true }); } }, t('ck'));
    const bar = h('div', { class: many ? 'flowBar hasNav' : 'flowBar' }, many && h('button', { class: 'hop', title: t('prevScreen'), 'aria-label': t('prevScreen'), onclick: () => hop(-1) }, '‹'), pick, many && h('button', { class: 'hop', title: t('nextScreen'), 'aria-label': t('nextScreen'), onclick: () => hop(1) }, '›'), legend, h('span', { class: 'grow' }),
      h('button', { class: 'findBtn', onclick: () => A.manage.find() }, t('find')), checkBtn,
      edits && [h('button', { class: 'hideS', onclick: () => edit(v, s, here).catch(A.fail) }, t('edit')), A.meta.can_import && h('button', { class: 'hideS', onclick: () => A.manage.pick() }, t('importData')), h('button', { class: 'hideS', onclick: () => A.manage.open().catch(A.fail) }, t('manage'))],
      !edits && A.meta.can_export && h('button', { class: 'hideS', onclick: () => saveHtml().catch(A.fail) }, t('saveHtml')),
      fullBtn = h('button', { class: 'fullBtn', onclick: () => isFull ? leaveFull() : enterFull() }, t(isFull ? 'fullExit' : 'full')));
    fsWide = s.data.w > s.data.h; if (isFull) { tell(); orient(); } // 全屏时换画面，横竖跟着画面走
    const zoom = h('div', { class: 'zoom' }, [['+', 'zoomIn', () => c.step(1 / 1.3)], ['−', 'zoomOut', () => c.step(1.3)], ['⤢', 'zoomAll', () => c.fit()]].map(([x, k, fn]) => h('button', { title: t(k), 'aria-label': t(k), onclick: fn }, x))); stage.append(zoom);
    v.replaceChildren(bar, nav || '', checking && edits ? checkBar() : '', h('div', { class: 'flowArea' }, stage));
    A.kb.rove(c.root, '.dev,.t-button', g => { const it = parts(s).find(i => i.id === g.dataset.id); if (it) c.reveal(it); });
    let info = null, open = null, sync = null; const notes = new Map(); // 写了一半的说明
    const redraw = () => { c.draw(); badges(); tally(); };
    const top = navTop; redraw();
    if (nav) { nav.scrollTop = top; const on = nav.querySelector('.on'); on.scrollIntoView({ block: 'nearest' }); if (navFocus) on.focus({ preventScroll: true }); } navFocus = false; // 名称填好、行高定了再滚
    A.onTexts = () => { redraw(); nav?.querySelector('.on').scrollIntoView({ block: 'nearest' }); /* 译文后到，行高会变 */ A.panel.redraw(); }; if (edits) A.manage.drop(v);
    const first = focus && parts(s).find(i => i.id === focus); if (first) { const win = opens(first); c.goto(first, win); if (win) show(first); }
    backOf(s).then(x => x && here() && c.setBack(stage, x)).then(() => { if (!here()) return; redraw(); if (first) c.goto(first, !!open); }).catch(e => { if (here()) A.fail(e); });

    function facts(it) {
      const b = it.bind || {}, rows = sigs(it);
      return h('dl', {}, h('dt', {}, '●'), h('dd', {}, word(it)), rows.map(([k, id, bit, wt]) => { if (id == null) return [h('dt', {}, t(k)), h('dd', { class: 'waiting' }, t('waiting'), h('br'), h('small', {}, wt.join(':')))]; const n = A.now(id), num = n.p.kind !== 'bool'; if (num && bit != null) { n.v = +bitOf(n.v, bit); n.p = { ...n.p, kind: 'bool' }; } else if (num && k === 'bValue') n.v *= b.mul ?? 1; /* 和图上显示的一样 */ return [h('dt', {}, t(k)), h('dd', { title: n.p.item_id }, (n.fresh ? A.fmt(n.v, n.p) + (k === 'bLevel' ? ` · ${full(it)}` : '') : '— ' + t('s_na')), h('br'), h('small', { class: 'muted' }, A.pshow(n.p)))]; }).flat());
    }
    /** 弹窗里的设备变量。返回 [元素, 只刷新读数的函数] */
    function varRows(it) {
      const rows = (it.vars || []).map(v => { const val = h('b'), btn = !A.offline && v.point != null && A.byId.has(v.point) && h('button', { onclick: () => A.twin.open(it, title(s, it), v.point) }, t('trend')), tag = v.wait ? v.wait.join(':') : A.byId.get(v.point)?.item_id || '';
        return [h('div', { class: 'vrow', title: tag }, h('span', {}, varName(v)), val, btn || h('span')), () => { const r = reading(v); val.textContent = r.text; val.className = r.alarm ? 'alarm' : r.out ? 'out' : r.na ? 'na' : ''; }]; });
      const fill = () => { for (const [, fn] of rows) fn(); }; fill();
      return [rows.length > 0 && h('div', { class: 'vlist' }, h('h4', {}, t('vars')), rows.map(r => r[0])), fill];
    }
    /** 键盘打开的（或焦点本来就在小窗里）：焦点进小窗，关了还给设备 */
    function show(it, quiet) { // quiet：只是重画，不去抢焦点
      const box = document.activeElement, pos = quiet && box?.tagName === 'INPUT' && info?.contains(box) ? [box.selectionStart, box.selectionEnd] : null, from = open, inside = !!info?.contains(document.activeElement); open = it; info?.remove(); info = sync = null; if (inside && !it && from) c.els.get(from.id)?.focus({ preventScroll: true }); if (!it) { if (c.room) { c.room = null; c.set(); } return; }
      const rows = sigs(it), st = shown(it), ids = [...new Set(rows.map(r => r[1]).filter(x => x != null))];
      const [vl, fill] = varRows(it), all_ = [...new Set([...ids, ...(it.vars || []).map(v => v.point).filter(x => x != null && A.byId.has(x))])];
      info = h('div', { class: it.vars?.length ? 'info wideInfo' : 'info' }, h('div', { class: 'row' }, h('b', { class: 'grow' }, title(s, it)), h('button', { onclick: () => show(null) }, t('close'))),
        ids.length || rows.length ? facts(it) : null, vl, /* 只有变量的设备不写「没绑信号」 */
        checking && edits && checkBox(it, st), h('div', { class: 'row' }, !A.offline && all_.length > 0 && h('button', { class: checking ? '' : 'primary', onclick: () => A.twin.open(it, title(s, it)) }, t('openTrend')), edits && hasVars(it.type) && h('button', { class: 'hideS', onclick: () => edit(v, s, here, it.id).catch(A.fail) }, t('editVars'))));
      stage.append(info); const same = pos && info.querySelector('.checkBox input'); if (same) { same.focus(); same.setSelectionRange(...pos); } else if (A.kb.on && (inside || !quiet && (A.kb.idle() || document.activeElement?.closest?.('.dev,.checkBar')))) { const main = !checking && info.querySelector('.primary'); if (main) main.focus(); else { info.tabIndex = -1; info.focus(); } } // 核对时不停在「一致」上，免得误按
      if (it.vars?.length) { const check = sync; sync = () => { fill(); if (check) check(); else info?.querySelector('dl')?.replaceWith(facts(it)); }; }
      sync ||= () => info?.querySelector('dl')?.replaceWith(facts(it));
    }

    // 现场核对：一台台看「图上显示的」和「现场的」是不是一样
    function todo() { return parts(s).filter(toCheck); }
    function result(it) { return checks.get(s.id + '/' + it.id); }
    function mark(it) { const r = result(it); return !r ? 'none' : r.stale ? 'stale' : r.result; }
    function badges() {
      c.root.querySelectorAll('.badge').forEach(x => x.remove()); if (!checking || !edits) return;
      for (const it of parts(s).filter(i => toCheck(i) || (sigs(i).length && result(i)))) { const m = mark(it), r = c.rect(it); if (r.x >= s.data.w || r.y >= s.data.h || r.x + r.w <= 0 || r.y + r.h <= 0) continue; /* 整个在画面外：裁掉了，不挂标记 */ const g = document.createElementNS(NS, 'g'); g.setAttribute('class', 'badge ' + m); g.setAttribute('transform', `translate(${Math.min(r.x + r.w, s.data.w - 11)} ${Math.max(r.y, 11)})`); g.innerHTML = `<circle r="10"/><text y="5" text-anchor="middle">${{ none: '?', stale: '!', ok: '✓', bad: '✗' }[m]}</text>`; c.root.append(g); }
    }
    function checkBar() {
      const a = todo(), done = a.filter(i => ['ok', 'bad'].includes(mark(i))).length, bad = a.filter(i => mark(i) === 'bad').length, stale = a.filter(i => mark(i) === 'stale').length;
      return h('div', { class: 'checkBar' }, h('b', {}, t('ckDone', { x: done, y: a.length })), h('progress', { max: a.length || 1, value: done }), h('span', {}, t('ckBad', { x: bad })), stale > 0 && h('span', {}, t('ckStale', { x: stale })), h('span', { class: 'grow' }), h('button', { onclick: next }, t('ckNext')), A.meta.can_export && h('button', { class: 'hideS', onclick: () => A.manage.checksCsv().catch(A.fail) }, t('ckCsv')));
    }
    function next() { const a = todo(), i = a.findIndex(x => x.id === open?.id), it = [...a.slice(i + 1), ...a.slice(0, i + 1)].find(x => ['none', 'stale'].includes(mark(x))); if (!it) { A.toast(t('ckAll'), 4000); return; } c.goto(it); show(it); }
    function checkBox(it, st) {
      const r = result(it), says = h('small', { class: 'muted' }), note = h('input', { value: r?.note || '', maxLength: 300, placeholder: t('ckNote'), 'aria-label': t('ckNote'), oninput: e => { notes.set(it.id, e.target.value); } });
      if (notes.has(it.id)) note.value = notes.get(it.id);
      const lost = () => isPile(it) && !!stateOf(it).noLevel; // 故障时也一样：有物料计没数就不能说「一致」
      const ask = h('p'), okBtn = h('button', { class: r?.result === 'ok' && !r.stale ? 'on' : '', onclick: () => put('ok', true) }, t('ckOk'));
      const put = async (res, go) => {
        const now = shown(it); if (res === 'ok' && (now !== st || lost())) { A.toast(t('ckMoved', { x: word(it) }), 6000); show(it); return; } // 点的时候状态已经变了
        try { await A.call(`/screens/${s.id}/checks`, { method: 'PUT', body: { item_id: it.id, version: s.version, result: res, note: note.value.trim() } }); notes.delete(it.id); await loadChecks(); }
        catch (e) { A.fail(e); return; }
        if (!here()) return; badges(); v.querySelector('.checkBar')?.replaceWith(checkBar()); if (go) next(); else show(it);
      };
      sync = () => { st = shown(it); ask.textContent = t('ckAsk', { x: word(it) }); const blind = st === 'na' || st === 'free' || lost(); okBtn.disabled = blind; says.textContent = blind ? t('ckBlind') : r ? (r.stale ? t('ckChanged') : t('ckBy', { x: r.by, y: A.time(r.at) })) : t('ckNever'); info?.querySelector('dl')?.replaceWith(facts(it)); }; sync();
      return h('div', { class: 'checkBox' }, ask, h('div', { class: 'row' }, okBtn, h('button', { class: r?.result === 'bad' && !r.stale ? 'on' : 'danger', onclick: () => put('bad', false) }, t('ckNo'))), note,
        says, r && h('button', { onclick: () => put(null, false) }, t('ckClear')));
    }

    c.svg.onpointerdown = c.down; c.svg.onpointermove = c.move; c.svg.onpointercancel = c.up;
    // 单击看信息，双击直接弹出曲线。小窗会盖住设备，所以等一下、确定不是双击再打开；先描个框，让人知道点到了
    let wait = 0, tapped = null, tapAt = 0, far = [0, 0]; const untap = () => { clearTimeout(wait); wait = 0; tapped = null; c.root.querySelector('.tapped')?.classList.remove('tapped'); };
    const trendable = it => !checking && !A.offline && (sigs(it).some(r => r[1] != null) || (it.vars || []).some(v => A.byId.has(v.point)));
    c.svg.onpointerup = e => {
      const click = !c.moved && !(e.pointerType === 'mouse' && e.button); c.up(e); if (!click) { untap(); return; } const id = e.target.closest('[data-id]')?.dataset.id, it = parts(s).find(i => i.id === id); if (it?.type === 'button') { untap(); A.panel.open(it.open); return; }
      const hit = it && opens(it) ? it : null, again = hit && hit === tapped && e.timeStamp - tapAt < 350 && Math.hypot(e.clientX - far[0], e.clientY - far[1]) < 24; untap();
      if (again) { show(null); A.twin.open(hit, title(s, hit)); return; } if (!hit || !trendable(hit)) { show(hit); return; }
      tapped = hit; tapAt = e.timeStamp; far = [e.clientX, e.clientY]; c.els.get(hit.id)?.classList.add('tapped'); wait = setTimeout(() => { untap(); if (here()) show(hit); }, 300);
    };
    const keys = e => {
      if (e.defaultPrevented || e.target.closest?.('input,select,dialog,.twin') || e.ctrlKey || e.metaKey || e.altKey) return;
      const dev = (e.key === 'Enter' || e.key === ' ') && document.activeElement?.closest?.('.dev'); if (dev) { e.preventDefault(); if (!e.repeat) { untap(); show(parts(s).find(i => i.id === dev.dataset.id)); } return; }
      const btn = (e.key === 'Enter' || e.key === ' ') && document.activeElement?.closest?.('.t-button'); if (btn) { e.preventDefault(); if (!e.repeat) A.panel.open(s.data.items.find(i => i.id === btn.dataset.id)?.open); return; }
      if (e.key === '/') A.manage.find(); else if (e.key === 'Escape' && open) show(null); else if (e.key === 'Escape' && A.twin.isOpen()) A.twin.close(); else if (e.key === 'Escape' && isFull) leaveFull(); else if (e.key === 'PageDown' && many) hop(1); else if (e.key === 'PageUp' && many) hop(-1); else if (e.key === '+') c.step(1 / 1.3); else if (e.key === '-') c.step(1.3); else if (e.key === '0') c.fit(); else return; e.preventDefault();
    };
    addEventListener('keydown', keys); A.cleanup = () => { untap(); removeEventListener('keydown', keys); };
    let seen = A.pointsAt; // 点表重新取过，看看等着的信号有没有来
    A.onLive = () => { if (seen !== A.pointsAt) { seen = A.pointsAt; const was = open && JSON.stringify(open); if (!A.offline && adopt(s)) { redraw(); if (open && JSON.stringify(open) !== was) show(open, true); /* 别的设备接上了，不动正在看的 */ } } c.refresh(); tally(); if (!open) return; sync?.(); /* 只更新读数：小窗重建会丢掉正在填的、滚到的和焦点 */ };
  }
  /** 下载单个 HTML：程序 + 画面 + 此刻的数值，不联网也能看 */
  async function saveHtml() {
    await A.transfer('wincc_html'); await A.flow.load(); if (A.denied) return; // 能看的画面可能刚改过
    const all = list; for (const s of all) await backOf(s); // 等的时候切换画面会换掉 list
    const get = f => fetch(f, { cache: 'no-store' }).then(r => { if (!r.ok) throw Error(f + ' ' + r.status); return r.text(); });
    const [css, ...js] = await Promise.all(['app.css', 'i18n.js', 'draw.js', 'backdrop.js', 'chart.js', 'app.js', 'keys.js', 'display.js', 'trendview.js', 'parts.js', 'texts.js', 'screen.js', 'panel.js', 'manage.js', 'pages.js'].map(get)), safe = s => s.replace(/<\/(script)/gi, '<\\/$1').replace(/<!--/g, '<\\!--');
    const data = JSON.stringify({ lang: A.lang, view: A.disp.mine, meta: { sources: A.meta.sources }, points: A.points, screens: all, parts: A.parts.used(all.flatMap(s => s.data.items)), texts: A.texts.used(all), live: { ...A.live, faults: undefined }, lost: A.lost }).replace(/</g, '\\u003c');
    const page = `<!doctype html><html lang="${A.locale()}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WinCC</title><style>${css}</style></head><body><header id="bar"><nav id="tabs" role="tablist"></nav><div id="sources"></div></header><p id="notice" hidden></p><main id="view"></main><div id="toast"></div><datalist id="pointList"></datalist><datalist id="pointListAll"></datalist><script id="offlineData" type="application/json">${data}<\/script>${js.map(x => `<script>${safe(x)}<\/script>`).join('')}<script>APP.start()<\/script></body></html>`;
    if (A.denied) return; await A.download(`WinCC_${A.stamp()}.html`, page, 'text/html');
  }

  const fileName = s => `${(s.name_en || s.name_zh || s.name_sr || 'screen').replace(/[\\/:*?"<>|]/g, '_')}.wincc.json`;
  /** 画面 → 文件：点编号换成 [来源, 位号]，别的服务器上也对得上；没接上的信号一起带走 */
  function toFile({ name_zh, name_sr, name_en, data, html }) {
    const d = structuredClone(data), tags = {}, ids = new Map(); let n = 0;
    const put = (src, tag) => { const key = src + ':' + tag; if (!ids.has(key)) { ids.set(key, ++n); tags[n] = [src, tag]; } return ids.get(key); };
    for (const o of [...d.items, ...d.pipes]) { o.bind ||= {}; for (const k of SIG) { const p = A.byId.get(o.bind[k]); if (o.bind[k] != null && !p) throw Error(t('noTag')); /* 宁可不导出，也不能悄悄少一个信号 */ const g = p ? [p.source, p.item_id] : o.wait?.[k]; if (g) o.bind[k] = put(...g); else delete o.bind[k]; } delete o.wait; for (const v of o.vars || []) { const p = A.byId.get(v.point); if (v.point != null && !p) throw Error(t('noTag')); const g = p ? [p.source, p.item_id] : v.wait; if (g) v.point = put(...g); delete v.wait; } }
    return { wincc_screen: 1, name_zh, name_sr, name_en, data: d, ...(html ? { html } : {}), tags, ...((p => p.length ? { parts: p } : {})(A.parts.used(d.items))) };
  }
  /** 画面用到的点，浏览器里的点表还没有（刚接上的），先重新取一次 */
  const known = async all => { if (all.some(s => parts(s).some(o => SIG.some(k => o.bind?.[k] != null && !A.byId.has(o.bind[k])) || (o.vars || []).some(v => v.point != null && !A.byId.has(v.point))))) await A.loadPoints(); };
  /** 点表里出现了等着的信号：正在看的画面马上接上，和服务器读取时一样 */
  function adopt(now) { if (!list) return 0; const m = new Map(A.points.map(p => [p.source + ':' + p.item_id, p.id])); let n = 0; for (const s of new Set(now ? [...list, now] : list)) for (const o of parts(s)) for (const k of Object.keys(o.wait || {})) { const id = m.get(o.wait[k].join(':')); if (id == null) continue; o.bind[k] = id; delete o.wait[k]; if (!Object.keys(o.wait).length) delete o.wait; n++; }
    for (const s of new Set(now ? [...list, now] : list)) for (const v of parts(s).flatMap(o => o.vars || [])) { const id = v.wait && m.get(v.wait.join(':')); if (id == null || v.wait == null) continue; v.point = id; delete v.wait; n++; } return n; }
  // manage.js 用
  A.flow = { all: () => list || [], forget: () => { list = null; },  load: async () => { await load(() => !A.denied); if (list) await known(list); }, known, clean, stateOf, adopt, label, backOf, toFile, fileName, sigs, meters, shown, parts, title, word, kindOf, toCheck, loadChecks, blank: () => create({ w: 1500, h: 800, items: [], pipes: [] }), importBack: () => importNew(), saveHtml, setHidden };

  // ---- 编辑 ----
  async function edit(v, s, here = () => true, varsOf = null) {
    A.twin.close(); // 不然在曲线窗里按删除、方向键会动到画面上选中的设备
    let html = await backOf(s); if (!here()) return; A.cleanup?.(); A.cleanup = null; // 看画面时的快捷键先撤掉。底图单独放，撤回只记是第几份，不把几 MB 正文复制一百遍
    const data = structuredClone(s.data), names = { name_zh: s.name_zh, name_sr: s.name_sr, name_en: s.name_en }, c = canvas(data), stage = h('div', { class: 'stage editing' }, c.svg), side = h('div', { class: 'side' });
    let off = [0, 0]; // 改宽高时内容一共挪了多少：撤销时，还没画完的管线照着挪回去
    let many = []; // 多选的编号（2 个以上时 sel = null）
    let sel = null, drag = null, pipe = null, tap = 0, dirty = false, past = [], future = [], cand = null; // cand = 点中了、还没绑信号的底图元素
    const backs = html ? ['', html] : ['']; let impSeq = 0, saving = false; // impSeq：换底图要读文件、排版，后一次操作开始后前一次作废
    const snap = () => JSON.stringify({ data, names, bg: backs.indexOf(html), off }), over = document.createElementNS(NS, 'g'); let last = snap();
    c.svg.append(over); c.svg.setAttribute('tabindex', 0); c.svg.setAttribute('aria-label', t('flow'));
    const get = () => data.items.find(i => i.id === sel) || data.pipes.find(p => p.id === sel) || (cand?.id === sel ? cand : undefined);
    const bound = o => SIG.some(k => o.bind?.[k] != null || o.wait?.[k]);
    /** 底图元素绑了信号才存进画面，全部解绑就去掉 */
    function sync() { if (cand && bound(cand)) { data.items.push(cand); cand = null; } const o = get(); if (o?.type === 'html' && o !== cand && !bound(o)) { data.items = data.items.filter(i => i !== o); cand = o; } }
    const round = n => Math.round(n / SNAP) * SNAP;
    // ---- 多选：Ctrl / Shift 点选或框选；底图元素挪不动，不参加 ----
    const find = id => data.items.find(i => i.id === id) || data.pipes.find(p => p.id === id);
    const objs = () => many.map(find).filter(Boolean);
    const chosen = () => many.length ? objs() : [get()].filter(o => o && o.type !== 'html');
    const moveBy = (o, dx, dy) => { if (o.pts) o.pts = o.pts.map(p => [p[0] + dx, p[1] + dy]); else { o.x += dx; o.y += dy; } };
    function select(ids) { cand = null; if (ids.length > 1) { sel = null; many = ids; } else { many = []; sel = ids[0] || null; } marks(); props(); }
    const toggle = id => { if (find(id)?.type === 'html') return; const now = chosen().map(o => o.id); select(now.includes(id) ? now.filter(x => x !== id) : [...now, id]); };
    const selectAll = () => select([...data.items, ...data.pipes].filter(o => o.type !== 'html').map(o => o.id));
    /** 对齐到选中内容整体的边或中线（按看到的外框，转过的图形和管线也算） */
    function align(how) {
      const list = objs(), boxes = list.map(o => c.rect(o)), x1 = Math.min(...boxes.map(r => r.x)), x2 = Math.max(...boxes.map(r => r.x + r.w)), y1 = Math.min(...boxes.map(r => r.y)), y2 = Math.max(...boxes.map(r => r.y + r.h));
      list.forEach((o, i) => { const r = boxes[i], dx = { left: x1 - r.x, center: (x1 + x2 - r.w) / 2 - r.x, right: x2 - r.w - r.x }[how] ?? 0, dy = { top: y1 - r.y, middle: (y1 + y2 - r.h) / 2 - r.y, bottom: y2 - r.h - r.y }[how] ?? 0; moveBy(o, Math.round(dx), Math.round(dy)); });
      changed();
    }
    /** 均匀分布：两头的不动，中间的挪到间隙相等 */
    function spread(axis) {
      const size = axis === 'x' ? 'w' : 'h', list = objs().map(o => ({ o, r: c.rect(o) })).sort((a, b) => a.r[axis] + a.r[size] / 2 - b.r[axis] - b.r[size] / 2); if (list.length < 3) return;
      const first = list[0].r, last_ = list.at(-1).r, gap = (last_[axis] + last_[size] - first[axis] - list.reduce((n, q) => n + q.r[size], 0)) / (list.length - 1); let at = first[axis] + first[size] + gap;
      for (const { o, r } of list.slice(1, -1)) { const d = Math.round(at - r[axis]); moveBy(o, axis === 'x' ? d : 0, axis === 'y' ? d : 0); at += r[size] + gap; }
      changed();
    }
    /** 和第一个选中的图形一样宽 / 高（中心不动） */
    function same(k) { const [ref, ...rest] = objs().filter(o => !o.pts); for (const o of rest) { const d = ref[k] - o[k]; o[k] = ref[k]; o[k === 'w' ? 'x' : 'y'] -= Math.round(d / 2); } changed(); props(); }
    /** 数据面板：同一组里粘贴的几项整块往下（放不下就往上）挪到空行，相互位置不变；放不下返回 false，画面不动 */
    function freeRows(made, src) {
      const placed = [];
      for (const from of new Set(made.filter(o => o.row != null).map(o => src.get(o)))) {
        const mine = made.filter(o => o.row != null && src.get(o) === from), g = mine[0].g, used = new Set([...data.items, ...placed].filter(i => i.g === g && i.row != null).map(i => i.row + '/' + (i.col ?? 0))), rows = mine.map(o => o.row), lo = -Math.min(...rows), hi = 200 - Math.max(...rows);
        const k = [...Array.from({ length: hi + 1 }, (_, n) => n), ...Array.from({ length: -lo }, (_, n) => -n - 1)].find(k => mine.every(o => !used.has(o.row + k + '/' + (o.col ?? 0)))); if (k == null) return false; for (const o of mine) o.row += k; placed.push(...mine);
      }
      return true;
    }
    function copy() { const list = chosen(); if (list.length) clipboard = structuredClone(list); }
    function paste(from = clipboard) {
      if (!from.length) return; const ids = new Map(from.map(o => [o.id, newId()])), made = structuredClone(from);
      const src = new Map(made.map(o => [o, o.g])); // 原来在哪一组：从两组粘过来的要分开排，不能落在同一格
      for (const o of made) { o.id = ids.get(o.id); if (ids.has(o.g)) o.g = ids.get(o.g); else if (o.g != null && !data.items.some(i => i.type === 'frame' && i.id === o.g)) delete o.g; /* 从别的画面粘来的分组这里没有 */ moveBy(o, 20, 20); }
      if (data.panel && !freeRows(made, src)) { A.toast(t('pnFull'), 5000); return; }
      for (const o of made) (o.pts ? data.pipes : data.items).push(o);
      sel = null; many = made.map(o => o.id); if (made.length === 1) { sel = many[0]; many = []; } changed(); props();
    }
    /** 每改一处调一次：记进撤回、重画 */
    /** 改了画面宽高：全部内容整体挪到中间（一次撤销就退回）。有底图的画面不挪，元素是对着底图摆的 */
    function resize(k, x) {
      data[k] = x;
      // 只按看得见的东西居中：点选用的透明框不算，否则一个空白文字之类看不见的元素会把整张图顶偏
      const unseen = [...c.root.querySelectorAll('.hit, .htmlLiq')]; unseen.forEach(e => e.setAttribute('display', 'none'));
      const seen = c.root.getBBox(); unseen.forEach(e => e.removeAttribute('display'));
      const b = html || !(seen.width || seen.height) ? null : seen, dx = b ? Math.round(data.w / 2 - b.x - b.width / 2) : 0, dy = b ? Math.round(data.h / 2 - b.y - b.height / 2) : 0;
      for (const i of data.items) { i.x += dx; i.y += dy; }
      for (const p of data.pipes) p.pts = p.pts.map(q => [q[0] + dx, q[1] + dy]);
      shift(dx, dy);
      changed(); c.fit();
    }
    const shift = (dx, dy) => { off = [off[0] + dx, off[1] + dy]; if (pipe) for (const q of pipe) { q[0] += dx; q[1] += dy; } }; // 正在画、还没画完的管线一起挪
    function changed(redraw = true) { sync(); const n = snap(); if (n === last) return; past.push(last); if (past.length > 100) past.shift(); future = []; last = n; dirty = true; if (redraw) paint(); buttons(); }
    function jump(from, to) { if (!from.length) return; to.push(last); last = from.pop(); const o = JSON.parse(last), resized = o.data.w !== data.w || o.data.h !== data.h; shift(o.off[0] - off[0], o.off[1] - off[1]); for (const k of Object.keys(data)) delete data[k]; Object.assign(data, o.data); Object.assign(names, o.names); dirty = true; cand = null; if (!get()) sel = null; impSeq++; if (backs[o.bg] !== html) { html = backs[o.bg]; showBack(); } paint(); props(); buttons(); if (resized) c.fit(); }
    const showBack = () => c.setBack(stage, html).then(() => { paint(); props(); });
    function paint() { c.draw(); marks(); }
    const frameOf = o => { if (DRAW.sloped(o)) o = c.rect(o); /* 连支腿一起框住 */ return `<g ${spun(o, o.x + o.w / 2, o.y + o.h / 2)}><rect class="sel" x="${o.x - 4}" y="${o.y - 4}" width="${o.w + 8}" height="${o.h + 8}"/></g>`; };
    function marks() {
      if (!pipe && many.length) { over.innerHTML = objs().map(o => o.pts ? `<path class="sel" d="${DRAW.pipePath(o.pts)}"/>` : frameOf(o)).join(''); return; }
      const o = get(); if (pipe) { over.innerHTML = `<path class="sel" d="${DRAW.pipePath(pipe)}"/>` + pipe.map(p => `<circle class="handle pt" cx="${p[0]}" cy="${p[1]}" r="5"/>`).join(''); return; }
      over.innerHTML = !o ? '' : o.pts ? o.pts.map((p, i) => `<circle class="handle pt" data-pt="${i}" cx="${p[0]}" cy="${p[1]}" r="7"/>`).join('') : frameOf(o) + `<g ${spun(o, o.x + o.w / 2, o.y + o.h / 2)}>` + (o.type === 'html' ? '' : `<rect class="handle" data-size="1" x="${o.x + o.w - 2}" y="${o.y + o.h - 2}" width="13" height="13" rx="2"/>`) + '</g>';
    }
    const pick = id => { if (sel === id && !many.length) return; many = []; if (cand?.id !== id) cand = null; sel = id; marks(); props(); };
    /** 选中底图上的元素：绑过的直接选那一项 */
    function pickEl(e) { if (!e) return; many = []; const old = data.items.find(i => i.type === 'html' && i.el === e.el); cand = old ? null : { id: newId(), type: 'html', bind: {}, ...e }; sel = old?.id || cand.id; marks(); props(); }

    const second = e => e.pointerType === 'touch' && !e.isPrimary; // 第二根手指只用来缩放，不选、不拖、不加拐点
    c.svg.onpointerdown = e => {
      if (e.button) return;
      if (second(e)) { if (!drag && !pipe) c.down(e); return; }
      const [x, y] = c.at(e);
      if (pipe) { const fast = e.timeStamp - tap < 400; tap = e.timeStamp; addPt(x, y); if (fast && pipe.length > 1) endPipe(true); return; } // 每点一下都重画，浏览器的 dblclick 不一定来，自己算
      const o = get(), d = e.target.dataset, adding = e.ctrlKey || e.metaKey || e.shiftKey;
      const hitId = () => e.target.closest('[data-id]')?.dataset.id || data.items.filter(i => i.type === 'frame' && x > i.x && x < i.x + i.w && y > i.y && y < i.y + 34).at(-1)?.id;
      if (adding && !d.size && !d.pt) {
        const id = hitId(); if (id) { toggle(id); return; }
        drag = { box: true, x, y, x2: x, y2: y, id: e.pointerId }; try { c.svg.setPointerCapture(e.pointerId); } catch { /* 模拟事件没有指针 */ } return;
      }
      const chute = !adding && !many.length && e.target.closest('.chute'); if (chute) { pick(hitId()); const n = get(); drag = { chute: n, x, old: n.drop, from: n.drop ?? DROP, id: e.pointerId }; try { c.svg.setPointerCapture(e.pointerId); } catch { /* 模拟事件没有指针 */ } return; }
      const card = !adding && e.target.closest('.vcard'); if (card) { pick(card.dataset.id); const n = get(); drag = { card: n, x, y, from: { ...cardAt(n) }, id: e.pointerId }; try { c.svg.setPointerCapture(e.pointerId); } catch { /* 模拟事件没有指针 */ } return; }
      if (many.length && many.includes(hitId())) drag = { group: objs().map(q => ({ q, from: structuredClone(q) })), hit: hitId(), x, y };
      else if (d.size) drag = { o, size: true, x, y, w: o.w, h: o.h, cx: o.x + o.w / 2, cy: o.y + o.h / 2 };
      else if (d.pt) drag = { o, pt: +d.pt };
      else { pick(hitId() || null); const n = get(); if (n?.type === 'html') return; if (n) drag = n.pts ? { o: n, x, y, all: structuredClone(n.pts) } : { o: n, x, y, ox: n.x, oy: n.y }; else { c.down(e); return; } }
      drag.id = e.pointerId; try { c.svg.setPointerCapture(e.pointerId); } catch { /* 模拟事件没有指针 */ }
    };
    c.svg.onpointermove = e => {
      if (second(e)) { if (!drag && !pipe) c.move(e); return; }
      const [x, y] = c.at(e);
      if (pipe) { if (!pipe.length) return; const p = ortho(pipe.at(-1), x, y); over.firstChild?.setAttribute('d', DRAW.pipePath([...pipe, p])); return; }
      if (!drag) { c.move(e); return; }
      if (e.pointerId !== drag.id) return;
      if (drag.box) { drag.x2 = x; drag.y2 = y; marks(); over.insertAdjacentHTML('beforeend', `<rect class="sel box" x="${Math.min(x, drag.x)}" y="${Math.min(y, drag.y)}" width="${Math.abs(x - drag.x)}" height="${Math.abs(y - drag.y)}"/>`); return; }
      if (drag.chute) { const n = drag.chute, to = dropTo(drag.from + (x - drag.x) / n.w * 100); if (!drag.moved && Math.abs(x - drag.x) < 3) return; drag.moved = true; n.drop = to; c.refresh(); return; }
      if (drag.card) { const dx = round(x - drag.x), dy = round(y - drag.y); if (!drag.moved && !dx && !dy) return; drag.moved = true; drag.card.card = { dx: drag.from.dx + dx, dy: drag.from.dy + dy }; paint(); return; }
      if (drag.group) { const dx = round(x - drag.x), dy = round(y - drag.y); if (!drag.moved && !dx && !dy) return; drag.moved = true; for (const { q, from } of drag.group) { if (q.pts) q.pts = from.pts; else { q.x = from.x; q.y = from.y; } moveBy(q, dx, dy); } paint(); return; }
      const o = drag.o;
      if (drag.size) { // 按图形自己的方向算宽高；转过的图形改大小时，它的左上角留在原地
        const dx = x - drag.x, dy = y - drag.y, [ux, uy] = turn(o.rot, dx, dy, -1), [ax, ay] = turn(o.rot, -drag.w / 2, -drag.h / 2), px = drag.cx + ax, py = drag.cy + ay, side = n => Math.min(MAX_SIZE, Math.max(20, round(n)));
        o.w = side(drag.w + ux); o.h = side(drag.h + uy);
        if (o.rot) { const [bx, by] = turn(o.rot, -o.w / 2, -o.h / 2); o.x = Math.round(px - bx - o.w / 2); o.y = Math.round(py - by - o.h / 2); }
      }
      else if (drag.pt != null) o.pts[drag.pt] = [round(x), round(y)];
      else if (drag.all) { const dx = round(x - drag.x), dy = round(y - drag.y); o.pts = drag.all.map(p => [p[0] + dx, p[1] + dy]); }
      else { o.x = drag.ox + round(x - drag.x); o.y = drag.oy + round(y - drag.y); }
      paint();
    };
    c.svg.onpointerup = c.svg.onpointercancel = e => { if (second(e)) { c.up(e); return; } if (drag) { if (e.pointerId !== drag.id) return; const done = drag; drag = null;
      if (done.box) { // 整个框进去的才算选中
        const [x1, x2] = [done.x, done.x2].sort((a, b) => a - b), [y1, y2] = [done.y, done.y2].sort((a, b) => a - b);
        const inside = [...data.items, ...data.pipes].filter(o => { if (o.type === 'html') return false; const r = c.rect(o); return r.x >= x1 && r.y >= y1 && r.x + r.w <= x2 && r.y + r.h <= y2; }).map(o => o.id);
        select([...new Set([...chosen().map(o => o.id), ...inside])]); return;
      }
      if (done.chute && e.type === 'pointercancel') { if (done.old == null) delete done.chute.drop; else done.chute.drop = done.old; c.refresh(); return; } // 系统打断的（来电、切走）不算数
      if (done.chute && !done.moved) return;
      if (done.group && !done.moved) { pick(done.hit); return; } // 只点一下其中一个：改成单选
      changed(); props(); return; } const click = c.back && !sel && !pipe && !c.moved && e.type === 'pointerup' && !e.button; c.up(e); if (click) pickEl(c.back.at(...c.at(e))); };
    const ortho = (a, x, y) => Math.abs(x - a[0]) > Math.abs(y - a[1]) ? [round(x), a[1]] : [a[0], round(y)]; // 管线横平竖直
    function addPt(x, y) { const p = pipe.length ? ortho(pipe.at(-1), x, y) : [round(x), round(y)], q = pipe.at(-1); if (!q || q[0] !== p[0] || q[1] !== p[1]) pipe.push(p); marks(); }
    function endPipe(keep) { const p = pipe; pipe = null; pipeBtn.classList.remove('on'); hint.textContent = t('addHint'); if (keep && p.length > 1) { const n = { id: newId(), pts: p, medium: 'slurry', thick: 8, bind: {} }; data.pipes.push(n); sel = n.id; changed(); props(); } else marks(); }
    function add(type) { const [w, hh] = DRAW.size(type), [x, y, bw, bh] = c.box, n = { id: newId(), type, x: round(x + bw / 2 - w / 2), y: round(y + bh / 2 - hh / 2), w, h: hh, bind: {} }; const base = TXT['t_' + type]; if (!['value', 'lamp', 'frame', 'button'].includes(type)) [n.label_zh, n.label_sr, n.label_en] = base; if (type === 'button' && A.panel.all().length === 1) n.open = A.panel.all()[0].data.panel; while (data.items.some(i => i.x === n.x && i.y === n.y)) { n.x += 20; n.y += 20; } data.items.push(n); sel = n.id; changed(); props(); }
    function remove() { const gone = new Set(many.length ? many : [sel]); if (!sel && !many.length) return; cand = null; for (const i of data.items) if (gone.has(i.g)) delete i.g; data.items = data.items.filter(i => !gone.has(i.id)); data.pipes = data.pipes.filter(i => !gone.has(i.id)); sel = null; many = []; changed(); props(); }
    function dup() { const o = structuredClone(get()); o.id = newId(); if (o.pts) { o.pts = o.pts.map(p => [p[0] + 20, p[1] + 20]); data.pipes.push(o); } else { o.x += 20; o.y += 20; if (o.row != null) { const used = new Set(data.items.filter(i => i.g === o.g && (i.col ?? 0) === (o.col ?? 0)).map(i => i.row ?? 0)); let r = Math.min(200, Math.max(...used) + 1); while (r > 0 && used.has(r)) r--; if (used.has(r)) { A.toast(t('pnFull'), 5000); return; } o.row = r; } /* 表格里另找空行，不和原来的挤一格 */ data.items.push(o); } sel = o.id; changed(); props(); }
    function order(front) { const move = new Set(many.length ? many : [sel]); for (const k of ['items', 'pipes']) { const hit = data[k].filter(o => move.has(o.id)), rest = data[k].filter(o => !move.has(o.id)); data[k] = front ? [...rest, ...hit] : [...hit, ...rest]; } changed(); }

    async function importBack() {
      const my = ++impSeq, b = await pickBack(); if (!b) return; await A.transfer('wincc_import'); if (!here() || my !== impSeq) return; const before = data.items.length;
      if (!backs.includes(b.html)) backs.push(b.html); html = b.html; data.w = b.w; data.h = b.h;
      const gone = await c.setBack(stage, html); if (my !== impSeq || !here()) return; data.items = data.items.filter(i => !gone.includes(i));
      for (const n of autoBind(b.tags)) if (!data.items.some(i => i.type === 'html' && i.el === n.el)) data.items.push(Object.assign(n, c.back?.box(n.el)));
      sel = cand = null; many = []; changed(); props(); c.fit(); if (gone.length && before) A.toast(t('bgGone', { x: gone.length }), 8000);
    }
    async function dropBack() { if (!await A.ask(t('bgDropAsk'), t('bgDrop'), true)) return; impSeq++; html = ''; await c.setBack(stage, ''); data.items = data.items.filter(i => i.type !== 'html'); sel = cand = null; many = []; changed(); props(); }

    // 属性面板
    const field = (k, el) => [h('label', {}, t(k), el)], num = (o, k, def, opt = {}) => A.number(o[k] ?? def, x => { if (x == null) delete o[k]; else o[k] = x; changed(); }, { required: ['w', 'h'].includes(k), ...opt });
    const text = (o, k) => h('input', { value: o[k] || '', maxLength: o.type === 'text' && data.panel ? 200 : 80, onchange: e => { o[k] = e.target.value.trim(); changed(); renote(); } });
    const check = (o, k, l) => h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: !!o[k], onchange: e => { if (e.target.checked) o[k] = true; else delete o[k]; changed(); } }), t(l));
    const unwait = (o, k) => { if (o.wait) { delete o.wait[k]; if (!Object.keys(o.wait).length) delete o.wait; } };
    const bind = (o, k, l) => [field(l, A.picker(o.bind[k], id => { if (id !== o.bind[k] && !(id != null && o.wait?.[k])) /* 给等着的信号选点：第几位、系数是文件里写好的，留着 */ for (const x of { run: ['on', 'inv', 'runBit'], fault: ['invF', 'faultBit'], value: ['mul'], level: ['min', 'max'] }[k] || []) delete o.bind[x]; if (id == null) delete o.bind[k]; else { o.bind[k] = id; unwait(o, k); } /* 换了点，原来的界限不能留着 */ changed(); props(); }, { label: t(l) })),
      o.wait?.[k] && h('div', { class: 'waitNote' }, t('waitNote', { x: o.wait[k].join(':') }), h('button', { onclick: () => { unwait(o, k); changed(); props(); } }, t('waitDrop')))];
    /** 没自己写译文的语言，写明现在自动显示成什么。译文来了只换这一段，不动正在填的框 */
    let note = null; const renote = () => { const o = get(); if (o && note?.isConnected) note.replaceWith(autoNote(o)); };
    /** 角度只有固定几档（DRAW.angles），画面才整齐。旧画面里别的角度多列一格，点了档位才换掉。一批里各自绕自己的中心转 */
    const canTurn = o => !o.pts && DRAW.angles(o.type).length > 1;
    function angles(list) {
      const all = list.map(o => DRAW.angles(o.type)), now = list.map(o => o.rot || 0), same_ = now.every(a => a === now[0]) ? now[0] : null, fix = all[0].filter(a => all.every(x => x.includes(a))), belt = list.every(o => o.type === 'conveyor');
      const icon = a => { const s = document.createElementNS(NS, 'svg'); s.setAttribute('viewBox', '-15 -13 30 26'); s.setAttribute('aria-hidden', 'true'); s.innerHTML = `<g transform="rotate(${a})" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round">${belt ? '<rect x="-12" y="-2" width="24" height="6" rx="3"/><path d="M-7 -6H7" stroke-dasharray="3 2.5"/>' : '<path d="M-8 -5H8V5H-8Z"/><path d="M0 -5V-11M-3 -8L0 -11L3 -8"/>'}</g>`; return s; };
      const box = h('div', { class: 'angles', role: 'group', 'aria-label': t('rot') }), pick = a => { if (!fix.includes(a)) return; /* 旧角度那一格只是告诉人现在是多少 */ for (const o of list) if (a) { o.rot = a; o.neat = true; } else { delete o.rot; delete o.neat; } changed(); fill(a); box.querySelector('.on')?.focus(); };
      const fill = at => box.replaceChildren(...(at == null || fix.includes(at) ? fix : [...fix, at]).map(a => h('button', { type: 'button', class: a === at ? 'on' : '', 'aria-pressed': String(a === at), onclick: () => pick(a) }, icon(a), `${a === 180 ? '' : a > 0 ? '+' : a < 0 ? '−' : ''}${Math.abs(a)}°`)));
      fill(same_); return box;
    }
    const autoNote = o => { const a = [['nZh', 'zh'], ['nSr', 'sr'], ['nEn', 'en']].map(([k, c]) => [k, A.texts.source(o, 'label_', c), A.texts.pick(o, 'label_', c)]).filter(([, own, now]) => own != null && now !== own); return note = h('p', { class: 'muted' }, a.length > 0 && t('txAuto'), a.flatMap(([k, , now]) => [h('br'), `${t(k)}: ${now}`])); };
    function multiProps() {
      const list = objs(), shapes = list.filter(o => !o.pts), turnable = list.filter(canTurn), btn = (k, fn, off) => h('button', { onclick: fn, disabled: off }, t(k));
      side.replaceChildren(h('h3', {}, t('multiN', { x: list.length })),
        h('h3', {}, t('alignH')), h('div', { class: 'alignGrid' }, btn('alLeft', () => align('left')), btn('alCenter', () => align('center')), btn('alRight', () => align('right')), btn('alTop', () => align('top')), btn('alMiddle', () => align('middle')), btn('alBottom', () => align('bottom'))),
        h('h3', {}, t('spreadH')), h('div', { class: 'row' }, btn('spreadX', () => spread('x'), list.length < 3), btn('spreadY', () => spread('y'), list.length < 3)),
        h('h3', {}, t('sameH')), h('div', { class: 'row' }, btn('sameW', () => same('w'), shapes.length < 2), btn('sameHt', () => same('h'), shapes.length < 2)),
        ...(turnable.length ? [h('h3', {}, t('rotH')), angles(turnable)] : []),
        h('div', { class: 'form', style: 'margin-top:14px' }, h('label', {}, t('fontSize')), A.number(shapes.every(o => o.size === shapes[0]?.size) ? shapes[0]?.size : null, x => { for (const o of shapes) if (x == null) delete o.size; else o.size = x; changed(); }, { min: 8, max: 80 })),
        h('div', { class: 'row', style: 'margin-top:14px' }, btn('copy', () => paste(structuredClone(list))), btn('front', () => order(true)), btn('back', () => order(false)), h('button', { class: 'danger', onclick: remove }, t('del'))),
        h('p', { class: 'muted' }, t('multiKeys')));
    }
    function props() {
      if (sel) many = []; else if (many.length) { const ids = objs().map(o => o.id); if (ids.length > 1) { many = ids; multiProps(); return; } many = []; sel = ids[0] || null; marks(); }
      const o = get(); if (o) o.bind ||= {};
      const f = (...x) => h('div', { class: 'form' }, x.flat(Infinity));
      if (!o) { side.replaceChildren(h('p', { class: 'muted' }, t('pickOne')), h('p', { class: 'muted' }, t('multiHint')), h('h3', {}, t('screenProps')), f(field('nZh', text(names, 'name_zh')), field('nSr', text(names, 'name_sr')), field('nEn', text(names, 'name_en')), field('width', A.number(data.w, x => resize('w', x), { min: 300, max: 6000, required: true })), field('height', A.number(data.h, x => resize('h', x), { min: 200, max: 6000, required: true })), data.panel && A.panel.all().some(q => q.id !== s.id && q.data.panel === s.data.panel) /* 只有重了才让改：随便改，按钮和嵌入网址会指错 */ && field('pnKey', h('input', { value: data.panel, maxLength: 40, onchange: e => { const x = e.target.value.trim(); if (!A.panel.KEY.test(x) || A.panel.all().some(q => q.id !== s.id && q.data.panel === x)) { A.toast(t('pnKeyBad'), 6000); e.target.value = data.panel; return; } data.panel = x; changed(); } }))),
        !data.panel && h('div', { class: 'row', style: 'margin-top:12px' }, h('button', { onclick: absorb }, t('absorb'))),
        h('h3', {}, t('bg')), h('p', { class: 'muted' }, html || A.meta.can_import ? t(html ? 'bgPick' : 'bgHint') : ''), h('div', { class: 'row', style: 'margin-top:8px' }, A.meta.can_import && h('button', { onclick: () => importBack().catch(A.fail) }, t(html ? 'bgChange' : 'bgImport')), html && h('button', { class: 'danger', onclick: dropBack }, t('bgDrop'))),
        h('h3', {}, ' '), h('div', { class: 'row' }, A.meta.can_export && h('button', { onclick: () => exportFile() }, t('exportData')), A.meta.can_import && h('button', { onclick: importFile }, t('importData')), h('button', { class: 'danger', onclick: delScreen }, t('del')))); return; }
      const tools = h('div', { class: 'row', style: 'margin-top:14px' }, h('button', { onclick: dup }, t('copy')), h('button', { onclick: () => order(true) }, t('front')), h('button', { onclick: () => order(false) }, t('back')), h('button', { class: 'danger', onclick: remove }, t('del')));
      const word = k => o.bind[k] != null && A.byId.get(o.bind[k])?.kind !== 'bool', bit = k => field('bitNo', num(o.bind, k + 'Bit', null, { min: 0, max: 31, int: true }));
      const runBox = [bind(o, 'run', 'bRun'), o.bind.run != null && [word('run') && [bit('run'), field('on', num(o.bind, 'on', .5))], check(o.bind, 'inv', 'inv')]], faultBox = [bind(o, 'fault', 'bFault'), o.bind.fault != null && [word('fault') && bit('fault'), check(o.bind, 'invF', 'invF')]];
      const valueBox = [bind(o, 'value', 'bValue'), word('value') && field('mul', num(o.bind, 'mul', 1))];
      if (o.pts) { side.replaceChildren(h('h3', {}, t('props')), f(field('medium', sel_(MEDIA.map(m => [m, t('m_' + m)]), o.medium, x => { o.medium = x; changed(); })), field('thick', num(o, 'thick', 8, { min: 2, max: 40 })), runBox), tools); return; }
      if (o.type === 'html') {
        const up = c.back?.up(o.el);
        side.replaceChildren(h('h3', {}, t('t_html')), h('p', { class: 'muted' }, t(o === cand ? 'elHint' : 'elBound')), f(field('nZh', text(o, 'label_zh')), field('nSr', text(o, 'label_sr')), field('nEn', text(o, 'label_en')), autoNote(o), valueBox, runBox, faultBox, bind(o, 'level', 'bLevel'), o.bind.level != null && h('div', { class: 'two' }, field('lvMin', num(o.bind, 'min', 0)), field('lvMax', num(o.bind, 'max', 100)))),
          h('div', { class: 'row', style: 'margin-top:14px' }, h('button', { disabled: !up, onclick: () => pickEl(up) }, t('elUp')), h('button', { class: 'danger', disabled: o === cand, onclick: remove }, t('elClear')))); return;
      }
      const kinds = DRAW.TYPES.filter(k => !['value', 'text', 'frame', 'button'].includes(k)); if (DRAW.isPart(o.type) && !kinds.includes(o.type)) kinds.push(o.type); // 换图形：位置、名称、信号都留着，新图形用不上的信号才去掉
      const has = (...ks) => ks.some(k => o.bind[k] != null || o.wait?.[k]);
      const swap = k => { const [dw, dh] = DRAW.size(k), z = Math.sqrt(o.w * o.h / (dw * dh)), w = Math.max(20, Math.round(dw * z)), hh = Math.max(20, Math.round(dh * z)); /* 中心不动，占地差不多，按新图形的比例 */ o.x = Math.round(o.x + (o.w - w) / 2); o.y = Math.round(o.y + (o.h - hh) / 2); o.w = w; o.h = hh; o.type = k; for (const [what, ks] of [['run', ['run', 'on', 'inv', 'runBit', 'fault', 'invF', 'faultBit']], ['level', ['level', 'min', 'max']]]) if (!DRAW.can(k, what)) for (const x of ks) { delete o.bind[x]; unwait(o, x); } if (!DRAW.tint(k)) delete o.liquid; if (k === 'orebin') { const more = (o.vars || []).filter(v => v.show).slice(MAX_PROBES); for (const v of more) delete v.show; if (more.length) A.toast(t('pileCut', { x: MAX_PROBES, y: more.length }), 6000); delete o.card; delete o.flip; for (const x of ['value', 'mul']) delete o.bind[x]; unwait(o, 'value'); } else { for (const x of ['high', 'drop', 'span', 'angle']) delete o[x]; for (const v of o.vars || []) delete v.pos; } if (!DRAW.turns(k)) delete o.rev; if (o.rot && !DRAW.angles(k).includes(o.rot)) { delete o.rot; delete o.neat; } if (k === 'lamp') { delete o.bind.value; delete o.bind.mul; unwait(o, 'value'); } changed(); props(); };
      const varBox = (hasVars(o.type) || o.vars?.length) && !data.panel && h('div', { class: 'varBox' }, h('h3', {}, t('vars')), h('p', { class: 'muted' }, o.vars?.length ? t('varsN', { x: o.vars.length, y: isPile(o) ? probes(o).length : onCard(o).length }) : t('varsNone')), h('button', { class: 'primary', onclick: () => editVars(o) }, t('editVars')), isPile(o) && h('p', { class: 'muted' }, t('pileHint')), isPile(o) && o.vars?.filter(v => v.show).length > MAX_PROBES && h('p', { class: 'muted' }, t('pileCut', { x: MAX_PROBES, y: o.vars.filter(v => v.show).length - MAX_PROBES })), onCard(o).length > 0 && h('p', { class: 'muted' }, t('cardHint')));
      side.replaceChildren(h('h3', {}, kindOf(o)), ...(varBox ? [varBox] : []), f(kinds.includes(o.type) && field('swap', sel_(kinds.map(k => [k, kindOf({ type: k })]), o.type, swap)), field('nZh', text(o, 'label_zh')), field('nSr', text(o, 'label_sr')), field('nEn', text(o, 'label_en')), autoNote(o),
        (DRAW.can(o.type, 'run') || has('run', 'fault')) && [runBox, faultBox], /* 部件改过、不再有这种信号，已经绑的还要能解开 */
        (DRAW.can(o.type, 'level') || has('level')) && [bind(o, 'level', 'bLevel'), o.bind.level != null && [h('div', { class: 'two' }, field('lvMin', num(o.bind, 'min', 0)), field('lvMax', num(o.bind, 'max', 100))), h('p', { class: 'muted' }, t('lvHow'), h('br'), t('lvNow', { x: A.now(o.bind.level).fresh ? A.fmt(A.now(o.bind.level).v, A.byId.get(o.bind.level)) : '—', y: full(o) }))]],
        isPile(o) && h('div', { class: 'two' }, field('pileHigh', num(o, 'high', 9, { min: .1, max: 10000 })), field('pileDrop', num(o, 'drop', DROP, { min: 5, max: 95 })), field('pileSpan', num(o, 'span', 24, { min: .5, max: 1000 })), field('pileAngle', num(o, 'angle', 37, { min: 10, max: 60 }))),
        DRAW.tint(o.type) && colors(o),
        (DRAW.isPart(o.type) ? DRAW.can(o.type, 'value') || has('value') : !['text', 'frame', 'lamp', 'button', 'orebin'].includes(o.type)) && valueBox, o.type === 'button' && field('pnOpen', sel_([['', '—'], ...A.panel.all().map(x => [x.data.panel, A.name(x)]), ...(o.open && !A.panel.of(o.open) ? [[o.open, `${o.open} (${t('pnGone')})`]] : [])], o.open || '', x => { if (x) o.open = x; else delete o.open; changed(); props(); })), data.panel && place(o),
        h('div', { class: 'two' }, field('width', num(o, 'w', 0, { min: 20, max: MAX_SIZE })), field('height', num(o, 'h', 0, { min: 20, max: MAX_SIZE })), field('fontSize', num(o, 'size', o.type === 'text' ? 18 : 13, { min: 8, max: 80 }))), !['text', 'frame', 'value', 'button', 'orebin'].includes(o.type) && [h('label', {}, t('rot')), angles([o]), check(o, 'flip', 'flip'), DRAW.turns(o.type) && check(o, 'rev', 'rev')], ['text', 'frame', 'value', 'button'].includes(o.type) && o.rot && [h('label', {}, t('rot')), angles([o])]), tools);
    }
    /** 设备弹窗的变量表：起名、接点、单位、小数位、是否显示在画面上。确定后才写进画面 */
    function editVars(o) {
      const list_ = structuredClone(o.vars || []), box = h('div', { class: 'varTable' }), code = A.code();
      const rename = (v, x) => { for (const k of ['zh', 'sr', 'en']) delete v['label_' + k]; if (x) v['label_' + code] = x; }; // 改了名，另外两种语言让服务器重新翻
      const row = v => { const name = h('input', { value: A.texts.pick(v, 'label_'), maxLength: 80, placeholder: t('varName'), 'aria-label': t('varName'), onchange: e => rename(v, e.target.value.trim()) });
        const point = A.picker(v.point ?? null, id => { if (id == null) delete v.point; else { v.point = id; delete v.wait; if (!name.value) { name.value = A.name(A.byId.get(id)).slice(0, 80); rename(v, name.value); } } unit.placeholder = A.byId.get(v.point)?.unit || t('unit'); }, { label: t('varPoint') });
        if (v.wait) point.placeholder = t('waiting') + ' ' + v.wait.join(':');
        const unit = h('input', { value: v.unit || '', maxLength: 20, placeholder: A.byId.get(v.point)?.unit || t('unit'), 'aria-label': t('unit'), onchange: e => { const x = e.target.value.trim(); if (x) v.unit = x; else delete v.unit; } });
        const dec = A.number(v.dec, x => { if (x == null) delete v.dec; else v.dec = x; }, { min: 0, max: 6, int: true, placeholder: t('decimals'), 'aria-label': t('decimals') });
        const pos = isPile(o) && A.number(v.pos, x => { if (x == null) delete v.pos; else v.pos = x; }, { min: 0, max: 100, placeholder: t('pilePos'), 'aria-label': t('pilePos'), title: t('pilePos') });
        const line = h('div', { class: pos ? 'varLine withPos' : 'varLine' }, name, point, unit, dec, pos, h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: !!v.show, onchange: e => { if (e.target.checked) v.show = true; else delete v.show; } }), t(isPile(o) ? 'pileShow' : 'varShow')), h('button', { class: 'danger', onclick: () => { list_.splice(list_.indexOf(v), 1); line.remove(); } }, t('del'))); return line; };
      box.append(...list_.map(row));
      const add_ = h('button', { onclick: () => { if (list_.length >= MAX_VARS) return; const v = { id: newId(), ...(isPile(o) ? { show: true } : {}) }; list_.push(v); box.append(row(v)); box.lastChild.querySelector('input').focus(); } }, t('addVar'));
      const d = A.dialog(t('vars') + ' · ' + title({ data }, o), h('div', {}, h('p', { class: 'muted' }, t(isPile(o) ? 'pileHint' : 'varsHint')), box, add_), [[t('cancel'), '', null], [t('ok'), 'primary kb-ctrl', () => { if (box.querySelector(':invalid')) return false; const keep = list_.filter(v => v.point != null || v.wait || ['zh', 'sr', 'en'].some(k => v['label_' + k])); if (isPile(o) && keep.filter(v => v.show).length > MAX_PROBES) { A.toast(t('pileMax', { x: MAX_PROBES }), 5000); return false; } if (isPile(o)) { const at = keep.filter(v => v.show).map((v, i, a) => where(v, i, a.length)).sort((a, b) => a - b); if (at.some((x, i) => i && x - at[i - 1] < 1)) { A.toast(t('pilePosSame'), 5000); return false; } } if (keep.length) o.vars = keep; else delete o.vars; changed(); props(); }]]); d.classList.add('wide');
    }
    /** 旧画面上单独的数值框：按距离给出归到哪台设备、叫什么名字，人工确认后才改 */
    function absorb() {
      const gap = (a, b) => Math.hypot(Math.max(0, a.x - b.x - b.w, b.x - a.x - a.w), Math.max(0, a.y - b.y - b.h, b.y - a.y - a.h)), devices = data.items.filter(i => hasVars(i.type));
      const boxes = data.items.filter(i => i.type === 'value' && (i.bind?.value != null || i.wait?.value)), texts = data.items.filter(i => i.type === 'text' && label(i)), taken = new Set();
      if (!boxes.length || !devices.length) { A.toast(t('absorbNone'), 5000); return; }
      /** 紧挨着数值框左边（名称）或右边（单位）、同一行的文字 */
      const beside = (b, left, ok, far) => { const mid = b.y + b.h / 2, hit = texts.filter(x => !taken.has(x.id) && ok(label(x)) && Math.abs(x.y + x.h / 2 - mid) <= 14).map(x => [x, left ? b.x - x.x - Math.min(x.w, wide(label(x)) * (x.size || 18)) : x.x - b.x - b.w]).filter(([, d]) => d > -30 && d < far).sort((p, q) => p[1] - q[1])[0]?.[0]; if (hit) taken.add(hit.id); return hit; };
      const isUnit = s => /^(%|‰|°C|℃|[kM]?(A|V|W|Pa|Hz)|kWh|rpm|[mc]?m|m[²³3](\/h)?|[Tt](\/h)?|kg(\/h)?|L(\/(s|min|h))?|bar|mm\/s)$/.test(s);
      const rows = boxes.map(b => {
        const unit = b.unit ? null /* 数值框自己有单位，旁边的文字不动 */ : beside(b, false, isUnit, 60), name = label(b) ? null : beside(b, true, s => !isUnit(s) && s.length <= 30 && !/[↑↓←→]/.test(s), 150), near = devices.map(d => [d, gap(b, d)]).sort((p, q) => p[1] - q[1]).slice(0, 8), p = A.byId.get(b.bind?.value);
        return { b, unit, name, to: near[0][1] <= 150 ? near[0][0].id : '', near, text: label(b) || (name ? label(name) : p ? A.name(p) : b.wait.value[1]), typed: false, p };
      });
      const table = h('div', { class: 'imTable' }, h('table', {}, h('tr', {}, ['varPoint', 'varName', 'absorbTo'].map(k => h('th', {}, t(k)))), rows.map(r => h('tr', {}, h('td', {}, r.p ? r.p.item_id : r.b.wait.value.join(':'), h('small', { class: 'muted' }, reading({ point: r.b.bind?.value, mul: r.b.bind?.mul }).text)), h('td', {}, h('input', { value: r.text.slice(0, 80), maxLength: 80, 'aria-label': t('varName'), onchange: e => { r.text = e.target.value.trim(); r.typed = true; } })),
        h('td', {}, sel_([['', t('absorbSkip')], ...r.near.map(([d]) => [d.id, title({ data }, d)])], r.to, x => { r.to = x; }))))));
      const d = A.dialog(t('absorb'), h('div', {}, h('p', { class: 'muted' }, t('absorbHow')), table), [[t('cancel'), '', null], [t('absorbDo'), 'primary', async () => {
        // 改之前先把现在编辑中的画面（含还没保存的修改）下载留底；下载不成就不归类（按钮框架会提示出错）
        await A.manage.backup([{ ...s, ...names, data: structuredClone(data), html, has_html: !!html }]);
        if (here() && d.open) apply(); // 等的时候点了取消或离开了就不改
      }]]); d.classList.add('wide');
      function apply() {
        const gone = new Set(), moved = new Map();
        for (const r of rows) {
          const dev = data.items.find(i => i.id === r.to); if (!dev || (dev.vars?.length || 0) >= MAX_VARS || (isPile(dev) && probes(dev).length >= MAX_PROBES)) continue; // 放不下的留着原来的数值框
          const v = { id: newId(), show: true }, src = r.typed ? null : label(r.b) ? r.b : r.name;
          if (src) { for (const k of ['zh', 'sr', 'en']) if (src['label_' + k]) v['label_' + k] = src['label_' + k].slice(0, 80); } else if (r.text) v['label_' + A.code()] = r.text.slice(0, 80);
          if (r.b.bind?.value != null) v.point = r.b.bind.value; else v.wait = [...r.b.wait.value];
          if (r.b.bind?.mul != null) v.mul = r.b.bind.mul; if (r.b.unit || r.unit) v.unit = (r.b.unit || label(r.unit)).slice(0, 20); if (r.b.dec != null) v.dec = r.b.dec;
          if (isPile(dev) && probes(dev).some(x => x.pos != null)) { const at = [0, ...probes(dev).map((x, i, a) => where(x, i, a.length)).sort((a, b) => a - b), 100]; let k = 0; for (let i = 1; i < at.length - 1; i++) if (at[i + 1] - at[i] > at[k + 1] - at[k]) k = i; probes(dev).forEach((x, i, a) => { x.pos ??= Math.round(where(x, i, a.length) * 10) / 10; }); v.pos = Math.round((at[k] + at[k + 1]) * 5) / 10; } // 填过位置的：新的放进最宽的空档，别的不挪
          (dev.vars ||= []).push(v); (moved.get(dev) || moved.set(dev, []).get(dev)).push(r.b); gone.add(r.b.id); if (r.name && src === r.name) gone.add(r.name.id); if (r.unit) gone.add(r.unit.id); // 只删真正并进去的文字
        }
        for (const [dev, list_] of moved) if (!isPile(dev)) dev.card ||= { dx: Math.min(...list_.map(b => b.x)) - dev.x, dy: Math.min(...list_.map(b => b.y)) - dev.y }; // 小面板放在原来数值框那里
        data.items = data.items.filter(i => !gone.has(i.id)); sel = null; many = []; changed(); props(); if (gone.size) A.toast(t('absorbDone', { x: [...moved.values()].flat().length }), 6000);
      }
    }
    /** 数据面板里的一项：在哪一组、第几行第几列、单位、小数位 */
    function place(o) {
      const to = data.items.filter(i => i.type === 'frame' && i !== o && (o.type !== 'frame' || i.tab)); // 分组只能放进标签页，标签页在最外层
      return [!o.tab && field('pnGroup', sel_([['', '—'], ...to.map(i => [i.id, label(i) || i.id])], o.g || '', x => { if (x) o.g = x; else delete o.g; changed(); })), o.type === 'frame' ? h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: !!o.tab, onchange: e => { if (e.target.checked) { o.tab = true; delete o.g; } else { delete o.tab; for (const i of data.items) if (i.g === o.id && i.type === 'frame') delete i.g; } changed(); props(); } }), t('pnTab')) : h('div', { class: 'two' }, field('pnRow', num(o, 'row', null, { min: 0, max: 200, int: true })), field('pnCol', num(o, 'col', null, { min: 0, max: 200, int: true }))),
        o.type === 'value' && h('div', { class: 'two' }, field('unit', h('input', { value: o.unit || '', maxLength: 20, onchange: e => { const x = e.target.value.trim(); if (x) o.unit = x; else delete o.unit; changed(); } })), field('decimals', num(o, 'dec', null, { min: 0, max: 6, int: true })))];
    }
    /** 液体颜色：常用的几种点一下，也能自己挑；这张画面里别的槽罐可以一起改 */
    const LIQUIDS = [['q_water', DRAW.LIQUID], ['q_slurry', '#a58a68'], ['q_conc', '#4a4f57'], ['q_tail', '#a9a294'], ['q_reagent', '#b9a3ee'], ['q_froth', '#d9c9a3']];
    function colors(o) {
      const now = o.liquid || DRAW.LIQUID, set = c => { if (c === DRAW.LIQUID) delete o.liquid; else o.liquid = c; changed(); props(); };
      const all = () => { for (const i of data.items) if (DRAW.tint(i.type)) { if (o.liquid) i.liquid = o.liquid; else delete i.liquid; } changed(); A.toast(t('liqDone')); };
      return h('div', {}, h('label', {}, t('liquid')), h('div', { class: 'colors', style: 'margin:4px 0 8px' }, LIQUIDS.map(([k, c]) => h('button', { class: c === now ? 'on' : '', style: 'background:' + c, title: t(k), 'aria-label': t(k), 'aria-pressed': String(c === now), onclick: () => set(c) })), h('input', { type: 'color', value: now, title: t('q_own'), 'aria-label': t('q_own'), onchange: e => set(e.target.value) })), h('button', { onclick: all }, t('liqAll')));
    }
    const sel_ = (opts, val, fn) => h('select', { onchange: e => fn(e.target.value) }, opts.map(([k, l]) => h('option', { value: k, selected: k === val }, l)));
    /** kind：保存冲突时下载自己没存上的修改用 wincc_backup，能改的人都能存 */
    const exportFile = async (kind = 'wincc_screens') => { try { await A.transfer(kind); await known([{ data }]); await A.download(fileName(names), JSON.stringify(toFile({ ...names, data, html })), 'application/json'); } catch (e) { A.fail(e); } };
    function importFile() { const f = h('input', { type: 'file', accept: '.json', onchange: async () => { const my = ++impSeq; try {
      const got = A.manage.parse(await f.files[0].text()); if (got.error || got.screens.length !== 1) { A.toast(t(got.error || 'imOne'), 9000); return; } const d = got.screens[0]; try { await A.transfer('wincc_import'); } catch (e) { A.fail(e); return; } if (my !== impSeq || !here()) return;
      if (got.parts.length) { await A.parts.send(got.parts, false); if (my !== impSeq || !here()) return; fillPalette(); }
      for (const o of [...d.data.items, ...d.data.pipes]) for (const k of SIG) if (o.bind?.[k] != null) { const g = d.tags?.[o.bind[k]], p = g && A.points.find(x => x.source === g[0] && x.item_id === g[1]); if (p) o.bind[k] = p.id; else { delete o.bind[k]; if (g) (o.wait ||= {})[k] = [g[0], g[1]]; } } // 点按位号重新对上，别的服务器编号不同
      for (const v of d.data.items.flatMap(i => i.vars || [])) if (v.point != null) { const g = d.tags?.[v.point], p = g && A.points.find(x => x.source === g[0] && x.item_id === g[1]); if (p) v.point = p.id; else { delete v.point; if (g) v.wait = [g[0], g[1]]; } }
      for (const k of Object.keys(data)) delete data[k]; Object.assign(data, d.data); html = typeof d.html === 'string' && BACK.bytes(d.html) <= BACK.MAX ? d.html : ''; if (!backs.includes(html)) backs.push(html); await c.setBack(stage, html); if (my !== impSeq || !here()) return; sel = cand = null; many = []; changed(); props(); c.fit(); } catch { A.toast(t('badFile'), 5000); } } }); f.click(); }
    async function delScreen() { if (await A.ask(t('delScreen', { x: A.name(names) }), t('del'), true)) try { await A.manage.backup([s]); await A.call('/screens/' + s.id, { method: 'DELETE' }); dirty = false; A.go('flow'); } catch (e) { A.fail(e); } }
    async function save() { if (saving) return; saving = true; buttons(); const sent = last, o = JSON.parse(sent), bg = backs[o.bg]; try { const r = await A.call('/screens/' + s.id, { method: 'PUT', slow: true, body: { base_version: s.version, ...o.names, data: o.data, ...(bg !== (s.html || '') ? { html: bg } : {}) } }); s.version = r.version; Object.assign(s, o.names, { data: o.data, html: bg, has_html: !!bg }); dirty = last !== sent; A.toast(t('saved')); A.texts.renew(); } catch (e) { if (e.status === 409) A.dialog(t('title'), h('p', {}, t('conflict')), [[t('close'), '', null], [t('dlMine'), 'primary', () => exportFile('wincc_backup')]]); else A.fail(e); } saving = false; buttons(); }

    const hint = h('span', { class: 'muted' }, t('addHint')), saveBtn = h('button', { class: 'primary', onclick: save }, t('save')), undoBtn = h('button', { onclick: () => jump(past, future) }, t('undo')), redoBtn = h('button', { onclick: () => jump(future, past) }, t('redo'));
    const pipeBtn = h('button', { class: 'wide', onclick: () => { if (pipe) { endPipe(false); return; } sel = null; many = []; props(); pipe = []; marks(); pipeBtn.classList.add('on'); hint.textContent = t('pipeHint'); } }, t('drawPipe'));
    const exitBtn = h('button', { onclick: () => A.go('flow') }, t('exitEdit')), words = () => { for (const [b, k] of [[saveBtn, 'save'], [undoBtn, 'undo'], [redoBtn, 'redo'], [exitBtn, 'exitEdit'], [pipeBtn, 'drawPipe'], [partsBtn, 'partsBtn'], [hint, pipe ? 'pipeHint' : 'addHint']]) b.textContent = t(k); };
    const buttons = () => { saveBtn.disabled = !dirty || saving; undoBtn.disabled = !past.length; redoBtn.disabled = !future.length; };
    /** 自己加的部件排在最前面；开着部件库改完，回来就能用 */
    const partsBtn = h('button', { class: 'wide', onclick: () => A.parts.open(() => { if (!here()) return; fillPalette(); paint(); props(); }).catch(A.fail) }, t('partsBtn')), palette = h('div', { class: 'palette' });
    const fillPalette = () => palette.replaceChildren(pipeBtn, partsBtn, ...[...DRAW.TYPES].sort((a, b) => DRAW.isPart(b) - DRAW.isPart(a)).map(k => { const b = h('button', { onclick: () => add(k) }), [w, hh] = DRAW.size(k); b.innerHTML = `<svg viewBox="-4 -4 ${w + 8} ${hh + 8}" class="stop">${k === 'text' ? `<text x="${w / 2}" y="${hh}" text-anchor="middle" font-size="34">Aa</text>` : DRAW.shape(k, w, hh)}</svg>`; b.append(t('t_' + k)); return b; })); fillPalette();
    v.replaceChildren(h('div', { class: 'flowBar' }, saveBtn, undoBtn, redoBtn, exitBtn, hint), h('div', { class: 'flowArea' }, palette, stage, side));
    /* 用 Tab 走出画面以后，方向键、删除不动图形，回到画面才动；鼠标点按钮的和以前一样，接着按就是动选中的图形 */
    let away = false; v.onpointerdown = () => { away = false; };
    side.addEventListener('click', () => setTimeout(A.kb.keep()), true); // 属性区重画后，焦点还给刚才按的按钮
    const keys = e => {
      if (e.defaultPrevented || e.target.closest?.('#bar')) return; // 在顶栏上按方向键是换标签，不能把图形也挪了
      if (e.key === 'Tab') { away = true; return; }
      const off = away && !stage.contains(e.target);
      if (e.key === 'Escape' && side.contains(e.target)) { e.preventDefault(); c.svg.focus(); return; } // 从属性回到画面，还选着原来那个
      if (e.target.closest?.('input,select,dialog')) return;
      if (!pipe && (e.key === 'PageDown' || e.key === 'PageUp')) { const all = [...data.items.filter(i => i.type !== 'html'), ...data.pipes], i = all.findIndex(o => o.id === sel), d = e.key === 'PageDown' ? 1 : -1; e.preventDefault(); if (all.length) { const o = all[i < 0 ? (d > 0 ? 0 : all.length - 1) : (i + d + all.length) % all.length]; pick(o.id); c.reveal(o); c.svg.focus({ preventScroll: true }); } return; }
      if (e.key === 'Enter' && !pipe && get() && (e.target === c.svg || e.target === document.body)) { e.preventDefault(); away = true; side.querySelector('input:not(:disabled),select,button')?.focus(); return; }
      const list = chosen(), a = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key], ctrl = e.ctrlKey || e.metaKey, k = e.key.toLowerCase();
      if (e.key === 'Escape') { if (pipe) endPipe(false); else pick(null); } else if (e.key === 'Enter' && pipe) endPipe(true); else if (ctrl && k === 'z') jump(...(e.shiftKey ? [future, past] : [past, future])); else if (ctrl && k === 'y') jump(future, past); else if (ctrl && k === 's') { if (dirty) save(); }
      else if (ctrl && k === 'a' && !pipe) selectAll(); else if (ctrl && k === 'c' && !pipe && list.length && !String(getSelection())) copy(); else if (ctrl && k === 'v' && !pipe) paste(); else if (ctrl && k === 'd' && !pipe && list.length) { if (many.length) paste(structuredClone(list)); else dup(); }
      else if (!off && (get() || many.length) && (e.key === 'Delete' || e.key === 'Backspace')) remove(); else if (!off && list.length && a) { const m = e.shiftKey ? 1 : SNAP; for (const o of list) moveBy(o, a[0] * m, a[1] * m); changed(); } else return; e.preventDefault();
    };
    const unload = e => { if (dirty) e.preventDefault(); };
    addEventListener('keydown', keys); addEventListener('beforeunload', unload);
    A.cleanup = () => { v.onpointerdown = null; removeEventListener('keydown', keys); removeEventListener('beforeunload', unload); A.isDirty = A.relang = A.onTexts = null; };
    const leave = async () => { if (dirty && !await A.ask(t('leaveEdit'), t('discard'), true)) return false; dirty = false; return true; };
    A.leave = leave; A.isDirty = () => dirty; A.onLive = () => { if (!drag) c.refresh(); }; A.onTexts = () => { if (!drag) paint(); renote(); }; A.relang = () => { words(); fillPalette(); paint(); props(); }; // 换语言不能丢掉没保存的修改
    paint(); props(); buttons(); if (html) await showBack();
    const want = varsOf && data.items.find(i => i.id === varsOf); if (want) { pick(want.id); editVars(want); }
  }
})();
