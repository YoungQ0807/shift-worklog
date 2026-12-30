// 电脑端键盘操作（用户 2026-12-26）。手机、平板（触屏为主）不装，行为不变。规则见 docs/RULES.md「键盘操作」。
//
// 只用浏览器自己的焦点，不另做一套「虚拟选中」。页面按需打开：
//   v-rove="'.card'"                          列表：↑↓ 移动，回车 = 点它；整个列表只占一个 Tab 位
//   v-rove="{ item: 'td.c', start: '.today' }" 表格（按 <tr> 分行）：四个方向；start = 第一次进来停在哪
//   data-enter="save"（el-dialog 上）          单行框里按回车 = 点主按钮；打开时光标停在第一个框
//   data-enter="cancel"（el-dialog 上）        不能误按的弹窗（完成任务、交卷、恢复备份……）：打开时光标停在「取消」，没有快捷保存
//   data-enter="ctrl"（el-dialog 或任意容器）  只认 Ctrl+回车（多行、大表单）
// 删除、扣库存等确认框用 confirm.js 的 confirmBox，光标默认停在「取消」。
import { writes } from './api'

export const desktop = typeof window !== 'undefined'
  && !!window.matchMedia?.('(hover: hover) and (pointer: fine)').matches

const ARROWS = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] }
const plain = (e) => !e.ctrlKey && !e.altKey && !e.metaKey && !e.shiftKey
const visible = (el) => el.getClientRects().length > 0
const composing = (e) => e.isComposing || e.keyCode === 229

function focusOn(el) {
  if (!el) return false
  el.focus({ preventScroll: true })
  el.scrollIntoView({ block: 'nearest', inline: 'nearest' })
  return true
}

// ---------------- 列表 / 表格：方向键移动 ----------------
const roves = new Map() // 容器 → { item, start, current, observer }
const itemsOf = (box) => [...box.querySelectorAll(roves.get(box).item)].filter(visible)

/** 整个列表只有一格能用 Tab 停到（上次停的那格；没有就是 start 或第一格） */
function mark(box, want) {
  const r = roves.get(box)
  const list = itemsOf(box)
  const cur = [want, r.current].find((x) => list.includes(x))
    || (r.start && list.find((x) => x.matches(r.start) || x.closest(r.start))) || list[0]
  if (r.current && r.current !== cur) r.current.tabIndex = -1
  r.current = cur
  for (const x of box.querySelectorAll(r.item)) {
    x.dataset.rove = ''
    const v = x === cur ? 0 : -1
    if (x.tabIndex !== v || !x.hasAttribute('tabindex')) x.tabIndex = v
  }
  return cur
}

/** 移动时只动两格（出勤表有上千格，不能每按一下全部过一遍） */
function setCurrent(box, cell) {
  const r = roves.get(box)
  if (r.current === cell) return
  if (r.current) r.current.tabIndex = -1
  cell.tabIndex = 0
  r.current = cell
}

function target(list, cur, key) {
  const row = cur.closest('tr')
  // 一行里只有一格（或者整行就是一格）按列表走
  const cells = row && row !== cur ? list.filter((x) => x.closest('tr') === row) : null
  if (!cells) {
    if (key === 'Home') return list[0]
    if (key === 'End') return list.at(-1)
    return ARROWS[key][1] ? list[list.indexOf(cur) + ARROWS[key][1]] : null
  }
  const at = cells.indexOf(cur)
  if (key === 'Home') return cells[0]
  if (key === 'End') return cells.at(-1)
  const [dx, dy] = ARROWS[key]
  if (dx) return cells[at + dx]
  const rows = [...new Set(list.map((x) => x.closest('tr')))]
  const next = rows[rows.indexOf(row) + dy]
  if (!next) return null
  const line = list.filter((x) => x.closest('tr') === next)
  return line[Math.min(at, line.length - 1)]
}

