'use strict';
/* ===== 工艺流程图：看 + 编辑 =====
   画面数据：{w, h, items:[{id,type,x,y,w,h,rot,flip,size,label_zh/sr/en, bind:{run,runBit,on,inv,fault,faultBit,invF,value,mul,level,min,max}}],
   runBit / faultBit：这个点是状态字，只看第几位（0 = 最低位）；mul：显示前乘多少
              pipes:[{id,pts:[[x,y]…],medium,thick,bind:{run,runBit,on,inv}}]}
   type = 'html' 的是导入底图上的一个元素：el = 它的编号，x/y/w/h 按底图量出来，不能拖。底图正文另外存（backdrop.js）。 */
(() => {
  const A = APP, { h, t } = A, NS = 'http://www.w3.org/2000/svg', SNAP = 10;
  const MEDIA = ['slurry', 'water', 'air', 'reagent', 'solid'];
  let list = null, cur = null, editNext = false; // 所有画面；正在看的；导入后直接进编辑
  const label = it => it['label_' + A.code()] || it.label_zh || it.label_en || it.label_sr || '';
  const newId = () => Math.random().toString(36).slice(2, 9);

  /** 画面数据只认这些字段、数字必须是数字，按白名单重建：从服务器、文件、离线快照来的都先过一遍（会拼进 SVG） */
  function clean(d) {
    const num = (v, def, lo = -20000, hi = 20000) => typeof v === 'number' && Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : def;
    const used = new Set(), id = v => { let k = typeof v === 'string' && /^[\w-]{1,40}$/.test(v) ? v : newId(); while (used.has(k)) k = newId(); used.add(k); return k; };
    const bind = b => { const o = {}; for (const k of ['run', 'fault', 'value', 'level']) if (Number.isInteger(b?.[k])) o[k] = b[k]; for (const k of ['on', 'min', 'max', 'mul']) if (Number.isFinite(b?.[k])) o[k] = b[k]; for (const k of ['runBit', 'faultBit']) if (Number.isInteger(b?.[k]) && b[k] >= 0 && b[k] <= 31) o[k] = b[k]; if (b?.runBit != null && o.runBit == null) delete o.run; if (b?.faultBit != null && o.faultBit == null) delete o.fault; if (b?.mul != null && o.mul == null) delete o.value; /* 位号、系数不对就不绑，不按整个数判断 */ for (const k of ['inv', 'invF']) if (b?.[k] === true) o[k] = true; return o; };
    const okItem = i => DRAW.TYPES.includes(i.type) || (i.type === 'html' && typeof i.el === 'string' && BACK.WID.test(i.el));
    const arr = a => Array.isArray(a) ? a.filter(x => x && typeof x === 'object') : [];
    return { w: num(d?.w, 1500, 300, 6000), h: num(d?.h, 800, 200, 6000),
      items: arr(d?.items).filter(okItem).map(i => { const [w, hh] = DRAW.size(i.type), min = i.type === 'html' ? 1 : 20, max = i.type === 'html' ? 6000 : 3000, o = { id: id(i.id), type: i.type, x: num(i.x, 0), y: num(i.y, 0), w: num(i.w, w, min, max), h: num(i.h, hh, min, max), bind: bind(i.bind) }; if (i.type === 'html') o.el = i.el; for (const c of ['zh', 'sr', 'en']) if (typeof i['label_' + c] === 'string') o['label_' + c] = i['label_' + c].slice(0, 80); if (num(i.rot)) o.rot = num(i.rot, 0, -360, 360); if (num(i.size)) o.size = num(i.size, 13, 8, 80); if (i.flip === true) o.flip = true; return o; }),
      pipes: arr(d?.pipes).map(p => ({ id: id(p.id), pts: arr(p.pts).filter(q => Array.isArray(q) && q.length === 2 && q.every(Number.isFinite)).map(q => [num(q[0]), num(q[1])]), medium: MEDIA.includes(p.medium) ? p.medium : 'slurry', thick: num(p.thick, 8, 2, 40), bind: bind(p.bind) })).filter(p => p.pts.length > 1) };
  }

  // 状态字取一位：负数按补码算（16 位的字也对），不用位运算符，免得第 31 位变成负数
  const bitOf = (v, n) => Math.floor((((Math.trunc(v) % 2 ** 32) + 2 ** 32) % 2 ** 32) / 2 ** n) % 2 === 1;
  /** 一台设备 / 一条管线现在的状态。断线或质量不好 = na，不沿用旧值装作在运行 */
  function stateOf(it) {
    const b = it.bind || {}, bad = id => id != null && !A.now(id).fresh;
    const on = (id, lim, inv, bit) => (A.byId.get(id).kind !== 'bool' && bit != null ? bitOf(A.now(id).v, bit) : A.now(id).v > (A.byId.get(id).kind === 'bool' ? .5 : lim ?? .5)) !== !!inv;
    let state = 'free';
    if (b.fault != null && !bad(b.fault) && on(b.fault, .5, b.invF, b.faultBit)) state = 'fault';
    else if ((b.run != null && bad(b.run)) || (b.fault != null && bad(b.fault))) state = 'na'; // 故障信号收不到，也不能说它运行正常
    else if (b.run != null) state = on(b.run, b.on, b.inv, b.runBit) ? 'run' : 'stop';
    const out = { state, level: null, text: '', flag: state === 'fault' ? '!' : '' };
    if (b.level != null) { if (bad(b.level)) { out.noLevel = true; out.flag ||= '?'; } /* 不知道液位 ≠ 空的 */ else { const lo = b.min ?? 0, hi = b.max ?? 100; out.level = hi > lo ? (A.now(b.level).v - lo) / (hi - lo) : 0; } }
    if (b.value != null) { const n = A.now(b.value), v = n.p?.kind === 'bool' ? n.v : n.v * (b.mul ?? 1); out.text = n.fresh ? A.fmt(v, n.p) : '—'; out.bare = n.fresh ? A.fmt(v, n.p, false) : '—'; out.noValue = !n.fresh; out.alarm = n.over; }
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

  async function load(here) { const got = A.offline ? A.offline.screens : await A.call('/screens'); if (!here()) return; list = got.map(s => ({ ...s, data: clean(s.data) })); list.sort((a, b) => a.sort - b.sort || a.id - b.id); if (!list.some(s => s.id === cur)) cur = list[0]?.id ?? null; }

  A.pages.flow = async (v, _, here) => {
    v.className = 'flush'; if (!list || !A.offline) await load(here);
    if (!here()) return;
    if (!list.length) { v.className = ''; v.append(h('div', { class: 'empty' }, t('noScreens'), A.meta.can_edit && h('div', { class: 'row' }, h('button', { class: 'primary', onclick: () => create(sampleData()) }, t('sample')), h('button', { onclick: () => create({ w: 1500, h: 800, items: [], pipes: [] }) }, t('newScreen')), h('button', { onclick: () => importNew().catch(A.fail) }, t('bgImport')))), A.meta.can_edit && h('p', { class: 'muted' }, t('bgHint'))); return; }
    if (editNext) { editNext = false; if (A.meta.can_edit && innerWidth > 760) { await edit(v, list.find(x => x.id === cur), here); return; } }
    view(v, here);
  };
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
    const s = { name_zh: '', name_sr: '', name_en: '' }; if (!await askName(s)) return;
    const r = await A.call('/screens', { method: 'POST', slow: true, body: { ...s, sort: (list?.length || 0) + 1, data, ...(html ? { html } : {}) } }).catch(A.fail); if (r) { cur = r.id; editNext = open; await A.go('flow'); }
  }
  function askName(s) {
    return new Promise(res => {
      let ok = false; const f = h('div', { class: 'form' }, ['zh', 'sr', 'en'].map((c, i) => [h('label', { htmlFor: 'n' + c }, t(['nZh', 'nSr', 'nEn'][i])), h('input', { id: 'n' + c, maxLength: 80, value: s['name_' + c] || '', oninput: e => { s['name_' + c] = e.target.value.trim(); } })]).flat());
      A.dialog(t('newScreen'), f, [[t('cancel'), '', null], [t('ok'), 'primary', () => { if (!s.name_zh && !s.name_sr && !s.name_en) { A.toast(t('needName')); return false; } for (const c of ['zh', 'sr', 'en']) s['name_' + c] ||= s['name_' + A.code()] || s.name_zh || s.name_en || s.name_sr; ok = true; }]]).addEventListener('close', () => res(ok));
    });
  }

  // ---- 画布：平移、缩放（鼠标滚轮 / 两指） ----
  function canvas(data) {
    const svg = document.createElementNS(NS, 'svg'), root = document.createElementNS(NS, 'g'); svg.append(root);
    const c = { svg, root, data, box: null, els: new Map(), back: null }, pts = new Map(); let pinch = 0;
    c.fit = () => { c.box = [-20, -20, data.w + 40, data.h + 40]; set(); };
    const place = () => { const m = svg.getScreenCTM(), r = svg.getBoundingClientRect(); if (m) c.back?.place([m.a, 0, 0, m.d, m.e - r.x, m.f - r.y]); };
    const set = () => { svg.setAttribute('viewBox', c.box.join(' ')); place(); };
    const ro = new ResizeObserver(place); ro.observe(svg);
    /** 换底图；元素的位置按这份底图重新量，找不到的元素返回出来 */
    c.setBack = async (stage, html) => {
      c.back?.remove(); c.back = null; const gone = [], my = c.backSeq = (c.backSeq || 0) + 1; if (!html) return gone;
      const b = await BACK.mount(stage, html, data.w, data.h); if (my !== c.backSeq) { b.remove(); return gone; }
      c.back = b; place(); for (const it of data.items) if (it.type === 'html') { const q = b.box(it.el); if (q) Object.assign(it, q); else gone.push(it); } return gone;
    };
    c.at = e => { const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse()); return [p.x, p.y]; };
    c.zoom = (f, x, y) => { const w = Math.min(data.w * 4, Math.max(120, c.box[2] * f)); f = w / c.box[2]; c.box = [x - (x - c.box[0]) * f, y - (y - c.box[1]) * f, w, c.box[3] * f]; set(); };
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
      c.els.clear(); root.replaceChildren(); c.back?.reset(); c.back?.resize(data.w, data.h);
      const add = (o, cls, html) => { const g = document.createElementNS(NS, 'g'); g.dataset.id = o.id; g.setAttribute('class', cls); g.innerHTML = html; root.append(g); c.els.set(o.id, g); return g; };
      for (const it of data.items.filter(i => i.type === 'frame')) one(it);
      for (const p of data.pipes) add(p, `pipeG ${MEDIA.includes(p.medium) ? p.medium : 'slurry'}`, DRAW.pipe(p) + `<path class="pipeHit" d="${DRAW.pipePath(p.pts)}"/>`).style.setProperty('--t', p.thick || 8);
      for (const it of data.items.filter(i => i.type !== 'frame')) one(it);
      function one(it) { const g = add(it, 'it', `<rect class="hit" width="${it.w}" height="${it.h}" ${it.type === 'frame' ? 'style="pointer-events:none"' : ''}/>` + DRAW.item(it, label(it))); g.setAttribute('transform', `translate(${it.x} ${it.y})`); g.classList.add('t-' + it.type); }
      c.refresh();
    };
    c.refresh = () => { for (const it of data.items) { const st = stateOf(it); if (it.type === 'html' && c.back?.apply(it, st)) st.text = ''; DRAW.apply(c.els.get(it.id), st); } for (const p of data.pipes) { const s = stateOf(p).state, g = c.els.get(p.id); for (const k of ['run', 'stop', 'na', 'free']) g.classList.toggle(k, s === k); } };
    c.fit(); return c;
  }

  // ---- 看 ----
  const LEG = [['s_run', '#7ccf8a'], ['s_stop', '#c3ccd5'], ['s_fault', '#f08a8a'], ['s_na', '#e6eaee'], ];
  function view(v, here = () => true) {
    const s = list.find(x => x.id === cur), c = canvas(s.data), stage = h('div', { class: 'stage' }, c.svg);
    const pick = h('select', { 'aria-label': t('flow'), onchange: e => { cur = +e.target.value; A.go('flow'); } }, list.map(x => h('option', { value: x.id, selected: x.id === cur }, A.name(x))));
    const bar = h('div', { class: 'flowBar' }, pick, h('div', { class: 'legend' }, LEG.map(([k, col]) => h('span', {}, h('i', { style: `background:${col};border:1px solid #6c7883` }), t(k)))), h('span', { class: 'grow' }),
      A.meta.can_edit && [h('button', { class: 'hideS', onclick: () => edit(v, s, here).catch(A.fail) }, t('edit')), h('button', { class: 'hideS', onclick: () => create({ w: 1500, h: 800, items: [], pipes: [] }) }, t('newScreen')), h('button', { class: 'hideS', title: t('bgHint'), onclick: () => importNew().catch(A.fail) }, t('bgImport'))],
      !A.offline && h('button', { class: 'hideS', onclick: () => saveHtml().catch(A.fail) }, t('saveHtml')), document.fullscreenEnabled && h('button', { onclick: () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen() }, t('full')));
    v.replaceChildren(bar, h('div', { class: 'flowArea' }, stage)); c.draw();
    backOf(s).then(x => x && here() && c.setBack(stage, x)).then(() => { if (here()) c.draw(); }).catch(e => { if (here()) A.fail(e); });
    let info = null, open = null;
    const show = it => {
      open = it; info?.remove(); info = null; if (!it) return;
      const b = it.bind || {}, rows = [['bRun', b.run, b.runBit], ['bFault', b.fault, b.faultBit], ['bValue', b.value], ['bLevel', b.level]].filter(r => r[1] != null && A.byId.has(r[1])), st = stateOf(it).state;
      info = h('div', { class: 'info' }, h('div', { class: 'row' }, h('b', { class: 'grow' }, label(it) || t('t_' + it.type)), h('button', { onclick: () => show(null) }, t('close'))),
        h('dl', {}, h('dt', {}, '●'), h('dd', {}, t('s_' + st)), rows.map(([k, id, bit]) => { const n = A.now(id), num = n.p.kind !== 'bool'; if (num && bit != null) { n.v = +bitOf(n.v, bit); n.p = { ...n.p, kind: 'bool' }; } else if (num && k === 'bValue') n.v *= b.mul ?? 1; /* 和图上显示的一样 */ return [h('dt', {}, t(k)), h('dd', { title: n.p.item_id }, (n.fresh ? A.fmt(n.v, n.p) : '— ' + t('s_na')), h('br'), h('small', { class: 'muted' }, A.name(n.p)))]; }).flat()),
        !A.offline && rows.length > 0 && h('button', { class: 'primary', onclick: () => A.go('trend', [...new Set(rows.map(r => r[1]))]) }, t('openTrend')));
      stage.append(info);
    };
    c.svg.onpointerdown = c.down; c.svg.onpointermove = c.move; c.svg.onpointercancel = c.up;
    c.svg.onpointerup = e => { const click = !c.moved; c.up(e); if (!click) return; const id = e.target.closest('.it')?.dataset.id, it = s.data.items.find(i => i.id === id); show(it && Object.values(it.bind || {}).some(x => x != null) ? it : null); };
    A.onLive = () => { c.refresh(); if (open) show(open); };
  }
  /** 下载单个 HTML：程序 + 画面 + 此刻的数值，不联网也能看 */
  async function saveHtml() {
    const all = list; for (const s of all) await backOf(s); // 等的时候切换画面会换掉 list
    const get = f => fetch(f, { cache: 'no-store' }).then(r => { if (!r.ok) throw Error(f + ' ' + r.status); return r.text(); });
    const [css, ...js] = await Promise.all(['app.css', 'i18n.js', 'draw.js', 'backdrop.js', 'chart.js', 'app.js', 'screen.js', 'pages.js'].map(get)), safe = s => s.replace(/<\/(script)/gi, '<\\/$1').replace(/<!--/g, '<\\!--');
    const data = JSON.stringify({ lang: A.lang, meta: { sources: A.meta.sources }, points: A.points, screens: all, live: A.live, lost: A.lost }).replace(/</g, '\\u003c');
    const page = `<!doctype html><html lang="${A.locale()}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WinCC</title><style>${css}</style></head><body><header id="bar"><nav id="tabs" role="tablist"></nav><div id="sources"></div></header><p id="notice" hidden></p><main id="view"></main><div id="toast"></div><datalist id="pointList"></datalist><datalist id="pointListAll"></datalist><script id="offlineData" type="application/json">${data}<\/script>${js.map(x => `<script>${safe(x)}<\/script>`).join('')}<script>APP.start()<\/script></body></html>`;
    A.download(`WinCC_${A.stamp()}.html`, page, 'text/html');
  }

  // ---- 编辑 ----
  async function edit(v, s, here = () => true) {
    let html = await backOf(s); if (!here()) return; // 底图单独放，撤回只记是第几份，不把几 MB 正文复制一百遍
    const data = structuredClone(s.data), names = { name_zh: s.name_zh, name_sr: s.name_sr, name_en: s.name_en }, c = canvas(data), stage = h('div', { class: 'stage editing' }, c.svg), side = h('div', { class: 'side' });
    let sel = null, drag = null, pipe = null, tap = 0, dirty = false, past = [], future = [], cand = null; // cand = 点中了、还没绑信号的底图元素
    const backs = html ? ['', html] : ['']; let impSeq = 0, saving = false; // impSeq：换底图要读文件、排版，后一次操作开始后前一次作废
    const snap = () => JSON.stringify({ data, names, bg: backs.indexOf(html) }), over = document.createElementNS(NS, 'g'); let last = snap();
    c.svg.append(over);
    const get = () => data.items.find(i => i.id === sel) || data.pipes.find(p => p.id === sel) || (cand?.id === sel ? cand : undefined);
    const bound = o => ['run', 'fault', 'value', 'level'].some(k => o.bind?.[k] != null);
    /** 底图元素绑了信号才存进画面，全部解绑就去掉 */
    function sync() { if (cand && bound(cand)) { data.items.push(cand); cand = null; } const o = get(); if (o?.type === 'html' && o !== cand && !bound(o)) { data.items = data.items.filter(i => i !== o); cand = o; } }
    const round = n => Math.round(n / SNAP) * SNAP;
    /** 每改一处调一次：记进撤回、重画 */
    function changed(redraw = true) { sync(); const n = snap(); if (n === last) return; past.push(last); if (past.length > 100) past.shift(); future = []; last = n; dirty = true; if (redraw) paint(); buttons(); }
    function jump(from, to) { if (!from.length) return; to.push(last); last = from.pop(); const o = JSON.parse(last); for (const k of Object.keys(data)) delete data[k]; Object.assign(data, o.data); Object.assign(names, o.names); dirty = true; cand = null; if (!get()) sel = null; impSeq++; if (backs[o.bg] !== html) { html = backs[o.bg]; showBack(); } paint(); props(); buttons(); }
    const showBack = () => c.setBack(stage, html).then(() => { paint(); props(); });
    function paint() { c.draw(); marks(); }
    function marks() {
      const o = get(); if (pipe) { over.innerHTML = `<path class="sel" d="${DRAW.pipePath(pipe)}"/>` + pipe.map(p => `<circle class="handle pt" cx="${p[0]}" cy="${p[1]}" r="5"/>`).join(''); return; }
      over.innerHTML = !o ? '' : o.pts ? o.pts.map((p, i) => `<circle class="handle pt" data-pt="${i}" cx="${p[0]}" cy="${p[1]}" r="7"/>`).join('') : `<rect class="sel" x="${o.x - 4}" y="${o.y - 4}" width="${o.w + 8}" height="${o.h + 8}"/>` + (o.type === 'html' ? '' : `<rect class="handle" data-size="1" x="${o.x + o.w - 2}" y="${o.y + o.h - 2}" width="13" height="13" rx="2"/>`);
    }
    const pick = id => { if (sel === id) return; if (cand?.id !== id) cand = null; sel = id; marks(); props(); };
    /** 选中底图上的元素：绑过的直接选那一项 */
    function pickEl(e) { if (!e) return; const old = data.items.find(i => i.type === 'html' && i.el === e.el); cand = old ? null : { id: newId(), type: 'html', bind: {}, ...e }; sel = old?.id || cand.id; marks(); props(); }

    c.svg.onpointerdown = e => {
      if (e.button) return; const [x, y] = c.at(e);
      if (pipe) { const fast = e.timeStamp - tap < 400; tap = e.timeStamp; addPt(x, y); if (fast && pipe.length > 1) endPipe(true); return; } // 每点一下都重画，浏览器的 dblclick 不一定来，自己算
      const o = get(), d = e.target.dataset;
      if (d.size) drag = { o, size: true, x, y, w: o.w, h: o.h };
      else if (d.pt) drag = { o, pt: +d.pt };
      else { let id = e.target.closest('[data-id]')?.dataset.id; if (!id) { const f = data.items.filter(i => i.type === 'frame' && x > i.x && x < i.x + i.w && y > i.y && y < i.y + 34).at(-1); id = f?.id; } pick(id || null); const n = get(); if (n?.type === 'html') return; if (n) drag = n.pts ? { o: n, x, y, all: structuredClone(n.pts) } : { o: n, x, y, ox: n.x, oy: n.y }; else { c.down(e); return; } }
      try { c.svg.setPointerCapture(e.pointerId); } catch { /* 模拟事件没有指针 */ }
    };
    c.svg.onpointermove = e => {
      const [x, y] = c.at(e);
      if (pipe) { if (!pipe.length) return; const p = ortho(pipe.at(-1), x, y); over.firstChild?.setAttribute('d', DRAW.pipePath([...pipe, p])); return; }
      if (!drag) { c.move(e); return; }
      const o = drag.o;
      if (drag.size) { o.w = Math.max(20, round(drag.w + x - drag.x)); o.h = Math.max(20, round(drag.h + y - drag.y)); }
      else if (drag.pt != null) o.pts[drag.pt] = [round(x), round(y)];
      else if (drag.all) { const dx = round(x - drag.x), dy = round(y - drag.y); o.pts = drag.all.map(p => [p[0] + dx, p[1] + dy]); }
      else { o.x = drag.ox + round(x - drag.x); o.y = drag.oy + round(y - drag.y); }
      paint();
    };
    c.svg.onpointerup = c.svg.onpointercancel = e => { if (drag) { drag = null; changed(); props(); return; } const click = c.back && !sel && !pipe && !c.moved && e.type === 'pointerup' && !e.button; c.up(e); if (click) pickEl(c.back.at(...c.at(e))); };
    const ortho = (a, x, y) => Math.abs(x - a[0]) > Math.abs(y - a[1]) ? [round(x), a[1]] : [a[0], round(y)]; // 管线横平竖直
    function addPt(x, y) { const p = pipe.length ? ortho(pipe.at(-1), x, y) : [round(x), round(y)], q = pipe.at(-1); if (!q || q[0] !== p[0] || q[1] !== p[1]) pipe.push(p); marks(); }
    function endPipe(keep) { const p = pipe; pipe = null; pipeBtn.classList.remove('on'); hint.textContent = t('addHint'); if (keep && p.length > 1) { const n = { id: newId(), pts: p, medium: 'slurry', thick: 8, bind: {} }; data.pipes.push(n); sel = n.id; changed(); props(); } else marks(); }
    function add(type) { const [w, hh] = DRAW.size(type), [x, y, bw, bh] = c.box, n = { id: newId(), type, x: round(x + bw / 2 - w / 2), y: round(y + bh / 2 - hh / 2), w, h: hh, bind: {} }; const base = TXT['t_' + type]; if (!['value', 'lamp', 'frame'].includes(type)) [n.label_zh, n.label_sr, n.label_en] = base; while (data.items.some(i => i.x === n.x && i.y === n.y)) { n.x += 20; n.y += 20; } data.items.push(n); sel = n.id; changed(); props(); }
    function remove() { if (!sel) return; cand = null; data.items = data.items.filter(i => i.id !== sel); data.pipes = data.pipes.filter(i => i.id !== sel); sel = null; changed(); props(); }
    function dup() { const o = structuredClone(get()); o.id = newId(); if (o.pts) { o.pts = o.pts.map(p => [p[0] + 20, p[1] + 20]); data.pipes.push(o); } else { o.x += 20; o.y += 20; data.items.push(o); } sel = o.id; changed(); props(); }
    function order(front) { const a = get().pts ? data.pipes : data.items, i = a.findIndex(x => x.id === sel), [o] = a.splice(i, 1); front ? a.push(o) : a.unshift(o); changed(); }

    async function importBack() {
      const my = ++impSeq, b = await pickBack(); if (!b || !here() || my !== impSeq) return; const before = data.items.length;
      if (!backs.includes(b.html)) backs.push(b.html); html = b.html; data.w = b.w; data.h = b.h;
      const gone = await c.setBack(stage, html); if (my !== impSeq || !here()) return; data.items = data.items.filter(i => !gone.includes(i));
      for (const n of autoBind(b.tags)) if (!data.items.some(i => i.type === 'html' && i.el === n.el)) data.items.push(Object.assign(n, c.back?.box(n.el)));
      sel = cand = null; changed(); props(); c.fit(); if (gone.length && before) A.toast(t('bgGone', { x: gone.length }), 8000);
    }
    async function dropBack() { if (!await A.ask(t('bgDropAsk'), t('bgDrop'), true)) return; impSeq++; html = ''; await c.setBack(stage, ''); data.items = data.items.filter(i => i.type !== 'html'); sel = cand = null; changed(); props(); }

    // 属性面板
    const field = (k, el) => [h('label', {}, t(k), el)], num = (o, k, def, opt = {}) => A.number(o[k] ?? def, x => { if (x == null) delete o[k]; else o[k] = x; changed(); }, { required: ['w', 'h'].includes(k), ...opt });
    const text = (o, k) => h('input', { value: o[k] || '', maxLength: 80, onchange: e => { o[k] = e.target.value.trim(); changed(); } });
    const check = (o, k, l) => h('label', { class: 'check' }, h('input', { type: 'checkbox', checked: !!o[k], onchange: e => { if (e.target.checked) o[k] = true; else delete o[k]; changed(); } }), t(l));
    const bind = (o, k, l) => field(l, A.picker(o.bind[k], id => { if (id !== o.bind[k]) for (const x of { run: ['on', 'inv', 'runBit'], fault: ['invF', 'faultBit'], value: ['mul'], level: ['min', 'max'] }[k] || []) delete o.bind[x]; if (id == null) delete o.bind[k]; else o.bind[k] = id; /* 换了点，原来的界限不能留着 */ changed(); props(); }, { label: t(l) }));
    function props() {
      const o = get(); if (o) o.bind ||= {};
      const f = (...x) => h('div', { class: 'form' }, x.flat(Infinity));
      if (!o) { side.replaceChildren(h('p', { class: 'muted' }, t('pickOne')), h('h3', {}, t('screenProps')), f(field('nZh', text(names, 'name_zh')), field('nSr', text(names, 'name_sr')), field('nEn', text(names, 'name_en')), field('width', num(data, 'w', 1500, { min: 300, max: 6000 })), field('height', num(data, 'h', 800, { min: 200, max: 6000 }))),
        h('h3', {}, t('bg')), h('p', { class: 'muted' }, t(html ? 'bgPick' : 'bgHint')), h('div', { class: 'row', style: 'margin-top:8px' }, h('button', { onclick: () => importBack().catch(A.fail) }, t(html ? 'bgChange' : 'bgImport')), html && h('button', { class: 'danger', onclick: dropBack }, t('bgDrop'))),
        h('h3', {}, ' '), h('div', { class: 'row' }, h('button', { onclick: exportFile }, t('exportData')), h('button', { onclick: importFile }, t('importData')), h('button', { class: 'danger', onclick: delScreen }, t('del')))); return; }
      const tools = h('div', { class: 'row', style: 'margin-top:14px' }, h('button', { onclick: dup }, t('copy')), h('button', { onclick: () => order(true) }, t('front')), h('button', { onclick: () => order(false) }, t('back')), h('button', { class: 'danger', onclick: remove }, t('del')));
      const word = k => o.bind[k] != null && A.byId.get(o.bind[k])?.kind !== 'bool', bit = k => field('bitNo', num(o.bind, k + 'Bit', null, { min: 0, max: 31, int: true }));
      const runBox = [bind(o, 'run', 'bRun'), o.bind.run != null && [word('run') && [bit('run'), field('on', num(o.bind, 'on', .5))], check(o.bind, 'inv', 'inv')]], faultBox = [bind(o, 'fault', 'bFault'), o.bind.fault != null && [word('fault') && bit('fault'), check(o.bind, 'invF', 'invF')]];
      const valueBox = [bind(o, 'value', 'bValue'), word('value') && field('mul', num(o.bind, 'mul', 1))];
      if (o.pts) { side.replaceChildren(h('h3', {}, t('props')), f(field('medium', sel_(MEDIA.map(m => [m, t('m_' + m)]), o.medium, x => { o.medium = x; changed(); })), field('thick', num(o, 'thick', 8, { min: 2, max: 40 })), runBox), tools); return; }
      if (o.type === 'html') {
        const up = c.back?.up(o.el);
        side.replaceChildren(h('h3', {}, t('t_html')), h('p', { class: 'muted' }, t(o === cand ? 'elHint' : 'elBound')), f(field('nZh', text(o, 'label_zh')), field('nSr', text(o, 'label_sr')), field('nEn', text(o, 'label_en')), valueBox, runBox, faultBox, bind(o, 'level', 'bLevel'), o.bind.level != null && h('div', { class: 'two' }, field('lvMin', num(o.bind, 'min', 0)), field('lvMax', num(o.bind, 'max', 100)))),
          h('div', { class: 'row', style: 'margin-top:14px' }, h('button', { disabled: !up, onclick: () => pickEl(up) }, t('elUp')), h('button', { class: 'danger', disabled: o === cand, onclick: remove }, t('elClear')))); return;
      }
      side.replaceChildren(h('h3', {}, t('t_' + o.type)), f(field('nZh', text(o, 'label_zh')), field('nSr', text(o, 'label_sr')), field('nEn', text(o, 'label_en')),
        DRAW.can(o.type, 'run') && [runBox, faultBox],
        DRAW.can(o.type, 'level') && [bind(o, 'level', 'bLevel'), o.bind.level != null && h('div', { class: 'two' }, field('lvMin', num(o.bind, 'min', 0)), field('lvMax', num(o.bind, 'max', 100)))],
        !['text', 'frame', 'lamp'].includes(o.type) && valueBox,
        h('div', { class: 'two' }, field('width', num(o, 'w', 0, { min: 20, max: 3000 })), field('height', num(o, 'h', 0, { min: 20, max: 3000 })), field('rot', num(o, 'rot', 0, { min: -360, max: 360 })), field('fontSize', num(o, 'size', o.type === 'text' ? 18 : 13, { min: 8, max: 80 }))), !['text', 'frame', 'value'].includes(o.type) && check(o, 'flip', 'flip')), tools);
    }
    const sel_ = (opts, val, fn) => h('select', { onchange: e => fn(e.target.value) }, opts.map(([k, l]) => h('option', { value: k, selected: k === val }, l)));
    const exportFile = () => A.download(`${names.name_en || names.name_zh || 'screen'}.wincc.json`, JSON.stringify({ wincc_screen: 1, ...names, data, ...(html ? { html } : {}), tags: Object.fromEntries([...new Set([...data.items, ...data.pipes].flatMap(o => ['run', 'fault', 'value', 'level'].map(k => o.bind?.[k])).filter(x => x != null))].map(id => [id, A.byId.get(id) && [A.byId.get(id).source, A.byId.get(id).item_id]])) }), 'application/json');
    function importFile() { const f = h('input', { type: 'file', accept: '.json', onchange: async () => { try {
      const d = JSON.parse(await f.files[0].text()); if (d.wincc_screen !== 1 || !Array.isArray(d.data?.items) || !Array.isArray(d.data.pipes)) throw 0; d.data = clean(d.data);
      for (const o of [...d.data.items, ...d.data.pipes]) for (const k of ['run', 'fault', 'value', 'level']) if (o.bind?.[k] != null) { const g = d.tags?.[o.bind[k]], p = g && A.points.find(x => x.source === g[0] && x.item_id === g[1]); if (p) o.bind[k] = p.id; else delete o.bind[k]; } // 点按位号重新对上，别的服务器编号不同
      for (const k of Object.keys(data)) delete data[k]; Object.assign(data, d.data); html = typeof d.html === 'string' && BACK.bytes(d.html) <= BACK.MAX ? d.html : ''; if (!backs.includes(html)) backs.push(html); const my = ++impSeq; await c.setBack(stage, html); if (my !== impSeq || !here()) return; sel = cand = null; changed(); props(); c.fit(); } catch { A.toast(t('badFile'), 5000); } } }); f.click(); }
    async function delScreen() { if (await A.ask(t('delScreen', { x: A.name(names) }), t('del'), true)) try { await A.call('/screens/' + s.id, { method: 'DELETE' }); dirty = false; A.go('flow'); } catch (e) { A.fail(e); } }
    async function save() { if (saving) return; saving = true; buttons(); const sent = last, o = JSON.parse(sent), bg = backs[o.bg]; try { const r = await A.call('/screens/' + s.id, { method: 'PUT', slow: true, body: { base_version: s.version, ...o.names, sort: s.sort, data: o.data, ...(bg !== (s.html || '') ? { html: bg } : {}) } }); s.version = r.version; Object.assign(s, o.names, { data: o.data, html: bg, has_html: !!bg }); dirty = last !== sent; A.toast(t('saved')); } catch (e) { if (e.status === 409) A.dialog(t('title'), h('p', {}, t('conflict')), [[t('close'), '', null], [t('dlMine'), 'primary', exportFile]]); else A.fail(e); } saving = false; buttons(); }

    const hint = h('span', { class: 'muted' }, t('addHint')), saveBtn = h('button', { class: 'primary', onclick: save }, t('save')), undoBtn = h('button', { onclick: () => jump(past, future) }, t('undo')), redoBtn = h('button', { onclick: () => jump(future, past) }, t('redo'));
    const pipeBtn = h('button', { class: 'wide', onclick: () => { if (pipe) { endPipe(false); return; } sel = null; props(); pipe = []; marks(); pipeBtn.classList.add('on'); hint.textContent = t('pipeHint'); } }, t('drawPipe'));
    const buttons = () => { saveBtn.disabled = !dirty || saving; undoBtn.disabled = !past.length; redoBtn.disabled = !future.length; };
    const palette = h('div', { class: 'palette' }, pipeBtn, DRAW.TYPES.map(k => { const b = h('button', { onclick: () => add(k) }), [w, hh] = DRAW.size(k); b.innerHTML = `<svg viewBox="-4 -4 ${w + 8} ${hh + 8}">${k === 'text' ? `<text x="${w / 2}" y="${hh}" text-anchor="middle" font-size="34">Aa</text>` : DRAW.shape(k, w, hh)}</svg>`; b.append(t('t_' + k)); return b; }));
    v.replaceChildren(h('div', { class: 'flowBar' }, saveBtn, undoBtn, redoBtn, h('button', { onclick: async () => { A.go('flow'); } }, t('exitEdit')), hint), h('div', { class: 'flowArea' }, palette, stage, side));
    const keys = e => {
      if (e.target.closest?.('input,select,dialog')) return; const o = get(), a = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
      if (e.key === 'Escape') { if (pipe) endPipe(false); else pick(null); } else if (e.key === 'Enter' && pipe) endPipe(true); else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') jump(...(e.shiftKey ? [future, past] : [past, future])); else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') jump(future, past); else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { if (dirty) save(); } else if (o && (e.key === 'Delete' || e.key === 'Backspace')) remove(); else if (o && a && o.type !== 'html') { const m = e.shiftKey ? 1 : SNAP; if (o.pts) o.pts = o.pts.map(p => [p[0] + a[0] * m, p[1] + a[1] * m]); else { o.x += a[0] * m; o.y += a[1] * m; } changed(); } else return; e.preventDefault();
    };
    const unload = e => { if (dirty) e.preventDefault(); };
    addEventListener('keydown', keys); addEventListener('beforeunload', unload);
    A.cleanup = () => { removeEventListener('keydown', keys); removeEventListener('beforeunload', unload); A.isDirty = A.relang = null; };
    const leave = async () => { if (dirty && !await A.ask(t('leaveEdit'), t('discard'), true)) return false; dirty = false; return true; };
    A.leave = leave; A.isDirty = () => dirty; A.onLive = () => { if (!drag) c.refresh(); }; A.relang = () => { paint(); props(); }; // 换语言不能丢掉没保存的修改
    paint(); props(); buttons(); if (html) await showBack();
  }
})();
