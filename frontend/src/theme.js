// 日间 / 黑夜（用户 2026-12-30）。颜色在 theme.css，这里只管 <html> 上有没有 dark 这个 class。
// 选择记在本机浏览器（localStorage 的 'theme'），不跟账号走。没选过的人保持原来的样子：看板和 MPP MES 黑夜、其他页面日间
// （路由 meta.night；浅色页面上的总顶栏加 .night 仍是紫色，见 MicaHeader.vue）。选过以后全站统一。
// 首次绘制前由 index.html 里的小脚本先加上 class，免得刷新时闪一下（规则、NIGHT_PATH 要和这里一致）。
// 三个独立页面（WinCC、两张拓扑图）嵌在系统里时看外层的 class，见 public/wincc-app/theme-frame.js。
import { computed, reactive } from 'vue'

const MODES = ['day', 'dark']
const BAR = { day: '#1f2d3d', dark: '#171031' } // 手机状态栏颜色 = theme.css 的 --bar-bg

const read = () => { try { const v = localStorage.getItem('theme'); return MODES.includes(v) ? v : null } catch { return null } }
/** 没选过模式时，这些地址是黑夜 */
const NIGHT_PATH = /^\/(overview|mica|portal|wincc|plant\/[a-z0-9]+)\/?$/

const theme = reactive({ mode: read(), night: NIGHT_PATH.test(location.pathname), printing: false })
export const themeChosen = computed(() => !!theme.mode)
export const isDark = computed(() => (theme.mode ? theme.mode === 'dark' : theme.night))

function paint() {
  const dark = isDark.value && !theme.printing // 打印永远用日间的颜色：深底又费墨又看不清
  document.documentElement.classList.toggle('dark', dark)
  document.documentElement.classList.toggle('printing', theme.printing) // 打印时 .night、.keep 也不用紫色
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', BAR[dark ? 'dark' : 'day'])
}

export function toggleTheme() {
  theme.mode = isDark.value ? 'day' : 'dark'
  try { localStorage.setItem('theme', theme.mode) } catch { /* 存不了就只在这一次有效 */ }
  paint()
}

export function installTheme(router) {
  paint()
  router.afterEach((to, from, failure) => {
    if (failure) return
    theme.night = to.matched.some((r) => r.meta.night)
    paint()
  })
  window.addEventListener('beforeprint', () => { theme.printing = true; paint() })
  window.addEventListener('afterprint', () => { theme.printing = false; paint() })
  // 别的标签页改了，这边跟着变
  window.addEventListener('storage', (e) => {
    if (e.key !== 'theme' && e.key !== null) return
    theme.mode = read()
    paint()
  })
}
