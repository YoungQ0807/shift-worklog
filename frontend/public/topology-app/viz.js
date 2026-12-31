'use strict';
/* ===== drawer: device, front panel, trace ===== */
function openDrawer(titleHTML, bodyHTML, bind) {
  $('#drTitle').innerHTML = titleHTML; $('#drBody').innerHTML = bodyHTML;
  const d = $('#drawer'); d.classList.add('open'); d.setAttribute('aria-hidden', 'false'); $('#main').classList.add('drawer-open'); $('#drBody').scrollTop = 0;
  S.drawerBind = bind; if (bind) bind($('#drBody'));
}
function closeDrawer() { const d = $('#drawer'); d.classList.remove('open'); d.setAttribute('aria-hidden', 'true'); $('#main').classList.remove('drawer-open'); S.drawerCur = null; if (AREA.focus) applyFocus(null); if (MAP.sel) { MAP.sel = null; applyMapFocus(); } }
function refreshDrawer() { if (!S.drawerCur) return; const c = S.drawerCur; if (c.t === 'dev') { if (dev(c.name)) openDevice(c.name, c.sel); else closeDrawer(); } else if (c.t === 'trace') openTrace(c.dev, c.atom); else if (c.t === 'map') { if (CUR === 'map' && (MAP.G.nodes.has(c.id) || MAP.G.pairs.some(p => p.id === c.id))) mapSelect(c.id); else closeDrawer(); } }

function portState(d, atom) {
  const L = linksAtPort(d['设备名'], atom);
  const st = { links: L, kind: 'idle', pending: false, unused: false, flag: portFlags(d['备注'])[atom] || '' };
  const live = L.filter(x => str(x.link['状态']) !== '未在用');
  if (L.length) st.kind = cableKind((live[0] || L[0]).link['线缆类型']);
  st.pending = L.some(x => str(x.link['状态']) === '待核实');
  st.unused = L.length > 0 && !live.length;
  return st;
}
function panelPortRows(d, visible) {
  if (visible && !visible.length) return [];
  const atoms = devPorts(d);
  if (!atoms.length) return [];
  const permitted = visible ? new Set(visible) : null;
  const type = str(d['类型']);
  const declared = new Set(parsePortConfig(d['端口配置']));
  const ports = atoms.map(atom => {
    const match = atom.match(PORT_RE);
    const qualifier = match ? match[2] : '';
    const linkedKind = () => linksAtPort(d['设备名'], atom).map(l => cableKind(l.link['线缆类型'])).find(k => k === 'fiber' || k === 'copper');
    const media = portMedia(d, atom, declared) || linkedKind() || (type === '光纤收发器' && match ? 'copper' : '');
    return { atom, label: match ? match[1] : atom, number: match ? +match[1] : null, qualifier, media };
  });
  const layout = [];
  const split = (list,n,label='') => {
    for(let i=0;i<list.length;i+=n){
      const row = list.slice(i,i+n);
      layout.push({ label:i===0?label:'', slots:row.length, list:row.map((port,j)=>({...port,slot:j})) });
    }
  };
  const ordered = a => a.every(p=>p.number!==null) ? [...a].sort((x,y)=>x.number-y.number) : a;
  const placeRow = (i, list, left, label = '') => {
    const row = layout[i] || (layout[i] = {label, slots:0, list:[]});
    row.list.push(...list.map((p,j)=>({...p,slot:left+j})));
    row.slots = Math.max(row.slots, left+list.length);
  };
  // Each column is filled from its lower socket to its upper socket.
  const placeBank = (list, singleLimit, columns, left=0, firstRow=0, label='') => {
    if(!list.length) return;
    if(list.length<=singleLimit){
      placeRow(firstRow,list,left,label);
      return;
    }
    for(let i=0, row=firstRow; i<list.length; i+=2*columns, row+=2){
      const block=list.slice(i,i+2*columns);
      if(block.length===1){
        placeRow(row,block,left);
        continue;
      }
      placeRow(row,block.filter((_,j)=>j%2===1),left,i===0?label:'');
      placeRow(row+1,block.filter((_,j)=>j%2===0),left);
    }
  };
  if (type === 'ODF') {
    const upper = ports.filter(p=>/上/.test(p.qualifier)), lower = ports.filter(p=>/下/.test(p.qualifier));
    const main = ports.filter(p=>p.number!==null&&!/[上下]/.test(p.qualifier));
    split(ordered(upper),24,'上排');
    split(ordered(lower),24,'下排');
    placeBank(ordered(main),24,24,0,layout.length);
    split(ports.filter(p=>p.number===null),12,'其他端口');
  } else if (type === '光纤收发器' && ports.every(p=>p.number!==null&&!p.qualifier)) {
    // Cable colour follows recorded use. Physical banks come from the port configuration.
    placeBank(ordered(ports),24,24);
  } else if (type === '交换机' || type === '光纤收发器') {
    const copper = ordered(ports.filter(p=>p.media==='copper'));
    const fibre = ordered(ports.filter(p=>p.media==='fiber'));
    const other = ports.filter(p=>!p.media);
    const fibreFirst = type === '光纤收发器' || (fibre.length && copper.length
      && fibre.every(p=>p.number!==null) && copper.every(p=>p.number!==null)
      && fibre.at(-1).number < copper[0].number);
    const bankOrder = fibreFirst ? [fibre,copper] : [copper,fibre];
    let slot = 0;
    for(const bank of bankOrder.filter(bank=>bank.length)){
      const isOptical = bank[0].media==='fiber';
      const singleRowLimit = type === '光纤收发器' ? 24 : isOptical && copper.length ? 4 : 12;
      const columns = bank.length <= singleRowLimit ? bank.length : Math.min(24,Math.ceil(bank.length/2));
      placeBank(bank,singleRowLimit,columns,slot);
      slot+=columns+1;
    }
    split(other,12,'其他端口');
  } else {
    const groups = new Map();
    for(const p of ports){
      const key = p.number===null ? '其他端口' : (p.qualifier.replace(/[()]/g,'') || '');
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key).push(p);
    }
    for(const [label,list] of groups){
      if(list.every(p=>p.number!==null)) placeBank(ordered(list),24,24,0,layout.length,label);
      else split(list,24,label);
    }
  }
  return permitted ? layout.map(r=>({...r,list:r.list.filter(p=>permitted.has(p.atom))})) : layout;
}
function panelLabel(label, english=LANG!=='zh') {
  if (label==='光口(出)') return english?'TX':'光出';
  if (label==='光口(进)') return english?'RX':'光进';
  return english ? label.replace(/光口/g,'Opt').replace(/电口/g,'RJ') : label;
}
function panelRowLabel(label) {
  const m = { '上排': ['Upper', 'Gore'], '下排': ['Lower', 'Dole'], '其他端口': ['Other', 'Ostali'], '光': ['Optical', 'Optički'], '电': ['Copper', 'Električni'] }[label];
  return LANG === 'zh' ? label : m ? L3('', ...m) : trUI(label);
}
function panelHTML(d, sel) {
  const layout = panelPortRows(d);
  if (!layout.length) return `<div class="panel-face" style="color:var(--muted);font-size:12px">没有登记端口。在“端口配置”里写上端口（例如 01–24口），或在连接表里给它登记连线。</div>`;
  const showLabels=layout.some(r=>r.label);
  return `<div class="panel-face hardware-face">${layout.map(row=>{
    const caption=showLabels?`<span class="hardware-row-label">${esc(panelRowLabel(row.label))}</span>`:'';
    return `<div class="hardware-row">${caption}<div class="hardware-slots" style="--slots:${row.slots}">${row.list.map(p=>{
      const s=portState(d,p.atom);
      const cls=['port',s.kind!=='idle'?s.kind:'',s.pending?'pending':'',s.unused?'unused':'',s.flag?'flag':'',s.links.length>1?'double':'',p.atom===sel?'sel':''].join(' ');
      const tip=nmEn(p.atom)+(s.links.length?'\n'+s.links.map(x=>`→ ${nmEn(x.other.dev)} ${nmEn(x.other.port)} (${x.link['线缆编号']||T('无编号')}, ${disp('links', '状态', x.link['状态'])})`).join('\n'):'\n'+T('空闲'))+(s.flag?'\n'+T('备注')+': '+s.flag:'');
      const label = panelLabel(p.label);
      return `<button class="${cls}" data-medium="${p.media}" style="grid-column:${p.slot+1}" data-port="${esc(p.atom)}" aria-label="${esc(p.atom)}" title="${esc(tip)}"><span data-raw="1">${esc(label)}</span></button>`;
    }).join('')}</div></div>`;
  }).join('')}</div>`;
}
const LEGEND_PORTS = `<div class="legend"><span><i class="f"></i>光纤</span><span><i class="c"></i>网线</span><span><i></i>空闲</span><span><i class="p"></i>待核实</span><span>双框 = 同一口两条（ODF 前后）</span><span>底部红线 = 备注里有端口问题</span></div>`;

// 端口配置 as read by a person in a foreign language (the stored text stays Chinese)
const portText = v => LANG === 'zh' ? v : str(v).replace(/^表中记录\s*/, '').replace(/（\d+个）/g, '').replace(/光口\s*/g, T('光口') + ' ').replace(/电口\s*/g, T('电口') + ' ')
  .replace(/口/g, '').replace(/\((光|电|上|下)\)/g, (_, x) => ` (${T(x)})`).replace(/\s*、\s*/g, ', ').replace(/\s*；\s*/g, '; ').trim();
function openDevice(name, sel) {
  const d = dev(name); if (!d) { toast(T('设备不在清单里：') + name, true); return; }
  S.drawerCur = { t: 'dev', name: d['设备名'], sel };
  const ports = devPorts(d);
  const unrec = linksAtPort(d['设备名'], null);
  const portRows = ports.map(p => {
    const s = portState(d, p);
    if (!s.links.length) return `<tr data-port="${esc(p)}"><td class="mono" data-raw="1">${esc(nmEn(p))}</td><td colspan="3" style="color:var(--idle-ink)">空闲${s.flag ? '（' + esc(s.flag) + '）' : ''}</td></tr>`;
    return s.links.map((x, i) => `<tr data-port="${esc(p)}"><td class="mono" data-raw="1">${i ? '' : esc(nmEn(p))}</td><td data-raw="1">${esc(nmEn(x.other.dev))} <span class="mono">${esc(nmEn(x.other.port))}</span></td><td class="mono">${esc(x.link['线缆编号'])}</td><td>${x.link['状态'] === '待核实' ? '<span class="chip warn">待核实</span>' : esc(x.link['状态'])}</td></tr>`).join('');
  }).join('') + unrec.map(x => `<tr data-port=""><td class="mono" style="color:var(--muted)">未记录</td><td data-raw="1">${esc(nmEn(x.other.dev))} <span class="mono">${esc(nmEn(x.other.port))}</span></td><td class="mono">${esc(x.link['线缆编号'])}</td><td>${esc(x.link['状态'])}</td></tr>`).join('');
  const kv = [['别名', disp('devices', '别名', d['别名'])], ['区域', d['区域']], ['柜号', d['柜号'] ? disp('devices', '柜号', d['柜号']) : '（现场设备 / 终端）'], ['U位', d['U位']], ['端口配置', portText(d['端口配置'])], ['IP 地址', ipsOf(d['设备名']).map(r => [r['IP 地址'], str(r['状态']) && r['状态'] !== '在用' ? `(${disp('ips', '状态', r['状态'])})` : ''].filter(Boolean).join(' ')).join('、')], ['连接数', S.idx.connCount.get(d._id)], ['备注', d['备注']]].filter(x => str(x[1]) !== '');
  openDrawer(`<h2 data-raw="1">${esc(nmEn(d['设备名']))}</h2><div style="margin-top:4px;display:flex;gap:6px;flex-wrap:wrap"><span class="chip">${esc(d['类型'] || '未分类')}</span>${(S.idx.devNameCount.get(lc(d['设备名'])) || 0) > 1 ? '<span class="chip warn">设备名重复</span>' : ''}</div>`,
    `<dl class="kv">${kv.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>
     <div class="btngroup"><button class="btn sm" id="dEdit">编辑设备</button><button class="btn sm" id="dLink">＋ 新增连线</button>${d['区域'] ? '<button class="btn sm" id="dArea">在区域图中查看</button>' : ''}<button class="btn sm" id="dRows">在连接表中筛选</button></div>
     <div><h3 style="font-size:13px;margin-bottom:6px">前面板（点端口追线）</h3>${panelHTML(d, sel)}<div style="margin-top:6px">${LEGEND_PORTS}</div></div>
     <div><h3 style="font-size:13px;margin-bottom:6px">端口与对端</h3><table class="ports-table"><thead><tr><th>端口</th><th>对端</th><th>编号</th><th>状态</th></tr></thead><tbody>${portRows || '<tr><td colspan="4" style="color:var(--muted)">没有连线</td></tr>'}</tbody></table></div>`,
    body => {
      $$('[data-port]', body).forEach(el => el.onclick = () => openTrace(d['设备名'], el.dataset.port || null));
      $('#dEdit', body).onclick = () => rowForm('devices', d);
      $('#dLink', body).onclick = () => rowForm('links', null, { 'A端设备': d['设备名'] });
      const a = $('#dArea', body); if (a) a.onclick = () => { showArea(d['区域'], null, d['设备名']); openDevice(d['设备名'], sel); };
      $('#dRows', body).onclick = () => { UI.links = { q: d['设备名'], f: {}, sort: null }; closeDrawer(); go('links'); };
    });
  focusDevice(d['设备名']);
}

