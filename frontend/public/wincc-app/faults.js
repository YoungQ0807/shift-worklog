'use strict';
/* ===== WinCC 自己的故障消息：顶栏下面一行（全屏也在）、弹出列表、「报警记录」里的当前和历史 =====
   摘要跟着 /live 每 2 秒来，列表只在打开时取。消息文字照 WinCC 原文显示，不翻译。 */
(() => {
  const A = APP, { h, t } = A, F = A.faults = {};
  const srcName = c => A.meta.sources.find(s => s.code === c)?.name || t('source', { x: c });
  const sum = () => A.live.faults || { total: 0, latest: null, sources: [] };
  /** 哪些来源的报警现在收不到：这时列表可能不是最新 */
  const stale = (codes = []) => {
    if (A.lost) return F.used() ? [t('lost')] : []; const { sources, latest } = sum(), gone = new Set([latest?.source, ...codes].filter(c => c && !sources.some(s => s.code === c))); // 有报警、却没收到过状态
    return [...sources.filter(s => s.state !== 'running' || s.error).map(s => `${srcName(s.code)}: ${t('fs_' + s.state)}${s.error ? ` (${s.error})` : ''}`), ...[...gone].map(c => `${srcName(c)}: ${t('fs_never')}`)];
  };
  F.used = () => sum().sources.length > 0 || sum().total > 0;
  /** 权限被收回：文字、提示、开着的列表都清掉 */
  F.clear = () => { document.documentElement.classList.remove('hasFaults'); bar.title = ''; bar.removeAttribute('aria-label'); for (const e of [num, when, text, warn]) e.textContent = ''; F.onLive = null; Q.q = ''; };
  const denied = e => { if (e.status === 403) A.deny(); return A.denied; };

  // ---- 顶栏下面一行；手机上只剩铃铛和数量 ----
  const bar = document.getElementById('faults'), num = h('b', { class: 'fNum' }), when = h('span', { class: 'fTime' }), text = h('span', { class: 'fText' }), warn = h('span', { class: 'fWarn' });
  bar.append(h('span', { class: 'fBell', ariaHidden: 'true' }), h('span', { class: 'fName' }), num, when, text, warn); bar.onclick = () => popup();
  F.live = () => {
    const s = sum(), x = s.latest, old = stale(); document.documentElement.classList.toggle('hasFaults', F.used()); if (!F.used()) { F.onLive?.(); return; }
    bar.classList.toggle('hot', s.total > 0); bar.classList.toggle('old', old.length > 0);
    const set = (e, v) => { if (e.textContent !== v) e.textContent = v; };
    set(bar.children[1], t('faults')); set(num, s.total > 999 ? '999+' : String(s.total)); set(when, x ? A.time(x.since || x.at) : '');
    set(text, x ? [srcName(x.source), x.text || x.src].join(' · ') : old.length ? '' : t('noFaults')); set(warn, old.length ? t('fOld') : '');
    const tip = [`${t('faults')}: ${s.total}`, x && `${A.time(x.since || x.at)} ${x.text || x.src}`, ...old].filter(Boolean).join('\n'); if (bar.title !== tip) { bar.title = tip; bar.setAttribute('aria-label', tip); }
    F.onLive?.();
  };

  const table = (cols, rows) => h('div', { class: 'scroll', tabIndex: 0, role: 'region', 'aria-label': t('faults') } /* 焦点停在这里，方向键和翻页键滚动 */, h('table', { class: 'fTable' }, h('thead', {}, h('tr', {}, cols.map(x => h('th', {}, x)))), rows));
  const cell = x => h('td', { class: 'fMsg' }, x.text || '—');
  const place = x => [h('td', { class: 'nw' }, [x.cls, x.typ].filter(Boolean).join(' · ')), h('td', { class: 'tagcode' }, [x.src, x.cond].filter(Boolean).join(' · ')), h('td', {}, x.area), h('td', {}, srcName(x.source))];

  /** 当前没恢复的，跟着摘要更新。返回 [元素, 停止] */
  function current() {
    const note = h('p', { class: 'fNote' }), body = h('tbody'), box = h('div', { class: 'fNow' }, note, table([t('fSince'), t('fMsg'), t('fAck'), t('fClass'), t('fSrc'), t('fArea'), t('sources')], body));
    let busy = false, off = false, last = null, at = 0, total = 0, shown = 0, err = '', from = [];
    const head = () => { const old = stale(from); note.classList.toggle('bad', old.length > 0 || !!err); note.textContent = [err || (shown < total ? t('fSome', { a: shown, b: total }) : t('fTotal', { x: total })), old.length && t('fOld') + ' — ' + old.join('; ')].filter(Boolean).join(' · '); };
    async function load() {
      if (busy || off) return; const s = sum(), sign = JSON.stringify([s.total, s.latest]); if (sign === last && Date.now() - at < 10000) { head(); return; } // 摘要没变也每 10 秒取一次：旧报警被确认不改变摘要
      busy = true;
      try {
        const r = await A.call('/faults'); if (off) return; last = sign; at = Date.now(); err = ''; total = r.total; shown = r.items.length; from = r.items.map(x => x.source);
        const key = JSON.stringify(r.items); if (body.key !== key || body.lang !== A.lang) { body.key = key; body.lang = A.lang; body.replaceChildren(...(shown ? r.items.map(x => h('tr', {}, h('td', { class: 'nw' }, A.time(x.since || x.at)), cell(x), h('td', {}, h('span', { class: 'pill ' + (x.acked ? '' : 'bad') }, t(x.acked ? 'fAcked' : 'fNotAcked'))), place(x))) : [h('tr', {}, h('td', { colSpan: 7, class: 'empty' }, t('noFaults')))])); }
      } catch (e) { if (off || denied(e)) return; err = t('failed', { x: e.message }); } finally { busy = false; } head();
    }
    F.onLive = load; load(); return [box, () => { off = true; if (F.onLive === load) F.onLive = null; }];
  }

  /** 点顶栏那一行：弹出来看，不离开画面，也不退出全屏 */
  function popup() {
    if (document.querySelector('dialog.fBox')) return; const before = F.onLive, [box, stop] = current();
    const d = A.dialog(t('faults'), box, [[t('fOpen'), '', () => { A.go('events', 'hist'); }], [t('close'), 'primary', null]]); d.classList.add('fBox'); d.addEventListener('close', () => { stop(); if (A.tab === 'events' && before && !F.onLive) F.onLive = before; });
    d.querySelector('.scroll').focus();
  }

  // ---- 报警记录里的两页 ----
  F.now = v => { const [box, stop] = current(); v.append(box); return stop; };

  const Q = { q: '', source: '', kind: '', from: '', to: '' }; // 换页回来还在
  const KIND = { in: 'bad', out: 'good', ack: '', event: 'warn' };
  F.history = (v, here) => {
    const body = h('tbody'), note = h('p', { class: 'fNote' }), more = h('button', { disabled: true, onclick: () => load(true) }, t('fMore'));
    let next = null, turn = 0, timer;
    const pick = (k, opts, label) => h('select', { 'aria-label': label, onchange: e => { Q[k] = e.target.value; load(); } }, opts.map(([x, l]) => h('option', { value: x, selected: x === Q[k] }, l)));
    const day = (k, label) => h('label', { class: 'check' }, label, h('input', { type: 'date', value: Q[k], 'aria-label': label, onchange: e => { Q[k] = e.target.value; load(); } }));
    /** 本地日期的零点；加一天用日历算，夏令时那两天也对 */
    const ms = (s, add = 0) => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d + add).getTime(); };
    async function load(add = false) {
      clearTimeout(timer); const mine = ++turn, p = new URLSearchParams({ limit: 100 }); for (const k of ['q', 'source', 'kind']) if (Q[k].trim()) p.set(k, Q[k].trim());
      if (Q.from) p.set('start', ms(Q.from)); if (Q.to) p.set('end', ms(Q.to, 1)); if (add && next != null) p.set('before', next); more.disabled = true; note.classList.remove('bad');
      if (Q.from && Q.to && Q.from > Q.to) { next = null; body.replaceChildren(); note.classList.add('bad'); note.textContent = t('fRange'); return; }
      try {
        const r = await A.call('/faults/history?' + p, { signal: AbortSignal.timeout(30000) }); if (mine !== turn || !here()) return; next = r.next;
        const rows = r.items.map(x => h('tr', {}, h('td', { class: 'nw' }, A.time(x.at)), cell(x), h('td', {}, h('span', { class: 'pill ' + KIND[x.kind] }, t('fk_' + x.kind))), place(x)));
        if (add) body.append(...rows); else body.replaceChildren(...(rows.length ? rows : [h('tr', {}, h('td', { colSpan: 7, class: 'empty' }, t('noFaultLog')))]));
        note.textContent = ''; more.disabled = next == null;
      } catch (e) { if (mine !== turn || !here() || denied(e)) return; note.classList.add('bad'); note.textContent = t('failed', { x: e.message }); more.disabled = !add; if (!add) { next = null; body.replaceChildren(); } /* 不留上一个条件的结果 */ }
    }
    v.append(h('div', { class: 'row gap' }, h('input', { type: 'search', value: Q.q, maxLength: 100, placeholder: t('fSearch'), 'aria-label': t('fSearch'), oninput: e => { Q.q = e.target.value; turn++; next = null; more.disabled = true; /* 旧游标不能配新条件 */ clearTimeout(timer); timer = setTimeout(load, 400); } }),
      pick('source', [['', t('allSrc')], ...A.meta.sources.map(s => [s.code, srcName(s.code)])], t('sources')), pick('kind', [['', t('all')], ...Object.keys(KIND).map(k => [k, t('fk_' + k)])], t('event')), day('from', t('from')), day('to', t('to'))),
      note, table([t('time'), t('fMsg'), t('event'), t('fClass'), t('fSrc'), t('fArea'), t('sources')], body), h('div', { class: 'row', style: 'margin-top:10px' }, more));
    load(); return () => { turn++; clearTimeout(timer); };
  };
})();
