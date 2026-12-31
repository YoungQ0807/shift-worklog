'use strict';
/* ===== 和工作记录系统的连接 =====
   先从 /api/camera-topology 读数据，再加载 app.js（它一加载就画图）。登录凭据用外层页面的（同源，views/CameraTopology.vue）。
   每次修改先写进浏览器草稿，再自动存到服务器；存的时候带版本号，别人先存了就不会互相覆盖。 */
const HOST = (() => {
  const q = new URLSearchParams(location.search), CODES = ['zh', 'en', 'sr'];
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
  const T = {
    loadFailed: ['数据读取失败：{x}', 'Could not load the data: {x}', 'Učitavanje podataka nije uspelo: {x}'],
    retry: ['重试', 'Try again', 'Pokušaj ponovo'],
    empty: ['还没有数据。点「导入数据」，选原来的单机版 HTML，或从别处导出的数据文件。', 'No data yet. Click “Import data” and pick the old stand-alone HTML or an exported data file.', 'Još nema podataka. Kliknite „Uvezi podatke“ i izaberite stari samostalni HTML ili datoteku izvoza.'],
    emptyView: ['还没有数据，等有修改权限的人导入。', 'No data yet. Someone with edit permission has to import it.', 'Još nema podataka. Treba da ih uveze osoba sa pravom izmene.'],
    importData: ['导入数据', 'Import data', 'Uvezi podatke'],
    conflict: ['别人刚保存了新版本，你最近的修改没有存上。先下载你的修改留底，再载入最新版本。', 'Someone saved a newer version, so your latest changes were not saved. Download them for reference, then load the latest version.', 'Neko je sačuvao noviju verziju, pa vaše poslednje izmene nisu sačuvane. Preuzmite ih radi evidencije, pa učitajte najnoviju verziju.'],
    download: ['下载我的修改', 'Download my changes', 'Preuzmi moje izmene'],
    reload: ['载入最新版本', 'Load the latest version', 'Učitaj najnoviju verziju'],
    history: ['历史版本', 'Version history', 'Istorija verzija'],
    close: ['关闭', 'Close', 'Zatvori'],
    restore: ['恢复到这一版', 'Restore this version', 'Vrati ovu verziju'],
    current: ['当前版本', 'Current version', 'Trenutna verzija'],
    noHistory: ['还没有历史版本', 'No versions yet', 'Još nema verzija'],
    summary: ['新增 {a} · 修改 {c} · 删除 {r}', 'Added {a} · changed {c} · deleted {r}', 'Dodato {a} · izmenjeno {c} · obrisano {r}'],
    restoreAsk: ['恢复到 {t} 的版本？现在的内容会留在历史版本里，可以再恢复回来。', 'Restore the version from {t}? The present content stays in the version history and can be brought back.', 'Vratiti verziju od {t}? Sadašnji sadržaj ostaje u istoriji verzija i može se ponovo vratiti.'],
    importAsk: ['文件「{f}」里有 {d} 台设备、{i} 条 IP、{p} 张照片。', 'File “{f}” contains {d} devices, {i} IP entries and {p} photos.', 'Datoteka „{f}“ sadrži: uređaji {d}, IP zapisi {i}, fotografije {p}.'],
    importOver: ['\n\n注意：系统里已有 {d} 台设备、{i} 条 IP，导入后会被整个替换（旧内容留在历史版本里，可以恢复）。\n\n确定要替换吗？', '\n\nWarning: the system already holds {d} devices and {i} IP entries. Importing replaces all of them (the old content stays in the version history and can be restored).\n\nReplace them?', '\n\nPažnja: sistem već sadrži uređaje ({d}) i IP zapise ({i}). Uvoz ih u celosti zamenjuje (stari sadržaj ostaje u istoriji verzija i može se vratiti).\n\nZameniti?'],
    importNew: ['\n\n确定导入吗？', '\n\nImport it?', '\n\nUvesti?'],
    importing: ['正在导入照片 {n} / {m} …', 'Importing photos {n} / {m} …', 'Uvoz fotografija {n} / {m} …'],
    importBad: ['这个文件不是有效的拓扑数据，什么都没改。', 'This file is not valid topology data. Nothing was changed.', 'Datoteka ne sadrži ispravne podatke topologije. Ništa nije menjano.'],
    offline: ['离线查看版，只能看不能改。内容截至 {t}', 'Offline copy, view only. Content as of {t}', 'Verzija za pregled bez mreže, bez izmena. Stanje: {t}'],
    language: ['语言', 'Language', 'Jezik'],
    importFailed: ['导入没有完成，图没有改动：{x}', 'The import did not finish and the topology is unchanged: {x}', 'Uvoz nije završen, topologija nije menjana: {x}'],
  };
  const OFF = document.currentScript.dataset.offline !== undefined; // 下载的离线查看版：数据和程序都在这一个文件里
  const OFF_TAG = '<script id="offlineData" type="application/json">';
  const H = {
    lang: Math.max(0, CODES.indexOf(q.get('lang'))), version: 0, canEdit: false, canExport: false, canImport: false, userId: 0, conflict: false,
    photoUrls: {}, photoThumbs: {}, photoInfo: {}, texts: {}, key: 'camera-topology',
    t(k, v = {}) { return T[k][H.lang].replace(/\{(\w)\}/g, (_, n) => v[n] ?? ''); },
    /** 导出、导入以前先问服务器：核对权限并留痕（/api/transfers），没有权限会抛错 */
    transfer: kind => H.call('/../transfers', { method: 'POST', body: JSON.stringify({ kind }) }),
    async call(path, opt = {}) {
      const headers = { Authorization: 'Bearer ' + (localStorage.getItem('token') || '') };
      if (typeof opt.body === 'string') headers['Content-Type'] = 'application/json';
      const r = await fetch('/api/camera-topology' + path, { ...opt, headers, cache: 'no-store' });
      if (r.ok) return r.status === 204 ? null : r.json();
      if (r.status === 401 && window.parent !== window) window.parent.postMessage({ type: 'topology-auth' }, location.origin);
      let detail = ''; try { detail = (await r.json()).detail; } catch { /* 不是 JSON */ }
      throw Object.assign(Error(typeof detail === 'string' && detail ? detail : 'HTTP ' + r.status), { status: r.status });
    },
    // 图里没填这种语言时，用后台翻译好的（values 按 中 / 英 / 塞）
    text(values, lang) { for (const v of values) { const got = v && H.texts[v]?.[CODES[lang]]; if (got) return got; } return ''; },
    async translate(text) { const r = await H.call('/translate', { method: 'POST', body: JSON.stringify({ text }) }); return CODES.map(c => r[c]); },
    async put(nodes, deviceMax, more = {}) {
      const r = await H.call('', { method: 'PUT', body: JSON.stringify({ base_version: H.version, nodes, device_max: deviceMax, ...more }) });
      H.version = r.version; localStorage.setItem(H.key + '.base', String(r.version));
    },
    async uploadPhoto(id, src) {
      const form = new FormData(); form.append('file', await (await fetch(src)).blob(), id + '.jpg');
      const p = await H.call('/photos/' + encodeURIComponent(id), { method: 'PUT', body: form });
      H.photoInfo[id] = { width: p.width, height: p.height, file: id + '.jpg' }; H.photoUrls[id] = p.url;
    },
    showConflict() {
      if (H.conflict) return; H.conflict = true;
      const bar = el('div', undefined, 'host-bar'), get = el('button', H.t('download')), go = el('button', H.t('reload'), 'primary');
      get.onclick = () => H.app.exportData('camera_backup');
      go.onclick = () => { H.dropDraft(); H.reloading = true; location.reload(); };
      bar.append(el('span', H.t('conflict')), get, go); document.body.prepend(bar);
    },
    dropDraft() { for (const k of ['', '.confirmed', '.base']) localStorage.removeItem(H.key + k); },
    count(nodes) { return { d: nodes.filter(n => n.code).length, i: nodes.filter(n => n.ip).length }; },

    // ---- 导入：本页「导出数据」的 JSON，或原来的单机版 HTML ----
    async readFile(file) {
      const text = await file.text(), off = text.lastIndexOf(OFF_TAG); let d; // 数据在页尾，前面的程序里也有这个标签的字样
      if (off >= 0) d = JSON.parse(text.slice(off + OFF_TAG.length, text.indexOf('<', off + 1)));
      else if (/^\s*[[{]/.test(text)) d = JSON.parse(text);
      else {
        const grab = re => { const m = re.exec(text); return m ? JSON.parse(m[1]) : null; };
        const nodes = grab(/^globalThis\.cadTopology = (\[.*\]);$/m), src = grab(/^const equipmentPhotos=(\{.*\});$/m) || {};
        const names = grab(/^const serbianTitles=(\{.*\});$/m) || {}, areas = grab(/^const serbianAreas=(\{.*\});$/m) || {};
        if (!nodes) throw Error('format');
        // 单机版里塞语译名的一部分写在程序里，搬到数据里来，显示和原来一样
        for (const n of nodes) { if (!n.ip && !n.sr && names[n.en]) n.sr = names[n.en]; if (n.area && !n.areaSr && areas[n.areaEn]) n.areaSr = areas[n.areaEn]; }
        d = { nodes, photos: Object.fromEntries(Object.entries(src).map(([id, s]) => [id, { src: s }])),
          deviceMax: Number(/<meta name="topology-revision"[^>]*data-device-max="(\d+)"/.exec(text)?.[1]) || 0 };
      }
      if (!d || !Array.isArray(d.nodes)) throw Error('format');
      const photos = d.photos || {};
      const nodes = d.nodes.map(n => { const m = { ...n }; if (!m.photoRefs && photos[m.id]) m.photoRefs = [m.id]; return m; });
      H.app.validate(nodes);
      const used = [...new Set(nodes.flatMap(n => n.photoRefs || []))];
      if (used.some(id => !String(photos[id]?.src || '').startsWith('data:image/jpeg;base64,'))) throw Error('photos');
      return { nodes, photos, used, deviceMax: Number(d.deviceMax) || 0, texts: d.texts || {} };
    },
    async importFile(file) {
      let d; try { d = await H.readFile(file); } catch { alert(H.t('importBad')); return; }
      const now = H.count(H.app.nodes());
      const ask = H.t('importAsk', { f: file.name, p: d.used.length, ...H.count(d.nodes) }) + (H.app.nodes().length ? H.t('importOver', now) : H.t('importNew'));
      if (!confirm(ask)) return;
      const box = el('dialog', undefined, 'host-wait'), line = el('p'); box.append(line); box.oncancel = e => e.preventDefault(); document.body.append(box); box.showModal();
      try {
        await H.transfer('camera_import');
        if (!await H.app.flush()) throw Error('save');
        const renamed = new Map(); let n = 0;
        for (const id of d.used) {
          line.textContent = H.t('importing', { n: ++n, m: d.used.length });
          try { await H.uploadPhoto(id, d.photos[id].src); } catch (e) {
            if (e.status !== 409) throw e;
            const fresh = 'p-' + H.uuid(); await H.uploadPhoto(fresh, d.photos[id].src); renamed.set(id, fresh); // 编号已被另一张照片用了
          }
        }
        const nodes = d.nodes.map(x => x.photoRefs ? { ...x, photoRefs: x.photoRefs.map(id => renamed.get(id) || id) } : x);
        await H.put(nodes, d.deviceMax, { separate: true, texts: d.texts });
        H.dropDraft(); H.reloading = true; location.reload();
      } catch (e) { box.remove(); if (e.status === 409) H.showConflict(); alert(H.t('importFailed', { x: e.message })); }
    },
    // crypto.randomUUID 只在 https / 本机可用，内网 http 地址下没有
    uuid() { const b = crypto.getRandomValues(new Uint8Array(16)); b[6] = b[6] & 15 | 64; b[8] = b[8] & 63 | 128; return [...b].map(x => x.toString(16).padStart(2, '0')).join('').replace(/^(.{8})(.{4})(.{4})(.{4})/, '$1-$2-$3-$4-'); },

    // ---- 历史版本 ----
    async openHistory() {
      if (!await H.app.flush()) return;
      let rows; try { rows = await H.call('/versions'); } catch (e) { alert(H.t('loadFailed', { x: e.message })); return; }
      const box = el('dialog', undefined, 'host-history'), list = el('ul'), done = el('button', H.t('close'));
      const time = s => new Date(s).toLocaleString(['zh-CN', 'en-GB', 'sr-Latn'][H.lang], { dateStyle: 'medium', timeStyle: 'short' });
      for (const [i, v] of rows.entries()) {
        const li = el('li'), what = el('div'), s = v.summary || {};
        what.append(el('b', time(v.saved_at) + (v.saved_by ? ' · ' + v.saved_by : '')), el('small', H.t('summary', { a: s.added || 0, c: s.changed || 0, r: s.removed || 0 }))); li.append(what);
        if (!i) li.append(el('span', H.t('current')));
        else if (H.canEdit) {
          const b = el('button', H.t('restore')); li.append(b);
          b.onclick = async () => {
            if (!confirm(H.t('restoreAsk', { t: time(v.saved_at) }))) return;
            try { const old = await H.call('/versions/' + v.version); await H.put(old.nodes, 0, { separate: true }); H.dropDraft(); H.reloading = true; location.reload(); }
            catch (e) { if (e.status === 409) { box.remove(); H.showConflict(); } else alert(e.message); }
          };
        }
        list.append(li);
      }
      done.onclick = () => box.remove(); box.onclose = () => box.remove();
      box.append(el('h2', H.t('history')), rows.length ? list : el('p', H.t('noHistory')), done); document.body.append(box); box.showModal();
    },

    // ---- 给 views/CameraTopology.vue 用 ----
    setLang(code) { const i = CODES.indexOf(code); if (i < 0 || i === H.lang) return; H.lang = i; H.app?.setLang(i); H.label(); },
    dirty: () => !!H.app?.dirty(),
    flush: () => H.app ? H.app.flush() : Promise.resolve(true),
    label() { const b = document.getElementById('history'); if (b) b.textContent = H.t('history'); const e = document.getElementById('hostEmpty');
      if (e) { e.querySelector('p').textContent = H.t(H.canImport ? 'empty' : 'emptyView'); const go = e.querySelector('button'); if (go) go.textContent = H.t('importData'); } },
  };
  // ---- 离线查看版 ----
  // 把页面、样式、程序和数据装进一个 HTML；d 和「导出数据」的内容一样，另带小图
  H.offlineHtml = async d => {
    const [page, css, host, ...app] = await Promise.all(['index.html', 'app.css', 'host.js', 'app.js'].map(async f => { const r = await fetch(f, { cache: 'no-store' }); if (!r.ok) throw Error(f); return r.text(); }));
    const data = JSON.stringify({ ...d, savedAt: new Date().toISOString(), lang: H.lang }).replace(/</g, '\\u003c');
    // 先放页尾，再放页头：每次都只认页面自己的标签，不会碰到放进去的内容
    return page.replace(/<script src="\/wincc-app\/theme-frame.js"><\/script>\n?/, '').replace('</body>', () => OFF_TAG + data + '<\/script><script id="offlineApp" type="text/plain">' + app.join('\n') + '<\/script></body>')
      .replace(/<script src="host.js"><\/script>/, () => '<script data-offline>' + host + '<\/script>')
      .replace(/<link rel="stylesheet"[^>]*>/, () => '<style>' + css + '</style>');
  };
  H.offlineNote = () => OFF ? H.t('offline', { t: new Date(H.savedAt).toLocaleString(['zh-CN', 'en-GB', 'sr-Latn'][H.lang], { dateStyle: 'medium', timeStyle: 'short' }) }) : '';
  function startOffline() {
    const d = JSON.parse(document.getElementById('offlineData').textContent);
    Object.assign(H, { lang: d.lang, savedAt: d.savedAt, texts: d.texts, key: 'camera-topology.offline' });
    for (const [id, p] of Object.entries(d.photos)) { H.photoUrls[id] = p.src; H.photoThumbs[id] = p.thumb; H.photoInfo[id] = { width: p.width, height: p.height, file: id + '.jpg' }; }
    globalThis.cadTopology = d.nodes;
    document.body.classList.add('read-only', 'offline');
    const pick = el('select'); pick.id = 'offlineLang'; pick.setAttribute('aria-label', H.t('language'));
    ['中文', 'English', 'Srpski'].forEach((n, i) => pick.append(new Option(n, CODES[i]))); pick.value = CODES[H.lang]; pick.onchange = () => H.setLang(pick.value);
    document.getElementById('search').append(pick);
    const s = document.createElement('script'); s.textContent = document.getElementById('offlineApp').textContent; document.body.append(s);
    document.getElementById('hostWait').remove(); document.body.classList.remove('host-loading');
  }
  // 外层页面 30 分钟没有操作会自动退出共用手机：在这里面操作也要算
  if (window.parent !== window) for (const ev of ['pointerdown', 'keydown']) window.addEventListener(ev, () => { try { window.parent.dispatchEvent(new Event(ev)); } catch { /* 单独打开 */ } }, { passive: true });
  if (!crypto.randomUUID) crypto.randomUUID = () => H.uuid();

  async function start() {
    const wait = document.getElementById('hostWait');
    try {
      const d = await H.call('');
      Object.assign(H, { version: d.version, canEdit: d.can_edit, canExport: d.can_export, canImport: d.can_import, userId: d.user_id, texts: d.texts, key: 'camera-topology.u' + d.user_id, empty: !d.nodes });
      for (const [id, p] of Object.entries(d.photos)) { H.photoUrls[id] = p.url; H.photoInfo[id] = { width: p.width, height: p.height, file: id + '.jpg' }; }
      const nodes = d.nodes || [], server = JSON.stringify(nodes), k = H.key;
      const draft = localStorage.getItem(k), dirty = draft !== null && draft !== localStorage.getItem(k + '.confirmed');
      const stale = dirty && Number(localStorage.getItem(k + '.base')) !== d.version && draft !== server;
      if (!H.canEdit || !dirty || draft === server) H.dropDraft();
      localStorage.setItem(k + '.confirmed', server);
      if (!stale) localStorage.setItem(k + '.base', String(d.version));
      localStorage.setItem(k + '.maxDevice', String(d.device_max));
      globalThis.cadTopology = nodes;
      for (const [c, on] of [['read-only', !H.canEdit], ['no-export', !H.canExport], ['no-import', !H.canImport]]) document.body.classList.toggle(c, on);
      if (H.empty) {
        const e = el('div'); e.id = 'hostEmpty'; e.append(el('p'));
        if (H.canImport) { const go = el('button'); go.type = 'button'; go.className = 'primary'; go.onclick = () => document.getElementById('restore').click(); e.append(go); }
        document.getElementById('boardDock').append(e);
      }
      for (const f of ['app.js']) await new Promise((ok, no) => { const s = document.createElement('script'); s.src = f; s.onload = ok; s.onerror = () => no(Error(f)); document.body.append(s); });
      H.label(); wait.remove(); document.body.classList.remove('host-loading');
      if (stale) H.showConflict();
    } catch (e) {
      const again = el('button', H.t('retry')); again.onclick = () => location.reload();
      wait.replaceChildren(el('p', H.t('loadFailed', { x: e.message })), again);
    }
  }
  window.TOPOLOGY = H;
  document.addEventListener('DOMContentLoaded', OFF ? startOffline : start);
  return H;
})();
