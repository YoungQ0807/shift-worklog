'use strict';
/* ===== app shell: tabs, load, save, drafts, settings ===== */
const VIEWS = [
  { id: 'map', label: '总图' },
  { id: 'area', label: '区域图' },
  { id: 'overview', label: '总览' },
  { id: 'devices', label: '设备清单', count: () => rows('devices').length, sep: true },
  { id: 'links', label: '连接表', count: () => rows('links').length },
  { id: 'routes', label: '光缆去向', count: () => rows('routes').length },
  { id: 'checks', label: '待核对清单', count: () => rows('checks').filter(r => !str(r['现场核对结果'])).length },
  { id: 'ips', label: 'IP 地址表', count: () => rows('ips').length },
  { id: 'dict', label: '词库', sep: true },
  { id: 'options', label: '设置' },
];
let CUR = null;
function renderTabs() {
  $('#tabs').innerHTML = VIEWS.map(v => `<button role="tab"${v.sep ? ' class="sepb"' : ''} data-v="${v.id}" aria-selected="${CUR === v.id}">${v.label}${v.count ? `<span class="count">${v.count()}</span>` : ''}</button>`).join('');
  $$('#tabs button').forEach(b => b.onclick = () => { closeDrawer(); go(b.dataset.v); });
}
function go(id) {
  if (!VIEWS.some(v => v.id === id)) id = 'map';
  finishEdit(true);
  CUR = id;
  if (id !== 'map') MAP.fib = null;
  if (id !== 'area') WIRE.act = WIRE.sel = null;
  if (location.hash.slice(1) !== id) { try { history.replaceState(null, '', '#' + id); } catch (_) { location.hash = id; } }
  $$('.view').forEach(v => v.classList.toggle('active', v.id === 'v-' + (id === 'options' ? 'settings' : id)));
  renderTabs();
  if (SHEET_KEYS.includes(id)) buildSheetView(id);
  else if (id === 'overview') buildOverview();
  else if (id === 'area') buildAreaView();
  else if (id === 'map') buildMapView();
  else if (id === 'options') buildSettings();
  else if (id === 'dict') buildDict();
}
function refreshCurrentRegisterView(label='',languageChanged=false) {
  if (SHEET_KEYS.includes(CUR)) { renderFilters(CUR); renderGrid(CUR); }
  else if (CUR === 'overview') buildOverview();
  else if (CUR === 'area') { if (languageChanged) buildAreaView(); else drawArea(false); }
  else if (CUR === 'map' && (languageChanged||!/布局/.test(label))) drawMap(false);
  else if (CUR === 'options') buildSettings();
  else if (CUR === 'dict') {
    if(languageChanged)buildDict();
    else setTimeout(() => { if (CUR === 'dict') buildDict(); }, 0);
  }
  refreshDrawer();
}
afterChangeHook = label => {
  if (/绘图要求/.test(label || '')) AREA.opts = null;
  resetGlossary();
  const languageChanged=syncViewLanguage();
  updateSaveUI(); renderTabs();
  refreshCurrentRegisterView(label||'',languageChanged);
  if (label) toastSoft(label);
  scheduleDraft();
};
let softT; function toastSoft(l) { clearTimeout(softT); const s = $('#saveState'); setTitle(s, '最近修改：' + l); }
// a title written while a translation is showing: drop the old original first
function setTitle(el, zh) { el.removeAttribute('data-zh-title'); el.title = zh; }
function updateSaveUI() {
  $('#btnUndo').disabled = !S.undo.length; $('#btnRedo').disabled = !S.redo.length;
  setTitle($('#btnUndo'), S.undo.length ? '撤销：' + S.undo[S.undo.length - 1].label : '撤销');
  const s = $('#saveState'); const b = $('#btnSave');
  if (S.dirty) { s.textContent = '有未保存的修改'; s.classList.add('dirty'); } else { s.textContent = '已保存'; s.classList.remove('dirty'); }
  b.disabled = saveInFlight || !!saveTargetLoading || !S.dirty || !S.canSave;
  if (!S.canSave) setTitle(b, S.readOnlyReason || '这个视图不能保存');
  const m = S.state.meta || {}; $('#metaInfo').textContent = (S.mode === 'file' ? '本地文件 · ' : '') + (m.savedAt ? '上次保存 ' + (HOST ? HOST.savedText() : m.savedAt.replace('T', ' ').slice(0, 16)) : '');
}

/* drafts (this browser only) */
const draftKey = () => 'ptopo-draft-v1' + (HOST ? '-server-' + HOST.userId : document.getElementById('embedded-data') ? '-file' : '');
let draftT;
function scheduleDraft() { clearTimeout(draftT); draftT = setTimeout(writeDraft, 800); }
function writeDraft() { try { if (S.dirty) localStorage.setItem(draftKey(), JSON.stringify({ base: S.loadedSavedAt, at: new Date().toISOString(), state: S.state, tpl: S.templateDirty ? S.templateB64 : null })); } catch (_) {} }
function clearDraft() { try { localStorage.removeItem(draftKey()); } catch (_) {} }
function checkDraft() {
  let d = null; try { d = JSON.parse(localStorage.getItem(draftKey()) || 'null'); } catch (_) {}
  if (!d || !d.state) return;
  d.state.lang=ledgerDefaultLanguage(d.state);
  ensureDeviceLists(d.state); ensureIpSheet(d.state); ensureOptionLists(d.state);
  const draftKeys = ['sheets', 'options', 'templates', 'areaPrefix', 'cableNaming', 'cabinets', 'glossary', 'glossarySr', 'aliases', 'lang', 'drawing', 'layout'];
  if (draftKeys.every(k => JSON.stringify(d.state[k]) === JSON.stringify(S.state[k])) && !d.tpl) { clearDraft(); return; }
  const same = d.base === S.loadedSavedAt;
  const bn = $('#banner');
  const at = esc(new Date(d.at).toLocaleString(L3('zh-CN', 'en-GB', 'sr-Latn'), { dateStyle: 'short', timeStyle: 'short' }));
  bn.innerHTML = `<span data-raw="1">${L3(`这个浏览器里有一份 ${at} 的未保存修改${same ? '' : '（它基于更早的版本，恢复会覆盖之后别人保存的内容）'}。`,
    `This browser holds unsaved changes from ${at}${same ? '' : ' (based on an older version: restoring them replaces what others saved since)'}.`,
    `U ovom pregledaču postoje nesačuvane izmene od ${at}${same ? '' : ' (na osnovu starije verzije: vraćanje zamenjuje ono što su drugi u međuvremenu sačuvali)'}.`)}</span><button class="btn sm primary" id="dRestore">恢复这些修改</button><button class="btn sm" id="dDrop">丢弃</button>`;
  bn.classList.add('show');
  $('#dRestore').onclick = () => { commit([{ t: 'replace', old: JSON.stringify(S.state), val: JSON.stringify(d.state) }], '恢复草稿'); if (d.tpl) { S.templateB64 = d.tpl; S.templateDirty = true; } bn.classList.remove('show'); };
  $('#dDrop').onclick = () => { clearDraft(); bn.classList.remove('show'); };
}

/* ---------- save records ---------- */
const SAVE_SETTING_LABELS = {
  options:'下拉选项',templates:'设备模板',areaPrefix:'区域前缀',cableNaming:'线缆编号规则',cabinets:'柜号',
  drawing:'绘图要求',glossary:'术语对照',glossarySr:'术语对照',aliases:'总图地名对照',layout:'总图布局',lang:'文件默认语言',
};
let savedSnapshot = null, savedExportTemplate = null, saveInFlight = false;

function stableSaveJSON(value) {
  return JSON.stringify(value,(_key,v)=>v&&typeof v==='object'&&!Array.isArray(v)
    ? Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])) : v);
}

function saveRowValue(sheet,row) {
  return stableSaveJSON(Object.fromEntries(Object.entries(row)
    .filter(([c,v])=>c!=='_id'&&!spec(sheet,c).computed&&str(v)!=='')
    .map(([c,v])=>[c,str(v)])));
}

function saveRowIdentity(sheet,row) {
  if(sheet==='devices')return lc(row['设备名']);
  if(sheet==='links')return lc(row['线缆编号']);
  if(sheet==='checks')return str(row['序号']);
  if(sheet==='ips')return ipKey(row['IP 地址']);
  const a=lc(row['起点']),b=lc(row['终点']);
  return a||b ? JSON.stringify([lc(row['层级']),a,b]) : '';
}

function saveCompareRows(sheet,before,after) {
  const old=before.map((row,i)=>({row,i,value:saveRowValue(sheet,row)}));
  const next=after.map((row,i)=>({row,i,value:saveRowValue(sheet,row)}));
  const used=new Set(), pairs=new Map();
  const group=(list,key)=>{
    const m=new Map();
    for(const item of list){
      const k=key(item);
      if(!k)continue;
      if(!m.has(k))m.set(k,[]);
      m.get(k).push(item);
    }
    return m;
  };
  function pairRows(key,unique) {
    const left=group(old.filter(item=>!used.has(item)),key);
    const right=group(next.filter(item=>!pairs.has(item)),key);
    for(const [k,items] of right){
      const matches=left.get(k)||[];
      if(unique&&(matches.length!==1||items.length!==1))continue;
      for(let i=0;i<Math.min(matches.length,items.length);i++){
        pairs.set(items[i],matches[i]);used.add(matches[i]);
      }
    }
  }
  pairRows(x=>x.row._id,true);
  pairRows(x=>x.value,false);
  pairRows(x=>saveRowIdentity(sheet,x.row),true);
  const changes=[];
  let last=-1,reordered=false;
  for(const item of next){
    const previous=pairs.get(item);
    if(!previous)continue;
    if(previous.i<last)reordered=true;
    last=previous.i;
    if(item.value!==previous.value)changes.push([previous.row,item.row]);
  }
  return {added:next.length-pairs.size,removed:old.length-used.size,changed:changes.length,reordered,changes};
}

