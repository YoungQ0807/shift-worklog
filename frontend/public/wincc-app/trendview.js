'use strict';
/* ===== 曲线：取数、画、手势（A.plot）和画面上的曲线窗（A.twin） =====
   曲线页和曲线窗共用 A.plot，每个实例自己管时间范围、请求和观察器，用完 destroy()。
   手势：鼠标移动 / 手指在曲线上左右滑 = 看那一刻的数；鼠标按住拖、手指拖底部时间轴 = 前后移时间；滚轮、双指、＋－ = 缩放。
   历史要晚一分钟左右才存好，最近一段用实时值补上（虚线），存好后自动换成历史。断线、坏质量留空，不补 0。 */
Object.assign(TXT, {
  twHow: ['移动鼠标或手指左右滑看数值；按住鼠标拖、手指拖底部时间轴看前后时间；Ctrl + 滚轮或双指缩放。', 'Pomerajte miš ili prst za vrednosti; prevucite mišem, ili prstom po vremenskoj osi, za drugo vreme; Ctrl + točkić ili dva prsta za uvećanje.', 'Move the mouse or slide a finger to read values; drag with the mouse, or drag the time axis with a finger, to move in time; Ctrl + wheel or pinch to zoom.'],
  twWin: ['曲线窗', 'Prozor trenda', 'Trend window'],
  twCompare: ['对比', 'Poređenje', 'Compare'], twCompareTip: ['打开后，双击别的设备会加进来一起看', 'Kad je uključeno, dvoklik na drugi uređaj dodaje njegove krive', 'When on, double-clicking another device adds its curves'],
  twPage: ['在曲线页打开', 'Otvori na strani trendova', 'Open on Trends page'], twLive: ['回到实时', 'Uživo', 'Back to live'],
  twEarlier: ['往前看', 'Ranije', 'Earlier'], twLater: ['往后看', 'Kasnije', 'Later'], twIn: ['时间放大', 'Uvećaj vreme', 'Zoom in time'], twOut: ['时间缩小', 'Umanji vreme', 'Zoom out time'],
  twTip: ['双击看曲线', 'Dvoklik za trend', 'Double-click for trend'], twRaw: ['图上显示的是 ×{x}', 'Na šemi je prikazano ×{x}', 'Shown ×{x} on the diagram'],
  twLiveNow: ['实时', 'uživo', 'live'], twNone: ['上面没有勾选信号', 'Nijedan signal nije izabran', 'No signal selected'], twMove: ['按住拖动窗口，也可以用方向键移动', 'Prevucite prozor ili koristite strelice', 'Drag to move the window, or use the arrow keys'],
});
(() => {
  const A = APP, { h, t } = A;
  const srcName = c => A.meta.sources.find(s => s.code === c)?.name || t('source', { x: c });

  // ---- 实时尾巴：每次取到实时值记一笔，只留 3 分钟（历史最多晚 71 秒左右） ----
  const KEEP = 180000, tails = new Map(); let watching = 0;
  const period = p => A.live.sources.find(s => s.code === p.source)?.period_ms || 1000;
  A.forgetTail = () => tails.clear();
  A.tail = () => {
    if (A.offline) return;
    if (!watching && A.points.length > 1000) { if (tails.size) tails.clear(); return; } // 点不多就一直攒着，双击时马上接得上；点太多时只在开着曲线时攒
    for (const p of A.points) {
      const n = A.now(p.id), a = tails.get(p.id) || [], last = a.at(-1);
      if (n.fresh) { if (last && n.at <= last[0]) continue; if (last && last[1] != null && n.at - last[0] > Math.max(6000, 3 * period(p) + 3000)) a.push([last[0] + 1, null]); a.push([n.at, +n.v]); }
      else if (last && last[1] != null) a.push([last[0] + 1, null]); else continue;
      const old = a.at(-1)[0] - KEEP; while (a.length && a[0][0] < old) a.shift(); tails.set(p.id, a);
    }
  };

  /** 历史 + 尾巴，只留看得见的一段（两边各多留一个点，线能画到边上） */
  function merge(s, tail, start, end, step) {
    let { t: T, avg, min, max } = s, live;
    let last = T.length - 1; while (last >= 0 && avg[last] == null) last--;
    const from = last < 0 ? -Infinity : T[last] + (step - 1) * 1000, add = (tail || []).filter(x => x[0] > from && x[0] <= end);
    const first = add.findIndex(x => x[1] != null);
    if (first >= 0) {
      const cutOff = last >= 0 && tail.some(x => x[1] == null && x[0] > T[last] && x[0] < add[first][0]), joined = last >= 0 && !cutOff && /* 中间断过线（可能就在历史最后那一段里）：不连 */ add[first][0] - from <= 6000, cut = joined ? last + 1 : T.findIndex(x => x >= add[first][0]), n = cut < 0 ? T.length : cut; // 接得上就去掉中间还没存好的空格，接不上就留着空
      const gap = !joined && last >= 0 && n === last + 1 ? [null] : [], one = a => [...a.slice(0, n), ...gap, ...add.slice(first).map(x => x[1])];
      live = n + gap.length; T = [...T.slice(0, n), ...gap.map(() => from + 1), ...add.slice(first).map(x => x[0])]; avg = one(avg); min = one(min); max = one(max);
    }
    let a = 0, b = T.length; while (a < b && T[a] < start) a++; while (b > a && T[b - 1] > end) b--; a = Math.max(0, a - 1); b = Math.min(T.length, b + 1);
    return { t: T.slice(a, b), avg: avg.slice(a, b), min: min.slice(a, b), max: max.slice(a, b), live: live == null ? undefined : Math.max(0, live - a) };
  }

  const MIN = 60e3, MAX = 366 * 86400e3;
  /** opt = {ids, span, wheel: 直接滚轮就缩放, alter: id → {mul}, onRange, onLoad}。时间都是毫秒 */
  A.plot = (opt = {}) => {
    const el = h('div', { class: 'plot' }), view = { start: 0, end: 0, hover: null }, P = { el, ids: opt.ids || [], span: opt.span || 3600e3, end: null, follow: true, got: null };
    let lanes = [], data = null, seq = 0, lastAt = 0, timer = 0, dead = false, sticky = 0, frame = 0; watching++;
    const now = () => A.live.now || Date.now();
    const range = () => { const end = P.follow ? now() : P.end; view.start = end - P.span; view.end = end; };

    P.load = async () => {
      clearTimeout(timer); timer = 0; lastAt = Date.now(); range(); if (data && (data.span !== P.span || data.ids !== P.ids.join() || view.start < data.a - 1 || view.end > data.b + Math.max(60000, P.span * .05))) stale(); const my = ++seq; opt.onRange?.(P); if (!P.ids.length) { data = null; P.got = null; build(); opt.onLoad?.(P); return; }
      const pad = P.span * .25, a = Math.max(0, view.start - pad), b = P.follow ? view.end : Math.min(now(), view.end + pad), ids = P.ids;
      let r; try { r = await A.call(`/trend?points=${ids}&start=${Math.round(a)}&end=${Math.round(Math.max(b, a + 1000))}&max=2000`); } catch (e) { if (my === seq && !dead) A.fail(e); return; }
      if (my !== seq || dead) return; data = { a, b, step: r.step, span: P.span, ids: ids.join(), series: new Map(r.series.map(s => [s.id, s])) }; P.got = { ids: ids.join(), step: r.step };
      build(); opt.onLoad?.(P);
    };
    const soon = (ms = 250) => { clearTimeout(timer); timer = setTimeout(P.load, ms); };
    P.setIds = ids => { P.ids = ids; build(); return P.load(); };
    /** 看哪一段：给 span 就跟着实时走；给 start、end 就停在那里 */
    P.show = ({ span, start, end }) => { if (span) { P.span = span; P.follow = true; } else { P.span = end - start; P.end = end; P.follow = false; } view.hover = null; return P.load(); };
    P.range = () => { range(); return [view.start, view.end]; };
    /** 移动、缩放后：先用手上的数据画，缺的稍后再取 */
    function moved(end, span = P.span) {
      const n = now(); P.span = Math.min(MAX, Math.max(MIN, span)); P.follow = end >= n - P.span * .005; P.end = Math.min(n, end); range(); opt.onRange?.(P); paint();
      seq++; // 路上的旧请求作废，不能盖掉现在的范围
      if (!data || !P.got || view.start < data.a - 1 || view.end > data.b + (P.follow ? Math.max(60000, P.span * .05) : 1000) || P.span !== data.span) { stale(); soon(); }
    }
    /** 范围变了、还没取到新的：旧的步长不能拿去导出 */
    const stale = () => { if (P.got) { P.got = null; opt.onLoad?.(P); } };
    P.pan = f => { range(); moved(view.end + P.span * f); };
    P.zoom = (f, at) => { range(); const span = Math.min(MAX, Math.max(MIN, P.span * f)), x = at == null ? view.end : at, k = (view.end - x) / P.span; moved(P.follow && at == null ? now() : x + k * span, span); };

    function build() {
      if (lanes.map(c => c.id).join() !== P.ids.join()) { lanes = P.ids.filter(i => A.byId.has(i)).map(lane); el.replaceChildren(...(lanes.length ? lanes.map(c => c.box) : [h('div', { class: 'empty' }, t(opt.empty || 'noTrend'))])); }
      paint();
    }
    function lane(id) {
      const p = A.byId.get(id), mul = opt.alter?.(id)?.mul, read = h('span', { class: 'read' }), canvas = h('canvas', { role: 'img', tabIndex: 0, 'aria-label': A.pname(p) });
      const c = { id, p, read, canvas, bool: p.kind === 'bool', lo: p.lo, hi: p.hi, loName: t('lo'), hiName: t('hi'), empty: t('noData'), fmt: x => A.fmt(x, p, false) };
      gestures(canvas); const more = [A.disp.get('show_unit') && p.unit, A.disp.get('show_source') && srcName(p.source), mul != null && mul !== 1 && t('twRaw', { x: mul.toLocaleString(A.locale()) })];
      c.box = h('div', { class: 'lane' }, h('div', { class: 'laneHead' }, h('b', {}, A.pshow(p)), h('span', { class: 'muted' }, more.filter(Boolean).join(' · ')), h('span', { class: 'grow' }), read), canvas); return c;
    }
    const NONE = { t: [], avg: [], min: [], max: [] };
    function paint() {
      if (dead) return; range();
      for (const c of lanes) {
        const s = c.series = merge(data?.series.get(c.id) || NONE, tails.get(c.id), view.start, view.end, data?.step || 1); CHART.draw(c, view, A.locale());
        let i = view.hover != null && s.t.length ? CHART.near(s.t, view.hover) : -1; if (i < 0) for (i = s.t.length - 1; i >= 0 && s.avg[i] == null; i--);
        if (view.hover == null && P.follow && !A.now(c.id).fresh) { c.read.textContent = '— ' + t('s_na'); continue; } // 断线、坏质量：不把最后一个旧值当成现在的
        const v = s.avg[i], raw = s.live != null && i >= s.live;
        c.read.textContent = i < 0 ? '' : `${A.time(s.t[i])}   ` + (v == null ? t('noData') : c.bool ? (v > 0 && v < 1 ? `${t('onT')} ${A.pct(v)}` : A.fmt(v, c.p)) : !raw && data.step !== 1 ? `${t('avg')} ${A.fmt(v, c.p)}   ${t('min')} ${c.fmt(s.min[i])}   ${t('max')} ${c.fmt(s.max[i])}` : A.fmt(v, c.p) + (raw ? ` · ${t('twLiveNow')}` : ''));
      }
    }
    const later = () => { if (!frame) frame = requestAnimationFrame(() => { frame = 0; paint(); }); };
    P.paint = paint; P.rebuild = () => { P.ids = P.ids.filter(i => A.byId.has(i)); lanes = []; el.replaceChildren(); build(); };

    function gestures(cv) {
      const pts = new Map(); let mode = null, x0 = 0, end0 = 0, gap = 0;
      const width = () => cv.getBoundingClientRect().width - CHART.LEFT - CHART.RIGHT, hover = e => { clearTimeout(sticky); view.hover = CHART.timeAt(cv, e, view); later(); };
      const spread = () => { const [a, b] = [...pts.values()]; return Math.max(20, Math.abs(a.clientX - b.clientX)); };
      cv.onpointerdown = e => {
        if (e.pointerType === 'mouse' && e.button) return; pts.set(e.pointerId, e); cv.setPointerCapture(e.pointerId);
        if (pts.size === 2) { mode = 'pinch'; gap = spread(); view.hover = null; return; }
        const axis = e.clientY > cv.getBoundingClientRect().bottom - (e.pointerType === 'mouse' ? CHART.AXIS : 34); mode = e.pointerType === 'mouse' || axis ? 'pan' : 'read'; x0 = e.clientX; range(); end0 = view.end; if (mode === 'read') hover(e);
      };
      cv.onpointermove = e => {
        if (!pts.has(e.pointerId)) { if (e.pointerType === 'mouse') hover(e); return; } pts.set(e.pointerId, e);
        if (mode === 'pinch' && pts.size === 2) { const g = spread(), [a, b] = [...pts.values()], at = CHART.timeAt(cv, { clientX: (a.clientX + b.clientX) / 2 }, view); P.zoom(gap / g, at); gap = g; }
        else if (mode === 'pan') { if (!cv.classList.contains('panning')) { if (Math.abs(e.clientX - x0) < 4) return; cv.classList.add('panning'); } view.hover = null; moved(end0 - (e.clientX - x0) / width() * P.span); }
        else if (mode === 'read') hover(e);
      };
      const done = e => {
        if (!pts.delete(e.pointerId)) return; cv.classList.remove('panning'); if (e.pointerType !== 'mouse' && mode === 'read') { clearTimeout(sticky); sticky = setTimeout(() => { view.hover = null; later(); }, 5000); } // 手指抬起后，数字再留 5 秒
        mode = null;
      };
      cv.onpointerup = done; cv.onpointercancel = done; cv.onpointerleave = e => { if (e.pointerType === 'mouse' && !pts.size) { view.hover = null; later(); } };
      cv.addEventListener('wheel', e => { if (!opt.wheel && !e.ctrlKey) return; e.preventDefault(); P.zoom(e.deltaY > 0 ? 1.25 : .8, CHART.timeAt(cv, e, view)); }, { passive: false });
      // 键盘：左右键移动竖线（按住 Shift 移动时间），＋－ 缩放
      cv.onkeydown = e => {
        const d = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (e.ctrlKey || e.metaKey || e.altKey) return;
        if (d && e.shiftKey) P.pan(d * .1); else if (d) { range(); view.hover = Math.min(view.end, Math.max(view.start, (view.hover ?? view.end) + d * P.span / 200)); paint(); } else if (e.key === '+' || e.key === '=') P.zoom(.8); else if (e.key === '-') P.zoom(1.25); else return; e.preventDefault(); e.stopPropagation();
      };
      cv.onblur = () => { view.hover = null; later(); };
    }

    /** 跟着实时走：每次有新值就补画尾巴，隔一阵再取历史；正在看某一刻时不动 */
    P.live = () => { if (dead || !P.ids.length || view.hover != null || !P.follow) return; if (!timer && Date.now() - lastAt > Math.max(10000, P.span / 720)) P.load(); paint(); };
    const ro = new ResizeObserver(later); ro.observe(el); addEventListener('themechange', paint);
    P.destroy = () => { if (dead) return; dead = true; watching--; seq++; clearTimeout(timer); clearTimeout(sticky); cancelAnimationFrame(frame); ro.disconnect(); removeEventListener('themechange', paint); el.remove(); };
    return P;
  };

  /** 时间范围按钮：看多长、前后移、缩放、回到实时。返回 [元素, 按当前状态刷新] */
  A.SPANS = [['h1', 3600e3], ['h8', 8 * 3600e3], ['h24', 86400e3], ['d7', 7 * 86400e3], ['d30', 30 * 86400e3]];
  A.plotBar = (get, onspan) => {
    const spans = A.SPANS.map(([k, ms]) => h('button', { type: 'button', onclick: () => onspan(ms) }, t(k))), icon = (x, k, fn) => h('button', { type: 'button', class: 'icon', title: t(k), 'aria-label': t(k), onclick: fn }, x);
    const fwd = icon('▶', 'twLater', () => get().pan(.5)), live = h('button', { type: 'button', onclick: () => get().show({ span: get().span }) }, t('twLive'));
    return [[...spans, icon('◀', 'twEarlier', () => get().pan(-.5)), fwd, icon('＋', 'twIn', () => get().zoom(.5)), icon('－', 'twOut', () => get().zoom(2)), live], P => { spans.forEach((b, i) => b.classList.toggle('on', P.follow && A.SPANS[i][1] === P.span)); fwd.disabled = live.disabled = P.follow; }];
  };

  // ---- 画面上的曲线窗：只开一个，不挡住后面的画面 ----
  const W = A.twin = {}, KEY = 'winccTrendWin'; let win = null, compare = false;
  let box = null; try { box = JSON.parse(localStorage.getItem(KEY)); } catch { /* 用默认位置 */ }
  if (!['x', 'y', 'w', 'h'].every(k => Number.isFinite(box?.[k]))) box = null;
  const slim = () => innerWidth <= 760;
  /** 一台设备的信号和变量 → 候选。默认勾数值、液位和显示在图上的变量；都没有就勾全部变量，再没有就勾运行、故障。only = 只勾这一个点 */
  const pickOf = (it, title, only) => {
    const b = it.bind || {}, vars = (it.vars || []).filter(v => A.byId.has(v.point)), seen = new Set();
    const all = [...['value', 'level'].map(k => ({ id: b[k], kind: k, main: 1, mul: k === 'value' ? b.mul : undefined })), ...vars.map(v => ({ id: v.point, kind: 'var', main: v.show ? 1 : 2, name: () => A.texts.pick(v, 'label_') || A.pshow(A.byId.get(v.point)), mul: v.mul })), ...['run', 'fault'].map(k => ({ id: b[k], kind: k, main: 3 }))].filter(g => A.byId.has(g.id) && !seen.has(g.id) && seen.add(g.id));
    const best = Math.min(...all.map(g => g.main)); return all.map(g => ({ ...g, title, on: only != null ? g.id === only : g.main === best }));
  };
  /** 弹出一台设备的曲线。没有信号就什么都不做，返回 false */
  W.open = (it, title, only) => {
    const got = pickOf(it, title, only); if (A.offline || !got.length) return false;
    if (!win) create(); else if (!win.el.contains(document.activeElement)) win.back = document.activeElement; const add = compare && win.sig.length > 0, base = add ? win.sig : [];
    for (const g of got) { const old = base.find(x => x.id === g.id); if (old) old.on ||= g.on; else base.push(g); }
    let n = 0, over = false; for (const s of base) if (s.on && ++n > 8) { s.on = false; over = true; } if (over) A.toast(t('max8'));
    win.sig = base; win.sync(); host(); if (A.kb.on) win.el.querySelector('.lane canvas')?.focus(); return true;
  };
  W.close = quiet => { if (!win) return; const w = win, mine = w.el.contains(document.activeElement) || A.kb.idle(); /* 正在别处操作，不抢焦点 */ win = null; w.plot.destroy(); w.ro.disconnect(); w.el.remove(); if (quiet === true || !mine) return; if (w.back?.isConnected && w.back !== document.body) w.back.focus?.(); if (A.kb.on && document.activeElement !== w.back) A.kb.enter([...document.querySelectorAll('dialog[open]')].at(-1)); };
  W.isOpen = () => !!win;
  W.live = () => win?.plot.live();
  /** 点表变了、换语言、显示设置变了 */
  W.redraw = () => { if (!win) return; const { sig } = win, { span, end, follow } = win.plot, back = win.back, inside = win.el.contains(document.activeElement), at = inside && document.activeElement.dataset.k; W.close(true); create(); win.back = back; win.sig = sig.filter(s => A.byId.has(s.id)); if (!win.sig.length) { W.close(); return; } if (!follow) Object.assign(win.plot, { span, end, follow }); else win.plot.span = span; win.sync(); host(); if (inside) ((at && win.el.querySelector(`input[data-k="${at}"]`)) || win.el.querySelector('.lane canvas') || win.el.querySelector('button'))?.focus(); };

  /** 参数面板是模态弹窗，曲线窗要放进它里面才点得到；它关了再挪出来 */
  function host() {
    const d = [...document.querySelectorAll('dialog.pnBox[open]')].at(-1) || document.body, /* 只进参数面板，不进别的弹窗 */ e = win.el; if (e.parentNode === d) return; d.append(e); place();
    if (d !== document.body) d.addEventListener('close', () => { if (win?.el === e) { document.body.append(e); place(); } }, { once: true });
  }
  function place() {
    if (!win) return; const s = win.el.style; if (slim()) { s.left = s.top = s.width = s.height = ''; return; }
    const w = Math.min(box?.w || 620, innerWidth - 16), hh = Math.min(box?.h || 400, innerHeight - 16), x = Math.min(Math.max(8, box?.x ?? innerWidth - w - 24), innerWidth - w - 8), y = Math.min(Math.max(8, box?.y ?? innerHeight - hh - 24), innerHeight - hh - 8);
    Object.assign(s, { left: x + 'px', top: y + 'px', width: w + 'px', height: hh + 'px' });
  }
  function remember() { if (!win || slim()) return; const r = win.el, w = r.offsetWidth; if (!w) return; box = { x: r.offsetLeft, y: r.offsetTop, w, h: r.offsetHeight }; try { localStorage.setItem(KEY, JSON.stringify(box)); } catch { /* 不让存就算了 */ } }
  addEventListener('resize', place);

  function create() {
    const title = h('b', { class: 'twTitle' }), chips = h('div', { class: 'twSig' }), info = h('span', { class: 'muted twInfo' }), back = document.activeElement;
    const plot = A.plot({ span: A.disp.get('span') * 1000, wheel: true, empty: 'twNone', alter: id => win?.sig.find(s => s.id === id), onRange: P => mark(P), onLoad: P => { info.textContent = P.got ? A.stepText(P.got.step) : ''; } });
    const [btns, mark] = A.plotBar(() => plot, span => plot.show({ span }));
    const cmp = h('button', { type: 'button', title: t('twCompareTip'), 'aria-pressed': String(compare), class: compare ? 'on' : '', onclick: () => { compare = !compare; cmp.classList.toggle('on', compare); cmp.setAttribute('aria-pressed', String(compare)); } }, t('twCompare'));
    const head = h('div', { class: 'twHead', title: slim() ? '' : t('twMove'), tabIndex: 0, role: 'group', 'aria-label': t('twMove') }, title, cmp, A.only == null && A.disp.get('tabs').includes('trend') && h('button', { type: 'button', onclick: () => { const ids = plot.ids; W.close(); document.querySelectorAll('dialog.pnBox[open]').forEach(d => d.close()); A.go('trend', ids); } }, t('twPage')), h('button', { type: 'button', class: 'icon', title: t('close'), 'aria-label': t('close'), onclick: W.close }, '✕'));
    const el = h('section', { class: 'twin', role: 'dialog', 'aria-label': t('twWin') }, head, h('div', { class: 'twBar' }, btns, h('span', { class: 'grow' }), info), chips, plot.el);
    // 拖标题栏移动
    let from = null; const move = (x, y) => { el.style.left = Math.min(Math.max(8 - el.offsetWidth + 120, x), innerWidth - 120) + 'px'; el.style.top = Math.min(Math.max(0, y), innerHeight - 44) + 'px'; };
    head.onpointerdown = e => { if (slim() || e.button || e.target.closest('button')) return; from = [e.clientX - el.offsetLeft, e.clientY - el.offsetTop]; head.setPointerCapture(e.pointerId); };
    head.onpointermove = e => { if (from) move(e.clientX - from[0], e.clientY - from[1]); }; head.onpointerup = head.onpointercancel = () => { if (from) { from = null; remember(); } };
    head.onkeydown = e => { const d = { ArrowLeft: [-20, 0], ArrowRight: [20, 0], ArrowUp: [0, -20], ArrowDown: [0, 20] }[e.key]; if (!d || slim() || e.target !== head) return; e.preventDefault(); e.stopPropagation(); if (e.shiftKey) { el.style.width = Math.min(innerWidth - 16, Math.max(320, el.offsetWidth + d[0])) + 'px'; el.style.height = Math.min(innerHeight - 16, Math.max(240, el.offsetHeight + d[1])) + 'px'; } else move(el.offsetLeft + d[0], el.offsetTop + d[1]); remember(); };
    el.onkeydown = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); W.close(); } };
    const ro = new ResizeObserver(() => { if (!from) remember(); });
    const sync = () => {
      const many = new Set(win.sig.map(s => s.title)).size > 1; title.textContent = [...new Set(win.sig.map(s => s.title))].join(' / ');
      chips.replaceChildren(...win.sig.map(s => h('label', { class: 'check', title: A.pname(A.byId.get(s.id)) }, h('input', { type: 'checkbox', 'data-k': s.id, checked: s.on, onchange: e => { if (e.target.checked && win.sig.filter(x => x.on).length >= 8) { e.target.checked = false; A.toast(t('max8')); return; } s.on = e.target.checked; plot.setIds(win.sig.filter(x => x.on).map(x => x.id)); } }), (many ? s.title + ' · ' : '') + (s.name ? s.name() : t({ value: 'bValue', level: 'bLevel', run: 'bRun', fault: 'bFault' }[s.kind])))));
      plot.setIds(win.sig.filter(x => x.on).map(x => x.id));
    };
    win = { el, plot, sync, ro, back, sig: [] }; document.body.append(el); place(); ro.observe(el);
  }

  /** 同一样东西 350 毫秒内点两下（鼠标、手指都算）。key(e) 说点的是哪一个，不能点的返回 null */
  A.twice = (el, key, fn) => { let last = null, at = 0, x = 0, y = 0; el.addEventListener('pointerup', e => { const k = key(e); if (e.button || k == null) { last = null; return; } if (k === last && e.timeStamp - at < 350 && Math.hypot(e.clientX - x, e.clientY - y) < 24) { last = null; fn(k); return; } last = k; at = e.timeStamp; x = e.clientX; y = e.clientY; }); };
  A.stepText = s => s < 60 ? t('stepS', { x: s }) : s < 3600 ? t('stepM', { x: s / 60 }) : t('stepH', { x: s / 3600 });
})();
