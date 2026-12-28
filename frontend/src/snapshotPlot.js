// 故障快照曲线的坐标和路径（纯计算）。画布宽 W、高 H，SVG 拉伸到实际宽度。
// 缺的数据断开，绝不补 0；只有孤零零一个点时画一小横，不然看不见。
export const W = 1000
export const H = 100
const PAD = 6

/** 纵向范围：按这段数据的最小 / 最大；一条直线时上下留一点；开关量固定 0～1 */
export function domain(s, kind) {
  if (kind === 'bool') return [0, 1]
  let lo = Infinity, hi = -Infinity
  for (let i = 0; i < s.t.length; i++) {
    if (s.min[i] != null && s.min[i] < lo) lo = s.min[i]
    if (s.max[i] != null && s.max[i] > hi) hi = s.max[i]
  }
  if (lo > hi) return null
  if (lo === hi) { const d = Math.abs(lo) * 0.05 || 1; return [lo - d, hi + d] }
  return [lo, hi]
}
export const yOf = (v, [lo, hi]) => H - PAD - ((v - lo) / (hi - lo)) * (H - 2 * PAD)
export const xOf = (t, start, end) => ((t - start) / (end - start)) * W

/** 有数据的格子分成几段：相邻两格隔得不超过采样周期（gap）就相连，更大才算断开 */
export function runs(s, step) {
  // 采样周期不是格子的整数倍时，相邻两个样本落的格子会多差不到一格
  const gap = Math.ceil((s.gap || step) / step) * step
  const out = []
  let last = -Infinity
  for (let i = 0; i < s.t.length; i++) {
    if (s.avg[i] == null) continue
    if (s.t[i] - last > gap) out.push([])
    out.at(-1).push(i)
    last = s.t[i]
  }
  return out
}

/** { line, band }：平均值的线，和最小～最大之间的浅色带 */
export function paths(s, step, start, end, dom, kind) {
  if (!dom) return { line: '', band: '' }
  const n = (x) => x.toFixed(1)
  const x = (k) => n(xOf(s.t[k], start, end))
  const y = (v) => n(yOf(v, dom))
  let line = '', band = ''
  for (const run of runs(s, step)) {
    const first = run[0]
    const last = n(Math.min(W, xOf(s.t[run.at(-1)] + (s.gap || step), start, end)))
    line += `M${x(first)} ${y(s.avg[first])}`
    if (kind === 'bool') { // 台阶：到下一格才变
      for (const k of run.slice(1)) line += `H${x(k)}V${y(s.avg[k])}`
      line += `H${last}`
      continue
    }
    if (run.length === 1) { // 孤零零一格：画一小横，最小～最大也画出来，尖峰不能没了
      line += `H${last}`
      if (s.max[first] > s.min[first]) band += `M${x(first)} ${y(s.max[first])}H${last}V${y(s.min[first])}H${x(first)}Z`
      continue
    }
    for (const k of run.slice(1)) line += `L${x(k)} ${y(s.avg[k])}`
    if (run.some((k) => s.max[k] > s.min[k])) {
      band += 'M' + run.map((k) => `${x(k)} ${y(s.max[k])}`).join('L')
        + 'L' + [...run].reverse().map((k) => `${x(k)} ${y(s.min[k])}`).join('L') + 'Z'
    }
  }
  return { line, band }
}

/** 光标所在时间的那一格；采样比格子稀时往前找一个周期以内的，没有就是 -1 */
export function cellAt(s, step, start, at) {
  const i = Math.min(s.t.length - 1, Math.floor((at - start) / step))
  for (let k = i; k >= 0 && at - s.t[k] < (s.gap || step); k--) if (s.avg[k] != null) return k
  return -1
}

const STEPS = [10, 30, 60, 120, 300, 600, 1800, 3600, 7200, 21600, 43200, 86400, 172800].map((s) => s * 1000)
/** 横轴刻度：约 count 个，落在本地时间的整数上（时区偏移按每个刻度自己的算，夏令时那天也对） */
export function ticks(start, end, count) {
  const step = STEPS.find((s) => (end - start) / s <= count) || STEPS.at(-1)
  // 1 小时以内的刻度直接按绝对时间走，夏令时那天不会漏、不会重；更大的才对齐本地的整点 / 零点
  const local = (t) => (step <= 3600000 ? t : t - new Date(t).getTimezoneOffset() * 60000)
  const out = []
  let u = Math.ceil(local(start) / step) * step
  for (let guard = 0; guard < 50; guard++, u += step) {
    const t = step <= 3600000 ? u : u + new Date(u + new Date(u).getTimezoneOffset() * 60000).getTimezoneOffset() * 60000
    if (t > end) break
    if (t >= start && t > (out.at(-1) ?? -Infinity)) out.push(t)
  }
  return { step, at: out }
}
