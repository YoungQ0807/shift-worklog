<script setup>
import { onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { findTerms } from '../docSearch'

const props = defineProps({
  src: { type: String, required: true },
  terms: { type: Array, default: () => [] }, // 搜索的关键词，在页面上标黄
  hits: { type: Array, default: () => [] }, // 只标这些页（几个词都有的）
})
const emit = defineEmits(['failed'])
const { t } = useI18n()
// 所有页从上到下连着排，上下滑动就翻页。只画看得见的和前后各一页，几百页的说明书也不占内存。
const MAX_ZOOM = 20 // 相对「适应宽度」
const GAP = 0.01 // 两页之间的空隙，按页宽算
const area = ref(null)
const current = ref(1)
const total = ref(0)
const zoom = ref(1)
const busy = ref(true)
let lib, loading, pdf, observer, timer, glide
let pages = [] // { ratio 高 / 宽, top 上边位置（zoom = 1、页宽 = 1）, el, base, detail, marks, proxy, bad }
let length = 0 // 全部页的总高（页宽 = 1）
let stageW = 0, stageH = 0
let x = 0, y = 0 // 整串页面的左上角在显示区里的位置
let task, taskKey = '' // 正在画的
let pumping = false
let settled = false // 停下来了才按清晰度重画
let closed = false

const scale = () => stageW * zoom.value // 一页现在的宽度（CSS 像素）
const minZoom = () => Math.min(1, stageH / (stageW * pages[current.value - 1].ratio) || 1)

function layout() {
  length = 0
  for (const p of pages) { p.top = length; length += p.ratio + GAP }
  length -= GAP
}
function pageAt(py) {
  const at = (py - y) / scale()
  let low = 0, high = pages.length - 1
  while (low < high) {
    const mid = (low + high + 1) >> 1
    if (pages[mid].top <= at) low = mid
    else high = mid - 1
  }
  return low
}
// 页面大小打开那一页才知道，先按第一页估；知道以后保持眼前的内容不动
async function load(i) {
  const p = pages[i]
  if (p.proxy) return
  const proxy = await pdf.getPage(i + 1)
  const size = proxy.getViewport({ scale: 1 })
  p.proxy = proxy
  p.width = size.width
  const ratio = size.height / size.width
  if (p.known && Math.abs(ratio - p.ratio) < 1e-6) return
  const seen = pageAt(1)
  const top = pages[seen].top
  p.known = true
  p.ratio = ratio
  layout()
  y -= (pages[seen].top - top) * scale()
}

async function paint(p, key, canvas, cssW, cssH, pageW, offsetX, offsetY) {
  const ratio = Math.min(window.devicePixelRatio || 1, 4096 / Math.max(cssW, cssH), Math.sqrt(5000000 / (cssW * cssH)))
  canvas.width = Math.ceil(cssW * ratio)
  canvas.height = Math.ceil(cssH * ratio)
  task = p.proxy.render({ canvas, viewport: p.proxy.getViewport({ scale: pageW * ratio / p.width, offsetX: offsetX * ratio, offsetY: offsetY * ratio }) })
  taskKey = key
  try { await task.promise } finally { task = null; taskKey = '' }
}

// 下一件要画的事：看得见的页 → 放大后的清晰部分 → 前后各一页
function nextJob() {
  const first = pageAt(0), last = pageAt(stageH)
  const stale = i => pages[i] && !pages[i].bad && pages[i].base?.stageW !== stageW
  for (let i = first; i <= last; i++) if (stale(i)) return { i, run: drawBase }
  if (settled && zoom.value > 1) {
    for (let i = first; i <= last; i++) {
      const p = pages[i]
      if (!p.bad && p.detail?.view !== view()) return { i, run: drawDetail }
    }
  }
  if (props.terms.length) for (let i = first; i <= last; i++) if (pages[i].base && !pages[i].marks && props.hits.includes(i + 1)) return { i, run: drawMarks }
  for (const i of [last + 1, first - 1]) if (stale(i)) return { i, run: drawBase }
}
const view = () => [x, y, zoom.value, stageW, stageH].join()

async function drawBase(i) {
  const p = pages[i]
  await load(i)
  const canvas = document.createElement('canvas')
  const w = stageW
  await paint(p, 'base' + i, canvas, w, w * p.ratio, w, 0, 0)
  p.base?.canvas.remove()
  p.base = { canvas, stageW: w }
  busy.value = false
}
async function drawDetail(i) {
  const p = pages[i], at = view(), w = scale(), top = y + p.top * w
  const left = Math.max(0, -x), upper = Math.max(0, -top)
  const cssW = Math.min(stageW, x + w) - Math.max(0, x), cssH = Math.min(stageH, top + w * p.ratio) - Math.max(0, top)
  const canvas = document.createElement('canvas')
  if (cssW >= 1 && cssH >= 1) {
    await paint(p, 'detail', canvas, cssW, cssH, w, -left, -upper)
    // 位置按页面的百分比记，再缩放、拖动时跟着页面走
    Object.assign(canvas.style, { left: 100 * left / w + '%', top: 100 * upper / (w * p.ratio) + '%',
      width: 100 * cssW / w + '%', height: 100 * cssH / (w * p.ratio) + '%' })
  }
  p.detail?.canvas.remove()
  p.detail = { canvas, view: at }
}
// 搜索命中的字标黄。位置按百分比记，缩放时跟着页面走；读不出文字的页（扫描件）就不标
async function drawMarks(i) {
  await load(i)
  const p = pages[i], { proxy } = p, { terms } = props
  const layer = document.createElement('div')
  layer.className = 'pdf-marks'
  try {
    const { items, styles } = await proxy.getTextContent()
    const page = proxy.getViewport({ scale: 1 })
    let text = ''
    const spans = []
    for (const item of items) {
      if (item.str) spans.push({ item, from: text.length, to: text.length + item.str.length })
      text += (item.str || '') + (item.hasEOL ? '\n' : '')
    }
    // 一小段文字里只知道总长，每个字占多少按普通字体的比例估（竖排的字一样高）
    const pen = document.createElement('canvas').getContext('2d')
    pen.font = '100px Arial, sans-serif'
    let first = 0 // 命中和文字块都按先后排，前面用完的不再看
    for (const [from, to] of findTerms(text, terms)) {
      while (first < spans.length && spans[first].to <= from) first++
      for (let n = first; n < spans.length && spans[n].from < to; n++) {
        const span = spans[n], { item } = span, { vertical } = styles[item.fontName] || {}
        const wide = part => (vertical ? part.length : pen.measureText(part).width)
        const all = (span.all ??= wide(item.str))
        const length = (vertical ? item.height : item.width) * (proxy.userUnit || 1)
        if (!all || !length) continue
        const [m0, m1, m2, m3, left, base] = lib.Util.transform(page.transform, item.transform)
        const h = Math.hypot(m2, m3), angle = Math.atan2(m1, m0) + (vertical ? Math.PI / 2 : 0)
        const a = Math.max(0, from - span.from), b = to - span.from
        const start = length * wide(item.str.slice(0, a)) / all
        const size = length * wide(item.str.slice(a, b)) / all
        const up = h * (vertical ? 0.5 : 0.95) // 竖排的字以中线为准
        const mark = document.createElement('i')
        const mx = left + Math.cos(angle) * start + Math.sin(angle) * up
        const my = base + Math.sin(angle) * start - Math.cos(angle) * up
        Object.assign(mark.style, { left: 100 * mx / page.width + '%', top: 100 * my / page.height + '%',
          width: 100 * size / page.width + '%', height: 100 * h * (vertical ? 1 : 1.2) / page.height + '%', transform: `rotate(${angle}rad)` })
        layer.append(mark)
      }
    }
  } catch (error) {
    if (!closed && p.proxy === proxy) console.warn('PDF text', error)
  }
  if (!closed && p.proxy === proxy && terms === props.terms) p.marks = { canvas: layer } // 等的时候翻走了、换词了：作废，回来再画
}
watch(() => props.terms, () => {
  for (const p of pages) { p.marks?.canvas.remove(); p.marks = null }
  pump()
})
async function pump() {
  if (pumping) return
  pumping = true
  let job
  while (!closed && stageW && (job = nextJob())) {
    try {
      await job.run(job.i)
    } catch (error) {
      if (closed) break
      if (error.name !== 'RenderingCancelledException') {
        if (busy.value) { emit('failed'); break } // 第一页就画不出来
        console.warn('PDF page', error)
        pages[job.i].bad = true // 这一页坏了就留白，别的页照样看
      }
    }
    place(false)
  }
  pumping = false
}

function place(moved = true) {
  if (!stageW || closed) return
  const w = scale(), h = length * w
  const limit = (at, size, stage) => size <= stage ? (stage - size) / 2 : Math.min(0, Math.max(stage - size, at))
  x = limit(x, w, stageW)
  y = limit(y, h, stageH)
  current.value = pageAt(stageH / 2) + 1
  const first = pageAt(0) - 1, last = pageAt(stageH) + 1
  pages.forEach((p, i) => {
    if (i < first || i > last) {
      if (!p.el && !p.base && !p.proxy && !p.marks) return
      p.el?.remove()
      p.proxy?.cleanup()
      p.el = p.base = p.detail = p.marks = p.proxy = null
      return
    }
    if (!p.el) {
      p.el = document.createElement('div')
      p.el.className = 'pdf-page'
      area.value.append(p.el)
    }
    Object.assign(p.el.style, { width: w + 'px', height: w * p.ratio + 'px', transform: `translate(${x}px, ${y + p.top * w}px)` })
    for (const layer of [p.base, p.detail, p.marks]) if (layer && layer.canvas.parentNode !== p.el) p.el.append(layer.canvas)
  })
  if (moved) {
    settled = false
    if (taskKey === 'detail') task?.cancel()
    clearTimeout(timer)
    timer = setTimeout(() => { settled = true; pump() }, 180)
  }
  pump()
}
function resized() {
  const w = area.value?.clientWidth
  if (!w || !pages.length || closed) return
  if (stageW) { x *= w / stageW; y *= w / stageW }
  stageW = w
  stageH = area.value.clientHeight
  if (wanted) { go(wanted); wanted = 0 } else place()
}

// 以 (px, py) 为中心缩放，那一点保持不动
function zoomAt(value, px = stageW / 2, py = stageH / 2) {
  const next = Math.min(MAX_ZOOM, Math.max(minZoom(), value))
  const k = next / zoom.value
  x = px - (px - x) * k
  y = py - (py - y) * k
  zoom.value = next
  place()
}
const stopGlide = () => cancelAnimationFrame(glide)
function fit() {
  stopGlide()
  const page = current.value
  zoom.value = 1
  x = 0
  go(page)
}
let wanted = 0 // 还没打开完就要跳的页
function go(number) {
  if (!stageW) { wanted = number; return }
  stopGlide()
  const page = Math.max(1, Math.min(total.value, Math.trunc(number) || 1))
  y = -pages[page - 1].top * scale()
  place()
}

// 多页：滚轮上下翻页，Ctrl + 滚轮（触控板双指捏合也是）缩放。只有一页：没有页可翻，滚轮直接缩放
function onWheel(event) {
  stopGlide()
  const unit = event.deltaMode === 1 ? 33 : event.deltaMode === 2 ? stageH : 1 // Firefox 按行给
  if (total.value > 1 && !event.ctrlKey && !event.metaKey) {
    x -= (event.shiftKey && !event.deltaX ? event.deltaY : event.deltaX) * unit
    if (!event.shiftKey) y -= event.deltaY * unit
    return place()
  }
  const box = area.value.getBoundingClientRect()
  const step = Math.max(-150, Math.min(150, event.deltaY * unit))
  zoomAt(zoom.value * Math.exp(-step * (event.ctrlKey && Math.abs(step) < 40 ? 0.01 : 0.0015)), event.clientX - box.left, event.clientY - box.top)
}
const fingers = new Map()
let speedX = 0, speedY = 0, lastMove = 0
function onDown(event) {
  if (event.pointerType === 'mouse' && event.button > 1) return
  event.preventDefault()
  stopGlide()
  speedX = speedY = 0
  area.value.setPointerCapture(event.pointerId)
  fingers.set(event.pointerId, { x: event.clientX, y: event.clientY })
}
function grip() {
  const [a, b = a] = [...fingers.values()]
  return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, gap: Math.hypot(a.x - b.x, a.y - b.y) }
}
function onMove(event) {
  if (!fingers.has(event.pointerId) || busy.value) return
  const before = grip()
  fingers.set(event.pointerId, { x: event.clientX, y: event.clientY })
  const after = grip()
  const box = area.value.getBoundingClientRect()
  const dx = after.x - before.x, dy = after.y - before.y
  const ms = Math.max(1, event.timeStamp - lastMove)
  lastMove = event.timeStamp
  if (ms < 100) {
    speedX = speedX * 0.6 + dx / ms * 0.4
    speedY = speedY * 0.6 + dy / ms * 0.4
  }
  x += dx
  y += dy
  if (before.gap && after.gap) {
    speedX = speedY = 0
    zoomAt(zoom.value * after.gap / before.gap, after.x - box.left, after.y - box.top)
  } else place()
}
// 手指划一下松开，继续滑一段再慢慢停
function onUp(event) {
  if (!fingers.delete(event.pointerId)) return
  if (fingers.size) { speedX = speedY = 0; return }
  if (event.type !== 'pointerup' || event.pointerType === 'mouse' || event.timeStamp - lastMove > 60) return
  let last = performance.now()
  const step = now => {
    const ms = Math.min(50, now - last)
    last = now
    const oldX = x, oldY = y
    x += speedX * ms
    y += speedY * ms
    place()
    const slow = Math.exp(-ms / 325)
    speedX *= slow
    speedY *= slow
    if (!closed && Math.hypot(speedX, speedY) > 0.03 && (x !== oldX || y !== oldY)) glide = requestAnimationFrame(step)
  }
  if (Math.hypot(speedX, speedY) > 0.1) glide = requestAnimationFrame(step)
}

