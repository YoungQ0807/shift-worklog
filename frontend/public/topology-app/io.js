'use strict';
/* ===== xlsx export (fills the original template) and import ===== */
function b64ToBytes(b64) { const bin = atob(b64); const u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return u; }
function bytesToB64(buf) { const u = new Uint8Array(buf); let s = ''; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); }
async function getTemplate() {
  if (!S.templateB64 && HOST) S.templateB64 = await HOST.template();
  if (!S.templateB64) { const emb = document.getElementById('embedded-template'); if (emb) S.templateB64 = emb.textContent.trim(); }
  if (!S.templateB64) { const r = await fetch('template.txt', { cache: 'no-cache' }); if (!r.ok) throw new Error('template.txt'); S.templateB64 = (await r.text()).trim(); }
  return S.templateB64;
}
const xmlEsc = s => String(s).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const decodeEnt = s => s.replace(/&#(\d+);/g, (m, n) => (+n > 127 ? String.fromCodePoint(+n) : m)).replace(/&#x([0-9a-f]+);/gi, (m, n) => (parseInt(n, 16) > 127 ? String.fromCodePoint(parseInt(n, 16)) : m));
const unXml = s => s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&#(\d+);/g, (m, n) => String.fromCodePoint(+n)).replace(/&amp;/g, '&');
const colLetter = i => { let s = ''; i++; while (i) { const m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = Math.floor((i - 1) / 26); } return s; };
const colIndex = L => [...L].reduce((n, c) => n * 26 + c.charCodeAt(0) - 64, 0) - 1;

function splitSheet(xml) {
  let i = xml.indexOf('<sheetData'); const selfClose = xml.slice(i).match(/^<sheetData\s*\/>/);
  if (selfClose) return { head: xml.slice(0, i), rows: [], tail: xml.slice(i + selfClose[0].length) };
  const j = xml.indexOf('</sheetData>');
  const open = xml.indexOf('>', i) + 1;
  const body = xml.slice(open, j);
  const rowsX = body.match(/<row\b[^>]*?(?:\/>|>[\s\S]*?<\/row>)/g) || [];
  return { head: xml.slice(0, i), rows: rowsX, tail: xml.slice(j + '</sheetData>'.length) };
}
const rowNum = rx => +(rx.match(/<row\b[^>]*\br="(\d+)"/) || [0, 0])[1];
function rowCells(rx) {
  const out = {};
  const re = /<c\b([^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g; let m;
  while ((m = re.exec(rx))) {
    const attrs = m[1]; const ref = (attrs.match(/\br="([A-Z]+)\d+"/) || [])[1]; if (!ref) continue;
    out[ref] = { s: (attrs.match(/\bs="(\d+)"/) || [])[1], t: (attrs.match(/\bt="(\w+)"/) || [])[1], inner: m[2] || '' };
  }
  return out;
}
function cellText(c, shared) {
  if (!c) return '';
  if (c.t === 'inlineStr') return unXml((c.inner.match(/<t[^>]*>([\s\S]*?)<\/t>/g) || []).map(t => t.replace(/<[^>]+>/g, '')).join(''));
  const v = (c.inner.match(/<v>([\s\S]*?)<\/v>/) || [])[1];
  if (c.t === 's' && v !== undefined) return shared[+v] || '';
  return v !== undefined ? unXml(v) : '';
}
function sharedStrings(xml) {
  if (!xml) return [];
  return (xml.match(/<si>[\s\S]*?<\/si>/g) || []).map(si => unXml((si.match(/<t[^>]*>([\s\S]*?)<\/t>/g) || []).map(t => t.replace(/<[^>]+>/g, '')).join('')));
}
function cellXml(ref, s, v) {
  const sa = s !== undefined ? ` s="${s}"` : '';
  if (v === '' || v === null || v === undefined) return `<c r="${ref}"${sa}/>`;
  if (typeof v === 'number' && isFinite(v)) return `<c r="${ref}"${sa}><v>${v}</v></c>`;
  return `<c r="${ref}"${sa} t="inlineStr"><is><t xml:space="preserve">${xmlEsc(v)}</t></is></c>`;
}
function fCellXml(ref, s, f, res) {
  const sa = s !== undefined ? ` s="${s}"` : '';
  if (typeof res === 'number') return `<c r="${ref}"${sa}><f>${xmlEsc(f)}</f><v>${res}</v></c>`;
  return `<c r="${ref}"${sa} t="str"><f>${xmlEsc(f)}</f><v>${xmlEsc(res ?? '')}</v></c>`;
}
// shift relative row-2 references to row r, and rewrite range ends for the two data sheets
function rewriteFormula(f, r, caps) {
  let out = f.replace(/(^|[^$A-Za-z0-9_一-鿿])([A-Z]{1,3})2(?![0-9])/g, (m, p, c) => p + c + r);
  return rewriteRanges(out, caps, null, 0);
}
function rewriteRanges(s, caps, ownName, ownCap, oldOwnCap) {
  s = s.replace(/((?:'?设备清单'?)!\$?[A-Z]{1,3}\$?2:\$?[A-Z]{1,3}\$?)(\d+)/g, (m, a) => a + caps.devices)
       .replace(/((?:'?连接表'?)!\$?[A-Z]{1,3}\$?2:\$?[A-Z]{1,3}\$?)(\d+)/g, (m, a) => a + caps.links);
  if (ownName) {
    // unqualified ranges on the sheet itself (not preceded by "!")
    s = s.replace(/(^|[^!A-Za-z0-9$])(\$?[A-Z]{1,3}\$?2:\$?[A-Z]{1,3}\$?)(\d+)(?![0-9])/g, (m, p, a, n) => (+n === oldOwnCap ? p + a + ownCap : m));
  }
  return s;
}
const SHEET_NAMES = { devices: '设备清单', links: '连接表', checks: '待核对清单', routes: '光缆去向' };
const IP_SHEET = 'IP 地址表'; // not in the original template: written like the device templates, as a sheet of its own
const COMPUTED = { devices: '连接数', links: '检查', ips: '检查' };


/* English workbook: same template, values / headers / list sheet / formula texts in English, sheets renamed,
   plus a hidden “_zh” sheet (English → 中文) so that “导入 xlsx” can turn it back into the Chinese register. */
const SHEET_NAMES_BY_LANG = { sr: SHEET_SR };
const SHEET_EN = { 'IP 地址表': 'IP addresses', '设备清单': 'Devices', '连接表': 'Connections', '待核对清单': 'Field checks', '光缆去向': 'Fibre routes', '下拉选项': 'Lists', '绘图要求': 'Drawing requirements', '设备模板': 'Device templates', '区域前缀': 'Area prefixes' };
SHEET_NAMES_BY_LANG.en = SHEET_EN;
const sheetTx = () => LANG === 'sr' ? SHEET_SR : SHEET_EN;
const optKeyEn = k => uiDict()[k] || k;
function trLiteral(s) { const d = dataEn(s, 'term'); return d !== s ? d : (uiDict()[s] || s); }
function trFormula(f, pair) {
  return f.replace(/"((?:[^"]|"")*)"/g, (m, q) => {
    const v = q.replace(/""/g, '"'); if (!HAS_CJK.test(v)) return m;
    const e = trLiteral(v); if (!e || e === v) return m;
    pair(e, v); return '"' + e.replace(/"/g, '""') + '"';
  });
}
function trXmlFormulas(x, pair) {
  return x.replace(/<(formula1|formula2|formula|f)(\b[^>]*)>([\s\S]*?)<\/\1>/g, (m, tag, at, f) => `<${tag}${at}>${xmlEsc(trFormula(unXml(f), pair))}</${tag}>`)
    .replace(/\berror="([^"]*)"/g, (m, e) => { const z = unXml(e); return HAS_CJK.test(z) ? `error="${xmlEsc(trUI(z))}"` : m; });
}
// rewrite the text cells of a header row through fn (keeps the cell styles)
function relabelRow(rx, shared, fn) {
  const open = (rx.match(/^<row\b[^>]*?>/) || [''])[0]; if (!open || open.endsWith('/>')) return rx;
  const rn = rowNum(rx), cells = rowCells(rx);
  return open + Object.keys(cells).sort((a, b) => colIndex(a) - colIndex(b)).map(L => { const t = cellText(cells[L], shared); return cellXml(L + rn, cells[L].s, HAS_CJK.test(t) ? fn(t) : t); }).join('') + '</row>';
}
// add list validations for drop-down columns that the template has none for (the lists added on the 词库 page)
function addListValidations(k, P, tail, cap, optLetter) {
  const byKey = {}; for (const L in optLetter) byKey[optLetter[L]] = L;
  const add = [];
  for (const h of P.headers) {
    const key = spec(k, h.name).sel; if (!key || !byKey[key]) continue;
    if (new RegExp(`<dataValidation\\b[^>]*\\bsqref="[^"]*\\b${h.L}2:`).test(tail)) continue;
    const OL = byKey[key], n = (S.state.options[key] || []).length; if (!n) continue;
    add.push(`<dataValidation type="list" errorStyle="warning" allowBlank="1" showInputMessage="0" showErrorMessage="1" error="不在下拉列表中，确认要手填吗？" sqref="${h.L}2:${h.L}${cap}"><formula1>下拉选项!$${OL}$2:$${OL}$${n + 1}</formula1></dataValidation>`);
  }
  if (!add.length) return tail;
  if (/<dataValidations\b/.test(tail)) return tail.replace(/<dataValidations\b([^>]*?)count="(\d+)"/, (m, a, c) => `<dataValidations${a}count="${+c + add.length}"`).replace('</dataValidations>', add.join('') + '</dataValidations>');
  const blk = `<dataValidations count="${add.length}">${add.join('')}</dataValidations>`;
  const at = tail.search(/<(hyperlinks|printOptions|pageMargins|pageSetup|headerFooter|rowBreaks|colBreaks|drawing|legacyDrawing|tableParts|extLst)\b/);
  return at < 0 ? tail.replace('</worksheet>', blk + '</worksheet>') : tail.slice(0, at) + blk + tail.slice(at);
}
async function englishWorkbook(zip, wb, relXml, sheetPath, ZH) {
  const SX = sheetTx();
  const re = new RegExp(`'?(${Object.keys(SX).join('|')})'?!`, 'g');
  const ren = s => s.replace(re, (m, n) => `'${SX[n]}'!`);
  for (const name of Object.keys(SX)) { const p = sheetPath[name]; if (p && zip.file(p)) zip.file(p, ren(decodeEnt(await zip.file(p).async('string')))); }
  wb = ren(decodeEnt(wb)).replace(/(<sheet\b[^>]*\bname=")([^"]+)(")/g, (m, a, n, b) => SX[unXml(n)] ? a + xmlEsc(SX[unXml(n)]) + b : m);
  for (const [zh, en] of Object.entries(SX)) ZH.set(en, zh);
  if (/\bname="_zh"/.test(wb)) return wb;
  const zr = [['English', '中文'], ...ZH.entries()];
  zip.file('xl/worksheets/sheet_zh.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
    + zr.map((r, i) => `<row r="${i + 1}">${cellXml('A' + (i + 1), undefined, String(r[0]))}${cellXml('B' + (i + 1), undefined, String(r[1]))}</row>`).join('') + '</sheetData></worksheet>');
  const maxId = Math.max(0, ...[...wb.matchAll(/<sheet\b[^>]*\bsheetId="(\d+)"/g)].map(m => +m[1]));
  wb = wb.replace('</sheets>', `<sheet xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" name="_zh" sheetId="${maxId + 1}" state="hidden" r:id="rIdZh"/></sheets>`);
  zip.file('xl/_rels/workbook.xml.rels', relXml.replace('</Relationships>', '<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="/xl/worksheets/sheet_zh.xml" Id="rIdZh"/></Relationships>'));
  const ct = await zip.file('[Content_Types].xml').async('string');
  zip.file('[Content_Types].xml', ct.replace('</Types>', '<Override PartName="/xl/worksheets/sheet_zh.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'));
  return wb;
}
// English → 中文 for importing an English workbook: the hidden _zh sheet first, then what this page would export
function importBackMap(wb) {
  const m = new Map();
  for (const [key, en] of dataTr().res) m.set(en, key.slice(key.indexOf('\u0001') + 1));
  for (const k of SHEET_KEYS) for (const c of new Set([...Object.keys(COLSPEC[k]), ...cols(k)])) for (const D of [UI_EN, UI_SR]) if (D[c]) m.set(D[c], c);
  for (const k of Object.keys(S.state.options || {})) for (const D of [UI_EN, UI_SR]) if (D[k]) m.set(D[k], k);
  const zs = wb.Sheets['_zh'];
  if (zs) for (const r of XLSX.utils.sheet_to_json(zs, { header: 1, defval: '' }).slice(1)) if (str(r[0])) m.set(str(r[0]), str(r[1]));
  return m;
}

async function writeDeviceWorkbookTables(zip, wb, rel, paths, EN, pair) {
  const entries = existingAreas().map(a => ({ '区域': a, '区域前缀': prefixOf(a) }));
  const tables = [
    ['设备模板', 'device_templates', TEMPLATE_COLS, S.state.templates, [32, 42, 23, 44, 14]],
    ['区域前缀', 'area_prefixes', PREFIX_COLS, entries, [44, 30]],
    [IP_SHEET, 'ip_addresses', cols('ips').filter(c => c !== '检查'), rows('ips'), cols('ips').filter(c => c !== '检查').map(c => Math.round((spec('ips', c).w || 120) / 7))],
  ];
  const ctPath = '[Content_Types].xml';
  let ct = await zip.file(ctPath).async('string');
  let id = Math.max(0, ...[...wb.matchAll(/<sheet\b[^>]*\bsheetId="(\d+)"/g)].map(m => +m[1]));
  for (const [name, key, headers, records, widths] of tables) {
    let path = paths[name];
    if (!path) {
      let suffix = '', n = 1;
      while (zip.file(`xl/worksheets/${key}${suffix}.xml`) || rel.includes(`Id="rId_${key}${suffix}"`)) suffix = '_' + n++;
      path = `xl/worksheets/${key}${suffix}.xml`;
      const rid = `rId_${key}${suffix}`;
      wb = wb.replace('</sheets>', `<sheet name="${xmlEsc(name)}" sheetId="${++id}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="${rid}"/></sheets>`);
      rel = rel.replace('</Relationships>', `<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="/${path}" Id="${rid}"/></Relationships>`);
      ct = ct.replace('</Types>', `<Override PartName="/${path}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>`);
      paths[name] = path;
    }
    const table = [headers.map(h => EN ? pair(uiDict()[h] || h, h) : h)];
    for (const r of records) table.push(headers.map(h => {
      const v = str(r[h]);
      if (!EN || !v) return v;
      if (name === IP_SHEET) { const m = i18nMode('ips', h); return m ? pair(dataEn(v, m), v) : v; }
      if (h === '类型') return pair(dataEn(v, 'term'), v);
      if (h === '区域') return pair(disp('devices', h, v), v);
      return v;
    }));
    const range = `A1:${colLetter(widths.length - 1)}${table.length}`;
    const columns = widths.map((w, i) => `<col min="${i + 1}" max="${i + 1}" width="${w}" customWidth="1"/>`).join('');
    const cells = table.map((r, i) => {
      const values = r.map((v, j) => cellXml(colLetter(j) + (i + 1), undefined, v)).join('');
      return `<row r="${i + 1}">${values}</row>`;
    }).join('');
    zip.file(path, `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><dimension ref="${range}"/><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>${columns}</cols><sheetData>${cells}</sheetData><autoFilter ref="${range}"/></worksheet>`);
  }
  zip.file(ctPath, ct);
  zip.file('xl/_rels/workbook.xml.rels', rel);
  return [wb, rel];
}
function importDeviceWorkbookTables(next, sheetOf, un) {
  const read = (name, fields, optional) => {
    const sheet = sheetOf(name);
    if (!sheet) return null;
    const data = XLSX.utils.sheet_to_json(sheet, { header: 1, defval: '', raw: false });
    const cols = (data[0] || []).map(h => str(h).trim());
    const indices = fields.map(f => cols.findIndex(c => c === f || c === UI_EN[f] || c === UI_SR[f]));
    if (fields.some((f, i) => indices[i] < 0 && f !== optional)) throw new Error(`${T(name)} · ${T('工作表缺少必填列')}`);
    return data.slice(1).flatMap((r, i) => {
      const vals = indices.map(j => str(r[j]).trim());
      return vals.some(Boolean) ? [{ line: i + 2, data: recordOf(fields, vals) }] : [];
    });
  };
  const bad = (sheet, line, issue) => { throw new Error(`${T(sheet)} · ${T('行')} ${line} · ${T(issue)}`); };
  const templates = read('设备模板', TEMPLATE_COLS, '英文名称');
  if (templates) {
    const seen = new Set();
    next.templates = templates.map(({ line, data }) => {
      data['类型'] = un(data['类型']);
      const name = lc(data['名称']);
      const err = templateError(data, next.options['设备类型'] || []) || (seen.has(name) ? '设备模板名称重复' : '');
      if (err) bad('设备模板', line, err);
      seen.add(name);
      return data;
    });
  }
  const prefixes = read('区域前缀', PREFIX_COLS);
  if (prefixes) {
    const known = new Set([...(next.options['区域'] || []), ...next.sheets.devices.rows.map(d => d['区域'])]);
    const entries = new Map();
    for (const { line, data } of prefixes) {
      const a = un(data['区域']), p = data['区域前缀'];
      if (!known.has(a) || !a) bad('区域前缀', line, '请选择区域');
      if (entries.has(a)) bad('区域前缀', line, '同一区域只能有一条前缀记录');
      if (p.includes('/')) bad('区域前缀', line, '区域前缀不能包含斜杠');
      entries.set(a, p);
    }
    next.areaPrefix = Object.fromEntries([...entries].filter(([, p]) => p));
  }
}

async function buildXlsx() {
  const EN = LANG !== 'zh', ZH = new Map(); // EN = a foreign-language workbook (English or Serbian)
  const pair = (en, zh) => { if (EN && typeof en === 'string' && en !== str(zh)) ZH.set(en, str(zh)); return en; };
  await loadScript('lib/jszip.min.js');
  const zip = await JSZip.loadAsync(b64ToBytes(await getTemplate()));
  const wbXml = await zip.file('xl/workbook.xml').async('string');
  const relXml = await zip.file('xl/_rels/workbook.xml.rels').async('string');
  const rels = {}; (relXml.match(/<Relationship\b[^>]*>/g) || []).forEach(t => { const id = (t.match(/\bId="([^"]+)"/) || [])[1]; const tg = (t.match(/\bTarget="([^"]+)"/) || [])[1]; if (id && tg) rels[id] = tg.startsWith('/') ? tg.slice(1) : 'xl/' + tg.replace(/^\.\//, ''); });
  const sheetPath = {}; (wbXml.match(/<sheet\b[^>]*>/g) || []).forEach(t => { const n = unXml(decodeEnt((t.match(/\bname="([^"]+)"/) || [])[1] || '')); const id = (t.match(/\br:id="([^"]+)"/) || t.match(/\bid="([^"]+)"/) || [])[1]; if (n && id && rels[id]) sheetPath[n] = rels[id]; });
  const ssFile = zip.file('xl/sharedStrings.xml'); const shared = sharedStrings(ssFile ? await ssFile.async('string') : '');
  const parsed = {};
  for (const [k, name] of Object.entries(SHEET_NAMES)) {
    if (!sheetPath[name]) continue;
    const xml = await zip.file(sheetPath[name]).async('string');
    const sp = splitSheet(xml);
    const r1 = sp.rows.find(r => rowNum(r) === 1);
    const hc = rowCells(r1 || '');
    const headers = Object.keys(hc).sort((a, b) => colIndex(a) - colIndex(b)).map(L => ({ L, name: cellText(hc[L], shared).trim() })).filter(h => h.name);
    const r2 = sp.rows.find(r => rowNum(r) === 2) || sp.rows[sp.rows.length - 1] || '';
    const styles = {}; const c2 = rowCells(r2); for (const L in c2) styles[L] = c2[L].s;
    const lastRow = Math.max(1, ...sp.rows.map(rowNum));
    const tplF = {}; for (const L in c2) { const f = (c2[L].inner.match(/<f>([\s\S]*?)<\/f>/) || [])[1]; if (f) tplF[L] = unXml(decodeEnt(f)); }
    if (EN) for (const L in tplF) tplF[L] = trFormula(tplF[L], pair);
    // columns added after the template was made go on the right (原编号)
    let r1x = '';
    if (k === 'links' && cols(k).includes(OLD_NO) && !headers.some(h => h.name === OLD_NO)) {
      const last = headers[headers.length - 1], L = colLetter(colIndex(last.L) + 1);
      headers.push({ L, name: OLD_NO }); styles[L] = styles[last.L];
      r1x = cellXml(L + '1', (hc[last.L] || {}).s, EN ? pair(uiDict()[OLD_NO] || OLD_NO, OLD_NO) : OLD_NO);
    }
    parsed[k] = { r1x, name, path: sheetPath[name], xml, sp, r1, headers, styles, lastRow, tplF };
  }
  const n = k => rows(k).length;
  const caps = {
    devices: Math.max(parsed.devices ? parsed.devices.lastRow : 0, n('devices') + 1 + 100),
    links: Math.max(parsed.links ? parsed.links.lastRow : 0, n('links') + 1 + 100),
    checks: Math.max(n('checks') + 1 + 30, 2), routes: Math.max(n('routes') + 1 + 30, 2),
  };
  // drop-down option sheet: column letter -> option key
  const optName = '下拉选项'; const optLetter = {};
  if (sheetPath[optName]) {
    const ox = await zip.file(sheetPath[optName]).async('string'); const osp = splitSheet(ox);
    const hc = rowCells(osp.rows.find(r => rowNum(r) === 1) || '');
    for (const L in hc) optLetter[L] = cellText(hc[L], shared).trim();
    // lists the template has no column for yet (e.g. added on the 词库 page) get new columns on the right
    const have = new Set(Object.values(optLetter)); let nextCol = Math.max(-1, ...Object.keys(optLetter).map(colIndex)) + 1;
    for (const k of Object.keys(S.state.options || {})) if (!have.has(k)) optLetter[colLetter(nextCol++)] = k;
    const keys = Object.keys(optLetter).sort((a, b) => colIndex(a) - colIndex(b));
    const maxLen = Math.max(0, ...keys.map(L => (S.state.options[optLetter[L]] || []).length));
    const st2 = rowCells(osp.rows.find(r => rowNum(r) === 2) || ''); const noteRow = osp.rows.find(r => /可在各列/.test(decodeEnt(r)));
    const h1 = osp.rows.find(r => rowNum(r) === 1) || '', h1c = rowCells(h1), hs0 = (h1c[Object.keys(h1c)[0]] || {}).s, vs0 = (st2[Object.keys(st2)[0]] || {}).s;
    let body = (h1.match(/^<row\b[^>]*?>/) || ['<row r="1">'])[0].replace(/\/>$/, '>').replace(/\sspans="[^"]*"/, '')
      + keys.map(L => cellXml(L + '1', (h1c[L] || {}).s ?? hs0, EN ? pair(optKeyEn(optLetter[L]), optLetter[L]) : optLetter[L])).join('') + '</row>';
    for (let i = 0; i < maxLen; i++) {
      const r = i + 2;
      body += `<row r="${r}">` + keys.map(L => { const ov = (S.state.options[optLetter[L]] || [])[i] ?? ''; return cellXml(L + r, (st2[L] || {}).s ?? vs0, EN && ov ? pair(dataEn(ov, 'term'), ov) : ov); }).join('') + '</row>';
    }
    let lastR = maxLen + 1;
    if (noteRow) { const nr = Math.max(rowNum(noteRow), maxLen + 3); body += noteRow.replace(/\br="(\d+)"/, `r="${nr}"`).replace(/\br="([A-Z]+)\d+"/g, (m, L) => `r="${L}${nr}"`); lastR = nr; }
    let head = osp.head.replace(/<dimension ref="[^"]*"\/>/, `<dimension ref="A1:${keys[keys.length - 1] || 'A'}${lastR}"/>`);
    zip.file(sheetPath[optName], head + '<sheetData>' + body + '</sheetData>' + osp.tail);
  }
  const fixOpts = s => decodeEnt(s).replace(/((?:'?下拉选项'?)!\$([A-Z]+)\$2:\$\2\$)(\d+)/g, (m, a, L) => { const key = optLetter[L]; const len = key ? (S.state.options[key] || []).length : 0; return len ? a + (len + 1) : m; });

  for (const k of SHEET_KEYS) {
    const P = parsed[k]; if (!P) continue;
    const R = rows(k); const cap = caps[k];
    const expectedHeaders = P.headers.map(h => h.name);
    const compL = COMPUTED[k] ? (P.headers.find(h => h.name === COMPUTED[k]) || {}).L : null;
    let body = EN && P.r1 ? relabelRow(P.r1, shared, h => pair(uiDict()[h] || h, h)) : (P.r1 || '');
    if (P.r1x) body = body.replace(/<\/row>\s*$/, P.r1x + '</row>').replace(/\sspans="[^"]*"/, '');
    for (let i = 0; i < cap - 1; i++) {
      const r = i + 2, row = R[i];
      let cells = '';
      for (const h of P.headers) {
        const s = P.styles[h.L];
        if (h.L === compL) {
          const tf = P.tplF[h.L];
          let res = row ? computedVal(k, row, h.name) : '';
          if (EN && typeof res === 'string') res = trUI(res);
          if (tf) cells += fCellXml(h.L + r, s, rewriteFormula(tf, r, caps, P.name, cap, P.lastRow), res === undefined ? '' : res);
          else cells += cellXml(h.L + r, s, res);
          continue;
        }
        let v = row ? row[h.name] : '';
        if (typeof v === 'string' && /^\d+$/.test(v) && spec(k, h.name).num) v = +v;
        if (EN && typeof v === 'string' && v) { const m = i18nMode(k, h.name); if (m) v = pair(dataEn(v, m), v); }
        cells += cellXml(h.L + r, s, v === undefined ? '' : v);
      }
      body += `<row r="${r}">${cells}</row>`;
    }
    const lastL = P.headers.length ? P.headers[P.headers.length - 1].L : 'A';
    let head = P.sp.head.replace(/<dimension ref="[^"]*"\/>/, `<dimension ref="A1:${lastL}${cap}"/>`);
    let tail = fixOpts(addListValidations(k, P, rewriteRanges(decodeEnt(P.sp.tail), caps, P.name, cap, P.lastRow), cap, optLetter));
    if (EN) tail = trXmlFormulas(tail, pair);
    tail = tail.replace(/(<autoFilter ref=")([A-Z]+)1:([A-Z]+)\d+"/, (m, a, b, c) => `${a}${b}1:${c}${cap}"`);
    zip.file(P.path, head + '<sheetData>' + body + '</sheetData>' + tail);
    void expectedHeaders;
  }
  // 绘图要求
  const dName = '绘图要求';
  if (sheetPath[dName] && (S.state.drawing || []).length) {
    const dx = await zip.file(sheetPath[dName]).async('string'); const dsp = splitSheet(dx);
    const byR = new Map(dsp.rows.map(r => [rowNum(r), r]));
    let body = EN && byR.get(1) ? relabelRow(byR.get(1), shared, t => pair(trUI(t), t)) : (byR.get(1) || ''); const lastTpl = dsp.rows[dsp.rows.length - 1] || '';
    const dv = v => { v = str(v); if (!EN || !HAS_CJK.test(v)) return v; const t = trUI(v); return pair(t !== v ? t : dataEn(v, 'term'), v); };
    S.state.drawing.forEach((d, i) => {
      const r = i + 2; const st = rowCells(byR.get(r) || lastTpl);
      body += `<row r="${r}">` + ['A', 'B', 'C'].map((L, j) => cellXml(L + r, (st[L] || {}).s, dv([d['项目'], d['选择'], d['说明']][j]))).join('') + '</row>';
    });
    const head = dsp.head.replace(/<dimension ref="[^"]*"\/>/, `<dimension ref="A1:C${S.state.drawing.length + 1}"/>`);
    zip.file(sheetPath[dName], head + '<sheetData>' + body + '</sheetData>' + (EN ? trXmlFormulas(fixOpts(dsp.tail), pair) : fixOpts(dsp.tail)));
  }
  // ask Excel / WPS to recalculate on open
  let wb = wbXml;
  if (/<calcPr\b/.test(wb)) wb = wb.replace(/<calcPr\b([^>]*?)(\/?)>/, (m, a, sl) => `<calcPr${a.replace(/\sfullCalcOnLoad="[^"]*"/, '')} fullCalcOnLoad="1"${sl}>`);
  else if (/<\/definedNames>/.test(wb)) wb = wb.replace('</definedNames>', '</definedNames><calcPr calcId="191029" fullCalcOnLoad="1"/>');
  else wb = wb.replace('</sheets>', '</sheets><calcPr calcId="191029" fullCalcOnLoad="1"/>');
  const [withDeviceSheets, deviceRels] = await writeDeviceWorkbookTables(zip, wb, relXml, sheetPath, EN, pair);
  wb = EN ? await englishWorkbook(zip, withDeviceSheets, deviceRels, sheetPath, ZH) : withDeviceSheets;
  zip.file('xl/workbook.xml', wb);
  return zip.generateAsync({ type: 'blob', compression: 'DEFLATE', mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' });
}
function exportName() {
  const d = new Date(); const p = x => String(x).padStart(2, '0');
  const stamp = `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}_${p(d.getHours())}${p(d.getMinutes())}`;
  return L3(`端口级网络拓扑_${stamp}.xlsx`, `Port_level_network_topology_EN_${stamp}.xlsx`, `Topologija_mreze_SR_${stamp}.xlsx`);
}
async function exportXlsx() {
  const btn = $('#btnExport'); btn.disabled = true; const old = btn.textContent; btn.textContent = '正在生成…';
  try { await askTransfer('topology_xlsx'); const blob = await buildXlsx(); await offerDownload(exportName(), blob); }
  catch (e) { console.error(e); toast(T('导出失败：') + (e.message || e), true); }
  finally { btn.disabled = false; btn.textContent = old; }
}

/* import */
async function importXlsx(file) {
  try {
    await loadScript('lib/xlsx.full.min.js');
    const buf = await file.arrayBuffer();
    const wb = XLSX.read(buf, { type: 'array', cellDates: true });
    const SX = Object.values(SHEET_NAMES_BY_LANG).find(m => wb.Sheets[m['设备清单']]) || SHEET_EN;
    const sheetOf = n => wb.Sheets[n] || wb.Sheets[SX[n]];
    const isEn = !wb.Sheets['设备清单'] && !!wb.Sheets[SX['设备清单']]; // exported from the English or Serbian interface
    const back = isEn ? importBackMap(wb) : null;
    const un = v => back && typeof v === 'string' && back.has(v) ? back.get(v) : v;
    const need = ['设备清单', '连接表'];
    const miss = need.filter(n => !sheetOf(n));
    if (miss.length) { toast(L3(`这个文件里没有“${miss.join('、')}”工作表，不能导入。请用本页导出的表或原模板。`, `The file has no sheet “${miss.map(T).join(', ')}”. Use a workbook exported from this page or the original template.`, `U fajlu nema lista „${miss.map(T).join(', ')}”. Koristite tabelu izvezenu sa ove strane ili izvorni šablon.`), true); return; }
    const fmt = v => v instanceof Date ? `${v.getFullYear()}-${String(v.getMonth() + 1).padStart(2, '0')}-${String(v.getDate()).padStart(2, '0')}` : (typeof v === 'string' ? v.replace(/\s+$/, '') : v);
    const next = JSON.parse(JSON.stringify(S.state));
    let nid = S.state.nid || 0;
    const counts = {};
    for (const [k, name] of Object.entries({ ...SHEET_NAMES, ips: IP_SHEET })) {
      const ws = sheetOf(name); if (!ws) continue;
      const aoa = XLSX.utils.sheet_to_json(ws, { header: 1, defval: '', raw: true });
      if (!aoa.length) continue;
      const hdr = aoa[0].map(h => un(str(h).trim()));
      const keep = hdr.map((h, i) => ({ h, i })).filter(x => x.h);
      const out = [];
      for (const r of aoa.slice(1)) {
        const rec = {}; let any = false;
        for (const { h, i } of keep) { if (h === COMPUTED[k]) continue; const v = un(fmt(r[i] ?? '')); rec[h] = v === null ? '' : v; if (str(v) !== '') any = true; }
        if (!any) continue; rec._id = 'r' + (++nid); out.push(rec);
      }
      next.sheets[k] = { cols: keep.map(x => x.h), rows: out }; counts[k] = out.length;
    }
    if (sheetOf('下拉选项')) {
      const aoa = XLSX.utils.sheet_to_json(sheetOf('下拉选项'), { header: 1, defval: '' });
      const opts = {}; (aoa[0] || []).forEach((h, i) => { if (!str(h)) return; const vals = []; for (const r of aoa.slice(1)) { const v = un(str(r[i]).trim()); if (!v || v.startsWith('可在各列')) continue; vals.push(v); } opts[un(str(h))] = vals; });
      next.options = opts;
    }
    if (sheetOf('绘图要求')) {
      const aoa = XLSX.utils.sheet_to_json(sheetOf('绘图要求'), { header: 1, defval: '' });
      next.drawing = aoa.slice(1).filter(r => str(r[0])).map(r => ({ '项目': un(fmt(r[0])), '选择': un(fmt(r[1])), '说明': un(fmt(r[2])) }));
    }
    // a workbook without the old numbers says nothing about them: keep them where the number is the same
    if (!next.sheets.links.cols.includes(OLD_NO) && rows('links').some(r => str(r[OLD_NO]))) {
      const no = r => lc(str(r['线缆编号']).trim()), count = R => { const n = new Map(); for (const r of R) n.set(no(r), (n.get(no(r)) || 0) + 1); return n; };
      const was = new Map(rows('links').map(r => [no(r), r[OLD_NO]])), before = count(rows('links')), after = count(next.sheets.links.rows);
      for (const r of next.sheets.links.rows) { const id = no(r); if (id && before.get(id) === 1 && after.get(id) === 1 && was.get(id)) r[OLD_NO] = was.get(id); }
    }
    placeOldNumberCol(next);
    ensureIpSheet(next);
    ensureOptionLists(next);
    importDeviceWorkbookTables(next, sheetOf, un);
    const templateIssue=templateImportIssue(next);
    if (templateIssue) { toast(templateIssue,true); return; }
    next.nid = nid; next.meta = { ...S.state.meta, source: file.name };
    const summary = SHEET_KEYS.map(k => `${T(SHEET_TITLE[k])}：${rows(k).length} → <b>${counts[k] ?? rows(k).length}</b> ${T('行')}`);
    if (sheetOf('设备模板')) summary.push(`${T('设备模板')}：${S.state.templates.length} → <b>${next.templates.length}</b> ${T('行')}`);
    if (sheetOf('区域前缀')) summary.push(`${T('区域前缀')}：${Object.keys(S.state.areaPrefix).length} → <b>${Object.keys(next.areaPrefix).length}</b> ${T('行')}`);
    const msg = summary.join('<br>');
    const tplNote = isEn
      ? L3('这是外文版导出的表：数据会换回中文存进台账；以后“导出 xlsx”仍用原来的模板。', 'This is a translated workbook: its values are turned back into Chinese for the register; “Export xlsx” keeps using the current template.', 'Ovo je prevedena tabela: podaci se vraćaju na kineski, a „Izvezi xlsx” i dalje koristi postojeći šablon.')
      : L3('导入后这个文件也会成为以后“导出 xlsx”的模板（保留它的说明页、格式和公式）。', 'This file also becomes the template for “Export xlsx” (its notes, formats and formulas are kept).', 'Ovaj fajl postaje i šablon za „Izvezi xlsx” (zadržavaju se format i formule).');
    const ok = await confirmBox(T('用导入的表替换当前数据'), `${esc(file.name)}<br><br>${msg}<br><br>${tplNote} ${T('可以用“撤销”退回。')}`, '替换');
    if (!ok) return;
    await askTransfer('topology_import');
    const oldTpl = S.templateB64;
    if (!isEn) { S.templateB64 = bytesToB64(buf); S.templateDirty = true; }
    commit([{ t: 'replace', old: JSON.stringify(S.state), val: JSON.stringify(next) }], '导入 ' + file.name);
    void oldTpl;
    toast(T('已导入，记得点“保存”'));
  } catch (e) { console.error(e); toast(T('导入失败：') + (e.message || e), true); }
}

"use strict";
const CAD_STAMPS = {"area": {"left": [{"t": "TEXT", "layer": "文字", "x": 9.6, "y": -15.0, "h": 3.5, "text": "图例", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "光纤", "lw": 30, "lt": "OPT", "pts": [[9.6, -23.0], [43.6, -23.0]], "closed": false}, {"t": "TEXT", "layer": "文字", "x": 49.6, "y": -24.2, "h": 2.5, "text": "光纤跳线", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "室外光缆", "lw": 50, "lt": "OPT", "pts": [[9.6, -30.0], [43.6, -30.0]], "closed": false}, {"t": "TEXT", "layer": "文字", "x": 49.6, "y": -31.2, "h": 2.5, "text": "室外光缆（粗）", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "网线", "lw": 30, "lt": "STP", "pts": [[9.6, -37.0], [43.6, -37.0]], "closed": false}, {"t": "TEXT", "layer": "文字", "x": 49.6, "y": -38.2, "h": 2.5, "text": "网线", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "PROFINET", "lw": 30, "lt": "PN", "pts": [[9.6, -44.0], [43.6, -44.0]], "closed": false}, {"t": "TEXT", "layer": "文字", "x": 49.6, "y": -45.2, "h": 2.5, "text": "PROFINET（PLC 口）", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "待核实", "lw": 30, "lt": "OPT", "pts": [[9.6, -51.0], [43.6, -51.0]], "closed": false}, {"t": "TEXT", "layer": "文字", "x": 49.6, "y": -52.2, "h": 2.5, "text": "红色 = 待核实", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "未在用", "lw": 30, "lt": "OPT", "pts": [[9.6, -58.0], [43.6, -58.0]], "closed": false}, {"t": "TEXT", "layer": "文字", "x": 49.6, "y": -59.2, "h": 2.5, "text": "浅灰 = 未在用（不亮灯）", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "设备", "lw": 30, "lt": "CONTINUOUS", "pts": [[26.6, -61.0], [26.6, -66.0]], "closed": false}, {"t": "HATCH", "layer": "设备", "pts": [[25.76, -66.0], [27.44, -66.0], [26.6, -67.92]]}, {"t": "TEXT", "layer": "文字", "x": 49.6, "y": -66.2, "h": 2.5, "text": "中断点：线在此断开，箭头旁注明对端设备、端口和线缆编号", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "设备", "lw": 30, "lt": "CONTINUOUS", "pts": [[26.6, -68.0], [26.6, -72.0]], "closed": false}, {"t": "CIRCLE", "layer": "设备", "c": [26.6, -72.9], "r": 0.9}, {"t": "TEXT", "layer": "文字", "x": 49.6, "y": -73.2, "h": 2.5, "text": "终端：线接到现场设备（PLC、摄像头等），端口未记录", "rot": 0, "ha": 0, "va": 1}, {"t": "HATCH", "layer": "空闲端口", "color": 9, "pts": [[24.1, -81.5], [29.1, -81.5], [29.1, -76.5], [24.1, -76.5]]}, {"t": "LWPOLYLINE", "layer": "设备", "pts": [[24.1, -81.5], [29.1, -81.5], [29.1, -76.5], [24.1, -76.5]], "closed": true}, {"t": "TEXT", "layer": "文字", "x": 49.6, "y": -80.2, "h": 2.5, "text": "灰色端口 = 空闲（表中没有连线）", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": 184.6, "y": -15.0, "h": 3.5, "text": "说明", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": 184.6, "y": -23.0, "h": 2.3, "text": "设备按机柜竖向排列（ODF→交换机→收发器→PLC，各类按序号从上到下），端口 01 对齐。", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": 184.6, "y": -29.0, "h": 2.3, "text": "现场连线从设备下方引出：同柜上下相邻设备画实线（走柜体右侧），其余用箭头标注；出区光缆（远端）放在设备上方。", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": 184.6, "y": -35.0, "h": 2.3, "text": "柜体上方 = 出柜光缆（ODF 后面），括号内为同一根光缆，括号上写去向；箭头旁为对端芯号和线缆编号。", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": 184.6, "y": -41.0, "h": 2.3, "text": "线缆编号与《端口级拓扑数据表》连接表一致，可按编号在表中查到两端和备注。", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": 184.6, "y": -47.0, "h": 2.3, "text": "端口数按表中记录推算（ODF 取 12/24 芯，交换机取常见口数），以现场为准。", "rot": 0, "ha": 0, "va": 1}], "right": [{"t": "LWPOLYLINE", "layer": "图框", "pts": [[-170.4, -95.0], [-0.4, -95.0], [-0.4, -55.0], [-170.4, -55.0]], "closed": true}, {"t": "LINE", "layer": "图框", "a": [-170.4, -85.0], "b": [-0.4, -85.0]}, {"t": "LINE", "layer": "图框", "a": [-170.4, -75.0], "b": [-0.4, -75.0]}, {"t": "LINE", "layer": "图框", "a": [-170.4, -65.0], "b": [-0.4, -65.0]}, {"t": "LINE", "layer": "图框", "a": [-135.4, -95.0], "b": [-135.4, -55.0]}, {"t": "TEXT", "layer": "文字", "x": -167.4, "y": -61.7, "h": 3.0, "text": "图名", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -132.4, "y": -61.7, "h": 3.0, "text": "{TITLE}", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -167.4, "y": -71.7, "h": 3.0, "text": "区域", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -132.4, "y": -71.7, "h": 3.0, "text": "{AREA}", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -167.4, "y": -81.7, "h": 3.0, "text": "数据来源", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -132.4, "y": -81.7, "h": 3.0, "text": "端口级拓扑数据表.xlsx（连接表 / 设备清单）", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -167.4, "y": -91.7, "h": 3.0, "text": "日期", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -132.4, "y": -91.7, "h": 3.0, "text": "{DATE}", "rot": 0, "ha": 0, "va": 1}]}, "ov": {"left": [{"t": "TEXT", "layer": "文字", "x": 10.0, "y": -15.0, "h": 3.5, "text": "图例", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "光缆", "lw": 50, "lt": "OPT", "pts": [[10.0, -23.0], [44.0, -23.0]], "closed": false}, {"t": "TEXT", "layer": "文字", "x": 50.0, "y": -24.2, "h": 2.5, "text": "跨区光缆（两端配线架已对应）", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "待核实", "lw": 50, "lt": "OPT", "pts": [[10.0, -30.0], [44.0, -30.0]], "closed": false}, {"t": "TEXT", "layer": "文字", "x": 50.0, "y": -31.2, "h": 2.5, "text": "红色 = 推断 / 待核实", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "总图", "lw": 25, "lt": "DASHED", "pts": [[10.0, -37.0], [44.0, -37.0]], "closed": false}, {"t": "TEXT", "layer": "文字", "x": 50.0, "y": -38.2, "h": 2.5, "text": "虚线 = 只在光缆总图上有，配线架未对应", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "未使用", "lw": 25, "lt": "DASHED", "pts": [[10.0, -44.0], [44.0, -44.0]], "closed": false}, {"t": "TEXT", "layer": "文字", "x": 50.0, "y": -45.2, "h": 2.5, "text": "浅灰虚线 = 光缆未接 / 未使用", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "车间", "lw": 50, "pts": [[18.0, -54.0], [36.0, -54.0], [36.0, -48.0], [18.0, -48.0]], "closed": true}, {"t": "TEXT", "layer": "文字", "x": 50.0, "y": -52.2, "h": 2.5, "text": "车间 / 配电室（粗框）", "rot": 0, "ha": 0, "va": 1}, {"t": "LWPOLYLINE", "layer": "外部", "pts": [[18.0, -62.0], [36.0, -62.0], [36.0, -56.0], [18.0, -56.0]], "closed": true}, {"t": "TEXT", "layer": "文字", "x": 50.0, "y": -60.2, "h": 2.5, "text": "其他站点（细框）", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": 160.0, "y": -15.0, "h": 3.5, "text": "说明", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": 160.0, "y": -23.0, "h": 2.3, "text": "线左端 = 本侧配线架，线右端 = 对端配线架；线上为用途 / 芯数；各芯的端口级接法见各区域图。", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": 160.0, "y": -29.0, "h": 2.3, "text": "“总图”指《光缆总图》里的区域级走向（芯数）；没有标“总图”的取自主表 / 二车间表的配线架记录。", "rot": 0, "ha": 0, "va": 1}], "right": [{"t": "LWPOLYLINE", "layer": "图框", "pts": [[-170.0, -85.0], [0.0, -85.0], [0.0, -45.0], [-170.0, -45.0]], "closed": true}, {"t": "LINE", "layer": "图框", "a": [-170.0, -75.0], "b": [0.0, -75.0]}, {"t": "LINE", "layer": "图框", "a": [-170.0, -65.0], "b": [0.0, -65.0]}, {"t": "LINE", "layer": "图框", "a": [-170.0, -55.0], "b": [0.0, -55.0]}, {"t": "LINE", "layer": "图框", "a": [-135.0, -85.0], "b": [-135.0, -45.0]}, {"t": "TEXT", "layer": "文字", "x": -167.0, "y": -51.7, "h": 3.0, "text": "图名", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -132.0, "y": -51.7, "h": 3.0, "text": "一车间磨矿 → 各区跨区光缆总览", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -167.0, "y": -61.7, "h": 3.0, "text": "范围", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -132.0, "y": -61.7, "h": 3.0, "text": "一车间 6 区 + 二车间 4 配电室 + 外部站点", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -167.0, "y": -71.7, "h": 3.0, "text": "数据来源", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -132.0, "y": -71.7, "h": 3.0, "text": "端口级拓扑数据表.xlsx（连接表 / 光缆去向）", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -167.0, "y": -81.7, "h": 3.0, "text": "日期", "rot": 0, "ha": 0, "va": 1}, {"t": "TEXT", "layer": "文字", "x": -132.0, "y": -81.7, "h": 3.0, "text": "{DATE}", "rot": 0, "ha": 0, "va": 1}]}};