function ledgerSaveDiff(before,after) {
  const sheets={}, settings=[];
  let templateDevices=0, endpoints=0;
  for(const sheet of SHEET_KEYS){
    const a=before.sheets[sheet],b=after.sheets[sheet];
    const {changes,...counts}=saveCompareRows(sheet,a.rows,b.rows);
    const schema=stableSaveJSON(a.cols)!==stableSaveJSON(b.cols);
    if(counts.added||counts.removed||counts.changed||counts.reordered||schema) sheets[sheet]={...counts,schema};
    if(sheet==='devices')for(const [old,row] of changes){
      if((old['类型']!==row['类型']||templatePortKey(old['端口配置'])!==templatePortKey(row['端口配置']))
        &&matchingDeviceTemplate(row['类型'],row['端口配置'],after.templates)) templateDevices++;
    }
    if(sheet==='links')for(const [old,row] of changes)for(const side of ['A','B']){
      if(str(old[side+'端设备'])!==str(row[side+'端设备'])||str(old[side+'端端口'])!==str(row[side+'端端口'])) endpoints++;
    }
  }
  for(const key of Object.keys(SAVE_SETTING_LABELS)) if(stableSaveJSON(before[key])!==stableSaveJSON(after[key])) settings.push(key);
  const langChanged=settings.includes('lang');
  return {sheets,settings,templateDevices,endpoints,
    ...(langChanged?{defaultLanguage:{from:ledgerDefaultLanguage(before),to:ledgerDefaultLanguage(after)}}:{})};
}

function initializeSaveHistory() {
  if(!Array.isArray(S.state.saveHistory))S.state.saveHistory=[];
  savedSnapshot=JSON.parse(JSON.stringify(S.state));
  savedExportTemplate=document.getElementById('embedded-template')?.textContent.trim()||null;
}

function stageLedgerSave(kind,template) {
  const snapshot=JSON.parse(JSON.stringify(S.state));
  const at=new Date().toISOString();
  const summary=ledgerSaveDiff(savedSnapshot||snapshot,snapshot);
  const exportFormat=(savedExportTemplate!==null&&template!==null)
    ? savedExportTemplate!==template : !!S.templateDirty;
  snapshot.meta={...snapshot.meta,savedAt:at.slice(0,19)};
  snapshot.saveHistory=[...(Array.isArray(snapshot.saveHistory)?snapshot.saveHistory:[]),{at,kind,...summary,exportFormat}];
  return {snapshot,template};
}

function completeLedgerSave(staged) {
  const {snapshot,template}=staged;
  const now=ledgerSaveDiff(snapshot,S.state);
  S.state.saveHistory=snapshot.saveHistory;
  S.state.meta={...S.state.meta,savedAt:snapshot.meta.savedAt};
  S.loadedSavedAt=snapshot.meta.savedAt;
  savedSnapshot=snapshot;
  savedExportTemplate=template;
  S.templateDirty=!!S.templateDirty&&S.templateB64!==template;
  S.dirty=Object.keys(now.sheets).length>0||now.settings.length>0||S.templateDirty;
  clearDraft();
  if(S.dirty)writeDraft();
  updateSaveUI();
  if(CUR==='options')buildSettings();
}

function saveHistoryHTML(history) {
  const entries=Array.isArray(history)?history:[];
  const title=esc(T('保存记录'));
  if(!entries.length)return `<div class="card save-history"><h3>${title}</h3><div class="hint">${esc(T('首次保存后，改动摘要会显示在这里'))}</div></div>`;
  const dateFormat=new Intl.DateTimeFormat(L3('zh-CN','en-GB','sr-Latn'),{dateStyle:'short',timeStyle:'short'});
  const kindLabels={save:'保存',copy:'另存为…',download:'下载 HTML',publish:'发布保存'};
  const rowDiff=d=>[
    d.added ? T('新增')+' '+d.added : '',
    d.changed ? T('修改')+' '+d.changed : '',
    d.removed ? T('删除')+' '+d.removed : '',
    d.reordered ? T('行顺序变更') : '',
    d.schema ? T('字段变更') : '',
  ].filter(Boolean).join(' · ');
  const content=entries.slice().reverse().map(entry=>{
    const date=new Date(entry.at);
    const label=Number.isFinite(date.getTime())?dateFormat.format(date):str(entry.at);
    const sheetLines=Object.entries(entry.sheets||{}).map(([k,d])=>`${T(SHEET_TITLE[k]||k)} · ${rowDiff(d)}`);
    const prefs=(entry.settings||[]).map(k=>k==='lang'&&entry.defaultLanguage
      ? `${T('文件默认语言')} ${languageName(entry.defaultLanguage.from)} → ${languageName(entry.defaultLanguage.to)}`
      : T(SAVE_SETTING_LABELS[k]||k));
    if(entry.exportFormat)prefs.push(T('Excel 导出格式'));
    const summary=[
      entry.templateDevices ? `${T('套用模板规格的设备')} ${entry.templateDevices}` : '',
      entry.endpoints ? `${T('连线端点变更')} ${entry.endpoints}` : '',
      prefs.length ? prefs.join('、') : '',
    ].filter(Boolean);
    const lines=[...sheetLines,...summary];
    return `<tr><td>${esc(label)}</td><td>${esc(T(kindLabels[entry.kind]||'保存'))}</td>
      <td>${(lines.length?lines:[T('无数据改动')]).map(s=>`<div>${esc(s)}</div>`).join('')}</td></tr>`;
  }).join('');
  return `<div class="card save-history"><h3>${title}</h3><div class="save-history-scroll">
    <table class="dict-t" data-raw="1"><thead><tr><th>${esc(T('保存时间'))}</th><th>${esc(T('保存方式'))}</th><th>${esc(T('改动摘要'))}</th></tr></thead><tbody>${content}</tbody></table></div></div>`;
}

/* save */
async function save() {
  if(saveInFlight)return;
  finishEdit(true);
  if(!S.dirty)return;
  if(HOST)return saveServer();
  if(S.mode==='file')return saveLocal(false);
  if(!S.canSave){toast(S.readOnlyReason||'这个视图不能保存，可以先“导出 xlsx”。',true);return;}
  const b=$('#btnSave');
  saveInFlight=true;
  b.textContent='保存中…';
  updateSaveUI();
  try {
    const staged=stageLedgerSave('publish',S.templateB64||savedExportTemplate);
    const files={'data.json':{content:JSON.stringify(staged.snapshot),contentType:'application/json'}};
    if(S.templateDirty)files['template.txt']={content:staged.template,contentType:'text/plain'};
    await S.cap.artifact.publish(files);
    completeLedgerSave(staged);
    toast('已保存。下次打开这个页面会看到这些修改。');
  } catch(e) {
    const c=e&&e.code;
    if(c==='conflict')toast('有人刚保存了新版本，页面会重新载入。你的修改留在这个浏览器的草稿里，载入后可以恢复。',true);
    else if(c==='not_writer'||c==='not_granted'||c==='consent_required'||c==='not_declared'||c==='capability_disabled'||c==='capability_removed'){
      S.canSave=false;
      S.readOnlyReason='你在这个页面上只有查看权限，修改只能导出成 xlsx。';
      toast(T(S.readOnlyReason),true);
    } else if(c==='rate_limited')toast('保存太频繁，请稍等几秒再保存。',true);
    else if(c==='too_large')toast('数据太大，保存不了。',true);
    else toast(T('保存失败：')+((e&&e.message)||e)+T('。修改仍在页面上，请稍后再试。'),true);
  } finally {
    saveInFlight=false;
    b.textContent='保存';
    updateSaveUI();
  }
}

