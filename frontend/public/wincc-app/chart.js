'use strict';
/* 曲线：每个点单独一栏（单位不同，不用两根纵轴），共用时间轴和十字线。 */
const CHART = (() => {
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  function ticks(lo, hi, n) {
    const raw = (hi - lo) / n, p = 10 ** Math.floor(Math.log10(raw)), s = [1, 2, 2.5, 5, 10].find(m => m * p >= raw) * p, out = [];
    for (let v = Math.ceil(lo / s) * s; v <= hi + s * 1e-6; v += s) out.push(+v.toPrecision(12));
    return out;
  }
  const STEPS = [60, 300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400, 172800, 432000].map(s => s * 1000);
  /** lane = {canvas, series:{t,avg,min,max,live}, lo, hi, bool, fmt, step}；view = {start, end, hover}。
      series.live = 从第几个起是还没存进历史的实时值，画成虚线 */
  function draw(lane, view, locale) {
    const cv = lane.canvas, w = cv.clientWidth, h = cv.clientHeight, k = devicePixelRatio || 1;
    if (!w) return;
    if (cv.width !== Math.round(w * k) || cv.height !== Math.round(h * k)) { cv.width = Math.round(w * k); cv.height = Math.round(h * k); }
    const g = cv.getContext('2d'), s = lane.series, L = 62, B = 20, T = 8, Rr = 10; g.setTransform(k, 0, 0, k, 0, 0); g.clearRect(0, 0, w, h);
    g.font = '11px system-ui,"Microsoft YaHei",sans-serif'; g.textBaseline = 'middle';
    let lo = Infinity, hi = -Infinity;
    s.t.forEach((_, i) => { if (s.avg[i] != null) { lo = Math.min(lo, s.min[i] ?? s.avg[i]); hi = Math.max(hi, s.max[i] ?? s.avg[i]); } });
    const empty = lo === Infinity;
    if (lane.bool) { lo = 0; hi = 1; } else if (empty) { lo = 0; hi = 1; } else {
      for (const x of [lane.lo, lane.hi]) if (x != null && x > lo - (hi - lo) && x < hi + (hi - lo)) { lo = Math.min(lo, x); hi = Math.max(hi, x); } // 限值离得太远就不为它压扁曲线
      if (hi - lo < 1e-9) { const d = Math.abs(hi) * .05 || 1; lo -= d; hi += d; } else { const d = (hi - lo) * .08; lo -= d; hi += d; }
    }
    const X = t => L + (w - L - Rr) * (t - view.start) / (view.end - view.start), Y = v => T + (h - T - B) * (1 - (v - lo) / (hi - lo));
    g.lineWidth = 1; g.fillStyle = css('--ink2'); g.textAlign = 'right';
    for (const v of lane.bool ? [0, 1] : ticks(lo, hi, 4)) { g.strokeStyle = css('--grid'); g.beginPath(); g.moveTo(L, Math.round(Y(v)) + .5); g.lineTo(w - Rr, Math.round(Y(v)) + .5); g.stroke(); if (!empty) g.fillText(lane.bool ? lane.fmt(v) : v.toLocaleString(locale, { maximumFractionDigits: 6 }), L - 6, Y(v)); }
    const span = view.end - view.start, st = STEPS.find(x => span / x <= Math.max(2, w / 110)) || STEPS.at(-1), off = new Date(view.start).getTimezoneOffset() * 60000;
    g.textAlign = 'center';
    for (let t = Math.ceil((view.start - off) / st) * st + off; t <= view.end; t += st) { const d = new Date(t), x = X(t); if (x < L + 14 || x > w - 26) continue; g.fillText(st >= 86400000 || (d.getHours() === 0 && d.getMinutes() === 0) ? d.toLocaleDateString(locale, { month: 'numeric', day: 'numeric' }) : d.toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit', hour12: false }), x, h - 8); }
    if (empty) { g.font = '13px system-ui,"Microsoft YaHei",sans-serif'; g.fillText(lane.empty, L + (w - L) / 2, (h - B) / 2); return; }
    // 限值：虚线，标上数
    g.setLineDash([6, 4]); g.lineWidth = 1.5; g.strokeStyle = css('--ink2'); g.textAlign = 'right';
    for (const [v, n] of [[lane.lo, lane.loName], [lane.hi, lane.hiName]]) if (!lane.bool && v != null && v >= lo && v <= hi) { g.beginPath(); g.moveTo(L, Y(v)); g.lineTo(w - Rr, Y(v)); g.stroke(); g.fillText(`${n} ${lane.fmt(v)}`, w - Rr - 4, Y(v) + (Y(v) < 22 ? 9 : -8)); }
    g.setLineDash([]);
    // 最低～最高的浅色带，平均值的线；没有数据的地方断开
    const blue = css('--curve'), from = s.live ?? Infinity; let run = [];
    g.save(); g.beginPath(); g.rect(L, 0, w - L - Rr, h); g.clip(); // 左右多取的数据不画到外面
    const flush = () => {
      if (!run.length) return;
      if (!lane.bool) { g.globalAlpha = .14; g.fillStyle = blue; g.beginPath(); run.forEach((i, n) => g[n ? 'lineTo' : 'moveTo'](X(s.t[i]), Y(s.max[i] ?? s.avg[i]))); run.slice().reverse().forEach(i => g.lineTo(X(s.t[i]), Y(s.min[i] ?? s.avg[i]))); g.fill(); g.globalAlpha = 1; }
      g.setLineDash(run.at(-1) >= from ? [5, 4] : []); g.strokeStyle = blue; g.lineWidth = 2; g.lineJoin = g.lineCap = 'round'; g.beginPath();
      run.forEach((i, n) => { const x = X(s.t[i]), y = Y(s.avg[i]); if (!n) g.moveTo(x, y); else if (lane.bool) { g.lineTo(x, Y(s.avg[run[n - 1]])); g.lineTo(x, y); } else g.lineTo(x, y); });
      if (run.length === 1) g.lineTo(X(s.t[run[0]]) + .1, Y(s.avg[run[0]])); g.stroke(); run = [];
    };
    s.t.forEach((_, i) => { if (s.avg[i] == null) { flush(); return; } if (i === from && run.length) { const last = run.at(-1); flush(); run.push(last); } run.push(i); }); flush(); g.setLineDash([]); g.restore();
    if (view.hover != null && s.t.length) {
      const i = near(s.t, view.hover), x = X(s.t[i]); g.strokeStyle = css('--steel'); g.lineWidth = 1; g.beginPath(); g.moveTo(x, T); g.lineTo(x, h - B); g.stroke();
      if (s.avg[i] != null) { g.fillStyle = css('--card'); g.beginPath(); g.arc(x, Y(s.avg[i]), 6, 0, 7); g.fill(); g.fillStyle = blue; g.beginPath(); g.arc(x, Y(s.avg[i]), 4, 0, 7); g.fill(); }
    }
  }
  function near(a, x) { let l = 0, r = a.length - 1; while (l < r) { const m = (l + r) >> 1; if (a[m] < x) l = m + 1; else r = m; } return l && x - a[l - 1] < a[l] - x ? l - 1 : l; }
  const timeAt = (cv, e, view) => { const b = cv.getBoundingClientRect(), f = (e.clientX - b.left - 62) / (b.width - 72); return view.start + Math.min(1, Math.max(0, f)) * (view.end - view.start); };
  return { draw, near, timeAt, LEFT: 62, RIGHT: 10, AXIS: 20 };
})();
