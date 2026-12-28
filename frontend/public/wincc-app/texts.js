'use strict';
/* ===== 画面文字的自动翻译 =====
   画面文件里的文字不改；译文单独存在服务器的短语表里，显示时按原文对照。
   哪些文字算「没翻过」，和服务器 app/wincc/texts.py 用同一套规则。 */
(() => {
  const A = APP, { h, t } = A, X = A.texts = {}, CS = ['zh', 'sr', 'en'], CJK = /[\u3400-\u9fff]/, WAIT = 10000;
  let info = { ready: false, pending: 0, items: [] }, map = new Map(), timer = null, idle = 0;

  /** 这种语言没有自己的译文时，返回要对照的原文；有自己写的就返回 null。o[pre + 'zh'] 等是三种语言 */
  X.source = (o, pre, c) => {
    const v = Object.fromEntries(CS.map(k => [k, (o[pre + k] || '').trim()])), all = [...new Set(Object.values(v).filter(Boolean))];
    if (all.length < 2) return all[0] || null;
    return !v[c] || (c !== 'zh' && CJK.test(v[c])) ? v.zh || v.sr || v.en : null;
  };
  /** 现在的语言该显示什么。译文还没来就显示原文 */
  X.pick = (o, pre, c = A.code()) => { const s = X.source(o, pre, c); return s == null ? o[pre + c] || '' : map.get(s)?.[c] || s; };
  /** 找设备时，三种语言的译文都能搜到 */
  X.words = (o, pre) => CS.map(c => X.pick(o, pre, c));
  X.used = all => { const s = new Set(all.flatMap(x => [[x, 'name_'], ...[...x.data.items, ...x.data.pipes].map(i => [i, 'label_'])]).flatMap(([o, p]) => CS.map(c => X.source(o, p, c)))); return info.items.filter(r => s.has(r.text)); };

  function take(got) { info = got; map = new Map(got.items.map(r => [r.text, r])); }
  /** 取译文。取不到不影响看画面。还有没翻完的就隔 10 秒再取，2 分钟没有进展就停 */
  X.load = async () => {
    if (A.offline) { take({ ready: false, pending: 0, items: A.offline.texts || [] }); return; }
    let got; try { got = await A.call('/texts'); } catch { return; }
    const moved = got.pending !== info.pending, fresh = JSON.stringify(got.items) !== JSON.stringify(info.items); take(got);
    idle = moved ? 0 : idle + 1; clearTimeout(timer); if (got.ready && got.pending && idle < 12) timer = setTimeout(again, WAIT);
    if (fresh) A.onTexts?.();
  };
  const again = () => { if (A.denied) return; if (document.hidden || A.tab !== 'flow') { timer = setTimeout(again, WAIT); return; } X.load(); };
  /** 刚保存、导入过画面：重新开始等译文 */
  X.renew = () => { idle = 0; return X.load(); };

  // ---- 文字翻译：看、改、重试 ----
  const STATE = r => r.manual ? ['txManual', 'good'] : r.status === 'done' ? ['txDone', ''] : r.status === 'failed' ? ['txFailed', 'bad'] : ['txWait', 'warn'];
  X.open = async () => {
    await X.renew(); const body = h('tbody'), sum = h('p', { class: 'muted imSum' }), SHOW = 200;
    const box = h('input', { type: 'search', placeholder: t('txFind'), 'aria-label': t('txFind'), oninput: draw }), only = h('select', { 'aria-label': t('state'), onchange: draw }, [['', 'all'], ['txDone', 'txDone'], ['txManual', 'txManual'], ['txWait', 'txWait'], ['txFailed', 'txFailed']].map(([k, l]) => h('option', { value: k }, t(l))));
    const retry = h('button', { onclick: async () => { retry.disabled = true; try { const r = await A.call('/texts/retry', { method: 'POST' }); A.toast(t('txQueued', { x: r.queued })); await X.renew(); } catch (e) { A.fail(e); } draw(); } }, t('txRetry'));
    const d = A.dialog(t('texts'), h('div', {}, h('p', { class: 'muted' }, t('txIntro')), h('div', { class: 'row findBar', style: 'margin-top:12px' }, box, only, retry), h('div', { class: 'scroll imTable txTable' }, h('table', {}, h('thead', {}, h('tr', {}, ['txSource', 'nZh', 'nSr', 'nEn', 'state'].map(k => h('th', {}, t(k))), h('th', {}))), body)), sum), [[t('close'), '', null]]); d.classList.add('wide');
    const old = A.onTexts; A.onTexts = () => { old?.(); draw(); }; d.addEventListener('close', () => { A.onTexts = old; });
    function draw() {
      const q = box.value.trim().toLowerCase(), hit = info.items.filter(r => (!only.value || STATE(r)[0] === only.value) && (!q || [r.text, r.zh, r.sr, r.en].some(x => x.toLowerCase().includes(q))));
      body.replaceChildren(...hit.slice(0, SHOW).map(r => h('tr', {}, h('td', {}, r.text), CS.map(c => h('td', {}, r[c] || '—')), h('td', {}, h('span', { class: 'pill ' + STATE(r)[1] }, t(STATE(r)[0]))), h('td', {}, h('button', { onclick: () => edit(r) }, t('pEdit'))))));
      if (!hit.length) body.append(h('tr', {}, h('td', { colSpan: 6, class: 'muted' }, t('txNone'))));
      retry.disabled = !info.ready || !info.items.some(r => r.status === 'failed' && !r.manual);
      sum.textContent = (info.ready ? '' : t('txOff') + ' ') + t('txSum', { x: hit.length, y: info.pending }) + (hit.length > SHOW ? ' ' + t('txMore', { x: SHOW }) : '');
    }
    function edit(r) {
      const n = Object.fromEntries(CS.map(c => [c, r[c] || r.text])), f = h('div', {}, h('p', { class: 'muted' }, t('txSource') + ': ' + r.text), h('div', { class: 'form' }, [['zh', 'nZh'], ['sr', 'nSr'], ['en', 'nEn']].map(([c, k]) => [h('label', { htmlFor: 'tx' + c }, t(k)), h('input', { id: 'tx' + c, maxLength: 200, value: n[c], oninput: e => { n[c] = e.target.value; } })]).flat()));
      A.dialog(t('txEdit'), f, [[t('cancel'), '', null], [t('save'), 'primary', async () => { if (CS.some(c => !n[c].trim())) { A.toast(t('txNeed')); return false; } await A.call('/texts/' + r.id, { method: 'PUT', body: n }); await X.load(); draw(); }]]);
    }
    draw(); box.focus();
  };
})();