/* trace: follow a port through ODFs and converters */
function traceFrom(devName, atom) {
  const start = { dev: devName, port: atom };
  const used = new Set();
  const out = [];
  const walk = (links, path, depth) => {
    if (!links.length || depth > 14) { out.push(path); return; }
    let any = false;
    for (const x of links) {
      if (used.has(x.link._id)) continue; used.add(x.link._id); any = true;
      const step = { link: x.link, to: x.other };
      const np = [...path, step];
      const od = dev(x.other.dev);
      let next = [];
      if (od) {
        const t = str(od['类型']);
        const atoms = portAtoms(x.other.port);
        if (t === 'ODF') for (const a of atoms) next.push(...linksAtPort(od['设备名'], a));
        else if (t === '光纤收发器') next = linksOf(od['设备名']).flatMap(l => ['A', 'B'].filter(s => lc(l[s + '端设备']) === lc(od['设备名'])).map(s => ({ link: l, other: { dev: str(l[(s === 'A' ? 'B' : 'A') + '端设备']), port: str(l[(s === 'A' ? 'B' : 'A') + '端端口']) } })));
        else if (t === '视频光端机') for (const a of atoms) { const m = a.match(/^(\d+口)\((光|电)\)$/); if (m) next.push(...linksAtPort(od['设备名'], m[1] + '(' + (m[2] === '光' ? '电' : '光') + ')')); }
        next = next.filter(n => !used.has(n.link._id));
      }
      walk(next, np, depth + 1);
    }
    if (!any) out.push(path);
  };
  walk(atom === null ? [] : linksAtPort(devName, atom), [], 0);
  return { start, paths: out.filter(p => p.length) };
}
function hopHTML(node, isStart) {
  const d = dev(node.dev);
  return `<div class="hop${isStart ? ' start' : ''}"><span class="d" data-raw="1" data-dev="${esc(node.dev)}">${esc(nmEn(node.dev))}</span> <span class="p" data-raw="1">${esc(nmEn(node.port || ''))}</span><div class="t" data-raw="1">${d ? esc([T(d['类型']), nmEn(areaShort(d['区域'])), nmEn(d['柜号'])].filter(Boolean).join(' · ')) : '<span style="color:var(--warn)">不在设备清单</span>'}</div></div>`;
}
function wireHTML(l) {
  const k = cableKind(l['线缆类型']);
  return `<div class="wire ${k === 'fiber' ? 'fiber' : ''} ${l['状态'] === '待核实' ? 'pending' : ''}"><span class="id">${esc(l['线缆编号'] || '无编号')}</span> · ${esc(l['线缆类型'])} · ${l['状态'] === '待核实' ? '<b style="color:var(--warn)">待核实</b>' : esc(l['状态'])}${l['备注'] ? `<div style="font-size:11px">${esc(String(l['备注']).slice(0, 90))}</div>` : ''}</div>`;
}
function openTrace(devName, atom) {
  S.drawerCur = { t: 'trace', dev: devName, atom };
  const tr = traceFrom(devName, atom);
  let html = '';
  const start = { dev: devName, port: atom || '未记录' };
  if (!tr.paths.length) html = hopHTML(start, true) + `<p style="color:var(--muted);font-size:13px">这个端口没有登记连线。</p>`;
  else if (tr.paths.length === 2) {
    // two directions (e.g. ODF front jumper + back cable): show as one end-to-end chain
    const [a, b] = tr.paths;
    const left = []; let prev = start;
    for (const s of a) { left.unshift({ node: s.to, wire: s.link }); }
    html += `<div class="trace">`;
    left.forEach(x => { html += hopHTML(x.node) + wireHTML(x.wire); });
    html += hopHTML(start, true);
    b.forEach(s => { html += wireHTML(s.link) + hopHTML(s.to); });
    html += `</div>`;
  } else {
    tr.paths.forEach((p, i) => {
      if (tr.paths.length > 1) html += `<div class="branch-title">分支 ${i + 1}</div>`;
      html += `<div class="trace">${hopHTML(start, true)}${p.map(s => wireHTML(s.link) + hopHTML(s.to)).join('')}</div>`;
    });
  }
  const d = dev(devName);
  openDrawer(`<h2><span>${esc(T('追线'))}</span> · <span data-raw="1">${esc(nmEn(devName))} <span class="mono">${esc(nmEn(atom || '未记录'))}</span></span></h2><div style="font-size:12px;color:var(--muted);margin-top:3px">经过 ODF 时按同一端口的前后两条继续追；经过收发器、视频光端机时继续到它的另一侧。</div>`,
    `${d ? `<div><button class="btn sm" id="tBack">返回设备</button>${CUR !== 'area' && d['区域'] ? ' <button class="btn sm" id="tArea">在区域图中查看</button>' : ''}</div>` : ''}${html}`,
    body => {
      $$('[data-dev]', body).forEach(el => el.onclick = () => { const n = el.dataset.dev; if (dev(n)) openDevice(n); });
      const b = $('#tBack', body); if (b) b.onclick = () => openDevice(devName, atom);
      const g = $('#tArea', body); if (g) g.onclick = () => { showArea(d['区域']); openTrace(devName, atom); };
    });
  diagramFocusTrace(devName, atom, tr.paths);
}

/* ===== diagrams: shared viewport, focus, search =====
   总图 (map) and 区域图 (area) are plain SVG. Both keep a viewport {zoom,tx,ty} and use the same
   focus rule: what is selected stays bright (.on), everything else fades (svg.focus). */
const EN = () => LANG !== 'zh'; // any foreign-language view (names translated, longer texts)
const textW = (s, fs) => { let w = 0; for (const ch of str(s)) w += ch.charCodeAt(0) < 256 ? 0.58 : 1.02; return w * fs; };
function fitText(s, fs, max) {
  s = str(s); if (textW(s, fs) <= max) return s;
  let out = ''; for (const ch of s) { if (textW(out + ch + '…', fs) > max) break; out += ch; } return out + '…';
}
function vpApply(V) { const s = $(V.svg); if (s) s.style.transform = `translate(${V.tx}px,${V.ty}px) scale(${V.zoom})`; }
function vpFit(V, readable) {
  const w = $(V.wrap); if (!w || !V.w) return; const r = w.getBoundingClientRect();
  const all = Math.min((r.width - 24) / V.w, (r.height - 24) / V.h, 1.2);
  // first view: never smaller than a size at which names can be read; start at the top left
  V.zoom = Math.max(0.08, readable ? Math.max(all, Math.min(1, Math.max(V.minZoom, (r.width - 24) / V.w))) : all);
  V.tx = Math.max(12, (r.width - V.w * V.zoom) / 2); V.ty = Math.max(12, Math.min(40, (r.height - V.h * V.zoom) / 2)); vpApply(V);
}
function vpZoom(V, f, cx, cy) {
  const r = $(V.wrap).getBoundingClientRect(); if (cx === undefined) { cx = r.width / 2; cy = r.height / 2; }
  const nz = Math.min(4, Math.max(0.08, V.zoom * f)), k = nz / V.zoom;
  V.tx = cx - (cx - V.tx) * k; V.ty = cy - (cy - V.ty) * k; V.zoom = nz; vpApply(V);
}
// bring a box into view; moves only when it is outside, unless center is set
function vpShow(V, b, center) {
  const w = $(V.wrap); if (!w || !b) return; const r = w.getBoundingClientRect(), m = 40;
  if (center) { V.zoom = Math.max(V.zoom, 0.85); V.tx = r.width / 2 - (b.x + b.w / 2) * V.zoom; V.ty = r.height / 2 - (b.y + b.h / 2) * V.zoom; vpApply(V); return; }
  const x0 = b.x * V.zoom + V.tx, x1 = x0 + b.w * V.zoom, y0 = b.y * V.zoom + V.ty, y1 = y0 + b.h * V.zoom;
  if (x1 > r.width - m) V.tx -= x1 - r.width + m; if (x0 < m) V.tx += m - x0;
  if (y1 > r.height - m) V.ty -= y1 - r.height + m; if (y0 < m) V.ty += m - y0;
  vpApply(V);
}
// show several boxes at once: only when one of them is out of view, and never below a readable size
function vpFrame(V, bs) {
  const w = $(V.wrap); if (!w || !bs.length) return; const r = w.getBoundingClientRect(), m = 46;
  const out = b => b.x * V.zoom + V.tx < 0 || (b.x + b.w) * V.zoom + V.tx > r.width || b.y * V.zoom + V.ty < 0 || (b.y + b.h) * V.zoom + V.ty > r.height; if (!bs.some(out)) return;
  const x0 = Math.min(...bs.map(b => b.x)), y0 = Math.min(...bs.map(b => b.y)), x1 = Math.max(...bs.map(b => b.x + b.w)), y1 = Math.max(...bs.map(b => b.y + b.h));
  const z = Math.min((r.width - 2 * m) / (x1 - x0), (r.height - 2 * m) / (y1 - y0), Math.max(V.zoom, 0.8));
  if (z < 0.5) { vpShow(V, bs[0]); return; }
  V.zoom = z; V.tx = r.width / 2 - (x0 + x1) / 2 * z; V.ty = r.height / 2 - (y0 + y1) / 2 * z; vpApply(V);
}
function vpBind(V) {
  const w = $(V.wrap);
  w.addEventListener('wheel', e => { e.preventDefault(); const r = w.getBoundingClientRect(); vpZoom(V, Math.exp(-e.deltaY * 0.0015), e.clientX - r.left, e.clientY - r.top); }, { passive: false });
  const pts = new Map(); let start = null, pinch = null;
  w.addEventListener('pointerdown', e => {
    if (e.target.closest('.zoomctl')) return;
    pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pts.size === 1) { start = { x: e.clientX, y: e.clientY, tx: V.tx, ty: V.ty, item: V.grab ? V.grab(e.target, e) : null }; V.dragged = false; }
    if (pts.size === 2) { const [a, b] = [...pts.values()]; pinch = { d: Math.hypot(a.x - b.x, a.y - b.y) || 1, z: V.zoom }; }
  });
  w.addEventListener('pointermove', e => {
    if (!pts.has(e.pointerId)) return; pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pts.size === 2 && pinch) { const [a, b] = [...pts.values()], r = w.getBoundingClientRect(); vpZoom(V, pinch.z * Math.hypot(a.x - b.x, a.y - b.y) / pinch.d / V.zoom, (a.x + b.x) / 2 - r.left, (a.y + b.y) / 2 - r.top); V.dragged = true; return; }
    if (!start) return;
    const dx = e.clientX - start.x, dy = e.clientY - start.y;
    if (!V.dragged && Math.hypot(dx, dy) < 4) return;
    if (!V.dragged) { V.dragged = true; w.classList.add('grabbing'); try { w.setPointerCapture(e.pointerId); } catch (_) {} }
    if (start.item) { V.moveItem(start.item, dx / V.zoom, dy / V.zoom, e); return; }
    V.tx = start.tx + dx; V.ty = start.ty + dy; vpApply(V);
  });
  const end = e => { const item = V.dragged && start && start.item; pts.delete(e.pointerId); if (pts.size < 2) pinch = null; if (!pts.size) { start = null; w.classList.remove('grabbing'); setTimeout(() => V.dragged = false, 0); } if (item && V.dropItem) V.dropItem(item, e.type === 'pointerup' ? e : null); };
  w.addEventListener('pointerup', end); w.addEventListener('pointercancel', end);
}
const ZOOMCTL = `<div class="zoomctl"><button class="btn sm" data-z="in" aria-label="放大" title="放大">＋</button><button class="btn sm" data-z="out" aria-label="缩小" title="缩小">－</button><button class="btn sm" data-z="fit">适应窗口</button></div>`;
function bindZoomCtl(V) { $$(V.wrap + ' [data-z]').forEach(b => b.onclick = () => b.dataset.z === 'fit' ? vpFit(V) : vpZoom(V, b.dataset.z === 'in' ? 1.25 : 0.8)); }
function showTip(tip, wrap, e, html) {
  if (!html) { tip.style.display = 'none'; return; }
  const r = $(wrap).getBoundingClientRect(); tip.innerHTML = html; tip.style.display = 'block';
  tip.style.left = Math.max(4, Math.min(e.clientX - r.left + 14, r.width - tip.offsetWidth - 6)) + 'px';
  tip.style.top = Math.max(4, Math.min(e.clientY - r.top + 14, r.height - tip.offsetHeight - 6)) + 'px';
}
const linkById = id => rows('links').find(l => l._id === id);
const isPending = l => str(l['状态']) === '待核实';
function resolvedCssVars() {
  const root = document.documentElement, was = root.dataset.theme; root.dataset.theme = 'light'; // 导出的图永远是日间的颜色
  const cs = getComputedStyle(document.documentElement); const m = {};
  for (const k of ['--bg', '--panel', '--ink', '--muted', '--line', '--line2', '--accent', '--accent-soft', '--fiber', '--copper', '--other', '--warn', '--warn-soft', '--ok', '--idle', '--idle-ink', '--font-body', '--font-mono']) m[k] = cs.getPropertyValue(k).trim();
  if (was) root.dataset.theme = was; else delete root.dataset.theme;
  return m;
}
async function exportSvg(sel, filename) {
  try { await askTransfer('topology_svg'); } catch (e) { toast(T('导出失败：') + e.message, true); return; }
  const svg = $(sel), vars = resolvedCssVars(), sub = t => t.replace(/var\((--[\w-]+)\)/g, (_, k) => vars[k] || '#888');
  const css = sub([...document.styleSheets].flatMap(s => { try { return [...s.cssRules]; } catch (_) { return []; } }).map(r => r.cssText).filter(t => t.startsWith('svg')).join('\n'));
  const clone = svg.cloneNode(true); clone.removeAttribute('style'); clone.querySelectorAll('#aEdit,#mFib').forEach(x => x.remove());
  clone.insertAdjacentHTML('afterbegin', `<rect x="0" y="0" width="100%" height="100%" fill="${vars['--bg']}"/><style>${css}</style>`);
  const txt = '<?xml version="1.0" encoding="UTF-8"?>\n' + sub(new XMLSerializer().serializeToString(clone));
  await offerDownload(filename, new Blob([txt], { type: 'image/svg+xml' }));
}

/* ===== area diagram ===== */
/* Two ways to look at one area:
   topo  – one box per device, columns 去向 → ODF → 收发器 → 交换机 → 终端, one line per device pair;
   panel – cabinets with front panels; cables are drawn for the selection (or all, when ticked). */
