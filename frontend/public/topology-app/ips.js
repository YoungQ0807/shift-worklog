'use strict';
/* ===== IP address table: checks, networks, import from any Excel / CSV, pick-up from the device list =====
   Fifth sheet "ips" (added later than the other four: a register saved before it simply has no such sheet, ensureIpSheet adds it empty). */
Object.assign(UI_EN, {
  '对应设备': 'Linked device', '用途 / 名称': 'Purpose / name',
  "IP 地址表": "IP addresses",
  "IP 地址": "IP address",
  "子网掩码": "Subnet mask",
  "网关": "Gateway",
  "MAC 地址": "MAC address",
  "网段": "Network",
  "IP状态": "IP status",
  "缺 IP 地址": "IP address missing",
  "IP 格式不对": "Not a valid IP address",
  "IP 重复": "Duplicate IP address",
  "设备不在清单": "Device not in the list",
  "导入 IP 表": "Import IP table",
  "从设备清单提取": "Pick up from device list",
  "从设备清单提取 IP": "Pick up IP addresses from the device list",
  "下载空模板": "Download empty template",
  "删除选中的 IP": "Delete selected addresses",
  "只删除 IP 地址表里的记录，设备和连线不变。": "Only the rows of the IP table are deleted; devices and connections stay.",
  "选择 IP": "Select IP address",
  "例如 192.168.1.5": "For example 192.168.1.5",
  "还没有 IP 记录。点“导入 IP 表”选你的 Excel，或点“从设备清单提取”。": "No IP addresses yet. Choose “Import IP table” and pick your Excel file, or “Pick up from device list”.",
  "这个文件里没有找到 IP 地址（例如 192.168.1.5）。": "No IP address (such as 192.168.1.5) was found in this file.",
  "工作表": "Sheet",
  "表头在第几行": "Heading row",
  "没有表头": "No headings",
  "请核对每一列放到哪里，不对的可以改：": "Check where each column goes; change it if it is wrong:",
  "文件里的列": "Column in the file",
  "例子": "Examples",
  "放到": "Goes to",
  "密码不导入": "Passwords are not imported",
  "不导入": "Do not import",
  "并入备注（带列名）": "Add to remarks (with heading)",
  "请选一列作为“IP 地址”。": "Choose the column with the IP address.",
  "导入": "Import",
  "同一个 IP 已在表里时只补充和更新，不会删除表里其他的行，文件里空着的格子也不会清掉原来的内容。": "An address already in the table is completed and updated. No other rows are deleted, and empty cells in the file do not clear anything.",
  "设备清单里没有新的 IP 地址。": "The device list has no further IP addresses.",
  "这些 IP 写在设备名或别名里，还不在 IP 地址表。要加入哪些网段？": "These addresses are written in device names or aliases but are not in the IP table yet. Which networks should be added?",
  "已添加，记得点“保存”": "Added. Remember to press “Save”.",
  "新增 · IP 地址表": "Add IP address",
  "编辑 · IP 地址表": "Edit IP address",
  "新增IP 地址表": "Add IP address",
  "编辑IP 地址表": "Edit IP address",
  "删除行": "Delete row",
});
Object.assign(UI_SR, {
  'IP 地址表': 'IP adrese',
  "IP 地址": "IP adresa",
  "对应设备": "Povezani uređaj",
  "用途 / 名称": "Namena / naziv",
  "子网掩码": "Maska podmreže",
  "网关": "Mrežni prolaz",
  "MAC 地址": "MAC adresa",
  "网段": "Mreža",
  "IP状态": "Status IP adrese",
  "缺 IP 地址": "Nedostaje IP adresa",
  "IP 格式不对": "Neispravna IP adresa",
  "IP 重复": "IP adresa se ponavlja",
  "设备不在清单": "Uređaja nema u spisku",
  "导入 IP 表": "Uvezi IP tabelu",
  "从设备清单提取": "Preuzmi iz spiska uređaja",
  "从设备清单提取 IP": "Preuzimanje IP adresa iz spiska uređaja",
  "下载空模板": "Preuzmi prazan šablon",
  "删除选中的 IP": "Obriši izabrane adrese",
  "只删除 IP 地址表里的记录，设备和连线不变。": "Brišu se samo redovi IP tabele; uređaji i veze ostaju.",
  "选择 IP": "Izaberi IP adresu",
  "例如 192.168.1.5": "Na primer 192.168.1.5",
  "还没有 IP 记录。点“导入 IP 表”选你的 Excel，或点“从设备清单提取”。": "Još nema IP adresa. Kliknite „Uvezi IP tabelu” i izaberite svoj Excel, ili „Preuzmi iz spiska uređaja”.",
  "这个文件里没有找到 IP 地址（例如 192.168.1.5）。": "U ovom fajlu nije pronađena IP adresa (na primer 192.168.1.5).",
  "工作表": "List",
  "表头在第几行": "Red sa zaglavljem",
  "没有表头": "Bez zaglavlja",
  "请核对每一列放到哪里，不对的可以改：": "Proverite gde ide svaka kolona i po potrebi promenite:",
  "文件里的列": "Kolona u fajlu",
  "例子": "Primeri",
  "放到": "Ide u",
  "密码不导入": "Lozinke se ne uvoze",
  "不导入": "Ne uvozi",
  "并入备注（带列名）": "Dodaj u napomenu (sa nazivom)",
  "请选一列作为“IP 地址”。": "Izaberite kolonu sa IP adresom.",
  "导入": "Uvezi",
  "同一个 IP 已在表里时只补充和更新，不会删除表里其他的行，文件里空着的格子也不会清掉原来的内容。": "Adresa koja već postoji u tabeli samo se dopunjava i ažurira. Ostali redovi se ne brišu, a prazna polja u fajlu ne brišu postojeći sadržaj.",
  "设备清单里没有新的 IP 地址。": "U spisku uređaja nema novih IP adresa.",
  "这些 IP 写在设备名或别名里，还不在 IP 地址表。要加入哪些网段？": "Ove adrese su upisane u nazivima uređaja, a još nisu u IP tabeli. Koje mreže treba dodati?",
  "已添加，记得点“保存”": "Dodato. Ne zaboravite „Sačuvaj”.",
  "新增 · IP 地址表": "Dodaj IP adresu",
  "编辑 · IP 地址表": "Izmeni IP adresu",
  "新增IP 地址表": "Dodaj IP adresu",
  "编辑IP 地址表": "Izmeni IP adresu",
});
const IP_COLS = ['IP 地址', '对应设备', '用途 / 名称', '区域', '位置', '子网掩码', '网关', 'MAC 地址', '状态', '检查', '备注'];
const IP_STATUS = ['在用', '空闲', '预留', '待核实'];
const emptyIpSheet = () => ({ cols: IP_COLS.slice(), rows: [] });
function ensureIpSheet(st) {
  const sh = st.sheets.ips;
  if (!sh || !Array.isArray(sh.rows)) { st.sheets.ips = emptyIpSheet(); return; }
  const extra = (sh.cols || []).filter(c => c && !IP_COLS.includes(c));
  sh.cols = [...IP_COLS, ...extra];
}
// 192.168.1.5 out of what people type: full-width dots, spaces, leading zeros, a /24 behind it; '' = not an IPv4 address
function normIp(v) {
  const t = str(v).normalize('NFKC').replace(/[。．]/g, '.').replace(/\s+/g, '');
  const m = t.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?:\/(\d{1,2}))?$/);
  if (!m || m.slice(1, 5).some(n => +n > 255) || +(m[5] || 0) > 32) return '';
  return m.slice(1, 5).map(Number).join('.');
}
const ipBits = v => { const m = str(v).normalize('NFKC').trim().match(/\/(\d{1,2})$/); return m && +m[1] <= 32 ? +m[1] : 0; };
const bitsMask = n => [0, 8, 16, 24].map(s => { const b = Math.max(0, Math.min(8, n - s)); return 256 - 2 ** (8 - b); }).join('.');
const ipKey = v => normIp(v) || lc(v).trim();
const ipNet = v => { const n = normIp(v); return n ? n.split('.').slice(0, 3).join('.') + '.x' : ''; };
const ipNum = v => { const n = normIp(v); return n ? n.split('.').reduce((a, b) => a * 256 + +b, 0) : Infinity; };
const ipNets = () => [...new Set(rows('ips').map(r => ipNet(r['IP 地址'])).filter(Boolean))].sort(coll.compare);
function ipChecks(R, devByName) {
  const n = new Map(), out = new Map();
  for (const r of R) { const k = ipKey(r['IP 地址']); if (k) n.set(k, (n.get(k) || 0) + 1); }
  for (const r of R) {
    const ip = str(r['IP 地址']).trim(), d = str(r['对应设备']).trim();
    out.set(r._id, !ip ? '缺 IP 地址' : !normIp(ip) ? 'IP 格式不对' : n.get(ipKey(ip)) > 1 ? 'IP 重复' : d && !devByName.has(lc(d)) ? '设备不在清单' : 'OK');
  }
  return out;
}
const ipsOf = name => { const k = lc(name); return k ? rows('ips').filter(r => lc(r['对应设备']) === k) : []; };
const ipRowLabel = r => [r['IP 地址'], disp('ips', '用途 / 名称', r['用途 / 名称'])].map(str).filter(Boolean).join(' ');

