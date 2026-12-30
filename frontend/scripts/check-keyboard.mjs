// 检查键盘操作有没有漏（规则和写法见 docs/KEYBOARD_GUIDE.md）。npm run check:keyboard
// 只看得出写法上的遗漏，看不出好不好用：新页面仍要拔掉鼠标走一遍。
// 确实不用管的，在那个标签前面写一行注释：<!-- kb-ok: 原因 -->
import { readdirSync, readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { join, relative } from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const { parse } = require('vue/compiler-sfc')
const frontend = fileURLToPath(new URL('../', import.meta.url))
const src = join(frontend, 'src')

// 自己就能用键盘的标签；el-table 的点击是 row-click，单独查
const NATIVE = /^(button|input|select|textarea|summary|label|router-link|el-(button|link|checkbox|checkbox-button|radio|radio-button|switch|input|input-number|select|option|dropdown|dropdown-item|dropdown-menu|menu-item|tab-pane|upload|date-picker|autocomplete|segmented|pagination|popconfirm))$/i
const FIELDS = /^(input|textarea|DateTimeField|TimeField|el-(input|input-number|select|autocomplete|date-picker|checkbox|checkbox-group|radio-group|switch))$/
const MOUSE_ONLY = ['dblclick', 'contextmenu', 'dragstart', 'row-click', 'cell-click', 'row-dblclick']
const problems = []

function* files(dir) {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, e.name)
    if (e.isDirectory()) yield* files(path)
    else if (/\.(vue|js)$/.test(e.name)) yield path
  }
}
const dir = (node, name) => node.props?.find((p) => p.type === 7 && p.name === name)
const on = (node, event) => node.props?.find((p) => p.type === 7 && p.name === 'on' && p.arg?.content === event)
const attr = (node, name) => node.props?.find((p) => (p.type === 6 && p.name === name) || (p.type === 7 && p.name === 'bind' && p.arg?.content === name))
const classText = (node) => (node.props || []).filter((p) => (p.type === 6 && p.name === 'class') || (p.type === 7 && p.name === 'bind' && p.arg?.content === 'class'))
  .map((p) => p.value?.content ?? p.exp?.loc.source ?? '').join(' ')

/** v-rove 的选择器认不认这个标签（只比最后一段的标签名和 class） */
function roved(node, parents) {
  if ([...parents, node].some((p) => dir(p, 'rove') && !dir(p, 'rove').exp) && (/^(button|el-button)$/.test(node.tag) || (node.tag === 'a' && attr(node, 'href')))) return true // 不写选择器 = 里面所有按钮
  const words = classText(node).match(/[\w-]+/g) || []
  return [...parents, node].some((p) => {
    const rove = dir(p, 'rove')
    const text = rove?.exp?.loc.source ?? ''
    return [...text.matchAll(/'([^']+)'/g)].flatMap((m) => m[1].split(',')).some((one) => {
      const last = one.replace(/:not\([^)]*\)/g, '').trim().split(/[\s>]+/).at(-1)
      const [tag] = last.match(/^[a-z][\w-]*/i) || ['']
      const need = [...last.matchAll(/\.([\w-]+)/g)].map((m) => m[1])
      if (!tag && !need.length) return false
      if ([...last.matchAll(/\[([\w-]+)/g)].some((m) => !attr(node, m[1]))) return false // 选择器要 [href]，标签上得真有
      // 自己写的组件（TaskCard）根元素的 class 在它自己的文件里，看不到：在 v-rove 里面就算
      if (/^[A-Z]/.test(node.tag)) return true
      if (node.tag === 'el-table') return tag === 'tr'
      return (!tag || tag === node.tag) && need.every((c) => words.includes(c))
    })
  })
}

function check(file, node, parents, excused) {
  const say = (text) => { if (!excused) problems.push(`${relative(frontend, file)}:${node.loc.start.line}  <${node.tag}> ${text}`) }
  if (node.type === 1) {
    const click = on(node, 'click')
    if (node.tag === 'component' && /button/.test(attr(node, 'is')?.exp?.loc.source ?? '')) return walkIn() // <component :is="… ? 'button' : 'div'">
    const reachable = dir(node, 'press') || attr(node, 'tabindex') || roved(node, parents)
    const link = node.tag === 'a' && attr(node, 'href')
    if (click?.exp && !link && !NATIVE.test(node.tag) && !/^[A-Z]\w*(Button|Tag|Actions)$/.test(node.tag) && !reachable) say('能点，但键盘停不到：列表加 v-rove，单个的加 v-press')
    if (node.tag === 'el-image' && attr(node, 'preview-src-list') && !reachable) say('能放大，但键盘停不到：加 v-press')
    for (const event of MOUSE_ONLY) if (on(node, event) && !(event === 'row-click' && roved(node, parents))) say(`@${event} 只有鼠标能用：${event === 'row-click' ? '加 v-rove' : '另给一个按钮'}`)
    if (node.tag === 'el-dialog' && !attr(node, 'data-enter')) {
      const all = []
      const walk = (n) => { for (const c of n.children || []) if (c.tag !== 'el-dialog') { all.push(c); walk(c) } } // 里面套的弹窗单独查
      walk(node)
      if (all.some((n) => FIELDS.test(n.tag || '')) && all.some((n) => n.tag === 'el-button' && attr(n, 'type')?.value?.content === 'primary')) {
        say('有输入框和主按钮，没写 data-enter（save / ctrl / cancel）')
      }
    }
  }
  walkIn()
  function walkIn() {
    let ok = false
    for (const child of node.children || []) {
      if (child.type === 3) { if (/^\s*kb-ok:\s*\S/.test(child.content)) ok = true; continue }
      if (child.type === 2 && !child.content.trim()) continue
      check(file, child, node.type === 1 ? [...parents, node] : parents, ok)
      ok = false
    }
  }
}

let count = 0
for (const file of files(src)) {
  const text = readFileSync(file, 'utf8')
  if (!file.endsWith('confirm.js') && /ElMessageBox\.confirm\s*\(/.test(text)) problems.push(`${relative(frontend, file)}  直接用了 ElMessageBox.confirm：改用 confirm.js 的 confirmBox`)
  if (!file.endsWith('.vue')) continue
  count++
  const { descriptor } = parse(text, { filename: file, templateParseOptions: { comments: true } })
  if (descriptor.template) check(file, descriptor.template.ast, [], false)
}
if (problems.length) {
  console.error(problems.join('\n'))
  console.error(`\n${problems.length} 处不适配键盘，写法见 docs/KEYBOARD_GUIDE.md`)
  process.exit(1)
}
console.log(`Checked keyboard access in ${count} Vue files.`)