const INNER = '.el-switch__input, .el-select input, .row-actions button'
function roveKey(e) {
  const box = e.currentTarget
  const r = roves.get(box)
  if (!r || e.defaultPrevented || !plain(e)) return
  const cell = e.target.closest(r.item)
  if (!cell || !box.contains(cell)) return
  if (e.target !== cell) {
    return
  }
  if (e.key in ARROWS || e.key === 'Home' || e.key === 'End') {
    const to = target(itemsOf(box), cell, e.key)
    e.preventDefault() // 到头了也不滚页面
    if (to) { setCurrent(box, to); focusOn(to) }
  } else if (e.key === 'Enter' && cell.tagName !== 'BUTTON') {
    e.preventDefault()
    // 开关、下拉、一排按钮的格子：回车只是走进去，不直接改（名册的停用、角色一改就保存）
    const inner = cell.matches('td') && cell.querySelector(INNER)
    if (inner) inner.focus()
    else cell.click()
  }
}
/** 在格子里面的开关、下拉、按钮上：Esc 回到格子。下拉自己会拦住 Esc，所以在它前面处理；菜单开着时先让它关菜单 */
function roveEsc(e) {
  if (e.key !== 'Escape' || !e.target.matches(INNER) || e.target.getAttribute('aria-expanded') === 'true') return
  const cell = e.target.closest(roves.get(e.currentTarget).item)
  if (!cell || cell === e.target || cell.querySelector('.cell-editor')) return // 正在改的格子由页面自己收
  e.preventDefault()
  e.stopPropagation()
  focusOn(cell)
}
const roveFocus = (e) => {
  if (e.target.matches?.(roves.get(e.currentTarget)?.item)) setCurrent(e.currentTarget, e.target)
}

export const vRove = {
  mounted(box, { value }) {
    if (!desktop) return
    const opt = typeof value === 'string' ? { item: value } : value
    let queued = false
    const observer = new MutationObserver(() => {
      if (queued) return
      queued = true
      requestAnimationFrame(() => { queued = false; if (roves.has(box)) mark(box) })
    })
    roves.set(box, { ...opt, observer })
    mark(box)
    observer.observe(box, { childList: true, subtree: true, attributes: true, attributeFilter: ['style'] })
    box.addEventListener('keydown', roveKey)
    box.addEventListener('keydown', roveEsc, true)
    box.addEventListener('focusin', roveFocus)
  },
  unmounted(box) {
    roves.get(box)?.observer.disconnect()
    roves.delete(box)
    box.removeEventListener('keydown', roveKey)
    box.removeEventListener('keydown', roveEsc, true)
    box.removeEventListener('focusin', roveFocus)
  },
}

// ---------------- 一排按钮：←→；表格的操作列另外 ↑↓ 换行 ----------------
const GROUPS = '.el-message-box__btns, .el-dialog__footer, .row-actions, .topbar .nav, .page-tabs'
const ITEMS = 'button:not(:disabled), a[href], [role="button"][tabindex="0"]'
const itemsIn = (box) => [...box.querySelectorAll(ITEMS)].filter(visible)

function groupKey(e) {
  const box = e.target.closest(GROUPS)
  if (!box || !e.target.matches(ITEMS)) return false
  const list = itemsIn(box)
  const [dx, dy] = ARROWS[e.key]
  if (dx) return focusOn(list[list.indexOf(e.target) + dx]) || true
  if (!box.matches('.row-actions')) return false
  const table = box.closest('table')
  const all = [...(table?.querySelectorAll('.row-actions') || [])].filter((x) => itemsIn(x).length)
  const next = all[all.indexOf(box) + dy]
  if (next) { const l = itemsIn(next); focusOn(l[Math.min(list.indexOf(e.target), l.length - 1)]) }
  return true
}

/** 还没选中任何东西时按方向键：弹窗里 → 底部按钮；页面、抽屉里 → 列表 */
function enterKey(e) {
  const layer = e.target === document.body ? null : e.target
  if (layer && !layer.matches('.el-dialog, .el-drawer')) return false
  if (!layer && [...document.querySelectorAll('[aria-modal="true"]')].some(visible)) return false
  const scope = layer || document.querySelector('main') || document.body
  if (ARROWS[e.key][0]) {
    const foot = layer?.querySelector('.el-dialog__footer')
    return foot ? focusOn(itemsIn(foot)[0]) : false
  }
  for (const box of roves.keys()) {
    if (scope.contains(box) && visible(box)) { const cur = mark(box); if (cur) return focusOn(cur) }
  }
  // 嵌进来的 WinCC 页面：焦点交给它，里面有自己的一套（public/wincc-app/keys.js）
  const frame = layer ? null : [...scope.querySelectorAll('.wincc-page iframe')].find(visible)
  if (frame?.contentWindow.winccApp) {
    frame.focus()
    frame.contentWindow.winccApp.kb.start()
    return true
  }
  // 没有列表的页面：到表格第一行的操作按钮。系统设置这种一张张卡片的长页面不算，方向键照常滚动
  return focusOn([...scope.querySelectorAll('.row-actions button:not(:disabled)')].find((x) => visible(x) && !x.closest('.el-card')))
}