/* single-file HTML: the same page with data, template and libraries inlined */
const JS_FILES = ['host.js', 'core.js', 'i18n.js', 'i18n-sr.js', 'ips.js', 'cable.js', 'table.js', 'viz.js', 'wire.js', 'fiber.js', 'io.js', 'cad.js', 'app.js'];
const LIBS = [['lib-jszip', 'lib/jszip.min.js'], ['lib-xlsx', 'lib/xlsx.full.min.js']];
async function standaloneParts() {
    if (S.mode === 'file') {
    return { css: $('#appcss').textContent, shell: JSON.parse($('#embedded-shell').textContent), libs: LIBS.map(([id]) => [id, document.getElementById(id).textContent]), app: $('#app-js').textContent, cadtpl: await getCadTemplate() };
  }
  const txt = async u => { const r = await fetch(u, { cache: 'no-cache' }); if (!r.ok) throw new Error(u); return r.text(); };
  const [css, shell, app, ...libTexts] = await Promise.all([txt('app.css'), txt('shell.json').then(JSON.parse), Promise.all(JS_FILES.map(txt)).then(a => a.join('\n')), ...LIBS.map(([, u]) => txt(u))]);
  return { css, shell, libs: LIBS.map(([id], i) => [id, libTexts[i]]), app, cadtpl: await getCadTemplate() };
}
async function buildStandaloneHtml(state=S.state,template) {
  const p = await standaloneParts();
  const js = t => t.replace(/<\/(script)/gi, '<\\/$1');
  const json = o => JSON.stringify(o).replace(/</g, '\\u003c');
  const tpl = template ?? await getTemplate();
  return `<!DOCTYPE html>\n<html lang="${{ zh: 'zh-CN', en: 'en', sr: 'sr-Latn' }[ledgerDefaultLanguage(state)]}" data-theme="light">\n<head>${p.shell.headPre}<style id="appcss">${p.css}</style>${p.shell.headPost}</head>\n<body>${p.shell.body}\n`
    + p.libs.map(([id, t]) => `<script id="${id}">${js(t)}<\/script>\n`).join('')
    + `<script type="application/json" id="embedded-shell">${json(p.shell)}<\/script>\n<script type="application/json" id="embedded-data">${json(state)}<\/script>\n<script type="text/plain" id="embedded-template">${tpl}<\/script>\n<script type="text/plain" id="embedded-cadtpl">${js(p.cadtpl)}<\/script>\n<script id="app-js">${js(p.app)}<\/script>\n</body>\n</html>\n`;
}
const LOCAL_NAME = '全厂网络连线台账.html';
/* ---------- the open HTML file is the default local save target ---------- */
const LOCAL_SAVE_DB='plant-ledger-local-files-v1';
const LOCAL_SAVE_STORE='handles';
const SAVE_WRITE_ACCESS={mode:'readwrite'};
let saveTargetLoading=null, savedFileData=null;

function currentHtmlLocation() {
  if(typeof location==='undefined'||location.protocol!=='file:')return null;
  try {
    const url=new URL(location.href);
    url.hash='';url.search='';
    const name=decodeURIComponent(url.pathname.split('/').pop()||'');
    return /\.html?$/i.test(name)?{key:url.href,name}:null;
  } catch(_){return null;}
}

function accessLocalSaveHandle(key,mode,action) {
  return new Promise((resolve,reject)=>{
    const request=window.indexedDB.open(LOCAL_SAVE_DB,1);
    request.onupgradeneeded=()=>request.result.createObjectStore(LOCAL_SAVE_STORE);
    request.onerror=()=>reject(request.error);
    request.onblocked=()=>reject(Error('Blocked file-handle storage'));
    request.onsuccess=()=>{
      const db=request.result;
      let tx,result;
      try {
        tx=db.transaction(LOCAL_SAVE_STORE,mode);
        result=action(tx.objectStore(LOCAL_SAVE_STORE),key);
      }catch(e){db.close();reject(e);return;}
      tx.oncomplete=()=>{db.close();resolve(result.result);};
      tx.onabort=tx.onerror=()=>{db.close();reject(tx.error||result.error);};
    };
  });
}

function openFileTarget() {
  savedFileData=document.getElementById('embedded-data')?.textContent.replace(/\r\n?/g,'\n').trim()||null;
  const file=currentHtmlLocation();
  if(!file||!window.indexedDB)return;
  saveTargetLoading=accessLocalSaveHandle(file.key,'readonly',(store,key)=>store.get(key))
    .then(handle=>{
      if(handle?.kind==='file'&&lc(handle.name)===lc(file.name)&&typeof handle.createWritable==='function')S.fileHandle=handle;
    }).catch(()=>{}).finally(()=>{saveTargetLoading=null;updateSaveUI();});
}

async function rememberSaveTarget(handle) {
  const file=currentHtmlLocation();
  if(!file||!window.indexedDB)return;
  try {
    await accessLocalSaveHandle(file.key,'readwrite',(store,key)=>handle?store.put(handle,key):store.delete(key));
  } catch(_) {
    // A browser that cannot persist handles can still reuse the in-page handle.
  }
}

async function hasSavePermission(handle) {
  if(!handle.queryPermission)return true;
  const permission=await handle.queryPermission(SAVE_WRITE_ACCESS);
  if(permission==='granted')return true;
  return !!handle.requestPermission&&await handle.requestPermission(SAVE_WRITE_ACCESS)==='granted';
}

function htmlLedgerData(text) {
  return text.match(/^\s*<script\b[^>\n]*\bid="embedded-data"[^>]*>([\s\S]*?)<\/script>/m)?.[1].replace(/\r\n?/g,'\n').trim()||null;
}

async function matchesOpenSaveTarget(handle,file=currentHtmlLocation()) {
  if(!file)return true;
  if(lc(handle.name)!==lc(file.name)||!savedFileData)return false;
  const disk=await handle.getFile();
  return htmlLedgerData(await disk.text())===savedFileData;
}

async function chooseCurrentSaveTarget() {
  const file=currentHtmlLocation();
  if(file&&window.showOpenFilePicker){
    const [handle]=await showOpenFilePicker({id:'plant-ledger-current-html',multiple:false,
      types:[{description:'HTML',accept:{'text/html':['.html','.htm']}}]});
    if(!handle)return null;
    if(lc(handle.name)!==lc(file.name)){
      toast(T('请选择当前打开的原文件')+' · '+file.name,true);
      return null;
    }
    return handle;
  }
  return showSaveFilePicker({id:'plant-ledger-current-html',suggestedName:file?.name||LOCAL_NAME,
    types:[{description:'HTML',accept:{'text/html':['.html','.htm']}}]});
}

async function writeLedgerFile(handle,html) {
  const writer=await handle.createWritable();
  try {
    await writer.write(new Blob([html],{type:'text/html'}));
    await writer.close();
  } catch(e) {
    try{await writer.abort();}catch(_){}
    throw e;
  }
}
async function saveLocal(pick) {
  if(saveInFlight)return false;
  finishEdit(true);
  saveInFlight=true;
  updateSaveUI();
  try {
    if(saveTargetLoading)await saveTargetLoading;
    const canPickCopy=typeof window.showSaveFilePicker==='function';
    const canPickOriginal=canPickCopy||!!currentHtmlLocation()&&typeof window.showOpenFilePicker==='function';
    if(pick ? canPickCopy : S.fileHandle||canPickOriginal){
      const handle=pick
        ? await showSaveFilePicker({id:'plant-ledger-copy-html',suggestedName:LOCAL_NAME,types:[{description:'HTML',accept:{'text/html':['.html','.htm']}}]})
        : S.fileHandle||await chooseCurrentSaveTarget();
      if(!handle)return false;
      if(!await hasSavePermission(handle)){
        toast(T('浏览器尚未授权写回此文件'),true);
        return false;
      }
      const sameFile=!pick||!!S.fileHandle&&(S.fileHandle===handle||
        !!handle.isSameEntry&&await handle.isSameEntry(S.fileHandle));
      if(sameFile&&!await matchesOpenSaveTarget(handle)){
        toast(T('原文件内容已变化，请重新打开后再保存，或使用另存为。'),true);
        return false;
      }
      const tpl=await getTemplate();
      const staged=stageLedgerSave(sameFile?'save':'copy',tpl);
      const html=await buildStandaloneHtml(staged.snapshot,staged.template);
      await writeLedgerFile(handle,html);
      if(sameFile){
        const firstBinding=S.fileHandle!==handle;
        S.fileHandle=handle;
        savedFileData=htmlLedgerData(html);
        completeLedgerSave(staged);
        if(firstBinding)await rememberSaveTarget(handle);
      }
      toast(T(sameFile?'已保存到原文件':'副本已保存')+' · '+handle.name);
      return true;
    }
    const tpl=await getTemplate();
    const download=stageLedgerSave('download',tpl);
    const html=await buildStandaloneHtml(download.snapshot,download.template);
    await offerDownload(LOCAL_NAME,new Blob([html],{type:'text/html'}));
    toast(T('下载已发起，打开下载的 HTML 可查看本次保存记录。'));
    return true;
  } catch(e) {
    if(e&&e.name==='AbortError')return false;
    toast(T('保存失败：')+(e.message||e),true);
    return false;
  } finally {
    saveInFlight=false;
    updateSaveUI();
  }
}
async function downloadHtml() {
  if(S.mode==='file')return saveLocal(true);
  if(saveInFlight)return;
  const b=$('#btnHtml'),old=b.textContent;
  b.disabled=true;b.textContent='正在生成…';
  saveInFlight=true;updateSaveUI();
  try {
    await askTransfer('topology_html');
    const tpl=await getTemplate();
    const {snapshot,template}=stageLedgerSave('download',tpl);
    const html=await buildStandaloneHtml(snapshot,template);
    await offerDownload(LOCAL_NAME,new Blob([html],{type:'text/html'}));
  } catch(e){toast(T('生成 HTML 失败：')+(e.message||e),true);}
  finally{b.disabled=false;b.textContent=old;saveInFlight=false;updateSaveUI();}
}

