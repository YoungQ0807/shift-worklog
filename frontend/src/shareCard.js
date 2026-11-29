// 「分享到微信」：把一条任务画成一张图（照片 + 文字），用手机的分享菜单发到微信群。
// 为什么画成一张图：别的应用分享「图片 + 文字」给微信时，微信只收图片、文字会丢掉；群里以前就是一件事一张带照片的消息。
// 分享方式：安卓 App → MainActivity 的 WorkRecordNative.shareImage（App 1.0.3 起）；手机浏览器 → navigator.share（Web Share，带文件）；
// 都不行（电脑）→ 下载这张图。
import { i18n, personName } from './i18n'

const W = 1080 // 图片宽度（微信里看得清，也不会太大）
const PAD = 48
const FONT = 'system-ui, -apple-system, "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif'
const STATUS_COLOR = { done: '#67c23a', in_progress: '#e6a23c', not_started: '#909399', handed_over: '#409eff', discarded: '#909399' }

const tl = (key, lang, params = {}) => i18n.global.t(key, params, { locale: lang })
const textIn = (tri, lang, src) => (tri && (tri[lang] || tri[src] || tri.zh || tri.sr || tri.en)) || ''
const pad2 = (n) => String(n).padStart(2, '0')
const hm = (iso) => { const d = new Date(iso); return `${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}` }

// 按宽度折行：中文一个字一个字断，拉丁字母按词断
function wrap(ctx, text, maxW) {
  const lines = []
  for (const para of String(text).split('\n')) {
    const tokens = para.match(/[　-鿿＀-￯]|[^\s　-鿿＀-￯]+|\s+/g) || ['']
    let line = ''
    for (const tok of tokens) {
      const next = line + tok
      if (ctx.measureText(next).width <= maxW || !line.trim()) { line = next; continue }
      lines.push(line.trimEnd())
      line = tok.trimStart()
      while (ctx.measureText(line).width > maxW) { // 一个词比一行还长：硬断
        let i = line.length
        while (i > 1 && ctx.measureText(line.slice(0, i)).width > maxW) i--
        lines.push(line.slice(0, i))
        line = line.slice(i)
      }
    }
    lines.push(line.trimEnd())
  }
  return lines
}

async function loadImage(url) {
  const blob = await (await fetch(url)).blob() // 同源、地址里带访问令牌：画到画布上不会「污染」，能导出
  const img = new Image()
  const src = URL.createObjectURL(blob)
  try {
    img.src = src
    await img.decode()
    return img
  } finally {
    setTimeout(() => URL.revokeObjectURL(src), 1000)
  }
}

// 照片按「铺满并裁掉多出来的部分」画进格子
function drawCover(ctx, img, x, y, w, h) {
  const s = Math.max(w / img.naturalWidth, h / img.naturalHeight)
  const sw = w / s
  const sh = h / s
  ctx.drawImage(img, (img.naturalWidth - sw) / 2, (img.naturalHeight - sh) / 2, sw, sh, x, y, w, h)
}

/**
 * 画任务卡片，返回 JPEG Blob。
 * langs：卡片上写哪几种语言的内容（例如 ['zh', 'sr']），标签用第一种语言、状态和班次两种都写。
 * teamName(teamId, lang)：班组名称。
 */