/* ---------- reading somebody's own table ---------- */
const IP_SKIP = '', IP_NOTE = '+note';
// header words in Chinese / Serbian / English → column; the first match wins, so the order matters
const IP_HEADS = [
  ['子网掩码', /掩码|subnet|mask|maska/], ['网关', /网关|gateway|^gw$|mre[žz]ni prolaz/],
  ['MAC 地址', /mac|物理地址|fizi[čc]ka adresa/],
  ['IP 地址', /^ip$|ip.*(地址|addr|adres)|^(ipv4|ip4)|^地址$|adresa|^address$|^ip/],
  ['状态', /状态|是否在用|使用情况|status|stanje/], ['备注', /备注|说明|remark|note|napomen|comment/],
  ['位置', /位置|地点|安装|机柜|柜号|房间|location|place|mesto|lokacij|cabinet|ormar/], ['区域', /区域|车间|部门|area|zone|zona|pogon|workshop/],
  ['对应设备', /设备|device|ure[đd]aj|equipment/],
  ['用途 / 名称', /用途|名称|名字|使用人|用户|主机|purpose|usage|name|naziv|namena|host|user|korisnik/],
];
const isSecretHead = h => /密码|口令|password|passwd|\bpwd\b|lozink|[šs]ifra/i.test(h);
const isNumberHead = h => /^(序号|编号|no\.?|nr\.?|r\.? ?br\.?|rb\.?|#|id)$/i.test(h.trim());
const IP_STATUS_WORDS = { '在用': /^(在用|使用中|使用|已用|已使用|是|used|in use|active|yes|u upotrebi|aktivan|aktivno|da|zauzet[oa]?)$/, '空闲': /^(空闲|未用|未使用|闲置|否|free|unused|available|no|slobodn[oa]|slobodan|ne)$/, '预留': /^(预留|保留|备用|reserved|rezervisan[oa]?)$/, '待核实': /^(待核实|待确认|不确定|\?|？|unknown|to verify|za proveru)$/ };
const ipStatusOf = v => { const t = lc(v).trim(); return (S.state.options['IP状态'] || []).find(o => lc(o) === t || ['en', 'sr'].some(l => lc(trDataRaw(o, 'term', l)) === t)) || Object.keys(IP_STATUS_WORDS).find(k => IP_STATUS_WORDS[k].test(t)) || ''; };

async function readIpWorkbook(file) {
  await loadScript('lib/xlsx.full.min.js');
  const buf = await file.arrayBuffer();
  let wb;
  if (/\.(csv|txt)$/i.test(file.name)) {
    let text; try { text = new TextDecoder('utf-8', { fatal: true }).decode(buf); } catch (_) { text = new TextDecoder(LANG === 'sr' ? 'windows-1250' : 'gb18030').decode(buf); }
    wb = XLSX.read(text, { type: 'string', raw: true });
  } else wb = XLSX.read(buf, { type: 'array' });
  const out = [];
  for (const name of wb.SheetNames) {
    const ws = wb.Sheets[name]; if (!ws || !ws['!ref']) continue;
    const a = XLSX.utils.sheet_to_json(ws, { header: 1, defval: '', raw: false, blankrows: true }).slice(0, 20000).map(r => r.map(v => str(v).replace(/\s*\r?\n\s*/g, ' ').trim()));
    // sheet_to_json starts at the first used cell; a merged block carries its value in the first cell only
    const o = XLSX.utils.decode_range(ws['!ref']).s;
    for (const m of ws['!merges'] || []) {
      if (m.e.r - m.s.r > 2000 || m.e.c - m.s.c > 60) continue;
      const v = (a[m.s.r - o.r] || [])[m.s.c - o.c]; if (!v || m.e.c !== m.s.c) continue; // only merged downwards: a title across the table is no data
      for (let r = m.s.r - o.r + 1; r <= m.e.r - o.r; r++) if (a[r]) a[r][m.s.c - o.c] = v;
    }
    if (a.some(r => r.some(Boolean))) out.push({ name, a, first: o.r + 1, ips: a.reduce((n, r) => n + (r.some(normIp) ? 1 : 0), 0) });
  }
  return out;
}
// which row holds the headings (-1 = none) and what each column is
function guessIpColumns(a, headRow) {
  const width = Math.max(0, ...a.slice(0, 500).map(r => r.length));
  const target = h => (IP_HEADS.find(([, re]) => re.test(lc(h).replace(/\s+/g, ' ').trim())) || [])[0];
  if (headRow === undefined) {
    let best = 0; headRow = -1;
    a.slice(0, 20).forEach((r, i) => { if (r.some(normIp)) return; const n = new Set(r.filter(h => h && h.length < 40).map(target).filter(Boolean)).size; if (n > best) { best = n; headRow = i; } });
  }
  const heads = Array.from({ length: width }, (_, i) => headRow >= 0 ? str(a[headRow][i]) : '');
  const body = a.slice(headRow + 1);
  const count = i => body.reduce((n, r) => n + (normIp(r[i]) ? 1 : 0), 0);
  const map = heads.map(h => !h ? IP_SKIP : isSecretHead(h) || isNumberHead(h) ? IP_SKIP : target(h) || IP_NOTE);
  // the address column is decided by its content; headings only break ties
  let ipCol = -1, bestN = 0;
  heads.forEach((h, i) => { if (['子网掩码', '网关'].includes(map[i])) return; const n = count(i) * 2 + (map[i] === 'IP 地址' ? 1 : 0); if (count(i) && n > bestN) { bestN = n; ipCol = i; } });
  map.forEach((m, i) => { if (m === 'IP 地址' && i !== ipCol) map[i] = IP_NOTE; });
  if (ipCol >= 0) map[ipCol] = 'IP 地址';
  // columns without a heading: the first one with words is the name, running numbers are left out
  heads.forEach((h, i) => {
    if (h || i === ipCol) return; const v = body.map(r => str(r[i])).filter(Boolean); if (!v.length || v.every(x => /^\d+$/.test(x))) return;
    map[i] = headRow < 0 && !map.includes('用途 / 名称') ? '用途 / 名称' : IP_NOTE;
  });
  // a column may be used once; a further one goes to the remarks
  const seen = new Set();
  map.forEach((m, i) => { if (!m || m === IP_NOTE || m === '备注') return; if (seen.has(m)) map[i] = IP_NOTE; seen.add(m); });
  return { headRow, heads, map };
}
const foldName = v => lc(v).normalize('NFKC').replace(/ofd/g, 'odf').replace(/\s+/g, '');
function ipDeviceFinder() {
  const by = new Map(), ip = new Map();
  const put = (m, k, d) => { if (k) m.set(k, m.has(k) && m.get(k) !== d ? null : d); }; // null = several devices: do not guess
  for (const d of rows('devices')) {
    const n = str(d['设备名']); if (!n) continue;
    put(by, foldName(n), d); put(by, foldName(d['别名']), d);
    for (const l of ['en', 'sr']) put(by, foldName(trDataRaw(n, 'name', l)), d);
    for (const x of new Set((n + ' ' + str(d['别名'])).match(/\d{1,3}(?:\.\d{1,3}){3}/g) || [])) put(ip, normIp(x), d);
  }
  return { name: v => by.get(foldName(v)) || null, ip: v => ip.get(normIp(v)) || null };
}
function ipArea(v) {
  const t = foldName(v); if (!t) return '';
  const A = S.idx.areas, same = A.find(a => foldName(a) === t || ['en', 'sr'].some(l => foldName(trDataRaw(a, 'term', l)) === t));
  if (same) return same;
  const part = A.filter(a => foldName(a).split('-').at(-1) === t); return part.length === 1 ? part[0] : '';
}
// file rows → what changes in the table. An address already there is completed (empty cells of the file never clear anything); nothing is removed
function planIpImport(sh, g, only192) {
  const find = ipDeviceFinder(), res = { add: [], change: [], same: 0, bad: [], other: 0, noDev: 0, dup: 0 };
  const have = new Map(); for (const r of rows('ips')) { const k = ipKey(r['IP 地址']); if (!have.has(k)) have.set(k, []); have.get(k).push(r); }
  const seen = new Set(), ipCol = g.map.indexOf('IP 地址');
  if (ipCol < 0) return res;
  sh.a.slice(g.headRow + 1).forEach((r, i) => {
    if (!r.some(Boolean)) return;
    const raw = str(r[ipCol]), ip = normIp(raw);
    if (!ip) { if (g.headRow >= 0 && r.every((v, j) => !v || v === g.heads[j])) return; res.bad.push({ line: sh.first + g.headRow + 1 + i, text: raw || r.filter(Boolean).slice(0, 3).join(' · ') }); return; }
    if (only192 && !ip.startsWith('192.')) { res.other++; return; }
    if (seen.has(ip)) res.dup++; seen.add(ip);
    const rec = { 'IP 地址': ip }, notes = [];
    g.map.forEach((m, j) => {
      const v = str(r[j]); if (!v || j === ipCol || m === IP_SKIP) return;
      if (m === IP_NOTE) notes.push(g.heads[j] ? `${g.heads[j]}：${v}` : v);
      else if (m === '备注') notes.push(v);
      else rec[m] = v;
    });
    if (!rec['子网掩码'] && ipBits(raw)) rec['子网掩码'] = bitsMask(ipBits(raw));
    if (!rec['对应设备'] && rec['用途 / 名称'] && find.name(rec['用途 / 名称'])) { rec['对应设备'] = rec['用途 / 名称']; delete rec['用途 / 名称']; }
    const d = (rec['对应设备'] && find.name(rec['对应设备'])) || find.ip(ip), soft = {}; // soft = worked out here, not written in the file
    const linked = !!(d && rec['对应设备'] && find.name(rec['对应设备']) === d);
    if (rec['对应设备'] && !linked) { // not a name of the register: keep the words, do not link
      if (!rec['用途 / 名称']) rec['用途 / 名称'] = rec['对应设备']; else if (rec['用途 / 名称'] !== rec['对应设备']) notes.unshift(`设备：${rec['对应设备']}`);
      if (!d) res.noDev++;
    }
    delete rec['对应设备']; if (linked) rec['对应设备'] = d['设备名']; else if (d) soft['对应设备'] = d['设备名'];
    if (rec['区域']) { const a = ipArea(rec['区域']); if (a) rec['区域'] = a; else { rec['位置'] = [rec['区域'], rec['位置']].filter(Boolean).join(' '); delete rec['区域']; } }
    if (!rec['区域'] && d && str(d['区域'])) soft['区域'] = d['区域'];
    if (rec['状态']) { const s = ipStatusOf(rec['状态']); if (s) rec['状态'] = s; else { notes.push(`状态：${rec['状态']}`); delete rec['状态']; } }
    const note = notes.join('；'); if (note) rec['备注'] = note;
    const old = (have.get(ip) || []).shift();
    if (!old) { res.add.push({ ...soft, ...rec }); return; }
    for (const [c, v] of Object.entries(soft)) if (!str(old[c])) rec[c] = v; // never replaces what somebody chose
    const diff = Object.entries(rec).filter(([c, v]) => str(old[c]) !== str(v));
    if (diff.length) res.change.push({ row: old, diff }); else res.same++;
  });
  return res;
}
function applyIpRows(add, change, label) {
  const ops = change.flatMap(x => x.diff.map(([c, v]) => ({ t: 'set', sheet: 'ips', id: x.row._id, col: c, old: x.row[c], val: v })));
  let at = rows('ips').length;
  for (const rec of add) ops.push({ t: 'ins', sheet: 'ips', row: { ...blankRow('ips'), ...rec }, index: at++ });
  commit(ops, label);
}
async function importIpFile(file) {
  let sheets;
  try { await askTransfer('topology_import'); sheets = await readIpWorkbook(file); } catch (e) { console.error(e); toast(T('导入失败：') + (e.message || e), true); return; }
  if (!sheets.length || !sheets.some(s => s.ips)) { toast(T('这个文件里没有找到 IP 地址（例如 192.168.1.5）。'), true); return; }
  let cur = sheets.reduce((a, b) => b.ips > a.ips ? b : a), g = guessIpColumns(cur.a), only = true, plan;
  const wrap = document.createElement('div'); wrap.className = 'ip-import'; wrap.dataset.raw = '1';
  const nOther = () => planIpImport(cur, g, true).other, n192 = () => cur.a.some(r => r.some(v => normIp(v).startsWith('192.')));
  const draw = () => {
    const other = nOther(), mixed = other > 0 && n192(); if (!mixed) only = false;
    plan = planIpImport(cur, g, only);
    const opt = (v, t, sel) => `<option value="${esc(v)}"${v === sel ? ' selected' : ''}>${esc(t)}</option>`;
    const targets = IP_COLS.filter(c => c !== '检查' && c !== '备注');
    const sample = i => cur.a.slice(g.headRow + 1).map(r => str(r[i])).filter(Boolean).slice(0, 3).join(' · ');
    const list = g.heads.map((h, i) => ({ h, i, s: sample(i) })).filter(x => x.h || x.s);
    const n = plan.add.length + plan.change.length;
    wrap.innerHTML = `<div class="ip-src"><b>${esc(file.name)}</b>
      ${sheets.length > 1 ? `<label>${esc(T('工作表'))} <select id="ipSheet">${sheets.map((s, i) => opt(String(i), `${s.name} (${s.ips})`, String(sheets.indexOf(cur)))).join('')}</select></label>` : ''}
      <label>${esc(T('表头在第几行'))} <select id="ipHead">${opt('-1', T('没有表头'), String(g.headRow))}${cur.a.slice(0, 20).map((r, i) => r.some(Boolean) ? opt(String(i), `${cur.first + i}: ${r.filter(Boolean).slice(0, 3).join(' · ').slice(0, 36)}`, String(g.headRow)) : '').join('')}</select></label></div>
      <div class="hint">${esc(T('请核对每一列放到哪里，不对的可以改：'))}</div>
      <div class="ip-map"><table><thead><tr><th>${esc(T('文件里的列'))}</th><th>${esc(T('例子'))}</th><th>${esc(T('放到'))}</th></tr></thead><tbody>${list.map(({ h, i, s }) => isSecretHead(h)
    ? `<tr><td>${esc(h)}</td><td class="mut">••••</td><td class="mut">${esc(T('密码不导入'))}</td></tr>`
    : `<tr><td>${esc(h || L3(`第 ${i + 1} 列`, `Column ${i + 1}`, `Kolona ${i + 1}`))}</td><td class="mut">${esc(s.slice(0, 60))}</td><td><select data-col="${i}" aria-label="${esc(h)}">${opt(IP_SKIP, T('不导入'), g.map[i])}${targets.map(c => opt(c, T(c), g.map[i])).join('')}${opt('备注', T('备注'), g.map[i])}${opt(IP_NOTE, T('并入备注（带列名）'), g.map[i])}</select></td></tr>`).join('')}</tbody></table></div>
      ${mixed ? `<label class="ip-only"><input type="checkbox" id="ipOnly"${only ? ' checked' : ''}> ${esc(L3(`只导入 192 开头的（另有 ${other} 行是其他网段）`, `Only import addresses starting with 192 (${other} rows are in other networks)`, `Uvezi samo adrese koje počinju sa 192 (${other} redova je iz drugih mreža)`))}</label>` : ''}
      <div class="ip-sum">${g.map.includes('IP 地址') ? '' : `<div class="bad">${esc(T('请选一列作为“IP 地址”。'))}</div>`}
        <b>${esc(L3(`新增 ${plan.add.length} 条 · 更新 ${plan.change.length} 条 · 没有变化 ${plan.same} 条`, `New ${plan.add.length} · updated ${plan.change.length} · unchanged ${plan.same}`, `Novo ${plan.add.length} · izmenjeno ${plan.change.length} · bez promene ${plan.same}`))}</b>
        ${plan.dup ? `<div class="bad">${esc(L3(`文件里有 ${plan.dup} 行 IP 重复，会一起导入，“检查”列会标出来。`, `${plan.dup} rows repeat an address of the file; they are imported and marked in the “Check” column.`, `${plan.dup} redova ponavlja adresu iz fajla; uvoze se i označavaju u koloni „Kontrola”.`))}</div>` : ''}
        ${plan.noDev ? `<div>${esc(L3(`${plan.noDev} 行的设备名在设备清单里找不到，名称放进“用途 / 名称”或备注，可以以后再对应。`, `${plan.noDev} device names are not in the device list; they are kept as purpose / name or in the remarks and can be linked later.`, `${plan.noDev} naziva uređaja nema u spisku; čuvaju se kao namena / naziv ili u napomeni i mogu se kasnije povezati.`))}</div>` : ''}
        ${plan.bad.length ? `<details><summary>${esc(L3(`${plan.bad.length} 行没有正确的 IP，不导入`, `${plan.bad.length} rows without a valid IP address are not imported`, `${plan.bad.length} redova bez ispravne IP adrese se ne uvozi`))}</summary><div class="ip-badlist">${plan.bad.slice(0, 100).map(b => `<div>${b.line}: ${esc(b.text.slice(0, 80))}</div>`).join('')}</div></details>` : ''}
        <div class="hint">${esc(T('同一个 IP 已在表里时只补充和更新，不会删除表里其他的行，文件里空着的格子也不会清掉原来的内容。'))}</div></div>`;
    const ok = $('#mFoot .btn.primary'); if (ok) ok.disabled = !n;
  };
  wrap.addEventListener('change', e => {
    const t = e.target;
    if (t.id === 'ipSheet') { cur = sheets[+t.value]; g = guessIpColumns(cur.a); only = true; }
    else if (t.id === 'ipHead') g = guessIpColumns(cur.a, +t.value);
    else if (t.id === 'ipOnly') only = t.checked;
    else if (t.dataset.col !== undefined) {
      const v = t.value; if (v && v !== IP_NOTE && v !== '备注') g.map = g.map.map(m => m === v ? IP_NOTE : m);
      g.map[+t.dataset.col] = v;
    } else return;
    const top = $('.ip-map', wrap)?.scrollTop, id = t.id, col = t.dataset.col; draw(); const box = $('.ip-map', wrap); if (box) box.scrollTop = top || 0;
    (id ? $('#' + id, wrap) : $(`[data-col="${col}"]`, wrap))?.focus({ preventScroll: true });
  });
  openModal({
    title: T('导入 IP 表'), body: wrap, wide: true, onOpen: () => setTimeout(draw, 0),
    buttons: [{ label: '取消' }, { label: '导入', primary: true, onClick: () => {
      applyIpRows(plan.add, plan.change, '导入 IP 表'); UI.ips = { q: '', f: {}, sort: null }; go('ips'); toast(T('已导入，记得点“保存”'));
    } }],
  });
}
/* ---------- addresses already written into device names ---------- */
function pickIpsFromDevices() {
  const have = new Set(rows('ips').map(r => ipKey(r['IP 地址']))), groups = new Map();
  for (const d of rows('devices')) {
    const n = str(d['设备名']);
    for (const x of new Set((n + ' ' + str(d['别名'])).match(/(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])/g) || [])) {
      const ip = normIp(x); if (!ip || have.has(ip)) continue; have.add(ip);
      const k = ip.split('.').slice(0, 2).join('.') + '.x.x'; if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push({ 'IP 地址': ip, '对应设备': n, '用途 / 名称': n.split('/').pop().replace(x, '').replace(/^[\s\-_()（）]+|[\s\-_()（）]+$/g, ''), '区域': str(d['区域']), '位置': str(d['柜号']) });
    }
  }
  if (!groups.size) { toast(T('设备清单里没有新的 IP 地址。')); return; }
  const wrap = document.createElement('div'); wrap.dataset.raw = '1';
  const keys = [...groups.keys()].sort(coll.compare), any192 = keys.some(k => k.startsWith('192.'));
  wrap.innerHTML = `<div>${esc(T('这些 IP 写在设备名或别名里，还不在 IP 地址表。要加入哪些网段？'))}</div>` + keys.map(k => `<label class="ip-only"><input type="checkbox" value="${k}"${!any192 || k.startsWith('192.') ? ' checked' : ''}> <span class="mono">${k}</span> (${groups.get(k).length})</label>`).join('');
  openModal({
    title: T('从设备清单提取 IP'), body: wrap, buttons: [{ label: '取消' }, { label: '添加', primary: true, onClick: () => {
      const add = $$('input:checked', wrap).flatMap(c => groups.get(c.value)).sort((a, b) => ipNum(a['IP 地址']) - ipNum(b['IP 地址']));
      if (!add.length) return false;
      applyIpRows(add, [], '从设备清单提取 IP'); toast(T('已添加，记得点“保存”'));
    } }],
  });
}
async function ipTemplate() {
  await loadScript('lib/xlsx.full.min.js');
  const C = IP_COLS.filter(c => c !== '检查'), wb = XLSX.utils.book_new(), ws = XLSX.utils.aoa_to_sheet([C.map(T)]);
  ws['!cols'] = [18, 34, 26, 22, 22, 16, 16, 20, 12, 40].map(wch => ({ wch }));
  XLSX.utils.book_append_sheet(wb, ws, T('IP 地址表').slice(0, 31));
  await offerDownload(L3('IP地址表_模板.xlsx', 'IP_address_table_template.xlsx', 'IP_adrese_sablon.xlsx'), new Blob([XLSX.write(wb, { type: 'array', bookType: 'xlsx' })], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }));
}
const ipToolbar = () => ['ip-import:导入 IP 表', 'ip-pick:从设备清单提取', 'ip-tpl:下载空模板'].map(x => { const [id, t] = x.split(':'); return `<button class="btn sm" id="${id}" type="button">${t}</button>`; }).join('');
function bindIpToolbar() {
  $('#ip-import').onclick = () => $('#fileImportIp').click(); $('#ip-pick').onclick = pickIpsFromDevices; $('#ip-tpl').onclick = ipTemplate;
  $('#fileImportIp').onchange = e => { const f = e.target.files[0]; e.target.value = ''; if (f) importIpFile(f); };
}