const askTransfer = kind => HOST ? HOST.transfer(kind) : null; // stand-alone files have no server to ask
async function offerDownload(filename, blob) {
  let save; try { save = HOST && window.top.__wrSave; } catch (_) { /* another site */ }
  if (save) { await save(blob, filename); return; } // Android app: the surrounding page stores the file (frontend/src/saveFile.js)
  if (S.cap.downloads) {
    try { await S.cap.downloads.save({ filename, data: blob }); }
    catch (e) { if (e && e.code === 'declined') return; toast(T('下载没有完成：') + ((e && e.message) || e.code || e), true); }
    return;
  }
  // outside claude.ai (local preview) a plain download link still works
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = filename; document.body.append(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 2000);
}


/* ===== 词库: drop-down lists and the glossary, edited row by row ===== */
const DICT = { key: null, q: '', lang: null }; // lang: translation shown and edited here ('en' | 'sr')
const dictLang = () => DICT.lang || glossLang();
const DICT_HINT = {
  '光缆层级': '以“区域级”“配线架级”“设备级”开头的层级才会画进总图。',
};
/* ---------- device entries in the dictionary ---------- */
const DEVICE_DICT = { key: '', area: '' };
const DEVICE_DICT_KEYS = ['设备', '柜号', '设备模板'];
function deviceDictNav() {
  return `<h3>${esc(T('来自设备清单'))}</h3><div class="dict-keys">${DEVICE_DICT_KEYS.map(k =>
    `<button data-device-dict="${esc(k)}" aria-current="${DEVICE_DICT.key === k}">${esc(T(k))}</button>`).join('')}</div>`;
}
function templatePortKey(config) { return JSON.stringify(parsePortConfig(config).sort(coll.compare)); }
function templateEditor(i) {
  const original = S.state.templates[i];
  const types = S.state.options['设备类型'] || [];
  const wrap = document.createElement('div');
  wrap.className = 'form';
  wrap.innerHTML = TEMPLATE_COLS.map((k, n) => {
    const value = original?.[k] || '', id = 'dtf-' + n;
    return `<label for="${id}">${esc(T(k))}</label>` + (k === '类型'
      ? `<select id="${id}" data-raw="1"><option value=""></option>${namedOptions(types, value, t => disp('devices', '类型', t))}</select>`
      : k === '端口配置' ? `<textarea id="${id}" rows="2">${esc(value)}</textarea>` : `<input id="${id}" value="${esc(value)}">`);
  }).join('') + '<div class="help" id="dt-preview" data-raw="1"></div>';
  const input = n => $(`#dtf-${n}`, wrap);
  const update = () => portPreview($('#dt-preview', wrap), input(3).value);
  input(3).oninput = update;
  openModal({ title: original ? '编辑设备模板' : '新增设备模板', body: wrap, onOpen: update, buttons: [
    { label: '取消' }, { label: '保存', primary: true, onClick: () => {
      const t = recordOf(TEMPLATE_COLS, TEMPLATE_COLS.map((_, n) => input(n).value.trim()));
      const issue = templateError(t, types) || (S.state.templates.some((x, n) => n !== i && lc(x['名称']) === lc(t['名称'])) ? '设备模板名称重复' : '');
      if (issue) { toast(T(issue), true); return false; }
      const next = [...S.state.templates];
      if (original) next[i] = t; else next.push(t);
      const lost = lostDeviceTemplate(next);
      if (lost) { toast(T('有设备仍需要这套模板，请先给它选择另一套模板')+' · '+nmEn(lost['设备名']),true); return false; }
      commit([deviceMeta('templates', next)], '修改设备模板');
    } },
  ] });
}
function cabinetEditor(area, old = '') {
  const wrap = document.createElement('div');
  wrap.className = 'form';
  wrap.innerHTML = `<label for="dict-cab-name">${esc(T('柜号'))}</label><input id="dict-cab-name" value="${esc(disp('devices', '柜号', old))}">`;
  openModal({ title: old ? '修改柜号' : '新增柜号', body: wrap, buttons: [{ label: '取消' }, {
    label: '保存', primary: true, onClick: () => {
      const cab = editBack('devices', '柜号', $('#dict-cab-name', wrap).value.trim(), old, { '区域': area });
      if (cab === old && old) return;
      if (!cab || cab.includes('/') || cabinetNames(area).some(x => x !== old && lc(x) === lc(cab))) {
        toast(T('请填写有效且未使用的柜号'), true); return false;
      }
      const ops = [], proposals = [], skipped = [], reserved = new Set();
      if (old) for (const d of rows('devices').filter(d => d['区域'] === area && d['柜号'] === old)) {
        ops.push(...setCellOps('devices', d, '柜号', cab));
        const n = placeRename(d, area, cab);
        if (!n || n === d['设备名']) continue;
        if (deviceNameTaken(n, d) || reserved.has(lc(n))) { skipped.push(d['设备名']); continue; }
        reserved.add(lc(n));
        proposals.push([d, n]);
      }
      if (proposals.length && window.confirm(`${T('同时更新这些设备名？')}\n` + proposals.map(([d, n]) => `${d['设备名']} → ${n}`).join('\n'))) {
        for (const [d, n] of proposals) ops.push(...setCellOps('devices', d, '设备名', n));
      }
      const next = S.state.cabinets.filter(d => d['区域'] !== area || d['柜号'] !== old);
      next.push({ '区域': area, '柜号': cab });
      ops.push(deviceMeta('cabinets', next));
      commit(ops, old ? '修改柜号' : '新增柜号');
      if (skipped.length) toast(`${T('这些设备的建议名称已存在，保留原名')}\n${skipped.join('、')}`, true);
    },
  }] });
}
function buildDeviceDictionary(v, keys) {
  const mode = DEVICE_DICT.key, areas = existingAreas();
  if (mode === '柜号' && !areas.includes(DEVICE_DICT.area)) DEVICE_DICT.area = areas[0] || '';
  const a = DEVICE_DICT.area;
  const title = k => esc(T(k));
  const button = (action, label, val = '', disabled = false) =>
    `<button class="btn sm" data-action="${action}" data-value="${esc(val)}"${disabled ? ' disabled' : ''}>${title(label)}</button>`;
  const areaFilter = mode === '设备模板' ? '' : `<label>${title('区域')} <select id="device-dict-area" data-raw="1">${mode === '设备' ? `<option value="">${title('全部区域')}</option>` : ''}${namedOptions(areas, a, x => disp('devices', '区域', x))}</select></label>`;
  let table = '';
  if (mode === '设备模板') {
    const counts = new Map();
    for (const d of rows('devices')) {
      const key = JSON.stringify([d['类型'], templatePortKey(d['端口配置'])]);
      counts.set(key, (counts.get(key) || 0) + 1);
    }
    table = `<table class="dict-t"><thead><tr>${['名称', '类型', '端口配置', '简称', '匹配设备', '操作'].map(c => `<th>${title(c)}</th>`).join('')}</tr></thead><tbody>` +
      S.state.templates.map((t, i) => {
        const n = counts.get(JSON.stringify([t['类型'], templatePortKey(t['端口配置'])])) || 0;
        return `<tr><td data-raw="1">${esc(templateLabel(t))}</td><td data-raw="1">${esc(disp('devices', '类型', t['类型']))}</td><td data-raw="1">${esc(t['端口配置'])}</td><td data-raw="1">${esc(t['简称'])}</td><td>${n}</td><td class="act">${button('edit-template', '编辑', i)} ${button('delete-template', '删除', i)}</td></tr>`;
      }).join('') + '</tbody></table>';
  } else if (mode === '柜号') {
    table = `<table class="dict-t"><thead><tr><th>${title('柜号')}</th><th>${title('在用')}</th><th>${title('操作')}</th></tr></thead><tbody>` +
      (a ? cabinetNames(a).map(c => {
        const n = rows('devices').filter(d => d['区域'] === a && d['柜号'] === c).length;
        return `<tr><td data-raw="1">${esc(disp('devices', '柜号', c))}</td><td>${n}</td><td class="act">${button('edit-cab', '改名', c)} ${button('delete-cab', '删除', c, n > 0)}</td></tr>`;
      }).join('') : '') + '</tbody></table>';
  } else {
    table = `<table class="dict-t"><thead><tr>${['设备名', '区域', '柜号', '类型', '操作'].map(c => `<th>${title(c)}</th>`).join('')}</tr></thead><tbody>`
      + rows('devices').filter(d => !a || d['区域'] === a).map(d => `<tr>${['设备名', '区域', '柜号', '类型'].map(c =>
        `<td data-raw="1">${esc(disp('devices', c, d[c]))}</td>`).join('')}<td class="act">${button('edit-device', '编辑', d._id)}</td></tr>`).join('') + '</tbody></table>';
  }
  const action = mode === '设备模板' ? button('add-template', '新增设备模板')
    : mode === '柜号' ? button('add-cab', '新增柜号', '', !a) : button('add-device', '新增设备');
  v.innerHTML = `<div class="scroll pad"><div class="ov-wrap"><div class="dict"><div class="card dict-side">
    <h3>${title('下拉选项')}</h3><div class="dict-keys">${keys.map(k => `<button data-k="${esc(k)}">${title(k)}</button>`).join('')}</div>${deviceDictNav()}</div>
    <div class="card dict-main"><div class="dict-head"><h3>${title(mode)}</h3>${areaFilter}<span class="spacer"></span>${action}</div>${table}</div></div></div></div>`;
  v.onchange = e => { if (e.target.id === 'device-dict-area') { DEVICE_DICT.area = e.target.value; buildDict(); } };
  v.oninput = v.onkeydown = null;
  v.onclick = async e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.k) { DEVICE_DICT.key = ''; DICT.key = b.dataset.k; buildDict(); return; }
    if (b.dataset.deviceDict) { DEVICE_DICT.key = b.dataset.deviceDict; if (DEVICE_DICT.key === '设备') DEVICE_DICT.area = ''; buildDict(); return; }
    const value = b.dataset.value;
    switch (b.dataset.action) {
      case 'add-template': templateEditor(-1); break;
      case 'edit-template': templateEditor(+value); break;
      case 'delete-template': {
        const t = S.state.templates[+value];
        if (!t) break;
        const next=S.state.templates.filter(x=>x!==t);
        const lost=lostDeviceTemplate(next);
        if (lost) { toast(T('有设备仍需要这套模板，请先给它选择另一套模板')+' · '+nmEn(lost['设备名']),true); break; }
        if (!await confirmBox('删除设备模板',esc(templateLabel(t)),'删除',true)) break;
        commit([deviceMeta('templates',next)],'删除设备模板');
        break;
      }
      case 'add-cab': cabinetEditor(a); break;
      case 'edit-cab': cabinetEditor(a, value); break;
      case 'delete-cab':
        if (rows('devices').some(d => d['区域'] === a && d['柜号'] === value)) break;
        if (await confirmBox('删除柜号', esc(disp('devices', '柜号', value)), '删除', true)) {
          commit([deviceMeta('cabinets', S.state.cabinets.filter(d => d['区域'] !== a || d['柜号'] !== value))], '删除柜号');
        }
        break;
      case 'add-device': rowForm('devices', null, { '区域': a }); break;
      case 'edit-device': { const d = rowById('devices', value); if (d) rowForm('devices', d); break; }
    }
  };
}