onMounted(async () => {
  try {
    lib = await import('pdfjs-dist/legacy/build/pdf.mjs')
    if (closed) return
    const root = import.meta.env.DEV ? '/node_modules/pdfjs-dist/' : '/pdfjs/'
    lib.GlobalWorkerOptions.workerSrc = root + (import.meta.env.DEV ? 'legacy/build/pdf.worker.min.mjs' : 'worker.js')
    const url = new URL(props.src, location.href)
    const start = Number(new URLSearchParams(url.hash.slice(1)).get('page'))
    url.hash = ''
    loading = lib.getDocument({
      url: url.href, cMapUrl: root + 'cmaps/', cMapPacked: true,
      standardFontDataUrl: root + 'standard_fonts/', wasmUrl: root + 'wasm/',
      isEvalSupported: false, disableStream: true, disableAutoFetch: true, rangeChunkSize: 262144,
    })
    loading.onPassword = () => emit('failed')
    pdf = await loading.promise
    if (closed) return
    const size = (await pdf.getPage(1)).getViewport({ scale: 1 })
    if (closed) return
    pages = Array.from({ length: pdf.numPages }, () => ({ ratio: size.height / size.width, top: 0 }))
    layout()
    total.value = pdf.numPages
    stageW = area.value.clientWidth
    stageH = area.value.clientHeight
    if (stageW) go(wanted || start || 1)
    observer = new ResizeObserver(resized)
    observer.observe(area.value)
  } catch {
    if (!closed) emit('failed')
  }
})
onBeforeUnmount(() => {
  closed = true
  stopGlide()
  clearTimeout(timer)
  observer?.disconnect()
  task?.cancel()
  loading?.destroy()
})
defineExpose({ go })
</script>

