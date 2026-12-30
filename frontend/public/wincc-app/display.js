'use strict';
/* ===== 显示设置：按车间（A.disp） =====
   以车间为最小单位：先有一份全厂默认，某个车间可以单独改其中几项，没改的沿用默认。
   所有可以设的东西都登记在 ITEMS 里，设置页按它自动画出来；要加一项：这里加一行 + 三语名称，服务器 wincc/view.py 加上校验，用的地方 A.disp.get('键')。
   只改怎么显示：不动位号和信号绑定。断线、报警提示不在这里，不能关。
   能看哪些画面由服务器把关；有修改权限的人始终能看全部。 */
Object.assign(TXT, {
  display: ['显示设置', 'Podešavanje prikaza', 'Display settings'],
  dsIntro: ['先设全厂默认；某个车间要不一样的，选那个车间，勾「单独设」再改。只改显示，不动位号和信号。', 'Prvo podesite podrazumevano za celu fabriku. Za poseban pogon izaberite ga, označite „Posebno” i izmenite. Menja se samo prikaz, ne i oznake i signali.', 'Set the plant default first. For a workshop that differs, select it, tick “Custom” and change the item. This only affects display, not tags or signals.'],
  dsShop: ['给谁设', 'Za koga', 'Applies to'], dsAll: ['全厂默认', 'Cela fabrika (podrazumevano)', 'Whole plant (default)'], dsOwn: ['单独设', 'Posebno', 'Custom'], dsFrom: ['沿用全厂默认', 'Kao podrazumevano', 'Uses the default'], dsHas: ['有单独设置', 'ima posebna podešavanja', 'customised'],
  dsScreens: ['能看哪些画面', 'Dostupne šeme', 'Visible diagrams'], dsScreensAll: ['全部画面（以后新加的也能看）', 'Sve šeme (i one koje se kasnije dodaju)', 'All diagrams (including ones added later)'], dsScreensSome: ['只看勾选的', 'Samo označene', 'Only the ticked ones'], dsScreensNote: ['只限制画面。点表、曲线和报警不按车间分；有修改权限的人始终能看全部画面。', 'Ograničava samo šeme. Lista tačaka, trendovi i alarmi nisu podeljeni po pogonima; ko ima pravo izmene uvek vidi sve šeme.', 'Limits diagrams only. The tag list, trends and alarms are not split by workshop, and people with edit rights always see every diagram.'],
  dsGroupName: ['画面名称', 'Nazivi šema', 'Diagram names'], dsPrefix: ['显示前缀（文件夹名，如「磨矿车间/」）', 'Prikaži prefiks (naziv fascikle, npr. „Mlevenje/”)', 'Show the prefix (folder name, e.g. “Grinding/”)'], dsSuffix: ['显示后缀（如「.json」）', 'Prikaži sufiks (npr. „.json”)', 'Show the suffix (e.g. “.json”)'], dsLooks: ['显示成', 'Prikazuje se kao', 'Shown as'],
  dsGroupPoint: ['测点和数值', 'Tačke i vrednosti', 'Tags and values'], dsPoint: ['测点名称显示', 'Naziv tačke', 'Tag name'], dsPName: ['备注名', 'Opis', 'Description'], dsPTag: ['位号', 'Oznaka', 'Tag'], dsPBoth: ['备注名（位号）', 'Opis (oznaka)', 'Description (tag)'], dsUnit: ['显示单位', 'Prikaži jedinicu', 'Show units'], dsSource: ['显示采集来源', 'Prikaži izvor', 'Show the source'],
  dsGroupFlow: ['流程图', 'Šema procesa', 'Process diagram'], dsLabels: ['显示设备名称', 'Prikaži nazive uređaja', 'Show equipment names'], dsValues: ['显示数值（报警的照样显示）', 'Prikaži vrednosti (alarmi se uvek prikazuju)', 'Show values (alarming ones always show)'],
  dsGroupPage: ['页面', 'Strane', 'Pages'], dsTabs: ['显示哪些页（第一个是打开时的页）', 'Vidljive strane (prva se otvara)', 'Visible pages (the first one opens)'], dsCols: ['列表显示哪些列', 'Kolone u listi', 'List columns'], dsSpan: ['曲线默认看多长', 'Podrazumevani raspon trenda', 'Default trend range'],
  dsLimits: ['上下限', 'Granice', 'Limits'], dsOneTab: ['至少留一页', 'Ostavite bar jednu stranu', 'Keep at least one page'], dsNoScreens: ['没有给本车间安排画面，请联系管理员', 'Za vaš pogon nije dodeljena nijedna šema. Obratite se administratoru.', 'No diagrams are assigned to your workshop. Please contact the administrator.'], dsUnsaved: ['改了还没保存，要放弃吗？', 'Izmene nisu sačuvane. Odbaciti?', 'Changes are not saved. Discard them?'], dsDrop: ['放弃', 'Odbaci', 'Discard'], dsConflict: ['别人刚改过显示设置，请刷新后再改', 'Neko je upravo izmenio podešavanja prikaza, osvežite stranicu', 'Someone just changed the display settings, refresh and try again'], dsMine: ['你所在的车间：{x}', 'Vaš pogon: {x}', 'Your workshop: {x}'],
});
(() => {
  const A = APP, { h, t } = A, D = A.disp = { shop: null, mine: {} };
  const PAGES = ['flow', 'list', 'trend', 'events', 'reports'], COLS = { name: 'comment', tag: 'tag', value: 'value', unit: 'unit', limits: 'dsLimits', quality: 'quality', time: 'time', source: 'sources' };
  // flip：库里存的是「去掉」，界面上问的是「显示」
  const ITEMS = [
    { k: 'screens', def: null, type: 'screens', group: 'dsScreens' },
    { k: 'hide_prefix', def: false, type: 'bool', flip: true, label: 'dsPrefix', group: 'dsGroupName' },
    { k: 'hide_suffix', def: false, type: 'bool', flip: true, label: 'dsSuffix', group: 'dsGroupName' },
    { k: 'point_name', def: 'name', type: 'pick', label: 'dsPoint', group: 'dsGroupPoint', opts: () => [['name', t('dsPName')], ['tag', t('dsPTag')], ['both', t('dsPBoth')]] },
    { k: 'show_unit', def: true, type: 'bool', label: 'dsUnit', group: 'dsGroupPoint' },
    { k: 'show_source', def: true, type: 'bool', label: 'dsSource', group: 'dsGroupPoint' },
    { k: 'show_labels', def: true, type: 'bool', label: 'dsLabels', group: 'dsGroupFlow' },
    { k: 'show_values', def: true, type: 'bool', label: 'dsValues', group: 'dsGroupFlow' },
    { k: 'tabs', def: PAGES, type: 'order', label: 'dsTabs', group: 'dsGroupPage', opts: () => PAGES.map(k => [k, t(k)]) },
    { k: 'columns', def: ['name', 'tag', 'value', 'quality', 'time', 'source'], type: 'order', keep: ['name', 'value'], label: 'dsCols', group: 'dsGroupPage', opts: () => Object.entries(COLS).map(([k, l]) => [k, t(l)]) },
    { k: 'span', def: 3600, type: 'pick', label: 'dsSpan', group: 'dsGroupPage', opts: () => A.SPANS.map(([k, ms]) => [ms / 1000, t(k)]) },
  ];
  const DEF = Object.fromEntries(ITEMS.map(i => [i.k, i.def]));
  D.COLS = COLS; D.get = k => D.mine[k] !== undefined ? D.mine[k] : DEF[k];
  D.load = async () => { if (A.offline) { D.mine = A.offline.view || {}; return; } const r = await A.call('/view'); if (A.denied) return; D.shop = r.shop; D.mine = r.settings; };
  D.forget = () => { D.shop = null; D.mine = {}; };
  /** 每分钟和点表一起看一次：管理员改了本车间的设置，开着的页面也要跟上。返回 true = 页面已经整个重画。正在编辑的不打断 */
  D.renew = async () => {
    const old = D.mine, was = JSON.stringify(old);
    try {
      await D.load(); if (A.denied || JSON.stringify(D.mine) === was) return false;
      if (A.only != null) { await A.flow.load(); A.panel.redraw(); return false; }
      if (A.meta.can_edit) { A.drawTabs(); return false; } // 有修改权限的人画面范围不变，页面上可能有没保存的东西：不重画，换页时自然生效
      if (document.querySelector('dialog[open]')) { D.mine = old; return false; } // 开着弹窗：下一分钟再说
      A.twin.close(); if (A.tab !== 'flow') A.flow.forget(); await A.go(D.tabs().includes(A.tab) ? A.tab : D.tabs()[0]); return true;
    } catch (e) { if (A.denied) return false; D.mine = old; if (e.status === 403) throw e; return false; } // 没取到不影响实时数据，下一分钟再试
  };
  D.tabs = () => { const a = D.get('tabs').filter(k => PAGES.includes(k)); return a.length ? a : PAGES; };

  /** 画面名称去前后缀：前缀 = 最后一个「/」前面的文件夹，后缀 = 认得的文件扩展名。「1/2号泵」这种斜杠前只有数字的不是文件夹 */
  const cut = (s, pre, suf) => { let r = s; if (suf) r = r.replace(/(\.wincc)?\.(json|pdl|html?|svg)$/i, ''); if (pre) { const i = r.search(/[^/\\]*$/), head = r.slice(0, i).replace(/[/\\]+$/, ''); if (i > 0 && r.slice(i).trim() && !/(^|\D)\d+$/.test(head)) r = r.slice(i); } return r.trim() || s; };
  const shorten = (names, get) => { const pre = get('hide_prefix'), suf = get('hide_suffix'), out = names.map(n => cut(n, pre, suf)), n = new Map(); out.forEach(x => n.set(x, (n.get(x) || 0) + 1)); return names.map((x, i) => n.get(out[i]) > 1 ? cut(x, false, suf) : out[i]); }; // 去掉文件夹后重名的，保留文件夹才分得清
  /** 看画面时的名称。改画面、管理画面用 A.name，那里要看全名 */
  D.title = s => { if (!D.get('hide_prefix') && !D.get('hide_suffix')) return A.name(s); const all = A.flow.all(), i = all.findIndex(x => x.id === s.id); return i < 0 ? shorten([A.name(s)], D.get)[0] : shorten(all.map(x => A.name(x)), D.get)[i]; };

  // ---- 设置页 ----
  A.pages.display = async (v, arg, here) => {
    const [got] = await Promise.all([A.call('/views'), A.flow.load()]); if (!here()) return;
    let rev = got.rev, saved = JSON.stringify(got.items); const items = structuredClone(got.items), shops = got.shops, name = w => w['name_' + A.code()] || w.name_zh || w.name_sr || w.name_en; items.default ||= {};
    let who = typeof arg === 'string' && (arg === 'default' || shops.some(w => String(w.id) === arg)) ? arg : 'default';
    const own = () => items[who] ||= {}, val = k => own()[k] !== undefined ? own()[k] : who !== 'default' && items.default[k] !== undefined ? items.default[k] : DEF[k];
    const tidy = () => { const o = structuredClone(items); for (const k in o) if (k !== 'default' && !Object.keys(o[k]).length) delete o[k]; return o; }, dirty = () => JSON.stringify(tidy()) !== saved; saved = JSON.stringify(tidy());
    const pick = h('select', { 'aria-label': t('dsShop'), onchange: e => { who = e.target.value; draw(); } }), box = h('div'), btn = h('button', { class: 'primary', onclick: () => save().catch(A.fail) }, t('save'));
    const opts = () => pick.replaceChildren(...[['default', t('dsAll')], ...shops.map(w => [String(w.id), name(w)])].map(([k, l]) => h('option', { value: k, selected: k === who }, l + (k !== 'default' && Object.keys(items[k] || {}).length ? ` · ${t('dsHas')}` : ''))));
    const set = (k, x, redraw) => { own()[k] = x; btn.disabled = !dirty(); if (redraw) draw(); else looks(); };
    let looks = () => {};
    const CONTROL = {
      bool: (i, off) => h('label', { class: 'check' }, h('input', { type: 'checkbox', disabled: off, checked: !!val(i.k) !== !!i.flip, onchange: e => set(i.k, e.target.checked !== !!i.flip) }), t(i.label)),
      pick: (i, off) => h('select', { disabled: off, 'aria-label': t(i.label), onchange: e => set(i.k, i.opts()[e.target.selectedIndex][0]) }, i.opts().map(([k, l]) => h('option', { value: k, selected: k === val(i.k) }, l))),
      /** 勾选 + 上下移：勾了的排前面，顺序就是显示的顺序 */
      order: (i, off) => {
        const on = val(i.k), all = i.opts(), rows = [...on.map(k => all.find(x => x[0] === k)).filter(Boolean), ...all.filter(x => !on.includes(x[0]))], hop = (n, d) => { const a = [...on]; [a[n], a[n + d]] = [a[n + d], a[n]]; set(i.k, a, true); box.querySelector(`[data-hop="${i.k}/${a[n + d]}/${d}"]:not(:disabled)`)?.focus(); };
        return h('div', { class: 'dsOrder' }, rows.map(([k, l]) => { const n = on.indexOf(k), arrow = (d, x, tip) => h('button', { type: 'button', class: 'icon', disabled: off || n < 0 || !(n + d >= 0 && n + d < on.length), title: t(tip), 'aria-label': `${t(tip)} ${l}`, 'data-hop': `${i.k}/${k}/${d}`, onclick: () => hop(n, d) }, x);
          return h('div', { class: 'row' }, h('label', { class: 'check grow' }, h('input', { type: 'checkbox', disabled: off || i.keep?.includes(k), checked: n >= 0, onchange: e => { const a = e.target.checked ? [...on, k] : on.filter(x => x !== k); if (!a.length) { e.target.checked = true; A.toast(t('dsOneTab')); return; } set(i.k, a, true); } }), l), arrow(-1, '↑', 'up'), arrow(1, '↓', 'down')); }));
      },
      screens: (i, off) => {
        const on = val(i.k), all = A.flow.all(), some = on != null, radio = (x, l) => h('label', { class: 'check' }, h('input', { type: 'radio', name: 'dsScreens', disabled: off, checked: some === x, onchange: () => set(i.k, x ? all.map(s => s.id) : null, true) }), t(l)), cells = all.map(s => h('td'));
        looks = () => { const show = shorten(all.map(s => A.name(s)), val); cells.forEach((c, n) => { c.textContent = show[n]; }); };
        const mark = (s, yes) => set(i.k, all.map(x => x.id).filter(id => id === s.id ? yes : val(i.k).includes(id)));
        const el = h('div', {}, h('div', { class: 'row' }, radio(false, 'dsScreensAll'), radio(true, 'dsScreensSome')), h('div', { class: 'scroll dsScreens' }, h('table', {}, h('thead', {}, h('tr', {}, ['', t('name'), t('dsLooks')].map(x => h('th', {}, x)))), h('tbody', {}, all.map((s, n) => h('tr', {}, h('td', {}, h('input', { type: 'checkbox', 'aria-label': A.name(s), disabled: off || !some, checked: !some || on.includes(s.id), onchange: e => mark(s, e.target.checked) })), h('td', {}, A.name(s)), cells[n]))))), h('p', { class: 'muted' }, t('dsScreensNote')));
        if (!off && some) A.kb.rove(el.querySelector('tbody'), 'input'); looks(); return el;
      },
    };
    function row(i) {
      const base = who === 'default', mine = own()[i.k] !== undefined, off = !base && !mine, control = CONTROL[i.type](i, off);
      return h('div', { class: 'dsRow' + (off ? ' off' : '') }, !base && h('label', { class: 'check dsOwn', title: off ? t('dsFrom') : '' }, h('input', { type: 'checkbox', checked: mine, onchange: e => { if (e.target.checked) own()[i.k] = structuredClone(val(i.k)); else delete own()[i.k]; btn.disabled = !dirty(); draw(i.k); } }), t('dsOwn')), h('div', { class: 'grow' }, ['pick', 'order'].includes(i.type) && h('div', { class: 'dsName' }, t(i.label)), control));
    }
    function draw(focus) {
      opts(); looks = () => {}; const groups = [...new Set(ITEMS.map(i => i.group))], top = v.scrollTop;
      box.replaceChildren(...groups.map(g => h('div', { class: 'card', 'data-g': g }, h('h2', {}, t(g)), ITEMS.filter(i => i.group === g).map(i => { const r = row(i); r.dataset.k = i.k; return r; })))); v.scrollTop = top; if (typeof focus === 'string') box.querySelector(`[data-k="${focus}"] .dsOwn input`)?.focus({ preventScroll: true }); btn.disabled = !dirty();
    }
    async function save() {
      const body = tidy(); btn.disabled = pick.disabled = box.inert = true; /* 等回答时不能再改，免得被冲掉 */ try { const r = await A.call('/views', { method: 'PUT', body: { rev, items: body } }); rev = r.rev; for (const k in items) delete items[k]; Object.assign(items, structuredClone(r.items)); items.default ||= {}; saved = JSON.stringify(tidy()); A.toast(t('saved')); await D.load(); } finally { pick.disabled = box.inert = false; if (here()) { draw(); A.drawTabs(); } }
    }
    v.append(h('p', { class: 'muted dsIntro' }, t('dsIntro')), h('div', { class: 'row gap dsTop' }, h('label', { class: 'check' }, t('dsShop'), pick), btn, h('span', { class: 'muted' }, D.shop ? t('dsMine', { x: name(D.shop) }) : '')), box); draw();
    A.isDirty = dirty; A.leave = async () => !dirty() || await A.ask(t('dsUnsaved'), t('dsDrop'), true); const unload = e => { if (dirty()) e.preventDefault(); }; addEventListener('beforeunload', unload); A.cleanup = () => { A.isDirty = A.relang = null; removeEventListener('beforeunload', unload); };
    A.relang = () => { if (dirty()) { btn.textContent = t('save'); draw(); } else { A.relang = null; return A.go('display', who); } }; // 改了一半时换语言，不丢改动
  };
})();