function buildDict() {
  const tl = dictLang();
  const v = $('#v-dict'); if (!v) return;
  const sc0 = $('.scroll', v), top = sc0 ? sc0.scrollTop : 0;
  const act = document.activeElement && v.contains(document.activeElement) ? document.activeElement.dataset.f : null;
  const o = S.state.options || {}, keys = Object.keys(o);
  if (DEVICE_DICT.key) { buildDeviceDictionary(v, keys); return; }
  if (!DICT.key || !keys.includes(DICT.key)) DICT.key = keys[0];
  const key = DICT.key, list = o[key] || [];
  const binds = optBindings(key).map(([k, c]) => `${SHEET_TITLE[k]} · ${c}`);
  if (key === '是/否') binds.push('绘图要求');
  const anyLock = list.some(x => isLockedOpt(key, x));
  const areaPrefixCell = x => key === '区域' ? `<td>${x == null ? '' : `<input data-area-prefix="${esc(x)}" aria-label="${esc(T('区域前缀'))}" value="${esc(prefixOf(x))}">`}</td>` : '';
  const optRows = list.map((x, i) => {
    const lock = isLockedOpt(key, x), n = optUsage(key, x), en = glossEnOf(x, tl), auto = en ? '' : trDataRaw(x, 'term', tl);
    return `<tr data-i="${i}"><td class="rn mono">${i + 1}</td>
      <td><div class="zhcell"><input data-f="o:${i}:zh" value="${esc(x)}"${lock ? ' readonly title="程序按这个名字判断，中文不能改"' : ''}>${lock ? '<span class="lock">固定</span>' : ''}</div></td>
      <td><input data-f="o:${i}:en" value="${esc(en)}" placeholder="${esc(auto !== x ? auto : '')}"></td>
      ${areaPrefixCell(x)}<td class="use">${n ? `<button class="lnk" data-use="${i}" title="在表里查看">${n}</button>` : '0'}</td>
      <td class="act"><button class="btn sm" data-mv="-1"${i ? '' : ' disabled'} title="上移">↑</button><button class="btn sm" data-mv="1"${i < list.length - 1 ? '' : ' disabled'} title="下移">↓</button><button class="btn sm danger" data-del="1"${lock ? ' disabled' : ''} title="删除">✕</button></td></tr>`;
  }).join('');
  const lines = glossText(tl).split('\n'), q = lc(DICT.q.trim());
  const ents = [];
  lines.forEach((l, i) => { const j = l.indexOf('='); if (j <= 0) return; const zh = l.slice(0, j).trim(), en = l.slice(j + 1).trim(); if (!q || lc(zh).includes(q) || lc(en).includes(q)) ents.push({ i, zh, en }); });
  const termRows = ents.map(e => `<tr data-g="${e.i}"><td><input data-f="g:${e.i}:zh" value="${esc(e.zh)}"></td><td><input data-f="g:${e.i}:en" value="${esc(e.en)}"></td><td class="act"><button class="btn sm danger" data-gdel="${e.i}" title="删除">✕</button></td></tr>`).join('');
  v.innerHTML = `<div class="scroll pad"><div class="ov-wrap"><div class="dict">
    <div class="card dict-side"><h3>下拉选项</h3><div class="dict-keys">${keys.map(k => `<button data-k="${esc(k)}" aria-current="${k === key}"><span>${esc(k)}</span><span class="n">${(o[k] || []).length}</span></button>`).join('')}</div>
      <div class="hint">表格里的下拉框也可以直接选“＋ 新增选项…”。</div>${deviceDictNav()}</div>
    <div class="card dict-main">
      <div class="dict-head"><h3>${esc(key)}</h3><span class="spacer"></span><span class="hint">译文语言</span><div class="seg" data-raw="1">${['en', 'sr'].map(l => `<button type="button" data-tl="${l}" aria-pressed="${l === tl}">${languageName(l)}</button>`).join('')}</div></div><div class="dict-head">${binds.length ? `<span class="hint">用于</span>${binds.map(b => `<span class="chip">${esc(b)}</span>`).join('')}` : ''}</div>
      <table class="dict-t"><thead><tr><th style="width:34px"></th><th>中文</th><th data-raw="1">${languageName(tl)}</th>${key === '区域' ? '<th>区域前缀</th>' : ''}<th style="width:56px">在用</th><th style="width:100px"></th></tr></thead>
      <tbody>${optRows}<tr class="add"><td class="rn">＋</td><td><input data-f="o:new:zh" id="dNewZh" placeholder="新选项（中文）"></td><td><input data-f="o:new:en" id="dNewEn" placeholder="${languageName(tl)}"></td>${areaPrefixCell(null)}<td></td><td class="act"><button class="btn sm primary" id="dAdd">添加</button></td></tr></tbody></table>
      <div class="hint">译文空着时自动翻译（灰字为自动译名）。改中文会同步改掉表里所有用到它的单元格。</div>
      ${anyLock ? '<div class="hint">标“固定”的选项程序要用来判断（画图、检查），中文不能改、不能删，译文可以改。</div>' : ''}
      ${DICT_HINT[key] ? `<div class="hint">${esc(DICT_HINT[key])}</div>` : ''}
    </div>
    <div class="card dict-terms">
      <div class="dict-head"><h3>术语对照</h3><input type="search" data-f="q" id="dQ" placeholder="搜索术语" value="${esc(DICT.q)}"><span class="n hint">${ents.length} 条</span><span class="spacer"></span><button class="btn sm" id="dText">按文本编辑…</button></div>
      <div class="hint">外文界面、外文 xlsx 和 CAD 图纸都用这张表翻译。名称会按词逐段替换，长词优先。</div>
      <table class="dict-t"><thead><tr><th>中文</th><th data-raw="1">${languageName(tl)}</th><th style="width:44px"></th></tr></thead>
      <tbody><tr class="add"><td><input data-f="g:new:zh" id="gNewZh" placeholder="新术语（中文）"></td><td><input data-f="g:new:en" id="gNewEn" placeholder="${languageName(tl)}"></td><td class="act"><button class="btn sm primary" id="gAdd">添加</button></td></tr>${termRows}</tbody></table>
    </div>
  </div></div></div>`;
  const sc = $('.scroll', v); if (sc) sc.scrollTop = top;
  if (act) { const el = v.querySelector(`[data-f="${CSS.escape(act)}"]`); if (el) { el.focus(); if (el.type === 'search') { const n = el.value.length; el.setSelectionRange(n, n); } } }
  bindDict(v, key, list);
}
function bindDict(v, key, list) {
  v.onclick = async e => {
    const t = e.target.closest('button'); if (!t) return;
    if (t.dataset.tl) { DICT.lang = t.dataset.tl; buildDict(); return; }
    const tl = dictLang();
    if (t.dataset.k) { DICT.key = t.dataset.k; buildDict(); return; }
    if (t.dataset.deviceDict) { DEVICE_DICT.key = t.dataset.deviceDict; if (DEVICE_DICT.key === '设备') DEVICE_DICT.area = ''; buildDict(); return; }
    const tr = t.closest('tr[data-i]'); const i = tr ? +tr.dataset.i : -1;
    if (t.dataset.mv && i >= 0) {
      const j = i + +t.dataset.mv; if (j < 0 || j >= list.length) return;
      const next = JSON.parse(JSON.stringify(S.state.options)); const a = next[key]; [a[i], a[j]] = [a[j], a[i]];
      commit([optionsOp(next)], '调整下拉选项顺序'); return;
    }
    if (t.dataset.del && i >= 0) {
      const x = list[i], n = optUsage(key, x);
      if (key === '设备类型' && S.state.templates.some(t => t['类型'] === x)) { toast(T('有模板在用这个类型，请先修改模板'), true); return; }
      const msg = LANG !== 'zh' ? L3('', `Delete “${esc(x)}” from the list?`, `Obrisati „${esc(x)}” iz liste?`) + (n ? '<br>' + L3('', `${n} cells use it; they keep their value.`, `Koristi se u ćelijama: ${n}; vrednost ostaje.`) : '') : `从列表里删除“${esc(x)}”？` + (n ? `<br>表里有 <b>${n}</b> 个单元格在用，删除后它们保留原值。` : '');
      if (!(await confirmBox(T('删除选项'), msg, T('删除'), true))) return;
      const next = JSON.parse(JSON.stringify(S.state.options)); next[key].splice(i, 1);
      commit([optionsOp(next)], '删除下拉选项'); return;
    }
    if (t.dataset.use && i >= 0) {
      const x = list[i]; const b = optBindings(key).find(([k, c]) => rows(k).some(r => str(r[c]) === x)); if (!b) return;
      const [k, c] = b; UI[k] = { q: '', f: {}, sort: null };
      if (FILTERS[k].some(f => f.key === c)) UI[k].f[c] = x; else UI[k].q = x;
      go(k); return;
    }
    if (t.id === 'dAdd') {
      const en = $('#dNewEn').value.trim(); let zh = $('#dNewZh').value.trim(); if (!zh) zh = en;
      const err = optionAddError(key, zh); if (err) { toast(err, true); return; }
      commit(addOptionOps(key, zh, en, tl), '新增下拉选项'); return;
    }
    if (t.dataset.gdel != null) {
      const L = glossText(tl).split('\n'); L.splice(+t.dataset.gdel, 1);
      commit([glossOp(L.join('\n'), tl)], '修改术语对照'); return;
    }
    if (t.id === 'gAdd') {
      const zh = $('#gNewZh').value.trim(), en = $('#gNewEn').value.trim();
      if (!zh || !en) { toast(T('中文和译文都要填'), true); return; }
      if (zh.includes('=')) { toast(T('中文里不能有“=”'), true); return; }
      commit([glossOp(glossPut(glossText(tl), zh, en), tl)], '修改术语对照'); return;
    }
    if (t.id === 'dText') {
      const wrap = document.createElement('div');
      wrap.innerHTML = `<div class="hint">每行：中文 = 译文</div><textarea id="glossTxt" data-raw="1" style="width:100%;min-height:360px;border:1px solid var(--line);border-radius:6px;padding:8px;background:var(--bg);font:13px/1.6 var(--font-mono)">${esc(glossText(tl))}</textarea>`;
      openModal({ title: '按文本编辑术语对照', body: wrap, wide: true, buttons: [{ label: '取消' }, { label: '应用', primary: true, onClick: () => commit([glossOp($('#glossTxt').value, tl)], '修改术语对照') }] });
    }
  };
  v.onchange = e => {
    const el = e.target, f = el.dataset && el.dataset.f;
    if (el.dataset.areaPrefix != null) {
      const a = el.dataset.areaPrefix, p = el.value.trim();
      if (p === prefixOf(a)) return;
      if (p.includes('/')) { el.value = prefixOf(a); toast(T('区域前缀不能包含斜杠'), true); return; }
      const next = { ...S.state.areaPrefix };
      if (p) Object.defineProperty(next, a, { value: p, enumerable: true, writable: true, configurable: true });
      else delete next[a];
      commit([deviceMeta('areaPrefix', next)], '区域前缀');
      return;
    }
    if (!f) return;
    const [kind, idx, part] = f.split(':'); if (idx === 'new') return;
    const val = el.value.trim(), tl = dictLang();
    if (kind === 'o') {
      const x = list[+idx]; if (x == null) return;
      if (part === 'en') { if (val !== glossEnOf(x, tl)) commit([glossOp(glossPut(glossText(tl), x, val), tl)], '修改下拉选项英文'); return; }
      if (val === x) return;
      if (isLockedOpt(key, x)) { el.value = x; return; }
      if (!val || val.includes('=') || list.includes(val)) { toast(!val ? T('请填写选项') : val.includes('=') ? T('选项里不能有“=”') : T('这个选项已经有了'), true); el.value = x; return; }
      const ops = renameOptionOps(key, x, val), n = ops.filter(op => op.t === 'set').length;
      commit(ops, '修改下拉选项');
      if (n) toast(L3(`已同步改掉 ${n} 个用到“${x}”的单元格`, `Updated ${n} cells that used “${x}”`, `Ažurirano ćelija sa „${x}”: ${n}`));
    } else if (kind === 'g') {
      const L = glossText(tl).split('\n'), i = +idx, l = L[i]; if (l == null) return;
      const j = l.indexOf('='); let zh = l.slice(0, j).trim(), en = l.slice(j + 1).trim();
      if (part === 'zh') zh = val; else en = val;
      if (zh.includes('=')) { toast(T('中文里不能有“=”'), true); el.value = l.slice(0, j).trim(); return; }
      if (!zh) L.splice(i, 1); else L[i] = `${zh} = ${en}`;
      commit([glossOp(L.join('\n'), tl)], '修改术语对照');
    }
  };
  v.oninput = e => { if (e.target.id === 'dQ') { DICT.q = e.target.value; clearTimeout(bindDict.t); bindDict.t = setTimeout(buildDict, 180); } };
  v.onkeydown = e => {
    if (e.key !== 'Enter') return;
    const id = e.target.id;
    if (id === 'dNewZh' || id === 'dNewEn') { e.preventDefault(); $('#dAdd').click(); }
    else if (id === 'gNewZh' || id === 'gNewEn') { e.preventDefault(); $('#gAdd').click(); }
    else if (e.target.tagName === 'INPUT' && e.target.dataset.f) { e.preventDefault(); e.target.blur(); }
  };
}

