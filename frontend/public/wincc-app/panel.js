'use strict';
/* ===== 数据面板：一张只有读数的画面，排成表格，不画图 =====
   数据还是画面的 {w, h, items, pipes}，多一个 data.panel = 代号（小写字母、数字、横线）。信号、译文、导入导出都和流程图共用。
   items 里：frame = 分组（tab:true = 标签页），text = 文字，value = 读数，lamp = 一位信号。
   g = 所在的分组 / 标签页的 id；row、col = 在表格里的位置（第 0 行、第 0 列是表头）；unit、dec = 单位、小数位（没写就用点表的）。
   流程图上的 type:'button' 用 open = 代号打开它；单独嵌入：index.html?panel=代号&lang=sr */
(() => {
  const A = APP, { h, t } = A, P = A.panel = {}, label = o => A.texts.pick(o, 'label_'), live = new Set();
  P.KEY = /^[a-z0-9][a-z0-9-]{0,39}$/;
  P.all = () => A.flow.all().filter(s => s.data.panel);
  /** 按代号找。两张面板代号一样时不猜，当作找不到（dup 说明原因） */
  P.of = key => { const a = P.all().filter(s => s.data.panel === key); return a.length === 1 ? a[0] : undefined; };
  const why = key => t(P.all().some(s => s.data.panel === key) ? 'pnDup' : 'pnGone');
  /** 面板里有没有报警、故障（流程图上的按钮挂一个叹号） */
  P.bad = key => (P.of(key)?.data.items || []).some(i => { if (i.type !== 'value' && i.type !== 'lamp') return false; const st = A.flow.stateOf(i); return st.state === 'fault' || st.alarm; });

  /** 一个读数格。返回 [元素, 刷新函数] */
  function cell(it) {
    const tip = na => it.wait ? t('waiting') + '\n' + Object.values(it.wait).map(w => w.join(':')).join('\n') : na ? t('s_na') : '';
    if (it.type === 'lamp') {
      const i = h('i', { class: 'pnLamp' }), n = h('span'), e = h('span', { class: 'pnBit' }, i, n);
      return [e, () => { let s = A.flow.stateOf(it).state; if (s === 'free' && it.bind.fault != null) s = 'stop'; /* 只绑了故障：没有故障 = 0 */ const na = s === 'na' || s === 'free'; i.className = 'pnLamp ' + (na ? 'na' : s); n.textContent = na ? '—' : s === 'fault' ? '!' : s === 'run' ? '1' : '0'; e.title = tip(na); }];
    }
    const e = h('span', { class: 'pnNum' });
    return [e, () => { const st = A.flow.stateOf(it); e.textContent = st.text || '—'; e.className = 'pnNum' + (st.alarm ? ' alarm' : st.out ? ' out' : '') + (st.noValue || !st.text ? ' na' : ''); e.title = tip(st.noValue); }];
  }

  /** 表格里的读数没有自己的名称：用这一行、这一列的表头 */
  const nearName = (items, it) => [items.find(i => i.type === 'text' && i.g === it.g && i.row === it.row && i.col === 0), items.find(i => i.type === 'text' && i.g === it.g && i.row === 0 && i.col === it.col)].filter(Boolean).map(label).filter(Boolean).join(' · ') || t('pnNoName');
  /** 把面板画进 box，之后随实时数据自己刷新。find() 返回要画的画面（重新取过画面后还能找到新的）；focus = 要定位的那一项；onDraw = 重画时一起换标题 */
  P.mount = (box, find, focus, onDraw) => {
    each(() => {}); const m = { box, tab: null, fresh: [], draw }; live.add(m); draw(focus);
    // 双击读数（键盘：回车）弹出曲线
    const go = id => { const it = find()?.data?.items.find(i => i.id === id); if (it) A.twin.open(it, label(it) || nearName(find().data.items, it)); };
    if (!A.offline) A.kb.rove(box, '[data-go]');
    if (!A.offline && !box.twice) { box.twice = true; A.twice(box, e => e.target.closest('[data-go]')?.dataset.id, id => m.go(id)); box.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.repeat && e.target.dataset?.go) { e.preventDefault(); e.stopPropagation(); m.go(e.target.dataset.id); } }); } m.go = go; return m;
    function draw(focus) {
      const s = find(); m.fresh = []; onDraw?.(s); if (!s?.data?.panel) { box.replaceChildren(h('div', { class: 'empty' }, s?.why || t('pnGone'))); return; }
      const items = s.data.items, ids = new Set(items.filter(i => i.type === 'frame').map(i => i.id)), kids = id => items.filter(i => id == null ? !ids.has(i.g) : i.g === id), tabs = kids(null).filter(i => i.type === 'frame' && i.tab);
      const up = i => { for (let n = 0; i && n < 5; n++) { if (i.tab) return i.id; i = items.find(x => x.id === i.g); } return null; };
      const want = focus && up(items.find(i => i.id === focus)); if (want) m.tab = want; if (!tabs.some(x => x.id === m.tab)) m.tab = tabs[0]?.id ?? null;
      const pick = (id, move) => { m.tab = id; draw(); if (move) box.querySelector('[role=tab][aria-selected=true]')?.focus(); };
      const bar = tabs.length > 0 && h('div', { class: 'pnTabs', role: 'tablist', onkeydown: e => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!d) return; e.preventDefault(); pick(tabs[(tabs.findIndex(x => x.id === m.tab) + d + tabs.length) % tabs.length].id, true); } }, tabs.map(x => h('button', { role: 'tab', type: 'button', 'aria-selected': String(x.id === m.tab), tabIndex: x.id === m.tab ? 0 : -1, onclick: () => pick(x.id, true) }, label(x) || '—')));
      const top = kids(null).filter(i => !i.tab), mine = m.tab == null ? [] : kids(m.tab), groups = [...top, ...mine], loose = [top, mine].map(a => a.filter(i => i.type !== 'frame')); // 没分组的：公共的和标签页里的各排一张
      box.replaceChildren(...[bar, h('div', { class: 'pnGroups' }, loose.map(a => a.length > 0 && group(null, a)), groups.filter(i => i.type === 'frame').map(f => group(f, kids(f.id))))].filter(Boolean));
      tick(); if (focus) { const e = box.querySelector(`[data-id="${focus}"]`); e?.classList.add('pnFound'); e?.scrollIntoView({ block: 'center' }); }
    }
    function put(it) { const [e, fn] = cell(it); m.fresh.push(fn); e.dataset.id = it.id; if (!A.offline && ['value', 'run', 'fault'].some(k => A.byId.has(it.bind?.[k]))) { e.dataset.go = '1'; e.tabIndex = 0; e.setAttribute('role', 'button'); e.setAttribute('aria-label', `${label(it) || t('pnNoName')} · ${t('openTrend')}`); } return e; }
    function group(f, list) {
      const grid = list.some(i => i.col != null), wide = grid && (list.some(i => i.col > 4) || list.some(i => i.type === 'text' && i.row > 0 && i.col > 0)), head = f && label(f) && h('h3', {}, label(f));
      return h('section', { class: 'pnGroup' + (wide ? ' wide' : '') }, head, grid ? table(list) : h('div', { class: 'pnRows' }, list.map(i => i.type === 'text' ? h('p', { class: 'pnNote' }, label(i)) : h('div', { class: 'pnRow' }, h('span', { class: 'pnName' }, label(i) || t('pnNoName')), put(i)))));
    }
    function table(list) {
      const at = new Map(), rows = [...new Set(list.map(i => i.row ?? 0))].sort((a, b) => a - b), cols = [...new Set(list.map(i => i.col ?? 0))].sort((a, b) => a - b);
      for (const i of list) { const k = (i.row ?? 0) + '/' + (i.col ?? 0); at.has(k) ? at.get(k).push(i) : at.set(k, [i]); } // 位置写重了也都显示，不悄悄盖掉
      const nums = new Set(list.filter(i => i.type !== 'text').map(i => i.col ?? 0)); // 数字那几列，表头也靠右
      const td = (r, c) => { const a = at.get(r + '/' + c) || [], head = r === 0 || c === 0, num = a.some(i => i.type !== 'text'); return h(head && !num ? 'th' : 'td', { class: num || (r === 0 && nums.has(c)) ? 'num' : '', }, a.map(i => i.type === 'text' ? label(i) : put(i))); };
      return h('div', { class: 'scroll' }, h('table', {}, rows.map(r => h('tr', {}, cols.map(c => td(r, c))))));
    }
    function tick() { for (const fn of m.fresh) fn(); }
  };
  let seen = null;
  const each = fn => { for (const m of live) if (m.box.isConnected) fn(m); else live.delete(m); };
  P.live = () => { if (seen !== A.pointsAt) { seen = A.pointsAt; if (!A.offline) A.flow.adopt(); } /* 等着的信号来了就接上 */ each(m => { for (const fn of m.fresh) fn(); }); };
  P.redraw = () => each(m => m.draw());

  /** 点流程图上的按钮：弹出面板 */
  P.open = key => {
    const s = P.of(key); if (!s) { A.toast(why(key), 6000); return; }
    const box = h('div', { class: 'pn' }), d = A.dialog(A.disp.title(s), box, [[t('close'), '', null]]); d.classList.add('wide', 'pnBox'); d.onkeydown = e => { if (e.key === 'Enter' && e.repeat) e.preventDefault(); }; // 按住回车打开的，别又把它关了
    P.mount(box, () => P.of(key), null, s => { if (s) d.querySelector('h2').textContent = A.disp.title(s); d.querySelector('.foot button').textContent = t('close'); }); d.querySelector('.foot button').focus();
  };
  /** 嵌到别的网页用的网址 */
  P.link = key => {
    const u = `${location.origin}${location.pathname}?panel=${key}`, line = s => h('input', { readOnly: true, value: s, 'aria-label': t('pnEmbed'), onfocus: e => e.target.select() });
    A.dialog(t('pnEmbed'), h('div', { class: 'pnLink' }, h('p', { class: 'muted' }, t('pnEmbedHow')), line(u), line(`<iframe src="${u}" style="width:100%;height:480px;border:0"></iframe>`)), [[t('close'), '', null]]);
  };
  /** 单独打开 / 嵌入：只有面板，没有标签栏 */
  P.alone = async (v, key) => {
    document.documentElement.classList.add('alone'); await A.flow.load(); if (A.denied) return; const title = h('h2'), box = h('div', { class: 'pn' });
    v.className = ''; v.replaceChildren(title, box); P.mount(box, () => P.of(key) || { why: why(key) }, null, s => { title.textContent = s.data ? A.disp.title(s) : ''; document.title = title.textContent || t('title'); }); A.relang = A.onTexts = P.redraw;
  };
})();