const AREA = { wrap: '#aWrap', svg: '#aSvgEl', minZoom: 0.72, zoom: 1, tx: 20, ty: 20, w: 0, h: 0, area: null, mode: 'topo', cab: '', opts: null, hlLink: null, focusDev: null, focus: null };
const TYPE_RANK = { 'ODF': 0, '交换机': 1, '光纤收发器': 2, '视频光端机': 3, 'NVR': 4, '存储': 4, '服务器': 4, 'PLC': 5, '工控机': 6, '摄像头': 7 };
const TYPE_CLASS = { 'ODF': 'odf', '交换机': 'sw', '光纤收发器': 'ft', '视频光端机': 'ft', 'PLC': 'plc', '服务器': 'srv', '存储': 'srv', 'NVR': 'srv', '工控机': 'srv', '摄像头': 'cam' };
function areaOpts() {
  if (!AREA.opts) AREA.opts = { idle: drawOpt('空闲端口'), ids: drawOpt('线缆编号'), color: drawOpt('区分颜色'), pending: drawOpt('红色虚线'), stubs: drawOpt('跨区域'), wires: false };
  return AREA.opts;
}
function areaTabsHTML() {
  const groups = new Map();
  for (const a of S.idx.areas) { const m = a.match(/^(一车间|二车间)-/), g = m ? m[1] : '其他'; if (!groups.has(g)) groups.set(g, []); groups.get(g).push(a); }
  return [...groups].map(([g, list]) => `<span class="area-group"><span class="g">${esc(T(g))}</span>${list.map(a => {
    const n = rows('devices').filter(d => d['区域'] === a), names = new Set(n.map(d => lc(d['设备名'])));
    const pend = rows('links').filter(l => isPending(l) && (names.has(lc(l['A端设备'])) || names.has(lc(l['B端设备'])))).length;
    return `<button type="button" data-a="${esc(a)}" aria-pressed="${a === AREA.area}">${esc(nmEn(areaShort(a)))}${pend ? `<i title="${L3(pend + ' 条待核实', pend + ' to verify', 'za proveru: ' + pend)}">${pend}</i>` : ''}</button>`;
  }).join('')}</span>`).join('');
}
function buildAreaView() {
  const v = $('#v-area'), o = areaOpts();
  if (!AREA.area || !S.idx.areas.includes(AREA.area)) AREA.area = S.idx.areas[0];
  const cabs = cabinetNames(AREA.area), topo = AREA.mode === 'topo';
  if (topo) { WIRE.on = false; WIRE.act = WIRE.sel = null; }
  if (AREA.cab && AREA.cab !== '-' && !cabs.includes(AREA.cab)) AREA.cab = '';
  const ck = (id, k, label) => `<label><input type="checkbox" data-o="${k}" id="${id}"${o[k] || (WIRE.on && k !== 'ids') ? ' checked' : ''}${WIRE.on && k !== 'ids' ? ' disabled' : ''}>${label}</label>`;
  v.innerHTML = `<div class="area-tabs" id="aTabs" data-raw="1">${areaTabsHTML()}</div>
    <div class="fbar"><span class="seg" role="group"><button type="button" data-m="topo" aria-pressed="${topo}">连接拓扑</button><button type="button" data-m="panel" aria-pressed="${!topo}">机柜面板</button></span>
    <label>机柜<select id="aCab"><option value="">全部</option>${cabs.map(c => `<option value="${esc(c)}"${c === AREA.cab ? ' selected' : ''}>${esc(c)}</option>`).join('')}<option value="-"${AREA.cab === '-' ? ' selected' : ''}>现场设备 / 终端</option></select></label>
    ${ck('oStubs', 'stubs', '跨区域去向')}${topo ? '' : ck('oWires', 'wires', '显示全部连线') + ck('oIdle', 'idle', '空闲端口') + ck('oIds', 'ids', '线缆编号')}
    <span class="spacer"></span><span class="legend"><span><i class="l"></i>光纤</span><span><i class="lc"></i>网线</span><span><i class="lp"></i>待核实</span></span>
    ${S.readOnlyHard ? '' : `<button class="btn sm${WIRE.on ? ' primary' : ''}" type="button" id="aWire" data-raw="1" aria-pressed="${WIRE.on}">${L3('编辑连线', 'Edit connections', 'Izmena veza')}</button>`}
    <button class="btn sm" type="button" id="aExp">导出图纸 ▾</button></div>
    <div class="diag-wrap" id="aWrap"><svg id="aSvgEl" data-raw="1" xmlns="http://www.w3.org/2000/svg"></svg><div class="diag-tip" id="aTip"></div><div class="diag-hint" id="aHint"></div>${ZOOMCTL}</div>`;
  $$('#aTabs [data-a]').forEach(b => b.onclick = () => showArea(b.dataset.a));
  $$('[data-m]', v).forEach(b => b.onclick = () => { const f = AREA.focus; AREA.mode = b.dataset.m; buildAreaView(); if (f) { applyFocus(f); vpFrame(AREA, focusBoxes(f)); } });
  $('#aCab').onchange = e => { AREA.cab = e.target.value; closeDrawer(); drawArea(true); };
  $$('[data-o]', v).forEach(c => c.onchange = () => { o[c.dataset.o] = c.checked; drawArea(false); });
  $('#aExp').onclick = areaExportDialog;
  if ($('#aWire')) $('#aWire').onclick = () => wireToggle(!WIRE.on);
  vpBind(AREA); bindZoomCtl(AREA); drawArea(true);
}
function areaExportDialog() {
  const body = document.createElement('div');
  body.innerHTML = `<div class="form"><label>图纸语言</label><select id="cadLang"><option value="bi">中英双语</option><option value="bisr">中塞双语</option><option value="zh">中文</option><option value="en">English</option><option value="sr">Srpski</option></select><div class="help">CAD 图纸包含全部区域和总图。SVG 只导出当前看到的这张图。</div></div>`;
  openModal({ title: '导出图纸', body, buttons: [{ label: '取消' }, { label: '导出 SVG', onClick: exportAreaSvg }, { label: '导出 CAD 图纸', primary: true, onClick: () => { exportDxf(); } }] });
  $('#cadLang').value = L3('bi', 'en', 'sr');
  try { const m = localStorage.getItem('ptopo-cadlang'); if (m) $('#cadLang').value = m; } catch (_) {}
}
function exportAreaSvg() { exportSvg('#aSvgEl', EN() ? `${nmEn(AREA.area).replace(/[\\/:*?"<>|]/g, '_')}_diagram.svg` : `${AREA.area}_${AREA.mode === 'topo' ? '连接拓扑图' : '机柜面板图'}.svg`); }
function showArea(area, linkId, devName) {
  if (area !== AREA.area) AREA.cab = '';
  if (devName && AREA.cab) AREA.cab = '';
  AREA.area = area; AREA.hlLink = linkId || null; AREA.focusDev = devName || null; closeDrawer(); go('area');
}

/* ---------- layout: topology ---------- */
const NODE_W = 196, NODE_H = 25, NODE_GAP = 3, COL_GAP = 150;
const COL_OF = { 'ODF': 1, '光纤收发器': 2, '视频光端机': 2, '交换机': 3 };
const COL_TITLE = ['跨区域去向', '配线架 ODF', '收发器 / 光端机', '交换机', '服务器 · PLC · 终端'];
function layoutTopo(area) {
  const o = areaOpts(), all = rows('devices').filter(d => d['区域'] === area);
  const inCab = d => !AREA.cab || (AREA.cab === '-' ? !str(d['柜号']) : str(d['柜号']) === AREA.cab);
  const main = new Set(all.filter(inCab).map(d => lc(d['设备名']))), here = new Set(all.map(d => lc(d['设备名'])));
  const nodes = new Map(), edges = new Map();
  const addDev = d => { const k = lc(d['设备名']); if (!nodes.has(k)) { const c = COL_OF[d['类型']] ?? 4; nodes.set(k, { id: k, d, name: shortName(d), col: c, group: str(d['柜号']) || '现场设备 / 终端', near: !main.has(k) }); } return k; };
  all.filter(inCab).forEach(addDev);
  const addEdge = (a, b, l, r) => { const k = a < b ? a + '\u0001' + b : b + '\u0001' + a; let e = edges.get(k); if (!e) edges.set(k, e = { a, b, links: [], routes: [] }); if (l) e.links.push(l); if (r) e.routes.push(r); };
  for (const l of rows('links')) {
    const a = lc(l['A端设备']), b = lc(l['B端设备']); if (!main.has(a) && !main.has(b)) continue;
    if (here.has(a) && here.has(b)) { addDev(dev(a)); addDev(dev(b)); addEdge(a, b, l); continue; }
    if (!o.stubs) continue;
    const mine = here.has(a) ? a : b, far = mine === a ? b : a, fd = dev(far), id = 'R:' + far; if (!far) continue;
    if (!nodes.has(id)) nodes.set(id, { id, d: fd, remote: true, name: fd ? (str(fd['柜号']) ? fd['柜号'] + ' ' : '') + shortName(fd) : str(mine === a ? l['B端设备'] : l['A端设备']), col: 0, group: fd && str(fd['区域']) ? areaShort(fd['区域']) : '不在设备清单', area: fd && fd['区域'] });
    addEdge(mine, id, l);
  }
  if (o.stubs) for (const r of rows('routes')) {
    const R = routeEnds(r); if (!R || !R.sd || !main.has(lc(R.sd['设备名'])) || R.unused || R.t.area === area) continue;
    const k = lc(R.sd['设备名']);
    // already shown by port-level cables from this panel to the same area
    if (R.t.area && [...edges.values()].some(e => (e.a === k || e.b === k) && (nodes.get(e.a === k ? e.b : e.a) || {}).area === R.t.area && !e.routes.length)) continue;
    const id = R.ed ? 'R:' + lc(R.ed['设备名']) : 'P:' + (R.t.area || lc(R.t.place));
    if (!nodes.has(id)) nodes.set(id, { id, d: R.ed, remote: true, route: true, name: R.ed ? (str(R.ed['柜号']) ? R.ed['柜号'] + ' ' : '') + shortName(R.ed) : R.t.area ? '（具体配线架未对应）' : R.t.place, col: 0, group: R.t.area ? areaShort(R.t.area) : '外部地点', area: R.t.area });
    addEdge(k, id, null, r);
  }
  const E = [...edges.values()], nb = new Map([...nodes.keys()].map(k => [k, []]));
  for (const e of E) { nb.get(e.a).push(e.b); nb.get(e.b).push(e.a); }
  // columns → groups (cabinets) → devices, ordered to keep connected boxes level with each other
  const cols = [0, 1, 2, 3, 4].map(c => {
    const g = new Map(); for (const n of nodes.values()) if (n.col === c) { if (!g.has(n.group)) g.set(n.group, []); g.get(n.group).push(n); }
    return [...g].map(([name, list]) => ({ name, list: list.sort((x, y) => coll.compare(x.name, y.name)) })).sort((x, y) => (x.name === '现场设备 / 终端') - (y.name === '现场设备 / 终端') || coll.compare(x.name, y.name));
  });
  const GH = 21, GP = 9, hOf = g => GH + g.list.length * (NODE_H + NODE_GAP) + 4, H = Math.max(1, ...cols.map(c => c.reduce((s, g) => s + hOf(g) + GP, 0)));
  // pull < 1 keeps short columns near the top, so the first screen is not empty
  const pull = 0.5, place = () => cols.forEach(c => {
    let rest = c.reduce((s, g) => s + hOf(g) + GP, 0), y = 0;
    for (const g of c) { g.y = Math.max(y, Math.min((g.want ?? 0) * pull, H - rest)); g.list.forEach((n, i) => n.cy = g.y + GH + i * (NODE_H + NODE_GAP) + NODE_H / 2); y = g.y + hOf(g) + GP; rest -= hOf(g) + GP; }
  });
  const cost = () => E.reduce((s, e) => s + Math.abs(nodes.get(e.a).cy - nodes.get(e.b).cy), 0);
  const snap = () => cols.map(c => c.map(g => ({ ...g, list: [...g.list] })));
  place(); let best = cost(), keep = snap();
  for (let it = 0; it < 24; it++) {
    for (const c of it % 2 ? [...cols].reverse() : cols) {
      for (const g of c) {
        g.list.forEach(n => { const q = nb.get(n.id).filter(k => nodes.get(k).col !== n.col); n.want = q.length ? q.reduce((s, k) => s + nodes.get(k).cy, 0) / q.length : null; });
        g.list.sort((x, y) => (x.want === null) - (y.want === null) || (x.want ?? 0) - (y.want ?? 0) || coll.compare(x.name, y.name));
        const w = g.list.filter(n => n.want !== null); g.mid = w.length ? w.reduce((s, n) => s + n.want, 0) / w.length : H; g.want = g.mid - hOf(g) / 2;
      }
      c.sort((x, y) => x.mid - y.mid); place();
    }
    const k = cost(); if (k < best) { best = k; keep = snap(); }
  }
  const TOP = 74, L = { devs: new Map(), groups: [], heads: [], edges: E, nodes };
  let x = 28;
  keep.forEach((c, ci) => {
    if (!c.length) return;
    L.heads.push({ x, t: COL_TITLE[ci], n: c.reduce((s, g) => s + g.list.length, 0) });
    for (const g of c) {
      L.groups.push({ x: x - 9, y: TOP + g.y, w: NODE_W + 18, h: hOf(g) + 4, name: g.name, remote: ci === 0 });
      g.list.forEach((n, i) => { n.x = x; n.y = TOP + g.y + GH + i * (NODE_H + NODE_GAP); n.w = NODE_W; n.h = NODE_H; L.devs.set(n.id, n); });
    }
    x += NODE_W + COL_GAP;
  });
  L.w = x - COL_GAP + 80; L.h = TOP + H + 20;
  return L;
}
const kindOfLinks = ls => { const k = new Set(ls.map(l => cableKind(l['线缆类型']))); return k.has('fiber') ? 'fiber' : k.has('copper') ? 'copper' : 'other'; };
function edgePath(a, b) {
  if (a === b) { const x = a.x + a.w, y = a.y + a.h / 2; return `M${x},${y - 6} C${x + 30},${y - 12} ${x + 30},${y + 12} ${x},${y + 6}`; } // jumper between two ports of one device
  if (Math.abs(a.x - b.x) < 5) { const x = a.x + a.w, y1 = a.y + a.h / 2, y2 = b.y + b.h / 2, bx = x + 26 + Math.min(80, Math.abs(y1 - y2) * 0.16); return `M${x},${y1} C${bx},${y1} ${bx},${y2} ${x},${y2}`; }
  if (a.x > b.x) [a, b] = [b, a];
  const x1 = a.x + a.w, x2 = b.x, y1 = a.y + a.h / 2, y2 = b.y + b.h / 2, m = Math.min(90, (x2 - x1) / 2);
  return `M${x1},${y1} C${x1 + m},${y1} ${x2 - m},${y2} ${x2},${y2}`;
}
function drawTopo() {
  const L = layoutTopo(AREA.area), o = areaOpts(); let g = '';
  for (const h of L.heads) g += `<text class="col-title" x="${h.x - 9}" y="58">${esc(T(h.t))} <tspan class="dev-type">${h.n}</tspan></text>`;
  for (const f of L.groups) g += `<rect class="cab-frame${f.remote ? ' remote' : ''}" x="${f.x}" y="${f.y}" width="${f.w}" height="${f.h}" rx="8"/><text class="grp-title" x="${f.x + 9}" y="${f.y + 16}">${esc(fitText(EN() ? nmEn(T(f.name)) : f.name, 11, f.w - 16))}</text>`;
  let w = '', lb = '';
  L.edges.forEach((e, i) => {
    const a = L.devs.get(e.a), b = L.devs.get(e.b); if (!a || !b) return;
    const n = e.links.length, pend = n ? e.links.some(isPending) : e.routes.some(isPending), cls = `${n ? kindOfLinks(e.links) : 'route'}${pend && o.pending ? ' pending' : ''}${n && e.links.every(l => l['状态'] === '未在用') ? ' unused' : ''}`, d = edgePath(a, b);
    w += `<g class="edge" data-e="${i}"><path class="hit" d="${d}"/><path class="wire ${cls}" style="stroke-width:${n > 1 ? Math.min(5, 1.4 + n * 0.35).toFixed(1) : 1.4}" d="${d}"/></g>`;
    if (n > 1) { const p = d.match(/-?\d+(\.\d+)?/g).map(Number), u = Math.abs(a.col - b.col) > 1 ? 0.2 : 0.5, v1 = 1 - u, bz = k => v1 ** 3 * p[k] + 3 * v1 * v1 * u * p[k + 2] + 3 * v1 * u * u * p[k + 4] + u ** 3 * p[k + 6], mx = bz(0), my = bz(1); lb += `<text class="wlabel cnt" data-e="${i}" x="${mx.toFixed(1)}" y="${(my + 3).toFixed(1)}" text-anchor="middle">×${n}</text>`; }
  });
  let nd = '';
  for (const n of L.devs.values()) {
    const d = n.d, isR = n.remote; let cnt = '';
    if (d && !isR) { const p = devPorts(d); if (p.length > 1) cnt = p.filter(a => linksAtPort(d['设备名'], a).length).length + '/' + p.length; }
    const nm = nmEn(EN() && n.route && !d ? T(n.name) : n.name), flag = d && !isR && linksOf(d['设备名']).some(isPending);
    nd += `<g class="node ${isR ? 'far' : 't-' + (TYPE_CLASS[d['类型']] || 'oth')}${n.near ? ' near' : ''}" data-n="${esc(n.id)}" tabindex="0"><rect class="nbox" x="${n.x}" y="${n.y}" width="${n.w}" height="${n.h}" rx="5"/><rect class="nbar" x="${n.x}" y="${n.y}" width="5" height="${n.h}" rx="2"/><text class="nname" x="${n.x + 12}" y="${n.y + 17}">${esc(fitText(nm, 12, n.w - 22 - (cnt ? textW(cnt, 10) + 6 : 0) - (flag ? 10 : 0)))}</text>${cnt ? `<text class="ncnt" x="${n.x + n.w - 7}" y="${n.y + 16.5}" text-anchor="end">${cnt}</text>` : ''}${flag ? `<circle class="nflag" cx="${n.x + n.w - 13 - textW(cnt, 10)}" cy="${n.y + 12.5}" r="3.5"/>` : ''}</g>`;
  }
  return { L, html: g + w + lb + nd };
}

