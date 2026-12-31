'use strict';
/* ===== 变量导出、导入（CSV，第一列是变量名）=====
   导入只改已有的点：变量由采集机的点表带过来，这里不新建。空格子 = 不改。
   备注填在 Comment 一列就行（哪种语言都可以），另外两种由服务器在后台翻译。 */
(() => {
  const A = APP, { h, t } = A, V = A.vars = {}, CS = ['zh', 'sr', 'en'], STEP = 200, MAX = 5000;
  const COLS = [['ItemID', p => p.item_id], ['Source', p => p.source], ['Comment', () => ''], ['Comment_zh', p => p.name_zh], ['Comment_sr', p => p.name_sr], ['Comment_en', p => p.name_en], ['Unit', p => p.unit],
    ...[['Decimals', 'decimals'], ['Low', 'lo'], ['High', 'hi'], ['LowDelay', 'lo_delay'], ['HighDelay', 'hi_delay']].map(([k, f]) => [k, p => p.kind === 'bool' ? null : p[f]]), ['Alarm', p => p.kind === 'bool' ? null : +p.alarm], ['Active', p => +p.active]];

  // ---- 导出 ----
  /** 塞语的 Excel 用分号分列、逗号作小数点 */
  V.csv = (list, sr = A.code() === 'sr') => {
    const cell = x => { if (x == null) return ''; if (typeof x === 'number') return sr ? String(x).replace('.', ',') : String(x); const s = /^[=+\-@\t\r']/.test(x) ? "'" + x : x; return /[",;\t\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
    return '\ufeff' + [COLS.map(c => c[0]), ...list.map(p => COLS.map(c => c[1](p)))].map(r => r.map(cell).join(sr ? ';' : ',')).join('\r\n') + '\r\n';
  };
  V.save = async list => { await A.transfer('wincc_points'); return A.download(`WinCC_${t('vFile')}_${A.stamp()}.csv`, new Blob([V.csv(list)], { type: 'text/csv' })); };

  // ---- 读文件 ----
  /** 有 BOM 的照 BOM；没有的先当 UTF-8，读不通再按界面语言猜（Excel 另存的 CSV），猜的要提示人核对 */
  V.decode = (buf, enc) => {
    const b = new Uint8Array(buf), bom = b[0] === 0xff && b[1] === 0xfe ? 'utf-16le' : b[0] === 0xfe && b[1] === 0xff ? 'utf-16be' : b[0] === 0xef && b[1] === 0xbb && b[2] === 0xbf ? 'utf-8' : '';
    if (bom || enc) return { text: new TextDecoder(bom || enc).decode(b), guess: '' };
    try { return { text: new TextDecoder('utf-8', { fatal: true }).decode(b), guess: '' }; } catch { const g = A.code() === 'zh' ? 'gb18030' : 'windows-1250'; return { text: new TextDecoder(g).decode(b), guess: g }; }
  };
  /** 拆成行。变量名（第一列）原样保留，空格也算名字的一部分；其他列把连续空白并成一个。引号没配对就返回 null */
  function split(text, sep) {
    const rows = []; let row = [], cell = '', quoted = false; const end = () => { row.push(cell); cell = ''; };
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (quoted) { if (c !== '"') cell += c; else if (text[i + 1] === '"') { cell += '"'; i++; } else { quoted = false; if (i + 1 < text.length && ![sep, '\r', '\n'].includes(text[i + 1])) return null; } }
      else if (c === '"' && !cell) quoted = true;
      else if (c === sep) end();
      else if (c === '\n' || c === '\r') { if (c === '\r' && text[i + 1] === '\n') i++; end(); rows.push(row); row = []; }
      else cell += c;
    }
    if (quoted) return null; if (cell || row.length) { end(); rows.push(row); }
    return rows.map(r => r.map((x, i) => { x = x.replace(/^'(?=[=+\-@\t\r'])/, ''); return i ? x.replace(/\s+/g, ' ').trim() : x; })).filter(r => r.some(x => x.trim()));
  }
  const HEAD = { source: ['source'], text: ['comment', 'comments', '注释', '备注', '注解', 'kommentar', 'komentar', 'napomena'], name_zh: ['commentzh'], name_sr: ['commentsr'], name_en: ['commenten'], unit: ['unit', '单位', 'jedinica'], decimals: ['decimals'], lo: ['low'], hi: ['high'], lo_delay: ['lowdelay'], hi_delay: ['highdelay'], alarm: ['alarm'], active: ['active'] };
  const NAMES = ['itemid', 'name', 'tag', 'tagname', 'variable', 'variablename', 'varname', '名称', '变量', '变量名', '变量名称', '位号', 'naziv'];
  const fold = s => s.toLowerCase().replace(/[\s_\-()（）]/g, '');
  /** 表头：WinCC 导出的前面可能还有几行说明，往下找 20 行，第一列要是「变量名」这类字；第一行例外，认得备注列就算。没有表头的两列表 = 变量名 + 备注 */
  function headOf(rows) {
    for (let i = 0; i < Math.min(rows.length, 20); i++) {
      const cells = rows[i].map(fold), cols = {}; for (const [k, all] of Object.entries(HEAD)) { const n = cells.findIndex((c, j) => j && all.includes(c)); if (n > 0) cols[k] = n; }
      if (cells.length > 1 && (NAMES.includes(cells[0]) || (!i && cols.text))) return { at: i, cols };
    }
    return { at: -1, cols: rows[0]?.length === 2 ? { text: 1 } : {} };
  }
  /** 三种分隔符都试，取认得的表头列最多的，再看各行列数齐不齐（备注里可能有很多分号） */
  V.parse = text => {
    const score = ({ rows, head }) => { const w = (rows[head.at] || rows[0] || []).length, part = rows.slice(0, 50); return (head.at >= 0 ? 1000 + 100 * Object.keys(head.cols).length : 0) + (w > 1 ? 1 + part.filter(r => r.length === w).length / part.length : 0); };
    const got = [',', ';', '\t'].map(sep => { const rows = split(text.replace(/^\ufeff/, ''), sep); return rows && { rows, head: headOf(rows) }; }), all = got.filter(Boolean).sort((a, b) => score(b) - score(a));
    return !all.length || (all.length < got.length && all[0].head.at < 0) ? null : all[0]; // 有一种分隔符引号没配对、别的又认不出表头，就当文件坏了
  };

  // ---- 对上测点 ----
  /** OPC 的写法比 WinCC 里的变量名多一段前缀：ns=1;s=t|NAME、SERVER::NAME */
  const strip = s => s.trim().replace(/^ns=\d+;s=(?:[a-z]\|)?/i, '').toLowerCase(), bare = s => strip(s).replace(/^.*::/, ''), server = s => /^(.*)::/.exec(strip(s))?.[1] || '';
  /** 只认普通写法的数：小数点、小数逗号都行 */
  const num = s => /^[+-]?\d+([.,]\d+)?$/.test(s) ? Number(s.replace(',', '.')) : NaN;
  const YES = ['1', 'true', 'yes', 'da', '是'], NO = ['0', 'false', 'no', 'ne', '否'], NM = CS.map(c => 'name_' + c);
  const has = p => NM.some(k => p[k]);
  /** 先全表按原名对，剩下的再去掉前缀对；两边写了不同的服务器、去掉后有重名的都不猜。几行对上同一个点，这几行都不导入 */
  function pair(rows, at, col, src) {
    const exact = new Map(), loose = new Map(), used = new Map();
    for (const p of A.points) if (!p.source_deleted) { exact.set(p.source + ':' + p.item_id, p); const k = p.source + ':' + bare(p.item_id); loose.set(k, [...(loose.get(k) || []), p]); }
    const list = rows.slice(at + 1).filter(r => r[0].trim()).map(r => { const from = (col && r[col]) || src; return { r, from, p: exact.get(from + ':' + r[0]) || exact.get(from + ':' + r[0].trim()) }; });
    for (const x of list) if (!x.p) { const hit = loose.get(x.from + ':' + bare(x.r[0])) || [], p = hit.length === 1 ? hit[0] : null, a = server(x.r[0]); if (p && !(a && server(p.item_id) && a !== server(p.item_id))) x.p = p; }
    for (const x of list) if (x.p) used.set(x.p.id, (used.get(x.p.id) || 0) + 1);
    return list.map(x => ({ ...x, dup: !!x.p && used.get(x.p.id) > 1 }));
  }
  V.match = (rows, { at, cols }, src, over) => {
    const width = (rows[at] || rows[0] || []).length, strict = ['lo', 'hi', 'decimals', 'lo_delay', 'hi_delay', 'alarm', 'active'].some(k => cols[k]);
    return pair(rows, at, cols.source, src).map(({ r, from, p, dup }) => {
      const get = k => cols[k] ? r[cols[k]] || '' : '', out = { tag: r[0], from, p, patch: {}, text: get('text') || NM.map(get).find(Boolean) || '' };
      if (!p) return { ...out, state: 'none' };
      if (dup) return { ...out, state: 'dup' };
      if (r.length > width || (strict && r.length !== width)) return { ...out, state: 'bad', bad: [t('vWidth')] }; // 多半是小数逗号没加引号，后面的列都错位了
      const ch = {}, names = {}, bad = [], text = get('text');
      // 填了 Comment 就只看它：同一份文件再导入一次，不能拿旧的三语列盖回去
      if (text) { if (!NM.some(k => p[k] === text)) names.text = text; }
      else for (const k of NM) { const v = get(k); if (v && v !== p[k]) names[k] = v; }
      if (r.some(v => v.includes('\ufffd'))) bad.push(t('vGarbled'));
      if (Object.values(names).some(v => v.length > 1024)) bad.push('Comment');
      const unit = get('unit'); if (unit && unit !== p.unit) ch.unit = unit; if (unit.length > 1024) bad.push('Unit');
      const flag = (k, label) => { const v = get(k).toLowerCase(); if (!v) return; if (!YES.includes(v) && !NO.includes(v)) { bad.push(label); return; } if (YES.includes(v) !== p[k]) ch[k] = YES.includes(v); };
      flag('active', 'Active');
      if (p.kind !== 'bool') {
        flag('alarm', 'Alarm');
        for (const [k, top] of [['decimals', 6], ['lo'], ['hi'], ['lo_delay', 3600], ['hi_delay', 3600]]) { const v = get(k); if (!v || v.replace(',', '.') === String(p[k])) continue; const n = num(v); if (!Number.isFinite(n) || String(n).includes('e') || (top && (!Number.isInteger(n) || n < 0 || n > top))) bad.push(COLNAME[k]); else if (n !== p[k]) ch[k] = n; }
        const o = { ...p, ...ch }; if ('lo' in ch || 'hi' in ch || 'alarm' in ch) { if (o.lo != null && o.hi != null && o.lo >= o.hi) bad.push('Low ≥ High'); if (o.alarm && o.lo == null && o.hi == null) bad.push('Alarm'); }
      }
      if (bad.length) return { ...out, state: 'bad', bad };
      const keep = Object.keys(names).length > 0 && has(p) && !over; if (!keep) Object.assign(ch, names);
      return { ...out, patch: ch, keep, state: Object.keys(ch).length ? 'change' : keep ? 'keep' : 'same' };
    });
  };
  const COLNAME = { text: 'Comment', name_zh: 'Comment_zh', name_sr: 'Comment_sr', name_en: 'Comment_en', unit: 'Unit', decimals: 'Decimals', lo: 'Low', hi: 'High', lo_delay: 'LowDelay', hi_delay: 'HighDelay', alarm: 'Alarm', active: 'Active' };

  // ---- 导入窗口 ----
  const ORDER = ['bad', 'dup', 'change', 'keep', 'none', 'same'], CLS = { bad: 'bad', dup: 'warn', change: 'good', keep: 'warn', none: '', same: '' };
  V.open = done => {
    let buf = null, enc = '', src = A.meta.sources.length === 1 ? A.meta.sources[0].code : '', over = false, pickCol = '', res = [], limit = STEP;
    const sel = (label, opts, val, fn) => h('select', { 'aria-label': label, title: label, onchange: e => { fn(e.target.value); draw(); } }, opts.map(([k, l]) => h('option', { value: k, selected: k === val }, l)));
    const file = h('input', { type: 'file', accept: '.csv,.txt', hidden: true, onchange: async () => { const f = file.files[0]; file.value = ''; if (!f) return; try { buf = await f.arrayBuffer(); fname.textContent = f.name; pickCol = ''; limit = STEP; draw(); } catch (e) { A.fail(e); } } });
    const fname = h('span', { class: 'muted tagcode' }), colBox = h('select', { 'aria-label': t('vCol'), title: t('vCol'), disabled: true, onchange: e => { pickCol = e.target.value; draw(); } });
    const body = h('tbody'), sum = h('span', { role: 'status' }), more = h('button', { onclick: () => { limit += STEP; draw(); } }, t('loadMore'));
    const box = h('div', {}, h('p', { class: 'muted' }, t('vIntro')), h('div', { class: 'row gap', style: 'margin-top:10px' }, file, h('button', { class: 'primary', onclick: () => file.click() }, t('vChoose')), h('button', { title: t('vScriptTip'), onclick: async () => { try { const r = await fetch('wincc-comments.ps1'); if (!r.ok) throw Error('HTTP ' + r.status); await A.download('wincc-comments.ps1', await r.blob()); } catch (e) { A.fail(e); } } }, t('vScript')), fname),
      h('div', { class: 'row gap' }, A.meta.sources.length > 1 && sel(t('vSrc'), [['', t('vSrc')], ...A.meta.sources.map(s => [s.code, `${s.code} · ${s.name}`])], src, x => { src = x; }), colBox, sel(t('vEnc'), [['', t('vEnc')], ['utf-8', 'UTF-8'], ['gb18030', '中文 GBK'], ['windows-1250', 'Srpski Windows-1250']], '', x => { enc = x; }), h('label', { class: 'check' }, h('input', { type: 'checkbox', onchange: e => { over = e.target.checked; draw(); } }), t('vOver'))),
      h('div', { class: 'scroll imTable varTable' }, h('table', {}, h('thead', {}, h('tr', {}, [t('tag'), t('vNow'), t('vNew'), t('state')].map(x => h('th', {}, x)))), body)), h('div', { class: 'imSum row' }, sum, more));
    const d = A.dialog(t('vImport'), box, [[t('cancel'), '', null], [t('vGo'), 'primary', async () => {
      const items = res.filter(r => r.state === 'change').map(r => ({ id: r.p.id, ...r.patch, ...(['text', ...NM].some(k => k in r.patch) ? { base: NM.map(k => r.p[k]) } : {}) })); if (!items.length) return false;
      if (items.length > MAX) { A.toast(t('vMax')); return false; }
      // 核对期间有人改过备注（或者译文刚到）：服务器整批不收，重新读点表，请人再看一遍
      let r; try { r = await A.call('/points/import', { method: 'POST', slow: true, body: { items } }); } catch (e) { if (e.status !== 409) throw e; await A.loadPoints(); draw(); A.toast(t('vStale'), 6000); return false; }
      await A.loadPoints(); done(); A.toast(t('vDone', { x: r.updated }), 6000);
    }]]); d.classList.add('wide');
    const go = d.querySelector('.foot .primary');
    function draw() {
      const { text, guess } = buf ? V.decode(buf, enc) : { text: '', guess: '' }, got = V.parse(text), rows = got?.rows || [], head = got?.head || { at: -1, cols: {} }, width = rows.length ? Math.max(...rows.slice(0, 50).map(r => r.length)) : 0;
      if (pickCol) head.cols.text = +pickCol;
      colBox.disabled = !buf; colBox.replaceChildren(h('option', { value: '' }, t('vCol')), ...Array.from({ length: Math.max(0, width - 1) }, (_, i) => h('option', { value: String(i + 1), selected: head.cols.text === i + 1 }, `${i + 2} · ${(head.at >= 0 ? rows[head.at] : rows[0])[i + 1] || '—'}`)));
      const need = rows.length > 0 && !src && !head.cols.source, noCol = rows.length > 0 && !Object.keys(head.cols).some(k => k !== 'source');
      res = need || noCol ? [] : V.match(rows, head, src, over).sort((a, b) => ORDER.indexOf(a.state) - ORDER.indexOf(b.state));
      const n = Object.fromEntries(ORDER.map(k => [k, 0])); for (const r of res) n[r.state]++;
      const cur = p => p && has(p) ? A.name(p) : '—', show = x => x == null || x === '' ? '—' : typeof x === 'boolean' ? +x : x;
      const diff = r => Object.keys(r.patch).map(k => h('div', {}, k === 'text' ? [r.patch.text, has(r.p) && h('small', { class: 'muted' }, t('vWas', { x: [...new Set(NM.map(n => r.p[n]).filter(Boolean))].join(' / ') }))] : `${COLNAME[k]}: ${show(r.p[k])} → ${show(r.patch[k])}`)); // 只列真的会改的
      body.replaceChildren(...res.slice(0, limit).map(r => h('tr', { class: ['change', 'bad', 'dup'].includes(r.state) ? '' : 'off' }, h('td', { class: 'tagcode' }, `${r.from}:${r.tag}`), h('td', {}, cur(r.p)), h('td', {}, r.state === 'change' ? diff(r) : r.text || '—', r.state === 'change' && r.keep && h('small', { class: 'muted' }, t('v_keep'))), h('td', {}, h('span', { class: 'pill ' + CLS[r.state] }, t('v_' + r.state)), r.bad && h('small', {}, r.bad.join(', '))))));
      if (!res.length) body.append(h('tr', {}, h('td', { colSpan: 4, class: 'muted' }, t(need ? 'vNeedSrc' : noCol ? 'vNeedCol' : buf && !got ? 'vQuote' : buf ? 'vEmpty' : 'vNoFile'))));
      more.hidden = res.length <= limit;
      sum.textContent = res.length ? (guess ? t('vGuess', { x: guess === 'gb18030' ? 'GBK' : 'Windows-1250' }) + ' ' : '') + t('vSum', { a: n.change, b: n.keep, c: n.none, d: n.bad + n.dup, e: n.same }) + (res.length > limit ? ' ' + t('vMore', { x: limit }) : '') : '';
      go.textContent = n.change ? t('vGoN', { x: n.change }) : t('vGo'); go.disabled = !n.change;
    }
    draw();
  };
})();