/* settings */
function buildSettings() {
  const o = S.state.options;
  const drawing = S.state.drawing || [];
  const yn = S.state.options['是/否'] || ['是', '否'];
  $('#setBody').innerHTML = `<div class="ov-wrap"><div class="settings">
    ${HOST ? '' : languageSettingsHTML()}
    ${HOST ? '<div class="card save-history" id="serverVersions" style="grid-column:1/-1"></div>' : saveHistoryHTML(S.state.saveHistory)}
    <div class="card" style="grid-column:1/-1"><h3>下拉选项与术语对照</h3><div class="hint">已移到“词库”页：可以逐条新增、改名（表里同步改）、删除，并填写英文和塞语。</div>
      <div><button class="btn primary" id="goDict">打开词库</button></div></div>
    <div class="card" style="grid-column:1/-1"><h3>绘图要求</h3><div class="hint">区域图默认按这里的选择显示；导出时写回“绘图要求”工作表。</div>
      <table class="dreq"><tbody>${drawing.map((d, i) => `<tr><td style="width:34%">${esc(d['项目'])}</td><td style="width:18%">${yn.includes(str(d['选择'])) || /前面板|空闲|区分|编号|红色|跨区域/.test(d['项目']) ? `<select data-i="${i}"><option value=""></option>${yn.map(v => `<option value="${esc(v)}"${v === str(d['选择']) ? ' selected' : ''}>${esc(v)}</option>`).join('')}</select>` : `<input data-i="${i}" value="${esc(d['选择'])}">`}</td><td style="color:var(--muted);font-size:12px">${esc(d['说明'])}</td></tr>`).join('')}</tbody></table>
      <div><button class="btn primary" id="drApply">应用绘图要求</button></div></div>
    <div class="card"><h3>总图地名对照</h3><div class="hint">光缆总图里的地名写法和本表区域不一致时，在这里对照。每行：区域 = 别名1, 别名2。只保存在本页面，不写进 xlsx。</div>
      <textarea id="alias">${esc(S.state.aliases != null ? S.state.aliases : DEFAULT_ALIASES)}</textarea><div><button class="btn primary" id="alApply">应用</button></div></div>
    ${HOST ? '' : `<div class="card"><h3>给 AI 的说明</h3><div class="hint">文件里附了一份说明，写清了用途、数据位置、各字段含义和规则。把这个 HTML 交给 AI 时，它能据此读懂并修改数据；也可以复制下来单独发给 AI。</div>
      <div class="btngroup"><button class="btn" id="aiCopy">复制说明</button><button class="btn" id="aiShow">查看说明</button></div></div>`}
    <div class="card"><h3>保存与导出</h3><div class="hint" style="font-size:13px;line-height:1.7"${LANG !== 'zh' ? ' data-raw="1"' : ''}>${HOST ? settingsHelpServer() : LANG !== 'zh' ? settingsHelpEn() : `
      ${S.mode === 'file' ? '这是本地 HTML 文件。首次在支持直接写入的浏览器中点“保存”时，请选中正在打开的原文件并授权。浏览器记住授权后，后续保存直接写回原文件。“另存为…”用于创建副本。只支持下载的浏览器会生成新的 HTML 文件。' : '“保存”把修改存进这个页面，换电脑、手机打开都能看到；' + (S.canSave ? '你可以保存。' : '<b>当前视图不能保存</b>（' + esc(S.readOnlyReason) + '）。') + '“下载 HTML”生成一个带全部数据的离线文件。'}<br>
      保存之前的修改会暂存在这个浏览器里，误关页面后再打开可以恢复。<br>
      “导出 xlsx”按原表的格式、公式、下拉和颜色规则生成文件，可以直接发给别人或在 Excel / WPS 里继续改；改完用“导入 xlsx”放回来。<br>
      在“语言设置”里更改文件默认语言后，点“保存”把它写入 HTML。顶部语言按钮只改变当前浏览器的显示。英文界面下“导出 xlsx”导出英文版（工作表、表头、选项都是英文，附一张隐藏的对照表 _zh），导入它时会自动换回中文。`}</div></div>
  </div></div>`;
  if (HOST) loadServerVersions(); else bindLanguageSettings();
  $('#goDict').onclick = () => go('dict');
  $('#drApply').onclick = () => {
    const next = JSON.parse(JSON.stringify(drawing)); $$('.dreq [data-i]').forEach(el => next[+el.dataset.i]['选择'] = el.value);
    commit([{ t: 'meta', key: 'drawing', old: JSON.stringify(S.state.drawing), val: JSON.stringify(next) }], '修改绘图要求');
  };
  const aiText = () => (document.getElementById('ai-readme') || {}).textContent || '';
  if ($('#aiCopy')) $('#aiCopy').onclick = async () => { try { await navigator.clipboard.writeText(aiText().trim()); toast(L3('已复制给 AI 的说明', 'AI notes copied', 'Uputstvo je kopirano')); } catch (_) { toast(L3('浏览器不允许复制，请点“查看说明”手动复制', 'Copy was blocked; use “View notes” and copy by hand.', 'Kopiranje je blokirano; otvorite uputstvo i kopirajte ručno.'), true); } };
  if ($('#aiShow')) $('#aiShow').onclick = () => { const pre = document.createElement('pre'); pre.setAttribute('data-raw', '1'); pre.style.cssText = 'white-space:pre-wrap;font:12px/1.55 var(--font-mono);margin:0;max-height:60vh;overflow:auto'; pre.textContent = aiText().trim(); openModal({ title: '给 AI 的说明', body: pre, wide: true }); };
  $('#alApply').onclick = () => commit([{ t: 'meta', key: 'aliases', old: JSON.stringify(S.state.aliases ?? null), val: JSON.stringify($('#alias').value) }], '修改地名对照');
}

