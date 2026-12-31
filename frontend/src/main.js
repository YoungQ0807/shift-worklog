import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { ElLoading, ElMessage } from 'element-plus'
import { h } from 'vue'
import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import './theme.css'
import App from './App.vue'
import router from './router'
import { i18n, personName, setLang } from './i18n'
import './style.css'
import { inApp } from './nativeApp'
import { saveOrThrow } from './saveFile'
import { installTheme } from './theme'
import { installBackClose } from './backClose'
import { installPinchZoom } from './pinchZoom'
import { installSelectClose } from './selectClose'
import { installKeyboard, vPress, vRove } from './keyboard'

setLang(i18n.global.locale.value)
installTheme(router)

const app = createApp(App).use(createPinia()).use(router).use(i18n).use(ElLoading).use(ElMessage)
app.config.globalProperties.$pn = personName // 模板里显示人名用 $pn(name)：自带管理员跟着语言显示
app.directive('rove', vRove) // 方向键在列表 / 表格里移动（只在电脑上，见 keyboard.js）
app.directive('press', vPress) // 不是按钮但能点的东西：能用键盘停到、回车点它
app.mount('#app')
installKeyboard()
if (inApp) window.__wrSave = saveOrThrow // 嵌进来的独立页面在 App 里下载用（见 saveFile.js）

// 安卓 App / 装到主屏幕的 PWA：返回键先关弹窗、抽屉（见 backClose.js）
if (inApp || window.matchMedia?.('(display-mode: standalone)').matches) installBackClose()
// 看大图两指缩放（手机浏览器和 App 都用）
if ('ontouchstart' in window) installPinchZoom()
// 手机上下拉框：再点一次、点它的标题、滑动页面都收起
if ('ontouchstart' in window) installSelectClose()

// PWA：注册 Service Worker；有新版本时提示，由用户点「刷新」（避免冲掉正在填的表单）
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  import('virtual:pwa-register').then(({ registerSW }) => {
    const updateSW = registerSW({
      async onNeedRefresh() {
        const [{ ElButton }, { ElNotification }] = await Promise.all([
          import('element-plus/es/components/button/index'),
          import('element-plus/es/components/notification/index'),
        ])
        const t = i18n.global.t
        const n = ElNotification({
          title: t('pwa.newVersion'), duration: 0, type: 'info',
          message: h('div', [h('span', t('pwa.newVersionHint') + ' '),
            h(ElButton, { size: 'small', type: 'primary', onClick: () => { n.close(); updateSW(true) } }, () => t('pwa.reload'))]),
        })
      },
    })
  })
}
