'use strict';
/* ===== 设备图形库 =====
   每种设备一个函数，按宽高画出 SVG；会动的部分加 class：spin 转、beltMove / beltTurn 皮带走、bubble 冒泡、shake 振动、flow 流动。
   状态只切换最外层的 class（run / stop / fault / na / free），动画全在 app.css 里，刷新数据不重画图形。
   liq = 液位：高度由 DRAW.apply 按 0～1 改。 */
const DRAW = (() => {
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  let uid = 0;
  const R = (x, y, w, h, c = 'body', r = 0, more = '') => `<rect x="${x}" y="${y}" width="${Math.max(0, w)}" height="${Math.max(0, h)}" rx="${r}" class="${c}" ${more}/>`;
  const P = (d, c = 'body', more = '') => `<path d="${d}" class="${c}" ${more}/>`;
  const C = (x, y, r, c = 'body') => `<circle cx="${x}" cy="${y}" r="${r}" class="${c}"/>`;
  const E = (x, y, rx, ry, c = 'body') => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" class="${c}"/>`;
  // 转动件：外面的 g 定位，里面的 g 绕原点转
  const spin = (x, y, inner, cls = 'spin') => `<g transform="translate(${x} ${y})"><g class="${cls}">${inner}</g></g>`;
  const blades = (r, n) => Array.from({ length: n }, (_, i) => `<path transform="rotate(${i * 360 / n})" d="M0 0 C ${r * .55} ${-r * .25} ${r * .9} ${-r * .15} ${r} ${r * .12} C ${r * .7} ${r * .25} ${r * .3} ${r * .2} 0 0Z" class="blade"/>`).join('') + C(0, 0, r * .2, 'hub');
  // 罐体里的液体：clip 用罐体形状，liq 从底往上长
  const liquid = (path, w, h, top, bottom, extra = '') => {
    const id = 'c' + (++uid);
    return `<clipPath id="${id}"><path d="${path}"/></clipPath><g clip-path="url(#${id})"><rect class="liq" x="0" y="${bottom}" width="${w}" height="0" data-top="${top}" data-bottom="${bottom}"/>${extra}</g>`;
  };
  const bubbles = (w, top, bottom, n) => Array.from({ length: n }, (_, i) => `<circle class="bubble" style="animation-delay:${-(i * .37 % 2.2).toFixed(2)}s" cx="${(w * (.12 + .76 * ((i * 7) % n) / Math.max(1, n - 1))).toFixed(1)}" cy="${bottom - 6}" r="${2 + i % 3}" data-rise="${bottom - top}"/>`).join('');
  const motor = (x, y, w, h) => R(x, y, w, h, 'motor', Math.min(w, h) * .18) + [.25, .42, .59, .76].map(f => `<line x1="${x + w * f}" x2="${x + w * f}" y1="${y + h * .14}" y2="${y + h * .86}" class="fin"/>`).join('') + R(x + w * .32, y - h * .16, w * .3, h * .18, 'motor', 2);
  const legs = (w, y, h, xs) => xs.map(x => P(`M${w * x - 4} ${y}h8l4 ${h}h-16z`, 'steel')).join('');

  // 类型：[默认宽, 默认高, 画法, 能绑的状态]
  const S = {
    pump: [90, 70, (w, h) => R(w * .04, h * .88, w * .92, h * .1, 'steel', 2) + motor(w * .52, h * .4, w * .42, h * .4) + R(w * .44, h * .55, w * .1, h * .1, 'steel')
      + P(`M${w * .22} ${h * .3}V0h${w * .16}v${h * .34}`, 'body') + C(w * .26, h * .58, Math.min(w * .24, h * .3)) + C(w * .26, h * .58, Math.min(w * .17, h * .21), 'dark') + spin(w * .26, h * .58, blades(Math.min(w * .16, h * .2), 6)), 'run'],
    // 液下泵：电机在上面，长轴伸到池底的泵头；带着泵坑，能显示液位
    subpump: [100, 150, (w, h) => { const t = h * .42, b = h * .97, d = `M0 ${t}V${b}H${w}V${t}`; return P(d + 'Z', 'inside') + liquid(d + 'Z', w, h, t + 4, b) + P(d, 'shell') + P(`M${w * .5} ${h * .87}H${w * .2}V${h * .06}H0`, 'riser') + P(`M${w * .5} ${h * .87}H${w * .2}V${h * .06}H0`, 'riserIn')
      + R(w * .57, h * .26, w * .06, h * .54, 'steel') + R(w * .38, t - h * .03, w * .44, h * .035, 'steel', 2) + motor(w * .46, h * .04, w * .28, h * .22) + P(`M${w * .45} ${h * .92}V${h * .82}L${w * .53} ${h * .77}H${w * .67}L${w * .75} ${h * .82}V${h * .92}Z`, 'body') + spin(w * .6, h * .86, R(-w * .1, -h * .018, w * .2, h * .036, 'hub', 2), 'flip'); }, 'run level'],
    motor: [80, 50, (w, h) => motor(w * .18, h * .2, w * .76, h * .64) + R(0, h * .44, w * .2, h * .14, 'steel') + spin(w * .09, h * .51, R(-3, -h * .2, 6, h * .4, 'hub', 2)) + R(w * .22, h * .86, w * .68, h * .1, 'steel', 2), 'run'],
    ballmill: [200, 110, (w, h) => mill(w, h, 9), 'run'],
    sagmill: [170, 140, (w, h) => mill(w, h, 7), 'run'],
    crusher: [110, 110, (w, h) => P(`M${w * .1} 0h${w * .8}l${-w * .14} ${h * .3}h${-w * .52}z`, 'body') + R(w * .2, h * .3, w * .6, h * .42, 'body', 6) + spin(w * .38, h * .51, gear(w * .13), 'spin') + spin(w * .62, h * .51, gear(w * .13), 'spin back') + P(`M${w * .28} ${h * .72}h${w * .44}l${w * .06} ${h * .24}h${-w * .56}z`, 'steel'), 'run'],
    vscreen: [150, 80, (w, h) => `<g class="shake">` + P(`M0 ${h * .12}L${w} ${h * .4}v${h * .3}L0 ${h * .42}z`, 'body') + P(`M${w * .04} ${h * .27}L${w * .96} ${h * .55}`, 'mesh') + spin(w * .5, h * .3, C(0, 0, h * .12, 'motor') + R(-2, -h * .1, 4, h * .1, 'hub')) + `</g>` + [.15, .85].map(x => P(`M${w * x} ${h * (.5 + x * .24)}l5 4l-10 5l10 5l-10 5l5 4V${h}`, 'spring')).join(''), 'run'],
    // 振动给料机：斜的料槽，低的一头是篦条，下面两个振动电机
    feeder: [150, 100, (w, h) => `<g class="shake">` + P(`M${w * .3} ${h * .3}L${w * .96} ${h * .06}V${h * .42}L${w * .3} ${h * .66}Z`, 'body') + P(`M${w * .3} ${h * .3}L${w * .04} ${h * .5}V${h * .74}L${w * .3} ${h * .66}Z`, 'steel')
      + [0, 1, 2, 3].map(i => P(`M${w * (.27 - i * .055)} ${h * (.36 + i * .043)}L${w * (.27 - i * .055)} ${h * (.63 + i * .022)}`, 'bar')).join('') + P(`M${w * .32} ${h * .36}L${w * .94} ${h * .135}`, 'mesh')
      + `<g transform="translate(${w * .92} ${h * .07}) rotate(${-Math.atan2(h * .24, w * .66) * 180 / Math.PI}) scale(-1 1)">` + ore(0, Math.hypot(w * .62, h * .225), 0, h * .009) + `</g>` + [[.5, .5], [.7, .43]].map(([x, y]) => C(w * x, h * y, h * .13, 'motor') + spin(w * x, h * y, P(`M0 0L${-h * .09} ${h * .03}A${h * .095} ${h * .095} 0 0 1 ${h * .09} ${h * .03}Z`, 'hub'))).join('') + `</g>`
      + [[.16, .72], [.88, .46]].map(([x, y]) => P(`M${w * x} ${h * y}l5 4l-10 5l10 5l-10 5l5 4V${h * .95}`, 'spring') + R(w * x - 9, h * .94, 18, h * .06, 'steel')).join(''), 'run'],
    // 板式给料机：一块块钢板连成的履带，慢慢往低的一头走
    apronfeeder: [200, 100, (w, h) => { const a = [w * .1, h * .28], b = [w * .9, h * .6], q = h * .15, g = Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI, len = Math.hypot(b[0] - a[0], b[1] - a[1]);
      const T = track(0, len, 0, q, Math.max(4, 2 * Math.round(Math.PI * q / 10)), 7, .2, 'pans', 18);
      return `<g transform="translate(${a[0]} ${a[1]}) rotate(${g})">` + P(`M0 ${-q}H${len}A${q} ${q} 0 0 1 ${len} ${q}H0A${q} ${q} 0 0 1 0 ${-q}Z`, 'body') + T.marks
        + [.2, .4, .6, .8].map(f => C(len * f, -q * .35, q * .28, 'roller')).join('') + [0, len].map(x => turn(x, 0, T.round, gear(q * .6))).join('') + ore(0, len, -q - 3.5, h * .009, 18) + `</g>`
        + P(`M0 0H${w * .1}L${w * .2} ${h * .14}H${w * .08}Z`, 'steel') + legs(w, h * .56, h * .44, [.24]) + legs(w, h * .74, h * .26, [.72]); }, 'run'],
    conveyor: [220, 60, conveyor, 'run'],
    cyclone: [70, 130, (w, h) => R(w * .12, h * .14, w * .76, h * .26, 'body', 4) + P(`M${w * .12} ${h * .4}h${w * .76}L${w * .58} ${h * .94}h${-w * .16}z`, 'body') + R(w * .4, 0, w * .2, h * .14, 'steel') + R(0, h * .18, w * .16, h * .1, 'steel') + P(`M${w * .24} ${h * .3}c${w * .5} ${h * .04} ${w * .5} ${h * .1} ${w * .04} ${h * .12}c${w * .42} ${h * .02} ${w * .4} ${h * .1} ${w * .06} ${h * .12}c${w * .3} ${h * .03} ${w * .26} ${h * .08} ${w * .1} ${h * .12}`, 'swirl flow') + R(w * .43, h * .94, w * .14, h * .06, 'dark'), 'run'],
    flotation: [150, 120, (w, h) => { const t = h * .3, b = h * .94, d = `M0 ${t}H${w}V${h * .72}L${w * .86} ${b}H${w * .14}L0 ${h * .72}Z`; return P(d, 'inside') + liquid(d, w, h, t + 4, b, bubbles(w, t, b, 11) + P(`M0 ${t + 8}q${w * .05} -9 ${w * .1} 0` + `t${w * .1} 0`.repeat(9) + `V${t}H0Z`, 'froth')) + P(d, 'shell') + R(w * .48, h * .18, w * .04, h * .56, 'steel') + spin(w * .5, h * .76, R(-w * .15, -h * .035, w * .3, h * .07, 'hub', 3), 'flip') + motor(w * .4, h * .02, w * .2, h * .17); }, 'run level'],
    // 方形浮选槽：两边是直的，几台挨着放就连成一排
    flotbox: [100, 130, (w, h) => { const t = h * .34, b = h * .97, d = `M0 ${t}H${w}V${b}H0Z`; return P(d, 'inside') + liquid(d, w, h, t + 4, b, bubbles(w, t, b, 8) + P(`M0 ${t + 8}q${w * .05} -9 ${w * .1} 0` + `t${w * .1} 0`.repeat(9) + `V${t}H0Z`, 'froth')) + P(d, 'shell') + [.44, .53].map(y => R(0, h * y, w, h * .035, 'steel')).join('')
      + R(w * .475, h * .2, w * .05, h * .6, 'steel') + spin(w * .5, h * .82, R(-w * .2, -h * .035, w * .4, h * .07, 'hub', 3), 'flip') + P(`M${w * .38} ${h * .33}L${w * .45} ${h * .17}H${w * .55}L${w * .62} ${h * .33}Z`, 'motor') + motor(w * .4, h * .03, w * .2, h * .14); }, 'run level'],
    // 圆形浮选机：上面一圈泡沫槽，电机在旁边用皮带带动中间的轴
    flottank: [120, 150, (w, h) => { const t = h * .27, y = h * .5, b = h * .95, x = w * .13, d = `M${x} ${t}H${w - x}V${b}Q${w / 2} ${h * 1.01} ${x} ${b}Z`; return P(d, 'inside') + liquid(d, w, h, t + 5, h * .98, bubbles(w, t, b, 9) + P(`M0 ${t + 9}q${w * .05} -9 ${w * .1} 0` + `t${w * .1} 0`.repeat(9) + `V${t}H0Z`, 'froth')) + P(d, 'shell')
      + P(`M0 ${t}H${x}V${y}L0 ${h * .43}Z`, 'body') + P(`M${w} ${t}H${w - x}V${y}L${w} ${h * .43}Z`, 'body') + R(0, t - h * .02, w, h * .035, 'steel', 2)
      + R(w * .48, h * .1, w * .04, h * .7, 'steel') + spin(w * .5, h * .82, R(-w * .17, -h * .035, w * .34, h * .07, 'hub', 3), 'flip') + P(`M${w * .43} ${t - h * .02}L${w * .47} ${h * .13}H${w * .53}L${w * .57} ${t - h * .02}Z`, 'motor') + R(w * .18, h * .06, w * .39, h * .05, 'motor', 3) + motor(w * .16, h * .115, w * .15, h * .135); }, 'run level'],
    mixer: [100, 130, (w, h) => { const t = h * .24, b = h * .94, d = `M0 ${t}H${w}V${h * .84}Q${w / 2} ${b + h * .06} 0 ${h * .84}Z`; return P(d, 'inside') + liquid(d, w, h, t + 4, b) + P(d, 'shell') + R(w * .47, h * .16, w * .06, h * .62, 'steel') + spin(w * .5, h * .78, R(-w * .28, -h * .03, w * .56, h * .06, 'hub', 3), 'flip') + motor(w * .33, h * .02, w * .34, h * .15); }, 'run level'],
    thickener: [240, 110, (w, h) => { const t = h * .28, b = h * .86, d = `M0 ${t}H${w}V${h * .52}L${w * .55} ${b}H${w * .45}L0 ${h * .52}Z`; return P(d, 'inside') + liquid(d, w, h, t + 3, b) + P(d, 'shell') + R(0, h * .16, w, h * .04, 'steel') + motor(w * .44, h * .01, w * .12, h * .14) + R(w * .49, h * .16, w * .02, h * .6, 'steel') + spin(w * .5, h * .56, P(`M${-w * .4} ${-h * .1}L0 ${h * .14}L${w * .4} ${-h * .1}`, 'rake'), 'flip') + R(w * .47, b, w * .06, h * .14, 'steel'); }, 'run level'],
    tank: [90, 120, (w, h) => { const d = `M0 ${h * .12}Q${w / 2} ${-h * .08} ${w} ${h * .12}V${h * .92}Q${w / 2} ${h * 1.06} 0 ${h * .92}Z`; return P(d, 'inside') + liquid(d, w, h, h * .08, h * .98) + P(d, 'shell') + P(`M${w * .16} ${h * .18}V${h * .86}`, 'shine'); }, 'level'],
    sump: [100, 80, (w, h) => { const d = `M0 0H${w}L${w * .8} ${h}H${w * .2}Z`; return P(d, 'inside') + liquid(d, w, h, 4, h) + P(d, 'shell'); }, 'level'],
    bin: [100, 130, (w, h) => { const d = `M0 0H${w}V${h * .6}L${w * .6} ${h}H${w * .4}L0 ${h * .6}Z`, id = 'g' + (++uid); return `<pattern id="${id}" width="14" height="12" patternUnits="userSpaceOnUse"><path d="M1 8l4-6 5 2 3 6-6 2z" class="rock"/></pattern>` + P(d, 'inside') + liquid(d, w, h, 4, h).replace('class="liq"', `class="liq solid" style="fill:url(#${id})"`) + P(d, 'shell'); }, 'level'],
    // 矿仓（料堆）：一排物料计各量一处高度，连起来就是料堆的坡面。会变的部分（料堆、读数）由 heap 画
    orebin: [360, 260, (w, h) => pile(w, h, 25) + heap(w, h, { high: 1, slope: 2, drop: 25, probes: [.6, .5, .24, .1].map((f, i) => ({ u: (i + .5) / 4, f })) }), 'run'],
    fan: [90, 90, (w, h) => { const r = Math.min(w, h) * .4; return R(w * .5, h * .04, w * .5, h * .24, 'body') + C(w * .46, h * .48, r) + C(w * .46, h * .48, r * .78, 'dark') + spin(w * .46, h * .48, blades(r * .74, 7)) + R(w * .14, h * .9, w * .64, h * .1, 'steel', 2); }, 'run'],
    compressor: [140, 80, (w, h) => R(0, h * .5, w * .7, h * .38, 'body', h * .18) + motor(w * .66, h * .16, w * .3, h * .34) + R(w * .12, h * .1, w * .34, h * .42, 'body', 5) + C(w * .29, h * .3, h * .17, 'dark') + spin(w * .29, h * .3, blades(h * .15, 5)) + legs(w, h * .86, h * .14, [.12, .58]), 'run'],
    filterpress: [220, 90, (w, h) => R(0, h * .1, w * .09, h * .74, 'body', 3) + R(w * .91, h * .1, w * .09, h * .74, 'body', 3) + R(w * .09, h * .2, w * .82, h * .06, 'steel') + `<g class="press">` + Array.from({ length: 13 }, (_, i) => R(w * (.1 + i * .058), h * .16, w * .045, h * .6, i % 2 ? 'plate alt' : 'plate', 2)).join('') + `</g>` + R(w * .855, h * .4, w * .06, h * .12, 'steel') + legs(w, h * .84, h * .16, [.05, .95]), 'run'],
    valve: [50, 50, (w, h) => P(`M0 ${h * .36}L${w} ${h * .9}V${h * .36}L0 ${h * .9}Z`, 'body indicator') + R(w * .47, h * .16, w * .06, h * .48, 'steel') + R(w * .22, h * .04, w * .56, h * .14, 'motor', 3), 'run'],
    // 三种带执行机构的阀：电动（圆壳写 M）、气动（膜头加气管）、闸板（开了闸板升上去）
    motorvalve: [50, 64, (w, h) => bow(w, h) + R(w * .47, h * .36, w * .06, h * .34, 'steel') + R(w * .2, h * .04, w * .6, h * .34, 'motor', h * .08) + `<text class="valveM" x="${w / 2}" y="${h * .22}" text-anchor="middle" dominant-baseline="central" style="font-size:${(h * .25).toFixed(1)}px">M</text>`, 'run'],
    airvalve: [50, 64, (w, h) => bow(w, h) + R(w * .47, h * .3, w * .06, h * .4, 'steel') + P(`M${w * .16} ${h * .26}A${w * .34} ${h * .24} 0 0 1 ${w * .84} ${h * .26}Z`, 'motor') + R(w * .12, h * .25, w * .76, h * .07, 'steel', 2) + P(`M${w * .84} ${h * .19}H${w * .98}V${h * .4}`, 'airline'), 'run'],
    gatevalve: [50, 84, (w, h) => R(w * .47, h * .03, w * .06, h * .3, 'steel') + R(w * .24, 0, w * .52, h * .06, 'motor', 2) + `<g class="gate" style="--up:${(-h * .27).toFixed(1)}px">` + R(w * .3, h * .56, w * .4, h * .38, 'plate alt', 2) + `</g>` + P(`M${w * .24} ${h * .54}V${h * .16}H${w * .76}V${h * .54}`, 'yoke') + R(0, h * .54, w * .16, h * .42, 'steel', 2) + R(w * .84, h * .54, w * .16, h * .42, 'steel', 2) + P(`M${w * .16} ${h * .54}H${w * .84}V${h * .62}H${w * .16}ZM${w * .16} ${h * .88}H${w * .84}V${h * .96}H${w * .16}Z`, 'body indicator'), 'run'],
    // 仪表：没有运行状态，读数写在旁边。流量计装在竖管上时转 90 度
    flowmeter: [70, 56, (w, h) => R(w * .12, h * .46, w * .76, h * .44, 'body') + R(0, h * .38, w * .13, h * .6, 'steel', 2) + R(w * .87, h * .38, w * .13, h * .6, 'steel', 2) + R(w * .44, h * .28, w * .12, h * .2, 'steel') + R(w * .28, h * .02, w * .44, h * .28, 'instr', 4) + R(w * .37, h * .08, w * .26, h * .15, 'dark', 1) + P(`M${w * .3} ${h * .68}h${w * .36}m${-w * .1} ${-h * .09}l${w * .1} ${h * .09}l${-w * .1} ${h * .09}`, 'mark'), ''],
    transmitter: [44, 70, (w, h) => { const r = Math.min(w * .42, h * .27); return R(w * .43, h * .5, w * .14, h * .24, 'steel') + P(`M${w * .3} ${h * .72}h${w * .4}l${w * .06} ${h * .06}l${-w * .06} ${h * .06}h${-w * .4}l${-w * .06} ${-h * .06}z`, 'steel') + R(w * .42, h * .84, w * .16, h * .16, 'steel') + C(w / 2, h * .29, r, 'instr') + C(w / 2, h * .29, r * .72, 'dial') + R(w / 2 - r * .46, h * .29 - r * .28, r * .92, r * .5, 'dark', 1); }, ''],
    lamp: [30, 30, (w, h) => C(w / 2, h / 2, Math.min(w, h) * .46, 'steel') + C(w / 2, h / 2, Math.min(w, h) * .36, 'indicator bulb'), 'run'],
    value: [110, 34, (w, h) => R(0, 0, w, h, 'readout', 5), ''],
    text: [140, 30, () => '', ''],
    // 参数按钮：点了弹出数据面板（panel.js）
    button: [110, 34, (w, h) => R(0, 0, w, h, 'pbtn', 6), ''],
    frame: [320, 220, (w, h) => R(0, 0, w, h, 'frame', 8), ''],
    // 导入底图上的元素：图形在底图里，这里只画液位和写不进去的数值
    html: [60, 30, (w, h) => `<rect class="liq htmlLiq" x="0" y="${h}" width="${w}" height="0" data-top="0" data-bottom="${h}"/>`, 'run level'],
  };
  function mill(w, h, n) {
    const y = h * .1, bh = h * .66, x = w * .2, bw = w * .6, id = 'c' + (++uid);
    // 筒体：竖的衬板条纹往下滚，看起来像在转
    return P(`M${x} ${y}L${w * .08} ${y + bh * .3}v${bh * .4}L${x} ${y + bh}z`, 'body') + P(`M${x + bw} ${y}L${w * .92} ${y + bh * .3}v${bh * .4}L${x + bw} ${y + bh}z`, 'body') + R(0, y + bh * .38, w * .09, bh * .24, 'steel') + R(w * .91, y + bh * .38, w * .09, bh * .24, 'steel')
      + `<clipPath id="${id}"><rect x="${x}" y="${y}" width="${bw}" height="${bh}" rx="4"/></clipPath>` + R(x, y, bw, bh, 'body', 4) + `<g clip-path="url(#${id})"><g class="roll" style="--roll:${bh / 5}px">` + Array.from({ length: 7 }, (_, i) => `<line x1="${x}" x2="${x + bw}" y1="${y + (i - 1) * bh / 5}" y2="${y + (i - 1) * bh / 5}" class="liner"/>` + Array.from({ length: n }, (_, k) => C(x + bw * (k + .5) / n, y + (i - .5) * bh / 5, 1.8, 'bolt')).join('')).join('') + `</g></g>`
      + R(x + bw * .84, y - h * .05, bw * .1, bh + h * .1, 'gear', 2) + legs(w, h * .74, h * .26, [.05, .95]) + motor(w * .62, h * .8, w * .2, h * .18);
  }
  const bow = (w, h) => P(`M0 ${h * .5}L${w} ${h * .95}V${h * .5}L0 ${h * .95}Z`, 'body indicator');
  function gear(r) { return Array.from({ length: 8 }, (_, i) => `<rect transform="rotate(${i * 45})" x="${-r * .18}" y="${-r * 1.15}" width="${r * .36}" height="${r * .4}" class="blade"/>`).join('') + C(0, 0, r * .85, 'blade') + C(0, 0, r * .3, 'hub'); }

  /* ===== 输送类（皮带、板式给料机、振动给料机）=====
     带面、矿石、滚筒按同一个带速走，每样都正好走完自己的一个循环才重来，所以看不出接头：
     带面记号在直段平移一个间距、在两头跟着滚筒转（一圈 M 个，直段正好整数个，交接处对得上）；滚筒一圈的时间 = 间距时间 × M，
     必须是整倍数，各自四舍五入的话跑一两个小时就错开了；矿石是重复的花样，每次走一个花样的长度，两头用斜坡裁掉。
     只用 transform 动画：改 stroke-dashoffset 要主线程逐帧重绘，皮带多的画面占用会翻倍。反向运行只加 rev 这个 class。 */
  const fx = n => +n.toFixed(2), SPEED = 30, time = (d, v = SPEED) => Math.round(d / v * 1000), ms = n => `animation-duration:${n}ms`;
  const turn = (x, y, n, inner) => `<g transform="translate(${fx(x)} ${fx(y)})"><g class="beltTurn" style="${ms(n)}">${inner}</g></g>`;
  /** 绕着两个滚筒走的一圈记号。a、b = 两个滚筒的圆心，r = 带子的半径，m = 一圈至少几个（双数），duty = 记号占间距多少 */
  function track(a, b, y, r, m, thick, duty, cls, v) {
    const id = 'c' + (++uid), len = b - a, fit = n => { const g = 2 * Math.PI * r / n; return len / Math.max(1, Math.round(len / g)) / g; };
    const M = [0, 2, 4, 6].map(n => m + n).find(n => Math.abs(fit(n) - 1) < .08) || m + 8, arc = 2 * Math.PI * r / M, gap = arc * fit(M), beat = time(arc, v); // 短的把记号排密些，直段和滚筒上的速度才接近
    const dash = g => `style="stroke-width:${fx(thick)};stroke-dasharray:${g * duty} ${g * (1 - duty)}"`, line = `<g class="beltMove" style="--go:${gap}px;${ms(beat)}">` + P(`M${a - gap} ${y - r}h${len + gap}`, cls, dash(gap)) + `</g>`;
    return { round: beat * M, marks: `<clipPath id="${id}s"><rect x="${a}" y="${y - 2 * r}" width="${len}" height="${4 * r}"/></clipPath><clipPath id="${id}e"><path d="M${a} ${y - 2 * r}V${y + 2 * r}H${a - 2 * r}V${y - 2 * r}ZM${b} ${y - 2 * r}V${y + 2 * r}H${b + 2 * r}V${y - 2 * r}Z"/></clipPath>`
      + `<g clip-path="url(#${id}s)">${line}<g transform="rotate(180 ${(a + b) / 2} ${y})">${line}</g></g><g clip-path="url(#${id}e)">` + [a, b].map(x => turn(x, y, beat * M, P(`M0 ${-r}A${r} ${r} 0 0 1 0 ${r}A${r} ${r} 0 0 1 0 ${-r}`, cls, dash(arc)))).join('') + `</g>` };
  }
  /** 一层往右走的矿石，底边在 y。一个花样 = 8 段（上沿起伏 + 石块），只画一次，其余用 <use> 引用；头尾两段一样高，接得上 */
  function ore(a, b, y, k, v) {
    const id = 'c' + (++uid), step = 9 * k, tall = 10 * k, H = [.6, .86, .7, 1, .78, .92, .64, .82], P0 = fx(step * H.length), len = b - a, s = Math.min(tall * 1.6, len / 2);
    let bed = `M0 0V${fx(-tall * H[0])}`, rocks = '';
    for (let i = 0; i < 8; i++) {
      const x = i * step, c = H[i], d = H[(i + 1) % 8], z = k * (1 + (i * 3 % 8) / 12), cy = -tall * c * (i % 2 ? .62 : .38);
      bed += `Q${fx(x + step * .35)} ${fx(-tall * Math.max(c, d) * 1.08)} ${fx(x + step)} ${fx(-tall * d)}`;
      rocks += `M${fx(x + step * .15)} ${fx(cy + z)}l${fx(z)} ${fx(-3 * z)}l${fx(2.6 * z)} ${fx(-.6 * z)}l${fx(1.8 * z)} ${fx(2.4 * z)}l${fx(-1.6 * z)} ${fx(1.8 * z)}Z`;
    }
    const more = Array.from({ length: Math.ceil(len / P0) }, (_, i) => `<use href="#${id}o" x="${fx((i + 1) * P0)}"/>`).join('');
    return `<clipPath id="${id}"><path d="M${a} ${y}L${a + s} ${y - tall * 1.4}H${b - s}L${b} ${y}Z"/></clipPath><g class="beltOre" clip-path="url(#${id})"><g transform="translate(${a - P0} ${y})"><g class="beltMove" style="--go:${P0}px;${ms(time(P0, v))}"><g id="${id}o">`
      + P(bed + `h${fx(.6 * k)}V0Z`, 'beltBed') /* 多画一点压住下一段，不露缝 */ + P(rocks, 'rock') + `</g>${more}</g></g></g>`;
  }
  const beltSize = (w, h) => { const r = Math.min(h * .22, w * .22), k = r / 13.2, t = Math.max(1.5, 4 * k); return { r, k, t, a: r + t / 2, b: w - r - t / 2, y: h * .5 }; };
  function conveyor(w, h, stand = true) {
    const { r, k, t, a, b, y } = beltSize(w, h), len = b - a, T = track(a, b, y, r, 4, t * .4, .3, 'beltMark');
    const drum = C(0, 0, r - t / 2, 'roller') + [0, 120, 240].map(d => `<circle transform="rotate(${d})" cx="0" cy="${fx(-r * .48)}" r="${fx(r * .17)}" class="hub"/>`).join('') + C(0, 0, r * .16, 'hub');
    const q = r * .28, n = Math.min(6, Math.max(1, Math.round(len / (40 * k)) - 1)), idler = C(0, 0, q, 'roller') + R(fx(-q * .2), fx(-q * .8), fx(q * .4), fx(q * 1.6), 'hub');
    return (stand ? legs(w, y, h * .5, [.14, .86]) : '') + R(a, fx(y - r * .1), len, fx(r * .5), 'body', 1) + Array.from({ length: n }, (_, i) => turn(a + len * (i + 1) / (n + 1), y - r + t / 2 + q, time(2 * Math.PI * q), idler)).join('') + turn(a, y, T.round, drum) + turn(b, y, T.round, drum)
      + P(`M${a} ${y - r}H${b}A${r} ${r} 0 0 1 ${b} ${y + r}H${a}A${r} ${r} 0 0 1 ${a} ${y - r}Z`, 'beltLoop', `style="stroke-width:${fx(t)}"`) + T.marks + ore(a, b, y - r - t / 2, k);
  }

  /* ===== 矿仓（料堆）=====
     料面（surface）是一条平滑曲线，必过每支物料计的实测高度，落料口下面再鼓起一个估算的峰。只有物料计的圆点是实测，其余都是估的。
     没有数的那一支，它管的那一段画斜线，不拿旁边的数去补，也不当成空的。
     横向一律按仓宽的 0～1 算，高度按满仓的 0～1 算，坡度 = tan(安息角) × 仓宽 / 满仓高度，不能拿像素算角度。 */
  const pileBox = (w, h) => ({ l: 3, r: w - 3, top: h * .13, bottom: h * .8, full: h * .22 }); // full = 量程顶在哪一高度，上面留一点空
  const chuteAt = (w, h, drop) => { const { l, r } = pileBox(w, h); return `translate(${fx(l + (r - l) * drop / 100)} 0)`; };
  /** 不变的部分：仓体、落料口（编辑时能左右拖，apply 只改它的位置）、落下来的矿石（接了运行信号并且在运行才看得见） */
  function pile(w, h, drop) {
    const { l, r, top, bottom } = pileBox(w, h), k = Math.min(w / 360, h / 260), id = 'c' + (++uid), gap = 26 * k, q = 13 * k;
    const stones = [[-5, 3, 4], [4, 9, 3.2], [-1, 16, 4.6], [6, 21, 3]].map(([a, b, z]) => P(`M${fx((a - z) * k)} ${fx(b * k)}l${fx(z * .8 * k)} ${fx(-z * k)}l${fx(z * k)} ${fx(z * .4 * k)}l${fx(z * .3 * k)} ${fx(z * k)}l${fx(-z * k)} ${fx(z * .7 * k)}Z`, 'rock')).join('');
    return P(`M${l} ${top}H${r}V${bottom}H${l}Z`, 'inside') + P(`M${l} ${top}V${bottom}H${r}V${top}`, 'shell') + R(0, top - h * .02, w, h * .025, 'steel', 1)
      + `<g class="chute" transform="${chuteAt(w, h, drop)}"><clipPath id="${id}"><rect x="${-q * 2}" y="${top}" width="${q * 4}" height="${bottom - top}"/></clipPath><g class="beltOre" clip-path="url(#${id})"><g transform="translate(0 ${top})"><g class="pileFall" style="--go:${fx(gap)}px;${ms(time(gap, 90 * k))}">`
      + Array.from({ length: Math.ceil((bottom - top) / gap) + 1 }, (_, i) => `<g transform="translate(0 ${fx((i - 1) * gap)})">${stones}</g>`).join('') + `</g></g></g>`
      + P(`M${fx(-q * 1.7)} 0H${fx(q * 1.7)}L${fx(q)} ${fx(top * .6)}V${fx(top + 4 * k)}H${fx(-q)}V${fx(top * .6)}Z`, 'body') + P(`M${fx(-q)} ${fx(top * .3)}l${fx(q * .5)} ${fx(-q * .35)}v${fx(q * .7)}zM${fx(q)} ${fx(top * .3)}l${fx(-q * .5)} ${fx(-q * .35)}v${fx(q * .7)}z`, 'hub chuteGrip') + `</g>`;
  }
  /** 料面：一段段连着的 [{from, to, at(u) → 高度}]，没有数的那一段空着。a = [{u: 位置 0～1, f: 高度 0～1 或 null}]（从左到右），wall = 两头仓壁处的高度，x = 落料口，s = 坡度。
      过每支实测点的平滑曲线用单调三次插值：两支之间不会凭空高出或低过它们。落料口下面再叠一个圆顶的峰，到旁边的实测点正好收成 0：
      最高只能到「按坡度盖不过旁边实测点」为止，取一半——刚开始下料、已经在出料时都没有那么高。旁边是空的就不造峰 */
  function surface(a, wall, x, s) {
    const n = a.length, edge = i => i === 0 ? 0 : i === n ? 1 : (a[i - 1].u + a[i].u) / 2, runs = [];
    for (let i = 0; i < n; i++) {
      if (a[i].f == null) continue;
      let j = i; while (j + 1 < n && a[j + 1].f != null) j++;
      const P_ = [[edge(i), i ? a[i].f : wall[0]], ...a.slice(i, j + 1).map(p => [p.u, p.f, 1]), [edge(j + 1), j < n - 1 ? a[j].f : wall[1]]].filter((p, k, all) => p[2] || Math.abs(p[0] - all[k ? k - 1 : 1][0]) > 1e-6); // 第三项 = 实测点
      const last = P_.length - 1, d = P_.slice(1).map((p, k) => (p[1] - P_[k][1]) / (p[0] - P_[k][0]));
      const m = P_.map((_, k) => k === 0 ? d[0] ?? 0 : k === last ? d[last - 1] : d[k - 1] * d[k] <= 0 ? 0 : 2 * d[k - 1] * d[k] / (d[k - 1] + d[k]));
      const base = u => { let k = 0; while (k < last - 1 && u > P_[k + 1][0]) k++; if (!last) return P_[0][1]; const [x0, y0] = P_[k], [x1, y1] = P_[k + 1], w = x1 - x0, t = Math.min(1, Math.max(0, (u - x0) / w)), q = t * t, c = q * t; return (2 * c - 3 * q + 1) * y0 + (c - 2 * q + t) * w * m[k] + (3 * q - 2 * c) * y1 + (c - q) * w * m[k + 1]; };
      let up = 0, tip = 0, L = 0, R_ = 0; const from = edge(i), to = edge(j + 1);
      if (x > from && x < to) {
        const A = P_.findLast(p => p[2] && p[0] <= x), B = P_.find(p => p[2] && p[0] > x), near = [A, B].filter(Boolean), y = base(x);
        up = Math.min(1 - y, .5 * Math.min(Math.min(...near.map(p => p[1] + s * Math.abs(x - p[0]))) - y, Math.max(...near.map(p => p[1]))));
        if (up > .004) { tip = y + up; const foot = 1.6 * up / s; L = A ? Math.min(foot, x - A[0]) : foot; R_ = B ? Math.min(foot, B[0] - x) : foot; }
      }
      runs.push({ from, to, marks: [...P_.map(p => p[0]), ...(L || R_ ? [x] : [])], at: u => { const w = u < x ? L : R_, t = w > 0 ? Math.abs(u - x) / w : 1; const y = base(u); return Math.min(1, Math.max(0, y + (t < 1 ? Math.max(0, tip - y) * (1 - t * t) ** 2 : 0))); } }); // 往峰顶的高度靠，不是直接加上去：坡陡时直接加，峰会偏到坡上
      i = j;
    }
    return runs;
  }
  /** 矿石：大小、颜色不一的石块。每次画出来都一样（固定的随机数），刷新读数时石头不会乱跳 */
  const dice = seed => () => { seed = seed * 16807 % 2147483647; return seed / 2147483647; };
  const stone = (x, y, r, rnd) => { const n = 5 + Math.floor(rnd() * 3), a0 = rnd() * 6.3; return 'M' + Array.from({ length: n }, (_, i) => { const a = a0 + i / n * 6.283, q = r * (.75 + rnd() * .35); return `${(x + Math.cos(a) * q).toFixed(1)} ${(y + Math.sin(a) * q * .82).toFixed(1)}`; }).join('L') + 'Z'; };
  const TONES = ['ore1', 'ore2', 'ore3'], ORE = [110, 84], oreTile = (() => { // 一块 110×84 的花样，四边接得上
    const rnd = dice(20261), d = ['', '', ''], [w, h] = ORE;
    for (let r = 0; r < 9; r++) for (let c = 0; c < 11; c++) {
      const x = (c + .5 * (r % 2) + rnd() * .6) * 10, y = (r + rnd() * .6) * h / 9, z = 3.2 + rnd() ** 2 * 5, tone = Math.floor(rnd() * 3), seed = 1 + Math.floor(rnd() * 1e6);
      for (const dx of [-w, 0, w]) for (const dy of [-h, 0, h]) if (x + dx > -z && x + dx < w + z && y + dy > -z && y + dy < h + z) d[tone] += stone(x + dx, y + dy, z, dice(seed));
    }
    return R(0, 0, w, h, 'beltBed') + d.map((p, i) => P(p, TONES[i])).join('');
  })();
  const wide = s => [...String(s)].reduce((n, c) => n + (c > '\u2e80' ? 1 : .6), 0);
  /** 会变的部分。d = {high 满仓高度, slope 坡度, drop 落料口 %, unit, size 字号, empty 没有物料计时写的字, probes:[{u, f: 0～1 或 null（没有数）, name, text, cls}]} */
  function heap(w, h, d) {
    const { l, r, top, bottom, full } = pileBox(w, h), W = r - l, a = d.probes.map(p => ({ ...p, f: p.f == null ? null : Math.min(1, Math.max(0, p.f)) })), n = a.length, X = u => fx(l + W * u), Y = f => fx(bottom - (bottom - full) * f), id = 'h' + (++uid), size = d.size || 13;
    for (let i = 1; i < n; i++) a[i].u = Math.max(a[i].u, a[i - 1].u + .001);
    const edge = i => i === 0 ? 0 : i === n ? 1 : (a[i - 1].u + a[i].u) / 2;
    // 靠仓壁的一头照旁边那一段的坡度往下落，最陡到安息角；旁边是没有数的，就平着画到那一段的边上
    const toWall = (k, near, u) => { const p = a[k], q = a[near]; return !p || p.f == null ? null : !q || q.f == null ? p.f : Math.max(0, p.f - Math.min(d.slope, Math.abs(p.f - q.f) / Math.abs(p.u - q.u)) * Math.abs(p.u - u)); }, wall = [toWall(0, 1, 0), toWall(n - 1, n - 2, 1)];
    let area = '', line = '', none = '', out = ''; const loose = ['', '', ''], z = Math.min(w / 360, h / 260);
    a.forEach((p, i) => { if (p.f == null) none += `<rect x="${X(edge(i))}" y="${full}" width="${fx(W * (edge(i + 1) - edge(i)))}" height="${fx(bottom - full)}" fill="url(#${id}n)"/>`; });
    for (const run of n ? surface(a, wall, d.drop / 100, d.slope) : []) {
      const steps = Math.max(2, Math.ceil((run.to - run.from) * W / 3)), at = [...new Set([...Array.from({ length: steps + 1 }, (_, i) => run.from + (run.to - run.from) * i / steps), ...run.marks])].sort((p, q) => p - q), top_ = at.map(u => `${X(u)} ${Y(run.at(u))}`).join('L');
      area += `M${X(run.from)} ${bottom}L${top_}L${X(run.to)} ${bottom}Z`; line += 'M' + top_;
      // 表面散落的石块；料很薄的地方不放，空仓要看着是空的
      for (let i = Math.ceil(run.from * W / (6 * z)); i < run.to * W / (6 * z); i++) { const rnd = dice(i * 7919 + 13), r = (1.8 + rnd() * 2.2) * z, u = (i + rnd() * .7) * 6 * z / W, y = (bottom - full) * run.at(Math.min(u, run.to)); if (u - r / W > run.from && u + r / W < run.to && y > 3 * r) loose[Math.floor(rnd() * 3)] += stone(l + W * u, bottom - y + r * .35, r, rnd); }
    }
    out += `<pattern id="${id}" width="${ORE[0]}" height="${ORE[1]}" patternUnits="userSpaceOnUse">${oreTile}</pattern><linearGradient id="${id}s" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="${full}" y2="${bottom}"><stop offset="0" stop-color="#fff" stop-opacity=".1"/><stop offset="1" stop-color="#1c140a" stop-opacity=".38"/></linearGradient><pattern id="${id}n" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0 0V8" class="pileNone"/></pattern>`
      + none + (area && `<path d="${area}" fill="url(#${id})"/><path d="${area}" fill="url(#${id}s)"/><path d="${line}" class="pileTop"/>` + loose.map((p, i) => p && P(p, TONES[i])).join(''));
    for (const f of [0, 1 / 3, 2 / 3, 1]) out += P(`M${r} ${Y(f)}h${-(f === 1 ? W : 7)}`, f === 1 ? 'pileTick full' : 'pileTick') + (d.unit == null ? '' : `<text class="pileScale" x="${r - 10}" y="${Y(f) - (f === 1 ? 6 : f ? 0 : 6)}" text-anchor="end" dominant-baseline="central">${esc(+(d.high * f).toFixed(d.high < 3 ? 2 : 1))}${f === 1 && d.unit ? ' ' + esc(d.unit) : ''}</text>`);
    const col = W / Math.max(1, n), bw = Math.min(col - Math.min(8, col * .15), size * 6.4), bh = fx(h * .095), by = fx(h * .895), q = Math.min(6, W / Math.max(4, n) * .16);
    const fit = (s, z, room) => `style="font-size:${fx(Math.max(3, Math.min(z, room / Math.max(1, wide(s)))))}px"`;
    a.forEach((p, i) => { // 物料计画在它的位置上；读数一格一格等距排，位置挨得近也不压在一起，用细线连过去
      const x = X(p.u), at = fx(l + col * (i + .5));
      if (p.f != null) out += P(`M${x} ${fx(top + h * .04)}V${Y(p.f)}`, 'pileBeam') + C(x, Y(p.f), 3, 'pileDot');
      out += R(fx(x - q), fx(top - h * .035), fx(q * 2), fx(h * .045), 'instr', 1) + P(`M${fx(x - q * .6)} ${fx(top + h * .01)}h${fx(q * 1.2)}l${fx(q * .5)} ${fx(h * .03)}h${fx(-q * 2.2)}Z`, 'instr');
      if (p.text == null) return;
      if (Math.abs(x - at) > 2) out += P(`M${x} ${fx(bottom)}L${at} ${fx(h * .828)}`, 'pileBeam');
      out += `<text class="cap" x="${at}" y="${fx(h * .85)}" text-anchor="middle" dominant-baseline="central" ${fit(p.name, size - 1, col - 4)}>${esc(p.name)}</text><g class="pileVal ${p.cls || ''}">` + R(fx(at - bw / 2), by, fx(bw), bh, 'readout', 4) + `<text class="num" x="${at}" y="${fx(by + bh / 2)}" text-anchor="middle" dominant-baseline="central" ${fit(p.text, Math.min(size + 1, bh * .75), bw * .88)}>${esc(p.text)}</text></g>`;
    });
    if (!n && d.empty) out += `<text class="pileEmpty" x="${w / 2}" y="${fx((full + bottom) / 2)}" text-anchor="middle" dominant-baseline="central" ${fit(d.empty, size + 1, W - 16)}>${esc(d.empty)}</text>`;
    return out;
  }

  /* ===== 角度 =====
     全厂只用这几档，画面才整齐：皮带只有一种坡度 ±15°，其他设备横平竖直（给料机本身就带坡度）。旧画面里别的角度照原样画，改了才换成档位。
     neat = 按新排法画：皮带的支腿保持竖直、落在同一条地面线上，名称和读数让到转过以后的图形下面。只有点了角度按钮才有，旧画面不变样。 */
  const TILT = 15, angles = type => type === 'conveyor' ? [0, -TILT, TILT, -90, 90] : ['text', 'frame', 'value', 'button', 'html', 'orebin'].includes(type) ? [0] /* 不用转；旧画面里转过的还能转回来 */ : [0, 90, 180, -90];
  const lean = it => { const a = (it.rot || 0) * Math.PI / 180; return [Math.sin(a), Math.cos(a)]; };
  const foot = it => { if (!it.neat || !it.rot) return it.h; const [s, c] = lean(it); return it.h / 2 + (Math.abs(it.w * s) + Math.abs(it.h * c)) / 2; };
  const sloped = it => !!it.neat && it.type === 'conveyor' && !!it.rot && Math.abs(lean(it)[0]) < .8; // 有竖直支腿的斜皮带
  /** 倾斜皮带的支腿：长的多放几条 */
  function trestle(it) {
    const { w, h } = it, [s, c] = lean(it), { r } = beltSize(w, h), n = Math.min(6, Math.max(2, Math.round(w / 200) + 1)), ground = foot(it);
    return Array.from({ length: n }, (_, i) => { const d = w * (-.36 + .72 * i / (n - 1)), x = fx(w / 2 + d * c), y = fx(h / 2 + d * s), b = Math.min(8, 4 + (ground - y) * .06); return P(`M${x - 4} ${y}h8L${fx(x + b)} ${fx(ground)}H${fx(x - b)}Z`, 'steel'); }).join('');
  }
  // 能反向运行的：有转动件或带面的。上下搅的（搅拌槽、浮选机）看不出方向，不列
  const REV = ['pump', 'motor', 'ballmill', 'sagmill', 'crusher', 'vscreen', 'feeder', 'apronfeeder', 'conveyor', 'fan', 'compressor'], turns = type => REV.includes(type) || !!added.get(type)?.turns;

  const OWN = Object.keys(S).filter(k => k !== 'html'), added = new Map(); // added：部件库里的，type → {active, open}
  /** 部件库（parts.js）登记进来，之后和自带的一样用。库里没有的部件画一个问号，画面上不会悄悄少一台 */
  const MISSING = [100, 80, (w, h) => R(0, 0, w, h, 'partGone', 6) + `<text x="${w / 2}" y="${h / 2}" text-anchor="middle" dominant-baseline="central" class="pText" style="font-size:${h * .4}px">?</text>`, 'run level value'];
  const of = type => S[type] || (/^part_/.test(type) ? MISSING : S.frame);
  const addPart = (type, spec, open, active, turns) => { S[type] = spec; added.set(type, { open, active, turns }); }, clearParts = () => { for (const k of added.keys()) delete S[k]; added.clear(); };
  const partLiquid = (d, top, bottom) => P(d, 'inside') + liquid(d, 4000, 0, top, bottom).replace('x="0"', 'x="-2000"') + P(d, 'shell');
  const VALVES = ['valve', 'motorvalve', 'airvalve', 'gatevalve'], opens = type => VALVES.includes(type) || !!added.get(type)?.open; // 状态说「打开 / 关闭」，不说「运行 / 停止」
  const LIQUID = '#5d9fd6', COLOR = /^#[0-9a-f]{6}$/i, tint = type => can(type, 'level') && type !== 'bin' && type !== 'html'; // 料仓画的是矿石，不换颜色
  const can = (type, what) => of(type)[3].split(' ').includes(what);
  const shape = (type, w, h) => of(type)[2](w, h);

  /** 一台设备的静态部分。label = 当前语言的名称，k = 名称的字缩到几成（译文太长时） */
  function item(it, label, k = 1) {
    const { w } = it, h = foot(it) /* 名称、读数从这里往下排 */, m = it.flip && it.type !== 'orebin' ? ` translate(${w} 0) scale(-1 1)` : '', spin_ = `rotate(${it.rot || 0} ${w / 2} ${it.h / 2})${m}`, slope = it.neat && it.rot && it.type === 'conveyor';
    const size = it.size || (it.type === 'text' ? 18 : 13);
    const cap = it.type === 'text' ? `<text class="cap free" x="0" y="${h / 2}" dominant-baseline="central" style="font-size:${(size) * k}px">${esc(label)}</text>`
      : it.type === 'frame' ? `<text class="cap frameCap" x="12" y="22" style="font-size:${(size + 1) * k}px">${esc(label)}</text>`
      : it.type === 'html' ? `<text class="num" x="${w / 2}" y="${h / 2}" text-anchor="middle" dominant-baseline="central" style="font-size:${Math.max(10, Math.min(18, h * .6))}px"></text>`
      : it.type === 'button' ? `<text class="cap btnCap" x="${w / 2}" y="${h / 2}" text-anchor="middle" dominant-baseline="central" style="font-size:${size * k}px">${esc(label)}</text>`
      : it.type === 'value' ? `<text class="cap" x="${w / 2}" y="-5" text-anchor="middle" style="font-size:${(size - 1) * k}px">${esc(label)}</text><text class="num" x="${w / 2}" y="${h / 2}" text-anchor="middle" dominant-baseline="central" style="font-size:${Math.min(18, h * .55)}px"></text>`
      // 仪表装在管道上，文字让开管道：变送器写在上面，竖管上的流量计写在右边
      : it.type === 'transmitter' ? `<text class="cap" x="${w / 2}" y="${it.h - h - size - 7}" text-anchor="middle" style="font-size:${(size) * k}px">${esc(label)}</text><text class="num small" x="${w / 2}" y="${it.h - h - 5}" text-anchor="middle" style="font-size:${size}px"></text>`
      : it.type === 'flowmeter' && Math.abs(it.rot || 0) % 180 === 90 ? `<text class="cap" x="${w / 2 + it.h / 2 + 6}" y="${it.h / 2 - 4}" style="font-size:${(size) * k}px">${esc(label)}</text><text class="num small" x="${w / 2 + it.h / 2 + 6}" y="${it.h / 2 + size + 1}" style="font-size:${size}px"></text>`
      : `<text class="cap" x="${w / 2}" y="${h + size + 3}" text-anchor="middle" style="font-size:${(size) * k}px">${esc(label)}</text><text class="num small" x="${w / 2}" y="${h + 2 * size + 6}" text-anchor="middle" style="font-size:${size}px"></text>`;
    return `<g class="shape${it.rev ? ' rev' : ''}" ${COLOR.test(it.liquid || '') ? `style="--liq:${it.liquid}"` : ''} ${slope ? `>${sloped(it) ? trestle(it) : ''}<g transform="${spin_}">${conveyor(w, it.h, false)}</g>` : `transform="${spin_}">${it.type === 'orebin' ? pile(w, it.h, it.drop ?? 25) : shape(it.type, w, it.h)}`}</g>${it.type === 'orebin' ? '<g class="heap"></g>' : ''}${cap}<text class="flag" x="${w}" y="2" text-anchor="middle"></text>`;
  }
  /** 刷新动态部分。st = {state, level:0~1|null, text, flag} */
  function apply(g, st) {
    for (const s of ['run', 'stop', 'fault', 'na', 'free']) g.classList.toggle(s, st.state === s);
    g.classList.toggle('alarm', !!st.alarm); g.classList.toggle('noValue', !!st.noValue); g.classList.toggle('noLevel', !!st.noLevel);
    const liq = g.querySelector('.liq');
    if (liq) {
      const top = +liq.dataset.top, bottom = +liq.dataset.bottom, f = st.level == null ? 0 : Math.min(1, Math.max(0, st.level));
      liq.setAttribute('y', bottom - (bottom - top) * f); liq.setAttribute('height', (bottom - top) * f);
    }
    const top_ = st.heap && g.querySelector('.heap'); // 矿仓：读数变了才重画料堆
    if (top_) { const where = chuteAt(st.heap.w, st.heap.h, st.heap.drop), chute = g.querySelector('.chute'); if (chute.getAttribute('transform') !== where) chute.setAttribute('transform', where); const key = JSON.stringify(st.heap); if (top_.dataset.key !== key) { top_.innerHTML = heap(st.heap.w, st.heap.h, st.heap); top_.dataset.key = key; } return flagOf(g, st); }
    const num = g.querySelector('.num'); if (num && num.textContent !== st.text) num.textContent = st.text;
    flagOf(g, st);
  }
  const flagOf = (g, st) => { const flag = g.querySelector(':scope>.flag'); if (flag && flag.textContent !== (st.flag || '')) flag.textContent = st.flag || ''; };
  const pipePath = pts => pts.map((p, i) => (i ? 'L' : 'M') + p[0] + ' ' + p[1]).join('');
  const pipe = p => `<path class="pipeBody" d="${pipePath(p.pts)}"/><path class="pipeFlow" d="${pipePath(p.pts)}"/>`;
  return { esc, get TYPES() { return [...OWN, ...[...added].filter(([, p]) => p.active).map(([k]) => k)]; }, isPart: type => /^part_/.test(type), opens, addPart, clearParts, liquid: partLiquid, LIQUID, COLOR, tint, can, size: t => [of(t)[0], of(t)[1]], shape, item, foot, sloped, angles, turns, apply, pipe, pipePath, surface };
})();