function settingsHelpServer() {
  return L3(
    '“保存”把修改存到服务器，所有人打开都能看到，每次保存都留有历史版本和操作记录。<br>没保存的修改会暂存在这个浏览器里，误关页面后再打开可以恢复。<br>“导出 xlsx”按原表的格式、公式和下拉生成文件，用当前界面的语言；改完用“导入 xlsx”放回来，外文版会自动换回中文。<br>“导出 CAD 图纸”在区域图里，可选中文、英文、塞语或双语。<br>“下载 HTML”生成一个带全部数据的离线文件，离线时也能查看。',
    '“Save” stores the changes on the server for everyone; each save is kept in the version history and the operation log.<br>Unsaved changes stay in this browser and can be restored after closing the page by mistake.<br>“Export xlsx” keeps the original format, formulas and drop-downs, in the language of the interface; bring it back with “Import xlsx” (translated values are turned back into Chinese).<br>“Export CAD drawings” is on the area diagram: Chinese, English, Serbian or bilingual.<br>“Download HTML” makes an offline file with all data.',
    '„Sačuvaj” čuva izmene na serveru za sve; svako čuvanje ostaje u istoriji verzija i evidenciji radnji.<br>Nesačuvane izmene ostaju u ovom pregledaču i mogu se vratiti.<br>„Izvezi xlsx” zadržava format, formule i liste, na jeziku prikaza; vraća se sa „Uvezi xlsx” (prevodi se vraćaju na kineski).<br>„Izvezi CAD crteže” je na šemi zone: kineski, engleski, srpski ili dvojezično.<br>„Preuzmi HTML” pravi fajl sa svim podacima za rad bez mreže.');
}
function settingsHelpEn() {
  return (S.mode === 'file' ? 'On the first save in a browser that supports direct file access, select the original HTML file and grant write permission. Later saves reuse the remembered file while permission is available. “Save as…” stores a separate copy. Browsers without direct file access download a new HTML file.' : '“Save” stores changes in this page, so they show on any computer or phone; ' + (S.canSave ? 'you can save.' : '<b>this view cannot save</b>.') + ' “Download HTML” makes an offline file with all data.')
    + '<br>Unsaved changes are kept in this browser, so they can be restored after closing the page by mistake.<br>“Export xlsx” builds the workbook in the original template (formats, formulas, drop-downs, colour rules); edit it in Excel / WPS and bring it back with “Import xlsx”.<br>Change the file default in Language settings and save the HTML to keep it. The language button at the top changes the display in this browser only. In English, “Export xlsx” writes an English workbook (sheets, headers and lists in English, plus a hidden “_zh” lookup sheet); importing it turns the values back into Chinese.<br>“Export CAD drawings” (Area diagram) writes a DXF in the reference style: Chinese, English or both; Ctrl+click arrow labels, brackets and boxes to jump.';
}

