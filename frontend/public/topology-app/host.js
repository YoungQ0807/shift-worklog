'use strict';
/* ===== connection to the work-record system =====
   HOST is null when the page is a stand-alone HTML file. Inside the system (index.html has <meta name="topo-host">) it reads and
   writes the register through /api/topology with the login token of the surrounding page (same origin, frontend/src/views/Topology.vue). */
const HOST = document.querySelector('meta[name="topo-host"]') ? (() => {
  const q = new URLSearchParams(location.search);
  const call = async (path, opt = {}) => {
    const headers = { Authorization: 'Bearer ' + (localStorage.getItem('token') || '') };
    if (opt.body) headers['Content-Type'] = 'application/json';
    const r = await fetch('/api/topology' + path, { ...opt, headers, cache: 'no-store' });
    if (r.ok) return r.status === 204 ? null : r.json();
    if (r.status === 401 && window.parent !== window) window.parent.postMessage({ type: 'topology-auth' }, location.origin);
    let detail = ''; try { detail = (await r.json()).detail; } catch (_) {}
    throw Object.assign(new Error(typeof detail === 'string' && detail ? detail : 'HTTP ' + r.status), { status: r.status });
  };
  const H = {
    lang: ['zh', 'en', 'sr'].includes(q.get('lang')) ? q.get('lang') : 'zh', version: 0, canEdit: false, canExport: false, canImport: false, userId: 0, savedAt: null, ready: false,
    pending: q.get('device') || '',
    async load() {
      const d = await call('');
      Object.assign(H, { version: d.version, canEdit: d.can_edit, canExport: d.can_export, canImport: d.can_import, userId: d.user_id, savedAt: d.saved_at });
      if (d.data) return d.data;
      return (await fetch('empty.json', { cache: 'no-cache' })).json();
    },
    // asks the server before a file is made or read in: it checks the permission and writes the operation log
    transfer: kind => call('/../transfers', { method: 'POST', body: JSON.stringify({ kind }) }),
    async template() { const d = await call('/template'); return d.template || null; },
    async save(data, template, summary) {
      const d = await call('', { method: 'PUT', body: JSON.stringify({ base_version: H.version, data, template, summary }) });
      H.version = d.version; H.savedAt = d.saved_at;
    },
    cableNumbers: ({ saveHistory, ...data }, naming) => call('/cable-numbers/preview', { method: 'POST', body: JSON.stringify({ data, naming }) }),
    versions: () => call('/versions'),
    version_: async v => (await call('/versions/' + encodeURIComponent(v))).data,
    time: s => s ? new Date(s).toLocaleString(L3('zh-CN', 'en-GB', 'sr-Latn'), { dateStyle: 'short', timeStyle: 'short' }) : '',
    savedText: () => H.time(H.savedAt),
    // used by Topology.vue
    setLang(l) { if (l === H.lang) return; H.lang = l; if (H.ready) { finishEdit(true); if (syncViewLanguage()) { refreshCurrentRegisterView('', true); renderTabs(); updateSaveUI(); } } },
    dirty: () => !!S.dirty,
    keepDraft() { if (S.dirty) writeDraft(); },
    open(name) { H.pending = name; if (H.ready) H.openPending(); },
    openPending() { const d = H.pending && dev(H.pending); H.pending = ''; if (d) { showArea(d['区域'], null, d['设备名']); openDevice(d['设备名']); } },
  };
  // the surrounding page logs shared phones out after 30 minutes without activity: activity in here counts too
  for (const ev of ['pointerdown', 'keydown']) window.addEventListener(ev, () => { try { window.parent.dispatchEvent(new Event(ev)); } catch (_) {} }, { passive: true });
  window.TOPOLOGY = H;
  return H;
})() : null;