export async function buildTaskCard(task, langs, { teamName, appName }) {
  const main = langs[0]
  const photos = []
  for (const a of (task.attachments || []).slice(0, 4)) {
    try { photos.push(await loadImage(a.url_view)) } catch { /* 这张没取到：少画一张 */ }
  }
  // 先算高度：用一个临时画布量文字
  const probe = document.createElement('canvas').getContext('2d')
  const textW = W - PAD * 2
  const blocks = [] // { font, color, lines, gap }
  const add = (text, size, weight = 'normal', color = '#303133', gap = 14) => {
    if (!text) return
    const font = `${weight} ${size}px ${FONT}`
    probe.font = font
    blocks.push({ font, size, color, gap, lines: wrap(probe, text, textW) })
  }
  for (const [i, l] of langs.entries()) {
    add(textIn(task.content, l, task.source_lang), i === 0 ? 40 : 34, i === 0 ? '600' : 'normal', i === 0 ? '#303133' : '#606266', 18)
  }
  if (task.equipment) add(`⚙ ${task.equipment.code} ${textIn(task.equipment.name, main, task.equipment.source_lang)}`, 30, 'normal', '#606266')
  const people = [task.lead, ...(task.workers || [])].filter(Boolean).map((w) => personName(w.name))
  if (people.length) add(`👷 ${people.join('、')}`, 30, 'normal', '#606266')
  if (task.start_at || task.end_at) add(`⏱ ${task.start_at ? hm(task.start_at) : '?'} – ${task.end_at ? hm(task.end_at) : ''}`, 30, 'normal', '#606266')
  for (const l of langs) {
    const left = textIn(task.leftover, l, task.leftover_source_lang)
    if (left) add(`⚠ ${left}`, 30, 'normal', '#e6a23c')
  }

  const headH = 120
  const gridGap = 8
  let photoH = 0
  if (photos.length === 1) photoH = Math.round(Math.min(W * 1.0, W * (photos[0].naturalHeight / photos[0].naturalWidth)))
  else if (photos.length === 2) photoH = Math.round(W / 2)
  else if (photos.length > 2) photoH = W // 3 张：上面一张整宽、下面两张；4 张：2×2
  const textH = blocks.reduce((s, b) => s + b.lines.length * Math.round(b.size * 1.4) + b.gap, 0)
  const footH = 70
  const H = headH + photoH + PAD + textH + footH

  const canvas = document.createElement('canvas')
  canvas.width = W
  canvas.height = H
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, W, H)

  // 头：状态（两种语言）、班组、班次、日期
  ctx.fillStyle = STATUS_COLOR[task.status] || '#909399'
  ctx.fillRect(0, 0, W, headH)
  ctx.fillStyle = '#ffffff'
  ctx.textBaseline = 'middle'
  ctx.font = `600 40px ${FONT}`
  const statusText = [...new Set(langs.map((l) => tl(`status.${task.status}`, l)))].join(' / ')
  ctx.fillText(statusText, PAD, 44)
  ctx.font = `normal 30px ${FONT}`
  const shiftText = [...new Set(langs.map((l) => tl(`shift.${task.shift_kind}`, l)))].join(' / ')
  ctx.fillText(`${teamName(task.team_id, main)} · ${shiftText} · ${task.shift_date}`, PAD, 92)
  if (task.kind && task.kind !== 'other') { // 任务类型（故障维修 / 计划检修 / 巡查）写在右上角
    ctx.font = `600 30px ${FONT}`
    ctx.textAlign = 'right'
    ctx.fillText([...new Set(langs.map((l) => tl(`task.kinds.${task.kind}`, l)))].join(' / '), W - PAD, 44)
    ctx.textAlign = 'left'
  }

  // 照片：1 张整宽，2 张左右，3～4 张 2×2
  let y = headH
  if (photos.length === 1) drawCover(ctx, photos[0], 0, y, W, photoH)
  else if (photos.length === 2) photos.forEach((p, i) => drawCover(ctx, p, i * (W / 2 + gridGap / 2), y, W / 2 - gridGap / 2, photoH))
  else if (photos.length === 3) {
    const c = (W - gridGap) / 2
    drawCover(ctx, photos[0], 0, y, W, c)
    photos.slice(1).forEach((p, i) => drawCover(ctx, p, i * (c + gridGap), y + c + gridGap, c, c))
  } else if (photos.length === 4) {
    const c = (W - gridGap) / 2
    photos.forEach((p, i) => drawCover(ctx, p, (i % 2) * (c + gridGap), y + Math.floor(i / 2) * (c + gridGap), c, c))
  }
  y += photoH + PAD

  // 文字
  ctx.textBaseline = 'top'
  for (const b of blocks) {
    ctx.font = b.font
    ctx.fillStyle = b.color
    const lh = Math.round(b.size * 1.4)
    for (const line of b.lines) { ctx.fillText(line, PAD, y); y += lh }
    y += b.gap
  }

  // 脚：系统名称、任务编号、谁记的
  ctx.fillStyle = '#f4f5f7'
  ctx.fillRect(0, H - footH, W, footH)
  ctx.fillStyle = '#909399'
  ctx.font = `normal 26px ${FONT}`
  ctx.textBaseline = 'middle'
  ctx.fillText(`${appName} · #${task.id} · ✎ ${personName(task.updated_by_name || task.created_by_name || '')}`, PAD, H - footH / 2)

  return await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.88))
}

const blobToBase64 = (blob) => new Promise((resolve, reject) => {
  const r = new FileReader()
  r.onload = () => resolve(String(r.result).split(',')[1])
  r.onerror = reject
  r.readAsDataURL(blob)
})

/** 手机上能不能直接分享（App 1.0.3+ 或支持带文件分享的浏览器）；不能的话只能下载图片 */
/** 旧版 App（1.0.2 及以前）：没有原生分享，WebView 也不支持 navigator.share */
export function isOldApp() {
  return /WorkRecordApp\//.test(navigator.userAgent) && typeof window.WorkRecordNative?.shareImage !== 'function'
}

export function canShareNatively() {
  if (typeof window.WorkRecordNative?.shareImage === 'function') return true
  try {
    return !!navigator.canShare?.({ files: [new File([''], 'x.jpg', { type: 'image/jpeg' })] })
  } catch {
    return false
  }
}

/**
 * 发出去：返回 'shared'（打开了分享菜单）/ 'downloaded'（电脑：下载了图片）/ 'cancelled' / 'old_app'（App 太旧，不能分享）。
 */
export async function shareImage(blob, fileName, title) {
  if (typeof window.WorkRecordNative?.shareImage === 'function') {
    return window.WorkRecordNative.shareImage(await blobToBase64(blob), title) ? 'shared' : 'failed'
  }
  if (/WorkRecordApp\//.test(navigator.userAgent)) return 'old_app' // App 1.0.2 及以前没有分享功能，WebView 也不支持 navigator.share
  const file = new File([blob], fileName, { type: 'image/jpeg' })
  if (navigator.canShare?.({ files: [file] })) {
    try {
      await navigator.share({ files: [file] }) // 只给图片：给微信带文字的话文字会丢，有的手机还会只发文字
      return 'shared'
    } catch (e) {
      if (e?.name === 'AbortError') return 'cancelled'
      throw e
    }
  }
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = fileName
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 5000)
  return 'downloaded'
}