/* boot */
async function boot() {
  LANG = effectiveViewLanguage();
  const emb = document.getElementById('embedded-data');
  S.mode = emb ? 'file' : HOST ? 'server' : 'web';
  try {
    if (HOST) S.state = await HOST.load();
    else if (emb) S.state = JSON.parse(emb.textContent);
    else { const r = await fetch('data.json', { cache: 'no-store' }); if (!r.ok) throw new Error('HTTP ' + r.status); S.state = await r.json(); }
  } catch (e) { $('#loading').textContent = L3('台账数据读取失败（' + e.message + '），请刷新页面。', 'The register could not be loaded (' + e.message + '). Refresh the page.', 'Evidencija nije učitana (' + e.message + '). Osvežite stranicu.'); return; }
  S.state.meta = S.state.meta || {}; S.loadedSavedAt = S.state.meta.savedAt;
  ensureIpSheet(S.state);
  ensureOptionLists(S.state);
  ensureDeviceLists(S.state);
  S.state.lang=ledgerDefaultLanguage(S.state);
  initializeSaveHistory();
  LANG=effectiveViewLanguage();
  if (!$('#v-dict')) { const sec = document.createElement('section'); sec.className = 'view'; sec.id = 'v-dict'; $('#v-settings').before(sec); }
  if (!$('#v-ips')) { const sec = document.createElement('section'); sec.className = 'view'; sec.id = 'v-ips'; $('#v-dict').before(sec); } // offline copies keep their old shell
  if (!$('#fileImportIp')) { const f = document.createElement('input'); f.type = 'file'; f.id = 'fileImportIp'; f.accept = '.xlsx,.xls,.xlsm,.csv'; f.hidden = true; document.body.append(f); }
  rebuildIndex();
  $('#loading').remove();
  $('#btnUndo').onclick = undo; $('#btnRedo').onclick = redo; $('#btnSave').onclick = save;
  $('#btnExport').onclick = exportXlsx;
  $('#btnHtml').onclick = downloadHtml;
  if (emb) { $('#btnHtml').textContent = '另存为…'; $('#btnHtml').title = '把当前数据另存成一个新的 HTML 文件'; $('#btnSave').title = '保存到本地 HTML 文件 (Ctrl+S)'; }
  $('#btnImport').onclick = () => $('#fileImport').click();
  $('#fileImport').onchange = e => { const f = e.target.files[0]; e.target.value = ''; if (f) importXlsx(f); };
  $('#drClose').onclick = closeDrawer;
  $('#btnLang').onclick = () => {
    finishEdit(true);
    changeBrowserLanguage(VIEW_LANGS[(VIEW_LANGS.indexOf(LANG)+1)%VIEW_LANGS.length]);
  };
  i18nStart();
  S.canSave = false; S.readOnlyReason = HOST ? '' : '正在连接保存功能…';
  if (HOST) { S.canSave = HOST.canEdit; S.readOnlyHard = !HOST.canEdit; if (!HOST.canEdit) S.readOnlyReason = '你只有查看权限，不能修改。'; }
  updateSaveUI();
  bindSearch();
  go(location.hash.slice(1) || 'map');
  window.addEventListener('hashchange', () => { const h = location.hash.slice(1); if (h && h !== CUR) go(h); });
  document.addEventListener('keydown', e => {
    const inField = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName);
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); save(); }
    else if ((e.ctrlKey || e.metaKey) && !inField && e.key.toLowerCase() === 'z') { e.preventDefault(); if (modalClose) return; e.shiftKey ? redo() : undo(); }
    else if ((e.ctrlKey || e.metaKey) && !inField && e.key.toLowerCase() === 'y') { e.preventDefault(); if (modalClose) return; redo(); }
    else if (e.key === 'Escape' && (!inField || modalClose && document.activeElement.matches('select,[type=checkbox]'))) { if (modalClose) modalClose(); else if (!wireEsc() && !fibEsc()) closeDrawer(); }
  });
  window.addEventListener('beforeunload', e => { if (S.dirty) { writeDraft(); e.preventDefault(); e.returnValue = ''; } });
  if (HOST) startServerMode();
  if (!S.readOnlyHard) checkDraft();
  setLang(LANG);
  if (HOST) { HOST.ready = true; HOST.openPending(); return; }
  // capabilities (claude.ai only)
  if (S.mode === 'file') { S.canSave = true; S.readOnlyReason = ''; openFileTarget(); updateSaveUI(); }
  else if (window.claude && claude.use) {
    claude.use('artifact').then(a => { S.cap.artifact = a; S.canSave = !!a; S.readOnlyReason = a ? '' : '这个视图不能保存，修改只保存在本浏览器草稿里；可以导出 xlsx。'; updateSaveUI(); }).catch(() => { S.readOnlyReason = '保存功能不可用'; updateSaveUI(); });
    claude.use('downloads').then(d => { S.cap.downloads = d; }).catch(() => {});
  } else { S.readOnlyReason = '这里是本地预览，不能保存到页面；可以导出 xlsx。'; updateSaveUI(); }
}
/* ---------- inside the work-record system: data on the server (GET / PUT /api/topology) ---------- */
function startServerMode() {
  document.body.classList.add('hosted'); document.body.classList.toggle('readonly', !!S.readOnlyHard); document.body.classList.toggle('no-export', !HOST.canExport); document.body.classList.toggle('no-import', !HOST.canImport);
  if (S.readOnlyHard) { $('#saveState').textContent = T('只读'); }
  $('#btnSave').title = '保存到服务器 (Ctrl+S)';
  $('#btnImportHtml').onclick = () => $('#fileImportHtml').click();
  $('#fileImportHtml').onchange = e => { const f = e.target.files[0]; e.target.value = ''; if (f) importLedgerHtml(f); };
  if (!HOST.version) {
    const bn = $('#banner');
    bn.innerHTML = `<span>${S.readOnlyHard ? '还没有台账数据，请联系管理员导入。' : '还没有台账数据。请导入以前单独使用的 HTML 台账文件，或直接新增设备。'}</span>${!HOST.canImport ? '' : '<button class="btn sm primary" id="bnImport">导入台账 HTML</button>'}`;
    bn.classList.add('show');
    const b = $('#bnImport'); if (b) b.onclick = () => $('#fileImportHtml').click();
  }
}
async function saveServer() {
  if (!S.canSave) { toast(T(S.readOnlyReason || '你只有查看权限，不能修改。'), true); return; }
  const b = $('#btnSave');
  saveInFlight = true; b.textContent = '保存中…'; updateSaveUI();
  try {
    const staged = stageLedgerSave('save', S.templateB64);
    const entry = staged.snapshot.saveHistory.pop(); // the server keeps the history itself
    await HOST.save(staged.snapshot, S.templateDirty ? staged.template : null, entry);
    completeLedgerSave(staged);
    $('#banner').classList.remove('show');
    toast(T('已保存，大家打开都能看到。'));
  } catch (e) {
    if (e.status === 409) {
      writeDraft();
      if (await confirmBox(T('有人刚保存了新版本，你的修改没有覆盖它。'), T('重新载入后，你的修改会作为草稿保留，可以选择恢复。'), T('重新载入'))) { S.dirty = false; location.reload(); }
    } else if (e.status === 401) { writeDraft(); toast(T('登录已过期，请重新登录后再保存。'), true); }
    else if (e.status === 403) toast(T('你只有查看权限，不能修改。'), true);
    else if (e.status === 413) toast(T('数据太大，保存不了。'), true);
    else if (!e.status) toast(T('网络不通，修改仍在页面上，请稍后再保存。'), true);
    else toast(T('保存失败：') + e.message + T('。修改仍在页面上，请稍后再试。'), true);
  } finally { saveInFlight = false; b.textContent = '保存'; updateSaveUI(); }
}
// put another complete register in place of the current one (undo brings it back)
function replaceLedger(next, label) {
  // a register from before the IP table existed says nothing about it: keep the current one
  if (!next.sheets.ips) next.sheets.ips = { cols: cols('ips').slice(), rows: rows('ips').map(({ _id, ...r }) => r) };
  ensureIpSheet(next);
  for (const k of SHEET_KEYS) for (const r of next.sheets[k].rows) if (!r._id) r._id = 'r' + (next.nid = (next.nid || 0) + 1);
  ensureOptionLists(next); ensureDeviceLists(next); placeOldNumberCol(next);
  commit([{ t: 'replace', old: JSON.stringify(S.state), val: JSON.stringify(next) }], label);
  AREA.area = null; go(CUR);
}
async function importLedgerHtml(file) {
  const doc = new DOMParser().parseFromString(await file.text(), 'text/html');
  let next = null; try { next = JSON.parse(doc.getElementById('embedded-data').textContent); } catch (_) {}
  if (!next || !next.sheets || !SHEET_KEYS.every(k => k === 'ips' && !next.sheets[k] || next.sheets[k] && Array.isArray(next.sheets[k].rows))) { toast(T('这个文件里没有台账数据，不能导入。请选择网络连线台账的 HTML 文件。'), true); return; }
  const lines = SHEET_KEYS.map(k => `${esc(T(SHEET_TITLE[k]))}: ${rows(k).length} → <b>${(next.sheets[k] || S.state.sheets[k]).rows.length}</b>`).join('<br>');
  if (!await confirmBox(T('用导入的文件替换当前数据'), `<div data-raw="1">${esc(file.name)}<br><br>${lines}<br><br>${S.state.cableNaming && !next.cableNaming ? `<b>${esc(L3('这个文件是线缆重新编号以前的，导入后编号会变回旧的。', 'This file is from before the cables were renumbered: the old numbers come back.', 'Ovaj fajl je od pre nove numeracije kablova: vraćaju se stari brojevi.'))}</b><br><br>` : ''}${esc(T('可以用“撤销”退回。'))}</div>`, T('替换'))) return;
  const tpl = (doc.getElementById('embedded-template') || {}).textContent;
  try { await askTransfer('topology_import'); } catch (e) { toast(T('导入失败：') + e.message, true); return; }
  if (tpl && tpl.trim()) { S.templateB64 = tpl.trim(); S.templateDirty = true; }
  replaceLedger(next, '导入台账 HTML');
  $('#banner').classList.remove('show');
  toast(T('已导入，记得点“保存”'));
}
function saveSummaryLines(entry) {
  const n = (k, v) => v ? T(k) + ' ' + v : '';
  return Object.entries(entry.sheets || {}).map(([k, d]) => `${T(SHEET_TITLE[k] || k)}: ${[n('新增', d.added), n('修改', d.changed), n('删除', d.removed), d.reordered ? T('行顺序变更') : ''].filter(Boolean).join(' · ')}`)
    .concat([...new Set((entry.settings || []).map(k => T(SAVE_SETTING_LABELS[k] || k)))].join(', ') || []);
}
async function loadServerVersions() {
  const box = $('#serverVersions'); if (!box) return;
  const head = `<h3>${esc(T('历史版本'))}</h3><div class="hint">${esc(T('服务器保留最近 100 个版本。恢复后要点“保存”才生效。'))}</div>`;
  let list; try { list = await HOST.versions(); } catch (_) { box.innerHTML = head + `<div class="hint">${esc(T('读取失败'))}</div>`; return; }
  if (!document.contains(box)) return;
  if (!list.length) { box.innerHTML = head + `<div class="hint">${esc(T('还没有保存记录'))}</div>`; return; }
  box.innerHTML = head + `<div class="save-history-scroll"><table class="dict-t" data-raw="1"><thead><tr>${['版本', '保存时间', '保存人', '改动摘要', ''].map(h => `<th>${esc(T(h))}</th>`).join('')}</tr></thead><tbody>${list.map(v =>
    `<tr><td class="mono">${v.version}</td><td>${esc(HOST.time(v.saved_at))}</td><td>${esc(v.saved_by)}${(v.summary || {}).ai_question ? `<div class="hint">${esc(T('通过 AI'))}</div>` : ''}</td><td>${(saveSummaryLines(v.summary || {}).concat(((v.summary || {}).settings || []).length || Object.keys((v.summary || {}).sheets || {}).length ? [] : [T('无数据改动')])).map(s => `<div>${esc(s)}</div>`).join('')}</td>
    <td class="act">${v.version === HOST.version ? esc(T('当前')) : S.readOnlyHard ? '' : `<button class="btn sm" data-ver="${v.version}">${esc(T('恢复这个版本'))}</button>`}</td></tr>`).join('')}</tbody></table></div>`;
  $$('[data-ver]', box).forEach(b => b.onclick = async () => {
    if (!await confirmBox(T('恢复这个版本'), `<div data-raw="1">${esc(T('把这个版本的数据放回来？'))} (${b.dataset.ver})</div>`, T('恢复这个版本'))) return;
    let d; try { d = await HOST.version_(b.dataset.ver); } catch (_) { toast(T('读取失败'), true); return; }
    replaceLedger(d, '恢复版本'); toast(T('已放回，记得点“保存”'));
  });
}
boot();