<template>
  <div class="reader">
    <div v-if="total" class="controls">
      <button :aria-label="t('pdf.prev')" :disabled="current <= 1" @click="go(current - 1)">‹</button>
      <input :aria-label="t('pdf.page')" type="number" min="1" :max="total" :value="current"
        @change="go(+$event.target.value); $event.target.value = current" @keydown.enter="$event.target.blur()">
      <span>/ {{ total }}</span>
      <button :aria-label="t('pdf.next')" :disabled="current >= total" @click="go(current + 1)">›</button>
      <button :aria-label="t('pdf.out')" :disabled="busy" @click="zoomAt(zoom / 1.5)">−</button>
      <button :aria-label="t('pdf.fit')" class="percent" :disabled="busy" @click="fit">{{ Math.round(zoom * 100) }}%</button>
      <button :aria-label="t('pdf.in')" :disabled="busy || zoom >= MAX_ZOOM" @click="zoomAt(zoom * 1.5)">+</button>
    </div>
    <div v-loading="busy" class="sheet-box">
      <div ref="area" class="sheet" @wheel.prevent="onWheel" @pointerdown="onDown" @pointermove="onMove"
        @pointerup="onUp" @pointercancel="onUp" @lostpointercapture="onUp"></div>
    </div>
    <div v-if="total > 1" class="wheel-hint">{{ t('pdf.hint') }}</div>
  </div>
