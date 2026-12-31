'use strict';
/* ===== 部件库：在网页里加的设备图形，不用更新系统 =====
   部件只是数据（形状、颜色、动作的说明，或几张图片），由这里画成 SVG；里面放不进脚本和外部链接。
   画面里引用：type = 'part_' + uid。登记到 DRAW 以后，放图形、绑信号、换图形都和自带的一样。
   定义的格式见 docs/WINCC_DESIGN.md「部件」。服务器校验一遍，这里显示前再校验一遍（文件、离线快照也走这里）。 */
(() => {
  const A = APP, { h, t } = A, X = A.parts = {}, UID = /^[a-z0-9]{12}$/, TYPE = /^part_[a-z0-9]{12}$/, HASH = /^[0-9a-f]{64}$/, DATA = /^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/]+=*$/;
  const ROLES = ['body', 'motor', 'steel', 'dark', 'indicator', 'hub', 'blade', 'inside', 'shell', 'rock', 'roller', 'mesh', 'plate'], ANIMS = ['spin', 'spinback', 'flip', 'shake', 'slide', 'blink', 'move'], SHOW = ['run', 'stop', 'fault', 'na'], LANGS = ['zh', 'sr', 'en'];
  let all = []; const data = new Map(), urls = new Map(); // 图片：哈希 → data URL（导出用）/ blob URL（显示用）
  X.is = type => TYPE.test(type || ''); X.of = type => all.find(p => 'part_' + p.uid === type); X.all = () => all;
  const names = p => Object.fromEntries(LANGS.map(c => ['name_' + c, String(p['name_' + c] || '').slice(0, 80)]));
  const fill = n => { for (const c of LANGS) n['name_' + c] ||= n['name_' + A.code()] || n.name_zh || n.name_en || n.name_sr; return n; };

  // ---- 校验：按白名单重建，不对就抛错 ----
  function check(d) {
    const bad = () => { throw Error(t('pBad')); }, num = (v, lo = -4000, hi = 4000) => typeof v === 'number' && Number.isFinite(v) && v >= lo && v <= hi ? v : bad(), opt = (v, ...r) => v == null ? undefined : num(v, ...r);
    const pts = (a, min) => Array.isArray(a) && a.length >= min && a.length <= 200 ? a.map(p => Array.isArray(p) && p.length === 2 ? [num(p[0]), num(p[1])] : bad()) : bad(), path = s => typeof s === 'string' && s.length <= 4000 && /^[MmLlHhVvCcSsQqTtAaZz\d\s,.+\-eE]+$/.test(s) ? s : bad();
    const color = v => v == null ? undefined : v === 'none' || DRAW.COLOR.test(v) ? v : bad();
    let n = 0, liquids = 0;
    const one = (s, deep) => {
      if (!s || typeof s !== 'object' || ++n > 400 || deep > 4) bad();
      if (s.t === 'group') return { t: 'group', shapes: Array.isArray(s.shapes) ? s.shapes.map(x => one(x, deep + 1)) : bad(), anim: s.anim == null ? undefined : ANIMS.includes(s.anim) ? s.anim : bad(), cx: opt(s.cx) || 0, cy: opt(s.cy) || 0, dx: opt(s.dx) || 0, dy: opt(s.dy) || 0, dur: opt(s.dur, .1, 60), show: s.show == null ? undefined : [].concat(s.show).map(x => SHOW.includes(x) ? x : bad()) };
      if (s.t === 'liquid') { if (++liquids > 1) bad(); return { t: 'liquid', d: path(s.d), top: num(s.top), bottom: num(s.bottom) }; }
      const st = { role: s.role == null ? undefined : ROLES.includes(s.role) ? s.role : bad(), fill: color(s.fill), stroke: color(s.stroke), sw: opt(s.sw, 0, 40), opacity: opt(s.opacity, 0, 1) };
      const g = { rect: () => ({ x: num(s.x), y: num(s.y), w: num(s.w, 0), h: num(s.h, 0), r: opt(s.r, 0) || 0 }), circle: () => ({ x: num(s.x), y: num(s.y), r: num(s.r, 0) }), ellipse: () => ({ x: num(s.x), y: num(s.y), rx: num(s.rx, 0), ry: num(s.ry, 0) }), line: () => ({ pts: pts(s.pts, 2) }), poly: () => ({ pts: pts(s.pts, 3) }), path: () => ({ d: path(s.d) }), text: () => ({ x: num(s.x), y: num(s.y), text: typeof s.text === 'string' && s.text.length <= 40 ? s.text : bad(), size: num(s.size, 4, 200) }) }[s.t];
      return g ? { t: s.t, ...g(), ...st } : bad();
    };
    if (!d || typeof d !== 'object') bad();
    const o = { w: num(d.w, 20, 2000), h: num(d.h, 20, 2000), can: Array.isArray(d.can) ? ['run', 'level', 'value'].filter(k => d.can.includes(k)) : bad(), words: d.words === 'open' ? 'open' : 'run', kind: d.kind };
    if (d.kind === 'shape') o.shapes = Array.isArray(d.shapes) && d.shapes.length ? d.shapes.map(s => one(s, 1)) : bad();
    else if (d.kind === 'image') { o.images = {}; for (const k of ['base', 'run', 'stop', 'fault']) if (d.images?.[k] != null) o.images[k] = typeof d.images[k] === 'string' && (HASH.test(d.images[k]) || DATA.test(d.images[k])) ? d.images[k] : bad(); if (!o.images.base) bad(); o.frame = d.frame === true; if (d.level) o.level = { x: num(d.level.x, 0), y: num(d.level.y, 0), w: num(d.level.w, 0), h: num(d.level.h, 0) }; }
    else bad();
    return JSON.parse(JSON.stringify(o)); // 去掉 undefined
  }
  X.check = check;

  // ---- 画 ----
  const src = v => DATA.test(v) ? v : urls.get(v) || '', cls = a => a.map(k => 's-' + k + (k === 'stop' ? ' s-free' : '')).join(' ');
  function shape(s) {
    if (s.t === 'liquid') return DRAW.liquid(s.d, s.top, s.bottom);
    if (s.t === 'group') {
      const dur = s.dur ? `animation-duration:${s.dur}s;` : '', kids = s.shapes.map(shape).join(''), wrap = x => s.show ? `<g class="show ${cls(s.show)}">${x}</g>` : x, a = s.anim;
      if (!a) return wrap(`<g>${kids}</g>`);
      if (['spin', 'spinback', 'flip'].includes(a)) return wrap(`<g transform="translate(${s.cx} ${s.cy})"><g class="${a === 'spinback' ? 'spin back' : a}" style="${dur}"><g transform="translate(${-s.cx} ${-s.cy})">${kids}</g></g></g>`);
      return wrap(`<g class="${{ shake: 'shake', slide: 'slide pSlide', blink: 'pBlink', move: 'pMove' }[a]}" style="${dur}--dx:${s.dx}px;--dy:${s.dy}px">${kids}</g>`);
    }
    const css = [s.fill && 'fill:' + s.fill, s.stroke && 'stroke:' + s.stroke, s.sw != null && 'stroke-width:' + s.sw, s.opacity != null && 'opacity:' + s.opacity].filter(Boolean).join(';'), at = `class="${s.role || 'pPlain'}" style="${css}"`, P = s.pts?.map(p => p.join(',')).join(' ');
    return s.t === 'rect' ? `<rect x="${s.x}" y="${s.y}" width="${s.w}" height="${s.h}" rx="${s.r}" ${at}/>` : s.t === 'circle' ? `<circle cx="${s.x}" cy="${s.y}" r="${s.r}" ${at}/>` : s.t === 'ellipse' ? `<ellipse cx="${s.x}" cy="${s.y}" rx="${s.rx}" ry="${s.ry}" ${at}/>`
      : s.t === 'line' ? `<polyline points="${P}" ${at.replace('style="', 'style="fill:none;')}/>` : s.t === 'poly' ? `<polygon points="${P}" ${at}/>` : s.t === 'path' ? `<path d="${s.d}" ${at}/>` : `<text x="${s.x}" y="${s.y}" text-anchor="middle" dominant-baseline="central" class="pText" style="font-size:${s.size}px;${css}">${DRAW.esc(s.text)}</text>`;
  }
  function draw(d, w, hh) {
    let inner;
    if (d.kind === 'shape') inner = d.shapes.map(shape).join('');
    else {
      const m = d.images, by = new Map(); for (const [st, v] of [['run', m.run || m.base], ['stop', m.stop || m.base], ['fault', m.fault || m.base], ['na', m.stop || m.base]]) by.set(v, [...(by.get(v) || []), st]);
      inner = [...by].map(([v, sts]) => src(v) ? `<image href="${src(v)}" width="${d.w}" height="${d.h}" preserveAspectRatio="none" class="show ${cls(sts)}"/>` : `<rect width="${d.w}" height="${d.h}" class="inside show ${cls(sts)}"/>`).join('');
      if (d.level && d.can.includes('level')) { const l = d.level; inner += `<g class="pLevel">${DRAW.liquid(`M${l.x} ${l.y}h${l.w}v${l.h}h${-l.w}z`, l.y, l.y + l.h)}</g>`; }
      if (d.frame) inner += `<rect x="-3" y="-3" width="${d.w + 6}" height="${d.h + 6}" rx="6" class="pFrame"/>`;
    }
    return `<g transform="scale(${w / d.w} ${hh / d.h})">${inner}</g>`;
  }
  /** 预览用的小图 */
  X.svg = (d, state = 'stop', level = .6) => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.setAttribute('viewBox', `-8 -8 ${d.w + 16} ${d.h + 16}`); s.innerHTML = `<g class="it ${state}"><g class="shape">${draw(d, d.w, d.h)}</g><text class="flag"></text></g>`; DRAW.apply(s.firstChild, { state, level: state === 'na' ? null : level, noLevel: state === 'na' }); return s; };

  const turning = a => !!a?.some(s => ['spin', 'spinback', 'slide'].includes(s.anim) || turning(s.shapes)); // 有转动、带面走动的才能反向
  function register(list) {
    DRAW.clearParts(); all = [];
    for (const p of list) try { const def = check(p.def); all.push({ ...p, def }); DRAW.addPart('part_' + p.uid, [def.w, def.h, (w, hh) => draw(def, w, hh), def.can.join(' ')], def.words === 'open', p.active !== false, turning(def.shapes)); TXT['t_part_' + p.uid] = LANGS.map(c => p['name_' + c] || p.name_zh || p.name_en || p.name_sr); } catch { /* 坏的部件当成没有，画面上显示占位 */ }
  }
  const images = d => d.kind === 'image' ? Object.values(d.images) : [];
  async function fetchImage(k) {
    if (DATA.test(k) || urls.has(k)) return; const r = await fetch('/api/wincc/parts/images/' + k, { headers: { Authorization: 'Bearer ' + (localStorage.getItem('token') || '') }, signal: AbortSignal.timeout(20000) }); if (!r.ok) throw Error('HTTP ' + r.status);
    const b = await r.blob(); data.set(k, await new Promise((ok, no) => { const f = new FileReader(); f.onload = () => ok(f.result); f.onerror = no; f.readAsDataURL(b); })); urls.set(k, URL.createObjectURL(b));
  }
  /** 取部件和图片。取不到图片不挡住画面，那台显示成灰块，下次再取 */
  X.load = async () => { if (A.offline) { register(A.offline.parts || []); return; } const got = await A.call('/parts'); await Promise.all([...new Set(got.flatMap(p => { try { return images(check(p.def)); } catch { return []; } }))].map(k => fetchImage(k).catch(() => {}))); register(got); };
  /** 画面文件、部件文件、离线快照里带的：图片写成 data URL，单独一个文件就完整 */
  X.pack = p => { const def = structuredClone(p.def); for (const k in def.images || {}) if (HASH.test(def.images[k])) { const v = data.get(def.images[k]); if (!v) throw Error(t('pNoImg')); def.images[k] = v; } return { uid: p.uid, ...names(p), def }; };
  X.used = items => [...new Set(items.map(i => i.type).filter(X.is))].map(X.of).filter(Boolean).map(X.pack);
  /** 文件里的部件 → 干净的列表；不对就抛错 */
  X.read = list => (Array.isArray(list) ? list : []).slice(0, 300).map(p => { if (!UID.test(p?.uid || '')) throw Error(t('pBad')); return { uid: p.uid, ...fill(names(p)), def: check(p.def) }; });
  /** 存进库里。replace = false：库里已有的不动。一个一个发，图片多也不会超时 */
  X.send = async (list, replace) => { const out = []; for (const p of list) out.push({ ...(await A.call('/parts/import', { method: 'POST', slow: true, body: { replace, items: [p] } })).results[0], p }); if (list.length) await X.load(); return out; };

  // ---- 部件库页面 ----
  const file = list => JSON.stringify({ wincc_parts: 1, parts: list.map(X.pack) }), save = async (n, list, kind = 'wincc_backup') => { await A.transfer(kind); return A.download(`${n.replace(/[\\/:*?"<>|]/g, '_')}.wincc-part.json`, file(list), 'application/json'); };
  X.open = async onclose => {
    await X.load(); const grid = h('div', { class: 'partGrid' }), run = fn => () => Promise.resolve(fn()).catch(A.fail);
    const d = A.dialog(t('parts'), h('div', {}, h('p', { class: 'muted' }, t('pIntro')), h('div', { class: 'row gap' }, h('button', { class: 'primary', onclick: () => editor(null, draw) }, t('pNew')), A.meta.can_import && h('button', { onclick: () => pick(draw) }, t('pImport')), A.meta.can_export && h('button', { onclick: run(() => save(t('parts') + '_' + A.stamp(), all, 'wincc_parts')) }, t('pExportAll'))), grid), [[t('close'), '', null]]);
    d.classList.add('wide'); if (onclose) d.addEventListener('close', onclose);
    async function act(fn) { try { await fn(); await X.load(); } catch (e) { A.fail(e); await X.load().catch(() => {}); } draw(); }
    function draw() {
      const body = p => ({ base_version: p.version, ...names(p), def: p.def, active: p.active });
      grid.replaceChildren(...all.map(p => h('div', { class: 'partCard' + (p.active ? '' : ' off') }, X.svg(p.def), h('b', {}, A.name(p)), h('small', { class: 'muted' }, t('pUsed', { x: p.used }) + (p.active ? '' : ' · ' + t('pOff'))),
        h('div', { class: 'row' }, h('button', { onclick: () => editor(p, draw) }, t('pEdit')), h('button', { onclick: () => history(p, draw) }, t('pOld')), A.meta.can_export && h('button', { onclick: run(() => save(A.name(p), [p], 'wincc_parts')) }, t('export1')), h('button', { title: t('pOffTip'), onclick: () => act(() => A.call('/parts/' + p.uid, { method: 'PUT', slow: true, body: { ...body(p), active: !p.active } })) }, t(p.active ? 'pStop' : 'pStart')),
          h('button', { class: 'danger', disabled: p.used > 0, title: p.used ? t('pInUse') : '', onclick: async () => { if (await A.ask(t('pDel', { x: A.name(p) }), t('del'), true)) act(async () => { await save(A.name(p), [p]); await A.call(`/parts/${p.uid}?base_version=${p.version}`, { method: 'DELETE' }); }); } }, t('del'))))));
      if (!all.length) grid.append(h('p', { class: 'muted' }, t('pNone')));
    }
    draw();
  };
  async function history(p, after) {
    let list; try { list = await A.call(`/parts/${p.uid}/versions`); await Promise.all(list.flatMap(v => images(v.def)).map(k => fetchImage(k).catch(() => {}))); } catch (e) { A.fail(e); return; }
    const d = A.dialog(t('pOldOf', { x: A.name(p) }), h('div', { class: 'partGrid' }, list.map((v, i) => { let pic; try { pic = X.svg(check(v.def)); } catch { pic = h('span', {}, '—'); } return h('div', { class: 'partCard' }, pic, h('b', {}, t('pVer', { x: v.version })), h('small', { class: 'muted' }, `${v.by} · ${A.time(v.at)}`), i ? h('button', { onclick: async () => { if (p.used && !await A.ask(t('pAll', { x: p.used }))) return; try { await A.call(`/parts/${p.uid}/restore`, { method: 'POST', body: { version: v.version, base_version: p.version } }); await X.load(); d.close(); after(); } catch (e) { A.fail(e); } } }, t('pBack')) : h('span', { class: 'muted' }, t('pNow'))); })), [[t('close'), '', null]]); d.classList.add('wide');
  }
  function pick(after) { const f = h('input', { type: 'file', accept: '.json', multiple: true, onchange: () => X.files([...f.files], after).catch(A.fail) }); f.click(); }
  /** 导入部件文件：新的直接加；库里已有、内容不同的，问一声再换 */
  X.files = async (files, after) => {
    const list = []; for (const f of files) { let j; try { j = JSON.parse((await f.text()).replace(/^\uFEFF/, '')); } catch { throw Error(`${f.name}：${t('fBroken')}`); } if (j?.wincc_parts !== 1) throw Error(`${f.name}：${t('pNotFile')}`); try { list.push(...X.read(j.parts)); } catch (e) { throw Error(`${f.name}：${e.message}`); } }
    const first = await X.send(list, false), other = first.filter(r => r.result === 'kept'); let changed = 0;
    if (other.length && await A.ask(t('pReplace', { x: other.map(r => '· ' + A.name(r.p)).join('\n') }), t('imReplace'), true)) { await save(t('bkFile'), other.map(r => X.of('part_' + r.uid)).filter(Boolean)); changed = (await X.send(other.map(r => ({ ...r.p, base_version: r.version })), true)).length; }
    A.toast(t('pDone', { x: first.filter(r => r.result === 'new').length, y: changed }), 5000); after?.();
  };

  // ---- 用图片做部件 ----
  const picture = url => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(Error(t('bgRead'))); i.src = url; });
  const paint = (img, w, hh) => { const c = document.createElement('canvas'); c.width = w; c.height = hh; const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(img, 0, 0, w, hh); return c; };
  /** 从四边往里，把和边上颜色差不多的变透明（设备里面同色的不动） */
  function cut(c) {
    const { width: w, height: hh } = c, g = c.getContext('2d'), im = g.getImageData(0, 0, w, hh), p = im.data, seen = new Uint8Array(w * hh), q = [];
    const corner = [0, w - 1, (hh - 1) * w, hh * w - 1].map(i => [...p.slice(i * 4, i * 4 + 4)]).filter(k => k[3] > 9), same = i => p[i * 4 + 3] < 10 || corner.some(k => Math.abs(p[i * 4] - k[0]) + Math.abs(p[i * 4 + 1] - k[1]) + Math.abs(p[i * 4 + 2] - k[2]) < 36);
    const add = i => { if (!seen[i] && same(i)) { seen[i] = 1; q.push(i); } };
    for (let x = 0; x < w; x++) { add(x); add((hh - 1) * w + x); } for (let y = 0; y < hh; y++) { add(y * w); add(y * w + w - 1); }
    while (q.length) { const i = q.pop(), x = i % w; p[i * 4 + 3] = 0; if (x) add(i - 1); if (x < w - 1) add(i + 1); if (i >= w) add(i - w); if (i < w * (hh - 1)) add(i + w); }
    g.putImageData(im, 0, 0);
  }
  const box = c => { const { width: w, height: hh } = c, p = c.getContext('2d').getImageData(0, 0, w, hh).data; let a = w, b = hh, x2 = -1, y2 = -1; for (let y = 0; y < hh; y++) for (let x = 0; x < w; x++) if (p[(y * w + x) * 4 + 3] > 10) { a = Math.min(a, x); x2 = Math.max(x2, x); b = Math.min(b, y); y2 = Math.max(y2, y); } return x2 < 0 ? [0, 0, w, hh] : [a, b, x2 + 1, y2 + 1]; };
  /** 看颜色猜是哪种状态：鲜艳的红 = 故障，绿 = 运行，其他 = 平时 */
  function guess(img) { const p = paint(img, 40, 40).getContext('2d').getImageData(0, 0, 40, 40).data; let r = 0, g = 0; for (let i = 0; i < p.length; i += 4) { if (p[i + 3] < 99) continue; if (p[i] > 110 && p[i] > p[i + 1] * 1.7 && p[i] > p[i + 2] * 1.7) r++; if (p[i + 1] > 90 && p[i + 1] > p[i] * 1.5 && p[i + 1] > p[i + 2] * 1.3) g++; } return r > 60 && r > g ? 'fault' : g > 60 ? 'run' : 'base'; }
  async function make(slots, clear) {
    const used = Object.entries(slots).filter(([, v]) => v), first = slots.base || used[0][1], f = Math.min(1, 700 / Math.max(first.width, first.height)), w = Math.max(1, Math.round(first.width * f)), hh = Math.max(1, Math.round(first.height * f)), cs = used.map(([k, i]) => [k, paint(i, w, hh)]);
    if (clear) for (const [, c] of cs) cut(c); // 几张图按同一个范围裁，换状态时不会跳
    const bs = cs.map(([, c]) => box(c)), a = [Math.min(...bs.map(b => b[0])), Math.min(...bs.map(b => b[1])), Math.max(...bs.map(b => b[2])), Math.max(...bs.map(b => b[3]))], W = a[2] - a[0], H = a[3] - a[1], out = {};
    for (const [k, c] of cs) for (let z = 1; ; z *= .8) { const o = document.createElement('canvas'); o.width = Math.max(1, Math.round(W * z)); o.height = Math.max(1, Math.round(H * z)); o.getContext('2d').drawImage(c, a[0], a[1], W, H, 0, 0, o.width, o.height); const u = o.toDataURL('image/png'); if (u.length < 640000 || z < .1) { out[k] = u; break; } }
    return { images: out, w: W, h: H };
  }
  function editor(p, after) {
    const n = p ? names(p) : names({}), own = p?.def, isShape = own?.kind === 'shape', slots = {}; let made = own && !isShape ? { images: { ...own.images } } : null, size = own ? [own.w, own.h] : null, level = own?.level || null, state = 'stop', seq = 0, drag = null;
    const has = { run: own ? own.can.includes('run') : true, level: own ? own.can.includes('level') : false }, look = h('div', { class: 'partLook' }), slotBox = h('div', { class: 'partSlots' }), hint = h('p', { class: 'muted imSum' });
    const box1 = (key, k, on) => { const e = h('input', { type: 'checkbox', checked: on, onchange: () => { if (key in has) has[key] = e.checked; show(); } }); return [e, h('label', { class: 'check' }, e, t(k))]; };
    const [, runL] = box1('run', 'pRun', has.run), [, lvL] = box1('level', 'pLevel', has.level), [open, openL] = box1('', 'pOpen', own?.words === 'open'), [frame, frameL] = box1('', 'pFrame', !!own?.frame), [clear, clearL] = box1('', 'pClear', !p); clear.onchange = async () => { await ready; rebuild(); };
    const single = () => { const m = made?.images, off = m?.stop || m?.base; return has.run && !(m?.run && m.run !== off); }; // 分不出运行和停止：一定要有色框
    /** 液位框不能超出图：缩放后的小数误差也算超出 */
    const inside = b => { const f = v => Math.floor(Math.max(0, v) * 10) / 10, x = f(b.x), y = f(b.y); return { x, y, w: f(Math.min(b.w, size[0] - x)), h: f(Math.min(b.h, size[1] - y)) }; };
    const def = () => isShape ? { ...own, words: open.checked ? 'open' : 'run' } : { w: size[0], h: size[1], can: [has.run && 'run', has.level && 'level', 'value'].filter(Boolean), words: open.checked ? 'open' : 'run', kind: 'image', images: made.images, frame: single() || frame.checked, ...(has.level ? { level: inside(level || { x: Math.round(size[0] * .15), y: Math.round(size[1] * .3), w: Math.round(size[0] * .7), h: Math.round(size[1] * .6) }) } : {}) };
    async function rebuild() { if (!Object.values(slots).some(Boolean)) { show(); return; } const my = ++seq; try { const m = await make(slots, clear.checked); if (my !== seq) return; m.images.base ||= m.images.stop || m.images.run || m.images.fault; const f = 120 / Math.max(m.w, m.h), old = size; size = [Math.max(20, Math.round(m.w * f)), Math.max(20, Math.round(m.h * f))]; if (level && old) level = { x: level.x * size[0] / old[0], y: level.y * size[1] / old[1], w: level.w * size[0] / old[0], h: level.h * size[1] / old[1] }; made = m; } catch (e) { A.fail(e); } show(); }
    /** 改已有的部件：先把原来的图都放回格子，换一张时别的不会丢 */
    const ready = (async () => { if (made) for (const [k, v] of Object.entries(made.images)) if (k !== 'stop' || !made.images.base) slots[k] = await picture(src(v)); })().catch(A.fail);
    async function add(files, slot) { await ready; for (const f of files) { if (!/\.(png|jpe?g|webp|bmp|gif)$/i.test(f.name)) { A.toast(t('pImgOnly'), 5000); continue; } const u = URL.createObjectURL(f); try { const i = await picture(u); let k = slot || guess(i); if (!slot && slots[k]) k = ['base', 'run', 'fault'].find(x => !slots[x]) || k; slots[k] = i; } catch (e) { A.fail(e); } finally { setTimeout(() => URL.revokeObjectURL(u), 60000); } } await rebuild(); }
    const choose = slot => { const f = h('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp,image/bmp,image/gif', multiple: !slot, onchange: () => add([...f.files], slot) }); f.click(); };
    function show() {
      openL.hidden = !has.run && !isShape; frameL.hidden = isShape; frame.disabled = single(); if (single()) frame.checked = true;
      slotBox.replaceChildren(...[['base', 'pBase'], ['run', 'pImgRun'], ['fault', 'pImgFault']].map(([k, l]) => { const v = made?.images[k], real = v && (k === 'base' || v !== made.images.base); return h('div', { class: 'partSlot' }, h('b', {}, t(l)), h('button', { class: 'pic', 'aria-label': t(l), onclick: () => choose(k) }, real ? h('img', { src: src(v), alt: '' }) : h('span', { class: 'muted' }, t('pPick'))), h('button', { disabled: !real || k === 'base', onclick: () => { delete made.images[k]; delete slots[k]; show(); } }, t('pTake'))); }));
      if (!isShape && !made) { look.replaceChildren(h('p', { class: 'muted' }, t('pFirst'))); hint.textContent = ''; return; }
      const d = def(), svg = X.svg(d, state); look.replaceChildren(h('div', { class: 'row' }, [['stop', open.checked ? 'v_stop' : 's_stop'], ['run', open.checked ? 'v_run' : 's_run'], ['fault', 's_fault'], ['na', 's_na']].map(([k, l]) => h('button', { class: state === k ? 'on' : '', onclick: () => { state = k; show(); } }, t(l)))), svg);
      hint.textContent = !isShape && has.level ? t('pDrag') : !isShape && single() ? t('pSingle') : '';
      if (isShape || !has.level) return; const at = e => { const q = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse()), lim = (v, m) => Math.round(Math.min(m, Math.max(0, v)) * 10) / 10; return [lim(q.x, d.w), lim(q.y, d.h)]; }; svg.classList.add('drags');
      const l = d.level, mark = document.createElementNS('http://www.w3.org/2000/svg', 'rect'); mark.setAttribute('class', 'sel'); const put = b => { for (const [k, v] of [['x', b.x], ['y', b.y], ['width', b.w], ['height', b.h]]) mark.setAttribute(k, v); }; put(l); svg.append(mark);
      svg.onpointerdown = e => { drag = at(e); svg.setPointerCapture(e.pointerId); }; svg.onpointermove = e => { if (!drag) return; const q = at(e); put({ x: Math.min(q[0], drag[0]), y: Math.min(q[1], drag[1]), w: Math.abs(q[0] - drag[0]), h: Math.abs(q[1] - drag[1]) }); }; svg.onpointerup = e => { if (!drag) return; const q = at(e), b = { x: Math.min(q[0], drag[0]), y: Math.min(q[1], drag[1]), w: Math.abs(q[0] - drag[0]), h: Math.abs(q[1] - drag[1]) }; drag = null; if (b.w > 4 && b.h > 4) level = b; show(); };
    }
    const f = h('div', { class: 'form' }, [['zh', 'nZh'], ['sr', 'nSr'], ['en', 'nEn']].map(([c, k]) => [h('label', { htmlFor: 'p' + c }, t(k)), h('input', { id: 'p' + c, maxLength: 80, value: n['name_' + c], oninput: e => { n['name_' + c] = e.target.value.trim(); } })]).flat());
    const d = A.dialog(t(p ? 'pEditOf' : 'pNew', { x: p ? A.name(p) : '' }), h('div', { class: 'partEdit' }, h('div', {}, f, !isShape && [h('div', { class: 'row', style: 'margin:12px 0 6px' }, h('button', { class: 'primary', onclick: () => choose() }, t('pChoose')), h('span', { class: 'muted' }, t('pChooseTip'))), slotBox, h('div', { class: 'partOpts' }, clearL, frameL, runL, lvL)], h('div', { class: 'partOpts' }, openL), isShape && h('p', { class: 'muted' }, t('pShapeTip'))), h('div', {}, look, hint)),
      [[t('cancel'), '', null], [t('save'), 'primary', async () => {
        if (!n.name_zh && !n.name_sr && !n.name_en) { A.toast(t('needName')); return false; } if (!isShape && !made) { A.toast(t('pFirst')); return false; }
        if (p?.used && !await A.ask(t('pAll', { x: p.used }))) return false; const body = { ...fill(n), def: check(def()) };
        await A.call(p ? '/parts/' + p.uid : '/parts', { method: p ? 'PUT' : 'POST', slow: true, body: p ? { ...body, base_version: p.version, active: p.active } : body }); await X.load(); after(); A.toast(t('saved'));
      }]]); d.classList.add('wide');
    d.ondragover = e => e.preventDefault(); d.ondrop = e => { e.preventDefault(); if (!isShape) add([...e.dataTransfer.files]); }; show();
  }
})();
