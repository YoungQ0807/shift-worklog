'use strict';
/* ===== 画面管理：批量导入、排序、改名、备份、找设备、核对记录 =====
   画面本身在 screen.js（A.flow）。文件只在浏览器里读，确认导入时才发给服务器。 */
(() => {
  const A = APP, { h, t } = A, M = A.manage = {}, SIG = ['run', 'fault', 'value', 'level'], MAX = 30;
  const names = s => ({ name_zh: s.name_zh || '', name_sr: s.name_sr || '', name_en: s.name_en || '' });
  const wide = d => { d.classList.add('wide'); return d; };

  // ---- 认文件 ----
  /** 一段 JSON 文字 → {screens:[…]} 或 {error: 文案键}。拿错文件时说清楚是什么文件、该用哪个 */
  M.parse = text => {
    let d; try { d = JSON.parse(text.replace(/^\uFEFF/, '')); } catch { return { error: 'fBroken' }; }
    if (d?.wincc_parts === 1) return { error: 'pIsPart' }; if (d?.wincc_book) return { error: 'fBook' }; if (d?.wincc_masked || d?.wincc_real) return { error: 'fMasked' };
    if (d && !d.wincc_screen && !d.wincc_screens && (Array.isArray(d.objects) || d.picture)) return { error: 'fRaw' };
    const all = d?.wincc_screens === 1 && Array.isArray(d.screens) ? d.screens : [d];
    if (!all.length || all.some(x => x?.wincc_screen !== 1 || !Array.isArray(x.data?.items) || !Array.isArray(x.data.pipes))) return { error: 'badFile' };
    const parts = x => [...x.data.items, ...x.data.pipes];
    if (all.some(x => parts(x).some(o => SIG.some(k => typeof o?.bind?.[k] === 'string')))) return { error: 'fCodes' }; // 信号还是 V0001 这样的代号
    let own; try { own = A.parts.read([...(Array.isArray(d.parts) ? d.parts : []), ...(d === all[0] ? [] : all.flatMap(x => Array.isArray(x.parts) ? x.parts : []))]); } catch { return { error: 'pBad' }; } own = [...new Map(own.map(p => [p.uid, p])).values()];
    return { parts: own, screens: all.map(x => { const data = A.flow.clean(x.data), tags = {}; for (const [k, g] of Object.entries(x.tags || {})) if (/^\d+$/.test(k) && Array.isArray(g) && g.length === 2 && /^[A-Z]$/.test(g[0]) && typeof g[1] === 'string' && g[1]) tags[k] = g; return { ...names(x), data, tags, html: typeof x.html === 'string' ? x.html : '', dropped: parts(x).length - data.items.length - data.pipes.length }; }) };
  };

  // ---- 批量导入 ----
  M.pick = () => { const f = h('input', { type: 'file', accept: '.json', multiple: true, onchange: () => read([...f.files]).catch(A.fail) }); f.click(); };
  /** 把文件拖到画面上也行 */
  M.drop = el => {
    if (!A.meta.can_import) return;
    const files = e => [...(e.dataTransfer?.types || [])].includes('Files'); let n = 0;
    el.ondragenter = e => { if (files(e)) { e.preventDefault(); n++; el.classList.add('dropping'); } }; el.ondragover = e => { if (files(e)) e.preventDefault(); };
    el.ondragleave = e => { if (files(e) && --n <= 0) { n = 0; el.classList.remove('dropping'); } };
    el.ondrop = e => { n = 0; el.classList.remove('dropping'); if (!files(e)) return; e.preventDefault(); if (A.isDirty) { A.toast(t('dropEdit'), 6000); return; } read([...e.dataTransfer.files]).catch(A.fail); };
  };
  async function read(files) {
    if (!files.length) return; const rows = [];
    for (const f of files.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }))) {
      if (!/\.json$/i.test(f.name)) { rows.push({ file: f.name, error: /\.csv$/i.test(f.name) ? 'fCsv' : /\.pdl$/i.test(f.name) ? 'bgPdl' : /\.(html?|svg|png|jpe?g|webp|bmp|gif)$/i.test(f.name) ? 'fPicture' : 'badFile' }); continue; }
      const got = M.parse(await f.text()); if (got.error) { rows.push({ file: f.name, error: got.error }); continue; }
      for (const s of got.screens) { s.parts = got.parts.filter(p => s.data.items.some(i => i.type === 'part_' + p.uid)); const own = f.name.replace(/(\.wincc)?\.json$/i, ''); if (!s.name_zh && !s.name_sr && !s.name_en) s.name_zh = s.name_sr = s.name_en = own.slice(0, 80); rows.push({ file: f.name, s }); }
    }
    await A.flow.load();
    // 库里有同名的，先当成「换掉它」；同一次选了两张同名的，后面的当新的
    const taken = new Set(), same = s => A.flow.all().find(x => !taken.has(x.id) && ['zh', 'sr', 'en'].some(c => s['name_' + c] && s['name_' + c] === x['name_' + c]));
    for (const r of rows) if (r.s) { const x = same(r.s); if (x) taken.add(x.id); r.to = x ? x.id : 'new'; }
    wizard(rows);
  }
  const body = (r, dry) => { const x = A.flow.all().find(s => s.id === r.to); return { ...names(r.s), data: x?.data.hidden && r.s.data.panel ? { ...r.s.data, hidden: true } /* 隐藏的面板重新导入，还是隐藏 */ : r.s.data, html: dry ? null : r.s.html || null, tags: r.s.tags, target_id: x?.id ?? null, base_version: x?.version ?? null }; };
  const send = (rows, dry) => A.call('/screens/import', { method: 'POST', slow: true, body: { dry_run: dry, items: rows.map(r => body(r, dry)) } }).then(x => x.results);

  function wizard(rows) {
    const good = rows.filter(r => r.s), table = h('tbody'), foot = h('p', { class: 'muted imSum' }); let d = null;
    const use = () => good.filter(r => r.to !== 'skip' && !r.done);
    const sum = () => { const u = use(), over = u.filter(r => r.to !== 'new').length; foot.textContent = t('imSum', { x: u.length - over, y: over }); const b = d?.querySelector('.foot .primary'); if (b) b.disabled = !u.length || u.some(r => !r.info); };
    const state = r => {
      if (r.error) return h('span', { class: 'err' }, t(r.error)); if (!r.info) return t('imChecking'); const n = r.info.waiting.length;
      return h('span', {}, h('span', { class: 'pill ' + (n ? 'warn' : 'good') }, t('imBound', { x: r.info.bound })), n > 0 && ' ' + t('imWait', { x: n }), r.info.lost > 0 && ' ' + t('imLost', { x: r.info.lost }), r.s.dropped > 0 && h('span', { class: 'err' }, ' ' + t('imDropped', { x: r.s.dropped })));
    };
    const target = r => { const taken = new Set(good.filter(x => x !== r && !x.done).map(x => x.to)); return h('select', { 'aria-label': t('imTo'), onchange: e => { r.to = /^\d+$/.test(e.target.value) ? +e.target.value : e.target.value; draw(); } }, [['new', t('imNew')], ...A.flow.all().filter(s => !taken.has(s.id)).map(s => [s.id, t('imOver', { x: A.name(s) })]), ['skip', t('imSkip')]].map(([k, l]) => h('option', { value: k, selected: k === r.to }, l))); };
    function draw() {
      table.replaceChildren(...rows.map(r => h('tr', { class: r.to === 'skip' || r.done ? 'off' : '' }, h('td', {}, r.s ? h('input', { value: A.name(r.s), maxLength: 80, 'aria-label': t('name'), onchange: e => { const v = e.target.value.trim(), old = A.name(r.s); if (!v) { e.target.value = old; return; } for (const c of ['zh', 'sr', 'en']) if (c === A.code()) r.s['name_' + c] = v; else if (r.s['name_' + c] === old) r.s['name_' + c] = ''; /* 留空，服务器会翻译 */ } }) : null, h('small', { class: 'muted' }, r.file)), h('td', { class: 'num' }, r.s ? r.s.data.items.length : '—'), h('td', {}, state(r)), h('td', {}, !r.s ? '—' : r.done ? t('imIn') : target(r))))); sum();
    }
    const box = h('div', {}, h('p', { class: 'muted' }, t('imIntro')), h('div', { class: 'scroll imTable' }, h('table', {}, h('thead', {}, h('tr', {}, ['name', 'imDevs', 'imSig', 'imTo'].map((k, i) => h('th', { class: i === 1 ? 'num' : '' }, t(k))))), table)), foot);
    d = wide(A.dialog(t('importData'), box, [[t('cancel'), '', null], [t('imGo'), 'primary', go]])); draw();
    if (good.length) check(); else d.querySelector('.foot .primary').disabled = true;
    async function check() { try { for (let i = 0; i < good.length; i += MAX) { const a = good.slice(i, i + MAX), res = await send(a.map(r => ({ ...r, to: 'new' })), true); a.forEach((r, k) => { r.info = res[k]; }); } } catch (e) { foot.textContent = t('failed', { x: e.message }); return; } if (d.isConnected) draw(); }
    const before = new Set(A.flow.all().map(s => s.id)), finished = []; let unsure = false; // unsure：上次没收到服务器的回答，不知道存没存进去
    const finish = (r, info) => { if (info) r.info = info; r.done = true; finished.push(r); };
    /** 没收到回答的那批，先看库里是不是已经有了，免得再点一次建出两份 */
    async function settle(rows) {
      await A.flow.load(); const mine = new Set(finished.map(r => r.info.id)), extra = A.flow.all().filter(s => !before.has(s.id) && !mine.has(s.id));
      for (const r of rows) if (r.to === 'new') { const n = names(r.s), k = extra.findIndex(s => ['zh', 'sr', 'en'].every(c => s['name_' + c] === n['name_' + c]) && s.data.items.length === r.s.data.items.length); if (k >= 0) finish(r, { ...r.info, id: extra.splice(k, 1)[0].id }); }
      unsure = false;
    }
    async function go() {
      if (unsure) await settle(use());
      const u = use(), to = u.map(r => r.to), over = u.filter(r => r.to !== 'new').map(r => A.flow.all().find(s => s.id === r.to));
      if (over.length) { if (!await A.ask(t('imAsk', { x: over.map(s => '· ' + A.name(s)).join('\n') }), t('imReplace'), true)) return false; await M.backup(over); if (!d.open || u.some((r, i) => r.to !== to[i])) return false; } // 先把要换掉的存一份到本机；等的时候取消了、改了要换哪张，就不导
      const own = [...new Map(u.flatMap(r => r.s.parts || []).map(p => [p.uid, p])).values()]; if (own.length) await A.parts.send(own, false); // 先放部件，库里已有的不动
      // 服务器一次收 30 张，每批一起成功或一起不改；中途失败时，已经导入的不会再导一次
      try { for (let i = 0; i < u.length; i += MAX) { const a = u.slice(i, i + MAX), res = await send(a, false); a.forEach((r, k) => finish(r, res[k])); } }
      catch (e) {
        unsure = !e.status; await (unsure ? settle(use()) : A.flow.load()).catch(() => {});
        if (use().length) { for (const r of use()) if (typeof r.to === 'number' && !A.flow.all().some(s => s.id === r.to)) r.to = 'new'; draw(); throw finished.length ? Error(t('imPart', { x: finished.length, y: e.message })) : e; }
      }
      done(finished);
    }
  }
  function done(rows) {
    const wait = [...new Map(rows.flatMap(r => r.info.waiting.map(w => [w.join(':'), [w, A.name(r.s)]]))).values()], first = rows[0].info.id, lost = rows.filter(r => r.info.lost || r.s.dropped);
    const csv = () => A.transfer('wincc_points').then(() => A.download(`WinCC_${t('imWaitFile')}_${A.stamp()}.csv`, toCsv([[t('source', { x: '' }).trim(), t('tag'), t('flow')], ...wait.map(([w, n]) => [...w, n])]), 'text/csv')).catch(A.fail);
    const d = A.dialog(t('imDone', { x: rows.length }), h('div', {}, wait.length ? [h('p', {}, t('imWaitWhy', { x: wait.length })), h('ul', { class: 'waitList' }, wait.slice(0, 200).map(([w]) => h('li', {}, w.join(':')))), A.meta.can_export && h('button', { onclick: csv }, t('imWaitCsv'))] : !lost.length && h('p', {}, t('imAllOk')), lost.map(r => h('p', { class: 'err' }, A.name(r.s) + '：' + [r.info.lost && t('imLost', { x: r.info.lost }), r.s.dropped && t('imLostShape', { x: r.s.dropped })].filter(Boolean).join('；'))), h('p', { class: 'muted' }, t('imNext'))), [[t('imLook'), 'primary', null]]);
    d.addEventListener('close', () => A.go('flow', { screen: first })); d.querySelector('.foot button').focus();
  }

  // ---- 备份 ----
  /** 删除、覆盖以前自动留底，编辑的人都能存；「备份全部画面」是导出，要导出权限 */
  const backup = M.backup = async (list, kind = 'wincc_backup') => { await A.transfer(kind); await A.flow.known(list); const out = []; for (const s of list) out.push(A.flow.toFile({ ...s, html: await A.flow.backOf(s) })); const own = [...new Map(out.flatMap(s => s.parts || []).map(p => [p.uid, p])).values()]; for (const s of out) delete s.parts; await A.download(`WinCC_${t('bkFile')}_${A.stamp()}.json`, JSON.stringify({ wincc_screens: 1, screens: out, ...(own.length ? { parts: own } : {}) }), 'application/json'); };
  /** 表格软件会把 = + - @ 开头的格子当公式，前面加一个单引号 */
  const toCsv = rows => '\uFEFF' + rows.map(r => r.map(x => { let v = String(x ?? ''); if (/^[=+\-@\t\r]/.test(v)) v = "'" + v; return /[",;\n\r]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v; }).join(',')).join('\r\n');

  // ---- 管理画面 ----
  M.open = async () => {
    await A.flow.load(); let checks = await A.flow.loadChecks(), busy = false; const bodyEl = h('tbody');
    const d = wide(A.dialog(t('manage'), h('div', {}, h('div', { class: 'row gap' }, A.meta.can_import && h('button', { class: 'primary', onclick: () => { d.close(); M.pick(); } }, t('importData')), h('button', { onclick: () => { d.close(); A.flow.blank(); } }, t('newScreen')), A.meta.can_import && h('button', { title: t('bgHint'), onclick: () => { d.close(); A.flow.importBack().catch(A.fail); } }, t('bgImport')), h('button', { onclick: () => { d.close(); A.parts.open(() => { if (A.tab === 'flow') A.go('flow'); }).catch(A.fail); } }, t('parts')), h('button', { onclick: run(A.texts.open) }, t('texts')), A.meta.can_export && h('button', { title: t('bkTip'), onclick: run(() => backup(A.flow.all(), 'wincc_screens')) }, t('bkAll')), A.meta.can_export && h('button', { onclick: run(A.flow.saveHtml) }, t('saveHtml')), A.meta.can_export && h('button', { onclick: run(M.checksCsv) }, t('ckCsv'))),
      h('div', { class: 'scroll imTable' }, h('table', {}, h('thead', {}, h('tr', {}, h('th', {}, t('order')), h('th', {}, t('name')), h('th', { class: 'num' }, t('imDevs')), h('th', {}, t('waiting')), h('th', {}, t('ck')), h('th', {}))), bodyEl))), [[t('close'), '', null]]));
    d.addEventListener('close', () => { if (A.tab === 'flow') A.go('flow', { keep: true }); });
    function run(fn) { return () => Promise.resolve(fn()).catch(A.fail); }
    async function act(fn) { if (busy) return; busy = true; try { await fn(); } catch (e) { A.fail(e); } finally { busy = false; } try { await A.flow.load(); checks = await A.flow.loadChecks(); } catch (e) { A.fail(e); } if (d.isConnected) draw(); }
    const move = (i, k) => act(async () => { const ids = A.flow.all().map(s => s.id); [ids[i], ids[i + k]] = [ids[i + k], ids[i]]; await A.call('/screens/order', { method: 'PUT', body: { ids } }); });
    const rename = s => { const n = names(s), f = h('div', { class: 'form' }, [['zh', 'nZh'], ['sr', 'nSr'], ['en', 'nEn']].map(([c, k]) => [h('label', { htmlFor: 'r' + c }, t(k)), h('input', { id: 'r' + c, maxLength: 80, value: n['name_' + c], oninput: e => { n['name_' + c] = e.target.value.trim(); } })]).flat()); A.dialog(t('rename'), f, [[t('cancel'), '', null], [t('save'), 'primary kb-save', async () => { if (!n.name_zh && !n.name_sr && !n.name_en) { A.toast(t('needName')); return false; } await A.call('/screens/' + s.id, { method: 'PUT', slow: true, body: { base_version: s.version, ...n, data: s.data } }); act(() => {}); }]]); };
    const drop = async s => { if (await A.ask(t('delScreen', { x: A.name(s) }), t('del'), true)) act(async () => { await backup([s]); await A.call('/screens/' + s.id, { method: 'DELETE' }); }); };
    function draw() {
      const all = A.flow.all();
      bodyEl.replaceChildren(...all.map((s, i) => {
        const parts = A.flow.parts(s), todo = s.data.panel ? [] : parts.filter(A.flow.toCheck), wait = parts.reduce((n, x) => n + Object.keys(x.wait || {}).length, 0), got = todo.map(x => checks.get(s.id + '/' + x.id)).filter(c => c && !c.stale), bad = got.filter(c => c.result === 'bad').length;
        return h('tr', { 'data-k': s.id }, h('td', { class: 'moves' }, h('button', { disabled: !i, 'aria-label': t('up'), title: t('up'), onclick: () => move(i, -1) }, '↑'), h('button', { disabled: i === all.length - 1, 'aria-label': t('down'), title: t('down'), onclick: () => move(i, 1) }, '↓')), h('td', {}, h('button', { class: 'link', onclick: () => { A.go('flow', { screen: s.id, keep: true }); d.close(); } }, A.name(s)), s.data.panel && h('small', { class: 'muted' }, t('panels') + (s.data.hidden ? ' · ' + t('pnHiddenTag') : ''))), h('td', { class: 'num' }, s.data.items.length), h('td', {}, wait ? h('span', { class: 'pill warn' }, wait) : '—'), h('td', {}, todo.length ? `${got.length} / ${todo.length}` : '—', bad > 0 && ' ', bad > 0 && h('span', { class: 'pill bad' }, t('ckBad', { x: bad }))),
          h('td', { class: 'moves' }, s.data.panel && h('button', { title: t('pnHideTip'), onclick: () => act(() => A.flow.setHidden(s, !s.data.hidden)) }, t(s.data.hidden ? 'pnShow' : 'pnHide')), h('button', { onclick: () => rename(s) }, t('rename')), A.meta.can_export && h('button', { onclick: run(async () => { await A.transfer('wincc_screens'); await A.flow.known([s]); await A.download(A.flow.fileName(s), JSON.stringify(A.flow.toFile({ ...s, html: await A.flow.backOf(s) })), 'application/json'); }) }, t('export1')), h('button', { class: 'danger', onclick: () => drop(s) }, t('del'))));
      }));
      if (!all.length) bodyEl.append(h('tr', {}, h('td', { colSpan: 6, class: 'muted' }, t('noScreens'))));
    }
    A.kb.rove(bodyEl, 'button:not(:disabled)'); draw();
  };

  // ---- 核对记录 ----
  M.checksCsv = async () => {
    await A.transfer('wincc_checks');
    const got = await A.flow.loadChecks(), rows = [[t('flow'), t('device'), t('signals'), t('ckResult'), t('ckNote'), t('ckWho'), t('ckWhen')]];
    for (const s of A.flow.all()) for (const it of A.flow.parts(s)) { const g = [...A.flow.sigs(it), ...A.flow.meters(it)]; const c = got.get(s.id + '/' + it.id); if (!g.length || !(c || (!s.data.panel && A.flow.toCheck(it)))) continue; rows.push([A.name(s), A.flow.title(s, it), g.map(([k, id, bit, w]) => `${t(k)}: ${w ? w.join(':') + ' (' + t('waiting') + ')' : A.byId.get(id).source + ':' + A.byId.get(id).item_id}${bit != null ? ' #' + bit : ''}`).join('\n'), t(!c ? 'ckNone' : c.stale ? 'ckOld' : c.result === 'ok' ? 'ckOk' : 'ckNo'), c?.note, c?.by, c && A.time(c.at)]); }
    await A.download(`WinCC_${t('ck')}_${A.stamp()}.csv`, toCsv(rows), 'text/csv');
  };

  // ---- 找设备 ----
  const fold = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd');
  M.find = () => {
    const all = A.flow.all().flatMap(s => A.flow.parts(s).filter(it => A.flow.label(it) || A.flow.sigs(it).length).map(it => ({ s, it, name: A.flow.label(it), key: fold([it.label_zh, it.label_sr, it.label_en, ...A.texts.words(it, 'label_'), A.flow.kindOf(it), ...A.flow.sigs(it).flatMap(([, id, , w]) => w || [A.byId.get(id).item_id, A.name(A.byId.get(id))])].filter(Boolean).join(' ')) })));
    const out = h('ul', { class: 'found-list' }), more = h('p', { class: 'muted imSum' }), box = h('input', { type: 'search', placeholder: t('findHint'), 'aria-label': t('find'), oninput: draw, onkeydown: e => { if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229) out.querySelector('button')?.click(); else if (e.key === 'ArrowDown') { e.preventDefault(); out.querySelector('button')?.focus(); } } });
    const only = h('select', { 'aria-label': t('state'), onchange: draw }, [['', 'all'], ['fault', 's_fault'], ['na', 's_na'], ['run', 's_run'], ['stop', 's_stop'], ['wait', 'waiting']].map(([k, l]) => h('option', { value: k }, t(l))));
    const d = A.dialog(t('find'), h('div', {}, h('div', { class: 'row findBar' }, box, only), out, more), [[t('close'), '', null]]);
    out.onkeydown = e => { const k = { ArrowDown: 'nextElementSibling', ArrowUp: 'previousElementSibling' }[e.key]; if (!k) return; e.preventDefault(); const n = document.activeElement.closest('li')?.[k]; (n ? n.querySelector('button') : k[0] === 'p' ? box : null)?.focus(); };
    function draw() {
      const words = fold(box.value).split(/\s+/).filter(Boolean), f = only.value, hit = all.filter(x => words.every(w => x.key.includes(w)) && (!f || (f === 'wait' ? x.it.wait : A.flow.shown(x.it) === f)));
      const q = words.join(' '), rank = x => { const n = fold(x.name); return !q || n === q ? 0 : n.startsWith(q) ? 1 : n.includes(q) ? 2 : 3; }; hit.sort((a, b) => rank(a) - rank(b));
      out.replaceChildren(...hit.slice(0, 100).map(x => { const st = A.flow.shown(x.it); return h('li', {}, h('button', { onclick: () => { d.close(); A.go('flow', { screen: x.s.id, item: x.it.id, keep: true }); } }, h('i', { class: 'st ' + st }), h('b', {}, x.name || A.flow.title(x.s, x.it)), h('span', { class: 'muted' }, A.name(x.s) + (A.flow.sigs(x.it).length ? ` · ${A.flow.word(x.it)}` : '')))); }));
      more.textContent = hit.length ? t('findN', { x: hit.length }) : t('findNone');
    }
    draw(); box.focus();
  };
})();
