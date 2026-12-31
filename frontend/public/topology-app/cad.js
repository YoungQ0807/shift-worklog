'use strict';
/* ===== CAD (DXF) export in the style of the reference drawing set =====
   One DXF: model space holds the overview sheet + one port-level sheet per area, side by side;
   each sheet also has its own paper-space layout (tabs 01-总览, 02-破碎 …) taken from the template.
   Text can be Chinese, English or both; arrow labels, brackets and boxes carry hyperlinks to named views
   (one per sheet and one per device), so Ctrl+click jumps to the other end. */
const CAD_LAYOUT_OF_AREA = {
  '一车间-碎矿区域': '02-破碎', '一车间-中间矿仓': '03-中间矿仓', '一车间-磨矿车间': '04-磨矿', '一车间-浮选车间': '05-浮选',
  '一车间-铜精矿泵房': '06-铜精矿', '一车间-压滤车间': '07-脱水', '二车间-破碎配电室': '08-二车间破碎', '二车间-磨矿配电室': '09-二车间磨矿',
  '二车间-浮选配电室': '10-二车间浮选', '二车间-尾矿配电室': '11-二车间脱水',
};
const CAD_TYPE_LABEL = { 'ODF': 'ODF', '交换机': 'Switch', '光纤收发器': 'OEC', 'PLC': 'PLC' };
const CAD_RANK = { 'ODF': 0, '交换机': 1, '光纤收发器': 2, '视频光端机': 3, 'PLC': 4 };
const CAD_KIND_LAYER = { fiber: '光纤', copper: '网线', pn: 'PROFINET', outdoor: '室外光缆' };
const CAD_KIND_LT = { fiber: 'OPT', copper: 'STP', pn: 'PN', outdoor: 'OPT' };
// fixed phrases on the drawings
const CAD_EN = {
  '整架光缆去向': 'Whole-rack cable to', '同根光缆': 'Same cable', '网络拓扑图（端口级）': 'Network Topology (Port Level)',
  '配线架未对应': 'No panel match', '未找到跨区光缆': 'No inter-area cable found', '（同上）': '(see above)', '总图': 'Master plan',
  '各车间 / 配电室 跨区光缆总览': 'Workshops / Substations · Inter-area Fibre Overview', '芯': 'cores', '图纸目录': 'Drawing index',
  '跳转到': 'Go to', '未记录': 'not recorded',
  // legend / notes / title block
  '图例': 'Legend', '说明': 'Notes', '光纤跳线': 'Fiber patch cord', '室外光缆（粗）': 'Outdoor fiber cable (thick)', '网线': 'Ethernet cable',
  'PROFINET（PLC 口）': 'PROFINET (PLC port)', '红色 = 待核实': 'Red = to verify', '浅灰 = 未在用（不亮灯）': 'Light grey = not in use (no link light)',
  '中断点：线在此断开，箭头旁注明对端设备、端口和线缆编号': 'Break point: the line stops here; the arrow names the far-end device, port and cable ID',
  '终端：线接到现场设备（PLC、摄像头等），端口未记录': 'Terminal: line goes to a field device (PLC, camera …); port not recorded',
  '灰色端口 = 空闲（表中没有连线）': 'Grey port = free (no connection in the table)',
  '设备按机柜竖向排列（ODF→交换机→收发器→PLC，各类按序号从上到下），端口 01 对齐。': 'Devices are stacked per cabinet (ODF → switch → transceiver → PLC, each by number, top to bottom); port 01 aligned.',
  '现场连线从设备下方引出：同柜上下相邻设备画实线（走柜体右侧），其余用箭头标注；出区光缆（远端）放在设备上方。': 'Connections leave below the device: neighbouring devices in one cabinet are joined by solid lines (along the right side), all others are marked with arrows; outgoing cables (far end) are drawn above the device.',
  '柜体上方 = 出柜光缆（ODF 后面），括号内为同一根光缆，括号上写去向；箭头旁为对端芯号和线缆编号。': 'Above a device = cables leaving the cabinet (rear of ODF); a bracket groups one cable and names its destination; next to each arrow: far-end core and cable ID.',
  '线缆编号与《端口级拓扑数据表》连接表一致，可按编号在表中查到两端和备注。': 'Cable IDs match the connection sheet of the port-level workbook; look up both ends and remarks by ID.',
  '端口数按表中记录推算（ODF 取 12/24 芯，交换机取常见口数），以现场为准。': 'Port counts are inferred from the records (ODF 12/24 cores, common switch sizes); the site is authoritative.',
  '图名': 'Title', '区域': 'Area', '数据来源': 'Source', '日期': 'Date', '范围': 'Scope',
  '端口级拓扑数据表.xlsx（连接表 / 设备清单）': 'Port-level topology workbook (connections / devices)',
  '端口级拓扑数据表.xlsx（连接表 / 光缆去向）': 'Port-level topology workbook (connections / fibre routes)',
  '跨区光缆（两端配线架已对应）': 'Inter-area cable (both patch panels matched)', '红色 = 推断 / 待核实': 'Red = inferred / to verify',
  '虚线 = 只在光缆总图上有，配线架未对应': 'Dashed = only in the fibre master plan, no patch panel match', '浅灰虚线 = 光缆未接 / 未使用': 'Light grey dashed = cable not connected / unused',
  '车间 / 配电室（粗框）': 'Workshop / substation (thick frame)', '其他站点（细框）': 'Other site (thin frame)',
  '线左端 = 本侧配线架，线右端 = 对端配线架；线上为用途 / 芯数；各芯的端口级接法见各区域图。': 'Left end = local patch panel, right end = far patch panel; text on the line = use / cores; see the area sheets for per-core connections.',
  '“总图”指《光缆总图》里的区域级走向（芯数）；没有标“总图”的取自主表 / 二车间表的配线架记录。': '“Master plan” = area-level route from the fibre master plan (cores); unmarked lines come from the patch panel records.',
  '一车间磨矿 → 各区跨区光缆总览': 'Workshop 1 Grinding → inter-area fibre overview', '一车间 6 区 + 二车间 4 配电室 + 外部站点': 'Workshop 1 (6 areas) + Workshop 2 (4 substations) + external sites',
  '按住 Ctrl 点箭头文字、括号或方框，可跳到对端设备或对应图纸；“视图管理器”里每台设备都有命名视图。': 'Ctrl+click an arrow label, bracket or box to jump to the far-end device or sheet; every device also has a named view (View Manager).',
};
let CADMODE = 'bi'; // 'zh' | 'en' (foreign language only) | 'bi' (Chinese + foreign language)
let CADLANG = 'en'; // the foreign language: 'en' | 'sr'
const CAD_MODES = { zh: ['zh', 'en'], en: ['en', 'en'], bi: ['bi', 'en'], sr: ['en', 'sr'], bisr: ['bi', 'sr'] };
const cadTx = zh => (CADLANG === 'sr' ? CAD_SR[zh] : '') || CAD_EN[zh];
const fx = zh => CADMODE === 'zh' ? zh : CADMODE === 'en' ? (cadTx(zh) || zh) : (cadTx(zh) ? zh + ' ' + cadTx(zh) : zh);
const cadNeedsEn = s => HAS_CJK.test(str(s).replace(/\d+(\/\d+)?口/g, '').replace(/\d+#柜/g, '').replace(/[？]/g, ''));
function nm(s) {
  s = str(s); if (CADMODE === 'zh' || !cadNeedsEn(s)) return CADMODE === 'en' ? (enName(s, false, CADLANG).full ? enName(s, false, CADLANG).text : s) : s;
  if (CADMODE === 'en') { const e = enName(s, false, CADLANG); return e.full ? e.text : s; }
  const e = enName(s, true, CADLANG); return e.full ? s + ' / ' + e.text.replace(/^→\s*/, '') : s;
}
function enOf(s) { const e = enName(s, false, CADLANG); return e.full ? e.text : ''; }

/* text width estimate for the CN (simsun) style */
// sorted numbers, “~” only for consecutive ones: Grinding-FOUT-001~004、007 (a gap belongs to another pair of devices)
function cadIdRange(ids) {
  const runs = [];
  for (const id of ids) {
    const m = id.match(/^(.*?)(\d+)$/), p = m ? m[1] : id, n = m ? +m[2] : NaN, last = runs[runs.length - 1];
    if (last && last.p === p && n === last.n + 1) { last.n = n; last.to = m[2]; } else runs.push({ p, n, from: m ? m[2] : '', to: m ? m[2] : '' });
  }
  const s = runs.map((r, i) => (i && runs[i - 1].p === r.p ? '' : r.p) + r.from + (r.to !== r.from ? '~' + r.to : '')).join('、');
  return s.length <= 45 ? s : ids[0] + ' … ' + ids[ids.length - 1]; // the overview has a fixed width between two areas
}
function cadTextW(s, h) { let w = 0; for (const ch of String(s)) w += /[\u0000-ÿ]/.test(ch) ? 0.55 : 1.0; return w * h; }
// generous width, for placing a second text right after a first one
function cadTextWide(s, h) { let w = 0; for (const ch of String(s)) w += ch.charCodeAt(0) < 256 ? 0.7 : 1.45; return w * h; }
const fmt = n => { const r = Math.round(n * 1000) / 1000; return Object.is(r, -0) ? '0.0' : (Number.isInteger(r) ? r.toFixed(1) : String(r)); };
const cadViewName = s => str(s).replace(/[<>/\\":;?*|,=`]/g, '_').slice(0, 250);
const cadLink = (view, label) => {
  if (!view) return null;
  const zh = '跳转：' + str(label).split('/').join(' / '), en = cadTx('跳转到') + ': ' + (enOf(label) || label).split('/').join(' / ');
  return { view, desc: CADMODE === 'zh' ? zh : CADMODE === 'en' ? en : zh + ' | ' + en };
};

/* ---------- entity collector (sheet-local coordinates, shifted when emitted) ---------- */
function CadSheet() { this.E = []; this.views = []; }
CadSheet.prototype = {
  text(layer, x, y, h, text, o = {}) { this.E.push({ t: 'TEXT', layer, x, y, h, text: String(text), rot: o.rot || 0, ha: o.ha || 0, va: o.va ?? 1, color: o.color, link: o.link }); },
  // Chinese line with a smaller English line below (bi), or just one language
  text2(layer, x, y, h, zh, en, o = {}) {
    if (CADMODE === 'zh' || !en || en === zh) { this.text(layer, x, y, h, zh, o); return 0; }
    if (CADMODE === 'en') { this.text(layer, x, y, h, en, o); return 0; }
    const h2 = o.h2 || h * 0.62; this.text(layer, x, y, h, zh, o); this.text(layer, x, y - (o.gap || h * 0.95), h2, en, { ...o, color: o.color ?? 8 }); return 1;
  },
  pl(layer, pts, o = {}) { this.E.push({ t: 'LWPOLYLINE', layer, pts, closed: !!o.closed, lw: o.lw, lt: o.lt, color: o.color, link: o.link }); },
  rect(layer, x0, y0, x1, y1, o = {}) { this.pl(layer, [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], { ...o, closed: true }); },
  line(layer, a, b, o = {}) { this.E.push({ t: 'LINE', layer, a, b, lw: o.lw, lt: o.lt, color: o.color, link: o.link }); },
  circle(layer, c, r, o = {}) { this.E.push({ t: 'CIRCLE', layer, c, r, color: o.color, lw: o.lw, link: o.link }); },
  hatch(layer, pts, o = {}) { this.E.push({ t: 'HATCH', layer, pts, color: o.color, link: o.link }); },
  arrow(layer, x, y, dir, link) { this.hatch(layer, [[x - 0.84, y], [x + 0.84, y], [x, y + dir * 1.92]], { link }); },
  view(name, x, y, w, h) { this.views.push({ name, x, y, w, h }); },
  stamp(list, ox, oy, rep, views) {
    for (const s of list) {
      const e = JSON.parse(JSON.stringify(s));
      const mv = p => [p[0] + ox, p[1] + oy];
      if (e.t === 'TEXT') { e.x += ox; e.y += oy; if (rep) for (const k in rep) e.text = e.text.split(k).join(rep[k]); }
      if (e.pts) e.pts = e.pts.map(mv);
      if (e.a) { e.a = mv(e.a); e.b = mv(e.b); }
      if (e.c) e.c = mv(e.c);
      this.E.push(e);
    }
    for (const v of views || []) this.views.push({ ...v, x: v.x + ox, y: v.y + oy });
  },
  // legend / notes / title block from the reference, in the chosen language
  stampText(list, ox, oy, values) {
    const out = [];
    // bilingual notes need more room: spread the note lines and put the English under each
    const notes = list.filter(s => s.t === 'TEXT' && s.h === 2.3 && !s.hint).sort((a, b) => b.y - a.y);
    const noteY = new Map(); if (CADMODE === 'bi' && notes.length) notes.forEach((s, k) => noteY.set(s, notes[0].y - 9 * k));
    for (const s of list) {
      if (s.t !== 'TEXT') { out.push(s); continue; }
      let zh = s.text, en = cadTx(zh) || '';
      if (values && values[zh]) { const v = values[zh]; zh = v.zh; en = v.en; }
      if (CADMODE === 'zh' || !en) { out.push({ ...s, text: zh }); continue; }
      if (CADMODE === 'en') { out.push({ ...s, text: en }); continue; }
      if (s.h === 2.3) { const y = noteY.has(s) ? noteY.get(s) : s.y; out.push({ ...s, text: zh, y }, { ...s, text: en, y: y - 3.4, h: 1.9, color: 8 }); }        // notes: English line below
      else if (values && s.x > -150 && s.h === 3.0) { out.push({ ...s, text: zh, y: s.y + 0.9 }, { ...s, text: en, y: s.y - 2.0, h: 1.8, color: 8 }); } // title-block value: two lines in the cell
      else out.push({ ...s, text: zh }, { ...s, text: en, x: s.x + cadTextWide(zh, s.h) + 2.5, h: s.h * 0.72, color: 8 }); // headings / legend / labels: inline
    }
    this.stamp(out, ox, oy);
  },
};

/* ---------- link classification ---------- */
function cadKind(l) {
  const t = str(l['线缆类型']);
  if (t.includes('室外光缆') || t.includes('光缆（柜间）') || t.includes('光缆(柜间)')) return 'outdoor';
  const plcPort = p => /^X\d+P\d+/i.test(str(p).trim());
  const a = dev(l['A端设备']), b = dev(l['B端设备']);
  if (plcPort(l['A端端口']) || plcPort(l['B端端口']) || (a && b && a['类型'] === 'PLC' && b['类型'] === 'PLC' && a['柜号'] && b['柜号'])) return 'pn';
  return cableKind(t) === 'fiber' ? 'fiber' : 'copper';
}
function cadLayer(l, kind) { const s = str(l['状态']); return s === '待核实' ? '待核实' : s === '未在用' ? '未在用' : CAD_KIND_LAYER[kind]; }
function cadLw(kind) { return kind === 'outdoor' ? 50 : 30; }
function cadTermName(d) { const n = str(d['设备名']); const parts = n.split('/'); return parts.length > 1 ? parts.slice(1).join('/') : n; }
function cadRelName(other, from) {
  if (!other) return '';
  if (other['区域'] === from['区域']) {
    if (str(other['柜号']) && other['柜号'] === from['柜号']) return shortName(other);
    if (str(other['柜号'])) return other['柜号'] + '/' + shortName(other);
    return cadTermName(other);
  }
  return str(other['设备名']);
}
let CAD_DRAWN = new Set();     // lc(device name) of devices that get a box (and a named view)
let CAD_SHEETVIEW = new Map(); // area -> sheet view name
// view names as in the reference: <sheet>_<cabinet>_<device>[_<port>]
const cadDevView = d => cadViewName(CAD_SHEETVIEW.get(d['区域']) + '_' + d['柜号'] + '_' + shortName(d));
const devLink = d => d && CAD_DRAWN.has(lc(d['设备名'])) ? cadLink(cadDevView(d), str(d['设备名'])) : null;
const portLink = (d, port) => {
  if (!d || !CAD_DRAWN.has(lc(d['设备名']))) return null;
  const a = portAtoms(port)[0];
  if (!a) return devLink(d);
  return { ...cadLink(cadDevView(d) + '_' + cadViewName(a), str(d['设备名']) + ' ' + a), fallback: cadDevView(d) };
};
const areaLink = a => a && CAD_SHEETVIEW.has(a) ? cadLink(CAD_SHEETVIEW.get(a), a) : null;

/* ---------- device panel (ports laid out like the reference) ---------- */
function cadPanel(d) {
  const slots = panelPortRows(d);
  const rows = slots.length ? slots : [{label:'',slots:0,list:[]}];
  const unit = Math.max(6.8,...rows.flatMap(row=>row.list.map(p=>cadTextW(panelLabel(p.label,CADMODE==='en'),1.4)+2.6)));
  const drawing = rows.map(row=>({
    suffix: row.label==='上排' ? (CADMODE==='en'?(CADLANG==='sr'?'G':'Up'):'上') : row.label==='下排' ? (CADMODE==='en'?(CADLANG==='sr'?'D':'Dn'):'下') : '',
    list: row.list.map(p=>({atom:p.atom,label:panelLabel(p.label,CADMODE==='en'),dx:26+p.slot*unit,w:unit-0.8})),
  }));
  const width = Math.max(0,...rows.map(r=>r.slots))*unit;
  return {rows:drawing,w:28+width,h:7+6*(rows.length-1)};
}
function cadResolveArea(txt) {
  const am = aliasMap(); const t = str(txt).trim();
  const d = dev(t.split(/\s+/)[0]); if (d && d['区域']) return d['区域'];
  if (am.has(lc(t)) && S.idx.areas.includes(am.get(lc(t)))) return am.get(lc(t));
  const k = [...am.keys()].filter(k => k.length >= 2).sort((a, b) => b.length - a.length).find(k => lc(t).startsWith(k));
  return k && S.idx.areas.includes(am.get(k)) ? am.get(k) : null;
}

/* ---------- one area sheet ---------- */
function cadAreaSheet(area) {
  const S1 = new CadSheet();
  const D = rows('devices').filter(d => d['区域'] === area);
  const cabNames = []; const byCab = new Map();
  for (const d of D) { const c = str(d['柜号']); if (!c) continue; if (!byCab.has(c)) { byCab.set(c, []); cabNames.push(c); } byCab.get(c).push(d); }
  const numOf = d => { const m = shortName(d).match(/^(\d+)#/); return m ? +m[1] : 999; };
  const devInfo = new Map();
  for (const c of cabNames) {
    const list = byCab.get(c).sort((a, b) => (CAD_RANK[a['类型']] ?? 9) - (CAD_RANK[b['类型']] ?? 9) || numOf(a) - numOf(b) || coll.compare(shortName(a), shortName(b)));
    byCab.set(c, list);
    list.forEach((d, i) => devInfo.set(lc(d['设备名']), { d, cab: c, idx: i, panel: cadPanel(d), up: [], down: [], marks: [], routesOut: [], routesIn: [], unrec: 0 }));
  }
  const routes = [];
  for (const l of rows('links')) {
    const ends = ['A', 'B'].map(s => ({ s, name: str(l[s + '端设备']), port: str(l[s + '端端口']), d: dev(l[s + '端设备']) }));
    if (!ends.some(e => e.d && e.d['区域'] === area)) continue;
    const kind = cadKind(l), layer = cadLayer(l, kind);
    const iA = devInfo.get(lc(ends[0].name)), iB = devInfo.get(lc(ends[1].name));
    if (iA && iB && kind !== 'outdoor' && iA.cab === iB.cab && Math.abs(iA.idx - iB.idx) === 1) {
      const [up, lo] = iA.idx < iB.idx ? [[iA, ends[0]], [iB, ends[1]]] : [[iB, ends[1]], [iA, ends[0]]];
      const r = { l, kind, layer, from: up, to: lo }; routes.push(r); up[0].routesOut.push(r); lo[0].routesIn.push(r);
      continue;
    }
    const pend = l['状态'] === '待核实' ? '？？' : '';
    ends.forEach((e, k) => {
      const info = devInfo.get(lc(e.name)); if (!info) return;
      const o = ends[1 - k];
      const item = { l, kind, layer, port: e.port, id: str(l['线缆编号']), link: portLink(o.d, o.port), glink: devLink(o.d) };
      if (kind === 'outdoor') {
        const term = o.d && !str(o.d['柜号']);
        item.label = o.port && o.port !== '未记录' ? o.port : fx('未记录');
        item.groupKey = o.d ? o.d['设备名'] : o.name;
        item.group = o.d ? (term ? '→ ' + nm(cadTermName(o.d)) : fx('同根光缆') + ' → ' + nm(o.d['设备名'])) : '→ ' + nm(o.name);
        info.up.push(item);
      } else if (o.d && !str(o.d['柜号']) && o.d['区域'] === area) {
        item.term = true; item.link = null; item.label = nm(cadTermName(o.d)) + pend; info.down.push(item);
      } else {
        item.label = nm('→ ' + (o.d ? cadRelName(o.d, info.d) : o.name) + ' ' + o.port) + pend; info.down.push(item);
      }
    });
  }
  for (const [, info] of devInfo) {
    const f = portFlags(info.d['备注']);
    for (const p in f) if (/[？?]{2}/.test(f[p]) && !linksAtPort(info.d['设备名'], p).length) info.marks.push(p);
  }
  const rackRows = new Map();
  for (const r of rows('routes')) {
    if (!str(r['层级']).startsWith('配线架')) continue;
    const nmx = str(r['起点']).trim().split(/\s+/)[0];
    const info = devInfo.get(lc(nmx)); if (!info) continue;
    if (!rackRows.has(info)) rackRows.set(info, []);
    if (!rackRows.get(info).some(x => str(x['终点']).trim() === str(r['终点']).trim())) rackRows.get(info).push(r);
  }

  const cabBoxes = [];
  for (const c of cabNames) {
    const list = byCab.get(c); const G = new CadSheet();
    const X = 6; let y = -8; let maxRight = 0; let nRoutes = 0;
    const placed = [];
    for (const d of list) {
      const info = devInfo.get(lc(d['设备名']));
      const P = info.panel;
      const portPos = new Map();
      P.rows.forEach((r, ri) => r.list.forEach(p => portPos.set(p.atom, { cx: X + p.dx + p.w / 2, ri })));
      info.portPos = portPos;
      const stubX = port => {
        const at = portAtoms(port).map(a => portPos.get(a)).filter(Boolean);
        if (at.length >= 2) return { x: (at[0].cx + at[1].cx) / 2, pair: [at[0].cx, at[1].cx], ri: at[0].ri };
        if (at.length === 1) return { x: at[0].cx, ri: at[0].ri };
        const k = info.unrec++; return { x: X + 20 - 3 * k, ri: -1 };
      };
      for (const it of info.up) it.pos = stubX(it.port);
      for (const it of info.down) it.pos = stubX(it.port);
      for (const r of info.routesOut) r.fromPos = stubX(r.from[1].port);
      for (const r of info.routesIn) r.toPos = stubX(r.to[1].port);
      const yTop0 = y;
      // ---- up zone ----
      for (const r of rackRows.get(info) || []) {
        y -= 5.8; const lay = r['状态'] === '待核实' ? '待核实' : '室外光缆';
        const lk = areaLink(cadResolveArea(r['终点']));
        G.line(lay, [X, y], [X + 6, y], { lw: 50, link: lk }); G.arrow(lay, X + 6, y, 1, lk);
        G.text(lay, X + 9, y - 1.2, 2.2, fx('整架光缆去向') + ' → ' + nm(str(r['终点'])), { link: lk });
      }
      let devTop;
      if (info.up.length) {
        const groups = new Map();
        for (const it of info.up) { if (!groups.has(it.groupKey)) groups.set(it.groupKey, []); groups.get(it.groupKey).push(it); }
        const gl = [...groups.values()].map(items => { const xs = items.map(i => i.pos.x); const a = Math.min(...xs) - 2, b = Math.max(...xs) + 2; const name = items[0].group; return { name, items, a, b, end: Math.max(b, a + cadTextW(name, 2.2)), link: items[0].glink }; }).sort((p, q) => p.a - q.a);
        const levels = [];
        for (const g of gl) { let lv = levels.findIndex(e => e < g.a - 2); if (lv < 0) { lv = levels.length; levels.push(-Infinity); } levels[lv] = g.end; g.lv = lv; }
        const nL = levels.length;
        const maxLab = Math.max(...info.up.map(it => Math.max(cadTextW(it.label, 1.6), cadTextW(it.id, 1.2))), 3);
        const bracketBottom = y - 8.2 - 6 * (nL - 1) - 2;
        const tip = bracketBottom - 2.5 - maxLab;
        devTop = tip - 7.4;
        for (const g of gl) {
          const yb = y - 8.2 - 6 * (nL - 1 - g.lv);
          G.pl('中断点', [[g.a, yb - 2], [g.a, yb], [g.b, yb], [g.b, yb - 2]], { link: g.link });
          G.text('文字', g.a, yb + 1, 2.2, g.name, { link: g.link });
        }
      } else devTop = y - 6;
      const top = devTop, bottom = devTop - P.h;
      info.top = top; info.bottom = bottom;
      G.rect('设备', X, bottom, X + P.w, top);
      G.text('文字', X + 1.5, top - 3, 2.3, shortName(d));
      const tl = CAD_TYPE_LABEL[d['类型']] || nm(str(d['类型']));
      G.text('文字', X + 1.5, top - 6.1, 1.5, tl, { color: 8 });
      maxRight = Math.max(maxRight, X + P.w);
      P.rows.forEach((r, ri) => {
        const pt = top - 1 - 6 * ri, pb = pt - 5;
        if (r.suffix && P.rows.length > 1) G.text('文字', X + 14, pb + 0.6, 1.2, r.suffix, { color: 8 });
        for (const p of r.list) {
          const x0 = X + p.dx, x1 = x0 + p.w;
          G.rect('设备', x0, pb, x1, pt);
          G.text('文字', (x0 + x1) / 2, pt - 2.5, 1.4, p.label, { ha: 1, va: 2 });
          if (!linksAtPort(d['设备名'], p.atom).length) G.hatch('空闲端口', [[x0, pb], [x1, pb], [x1, pt], [x0, pt]], { color: 9 });
        }
      });
      const rowTop = ri => ri < 0 ? top : top - 1 - 6 * ri;
      const rowBot = ri => ri < 0 ? bottom : top - 6 - 6 * ri;
      for (const it of info.up) {
        const { x, pair, ri } = it.pos; let y0 = rowTop(ri);
        if (pair) { pair.forEach(px => G.line('设备', [px, y0], [px, y0 + 2])); G.line('设备', [pair[0], y0 + 2], [pair[1], y0 + 2]); y0 += 2; }
        const yE = rowTop(ri) + 6;
        G.pl(it.layer, [[x, y0], [x, yE]], { lw: 50, lt: 'OPT', link: it.link });
        G.arrow(it.layer, x, yE, 1, it.link);
        G.text(it.layer, x + 2, yE + 2.4, 1.6, it.label, { rot: 90, link: it.link });
        G.text(it.layer, x - 0.35, yE + 2.4, 1.2, it.id, { rot: 90, color: 8, link: it.link });
      }
      let maxDown = 0;
      for (const it of info.down) {
        const { x, pair, ri } = it.pos; let y0 = rowBot(ri);
        if (pair) { pair.forEach(px => G.line('设备', [px, y0], [px, y0 - 2])); G.line('设备', [pair[0], y0 - 2], [pair[1], y0 - 2]); y0 -= 2; }
        const yE = rowBot(ri) - 7;
        G.pl(it.layer, [[x, y0], [x, yE]], { lw: cadLw(it.kind), lt: CAD_KIND_LT[it.kind], link: it.link });
        if (it.term) {
          G.circle(it.layer, [x, yE - 0.9], 0.9);
          G.text(it.layer, x + 2, yE - 2.2, 1.6, it.label, { rot: 90, ha: 2 });
          G.text(it.layer, x - 0.35, yE - 2.2, 1.2, it.id, { rot: 90, ha: 2, color: 8 });
          maxDown = Math.max(maxDown, bottom - (yE - 2.2 - Math.max(cadTextW(it.label, 1.6), cadTextW(it.id, 1.2))));
        } else {
          G.arrow(it.layer, x, yE, -1, it.link);
          G.text(it.layer, x + 2, yE - 2.4, 1.6, it.label, { rot: 90, ha: 2, link: it.link });
          G.text(it.layer, x - 0.35, yE - 2.4, 1.2, it.id, { rot: 90, ha: 2, color: 8, link: it.link });
          maxDown = Math.max(maxDown, bottom - (yE - 2.4 - Math.max(cadTextW(it.label, 1.6), cadTextW(it.id, 1.2))));
        }
      }
      for (const p of info.marks) {
        const pp = portPos.get(p); if (!pp) continue; const y0 = rowBot(pp.ri);
        G.pl('待核对', [[pp.cx, y0], [pp.cx, y0 - 3]], { lw: 25, lt: 'CONTINUOUS' });
        G.text('待核对', pp.cx + 1, y0 - 3.4, 2.0, '？？', { rot: 90, ha: 2 });
        maxDown = Math.max(maxDown, bottom - (y0 - 3.4 - 4));
      }
      // room for the cable numbers written along the lines inside the cabinet
      for (const [r, pos] of [...info.routesOut.map(r => [r, r.fromPos]), ...info.routesIn.map(r => [r, r.toPos])])
        maxDown = Math.max(maxDown, bottom - (rowBot(pos.ri) - (pos.pair ? 3.5 : 1.5) - cadTextW(str(r.l['线缆编号']), 1.2)) - 2.5);
      let low = bottom - maxDown - 2.5;
      info.routesOut.forEach((r, k) => { r.laneA = low - 3 * k; });
      if (info.routesOut.length) low -= 3 * info.routesOut.length;
      info.routesIn.forEach((r, k) => { r.laneB = low - 3 * k; });
      if (info.routesIn.length) low -= 3 * info.routesIn.length;
      info.low = low;
      // named views like the reference: the device, and each connected port (262 × 149.7, centred just below the box top)
      const VW = 262, VH = 149.714, vcy = top - 11.5;
      G.view(cadDevView(d), X + P.w / 2 - VW / 2, vcy + VH / 2, VW, VH);
      for (const [atom, pp] of portPos) if (linksAtPort(d['设备名'], atom).length) G.view(cadDevView(d) + '_' + cadViewName(atom), pp.cx - VW / 2, vcy + VH / 2, VW, VH);
      placed.push(info);
      y = low - 6;
    }
    const chBase = maxRight + 5;
    routes.filter(r => r.from[0].cab === c).forEach((r, k) => {
      nRoutes++;
      const a = r.fromPos, b = r.toPos, A = r.from[0], B = r.to[0];
      const ya = a.ri < 0 ? A.bottom : A.top - 6 - 6 * a.ri, yb = b.ri < 0 ? B.bottom : B.top - 6 - 6 * b.ri;
      let sa = ya;
      if (a.pair) { a.pair.forEach(px => G.line('设备', [px, ya], [px, ya - 2])); G.line('设备', [a.pair[0], ya - 2], [a.pair[1], ya - 2]); sa -= 2; }
      let sb = yb;
      if (b.pair) { b.pair.forEach(px => G.line('设备', [px, yb], [px, yb - 2])); G.line('设备', [b.pair[0], yb - 2], [b.pair[1], yb - 2]); sb -= 2; }
      const ch = chBase + 3 * k;
      G.pl(r.layer, [[a.x, sa], [a.x, r.laneA], [ch, r.laneA], [ch, r.laneB], [b.x, r.laneB], [b.x, sb]], { lw: cadLw(r.kind), lt: CAD_KIND_LT[r.kind] });
      const id = str(r.l['线缆编号']);
      G.text(r.layer, a.x - 0.35, sa - 1.5, 1.2, id, { rot: 90, ha: 2, color: 8, link: portLink(B.d, r.to[1].port) });
      G.text(r.layer, b.x - 0.35, sb - 1.5, 1.2, id, { rot: 90, ha: 2, color: 8, link: portLink(A.d, r.from[1].port) });
    });
    const last = placed[placed.length - 1];
    const right = maxRight + Math.max(15, 5 + 3 * Math.max(0, nRoutes - 1) + 10);
    const bottomY = (last ? last.low + 2.5 : -20) - 8;
    G.pl('柜体', [[0, bottomY], [right, bottomY], [right, 0], [0, 0]], { closed: true, lw: 50 });
    // cabinet title, with English after it
    const cEn = enOf(c);
    if (CADMODE === 'en' && cEn) G.text('文字', 2, -5.5, 3.5, cEn);
    else { G.text('文字', 2, -5.5, 3.5, c); if (CADMODE === 'bi' && cEn && cadNeedsEn(c)) G.text('文字', 2 + cadTextWide(c, 3.5) + 2.5, -5.5, 2.2, cEn, { color: 8 }); }
    cabBoxes.push({ G, w: right, h: -bottomY, name: c });
  }
  const limit = Math.max(0, ...cabBoxes.map(b => b.h));
  const cols = []; let cur = null;
  for (const b of cabBoxes) {
    if (!cur || cur.h + 20 + b.h > limit + 0.01) { cur = { items: [], h: -20, w: 0 }; cols.push(cur); }
    b.oy = -(cur.h + 20); cur.items.push(b); cur.h += 20 + b.h; cur.w = Math.max(cur.w, b.w);
  }
  let x = 20, bottomAll = -40, rightAll = 20;
  for (const col of cols) {
    for (const b of col.items) { S1.stamp(b.G.E, x, b.oy, null, b.G.views); bottomAll = Math.min(bottomAll, b.oy - b.h); }
    rightAll = x + col.w; x += col.w + 30;
  }
  const W = Math.max(440, Math.round((rightAll + 20.4) * 10) / 10);
  const titleZh = area + ' 网络拓扑图（端口级）';
  const titleEn = (enOf(area) || area) + ' · ' + cadTx('网络拓扑图（端口级）');
  const ovLink = cadLink('01-总览', '01-总览');
  S1.text2('文字', 10, 24, 7, titleZh, titleEn, { h2: 4, gap: 7.5, link: ovLink });
  const biShift = CADMODE === 'bi' ? 18 : 0;
  S1.stampText(CAD_STAMPS.area.left.concat(cadHintStamp(-87.2)), 0, bottomAll);
  S1.stampText(CAD_STAMPS.area.right, W, bottomAll - biShift, { '{TITLE}': { zh: titleZh, en: titleEn }, '{AREA}': { zh: area, en: enOf(area) }, '{DATE}': { zh: cadDate(), en: '' } });
  S1.stamp(cadCodeStamp(184.6, CADMODE === 'bi' ? -78 : -57.5), 0, bottomAll);
  const minRel = Math.min(...CAD_STAMPS.area.left.concat(CAD_STAMPS.area.right).map(cadMinY)) - biShift;
  const bottom = bottomAll + minRel;
  S1.pl('图框', [[0, bottom], [W, bottom], [W, 40], [0, 40]], { closed: true, lw: 70 });
  S1.view(CAD_SHEETVIEW.get(area), 0, 40, W, 40 - bottom);
  return { S: S1, W, bottom, layout: CAD_LAYOUT_OF_AREA[area], area };
}
// what the codes in the cable numbers mean (only for registers numbered that way), between the notes and the title block
function cadCodeStamp(x, y) {
  const N = S.state.cableNaming; if (!N) return [];
  const say = (zh, en, sr) => { const f = CADLANG === 'sr' ? sr : en; return CADMODE === 'zh' ? zh : CADMODE === 'en' ? f : zh + ' / ' + f; };
  const text = (dx, dy, h, t) => ({ t: 'TEXT', layer: '文字', x: x + dx, y: y - dy, h, text: t, rot: 0, ha: 0, va: 1 });
  const kind = k => say(...['zh', 'en', 'sr'].map(l => kindName(k, l)));
  const area = Object.keys(N.areas).find(a => N.areas[a]), no = area && `${N.areas[area]}-${N.kinds.outdoor}-001`;
  const what = l => kindName('outdoor', l), name = enOf(area || '') || area, bi = CADMODE === 'bi', gap = bi ? 12 : 9;
  const zh = `例：${no} = ${area} · ${what('zh')} · 第 1 条`, foreign = CADLANG === 'sr' ? `Npr. ${no} = ${name} · ${what('sr')} · br. 1` : `E.g. ${no} = ${name} · ${what('en')} · no. 1`;
  // the example shrinks to stay left of the title block
  return [text(0, 0, bi ? 2.3 : 3, say('线缆编号（本厂约定）', 'Cable numbers (plant convention)', 'Oznake kablova (interno pravilo)')),
    ...(!area ? [] : bi ? [zh, foreign] : [CADMODE === 'zh' ? zh : foreign]).map((s, i) => text(0, 4.3 + 3 * i, Math.min(1.7, 65 / cadTextW(s, 1)), s)),
    ...Object.keys(KIND_LABEL).flatMap((k, i) => [text(0, gap + 4.2 * i, 2.3, N.kinds[k]), text(14, gap + 4.2 * i, 2.3, kind(k))])];
}
function cadHintStamp(y) { return [{ hint: true, t: 'TEXT', layer: '文字', x: 9.6, y, h: 2.3, text: '按住 Ctrl 点箭头文字、括号或方框，可跳到对端设备或对应图纸；“视图管理器”里每台设备都有命名视图。', rot: 0, ha: 0, va: 1 }]; }
function cadMinY(e) { if (e.t === 'TEXT') return e.y; if (e.pts) return Math.min(...e.pts.map(p => p[1])); if (e.a) return Math.min(e.a[1], e.b[1]); if (e.c) return e.c[1] - e.r; return 0; }
function cadDate() { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; }

/* ---------- overview sheet: fibre tree from 一车间磨矿 ---------- */
function cadOverviewSheet(sheetList) {
  const S1 = new CadSheet();
  const am = aliasMap();
  const areas = S.idx.areas;
  const root = areas.includes('一车间-磨矿车间') ? '一车间-磨矿车间' : areas[0];
  const devLabel = d => (str(d['柜号']) ? d['柜号'] + ' ' : '') + shortName(d);
  const aliasKeys = [...am.keys()].filter(k => k.length >= 2).sort((a, b) => b.length - a.length);
  const asTarget = a => areas.includes(a) ? { area: a } : { place: a };
  const resolvePlace = (t, loose) => {
    t = str(t).trim(); const a = am.get(lc(t)); if (a) return asTarget(a);
    if (loose) { const k = aliasKeys.find(k => lc(t).startsWith(k)); if (k) return asTarget(am.get(k)); }
    return { place: t };
  };
  const out = new Map(areas.map(a => [a, []]));
  const addEdge = (from, e) => {
    const edges=out.get(from);
    edges.push({...e,order:edges.length});
  };
  const endKey=to=>to.area?'A:'+lc(to.area).trim():'X:'+lc(to.place).trim();
  const routeDevice=value=>{
    const name=str(value).trim();
    return dev(name)||dev(name.split(/\s+/)[0]);
  };
  const compareEdges=(a,b)=>{
    if(!a.lDev||!b.lDev)return Number(!a.lDev)-Number(!b.lDev)||a.order-b.order;
    const ac=str(a.lDev['柜号']),bc=str(b.lDev['柜号']);
    return Number(!ac)-Number(!bc)||coll.compare(ac,bc)
      ||coll.compare(shortName(a.lDev),shortName(b.lDev))||a.order-b.order;
  };
  const pairs = new Map();
  for (const l of rows('links')) {
    if (cadKind(l) !== 'outdoor') continue;
    const a = dev(l['A端设备']), b = dev(l['B端设备']);
    if (!a || !b || !a['区域'] || !b['区域'] || a['区域'] === b['区域']) continue;
    for (const [x, y] of [[a, b], [b, a]]) {
      const k = x['设备名'] + '\u0001' + y['设备名'];
      if (!pairs.has(k)) pairs.set(k, { x, y, links: [] }); pairs.get(k).links.push(l);
    }
  }
  for (const [, p] of pairs) {
    const ids = p.links.map(l => str(l['线缆编号'])).filter(Boolean).sort(coll.compare);
    const core = CADMODE === 'en' ? ` (${p.links.length} ${cadTx('芯')})` : `（${p.links.length} 芯${CADMODE === 'bi' ? ' / ' + cadTx('芯') : ''}）`;
    const txt = cadIdRange(ids) + core;
    addEdge(p.x['区域'], { to: { area: p.y['区域'] }, left: devLabel(p.x), right: devLabel(p.y), text: txt, layer: p.links.some(l => l['状态'] === '待核实') ? '待核实' : '光缆', localDev: p.x['设备名'], lDev: p.x, rDev: p.y });
  }
  for (const r of rows('routes')) {
    if (!str(r['层级']).startsWith('配线架')) continue;
    const sd=routeDevice(r['起点']); if(!sd||!sd['区域'])continue;
    const endTxt=str(r['终点']).trim();const ed=routeDevice(endTxt);
    const to = r['终点对应本表区域'] ? { area: r['终点对应本表区域'] } : ed && ed['区域'] ? { area: ed['区域'] } : resolvePlace(endTxt.replace(/[？?]+$/, ''), true);
    if (to.area === sd['区域']) continue;
    const unused=/未使用/.test(endTxt);
    const ex=out.get(sd['区域']).find(e=>e.localDev===sd['设备名']&&endKey(e.to)===endKey(to)
      &&(e.layer==='未使用')===unused&&(!ed||!e.rDev||e.rDev===ed));
    const note = str(r['说明']);
    if (ex) {
      if(note&&!ex.text.includes(note))ex.text+=(ex.text?'；':'')+note;
      if(!unused&&r['状态']==='待核实')ex.layer='待核实';
      continue;
    }
    if (unused) { addEdge(sd['区域'], { to: { place: endTxt }, left: devLabel(sd), right: '', text: note, layer: '未使用', localDev: sd['设备名'], lDev: sd }); continue; }
    addEdge(sd['区域'], { to, left: devLabel(sd), right: ed ? devLabel(ed) : '', text: note, layer: r['状态'] === '待核实' ? '待核实' : '光缆', localDev: sd['设备名'], lDev: sd, rDev: ed });
  }
  const placeNext = new Map();
  for (const r of rows('routes')) {
    if (!str(r['层级']).startsWith('区域')) continue;
    const s = resolvePlace(r['起点']), t = resolvePlace(r['终点']);
    const core = CADMODE === 'en' ? str(trDataRaw(str(r['光缆 / 芯数']), 'name', CADLANG)) : str(r['光缆 / 芯数']);
    if (s.area) {
      if (t.area === s.area) continue;
      const ex = out.get(s.area).find(e => (t.area && e.to.area === t.area) || (t.place && e.to.place && lc(e.to.place).includes(lc(t.place))));
      if (ex) { if (core && !ex.text.includes('总图')) ex.text += (ex.text ? '；' : '') + '总图 ' + core; continue; }
      addEdge(s.area, { to: t, left: '配线架未对应', right: '', text: '总图 ' + core, layer: '总图' });
    } else if (s.place) { if (!placeNext.has(lc(s.place))) placeNext.set(lc(s.place), []); placeNext.get(lc(s.place)).push(str(r['终点'])); }
  }
  const seen = new Set([root]); const node = (a, par) => ({ kind: 'area', area: a, label: a, edges: [], anc: par ? new Set([...par.anc, par.area]) : new Set() });
  const R = node(root); const queue = [R]; const drawnPairs = new Set();
  while (queue.length) {
    const n = queue.shift();
    const groups = new Map();
    for (const e of (out.get(n.area)||[]).slice().sort(compareEdges)) {
      if (e.to.area && (n.anc.has(e.to.area) || drawnPairs.has(e.to.area + '\u0001' + n.area))) continue;
      if (e.to.area) drawnPairs.add(n.area + '\u0001' + e.to.area);
      // Keep routes to the same place in separate positions when they start at different racks.
      const key=JSON.stringify([e.localDev||'',endKey(e.to)]);
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key).push(e);
    }
    for (const es of groups.values()) {
      const target=es[0].to;
      let child;
      if (target.area) {
        const a = target.area;
        if (seen.has(a)) child = { kind: 'place', label: a + '（同上）', area: a, edges: [] };
        else { seen.add(a); child = node(a, n); queue.push(child); }
      } else {
        const p=target.place;const nx=placeNext.get(lc(p));
        child = { kind: 'place', label: p + (nx ? `（→ ${nx.join('、')}）` : ''), edges: [] };
      }
      n.edges.push({ child, es });
    }
  }
  for (const a of areas) if (!seen.has(a) && rows('devices').some(d => d['区域'] === a)) { seen.add(a); R.edges.push({ child: node(a, R), es: [{ left: '未找到跨区光缆', right: '', text: '', layer: '总图' }] }); }
  const COLX = 212, BW = 92;
  const place = (n, depth, top) => {
    n.x = 25 + depth * COLX; n.top = top;
    let cursor = top;
    for (const ed of n.edges) {
      ed.y0 = cursor - 16.5;
      const need = 16.5 + 9 * (ed.es.length - 1) + 8.5;
      const sub = place(ed.child, depth + 1, cursor);
      cursor -= Math.max(sub, need, 25) + 8;
    }
    n.h = n.edges.length ? Math.max(25, top - cursor - 8) : 25;
    return n.h;
  };
  place(R, 0, 0);
  let lowest = 0, rightMost = 0;
  const boxTitle = (x0, top, label, lk) => {
    const zh = label.replace('（同上）', CADMODE === 'zh' ? '（同上）' : CADMODE === 'en' ? ' ' + cadTx('（同上）') : '（同上 / ' + cadTx('（同上）').replace(/[()]/g, '') + '）');
    const en = enOf(label.replace('（同上）', ''));
    const main = CADMODE === 'en' && en ? en + (label.includes('（同上）') ? ' ' + cadTx('（同上）') : '') : zh;
    let lines = 1;
    if (cadTextW(main, 3.0) <= BW - 4) S1.text('文字', x0 + 2, top - 4.5, 3.0, main, { link: lk });
    else { let a = '', i = 0; const chars = [...main]; while (i < chars.length && cadTextW(a + chars[i], 2.6) <= BW - 4) a += chars[i++]; S1.text('文字', x0 + 2, top - 4.5, 2.6, a, { link: lk }); S1.text('文字', x0 + 2, top - 8.3, 2.6, chars.slice(i).join(''), { link: lk }); lines = 2; }
    if (CADMODE === 'bi' && en && cadNeedsEn(label)) S1.text('文字', x0 + 2, top - 4.5 - 3.8 * lines, 1.9, en.length > 60 ? en.slice(0, 58) + '…' : en, { color: 8, link: lk });
  };
  const draw = n => {
    const x0 = n.x, x1 = n.x + BW, top = n.top, bot = top - n.h;
    lowest = Math.min(lowest, bot); rightMost = Math.max(rightMost, x1);
    const lk = n.area ? areaLink(n.area) : null;
    if (n.kind === 'area') {
      S1.rect('车间', x0, bot, x1, top, { lw: 50, link: lk });
      S1.hatch('车间', [[x0, top - 11], [x1, top - 11], [x1, top], [x0, top]], { color: 254, link: lk });
    } else S1.rect('外部', x0, bot, x1, top, { lw: 25, link: lk });
    boxTitle(x0, top, n.label, lk);
    for (const ed of n.edges) {
      ed.es.forEach((e, k) => {
        const y = ed.y0 - 9 * k; const xa = x1, xb = ed.child.x;
        const dashed = e.layer === '总图' || e.layer === '未使用';
        const elk = e.rDev ? devLink(e.rDev) : (ed.child.area ? areaLink(ed.child.area) : null);
        S1.pl(e.layer, [[xa, y], [xb, y]], { lw: dashed ? 25 : 50, lt: dashed ? 'DASHED' : 'OPT', link: elk });
        S1.circle(e.layer, [xa, y], 0.9); S1.circle(e.layer, [xb, y], 0.9);
        const tr = s => s === '配线架未对应' || s === '未找到跨区光缆' ? fx(s) : nm(s);
        const pl = s => CADMODE === 'en' ? nm(s) : s; // panel labels stay short in the bilingual drawing
        if (e.left) S1.text('文字', xa - 1.8, y + 0.6, 2.2, e.lDev ? pl(e.left) : tr(e.left), { ha: 2, link: e.lDev ? devLink(e.lDev) : null });
        if (e.right) S1.text('文字', xb + 1.8, y + 0.6, 2.2, pl(e.right), { link: e.rDev ? devLink(e.rDev) : null });
        if (e.text) { const t = e.text.replace(/^总图 /, fx('总图') + ' '); S1.text(e.layer, xa + 4, y + 0.8, 1.9, nm(t), { ...(dashed ? { color: 8 } : {}), link: elk }); }
      });
      draw(ed.child);
    }
  };
  draw(R);
  // drawing index with links to every sheet
  const ix = rightMost + 40; let iy = 0; let iw = cadTextW(fx('图纸目录'), 3.0);
  S1.text('文字', ix, iy - 4.5, 3.0, fx('图纸目录'));
  iy -= 10;
  for (const s of sheetList) {
    const label = s.layout + (s.area ? '  ' + (CADMODE === 'en' ? (enOf(s.area) || s.area) : s.area + (CADMODE === 'bi' && enOf(s.area) ? ' / ' + enOf(s.area) : '')) : '');
    S1.text('文字', ix, iy, 2.4, label, { link: cadLink(s.view, s.layout) }); iy -= 5;
    iw = Math.max(iw, cadTextW(label, 2.4));
  }
  S1.rect('外部', ix - 3, iy + 1, ix + iw + 3, 2, { lw: 25 });
  rightMost = Math.max(rightMost, ix + iw + 3);
  const W = Math.max(995, Math.ceil(rightMost + 30));
  const tZh = `${root.replace('-', '')} → 各车间 / 配电室 跨区光缆总览`;
  const tEn = `${enOf(root) || root} → ${cadTx('各车间 / 配电室 跨区光缆总览')}`;
  S1.text2('文字', 10, 22, 7, tZh, tEn, { h2: 4, gap: 7.5 });
  const biShift = CADMODE === 'bi' ? 12 : 0;
  S1.stampText(CAD_STAMPS.ov.left.concat(cadHintStamp(-67.2).map(e => ({ ...e, x: 10 }))), 0, lowest);
  S1.stampText(CAD_STAMPS.ov.right, W, lowest - biShift, { '{DATE}': { zh: cadDate(), en: '' } });
  S1.stamp(cadCodeStamp(240, -42), 0, lowest);
  const minRel = Math.min(...CAD_STAMPS.ov.left.concat(CAD_STAMPS.ov.right).map(cadMinY)) - biShift;
  const bottom = lowest + minRel;
  S1.pl('图框', [[0, bottom], [W, bottom], [W, 40], [0, 40]], { closed: true, lw: 70 });
  S1.view('01-总览', 0, 40, W, 40 - bottom);
  return { S: S1, W, bottom, layout: '01-总览', area: null };
}

/* ---------- DXF writing on top of the template skeleton ---------- */
function dxfPairs(text) { const L = text.split(/\r?\n/); const P = []; for (let i = 0; i + 1 < L.length; i += 2) P.push([L[i].trim(), L[i + 1]]); return P; }
function cadEntityPairs(e, h, owner, dx) {
  const P = [['0', e.t], ['5', h], ['330', owner], ['100', 'AcDbEntity'], ['8', e.layer]];
  if (e.lt) P.push(['6', e.lt]);
  if (e.color != null && e.color !== 256) P.push(['62', String(e.color)]);
  if (e.lw != null && e.lw >= 0) P.push(['370', String(e.lw)]);
  const X = v => fmt(v + dx), Y = v => fmt(v);
  if (e.t === 'TEXT') {
    P.push(['100', 'AcDbText'], ['10', X(e.x)], ['20', Y(e.y)], ['30', '0.0'], ['40', fmt(e.h)], ['1', String(e.text).replace(/[\r\n]+/g, ' ')]);
    if (e.rot) P.push(['50', fmt(e.rot)]);
    P.push(['7', 'CN']);
    if (e.ha) P.push(['72', String(e.ha)]);
    if (e.ha || e.va) P.push(['11', X(e.x)], ['21', Y(e.y)], ['31', '0.0']);
    P.push(['100', 'AcDbText']);
    if (e.va) P.push(['73', String(e.va)]);
  } else if (e.t === 'LWPOLYLINE') {
    P.push(['100', 'AcDbPolyline'], ['90', String(e.pts.length)], ['70', e.closed ? '1' : '0']);
    for (const p of e.pts) P.push(['10', X(p[0])], ['20', Y(p[1])]);
  } else if (e.t === 'LINE') {
    P.push(['100', 'AcDbLine'], ['10', X(e.a[0])], ['20', Y(e.a[1])], ['30', '0.0'], ['11', X(e.b[0])], ['21', Y(e.b[1])], ['31', '0.0']);
  } else if (e.t === 'CIRCLE') {
    P.push(['100', 'AcDbCircle'], ['10', X(e.c[0])], ['20', Y(e.c[1])], ['30', '0.0'], ['40', fmt(e.r)]);
  } else if (e.t === 'HATCH') {
    P.push(['100', 'AcDbHatch'], ['10', '0.0'], ['20', '0.0'], ['30', '0.0'], ['210', '0.0'], ['220', '0.0'], ['230', '1.0'], ['2', 'SOLID'], ['70', '1'], ['71', '0'], ['91', '1'], ['92', '3'], ['72', '0'], ['73', '1'], ['93', String(e.pts.length)]);
    for (const p of e.pts) P.push(['10', X(p[0])], ['20', Y(p[1])]);
    P.push(['97', '0'], ['75', '0'], ['76', '1'], ['98', '0']);
  }
  // hyperlink to a named view in this drawing (AutoCAD / ZWCAD: Ctrl+click)
  if (e.link && e.link.view) P.push(['1001', 'PE_URL'], ['1000', ''], ['1002', '{'], ['1000', e.link.desc.slice(0, 250)], ['1000', e.link.view], ['1002', '{'], ['1071', '1'], ['1002', '}'], ['1002', '}']);
  return P;
}
function cadViewPairs(v, h, owner) {
  return [['0', 'VIEW'], ['5', h], ['330', owner], ['100', 'AcDbSymbolTableRecord'], ['100', 'AcDbViewTableRecord'], ['2', v.name], ['70', '0'],
    ['40', fmt(v.h)], ['41', fmt(v.w)], ['10', fmt(v.cx)], ['20', fmt(v.cy)], ['11', '0.0'], ['21', '0.0'], ['31', '1.0'], ['12', '0.0'], ['22', '0.0'], ['32', '0.0'],
    ['42', '50.0'], ['43', '0.0'], ['44', '0.0'], ['50', '0.0'], ['71', '0'], ['281', '0'], ['72', '0'], ['146', '0.0'], ['73', '0']];
}
function cadSetFirst(P, i0, i1, code, val, after) {
  let start = i0;
  if (after) { for (let i = i0; i < i1; i++) if (P[i][0] === '100' && P[i][1] === after) { start = i; break; } }
  for (let i = start; i < i1; i++) if (P[i][0] === code) { P[i][1] = val; return true; }
  return false;
}
async function getCadTemplate() {
  if (!S.cadTemplate) {
    const emb = document.getElementById('embedded-cadtpl');
    if (emb) S.cadTemplate = emb.textContent;
    else { const r = await fetch('cad/template.txt', { cache: 'no-cache' }); if (!r.ok) throw new Error('cad/template.txt'); S.cadTemplate = await r.text(); }
  }
  return S.cadTemplate;
}
async function buildDxf(mode) {
  [CADMODE, CADLANG] = CAD_MODES[mode] || CAD_MODES.bi;
  const P = dxfPairs(await getCadTemplate());
  const areaOrder = Object.keys(CAD_LAYOUT_OF_AREA).filter(a => S.idx.areas.includes(a)).concat(S.idx.areas.filter(a => !CAD_LAYOUT_OF_AREA[a]));
  const sheetAreas = areaOrder.filter(a => rows('devices').some(d => d['区域'] === a && str(d['柜号'])));
  CAD_SHEETVIEW = new Map(sheetAreas.map(a => [a, CAD_LAYOUT_OF_AREA[a] || cadViewName(a)]));
  CAD_DRAWN = new Set(rows('devices').filter(d => str(d['柜号']) && sheetAreas.includes(d['区域'])).map(d => lc(d['设备名'])));
  const list = [{ layout: '01-总览', view: '01-总览', area: null }].concat(sheetAreas.map(a => ({ layout: CAD_LAYOUT_OF_AREA[a] || a, view: CAD_SHEETVIEW.get(a), area: a })));
  const sheets = [cadOverviewSheet(list)];
  for (const a of sheetAreas) sheets.push(cadAreaSheet(a));
  let x = 0; for (const s of sheets) { s.x0 = x; x += s.W + 100; }
  const starts = []; for (let i = 0; i < P.length; i++) if (P[i][0] === '0') starts.push(i);
  const endOf = i => starts[starts.indexOf(i) + 1] ?? P.length;
  let ms = null; const layoutByName = new Map(); const vps = []; let viewTable = null;
  for (const i of starts) {
    const t = P[i][1], j = endOf(i);
    if (t === 'BLOCK_RECORD') { const nmx = P.slice(i, j).find(p => p[0] === '2'); if (nmx && nmx[1] === '*Model_Space') ms = P.slice(i, j).find(p => p[0] === '5')[1]; }
    if (t === 'LAYOUT') { const nmx = P.slice(i, j).filter(p => p[0] === '1').map(p => p[1]).find(Boolean); const br = P.slice(i, j).filter(p => p[0] === '330').pop(); if (nmx) layoutByName.set(nmx, { i, j, br: br && br[1] }); }
    if (t === 'VIEWPORT') vps.push({ i, j, own: (P.slice(i, j).find(p => p[0] === '330') || [])[1], id: +((P.slice(i, j).find(p => p[0] === '69') || [0, 0])[1]) });
    if (t === 'TABLE' && P[i + 1] && P[i + 1][0] === '2' && P[i + 1][1] === 'VIEW') viewTable = { i, h: (P.slice(i, j).find(p => p[0] === '5') || [])[1] };
  }
  for (const s of sheets) {
    const L = s.layout && layoutByName.get(s.layout); if (!L) continue;
    const W = s.W, H = 40 - s.bottom, cx = s.x0 + W / 2, cy = (40 + s.bottom) / 2;
    cadSetFirst(P, L.i, L.j, '4', `ezdxf_(${W.toFixed(2)}_x_${H.toFixed(2)}_MM)`);
    cadSetFirst(P, L.i, L.j, '44', fmt(W)); cadSetFirst(P, L.i, L.j, '45', fmt(H));
    cadSetFirst(P, L.i, L.j, '11', fmt(W), 'AcDbLayout'); cadSetFirst(P, L.i, L.j, '21', fmt(H), 'AcDbLayout');
    for (const v of vps.filter(v => v.own === L.br)) {
      if (v.id === 1) { for (const [c, val] of [['10', W / 2 * 1536], ['20', H / 2 * 1536], ['40', W * 1689.6], ['41', H * 1689.6], ['12', W / 2 * 1536], ['22', H / 2 * 1536], ['45', H * 1689.6]]) cadSetFirst(P, v.i, v.j, c, fmt(val), 'AcDbViewport'); }
      else { for (const [c, val] of [['10', W / 2], ['20', H / 2], ['40', W], ['41', H], ['12', cx], ['22', cy], ['45', H]]) cadSetFirst(P, v.i, v.j, c, fmt(val), 'AcDbViewport'); }
    }
  }
  const seedIdx = P.findIndex(p => p[0] === '9' && p[1] === '$HANDSEED');
  let h = parseInt(P[seedIdx + 1][1], 16);
  const nextH = () => (h++).toString(16).toUpperCase();
  // named views: one per sheet, one per device (deduplicated names)
  const viewPairs = []; const used = new Set(); let nViews = 0;
  if (viewTable) for (const s of sheets) for (const v of s.S.views) {
    if (!v.name || used.has(v.name)) continue; used.add(v.name); nViews++;
    viewPairs.push(...cadViewPairs({ name: v.name, cx: s.x0 + v.x + v.w / 2, cy: v.y - v.h / 2, w: v.w, h: v.h }, nextH(), viewTable.h));
  }
  const ent = [];
  let minX = Infinity, minY = Infinity, maxX = -Infinity;
  for (const s of sheets) {
    for (const e of s.S.E) {
      if (e.link && !used.has(e.link.view)) e.link = e.link.fallback && used.has(e.link.fallback) ? { view: e.link.fallback, desc: e.link.desc } : null;
      ent.push(...cadEntityPairs(e, nextH(), ms, s.x0));
    }
    minX = Math.min(minX, s.x0); maxX = Math.max(maxX, s.x0 + s.W); minY = Math.min(minY, s.bottom);
  }
  P[seedIdx + 1][1] = (h + 16).toString(16).toUpperCase();
  const setHdr = (name, vals) => { const k = P.findIndex(p => p[0] === '9' && p[1] === name); if (k < 0) return; vals.forEach((v, n) => { P[k + 1 + n][1] = fmt(v); }); };
  setHdr('$EXTMIN', [minX, minY, 0]); setHdr('$EXTMAX', [maxX, 40, 0]);
  let entSec = -1;
  for (let i = 1; i < P.length; i++) if (P[i][0] === '2' && P[i][1] === 'ENTITIES' && P[i - 1][1] === 'SECTION') { entSec = i; break; }
  let endsec = entSec; while (!(P[endsec][0] === '0' && P[endsec][1] === 'ENDSEC')) endsec++;
  let outP = P.slice(0, endsec).concat(ent, P.slice(endsec));
  if (viewTable && viewPairs.length) {
    // drop the views that came with the template
    let first = viewTable.i + 1; while (!(outP[first][0] === '0')) first++;
    let k = first; while (!(outP[k][0] === '0' && outP[k][1] === 'ENDTAB')) k++;
    outP = outP.slice(0, first).concat(outP.slice(k));
    k = first;
    // table entry count
    for (let m = viewTable.i; m < k; m++) if (outP[m][0] === '70') { outP[m][1] = String(nViews); break; }
    outP = outP.slice(0, k).concat(viewPairs, outP.slice(k));
  }
  const parts = [];
  for (const [c, v] of outP) parts.push(c.length < 3 ? c.padStart(3, ' ') : c, v);
  return { text: parts.join('\n') + '\n', sheets: sheets.map(s => ({ name: s.layout || s.area, W: s.W, H: 40 - s.bottom })), count: ent.length, views: nViews };
}
async function exportDxf() {
  const btn = document.getElementById('btnDxf'); if (btn) { btn.disabled = true; btn.dataset.t = btn.textContent; btn.textContent = T('正在生成…'); }
  try {
    const mode = (document.getElementById('cadLang') || {}).value || 'bi';
    try { localStorage.setItem('ptopo-cadlang', mode); } catch (_) {}
    await askTransfer('topology_dxf');
    const r = await buildDxf(mode);
    const name = `网络拓扑图_${{ zh: 'CN', en: 'EN', sr: 'SR', bisr: 'CN-SR' }[mode] || 'CN-EN'}_${cadDate().replace(/-/g, '')}.dxf`;
    const blob = new Blob([r.text], { type: 'application/dxf' });
    if (S.mode === 'file' || !S.cap.downloads) {
      await offerDownload(name, blob);
    } else {
      await loadScript('lib/jszip.min.js');
      const zip = new JSZip(); zip.file(name, blob);
      await offerDownload(name.replace(/\.dxf$/, '.zip'), await zip.generateAsync({ type: 'blob', compression: 'DEFLATE' }));
    }
    toast(L3(`已生成 ${r.sheets.length} 张图，${r.views} 个跳转视图`, `Generated ${r.sheets.length} sheets with ${r.views} named views`, `Napravljeno crteža: ${r.sheets.length}, pogleda: ${r.views}`));
  } catch (e) { console.error(e); toast(L3('生成 DXF 失败：', 'DXF export failed: ', 'DXF izvoz nije uspeo: ') + (e.message || e), true); }
  finally { if (btn) { btn.disabled = false; btn.textContent = btn.dataset.t; } }
}
