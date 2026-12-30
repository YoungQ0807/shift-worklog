'use strict';
/* ===== 键盘操作（A.kb） =====
   和主系统 src/keyboard.js 同一套规则：方向键只移动、不改值；回车 = 点它；Esc 关闭；小弹窗回车保存，大表单 Ctrl+回车。
   只用浏览器自己的焦点。rove(容器, 选择器)：一片能点的东西只占一个 Tab 位，里面用方向键按位置走，
   重画之后焦点还给原来那一个（按 data-k / data-id 认，表格按「行的 data-k + 第几个」认）。 */
Object.assign(TXT, {
  kb: ['键盘操作', 'Prečice na tastaturi', 'Keyboard shortcuts'],
  kbMove: ['在设备、列表、标签页、按钮之间移动；没选中东西时直接进入页面', 'Kretanje kroz uređaje, spiskove, kartice i dugmad; ako ništa nije izabrano, ulazi u stranu', 'Move between devices, lists, tabs and buttons; with nothing selected, enters the page'],
  kbEnter: ['打开、按下选中的。在设备上：看信息，再按一次看曲线', 'Otvara izabrano. Na uređaju: podaci, još jednom: dijagram', 'Open or press the selected item. On a device: details, press again for the trend'],
  kbSave: ['保存大表单', 'Čuva veći obrazac', 'Save a larger form'], kbEsc: ['关闭小窗、曲线窗、弹窗，退出全屏', 'Zatvara prozor ili ceo ekran', 'Close the window or leave full screen'],
  kbSpace: ['勾选', 'Označava polje', 'Tick a box'], kbPage: ['上一张 / 下一张画面', 'Prethodna / sledeća šema', 'Previous / next diagram'], kbZoom: ['放大 / 缩小 / 看整张', 'Uvećaj / umanji / cela šema', 'Zoom in / out / fit'], kbFind: ['找设备', 'Traži uređaj', 'Find a device'],
  kbTrend: ['曲线上', 'Na dijagramu', 'On a trend'], kbTrendHow: ['← → 看那一刻的数值，Shift + ← → 移动时间，+ − 缩放', '← → vrednost u trenutku, Shift + ← → pomera vreme, + − razmera', '← → read values, Shift + ← → move in time, + − zoom'],
  kbWin: ['曲线窗标题栏上', 'Na naslovu prozora dijagrama', 'On the trend window title'], kbWinHow: ['方向键移动窗口，Shift + 方向键改大小', 'Strelice pomeraju prozor, Shift + strelice menjaju veličinu', 'Arrows move the window, Shift + arrows resize it'],
  kbEdit: ['修改画面时', 'Pri izmeni šeme', 'While editing a diagram'], kbEditHow: ['Page Up / Page Down 选上一个 / 下一个图形，方向键移动它，回车去改属性，Esc 回到画面', 'Page Up / Page Down bira oblik, strelice ga pomeraju, Enter otvara svojstva, Esc vraća na šemu', 'Page Up / Page Down picks a shape, arrows move it, Enter goes to its properties, Esc returns to the diagram'],
});
(() => {
  const A = APP, { h, t } = A, DESK = matchMedia('(hover: hover) and (pointer: fine)').matches /* 手机、平板不装，和主系统一样 */, K = A.kb = { on: false, desk: DESK }; // on：最近一次操作是键盘（鼠标点开的窗口不抢焦点）
  const DIR = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }, FOCUS = 'button:not(:disabled),input:not(:disabled),select:not(:disabled),a[href],[tabindex="0"]';
  const seen = e => e.getClientRects().length > 0, plain = e => !e.ctrlKey && !e.altKey && !e.metaKey && !e.shiftKey, idle = () => !document.activeElement || document.activeElement === document.body;
  K.idle = idle;
  /** 一排里的第 i 个删掉、重画了：焦点给补上来的那个 */
  K.after = (box, fn, spare) => { const i = K.on ? [...box.querySelectorAll('button')].indexOf(document.activeElement) : -1; fn(); if (i >= 0 && idle()) { const all = box.querySelectorAll('button'); (all[Math.min(i, all.length - 1)] || spare)?.focus(); } };
  const first = (box, q = FOCUS) => [...box.querySelectorAll(q)].find(seen);
  addEventListener('pointerdown', () => { K.on = false; }, true);

  /** 朝一个方向最近的那个：正对着的优先，斜着的算远一些 */
  function nearest(list, cur, [dx, dy]) {
    const a = cur.getBoundingClientRect(), ax = a.x + a.width / 2, ay = a.y + a.height / 2, at = list.indexOf(cur); let best = null, least = Infinity;
    list.forEach((e, i) => {
      if (e === cur) return; const b = e.getBoundingClientRect(), x = b.x + b.width / 2 - ax, y = b.y + b.height / 2 - ay, along = dx ? x * dx : y * dy;
      if (along < -.5 || (along <= .5 && (i - at) * (dx + dy) <= 0)) return; // 中心重合的按先后分
      const off = dx ? Math.max(0, b.top - a.bottom, a.top - b.bottom) : Math.max(0, b.left - a.right, a.left - b.right), cross = Math.abs(dx ? y : x);
      if (along <= .5 && cross > .5) return; const far = along + off * 3 + cross * .3; if (far < least) { least = far; best = e; }
    });
    return best;
  }

  // ---- 一片能点的东西 ----
  const roves = new Map(); // 容器 → { q, key, cur, move }
  const idOf = (r, e) => { const tr = e.closest('tr'); return e.dataset.k || e.dataset.id || (tr ? `${tr.dataset.k ?? [...tr.parentNode.children].indexOf(tr)}/${[...tr.querySelectorAll('button,input')].indexOf(e)}` : null); }; // 数全部按钮，灰掉的也算，不然排序后会认错
  const rowOf = key => key?.includes('/') ? key.slice(0, key.lastIndexOf('/') + 1) : null;
  /** 原来那个按钮没了或灰了：停在同一行的名称上，不停到旁边的按钮（「上移」灰了不能变成「下移」） */
  const mate = (r, all) => { const row = rowOf(r.key), a = row ? all.filter(e => idOf(r, e)?.startsWith(row)) : []; return a.find(e => e.matches('.link')) || a[0]; };
  const items = (box, r) => [...box.querySelectorAll(r.q)].filter(seen);
  function mark(box) {
    const r = roves.get(box), all = items(box, r); let cur = all.includes(r.cur) ? r.cur : r.key != null && (all.find(e => idOf(r, e) === r.key) || mate(r, all)); cur ||= all[0]; r.live ||= box.isConnected;
    for (const e of box.querySelectorAll(r.q)) { const v = e === cur ? '0' : '-1'; if (e.getAttribute('tabindex') !== v) e.setAttribute('tabindex', v); }
    if (r.cur !== cur) r.cur = cur; return cur;
  }
  const hold = (r, e) => { if (r.cur !== e) { r.cur?.setAttribute('tabindex', '-1'); e.setAttribute('tabindex', '0'); r.cur = e; } r.key = idOf(r, e); };
  function focusOn(e, r) { if (!e) return false; e.focus({ preventScroll: !!r?.move }); if (r?.move) r.move(e); else e.scrollIntoView({ block: 'nearest', inline: 'nearest' }); return true; }
  /** move(元素)：自己负责让它露出来（流程图要平移画面，不能滚页面） */
  K.rove = (box, q, move) => {
    if (!DESK || roves.has(box)) return; if (!box.isConnected) { setTimeout(() => { if (box.isConnected) K.rove(box, q, move); }); return; } /* 还没放进页面：等放好 */ sweep(); const r = { q, move, cur: null, key: null, live: false }; roves.set(box, r); let wait = 0;
    const again = () => { wait = 0; if (!box.isConnected) return; const lost = r.cur && !r.cur.isConnected && last === r.cur, cur = mark(box); if (lost && K.on && idle()) focusOn(cur, r); };
    const has = n => n.nodeType === 1 && (n.matches(q) || n.querySelector(q)); // 只更新读数的不管（2 秒一次）
    r.ob = new MutationObserver(ms => { if (!wait && ms.some(m => [...m.addedNodes, ...m.removedNodes].some(has))) wait = requestAnimationFrame(again); }); r.ob.observe(box, { childList: true, subtree: true });
    box.addEventListener('focusin', e => { if (e.target.matches(r.q)) hold(r, e.target); }); mark(box);
  };
  const boxOf = e => { for (let b = e; b; b = b.parentElement) { const r = roves.get(b); if (r) return e.matches(r.q) ? [b, r] : null; } return null; };
  const sweep = () => { for (const [b, r] of roves) if (r.live && !b.isConnected) { r.ob.disconnect(); roves.delete(b); } };
  /** 没选中东西时按方向键、或关了弹窗焦点丢了：回到页面里上次停的地方 */
  K.enter = (scope = $view()) => { sweep(); for (const [b, r] of roves) if (scope.contains(b) && seen(b)) { const cur = mark(b); if (cur) return focusOn(cur, r); } return false; };
  /** 外层页面把焦点交进来 */
  K.start = () => { K.on = true; K.enter() || document.querySelector('#tabs [aria-selected=true]')?.focus(); };
  const $view = () => document.getElementById('view');

  // ---- 整页重画后，焦点还给同一个按钮 ----
  let last = null; addEventListener('focusin', e => { last = e.target; });
  const nameOf = e => `${e.tagName}|${e.className.replace?.(/\b(on|hot)\b/g, '').trim()}|${e.getAttribute('aria-label') || e.title || (e.tagName === 'BUTTON' ? e.textContent : '')}`;
  /** 换页前记下，返回换完后调用的函数 */
  K.keep = () => {
    const e = document.activeElement, area = e?.closest?.('#tabs,#view'); if (!K.on || !area || document.querySelector('dialog[open]')) return () => {};
    const key = nameOf(e), id = '#' + area.id, tab = e.closest('#tabs'); return () => { if (idle()) [...document.querySelectorAll(tab ? '#tabs [aria-selected=true]' : id + ' ' + e.tagName)].find(x => tab || (seen(x) && nameOf(x) === key))?.focus({ preventScroll: true }); };
  };

  // ---- 按键 ----
  const GROUP = '.foot,.info,.row,.flowBar,.legend,.zoom,.twBar,.twHead,.checkBar,#bar', PRESS = 'button,a[href]';
  const oneLine = e => e.tagName === 'INPUT' && ['text', 'search', 'password', 'url', 'tel', 'email'].includes(e.type) && !e.readOnly && !e.getAttribute('list');
  /** 说明 */
  K.help = () => {
    const rows = [['↑ ↓ ← →', 'kbMove'], ['Enter', 'kbEnter'], ['Ctrl + Enter', 'kbSave'], ['Esc', 'kbEsc'], ['Space', 'kbSpace'], ['Page Up / Down', 'kbPage'], ['+  −  0', 'kbZoom'], ['/', 'kbFind'], [t('kbTrend'), 'kbTrendHow'], [t('kbWin'), 'kbWinHow'], ...(A.meta.can_edit ? [[t('kbEdit'), 'kbEditHow']] : [])];
    A.dialog(t('kb'), h('dl', { class: 'kbList' }, rows.flatMap(([k, x]) => [h('dt', {}, h('kbd', {}, k)), h('dd', {}, t(x))])), [[t('close'), 'primary', null]]).querySelector('.foot button').focus();
  };

  if (!DESK) return;
  // 按住回车只算第一下；输入法选字的回车不算
  addEventListener('keydown', e => { K.on = true; if (e.key !== 'Enter') return; if (e.isComposing || e.keyCode === 229) { e.stopPropagation(); return; } if (e.repeat && e.target.tagName !== 'TEXTAREA') { e.preventDefault(); e.stopPropagation(); } }, true);
  /** 主按钮上写了 kb-save（单行框里回车也算）或 kb-ctrl（只认 Ctrl+回车）的弹窗才有快捷保存；确认框、批量导入不写，只能自己去按 */
  function press(e) {
    const d = e.target.closest('dialog'), ctrl = (e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey, main = d?.querySelector(':scope > .foot .kb-save,:scope > .foot .kb-ctrl'); if (!main || e.target.tagName === 'BUTTON') return false;
    if (!ctrl && !(plain(e) && main.matches('.kb-save') && oneLine(e.target))) return false;
    e.target.blur(); e.target.focus({ preventScroll: true }); setTimeout(() => { if (d.open && !main.disabled) main.click(); }); return true; // 数字框离开时才认刚打的字
  }
  function scroll(e) { // 没有能选的东西：方向键、翻页键滚动页面
    const v = document.querySelector('dialog[open]') || $view(), page = v.clientHeight * .9, d = { ArrowDown: 60, ArrowUp: -60, PageDown: page, PageUp: -page, Home: -1e9, End: 1e9 }[e.key]; if (!d || v.scrollHeight <= v.clientHeight) return false; v.scrollBy(0, d); return true;
  }
  addEventListener('keydown', e => {
    const el = e.target; if (e.defaultPrevented || !el.closest) return; const d = DIR[e.key];
    if (e.key === 'Enter') { if (press(e)) e.preventDefault(); else if (plain(e) && el.type === 'radio') { e.preventDefault(); el.click(); } return; } if (!plain(e)) return;
    if (d && el.type === 'radio') { // 单选：方向键只移动，空格或回车才选
      const all = [...document.querySelectorAll('input[type=radio]')].filter(x => x.name === el.name && !x.disabled && seen(x)), to = all[all.indexOf(el) + d[0] + d[1]]; e.preventDefault(); if (to) focusOn(to); return;
    }
    if (el.tagName === 'SELECT') { // 收着的下拉框：方向键打开它，不直接换掉
      let open = false; try { open = el.matches(':open'); } catch { /* 旧浏览器不认 */ } if (d && !open) { e.preventDefault(); try { el.showPicker(); } catch { /* 不支持就用空格打开 */ } } return;
    }
    if (el.tagName === 'INPUT' && el.type !== 'checkbox' || el.tagName === 'TEXTAREA') return;
    const edit = document.querySelector('.stage.editing') && !el.closest('dialog,#bar'); if (edit) return; // 修改画面时方向键是移动图形
    const hit = boxOf(el);
    if (hit) { const [b, r] = hit, all = items(b, r), to = d ? nearest(all, el, d) : e.key === 'Home' ? all[0] : e.key === 'End' ? all.at(-1) : undefined; if (to === undefined) return; e.preventDefault(); if (to) focusOn(to, r); return; }
    if (d?.[1] && el.matches('.lane canvas')) { const all = [...el.closest('.plot,.twin,#view').querySelectorAll('.lane canvas')], to = all[all.indexOf(el) + d[1]]; e.preventDefault(); focusOn(to); return; }
    if (d && (el.matches(PRESS) || el.matches('.info'))) {
      const g = el.closest('.info,dialog > .foot') || el.closest(GROUP);
      if (g && (d[0] || el.closest('.info'))) { const all = [...g.querySelectorAll(PRESS)].filter(x => seen(x) && !x.disabled), to = all[all.indexOf(el) + d[0] + d[1]]; e.preventDefault(); if (to) focusOn(to); return; }
      if (d[1] > 0 && el.closest('#bar,.flowBar') && K.enter()) { e.preventDefault(); return; }
    }
    const dlg = document.querySelector('dialog[open]'); if (d && (el === document.body || el.tagName === 'DIALOG')) { if (K.enter([...document.querySelectorAll('dialog[open]')].at(-1) || $view())) { e.preventDefault(); return; } }
    if ((el === document.body || dlg === el) && (scroll(e) || (d && el === document.body && !dlg && focusOn(first($view(), '.lane canvas') || first($view()))))) e.preventDefault(); // 不用滚动的页面：停到第一条曲线或第一个控件
  });
  // 弹窗关了、原来的按钮已经重画掉了：回到列表里
  document.addEventListener('close', () => setTimeout(() => { if (K.on && idle() && !document.querySelector('dialog[open]')) K.enter(); }, 60), true);
})();