</template>

<style scoped>
.reader { width:100%; height:100%; display:flex; flex-direction:column; }
.sheet-box { flex:1; min-height:0; position:relative; }
.sheet { background:var(--el-border-color-darker); position:absolute; inset:0; overflow:hidden; touch-action:none; cursor:grab; }
.sheet:active { cursor:grabbing; }
.sheet :deep(.pdf-page) { position:absolute; left:0; top:0; overflow:hidden; background:#fff; } /* theme-ok：文件保持原色 */
.sheet :deep(canvas) { position:absolute; left:0; top:0; width:100%; height:100%; }
.sheet :deep(.pdf-marks) { position:absolute; inset:0; z-index:1; pointer-events:none; }
.sheet :deep(.pdf-marks i) { position:absolute; transform-origin:0 0; background:#ffd500; opacity:.45; mix-blend-mode:multiply; border-radius:2px; } /* theme-ok：文件保持原色 */
.wheel-hint { display:none; font-size:12px; color:var(--el-text-color-secondary); padding:4px 8px; text-align:center; }
@media (hover:hover) and (pointer:fine) { .wheel-hint { display:block; } }
.controls { display:flex; align-items:center; justify-content:center; flex-wrap:wrap; gap:4px; padding:4px 0; }
.controls button, .controls input { border:1px solid var(--el-border-color); border-radius:6px; background:var(--el-bg-color); color:inherit; min-width:36px; height:40px; font-size:16px; }
.controls .percent { min-width:68px; }
.controls input { width:48px; text-align:center; }
.controls button:disabled { opacity:.4; }
</style>
