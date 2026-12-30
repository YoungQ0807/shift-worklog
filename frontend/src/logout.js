// 退出登录（两个顶栏共用）：先把离线待提交的记录发出去；手动退出还有没发完的要确认。
// 班组账号（共用手机）30 分钟没操作自动退出。要在组件的 setup 里调用。
import { computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElLoading } from 'element-plus'
import { confirmBox } from './confirm'
import { net } from './net'
import { useAuth } from './stores/auth'
import { useOutbox, waitForSync } from './stores/outbox'

let loggingOut = false

export function useLogout() {
  const { t } = useI18n()
  const auth = useAuth()
  const outbox = useOutbox()
  const router = useRouter()

  async function finishLogout(idle = false) {
    if (loggingOut || !auth.user) return
    loggingOut = true
    const session = localStorage.getItem('token')
    try {
      if (outbox.count) {
        const loading = ElLoading.service({ fullscreen: true, text: t('outbox.logoutSending') })
        try {
          await waitForSync(outbox.syncAll(), 8000)
        } catch {
          // 发送失败时保留待发送记录，并继续退出流程。
        } finally {
          loading.close()
        }

        const n = outbox.count
        if (n && !idle && localStorage.getItem('token') === session) {
          try {
            const title = t(outbox.online && net.online ? 'outbox.title' : 'outbox.offline')
            await confirmBox(t('outbox.logoutPending', { n }), title, {
              type: 'warning',
              confirmButtonText: t('outbox.logoutAnyway'),
              cancelButtonText: t('common.cancel'),
              lockScroll: false,
            })
          } catch {
            return
          }
        }
      }
      if (localStorage.getItem('token') !== session) return
      auth.logout()
      await router.push({ name: 'login' }) // 先离开当前页面，免得它在没有登录用户时又去加载数据
      await outbox.refresh()
    } finally {
      loggingOut = false
    }
  }

  const teamLogin = computed(() => auth.user?.role_info?.login_mode === 'pin')
  let lastActive = Date.now()
  const touch = () => { lastActive = Date.now() }
  let timer
  onMounted(() => {
    ;['pointerdown', 'keydown'].forEach((ev) => window.addEventListener(ev, touch, { passive: true }))
    timer = setInterval(() => { if (teamLogin.value && Date.now() - lastActive > 30 * 60 * 1000) finishLogout(true) }, 60 * 1000)
  })
  onUnmounted(() => {
    ;['pointerdown', 'keydown'].forEach((ev) => window.removeEventListener(ev, touch))
    clearInterval(timer)
  })
  return () => finishLogout()
}