/* ---------- layout: cabinets with front panels ---------- */
function layoutArea(area) {
  const o = areaOpts();
  const everyDev = rows('devices').filter(d => d['区域'] === area);
  const D = everyDev.filter(d => !AREA.cab || (AREA.cab === '-' ? !str(d['柜号']) : str(d['柜号']) === AREA.cab));
  const cabs = new Map();
  for (const d of D) { const c = str(d['柜号']) || ''; if (!cabs.has(c)) cabs.set(c, []); cabs.get(c).push(d); }
  const cabNames = [...cabs.keys()].sort((a, b) => (a === '') - (b === '') || coll.compare(a, b));
  const inArea = new Set(everyDev.map(d => lc(d['设备名'])));
  const PW = 27, PH = 18, PG = 3, HEAD = 24, PADX = 8, LABEL = 47, ROW_W = 2000;
  const L = { devs: new Map(), cabs: [], w: 0, h: 0, ports: new Map() };
  let x = 30, TOP = 44, rowH = 0;
  const build = cn => {
    const list = cabs.get(cn).sort((a, b) => (TYPE_RANK[a['类型']] ?? 9) - (TYPE_RANK[b['类型']] ?? 9) || coll.compare(shortName(a), shortName(b)));
    const isTerm = cn === '', per = isTerm ? 14 : 16, cols = [];
    for (let i = 0; i < list.length; i += per) cols.push(list.slice(i, i + per).map(d => {
      let ports = !isTerm || parsePortConfig(d['端口配置']).length ? devPorts(d) : [];
      if (!o.idle && !WIRE.on) ports = ports.filter(p => linksAtPort(d['设备名'], p).length);
      const panelRows = panelPortRows(d, ports);
      const stubs = o.stubs || WIRE.on ? linksOf(d['设备名']).filter(l => { const od = ['A', 'B'].map(s => str(l[s + '端设备'])).find(n => lc(n) !== lc(d['设备名'])); return od !== undefined && !inArea.has(lc(od)); }) : [];
      const cmax = Math.max(0, ...panelRows.map(r => r.slots));
      return { d, panelRows, stubs, w: Math.max(isTerm ? 190 : 170, textW(nmEn(shortName(d)), 12) + 80, PADX * 2 + LABEL + cmax * (PW + PG)), h: Math.max(isTerm && !ports.length ? 26 : HEAD + 8 + panelRows.length * (PH + PG), stubs.length * 15 + 10) };
    }));
    return cols.map(items => ({ items, colW: Math.max(...items.map(i => i.w)), stubW: items.some(i => i.stubs.length) ? 300 : 0 }));
  };
  for (const cn of cabNames) {
    const isTerm = cn === '', cols = build(cn), W = cols.reduce((s, c) => s + c.colW + c.stubW + 40, 0);
    if (x > 30 && x + W > ROW_W) { x = 30; TOP += rowH + 26; rowH = 0; }
    const cabX = x; let maxH = 0;
    for (const c of cols) {
      let y = TOP + 28;
      for (const it of c.items) {
        const box = { x, y, w: it.w, h: it.h, term: isTerm, d: it.d, stubs: it.stubs, stubX: x + it.w + 8, cab: cn, portBoxes: [] };
        L.devs.set(lc(it.d['设备名']), box);
        let ry = y + HEAD;
        for (const row of it.panelRows) {
          for (const p of row.list) { const pb = { x: x + PADX + LABEL + p.slot * (PW + PG), y: ry, w: PW, h: PH, atom: p.atom, label: p.label, media: p.media }; box.portBoxes.push(pb); L.ports.set(lc(it.d['设备名']) + '\u0001' + p.atom, pb); }
          if (row.label) box.portBoxes.push({ glabel: row.label, x: x + PADX, y: ry + PH - 5 });
          ry += PH + PG;
        }
        y += it.h + 10;
      }
      x += c.colW + c.stubW + 40; maxH = Math.max(maxH, y - TOP);
    }
    L.cabs.push({ name: cn || '现场设备 / 终端', x: cabX - 12, y: TOP, w: x - 40 - cabX + 24, h: maxH + 4, term: isTerm });
    rowH = Math.max(rowH, maxH + 4); L.w = Math.max(L.w, x); L.h = TOP + rowH + 24; x += 14;
  }
  return L;
}
function anchor(L, devName, port, toward) {
  const k = lc(devName); const box = L.devs.get(k); if (!box) return null;
  for (const a of portAtoms(port)) { const pb = L.ports.get(k + '\u0001' + a); if (pb) return { x: pb.x + pb.w / 2, y: pb.y + pb.h / 2, port: true, box }; }
  const right = toward && toward.x > box.x + box.w / 2;
  return { x: right ? box.x + box.w : box.x, y: box.y + Math.min(14, box.h / 2), port: false, box };
}
function drawPanels() {
  const o = areaOpts(), L = layoutArea(AREA.area); let g = '', ports = '', stubs = '', wires = '';
  for (const c of L.cabs) g += `<rect class="cab-frame" x="${c.x}" y="${c.y}" width="${Math.max(c.w, 60)}" height="${c.h}" rx="8"${c.term ? ' stroke-dasharray="6 5"' : ''}/><text class="cab-title" x="${c.x + 12}" y="${c.y + 19}">${esc(c.term ? T(c.name) : nmEn(c.name))}</text>`;
  for (const b of L.devs.values()) {
    const d = b.d;
    g += `<g class="node t-${TYPE_CLASS[d['类型']] || 'oth'}" data-n="${esc(lc(d['设备名']))}"><rect class="nbox" x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" rx="4"/><rect class="nbar" x="${b.x}" y="${b.y}" width="4" height="${b.h}" rx="2"/><text class="nname" x="${b.x + 11}" y="${b.y + 17}">${esc(nmEn(shortName(d)))}</text><text class="dev-type" x="${b.x + b.w - 6}" y="${b.y + 16}" text-anchor="end">${esc(T(d['类型'] || ''))}</text></g>`;
    for (const pb of b.portBoxes) {
      if (pb.glabel !== undefined) { ports += `<text class="dev-type" x="${pb.x}" y="${pb.y}" style="font-size:9px">${esc(panelRowLabel(pb.glabel))}</text>`; continue; }
      const s = portState(d, pb.atom), kind = s.kind === 'idle' ? 'idle' : (o.color ? s.kind : 'copper');
      ports += `<g class="pt" data-links="${s.links.map(x => x.link._id).join(' ')}"><rect class="pbox ${kind}${s.pending && o.pending ? ' pending' : ''}" x="${pb.x}" y="${pb.y}" width="${pb.w}" height="${pb.h}" rx="${pb.media === 'fiber' ? 1 : 3}" data-medium="${pb.media}" data-dev="${esc(d['设备名'])}" data-port="${esc(pb.atom)}"/><text class="ptxt${s.kind === 'idle' ? ' idle' : ''}" x="${pb.x + pb.w / 2}" y="${pb.y + 12.5}" text-anchor="middle">${esc(panelLabel(pb.label).slice(0, 4))}</text>${s.flag ? `<rect x="${pb.x}" y="${pb.y + pb.h - 2}" width="${pb.w}" height="2" fill="var(--warn)"/>` : ''}</g>`;
    }
    b.stubs.forEach((l, i) => {
      const side = lc(l['A端设备']) === lc(d['设备名']) ? 'A' : 'B', os = side === 'A' ? 'B' : 'A', od = dev(l[os + '端设备']);
      const a = anchor(L, d['设备名'], l[side + '端端口'], { x: b.x + b.w + 100 }), sy = b.y + 14 + i * 15, sx = b.stubX;
      const pend = isPending(l) && o.pending, k = o.color ? cableKind(l['线缆类型']) : 'mono';
      if (a) wires += `<path class="wire quiet ${pend ? 'pending' : k}" d="M${a.x},${a.y} C${a.x + 40},${a.y} ${sx - 30},${sy - 4} ${sx},${sy - 4}" data-link="${l._id}"/>`;
      const label = `${nmEn(l[side + '端端口'])} → ${od ? nmEn(areaShort(od['区域'])) + ' ' + (str(od['柜号']) ? nmEn(od['柜号']) + ' ' : '') + nmEn(shortName(od)) : nmEn(l[os + '端设备'])} ${nmEn(l[os + '端端口'])}` + (o.ids && l['线缆编号'] ? ` [${l['线缆编号']}]` : '');
      stubs += `<text class="stub${pend ? ' pending' : ''}" x="${sx + 4}" y="${sy}" data-link="${l._id}">${esc(fitText(label, 10.5, 290))}</text>`;
    });
  }
  let labels = '';
  for (const l of rows('links')) {
    const ba = L.devs.get(lc(l['A端设备'])), bb = L.devs.get(lc(l['B端设备'])); if (!ba || !bb) continue;
    const p1 = anchor(L, l['A端设备'], l['A端端口'], { x: bb.x + bb.w / 2 }), p2 = anchor(L, l['B端设备'], l['B端端口'], { x: ba.x + ba.w / 2 });
    const dx = p2.x - p1.x, near = Math.abs(dx) < 60 || ba.x === bb.x;
    const c1 = near ? Math.max(ba.x + ba.w, bb.x + bb.w) + 18 + (Math.abs(p2.y - p1.y) % 40) : p1.x + dx * 0.45, c2 = near ? c1 : p2.x - dx * 0.45;
    wires += `<path class="wire quiet ${isPending(l) && o.pending ? 'pending' : o.color ? cableKind(l['线缆类型']) : 'mono'}${l['状态'] === '未在用' ? ' unused' : ''}" d="M${p1.x},${p1.y} C${c1},${p1.y} ${c2},${p2.y} ${p2.x},${p2.y}" data-link="${l._id}"/>`;
    if (o.ids && l['线缆编号']) labels += `<text class="wlabel quiet" data-link="${l._id}" x="${((p1.x + 3 * c1 + 3 * c2 + p2.x) / 8).toFixed(1)}" y="${((p1.y + p2.y) / 2 - 3).toFixed(1)}" text-anchor="middle">${esc(l['线缆编号'])}</text>`;
  }
  return { L, html: g + ports + wires + stubs + labels };
}
function drawArea(fit) {
  const svg = $('#aSvgEl'); if (!svg) return;
  if (!S.idx.areas.includes(AREA.area)) { AREA.area = S.idx.areas[0]; buildAreaView(); return; }
  $('#aTabs').innerHTML = areaTabsHTML(); $$('#aTabs [data-a]').forEach(b => b.onclick = () => showArea(b.dataset.a));
  const topo = AREA.mode === 'topo', { L, html } = topo ? drawTopo() : drawPanels();
  const all = rows('devices').filter(d => d['区域'] === AREA.area).length;
  const title = `<text class="cab-title" x="18" y="${topo ? 28 : 26}" style="font-size:16px">${esc(EN() ? trUI(AREA.area) : AREA.area)}<tspan class="dev-type" dx="12" style="font-size:12px">${L3(`${all} 台设备`, `${all} devices`, `uređaja: ${all}`)}${AREA.cab ? ' · ' + esc(AREA.cab === '-' ? T('现场设备 / 终端') : nmEn(AREA.cab)) : ''}</tspan></text>`;
  svg.setAttribute('width', L.w); svg.setAttribute('height', L.h); svg.setAttribute('viewBox', `0 0 ${L.w} ${L.h}`);
  svg.innerHTML = title + html + '<g id="aLab"></g><g id="aEdit"></g>';
  svg.classList.toggle('showall', !topo && (areaOpts().wires || WIRE.on));
  if (!L.devs.size) svg.innerHTML = title + `<text class="dev-type" x="18" y="64">${esc(T('这里还没有登记设备'))}</text>`;
  AREA.layout = L; AREA.w = Math.max(L.w, 300); AREA.h = L.h;
  bindAreaEvents(svg);
  if (fit) { AREA.focus = null; vpFit(AREA, true); } else vpApply(AREA);
  if (AREA.focusDev) { const n = AREA.focusDev; AREA.focusDev = null; focusDevice(n, true); }
  else if (AREA.hlLink) { const l = linkById(AREA.hlLink); AREA.hlLink = null; if (l) focusLinks([l], true); }
  else applyFocus(AREA.focus);
  wireDecorate();
}
/* focus = {links:Set(link id), devs:Set(device key), label} – kept while the drawer shows the same thing */
function applyFocus(F) {
  AREA.focus = F; const svg = $('#aSvgEl'), L = AREA.layout; if (!svg || !L) return;
  svg.classList.toggle('focus', !!F); $$('.on', svg).forEach(x => x.classList.remove('on'));
  const lab = $('#aLab'); if (lab) lab.innerHTML = '';
  const hint = $('#aHint'); if (hint) { hint.innerHTML = F ? `<span data-raw="1">${esc(F.label || '')}</span> <button class="btn sm" type="button">取消选中</button>` : `<span>${AREA.mode === 'topo' ? '点设备看它接了哪里，点线看端口；滚轮缩放，拖动平移' : '点端口显示整条线路；点设备显示它的全部连线'}</span>`; const b = $('button', hint); if (b) b.onclick = () => { closeDrawer(); applyFocus(null); }; wireHint(); }
  if (!F) return;
  $$('.node', svg).forEach(n => { if (F.devs.has(n.dataset.n.replace(/^R:/, '')) || F.devs.has(n.dataset.n)) n.classList.add('on'); });
  if (AREA.mode === 'topo') {
    let t = '';
    L.edges.forEach((e, i) => {
      const hit = e.links.filter(l => F.links.has(l._id)), rt = F.routes && e.routes.length && (e.a === F.one || e.b === F.one); if (!hit.length && !rt) return;
      $$(`[data-e="${i}"]`, svg).forEach(x => x.classList.add('on'));
      if (!hit.length) return;
      // port numbers next to the far box, so labels of one device never stack up
      const far = L.devs.get(F.one ? (e.a === F.one ? e.b : e.a) : e.b), near = L.devs.get(F.one ? (e.a === F.one ? e.a : e.b) : e.a), same = Math.abs(far.x - near.x) < 5;
      const pr = l => { const me = lc(l['A端设备']) === near.id.replace(/^R:/, '') ? 'A' : 'B', f = me === 'A' ? 'B' : 'A'; const p = [l[me + '端端口'], l[f + '端端口']].map(p => p === '未记录' ? '?' : nmEn(p)); return same || far.x > near.x ? p.join('→') : p.reverse().join('←'); };
      const txt = hit.length > 2 ? pr(hit[0]) + ` ${EN() ? '+' + (hit.length - 1) : '等' + hit.length + '条'}` : hit.map(pr).join('  ');
      const left = far.x < near.x, onLeft = left || same;
      t += `<text class="plabel" x="${onLeft ? far.x + far.w + 8 : far.x - 8}" y="${far.y + far.h / 2 - 4}" text-anchor="${onLeft ? 'start' : 'end'}">${esc(txt)}</text>`;
    });
    lab.innerHTML = t;
  } else {
    $$('[data-link]', svg).forEach(x => { if (F.links.has(x.dataset.link)) x.classList.add('on'); });
    $$('.pt', svg).forEach(x => { if (x.dataset.links.split(' ').some(i => F.links.has(i))) x.classList.add('on'); });
  }
}
const focusBoxes = F => { const L = AREA.layout; return [...F.devs].flatMap(k => [L.devs.get(k), L.devs.get('R:' + k)]).filter(Boolean); };
function focusLinks(ls, center) {
  const F = { links: new Set(ls.map(l => l._id)), devs: new Set(ls.flatMap(l => [lc(l['A端设备']), lc(l['B端设备'])])), label: ls.length === 1 ? `${ls[0]['线缆编号'] || T('无编号')}` : `${ls.length} ${T('条连线')}` };
  applyFocus(F); if (center) { const b = AREA.layout.devs.get([...F.devs].find(k => AREA.layout.devs.has(k))); vpShow(AREA, b, true); }
}
function focusDevice(name, center) {
  const d = dev(name); if (!d || CUR !== 'area') return; const k = lc(d['设备名']), ls = linksOf(name), devs = new Set([k]);
  for (const l of ls) { devs.add(lc(l['A端设备'])); devs.add(lc(l['B端设备'])); }
  const L = AREA.layout; if (L.edges) for (const e of L.edges) if (e.routes.length && (e.a === k || e.b === k)) devs.add(e.a === k ? e.b : e.a);
  applyFocus({ links: new Set(ls.map(l => l._id)), devs, one: k, routes: true, label: nmEn(shortName(d)) + ' · ' + L3(ls.length + ' 条连线', ls.length + ' connections', 'veza: ' + ls.length) });
  vpShow(AREA, L.devs.get(k), center);
}
// called by the drawer: light up what it shows
function diagramFocusTrace(devName, atom, paths) {
  if (CUR !== 'area') return; const links = new Set(), devs = new Set([lc(devName)]);
  for (const p of paths) for (const s of p) { links.add(s.link._id); devs.add(lc(s.link['A端设备'])); devs.add(lc(s.link['B端设备'])); }
  applyFocus({ links, devs, label: `${nmEn(devName)} ${nmEn(atom || '未记录')}` }); vpFrame(AREA, focusBoxes(AREA.focus));
}
const linkTip = l => `<b class="mono">${esc(l['线缆编号'] || T('无编号'))}</b> · ${esc(disp('links', '线缆类型', l['线缆类型']))} · ${esc(disp('links', '状态', l['状态']))}<br>${esc(nmEn(l['A端设备']))} <span class="mono">${esc(nmEn(l['A端端口']))}</span><br>→ ${esc(nmEn(l['B端设备']))} <span class="mono">${esc(nmEn(l['B端端口']))}</span>${l['备注'] ? `<div style="color:var(--muted);margin-top:3px">${esc(str(l['备注']).slice(0, 120))}</div>` : ''}`;
const linkLine = l => `<span class="mono">${esc(l['线缆编号'])}</span> ${esc(nmEn(l['A端设备']))} <span class="mono">${esc(nmEn(l['A端端口']))}</span> → ${esc(nmEn(l['B端设备']))} <span class="mono">${esc(nmEn(l['B端端口']))}</span>`;
function bindAreaEvents(svg) {
  const tip = $('#aTip'), L = AREA.layout;
  svg.onmousemove = e => {
    if (AREA.dragged) { showTip(tip); return; }
    const w = e.target.closest('[data-link]'), p = e.target.closest('rect.pbox'), ed = e.target.closest('[data-e]'), n = e.target.closest('.node'); let html = '';
    if (w) { const l = linkById(w.dataset.link); if (l) html = linkTip(l); }
    else if (p) { const d = dev(p.dataset.dev), s = d && portState(d, p.dataset.port); html = `<b>${esc(nmEn(shortName(d)))}</b> <span class="mono">${esc(nmEn(p.dataset.port))}</span><br>` + (s && s.links.length ? s.links.map(x => `→ ${esc(nmEn(x.other.dev))} <span class="mono">${esc(nmEn(x.other.port))}</span> <span class="mono" style="color:var(--muted)">${esc(x.link['线缆编号'])}</span>`).join('<br>') : T('空闲')) + (s && s.flag ? `<br><span style="color:var(--warn)">${esc(s.flag)}</span>` : ''); }
    else if (ed) { const x = L.edges[+ed.dataset.e]; html = x.links.length === 1 ? linkTip(x.links[0]) : x.links.slice(0, 8).map(linkLine).join('<br>') + (x.links.length > 8 ? `<br>… ${x.links.length}` : '') + x.routes.map(r => `${esc(nmEn(r['起点']))} → ${esc(nmEn(r['终点']))} <span style="color:var(--muted)">${esc(T(r['状态']))}</span>`).join('<br>'); }
    else if (n) { const x = L.devs.get(n.dataset.n); if (x) html = `<b>${esc(x.d ? nmEn(x.d['设备名']) : nmEn(x.name))}</b>` + (x.d ? `<br>${esc([T(x.d['类型']), nmEn(x.d['柜号'])].filter(Boolean).join(' · '))}${x.d['备注'] ? `<div style="color:var(--muted);margin-top:3px">${esc(str(x.d['备注']).slice(0, 120))}</div>` : ''}` : ''); }
    showTip(tip, '#aWrap', e, html);
  };
  svg.onmouseleave = () => showTip(tip);
  const act = t => {
    const p = t.closest('rect.pbox'); if (p) { openTrace(p.dataset.dev, p.dataset.port); return; }
    const w = t.closest('[data-link]'); if (w) { const l = linkById(w.dataset.link); if (l) openTrace(l['A端设备'], firstAtom(l['A端端口'])); return; }
    const n = t.closest('.node'); if (n) { const x = L.devs.get(n.dataset.n); if (x && x.d) openDevice(x.d['设备名']); else if (x && x.area) showArea(x.area); return; }
    const ed = t.closest('[data-e]'); if (ed) {
      const x = L.edges[+ed.dataset.e];
      if (x.links.length === 1 && firstAtom(x.links[0]['A端端口'])) { openTrace(x.links[0]['A端设备'], firstAtom(x.links[0]['A端端口'])); return; }
      openLinksDrawer(x.links, x.routes); if (x.links.length) focusLinks(x.links); return;
    }
    closeDrawer(); applyFocus(null);
  };
  svg.onclick = e => { if (!AREA.dragged) { showTip(tip); if (WIRE.on) wireClick(e.target, e); else act(e.target); } };
  $('#aWrap').onclick = e => { if (e.target.id === 'aWrap' && !AREA.dragged) { closeDrawer(); applyFocus(null); } };
  svg.onkeydown = e => { if (e.key === 'Enter' && e.target.closest('.node')) act(e.target); };
}
function linksTableHTML(ls) { return ls.length ? `<table class="ports-table"><tbody>${ls.map(l => `<tr data-l="${l._id}"><td class="mono">${esc(l['线缆编号'])}</td><td data-raw="1">${esc(nmEn(l['A端设备']))} <span class="mono">${esc(nmEn(l['A端端口']))}</span><br>→ ${esc(nmEn(l['B端设备']))} <span class="mono">${esc(nmEn(l['B端端口']))}</span></td><td>${isPending(l) ? '<span class="chip warn">待核实</span>' : esc(l['状态'])}</td></tr>`).join('')}</tbody></table>` : ''; }
function routesTableHTML(rs) { return rs.length ? `<table class="ports-table"><tbody>${rs.map(r => `<tr data-r="${r._id}"><td data-raw="1">${esc(nmEn(r['起点']))}<br>→ ${esc(nmEn(r['终点']))}</td><td data-raw="1">${esc(nmEn(r['光缆 / 芯数']))}</td><td>${isPending(r) ? '<span class="chip warn">待核实</span>' : esc(T(str(r['层级']).replace(/（.*/, '')))}</td></tr>`).join('')}</tbody></table>` : ''; }
function bindRowLinks(body) {
  $$('tr[data-l]', body).forEach(tr => tr.onclick = () => { const l = linkById(tr.dataset.l); if (l) openTrace(l['A端设备'], firstAtom(l['A端端口'])); });
  $$('tr[data-r]', body).forEach(tr => tr.onclick = () => { UI.routes = { q: '', f: {}, sort: null }; go('routes'); flashRow('routes', tr.dataset.r); closeDrawer(); });
}
const secH = (t, n) => `<h3 class="dr-h">${t}${n !== undefined ? ` <span class="mono">${n}</span>` : ''}</h3>`;
function openLinksDrawer(ls, rs, title) {
  S.drawerCur = null;
  openDrawer(`<h2>${title || '连线明细'}</h2>`, (ls.length ? `<div>${secH('端口级连线', ls.length)}${linksTableHTML(ls)}</div>` : '') + (rs.length ? `<div>${secH('光缆去向记录', rs.length)}${routesTableHTML(rs)}</div>` : ''), bindRowLinks);
}

