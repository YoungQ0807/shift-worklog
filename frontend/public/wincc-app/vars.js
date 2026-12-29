'use strict';
/* ===== 变量导出、导入（CSV，第一列是变量名）=====
   导入只改已有的点：变量由采集机的点表带过来，这里不新建。空格子 = 不改。
   备注填在 Comment 一列就行（哪种语言都可以），另外两种由服务器在后台翻译。 */
(() => {
  const A = APP, { h, t } = A, V = A.vars = {}, CS = ['zh', 'sr', 'en'], SHOW = 200, MAX = 5000;
  const COLS = [['ItemID', p => p.item_id], ['Source', p => p.source], ['Comment', () => ''], ['Comment_zh', p => p.name_zh], ['Comment_sr', p => p.name_sr], ['Comment_en', p => p.name_en], ['Unit', p => p.unit],
    ...[['Decimals', 'decimals'], ['Low', 'lo'], ['High', 'hi'], ['LowDelay', 'lo_delay'], ['HighDelay', 'hi_delay']].map(([k, f]) => [k, p => p.kind === 'bool' ? null : p[f]]), ['Alarm', p => p.kind === 'bool' ? null : +p.alarm], ['Active', p => +p.active]];

  // ---- 导出 ----
  /** 塞语的 Excel 用分号分列、逗号作小数点 */
  V.csv = (list, sr = A.code() === 'sr') => {
    const cell = x => { if (x == null) return ''; if (typeof x === 'number') return sr ? String(x).replace('.', ',') : String(x); const s = /^[=+\-@\t\r']/.test(x) ? "'" + x : x; return /[",;\t\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
    return '\ufeff' + [COLS.map(c => c[0]), ...list.map(p => COLS.map(c => c[1](p)))].map(r => r.map(cell).join(sr ? ';' : ',')).join('\r\n') + '\r\n';
  };
  V.save = list => A.download(`WinCC_${t('vFile')}_${A.stamp()}.csv`, new Blob([V.csv(list)], { type: 'text/csv' }));

  // ---- 读文件 ----
  /** 有 BOM 的照 BOM；没有的先当 UTF-8，读不通再当 GBK（中文 Excel 另存的）。认错了可以自己选 */
  V.decode = (buf, enc) => {
    const b = new Uint8Array(buf), bom = b[0] === 0xff && b[1] === 0xfe ? 'utf-16le' : b[0] === 0xfe && b[1] === 0xff ? 'utf-16be' : b[0] === 0xef && b[1] === 0xbb && b[2] === 0xbf ? 'utf-8' : '';
    if (bom || enc) return new TextDecoder(bom || enc).decode(b);
    try { return new TextDecoder('utf-8', { fatal: true }).decode(b); } catch { return new TextDecoder('gb18030').decode(b); }
  };
  V.parse = text => {
    const first = text.slice(0, 20000).split(/\r?\n/).slice(0, 20).join('\n').replace(/"[^"]*"/g, ''), sep = ['\t', ';', ','].map(c => [c, first.split(c).length]).sort((a, b) => b[1] - a[1])[0][0];
    const rows = []; let row = [], cell = '', quoted = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (quoted) { if (c !== '"') cell += c; else if (text[i + 1] === '"') { cell += '"'; i++; } else quoted = false; }
      else if (c === '"' && !cell) quoted = true;
      else if (c === sep) { row.push(cell); cell = ''; }
      else if (c === '\n' || c === '\r') { if (c === '\r' && text[i + 1] === '\n') i++; row.push(cell); rows.push(row); row = []; cell = ''; }
      else cell += c;
    }
    if (cell || row.length) { row.push(cell); rows.push(row); }
    return rows.map(r => r.map(x => x.replace(/^'(?=[=+\-@\t\r'])/, '').replace(/\s+/g, ' ').trim())).filter(r => r.some(Boolean));
  };
  const HEAD = { source: ['source'], text: ['comment', 'comments', '注释', '备注', '注解', 'kommentar', 'komentar', 'napomena'], name_zh: ['commentzh'], name_sr: ['commentsr'], name_en: ['commenten'], unit: ['unit', '单位', 'jedinica'], decimals: ['decimals'], lo: ['low'], hi: ['high'], lo_delay: ['lowdelay'], hi_delay: ['highdelay'], alarm: ['alarm'], active: ['active'] };
  const NAMES = ['itemid', 'name', 'tag', 'tagname', 'variable', 'variablename', 'varname', '名称', '变量', '变量名', '变量名称', '位号', 'naziv'];
  const fold = s => s.toLowerCase().replace(/[\s_\-()（）]/g, '');
  /** 表头：WinCC 导出的前面可能还有几行说明，往下找 20 行。没有表头的两列表 = 变量名 + 备注 */
  V.head = rows => {
    for (let i = 0; i < Math.min(rows.length, 20); i++) {
      const cells = rows[i].map(fold), cols = {}; for (const [k, all] of Object.entries(HEAD)) { const n = cells.findIndex((c, j) => j && all.includes(c)); if (n > 0) cols[k] = n; }
      if (NAMES.includes(cells[0]) || cols.text) return { at: i, cols };
    }
    return { at: -1, cols: rows[0]?.length === 2 ? { text: 1 } : {} };
  };

  // ---- 对上测点 ----
  /** OPC 的写法比 WinCC 里的变量名多一段前缀：ns=1;s=t|NAME、SERVER::NAME */
  const bare = s => s.replace(/^ns=\d+;s=(?:[a-z]\|)?/i, '').replace(/^.*::/, '').toLowerCase();
  const num = s => { const n = Number(s.replace(/\s/g, '').replace(/^([^,.]*),([^,.]*)$/, '$1.$2')); return s && Number.isFinite(n) ? n : NaN; };
  const YES = ['1', 'true', 'yes', 'da', '是'], NO = ['0', 'false', 'no', 'ne', '否'];
  const has = p => CS.some(c => p['name_' + c]);
  V.match = (rows, { at, cols }, src, over) => {
    const exact = new Map(), loose = new Map(), seen = new Set();
    for (const p of A.points) if (!p.source_deleted) { exact.set(p.source + ':' + p.item_id, p); const k = p.source + ':' + bare(p.item_id); loose.set(k, loose.has(k) ? null : p); } // 去掉前缀后重名的不猜
    return rows.slice(at + 1).filter(r => r[0]).map(r => {
      const get = k => cols[k] ? r[cols[k]] || '' : '', from = get('source') || src, p = exact.get(from + ':' + r[0]) || loose.get(from + ':' + bare(r[0])), out = { tag: r[0], from, p, patch: {}, text: get('text') || CS.map(c => get('name_' + c)).find(Boolean) || '' };
      if (!p) return { ...out, state: 'none' };
      if (seen.has(p.id)) return { ...out, state: 'dup' }; seen.add(p.id);
      const ch = {}, names = {}, bad = [], text = get('text');
      if (text && !CS.some(c => p['name_' + c] === text)) names.text = text;
      else for (const c of CS) { const k = 'name_' + c, v = get(k); if (v && v !== p[k]) names[k] = v; }
      if (Object.values(names).some(v => v.length > 1024)) bad.push('Comment');
      const unit = get('unit'); if (unit && unit !== p.unit) ch.unit = unit; if (unit.length > 1024) bad.push('Unit');
      const flag = (k, label) => { const v = get(k).toLowerCase(); if (!v) return; if (!YES.includes(v) && !NO.includes(v)) { bad.push(label); return; } if (YES.includes(v) !== p[k]) ch[k] = YES.includes(v); };
      flag('active', 'Active');
      if (p.kind !== 'bool') {
        flag('alarm', 'Alarm');
        for (const [k, label, top] of [['decimals', 'Decimals', 6], ['lo', 'Low'], ['hi', 'High'], ['lo_delay', 'LowDelay', 3600], ['hi_delay', 'HighDelay', 3600]]) { const v = get(k); if (!v) continue; const n = num(v); if (Number.isNaN(n) || (top && (!Number.isInteger(n) || n < 0 || n > top))) bad.push(label); else if (n !== p[k]) ch[k] = n; }
        const o = { ...p, ...ch }; if ('lo' in ch || 'hi' in ch || 'alarm' in ch) { if (o.lo != null && o.hi != null && o.lo >= o.hi) bad.push('Low ≥ High'); if (o.alarm && o.lo == null && o.hi == null) bad.push('Alarm'); }
      }
      if (bad.length) return { ...out, state: 'bad', bad };
      const keep = Object.keys(names).length > 0 && has(p) && !over; if (!keep) Object.assign(ch, names);
      return { ...out, patch: ch, state: Object.keys(ch).length ? 'change' : keep ? 'keep' : 'same' };
    });
  };

  // ---- 导入窗口 ----
  const ORDER = ['bad', 'dup', 'change', 'keep', 'none', 'same'], CLS = { bad: 'bad', dup: 'warn', change: 'good', keep: 'warn', none: '', same: '' };
  V.open = done => {
    let buf = null, enc = '', src = A.meta.sources.length === 1 ? A.meta.sources[0].code : '', over = false, pickCol = '', res = [];
    const sel = (label, opts, val, fn) => h('select', { 'aria-label': label, title: label, onchange: e => { fn(e.target.value); draw(); } }, opts.map(([k, l]) => h('option', { value: k, selected: k === val }, l)));
    const file = h('input', { type: 'file', accept: '.csv,.txt', hidden: true, onchange: async () => { const f = file.files[0]; file.value = ''; if (!f) return; try { buf = await f.arrayBuffer(); fname.textContent = f.name; pickCol = ''; draw(); } catch (e) { A.fail(e); } } });
    const fname = h('span', { class: 'muted tagcode' }), colBox = h('select', { 'aria-label': t('vCol'), title: t('vCol'), disabled: true, onchange: e => { pickCol = e.target.value; draw(); } });
    const body = h('tbody'), sum = h('p', { class: 'imSum', role: 'status' });
    const box = h('div', {}, h('p', { class: 'muted' }, t('vIntro')), h('div', { class: 'row gap', style: 'margin-top:10px' }, file, h('button', { class: 'primary', onclick: () => file.click() }, t('vChoose')), h('button', { title: t('vScriptTip'), onclick: async () => { try { const r = await fetch('wincc-comments.ps1'); if (!r.ok) throw Error('HTTP ' + r.status); A.download('wincc-comments.ps1', await r.blob()); } catch (e) { A.fail(e); } } }, t('vScript')), fname),
      h('div', { class: 'row gap' }, A.meta.sources.length > 1 && sel(t('vSrc'), [['', t('vSrc')], ...A.meta.sources.map(s => [s.code, `${s.code} · ${s.name}`])], src, x => { src = x; }), colBox, sel(t('vEnc'), [['', t('vEnc')], ['utf-8', 'UTF-8'], ['gb18030', '中文 GBK'], ['windows-1250', 'Srpski Windows-1250']], '', x => { enc = x; }), h('label', { class: 'check' }, h('input', { type: 'checkbox', onchange: e => { over = e.target.checked; draw(); } }), t('vOver'))),
      h('div', { class: 'scroll imTable varTable' }, h('table', {}, h('thead', {}, h('tr', {}, [t('tag'), t('vNow'), t('vNew'), t('state')].map(x => h('th', {}, x)))), body)), sum);
    const d = A.dialog(t('vImport'), box, [[t('cancel'), '', null], [t('vGo'), 'primary', async () => {
      const items = res.filter(r => r.state === 'change').map(r => ({ id: r.p.id, ...r.patch })); if (!items.length) return false;
      if (items.length > MAX) { A.toast(t('vMax')); return false; }
      const r = await A.call('/points/import', { method: 'POST', slow: true, body: { items } }); await A.loadPoints(); done(); A.toast(t('vDone', { x: r.updated }), 6000);
    }]]); d.classList.add('wide');
    const go = d.querySelector('.foot .primary');
    function draw() {
      const rows = buf ? V.parse(V.decode(buf, enc)) : [], head = V.head(rows), width = rows.length ? Math.max(...rows.slice(0, 50).map(r => r.length)) : 0;
      if (pickCol) head.cols.text = +pickCol;
      colBox.disabled = !buf; colBox.replaceChildren(h('option', { value: '' }, t('vCol')), ...Array.from({ length: Math.max(0, width - 1) }, (_, i) => h('option', { value: String(i + 1), selected: head.cols.text === i + 1 }, `${i + 2} · ${(head.at >= 0 ? rows[head.at] : rows[0])[i + 1] || '—'}`)));
      const need = rows.length > 0 && !src && !head.cols.source, noCol = rows.length > 0 && !Object.keys(head.cols).some(k => k !== 'source');
      res = need || noCol ? [] : V.match(rows, head, src, over).sort((a, b) => ORDER.indexOf(a.state) - ORDER.indexOf(b.state));
      const n = Object.fromEntries(ORDER.map(k => [k, 0])); for (const r of res) n[r.state]++;
      const cur = p => p && has(p) ? A.name(p) : '—', more = r => Object.keys(r.patch).filter(k => k !== 'text' && !k.startsWith('name_')).map(k => `${COLNAME[k]}: ${r.p[k] === null || r.p[k] === '' ? '—' : +r.p[k] === r.p[k] || typeof r.p[k] === 'string' ? r.p[k] : +r.p[k]} → ${typeof r.patch[k] === 'boolean' ? +r.patch[k] : r.patch[k]}`).join('；');
      body.replaceChildren(...res.slice(0, SHOW).map(r => h('tr', { class: ['change', 'bad'].includes(r.state) ? '' : 'off' }, h('td', { class: 'tagcode' }, `${r.from}:${r.tag}`), h('td', {}, cur(r.p)), h('td', {}, r.text || '—', r.state === 'change' && more(r) && h('small', { class: 'muted' }, more(r))), h('td', {}, h('span', { class: 'pill ' + CLS[r.state] }, t('v_' + r.state)), r.bad && h('small', {}, r.bad.join(', '))))));
      if (!res.length) body.append(h('tr', {}, h('td', { colSpan: 4, class: 'muted' }, t(need ? 'vNeedSrc' : noCol ? 'vNeedCol' : buf ? 'vEmpty' : 'vNoFile'))));
      sum.textContent = res.length ? t('vSum', { a: n.change, b: n.keep, c: n.none, d: n.bad + n.dup, e: n.same }) + (res.length > SHOW ? ' ' + t('vMore', { x: SHOW }) : '') : '';
      go.textContent = n.change ? t('vGoN', { x: n.change }) : t('vGo'); go.disabled = !n.change;
    }
    draw();
  };
  const COLNAME = { unit: 'Unit', decimals: 'Decimals', lo: 'Low', hi: 'High', lo_delay: 'LowDelay', hi_delay: 'HighDelay', alarm: 'Alarm', active: 'Active' };
})();