// ---------------- 回车 / Ctrl+回车 = 点主按钮 ----------------
// 下拉、日期、数字框、带联想的框有自己的回车，不算「单行框」
const OWN_ENTER = '.el-select, .el-date-editor, .dtf-desk, .time-desk, .el-input-number, .el-autocomplete, [role="combobox"]'
const lineInput = (el) => el.matches('input') && ['text', 'password', 'search', 'tel', 'email', 'url'].includes(el.type)
  && !el.readOnly && !el.closest(OWN_ENTER)
let pressedAt = 0
const sent = new WeakMap() // 弹窗 → 这次保存发出的请求编号范围 [from, to]
function submitKey(e) {
  const box = e.target.closest('[data-enter]')
  if (!box || box.dataset.enter === 'cancel') return
  const ctrl = (e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey
  if (!ctrl && !(plain(e) && box.dataset.enter === 'save' && lineInput(e.target))) return
  e.preventDefault()
  // 上一次还没存完、或者刚按过：不再点（有的弹窗保存时按钮不变灰）
  if (Date.now() - pressedAt < 600 || writes.busy(...(sent.get(box) || [0, 0]))) return
  const button = () => {
    const area = box.querySelector('.el-dialog__footer') || box
    const main = area.querySelector('.kb-main') || area.querySelector('.el-button--primary') // kb-main：主按钮不是保存时另外指定（试卷：存草稿）
    return main?.disabled ? null : main
  }
  // 数字框、日期框离开时才认刚打的字：先离开，再点
  const el = e.target
  if (el.closest(OWN_ENTER)) el.blur()
  setTimeout(() => {
    const b = button()
    if (b && visible(b)) b.click()
  })
}

/** 点了主按钮（键盘、鼠标都算）：记下这次发出的请求，没存完前再按回车不会存第二次 */
function noteSave(e) {
  const box = e.target.closest?.('.kb-main, .el-button--primary')?.closest('[data-enter]')
  if (!box) return
  pressedAt = Date.now()
  const from = writes.last()
  setTimeout(() => sent.set(box, [from, writes.last()]), 150)
}

export function installKeyboard() {
  if (!desktop) return
  document.addEventListener('click', noteSave, true)
  // 按住回车不放：只算第一下（以前在「删除」上按住 1 秒能连着删掉十几条）；输入法选字的回车不当确认
  window.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter') return
    if (composing(e)) { e.stopPropagation(); return }
    // 刚用键盘存完又连着按了一下：弹窗已经关了，焦点回到「新增」上，不要又打开一个
    const twice = Date.now() - pressedAt < 600
    if ((e.repeat || twice) && (!e.target.matches?.('textarea, [contenteditable]') || e.ctrlKey || e.metaKey)) {
      e.preventDefault()
      e.stopPropagation()
    }
  }, true)

  // 冒泡到最后才处理：控件自己用掉的键（下拉、日期、单选组）不抢
  window.addEventListener('keydown', (e) => {
    if (e.defaultPrevented || !e.target.closest) return
    if (e.key === 'Enter') submitKey(e)
    else if (e.key in ARROWS && plain(e) && (groupKey(e) || enterKey(e))) e.preventDefault()
  })

  // 弹窗刚打开（焦点落在外框上）：危险确认框停在「取消」，简单弹窗停在第一个输入框
  document.addEventListener('focusin', (e) => {
    const el = e.target
    const danger = el.closest?.('.kb-danger')
    // 等 Element 放好焦点再移（马上移的话，它发现焦点不在外框上，会改停到右上角的 ×）
    if (danger && !danger.contains(e.relatedTarget)) queueMicrotask(() => danger.querySelector('.el-message-box__btns button')?.focus())
    else if (el.matches?.('.el-dialog[data-enter="cancel"]') && !el.contains(e.relatedTarget)) queueMicrotask(() => itemsIn(el.querySelector('.el-dialog__footer'))[0]?.focus())
    else if (el.matches?.('.el-dialog[data-enter="save"]') && !el.contains(e.relatedTarget)) {
      [...el.querySelectorAll('.el-dialog__body input:not(:disabled)')].find((x) => visible(x) && lineInput(x))?.focus()
    }
  })
}