/* ===== 总图: areas and the cables between them, then every outside place as a tree ===== */
const MAP = { wrap: '#mWrap', svg: '#mSvgEl', minZoom: 0.7, zoom: 1, tx: 12, ty: 12, w: 0, h: 0, sel: null, edit: false, fib: null, pos: null, opts: { port: true, area: true, odf: true, belt: false } };
const CARD_W = 196, CARD_H = 92, CELL_W = 390, CELL_H = 190;
// default places of the known areas, following the ore: 碎矿 → 中间矿仓 → 磨矿 → 浮选 → 压滤 → 铜精矿
const MAP_CELL = { '一车间-碎矿区域': [0, 0], '一车间-中间矿仓': [1, 0], '一车间-浮选车间': [0, 1], '一车间-磨矿车间': [1, 1], '一车间-铜精矿泵房': [0, 2], '一车间-压滤车间': [1, 2], '二车间-破碎配电室': [2, 1], '二车间-浮选配电室': [3, 1], '二车间-磨矿配电室': [3, 0], '二车间-尾矿配电室': [3, 2] };
// where a routes row starts and ends: {sd, s, t, ed, unused, kind}; an end is {area} or {place}
let ROUTE_REV = null, ROUTE_REV_OF = null;
function routeEnds(r) {
  const lvl = str(r['层级']), kind = lvl.startsWith('区域') ? 'area' : lvl.startsWith('设备') ? 'belt' : lvl.startsWith('配线架') ? 'odf' : ''; if (!kind) return null;
  const am = aliasMap(), areas = S.idx.areas, as = a => areas.includes(a) ? { area: a } : { place: a };
  const exact = t => { const a = areas.find(x => lc(x) === lc(t)) || am.get(lc(t)); return a ? as(a) : null; };
  const rd = v => { v = str(v).trim(); return v ? dev(v) || dev(v.split(/\s+/)[0]) : null; };
  const from = str(r['起点']).trim(), to = str(r['终点']).trim();
  if (kind !== 'odf') return { kind, r, s: exact(from) || { place: from }, t: exact(to) || { place: to } };
  const sd = rd(from), ed = rd(to), own = sd && str(sd['区域']), s = own ? { area: own } : exact(from) || { place: from };
  if (/未使用/.test(to)) return { kind, r, sd, s, t: { place: to }, unused: true };
  let t = str(r['终点对应本表区域']) ? as(r['终点对应本表区域']) : ed && str(ed['区域']) ? { area: ed['区域'] } : null, far = ed;
  if (!t) {
    const txt = to.replace(/[？?]+$/, '').trim(), ws = (str(own).match(/^(一车间|二车间)/) || [''])[0], keys = [...am.keys()].filter(k => k.length >= 2).sort((a, b) => b.length - a.length);
    const loose = x => { const k = keys.find(k => lc(x).startsWith(k)); return k ? as(am.get(k)) : null; };
    // “浮选” written in a 二车间 cabinet means 二车间浮选 before it means anything else
    t = (ws ? exact(ws + txt) || loose(ws + txt) : null) || exact(txt) || loose(txt);
    if (t && t.area) far = routeFarDevice(t.area, to);
    if (!t && sd) { const back = routeBack().get(lc(sd['设备名'])); if (back && [...am].some(([k, a]) => a === back.area && k.includes(lc(txt)))) { t = { area: back.area }; far = back.dev; } }
    if (!t) { const m = txt.match(/^(一车间|二车间)-?(.+)$/), x = m && loose(m[2]); if (x && x.area && x.area.startsWith(m[1])) { t = x; far = routeFarDevice(x.area, to); } }
    if (!t) t = { place: to };
  }
  return { kind, r, sd, s, t, ed: far };
}
// “…3#柜4#OFD” inside a destination text → that device, when the area has exactly one
function routeFarDevice(area, txt) {
  const m = str(txt).match(/(?:(\d+)#柜|网络柜)\s*(\d+)#OFD/i); if (!m) return null; const cab = m[1] ? +m[1] + '#柜' : '网络柜';
  const c = rows('devices').filter(d => d['区域'] === area && str(d['柜号']) === cab && lc(shortName(d)) === lc(m[2] + '#OFD')); return c.length === 1 ? c[0] : null;
}
// device → area whose own record names this device as its far end
function routeBack() {
  if (ROUTE_REV && ROUTE_REV_OF === S.idx) return ROUTE_REV; const m = ROUTE_REV = new Map(); ROUTE_REV_OF = S.idx;
  for (const r of rows('routes')) { if (!str(r['层级']).startsWith('配线架')) continue; const R = routeEnds(r); if (R && R.sd && R.sd['区域'] && R.t.area && R.ed) m.set(lc(R.ed['设备名']), { area: R.sd['区域'], dev: R.sd }); }
  return m;
}
const endId = e => e.area ? 'A:' + e.area : 'X:' + lc(e.place).trim();
function mapGraph() {
  const W = MAP.opts, nodes = new Map(), pairs = new Map(), spare = [];
  const node = e => { const id = endId(e); if (!nodes.has(id)) nodes.set(id, { id, area: e.area, label: e.area ? areaShort(e.area) : e.place, nb: [] }); return id; };
  const pair = (a, b) => { const k = [a, b].sort().join('\u0001'); let p = pairs.get(k); if (!p) { pairs.set(k, p = { id: 'E' + encodeURIComponent(k), a, b, links: [], cables: [], odf: [] }); nodes.get(a).nb.push(p); nodes.get(b).nb.push(p); } return p; };
  S.idx.areas.forEach(a => node({ area: a }));
  if (W.port) for (const l of rows('links')) { const a = dev(l['A端设备']), b = dev(l['B端设备']); if (!a || !b || !a['区域'] || !b['区域'] || a['区域'] === b['区域']) continue; pair(node({ area: a['区域'] }), node({ area: b['区域'] })).links.push(l); }
  for (const r of rows('routes')) {
    const R = routeEnds(r); if (!R || !W[R.kind]) continue; if (R.unused) { spare.push(R); continue; }
    if (!endId(R.s).slice(2) || !endId(R.t).slice(2) || endId(R.s) === endId(R.t)) continue;
    const p = pair(node(R.s), node(R.t)); (R.kind === 'odf' ? p.odf : p.cables).push(R);
  }
  for (const p of pairs.values()) {
    p.other = id => p.a === id ? p.b : p.a; p.pending = p.links.some(isPending) || [...p.cables, ...p.odf].some(R => isPending(R.r));
    p.allPending = [...p.links, ...[...p.cables, ...p.odf].map(R => R.r)].every(isPending);
    p.cores = [...new Set(p.cables.map(R => str(R.r['光缆 / 芯数'])).filter(Boolean))]; p.panels = [...new Set(p.odf.map(R => R.sd ? (str(R.sd['柜号']) ? R.sd['柜号'] + ' ' : '') + shortName(R.sd) : ''))].filter(Boolean);
  }
  return { nodes, pairs: [...pairs.values()], spare };
}
function mapCards() {
  const pos = new Map(), saved = MAP.pos || (S.state.layout && S.state.layout.v === 2 ? S.state.layout : {}), taken = {};
  for (const a of S.idx.areas) {
    let c = MAP_CELL[a]; if (!c) { const w2 = a.startsWith('二车间'), base = w2 ? 2 : 0, i = taken[base] = (taken[base] || 0) + 1; c = [base + (i - 1) % 2, 3 + Math.floor((i - 1) / 2)]; }
    const s = saved['A:' + a]; pos.set('A:' + a, s ? { x: s.x, y: s.y, w: CARD_W, h: CARD_H } : { x: 40 + c[0] * CELL_W + (c[0] > 1 ? 40 : 0), y: 76 + c[1] * CELL_H, w: CARD_W, h: CARD_H });
  }
  return pos;
}
// outside places: breadth-first trees rooted at areas; a cable that would close a ring becomes a “↗” leaf
function mapTrees(G) {
  const seen = new Set([...G.nodes.values()].filter(n => n.area).map(n => n.id)), used = new Set(), trees = [], byLabel = (a, b) => coll.compare(a.label, b.label);
  const grow = roots => {
    let q = roots;
    while (q.length) {
      const next = [];
      for (const t of q) for (const p of G.nodes.get(t.id).nb) {
        const oid = p.other(t.id), on = G.nodes.get(oid); if (used.has(p) || (G.nodes.get(t.id).area && on.area)) continue; used.add(p);
        const c = { id: oid, label: on.label, area: on.area, p, kids: [], ref: seen.has(oid) }; t.kids.push(c); if (!c.ref) { seen.add(oid); next.push(c); }
      }
      q = next;
    }
  };
  const roots = [...G.nodes.values()].filter(n => n.area).map(n => ({ id: n.id, label: n.label, area: n.area, kids: [] })); grow(roots);
  trees.push(...roots.filter(t => t.kids.length));
  for (;;) {
    const rest = [...G.nodes.values()].filter(n => !seen.has(n.id)); if (!rest.length) break;
    const top = rest.sort((a, b) => b.nb.length - a.nb.length || byLabel(a, b))[0], t = { id: top.id, label: top.label, kids: [] }; seen.add(top.id); grow([t]); trees.push(t);
  }
  const RH = 32;
  for (const t of trees) {
    const lv = [], measure = (n, d) => {
      const nm = (n.ref ? '↗ ' : '') + nmEn(n.label); n.text = fitText(nm, 12, 210); n.bw = Math.min(236, textW(n.text, 12) + 22);
      const L = lv[d] || (lv[d] = { bw: 0, lab: 0 }); L.bw = Math.max(L.bw, n.bw);
      if (n.p) { const c = [...n.p.cores.map(nmEn), ...n.p.panels.map(nmEn)]; n.lab = fitText(c.length > 2 ? c.slice(0, 2).join(' · ') + ' …' : c.join(' · '), 10, 170); L.lab = Math.max(L.lab, textW(n.lab, 10)); }
      n.kids.forEach(k => measure(k, d + 1));
    }; measure(t, 0);
    let x = 0; lv.forEach(L => { if (L.lab || x) x += L.lab + 42; L.x = x; x += L.bw; }); t.w = x + 28;
    let row = 0; const put = (n, d) => { n.x = lv[d].x + 14; if (!n.kids.length) n.row = row++; else { n.kids.forEach(k => put(k, d + 1)); n.row = (n.kids[0].row + n.kids.at(-1).row) / 2; } n.y = 12 + n.row * RH; };
    put(t, 0); t.h = row * RH + 18;
  }
  return trees;
}
function packTrees(trees, W) {
  const G = 20, sky = Array(Math.ceil(W / G)).fill(0);
  const order = trees.map((t, i) => [t, i]).sort((a, b) => b[0].h - a[0].h || a[1] - b[1]).map(x => x[0]);
  for (const t of order) {
    const n = Math.min(sky.length, Math.ceil((t.w + 18) / G)); let bx = 0, by = Infinity;
    for (let i = 0; i + n <= sky.length; i++) { const y = Math.max(...sky.slice(i, i + n)); if (y < by) { by = y; bx = i; } }
    t.ox = bx * G; t.oy = by; for (let i = bx; i < bx + n; i++) sky[i] = by + t.h + 18;
  }
  return Math.max(0, ...sky);
}
function buildMapView() {
  const v = $('#v-map'), o = MAP.opts, ck = (k, t) => `<label><input type="checkbox" data-k="${k}"${o[k] ? ' checked' : ''}>${t}</label>`;
  v.innerHTML = `<div class="fbar">${ck('port', '端口级跨区连线')}${ck('area', '光缆总图（区域级）')}${ck('odf', '配线架级去向')}${ck('belt', '皮带系统')}
    <span class="spacer"></span><span class="legend"><span><i class="l" style="border-top-width:4px"></i>有端口记录</span><span><i class="lc"></i>只有光缆记录</span><span><i class="lp"></i>待核实</span></span>
    ${MAP.edit ? '<button class="btn sm" id="mReset">恢复默认位置</button><button class="btn sm" id="mCancel">取消</button><button class="btn sm primary" id="mDone">保存布局</button>' : `${S.readOnlyHard ? '' : `<button class="btn sm${MAP.fib ? ' primary' : ''}" type="button" id="mFibBtn" data-raw="1" aria-pressed="${!!MAP.fib}">${L3('连接光缆', 'Connect cables', 'Povezivanje kablova')}</button>`}<button class="btn sm" id="mEdit" title="拖动区域卡片，改变总图上的位置"${MAP.fib ? ' disabled' : ''}>调整位置</button><button class="btn sm" id="mSvg">导出 SVG</button>`}</div>
    <div class="diag-wrap" id="mWrap"><svg id="mSvgEl" data-raw="1" xmlns="http://www.w3.org/2000/svg"></svg><div class="diag-tip" id="mTip"></div><div class="diag-hint" id="mHint"></div>${ZOOMCTL}</div>`;
  $$('[data-k]', v).forEach(c => c.onchange = () => { o[c.dataset.k] = c.checked; drawMap(false); });
  const on = (id, f) => { const b = $(id); if (b) b.onclick = f; };
  const read = () => Object.fromEntries([...mapCards()].map(([k, p]) => [k, { x: Math.round(p.x), y: Math.round(p.y) }]));
  const redo = () => { const z = [MAP.zoom, MAP.tx, MAP.ty]; buildMapView(); [MAP.zoom, MAP.tx, MAP.ty] = z; vpApply(MAP); };
  on('#mFibBtn', () => fibToggle(!MAP.fib));
  on('#mEdit', () => { MAP.edit = true; MAP.pos = read(); closeDrawer(); MAP.sel = null; redo(); });
  on('#mCancel', () => { MAP.edit = false; MAP.pos = null; redo(); });
  on('#mReset', () => { MAP.pos = {}; MAP.pos = read(); drawMap(false); });
  on('#mDone', () => {
    const val = JSON.stringify({ v: 2, ...MAP.pos }), old = JSON.stringify(S.state.layout || null); MAP.edit = false; MAP.pos = null;
    if (val !== old) { commit([{ t: 'meta', key: 'layout', old, val }], '保存总图布局'); toast(T('布局已记下，保存后生效')); } redo();
  });
  on('#mSvg', () => exportSvg('#mSvgEl', L3('全厂网络总图.svg', 'site_map.svg', 'mapa_mreze.svg')));
  MAP.grab = (t, e) => { if (MAP.fib) return fibGrab(t, e); const c = MAP.edit && t.closest('.card-node'); if (!c) return null; const p = mapCards().get(c.dataset.n); return { id: c.dataset.n, x: p.x, y: p.y }; };
  MAP.dropItem = (it, e) => { if (it.fib) fibDrop(it, e); };
  MAP.moveItem = (it, dx, dy, e) => { if (it.fib) { fibMove(it, dx, dy, e); return; } MAP.pos[it.id] = { x: Math.max(30, Math.round((it.x + dx) / 10) * 10), y: Math.max(70, Math.round((it.y + dy) / 10) * 10) }; drawMap(false); };
  vpBind(MAP); bindZoomCtl(MAP); drawMap(true);
}
function borderPoint(b, tx, ty) { const cx = b.x + b.w / 2, cy = b.y + b.h / 2, dx = tx - cx, dy = ty - cy, k = Math.min(dx ? b.w / 2 / Math.abs(dx) : 9e9, dy ? b.h / 2 / Math.abs(dy) : 9e9); return [cx + dx * k, cy + dy * k]; }
function drawMap(fit) {
  const svg = $('#mSvgEl'); if (!svg) return;
  const G = mapGraph(), P = mapCards(), all = [...P.values()]; let g = '', e = '', lab = '';
  const coreW = Math.max(0, ...all.map(p => p.x + p.w)) + 40, coreH = Math.max(0, ...all.map(p => p.y + p.h)) + 30;
  g += `<text class="cab-title" x="20" y="28" style="font-size:16px">${esc(T('车间之间的连接'))}<tspan class="dev-type" dx="12" style="font-size:12px">${esc(T('点区域看明细，双击进入区域图'))}</tspan></text>`;
  for (const ws of ['一车间', '二车间']) {
    const b = [...P].filter(([k]) => k.startsWith('A:' + ws)).map(x => x[1]); if (!b.length) continue;
    const x0 = Math.min(...b.map(p => p.x)) - 20, y0 = Math.min(...b.map(p => p.y)) - 30, x1 = Math.max(...b.map(p => p.x + p.w)) + 20, y1 = Math.max(...b.map(p => p.y + p.h)) + 18;
    g += `<rect class="ws-frame" x="${x0}" y="${y0}" width="${x1 - x0}" height="${y1 - y0}" rx="12"/><text class="grp-title" x="${x0 + 14}" y="${y0 + 19}" style="font-size:13px">${esc(T(ws))}</text>`;
  }
  for (const p of G.pairs) {
    const a = P.get(p.a), b = P.get(p.b); if (!a || !b) continue;
    const [x1, y1] = borderPoint(a, b.x + b.w / 2, b.y + b.h / 2), [x2, y2] = borderPoint(b, a.x + a.w / 2, a.y + a.h / 2), n = p.links.length;
    const cls = `${n ? 'fiber' : 'cable'}${p.allPending ? ' pending' : ''}`, d = `M${x1.toFixed(1)},${y1.toFixed(1)} L${x2.toFixed(1)},${y2.toFixed(1)}`;
    e += `<g class="edge" data-p="${p.id}"><path class="hit" d="${d}"/><path class="wire ${cls}" style="stroke-width:${n ? Math.min(7, 2.4 + n * 0.45).toFixed(1) : 2}" d="${d}"/></g>`;
    const t = []; if (n) t.push([L3(`${n} 条端口连线`, `${n} port link${n > 1 ? 's' : ''}`, `veza: ${n}`), 'b']); if (p.cores.length) t.push([fitText(p.cores.map(nmEn).join(' · '), 10, 160), '']); if (!n && !p.cores.length && p.odf.length) t.push([L3('配线架记录', 'panel record', 'zapis o ODF-u'), '']); if (p.pending) t.push([T(p.allPending ? '待核实' : '部分待核实'), 'w']);
    const w = Math.max(...t.map(x => textW(x[0], 10.5))) + 14, h = t.length * 14 + 6, mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    lab += `<g class="elabel" data-p="${p.id}"><rect x="${mx - w / 2}" y="${my - h / 2}" width="${w}" height="${h}" rx="5"/>${t.map((x, i) => `<text class="${x[1]}" x="${mx}" y="${my - h / 2 + 14 + i * 14}" text-anchor="middle">${esc(x[0])}</text>`).join('')}</g>`;
  }
  let c = '';
  for (const [id, p] of P) {
    const a = id.slice(2), ds = rows('devices').filter(d => d['区域'] === a), names = new Set(ds.map(d => lc(d['设备名']))), ls = rows('links').filter(l => names.has(lc(l['A端设备'])) || names.has(lc(l['B端设备']))), pend = ls.filter(isPending).length, cn = new Set(ds.map(d => str(d['柜号'])).filter(Boolean)).size, sw = ds.filter(d => d['类型'] === '交换机').length;
    c += `<g class="card-node" data-n="${esc(id)}" tabindex="0"><rect class="nbox" x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="8"/><text class="card-name" x="${p.x + 13}" y="${p.y + 26}"${EN() ? ' style="font-size:12.5px"' : ''}>${esc(fitText(nmEn(areaShort(a)), EN() ? 12.5 : 15, p.w - (pend ? EN() ? 46 : 92 : 20)))}</text>${pend ? `<g class="badge"><title>${EN() ? pend + ' connections to verify' : pend + ' 条连线待核实'}</title><rect x="${p.x + p.w - (EN() ? 36 : 74)}" y="${p.y + 12}" width="${EN() ? 26 : 64}" height="18" rx="9"/><text x="${p.x + p.w - (EN() ? 23 : 42)}" y="${p.y + 25}" text-anchor="middle">${EN() ? '' : '待核实 '}${pend}</text></g>` : ''}<text class="dev-type" x="${p.x + 13}" y="${p.y + 47}">${EN() ? L3('', `${ds.length} devices · ${cn} cab. · ${sw} sw.`, `uređaja ${ds.length} · ormara ${cn} · svičeva ${sw}`) : `${ds.length} 台设备 · ${cn} 柜 · ${sw} 交换机`}</text>${MAP.edit ? `<text class="dev-type" x="${p.x + 13}" y="${p.y + 76}">${esc(T('按住拖动'))}</text>` : `<g class="enter" data-enter="${esc(a)}"><rect x="${p.x + 10}" y="${p.y + 58}" width="${p.w - 20}" height="25" rx="5"/><text x="${p.x + p.w / 2}" y="${p.y + 75}" text-anchor="middle">${esc(T('打开区域图'))} →</text></g>`}</g>`;
  }
  // outside places
  const trees = mapTrees(G), TW = Math.max(coreW, 1660), th = packTrees(trees, TW - 20), oy = coreH + 56; let tr = '';
  if (trees.length) tr += `<text class="cab-title" x="20" y="${oy - 14}" style="font-size:16px">${esc(T('通往外部地点的光缆'))}<tspan class="dev-type" dx="12" style="font-size:12px">${esc(T('从左往右走；线上是芯数或配线架；↗ 表示该地点已画在别处'))}</tspan></text>`;
  MAP.at = new Map(); for (const [k, p] of P) MAP.at.set(k, p);
  const drawT = (n, ox, oyy, par) => {
    const x = ox + n.x, y = oyy + n.y; if (!n.ref && !MAP.at.has(n.id)) MAP.at.set(n.id, { x, y, w: n.bw, h: 24 });
    if (par) { const px = ox + par.x + par.bw, py = oyy + par.y + 12, my = y + 12, bx = px + 14, n0 = n.p, d = `M${px},${py} H${bx} V${my} H${x}`; tr += `<g class="edge" data-p="${n0.id}"><path class="hit" d="${d}"/><path class="wire ${n0.cables.length ? 'cable' : 'route'}${n0.allPending ? ' pending' : ''}" d="${d}"/>${n.lab ? `<text class="tlab" x="${x - 9}" y="${my - 4}" text-anchor="end">${esc(n.lab)}</text>` : ''}</g>`; }
    tr += `<g class="place${n.area ? ' isarea' : ''}${n.ref ? ' ref' : ''}" data-n="${esc(n.id)}" tabindex="0"><rect class="nbox" x="${x}" y="${y}" width="${n.bw}" height="24" rx="${n.area ? 5 : 12}"/><text class="nname" x="${x + n.bw / 2}" y="${y + 16.5}" text-anchor="middle">${esc(n.text)}</text></g>`;
    n.kids.forEach(k => drawT(k, ox, oyy, n));
  };
  for (const t of trees) { tr += `<rect class="tree-bg" x="${20 + t.ox}" y="${oy + t.oy}" width="${t.w}" height="${t.h}" rx="8"/>`; drawT(t, 20 + t.ox, oy + t.oy); }
  MAP.w = Math.max(TW, 20 + Math.max(0, ...trees.map(t => t.ox + t.w)) + 20); MAP.h = trees.length ? oy + th + 10 : coreH; MAP.G = G;
  svg.setAttribute('width', MAP.w); svg.setAttribute('height', MAP.h); svg.setAttribute('viewBox', `0 0 ${MAP.w} ${MAP.h}`);
  svg.innerHTML = g + e + lab + c + tr + '<g id="mFib"></g>'; svg.classList.toggle('editing', MAP.edit);
  bindMapEvents(svg); if (fit) vpFit(MAP, true); else vpApply(MAP);
  if (MAP.sel && !G.nodes.has(MAP.sel) && !G.pairs.some(p => p.id === MAP.sel)) MAP.sel = null;
  applyMapFocus();
}
function applyMapFocus() {
  const svg = $('#mSvgEl'), G = MAP.G; if (!svg || !G) return; const id = MAP.sel; svg.classList.toggle('focus', !!id); $$('.on', svg).forEach(x => x.classList.remove('on'));
  $('#mHint').innerHTML = MAP.edit ? '<span>拖动区域卡片到合适的位置，再点“保存布局”</span>' : id ? '<button class="btn sm" type="button">取消选中</button>' : '<span>滚轮缩放，拖动平移；上方搜索可直接定位设备、线缆和地点</span>';
  const b = $('#mHint button'); if (b) b.onclick = () => mapSelect(null);
  fibDraw();
  if (!id) return; const n = G.nodes.get(id), ps = n ? n.nb : G.pairs.filter(p => p.id === id), ns = new Set(n ? [id] : []); ps.forEach(p => { ns.add(p.a); ns.add(p.b); });
  $$('[data-p]', svg).forEach(x => { if (ps.some(p => p.id === x.dataset.p)) x.classList.add('on'); }); $$('[data-n]', svg).forEach(x => { if (ns.has(x.dataset.n)) x.classList.add('on'); if (x.dataset.n === id) x.classList.add('on'); });
}
function mapSelect(id, center) {
  MAP.sel = id; if (!id) { closeDrawer(); applyMapFocus(); return; }
  const G = MAP.G, n = G.nodes.get(id), p = G.pairs.find(p => p.id === id); if (!n && !p) { MAP.sel = null; return; }
  if (p && !S.readOnlyHard) fibDrawer(p);
  else if (p) openLinksDrawer(p.links, [...p.cables, ...p.odf].map(R => R.r), `<span data-raw="1">${esc(nmEn(G.nodes.get(p.a).label))} ↔ ${esc(nmEn(G.nodes.get(p.b).label))}</span>`);
  else openMapNode(n);
  MAP.sel = id; applyMapFocus(); if (n) vpShow(MAP, MAP.at.get(id), center);
}
function openMapNode(n) {
  const G = MAP.G, spare = G.spare.filter(R => R.s.area && 'A:' + R.s.area === n.id), nb = n.nb.map(p => `<div class="nbr"><button type="button" class="lnk2" data-go="${esc(p.other(n.id))}" data-raw="1">${esc(nmEn(G.nodes.get(p.other(n.id)).label))}</button><span class="mut" data-raw="1">${esc([p.links.length ? L3(p.links.length + ' 条端口连线', p.links.length + ' port links', 'veza: ' + p.links.length) : '', ...p.cores.map(nmEn), ...p.panels.map(nmEn)].filter(Boolean).join(' · '))}</span>${p.allPending ? '<span class="chip warn">待核实</span>' : p.pending ? '<span class="chip warn">部分待核实</span>' : ''}<button type="button" class="btn sm" data-pair="${p.id}">明细</button></div>`).join('');
  let head = '', cabs = '';
  if (n.area) {
    const ds = rows('devices').filter(d => d['区域'] === n.area), by = new Map(); ds.forEach(d => { const c = str(d['柜号']); if (!by.has(c)) by.set(c, []); by.get(c).push(d); });
    head = `<div class="btngroup"><button class="btn primary" id="mnOpen">打开区域图</button><button class="btn" id="mnLinks">连接表</button></div>`;
    cabs = `<div>${secH('机柜和设备', ds.length)}${[...by].sort((a, b) => !a[0] - !b[0] || coll.compare(a[0], b[0])).map(([c, l]) => `<details class="cab-d"><summary>${c ? `<span data-raw="1">${esc(nmEn(c))}</span>` : '<span>现场设备 / 终端</span>'} <span class="mono">${l.length}</span></summary><div class="chips">${l.sort((a, b) => coll.compare(shortName(a), shortName(b))).map(d => `<button type="button" class="chip" data-dev="${esc(d['设备名'])}" data-raw="1">${esc(nmEn(shortName(d)))}</button>`).join('')}</div></details>`).join('')}</div>`;
  }
  S.drawerCur = { t: 'map', id: n.id };
  openDrawer(`<h2 data-raw="1">${esc(nmEn(n.area ? n.area : n.label))}</h2>${n.area ? '' : '<div class="mut" style="font-size:12px">光缆总图中的地点（不在本台账的区域里）</div>'}`, `${head}<div>${secH('通往', n.nb.length)}${nb || '<div class="mut">没有登记去向</div>'}</div>${spare.length ? `<div>${secH('未使用的配线架', spare.length)}${routesTableHTML(spare.map(R => R.r))}</div>` : ''}${cabs}`, body => {
    const on = (s, f) => { const b = $(s, body); if (b) b.onclick = f; }; on('#mnOpen', () => showArea(n.area)); on('#mnLinks', () => { UI.links = { q: '', f: { _area: n.area }, sort: null }; closeDrawer(); go('links'); });
    $$('[data-go]', body).forEach(b => b.onclick = () => mapSelect(b.dataset.go)); $$('[data-pair]', body).forEach(b => b.onclick = () => mapSelect(b.dataset.pair));
    $$('[data-dev]', body).forEach(b => b.onclick = () => { const d = dev(b.dataset.dev); showArea(d['区域'], null, d['设备名']); openDevice(d['设备名']); }); bindRowLinks(body);
  });
}
function bindMapEvents(svg) {
  const tip = $('#mTip');
  svg.onclick = e => {
    if (MAP.dragged || MAP.edit) return; showTip(tip);
    if (MAP.fib) { const n = e.target.closest('[data-n]'); if (n) { fibClick(n.dataset.n); return; } }
    const en = e.target.closest('[data-enter]'); if (en) { showArea(en.dataset.enter); return; }
    const n = e.target.closest('[data-n]'), p = e.target.closest('[data-p]');
    if (n) { const far = n.classList.contains('ref') || n.classList.contains('isarea'); mapSelect(n.dataset.n, far); } else if (p) mapSelect(p.dataset.p); else mapSelect(null);
  };
  svg.ondblclick = e => { const n = e.target.closest('[data-n]'); if (n && !MAP.edit && !MAP.fib && n.dataset.n.startsWith('A:')) showArea(n.dataset.n.slice(2)); };
  svg.onkeydown = e => { const n = e.target.closest('[data-n]'); if (e.key === 'Enter' && n && !MAP.edit) MAP.fib ? fibClick(n.dataset.n) : mapSelect(n.dataset.n); };
  $('#mWrap').onclick = e => { if (e.target.id === 'mWrap' && !MAP.dragged && !MAP.edit) mapSelect(null); };
  svg.onmousemove = e => {
    const x = !MAP.dragged && e.target.closest('[data-p]'), p = x && MAP.G.pairs.find(p => p.id === x.dataset.p), n = !MAP.dragged && e.target.closest('.place'); let h = '';
    if (p) h = `<b>${esc(nmEn(MAP.G.nodes.get(p.a).label))} ↔ ${esc(nmEn(MAP.G.nodes.get(p.b).label))}</b>` + (p.links.length ? '<br>' + p.links.slice(0, 6).map(linkLine).join('<br>') + (p.links.length > 6 ? `<br>… ${p.links.length}` : '') : '') + [...p.cables, ...p.odf].slice(0, 6).map(R => `<br>${esc(nmEn(R.r['起点']))} → ${esc(nmEn(R.r['终点']))} ${esc(nmEn(R.r['光缆 / 芯数']))}`).join('');
    else if (n) { const q = MAP.G.nodes.get(n.dataset.n); if (q) h = `<b>${esc(nmEn(q.label))}</b>`; }
    showTip(tip, '#mWrap', e, h);
  };
  svg.onmouseleave = () => showTip(tip);
}

/* ===== search box in the top bar: device / IP / cable number / place ===== */
function searchLedger(q) {
  const w = lc(q).split(/\s+/).filter(Boolean); if (!w.length) return []; const out = [], flat = lc(q).trim();
  const score = (main, rest) => { const m = lc(main), all = m + ' ' + lc(rest); if (!w.every(x => all.includes(x))) return -1; return m === flat ? 0 : m.startsWith(flat) ? 1 : m.split('/').at(-1).startsWith(flat) ? 2 : w.every(x => m.includes(x)) ? 3 : 4; };
  const add = (s, k, t, sub, go) => { if (s >= 0) out.push({ s, k, t, sub, go }); };
  for (const a of S.idx.areas) add(score(a, nmEn(a)), '区域', nmEn(a), '', () => showArea(a));
  for (const d of rows('devices')) { const n = str(d['设备名']); if (!n) continue; add(score(n, [nmEn(n), d['别名'], d['类型'], d['柜号'], d['区域'], d['备注']].join(' ')), '设备', nmEn(n), [T(d['类型']), nmEn(areaShort(d['区域'])), str(d['备注']).slice(0, 40)].filter(Boolean).join(' · '), () => { if (d['区域']) showArea(d['区域'], null, n); openDevice(n); }); }
  for (const r of rows('ips')) { const ip = str(r['IP 地址']); if (!ip) continue; const n = str(r['对应设备']); add(score(ip, [n, nmEn(n), r['用途 / 名称'], disp('ips', '用途 / 名称', r['用途 / 名称']), r['位置'], r['MAC 地址'], r['备注']].join(' ')), 'IP', ip, [disp('ips', '用途 / 名称', r['用途 / 名称']), nmEn(n)].map(str).filter(Boolean).join(' · '), () => { UI.ips = { q: ip, f: {}, sort: null }; closeDrawer(); go('ips'); if (dev(n)) openDevice(n); }); }
  for (const l of rows('links')) { const id = str(l['线缆编号']); if (!id) continue; const was = oldNumbers(l), hit = was.find(o => lc(o) === flat); add(hit ? 0 : score(id, was.join(' ')), '线缆', id, `${was.length ? `(${was.join(', ')}) ` : ''}${nmEn(l['A端设备'])} ${nmEn(l['A端端口'])} → ${nmEn(l['B端设备'])} ${nmEn(l['B端端口'])}`, () => { const d = dev(l['A端设备']), at = firstAtom(l['A端端口']); if (d && d['区域']) showArea(d['区域'], l._id); if (at) openTrace(l['A端设备'], at); }); }
  const keep = { ...MAP.opts }; Object.assign(MAP.opts, { area: true, odf: true, belt: true, port: false }); const G = mapGraph(); Object.assign(MAP.opts, keep);
  for (const n of G.nodes.values()) if (!n.area) add(score(n.label, nmEn(n.label)), '地点', nmEn(n.label), T('外部地点'), () => { closeDrawer(); MAP.edit = false; MAP.pos = null; MAP.opts.area = MAP.opts.odf = true; if (n.nb.every(p => p.cables.every(R => R.kind === 'belt') && !p.odf.length)) MAP.opts.belt = true; go('map'); mapSelect(n.id, true); });
  return out.sort((a, b) => a.s - b.s || coll.compare(a.t, b.t));
}
function bindSearch() {
  const inp = $('#q'), box = $('#qRes'); let list = [], cur = 0;
  const hide = () => { box.classList.remove('show'); };
  const pick = i => { const x = list[i]; if (!x) return; hide(); inp.blur(); x.go(); };
  const mark = () => $$('button', box).forEach((b, i) => { b.setAttribute('aria-selected', i === cur); if (i === cur) b.scrollIntoView({ block: 'nearest' }); });
  const draw = () => {
    if (!inp.value.trim()) { hide(); return; } const all = searchLedger(inp.value); list = all.slice(0, 40); cur = 0;
    box.innerHTML = list.length ? list.map(x => `<button type="button"><i>${esc(T(x.k))}</i><span><b>${esc(x.t)}</b>${x.sub ? `<small>${esc(x.sub)}</small>` : ''}</span></button>`).join('') + (all.length > 40 ? `<div class="mut">${L3(`共 ${all.length} 条，只列前 40 条`, `${all.length} matches, first 40 shown`, `ukupno ${all.length}, prikazano prvih 40`)}</div>` : '') : `<div class="mut">${esc(T('没有找到。可以输入设备名、IP、线缆编号或地点'))}</div>`;
    box.classList.add('show'); mark(); $$('button', box).forEach((b, i) => { b.onmousedown = e => e.preventDefault(); b.onclick = () => pick(i); }); // 等 click 再选：手机上划动列表不算点（用户 2026-12-23）
  };
  let t; inp.oninput = () => { clearTimeout(t); t = setTimeout(draw, 80); }; inp.onfocus = () => { inp.select(); draw(); }; inp.onblur = hide;
  inp.onkeydown = e => { if (e.isComposing) return; if (e.key === 'ArrowDown') { cur = Math.min(list.length - 1, cur + 1); mark(); e.preventDefault(); } else if (e.key === 'ArrowUp') { cur = Math.max(0, cur - 1); mark(); e.preventDefault(); } else if (e.key === 'Enter') { clearTimeout(t); draw(); pick(cur); } else if (e.key === 'Escape') { inp.value = ''; hide(); inp.blur(); } };
  document.addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k' || (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName))) { e.preventDefault(); inp.focus(); } });
  const fb = $('#btnFile'), fm = $('#fileMenu'); fb.onclick = () => fm.classList.toggle('show'); fm.addEventListener('click', () => fm.classList.remove('show'));
  document.addEventListener('pointerdown', e => { if (!e.target.closest('.filewrap')) fm.classList.remove('show'); });
}
Object.assign(UI_EN, {
  '连接拓扑': 'Topology', '机柜面板': 'Cabinet panels', '机柜': 'Cabinet', '全部': 'All', '显示全部连线': 'Show all cables', '导出图纸 ▾': 'Export ▾', '导出图纸': 'Export drawings', '取消选中': 'Clear selection',
  'CAD 图纸包含全部区域和总图。SVG 只导出当前看到的这张图。': 'The CAD file covers all areas and the site map. SVG exports only the diagram on screen.',
  '配线架 ODF': 'Patch panels (ODF)', '收发器 / 光端机': 'Transceivers', '服务器 · PLC · 终端': 'Servers · PLC · endpoints', '现场设备 / 终端': 'Field devices / terminals', '外部地点': 'Outside places', '不在设备清单': 'Not in device list', '（具体配线架未对应）': '(panel not identified)',
  '点设备看它接了哪里，点线看端口；滚轮缩放，拖动平移': 'Click a device to see its connections, a line for its ports; wheel to zoom, drag to pan', '点端口显示整条线路；点设备显示它的全部连线': 'Click a port to show the whole path; click a device to show all its cables',
  '无编号': 'No ID', '条连线': 'connections', '连线明细': 'Connection details', '端口级连线': 'Port-level connections', '光缆去向记录': 'Fibre route records', '这里还没有登记设备': 'No devices recorded here yet',
  '有端口记录': 'Ports recorded', '只有光缆记录': 'Cable record only', '调整位置': 'Move areas', '拖动区域卡片，改变总图上的位置': 'Drag the area cards to rearrange the map', '恢复默认位置': 'Default positions', '取消': 'Cancel',
  '车间之间的连接': 'Connections between areas', '点区域看明细，双击进入区域图': 'Click an area for details, double-click to open its diagram', '通往外部地点的光缆': 'Fibre cables to outside places', '从左往右走；线上是芯数或配线架；↗ 表示该地点已画在别处': 'Read left to right; the line shows cores or patch panel; ↗ = drawn elsewhere',
  '打开区域图': 'Open diagram', '按住拖动': 'Drag to move', '部分待核实': 'Partly to verify', '拖动区域卡片到合适的位置，再点“保存布局”': 'Drag the area cards, then choose “Save layout”', '滚轮缩放，拖动平移；上方搜索可直接定位设备、线缆和地点': 'Wheel to zoom, drag to pan; use the search above to jump to a device, cable or place',
  '通往': 'Leads to', '明细': 'Details', '没有登记去向': 'No routes recorded', '未使用的配线架': 'Unused patch panels', '机柜和设备': 'Cabinets and devices', '没有找到。可以输入设备名、IP、线缆编号或地点': 'Nothing found. Try a device name, IP, cable number or place',
  '线缆': 'Cable', '地点': 'Place', '区域': 'Area', '搜索设备、IP、线缆编号、地点': 'Search device, IP, cable no., place', '搜索（按 / 或 Ctrl+K）': 'Search (press / or Ctrl+K)', '文件 ▾': 'File ▾',
});

const scriptCache = {};
const LIB_GLOBAL = { 'lib/jszip.min.js': 'JSZip', 'lib/xlsx.full.min.js': 'XLSX' };
function loadScript(src) {
  if (LIB_GLOBAL[src] && window[LIB_GLOBAL[src]]) return Promise.resolve();
  if (!scriptCache[src]) scriptCache[src] = new Promise((res, rej) => { const s = document.createElement('script'); s.src = src; s.onload = res; s.onerror = () => { delete scriptCache[src]; rej(new Error('load ' + src)); }; document.head.append(s); });
  return scriptCache[src];
}

/* ===== overview dashboard ===== */
function buildOverview() {
  const D = rows('devices'), L = rows('links');
  const inCab = D.filter(d => str(d['柜号'])).length;
  const pending = L.filter(l => l['状态'] === '待核实');
  const bad = L.filter(l => { const c = S.idx.check.get(l._id); return c && c !== 'OK'; });
  const unrec = L.filter(l => l['A端端口'] === '未记录' || l['B端端口'] === '未记录');
  const openChecks = rows('checks').filter(r => !str(r['现场核对结果']));
  const dupDev = D.filter(d => (S.idx.devNameCount.get(lc(d['设备名'])) || 0) > 1);
  const tile = (k, v, s, act, alert) => `<button class="tile${alert ? ' alert' : ''}" data-act="${act}"><span class="k">${k}</span><span class="v">${v}</span><span class="s">${s}</span></button>`;
  const byArea = S.idx.areas.map(a => {
    const ds = D.filter(d => d['区域'] === a); const names = new Set(ds.map(d => lc(d['设备名'])));
    const ls = L.filter(l => names.has(lc(l['A端设备'])) || names.has(lc(l['B端设备'])));
    return { a, dev: ds.length, cab: new Set(ds.map(d => d['柜号']).filter(Boolean)).size, links: ls.length, pend: ls.filter(l => l['状态'] === '待核实').length, bad: ls.filter(l => { const c = S.idx.check.get(l._id); return c && c !== 'OK'; }).length };
  });
  $('#ovBody').innerHTML = `
    <div class="tiles">
      ${tile('设备', D.length, `柜内 ${inCab} 台 · 终端/去向 ${D.length - inCab} 个`, 'devices')}
      ${tile('连线', L.length, `光纤 ${L.filter(l => cableKind(l['线缆类型']) === 'fiber').length} · 网线 ${L.filter(l => cableKind(l['线缆类型']) === 'copper').length}`, 'links')}
      ${tile('检查有问题', bad.length, bad.length ? '点开处理' : '全部 OK', 'bad', bad.length)}
      ${tile('待核实连线', pending.length, '现场确认后改成“已核实”', 'pending', pending.length)}
      ${tile('端口未记录', unrec.length, '知道对端端口后补上', 'unrec')}
      ${tile('待核对清单', openChecks.length, `共 ${rows('checks').length} 项，未填核对结果`, 'checks', openChecks.length)}
    </div>
    ${dupDev.length ? `<div class="sec"><div class="chip warn" style="align-self:flex-start">设备清单里有 ${dupDev.length} 行设备名重复</div></div>` : ''}
    <div class="sec"><h2>各区域</h2><div class="card"><table class="grid"><thead><tr><th>区域</th><th>设备</th><th>柜</th><th>连线</th><th>待核实</th><th>检查问题</th><th></th></tr></thead><tbody>
      ${byArea.map(r => `<tr><td>${esc(r.a)}</td><td class="mono">${r.dev}</td><td class="mono">${r.cab}</td><td class="mono">${r.links}</td><td class="mono ${r.pend ? 'bad' : ''}">${r.pend}</td><td class="mono ${r.bad ? 'bad' : ''}">${r.bad}</td><td><button class="btn sm" data-area="${esc(r.a)}">区域图</button> <button class="btn sm" data-arealinks="${esc(r.a)}">连线</button></td></tr>`).join('')}
    </tbody></table></div><span class="hint">一条跨区域连线会同时计入两端所在的区域。</span></div>
    ${bad.length ? `<div class="sec"><h2>检查有问题的连线</h2><div class="card"><table class="grid"><thead><tr><th>编号</th><th>A端</th><th>B端</th><th>问题</th></tr></thead><tbody>${bad.slice(0, 40).map(l => `<tr data-lid="${l._id}" style="cursor:pointer"><td class="mono">${esc(l['线缆编号'])}</td><td data-raw="1">${esc(nmEn(l['A端设备']))} <span class="mono">${esc(nmEn(l['A端端口']))}</span></td><td data-raw="1">${esc(nmEn(l['B端设备']))} <span class="mono">${esc(nmEn(l['B端端口']))}</span></td><td class="bad">${esc(S.idx.check.get(l._id))}</td></tr>`).join('')}</tbody></table></div></div>` : ''}
    <div class="sec"><h2>待核实的连线</h2><div class="card"><table class="grid"><thead><tr><th>编号</th><th>A端</th><th>B端</th><th>备注</th></tr></thead><tbody>${pending.map(l => `<tr data-lid="${l._id}" style="cursor:pointer"><td class="mono">${esc(l['线缆编号'])}</td><td data-raw="1">${esc(nmEn(l['A端设备']))} <span class="mono">${esc(nmEn(l['A端端口']))}</span></td><td data-raw="1">${esc(nmEn(l['B端设备']))} <span class="mono">${esc(nmEn(l['B端端口']))}</span></td><td style="max-width:420px;color:var(--muted)" data-raw="1">${esc(str(l['备注']).slice(0, 110))}</td></tr>`).join('') || '<tr><td colspan="4" class="empty-note">没有</td></tr>'}</tbody></table></div><span class="hint">点一行可追线；改状态请到连接表里点“状态”单元格。</span></div>`;
  const b = $('#ovBody');
  $$('[data-act]', b).forEach(el => el.onclick = () => {
    const a = el.dataset.act;
    if (a === 'devices') go('devices');
    else if (a === 'links') { UI.links = { q: '', f: {}, sort: null }; go('links'); }
    else if (a === 'bad') { UI.links = { q: '', f: { _chk: '有问题' }, sort: null }; go('links'); }
    else if (a === 'pending') { UI.links = { q: '', f: { '状态': '待核实' }, sort: null }; go('links'); }
    else if (a === 'unrec') { UI.links = { q: '', f: { _q: '含“未记录”端口' }, sort: null }; go('links'); }
    else if (a === 'checks') { UI.checks = { q: '', f: { _q: '未核对' }, sort: null }; go('checks'); }
  });
  $$('[data-area]', b).forEach(el => el.onclick = () => showArea(el.dataset.area));
  $$('[data-arealinks]', b).forEach(el => el.onclick = () => { UI.links = { q: '', f: { _area: el.dataset.arealinks }, sort: null }; go('links'); });
  $$('tr[data-lid]', b).forEach(tr => tr.onclick = () => { const l = rows('links').find(x => x._id === tr.dataset.lid); if (l) openTrace(l['A端设备'], firstAtom(l['A端端口'])); });
}
