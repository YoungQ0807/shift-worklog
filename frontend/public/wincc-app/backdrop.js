'use strict';
/* ===== 导入的底图：HTML / SVG / 图片 =====
   文件不可信，两道防线：
   1. 清洗：去掉脚本、事件、外部链接、内嵌网页（读出来显示前再洗一遍，不信服务器和文件里存的）；
   2. 放在 sandbox="allow-same-origin" 的 iframe 里：没有 allow-scripts，任何脚本都不执行；CSP 不许联网。
      不要加 allow-scripts：两个一起开等于没有隔离。
   导入时给每个元素编号（data-w），图上元素绑定信号时记的是这个编号；重新导入时有 id 的元素编号不变，绑定不丢；
   没有 id 的编号带文件指纹，换了文件就对不上，绝不会把旧信号套到另一台设备上。 */
const BACK = (() => {
  const MAX = 3 * 1024 * 1024, WID = /^[\w:.-]{1,80}$/;
  const DROP = 'script,noscript,iframe,frame,frameset,object,embed,applet,portal,link,meta,base,template,audio,video,source,track,title';
  const LINKS = ['href', 'xlink:href', 'src', 'srcset', 'action', 'formaction', 'poster', 'background', 'data', 'srcdoc', 'ping', 'target', 'manifest'];
  const CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; form-action 'none'; base-uri 'none'";
  const bytes = s => new TextEncoder().encode(s).length;

  /** 清洗整份文档。返回去掉了什么，导入时告诉用户 */
  function wash(doc) {
    const lost = { script: 0, link: 0 };
    for (const e of doc.querySelectorAll(DROP)) {
      if (e.localName === 'script') lost.script++;
      else if (e.localName === 'link' ? /stylesheet/i.test(e.rel) : /^(iframe|frame|object|embed)$/.test(e.localName)) lost.link++;
      e.remove();
    }
    for (const e of doc.querySelectorAll('*')) {
      // 动画能在显示时改链接，一律不要改这几个属性的动画
      if (/^(animate|set)/i.test(e.localName) && /href|src|^on/i.test(e.getAttribute('attributeName') || '')) { e.remove(); continue; }
      for (const a of [...e.attributes]) {
        const k = a.name.toLowerCase();
        if (k.startsWith('on')) { e.removeAttribute(a.name); continue; }
        if (!LINKS.includes(k) || a.value.trim().startsWith('#') || (/^(src|href|xlink:href)$/.test(k) && /^data:image\/(png|jpe?g|gif|webp|bmp|svg\+xml)[;,]/i.test(a.value.trim()) && /^(img|image|feimage)$/i.test(e.localName))) continue;
        if (/^(img|image)$/i.test(e.localName) && a.value) lost.link++;
        e.removeAttribute(a.name);
      }
    }
    return lost;
  }
  /** 编号：有 id 的用 id，没有的按顺序。只在导入时做一次，存进文件里 */
  function number(doc) {
    const used = new Set(), html = doc.documentElement.outerHTML; let n = 0, f = 5381, g = 52711;
    for (let i = 0; i < html.length; i++) { const c = html.charCodeAt(i); f = Math.imul(f, 33) ^ c; g = Math.imul(g, 31) + c | 0; }
    const pre = `n${(f >>> 0).toString(36)}${(g >>> 0).toString(36)}-`;
    for (const e of doc.body.querySelectorAll('*')) {
      let k = e.id && WID.test('i-' + e.id) ? 'i-' + e.id : pre + ++n; while (used.has(k)) k = pre + ++n;
      used.add(k); e.setAttribute('data-w', k);
    }
  }
  const parse = html => new DOMParser().parseFromString(html, 'text/html');

  /** 中文 HTML 常有 GBK 的：不是正确的 UTF-8 就按 GB18030 读 */
  async function readText(file) {
    const buf = await file.arrayBuffer(), b = new Uint8Array(buf);
    const enc = b[0] === 0xff && b[1] === 0xfe ? 'utf-16le' : b[0] === 0xfe && b[1] === 0xff ? 'utf-16be' : 'utf-8';
    try { return new TextDecoder(enc, { fatal: true }).decode(buf); } catch { return new TextDecoder('gb18030').decode(buf); }
  }

  /** 选好的文件 → {html, w, h, lost, tags}。读不出来就抛错，文字 = i18n 的键 */
  async function load(file) {
    const kind = /\.(html?|xhtml)$/i.test(file.name) ? 'html' : /\.svg$/i.test(file.name) ? 'svg' : /\.(png|jpe?g|webp|bmp|gif)$/i.test(file.name) ? 'img' : null;
    if (/\.(pdl|pdt|fct)$/i.test(file.name)) throw Error('bgPdl');
    if (!kind) throw Error('bgType');
    if (file.size > 40 * 1024 * 1024) throw Error('bgBig');
    if (kind === 'img') return image(file);
    const text = await readText(file); let doc, w = 0, h = 0;
    if (kind === 'svg') {
      const x = new DOMParser().parseFromString(text, 'image/svg+xml'), svg = x.documentElement;
      if (svg.localName !== 'svg' || x.querySelector('parsererror')) throw Error('bgRead');
      const vb = (svg.getAttribute('viewBox') || '').trim().split(/[\s,]+/).map(Number), px = k => { const v = svg.getAttribute(k) || ''; return /^[\d.]+(px)?$/.test(v.trim()) ? parseFloat(v) : 0; };
      w = px('width') || vb[2] || 1500; h = px('height') || vb[3] || 800;
      if (!svg.hasAttribute('viewBox')) svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
      // 太小的图（按毫米画的）放大到好操作的尺寸
      const f = Math.min(6000 / w, 6000 / h, Math.max(1, 1000 / w)); w = Math.round(w * f); h = Math.round(h * f);
      svg.setAttribute('width', w); svg.setAttribute('height', h); svg.style.display = 'block';
      doc = parse('<body style="margin:0">'); doc.body.append(doc.importNode(svg, true));
    } else doc = parse(text);
    const lost = wash(doc); number(doc);
    if (!doc.body.querySelector('*')) throw Error(lost.script ? 'bgScript' : 'bgRead');
    if (!w) [w, h] = await measure(doc);
    const html = doc.documentElement.outerHTML; if (bytes(html) > MAX) throw Error('bgBig');
    const tags = [...doc.body.querySelectorAll('[data-tag]')].map(e => ({ el: e.getAttribute('data-w'), tag: e.getAttribute('data-tag').trim(), bind: e.getAttribute('data-bind') }));
    return { html, w, h, lost, tags };
  }
  async function image(file) {
    let bmp; try { bmp = await createImageBitmap(file); } catch { throw Error('bgRead'); }
    const f = Math.min(1, 2560 / bmp.width, 2560 / bmp.height), w = Math.round(bmp.width * f), h = Math.round(bmp.height * f);
    const cv = document.createElement('canvas'); cv.width = w; cv.height = h; const g = cv.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); g.drawImage(bmp, 0, 0, w, h); bmp.close();
    let src = ''; for (const q of [.92, .8, .6]) { src = cv.toDataURL('image/webp', q); if (!src.startsWith('data:image/webp')) src = cv.toDataURL('image/jpeg', q); if (src.length < MAX - 4096) break; } // Safari 不会压 webp
    if (src.length > MAX - 4096) throw Error('bgBig');
    return { html: `<html><head></head><body style="margin:0"><img src="${src}" width="${w}" height="${h}" style="display:block"></body></html>`, w, h, lost: { script: 0, link: 0 }, tags: [] };
  }

  function frame(doc) {
    const f = document.createElement('iframe'); f.className = 'back'; f.style.colorScheme = 'light'; // 底图是「纸面」，黑夜模式下不变色
    f.setAttribute('sandbox', 'allow-same-origin'); f.tabIndex = -1; f.setAttribute('aria-hidden', 'true');
    const m = doc.createElement('meta'); m.httpEquiv = 'Content-Security-Policy'; m.content = CSP;
    // 绑定了信号的元素怎么变：图形换填充色，线换线色，一组图形和图片加光晕，网页元素换底色
    const own = doc.createElement('style'); own.textContent = '[data-s=run]{--wc:#26b83c}[data-s=stop]{--wc:#aab4bd}[data-s=fault]{--wc:#e5484d;animation:wcb 1s steps(2,jump-none) infinite}[data-s=na]{opacity:.35!important}[data-p=fill]{fill:var(--wc)!important}[data-p=stroke]{stroke:var(--wc)!important}[data-p=glow]{filter:drop-shadow(0 0 3px var(--wc)) drop-shadow(0 0 5px var(--wc))!important}[data-p=back]{background:var(--wc)!important}[data-a]{color:#c01f20!important;fill:#c01f20!important}html{overflow:hidden!important}@keyframes wcb{50%{opacity:.45}}';
    doc.head.prepend(m); doc.head.append(own); f.srcdoc = '<!doctype html>' + doc.documentElement.outerHTML; return f;
  }
  const ready = f => new Promise(res => { f.addEventListener('load', res, { once: true }); });
  /** 网页没有固定大小：按 1500 宽排一次版，量出来多大就多大 */
  async function measure(doc) {
    const f = frame(doc.cloneNode(true)); Object.assign(f.style, { visibility: 'hidden', position: 'fixed', left: '0', top: '0', width: '1500px', height: '800px' });
    const done = ready(f); document.body.append(f); await done; const r = f.contentDocument.documentElement, b = f.contentDocument.body;
    let w = Math.max(r.scrollWidth, b.scrollWidth), h = Math.max(r.scrollHeight, b.scrollHeight);
    if (h <= 800) h = Math.ceil(Math.max(200, ...[...b.querySelectorAll('*')].map(e => e.getBoundingClientRect().bottom))); // 内容不满一屏：别留一截空白
    f.remove();
    return [Math.min(6000, Math.max(300, w)), Math.min(6000, Math.max(200, h))];
  }

  /** 把底图放进画布下面。place(矩阵) 跟着画布平移缩放 */
  async function mount(stage, html, w, h) {
    const doc0 = parse(html); wash(doc0); const f = frame(doc0); f.style.width = w + 'px'; f.style.height = h + 'px';
    const done = ready(f); stage.prepend(f); await done;
    const doc = f.contentDocument, kept = new Map(); // 改过文字的节点 → 原来的文字
    const get = id => WID.test(id) ? doc.querySelector(`[data-w="${CSS.escape(id)}"]`) : null;
    const box = e => { const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, w: Math.max(1, r.width), h: Math.max(1, r.height) }; };
    const NUM = /^[\s\d.,+-]*\d[\s\d.,]*$/;
    /** 数值写在哪个文字节点上：只有一段文字就写它，有几段就写唯一的数字；分不清返回 null，由画布在上面写，不能盖掉设备名称 */
    const textOf = e => { const k = doc.createTreeWalker(e, NodeFilter.SHOW_TEXT); const all = []; while (k.nextNode()) if (k.currentNode.data.trim() && k.currentNode.parentNode.localName !== 'style') all.push(k.currentNode); const nums = all.filter(x => NUM.test(kept.get(x) ?? x.data)); return all.length === 1 ? all[0] : nums.length === 1 ? nums[0] : null; };
    const paint = e => {
      if (!e.ownerSVGElement) return e.localName === 'img' || e.localName === 'svg' ? 'glow' : 'back';
      if (!/^(rect|circle|ellipse|polygon|path|line|polyline|text)$/.test(e.localName)) return 'glow';
      return doc.defaultView.getComputedStyle(e).fill === 'none' || /line$/.test(e.localName) ? 'stroke' : 'fill';
    };
    const put = (e, k, v) => { if (v == null) e.removeAttribute(k); else if (e.getAttribute(k) !== v) e.setAttribute(k, v); };
    return {
      place: m => { f.style.transform = `matrix(${m.join()})`; },
      remove: () => f.remove(),
      resize: (nw, nh) => { f.style.width = nw + 'px'; f.style.height = nh + 'px'; },
      box: id => { const e = get(id); return e && box(e); },
      /** 点到的元素；整张图那么大的不算（那是背景） */
      at: (x, y) => { const e = doc.elementFromPoint(x, y)?.closest('[data-w]'); if (!e) return null; const b = box(e); return b.w * b.h > .9 * f.clientWidth * f.clientHeight ? null : { el: e.dataset.w, ...b }; },
      /** 外面一层 */
      up: id => { let e = get(id)?.parentElement; e = e?.closest('[data-w]'); if (!e) return null; const b = box(e); return b.w * b.h > .9 * f.clientWidth * f.clientHeight ? null : { el: e.dataset.w, ...b }; },
      reset: () => { for (const [n, s] of kept) n.data = s; kept.clear(); for (const e of doc.querySelectorAll('[data-s],[data-p],[data-a]')) for (const k of ['data-s', 'data-p', 'data-a']) e.removeAttribute(k); },
      /** 显示状态；数值写进图上原来的文字里就返回 true */
      apply: (it, st) => {
        const e = get(it.el); if (!e) return false; const b = it.bind || {}, sig = b.run != null || b.fault != null;
        if (sig && !e.hasAttribute('data-p')) put(e, 'data-p', paint(e)); put(e, 'data-s', sig ? st.state : null);
        if (b.value == null) return false; put(e, 'data-a', st.alarm ? '1' : null);
        const n = textOf(e); if (!n) return false; if (!kept.has(n)) kept.set(n, n.data);
        const s = NUM.test(kept.get(n)) ? st.bare : st.text; // 图上原来只写了数字：单位多半在旁边，不重复写
        if (n.data !== s) n.data = s; return true;
      },
    };
  }
  return { load, mount, bytes, MAX, WID };
})();
