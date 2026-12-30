<script setup>
// 监控视频拓扑图：嵌入静态程序 public/camera-app/，数据走 /api/camera-topology。
// 这一层只管：跟着系统切语言、离开前把刚改的存上、登录过期。每次修改由里面的程序自动保存。
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { useI18n } from 'vue-i18n'
import api from '../api'
import { menuName } from '../branding'
import { useAuth } from '../stores/auth'
import { confirmBox } from '../confirm'

const { t, locale } = useI18n()
const auth = useAuth()
const frame = ref(null)
const app = () => frame.value?.contentWindow?.TOPOLOGY
const src = `/camera-app/index.html?${new URLSearchParams({ lang: locale.value })}` // 之后换语言直接调里面的函数，不重新加载

// 占满顶栏（手机还有底部标签栏）以外的空间；顶栏折行、出现离线提示时跟着变
const box = ref(null)
const height = ref(400)
function fit() {
  if (!box.value) return
  const top = box.value.getBoundingClientRect().top + window.scrollY
  height.value = Math.max(320, window.innerHeight - top - parseFloat(getComputedStyle(box.value.parentElement).paddingBottom || 0))
}
const watcher = new ResizeObserver(fit)

watch(locale, (l) => app()?.setLang(l))

onBeforeRouteLeave(async () => {
  if (!auth.user || !app()?.dirty() || await app().flush()) return true
  try {
    await confirmBox(t('topo.leaveCamera'), menuName('camera_topology'), {
      type: 'warning', confirmButtonText: t('topo.leaveOk'), cancelButtonText: t('topo.stay'), lockScroll: false,
    })
    return true
  } catch {
    return false
  }
})
// 里面的请求遇到登录过期：让系统自己的请求再碰一次，走统一的「回到登录页」
function onMessage(e) {
  if (e.origin === location.origin && e.data?.type === 'topology-auth') api.get('/auth/me').catch(() => {})
}
onMounted(() => {
  window.addEventListener('message', onMessage)
  window.addEventListener('resize', fit)
  watcher.observe(document.querySelector('.topbar'))
  fit()
})
onBeforeUnmount(() => {
  window.removeEventListener('message', onMessage)
  window.removeEventListener('resize', fit)
  watcher.disconnect()
})
</script>

<template>
  <div ref="box" class="camera-topology-page" :style="{ height: height + 'px' }">
    <iframe ref="frame" :src="src" :title="menuName('camera_topology')" allow="fullscreen" @load="app()?.setLang(locale)" />
  </div>
</template>

<style scoped>
.camera-topology-page iframe { display: block; width: 100%; height: 100%; border: 0; background: var(--page-bg); }
</style>
