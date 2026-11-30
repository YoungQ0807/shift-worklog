// 在安卓 App（mobile/，Capacitor 外壳）里打开时：User-Agent 带「WorkRecordApp/版本号」
const m = navigator.userAgent.match(/WorkRecordApp\/([\w.-]+)/)
export const appVersion = m ? m[1] : null
export const inApp = !!appVersion

// App 自己的「填服务器地址」页（打包在 App 里，Capacitor 本地地址）
export function openAppSetup() {
  location.href = 'https://localhost/index.html?setup=1'
}
// 有没有新版本、怎么更新：components/AppUpdate.vue
