<script setup>
// 网络拓扑图：嵌入静态程序 public/topology-app/（原来单独用的 HTML 台账），数据走 /api/topology。
// 这一层只管：跟着系统切语言、?device= 定位设备（AI 问答的来源点过来）、没保存就离开时先问、登录过期。
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import api from '../api'
import { menuName } from '../branding'
import { useAuth } from '../stores/auth'
import { confirmBox } from '../confirm'

const { t, locale } = useI18n()
const route = useRoute()
const auth = useAuth()
const frame = ref(null)
const app = () => frame.value?.contentWindow?.TOPOLOGY
// 只用打开时的值：之后换语言、换设备都直接调里面的函数，不重新加载，免得丢修改
const src = `/topology-app/index.html?${new URLSearchParams({ lang: locale.value, device: String(route.query.device || '') })}`

// 占满顶栏（手机还有底部标签栏）以外的空间；顶栏折行、出现离线提示时跟着变
const box = ref(null)
const height = ref(400)
function fit() {
  if (!box.value) return
  const top = box.value.getBoundingClientRect().top + window.scrollY
  height.value = Math.max(320, window.innerHeight - top - parseFloat(getComputedStyle(box.value.parentElement).paddingBottom || 0)) // 手机：main 给底部标签栏留的位置
}
const watcher = new ResizeObserver(fit)

watch(locale, (l) => app()?.setLang(l))
watch(() => route.query.device, (d) => { if (d) app()?.open(String(d)) })

onBeforeRouteLeave(async () => {
  if (!auth.user || !app()?.dirty()) return true
  app().keepDraft()
  try {
    await confirmBox(t('topo.leave'), menuName('topology'), {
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
  app()?.keepDraft() // 切换车间会直接重建页面，不经过上面的询问
  window.removeEventListener('message', onMessage)
  window.removeEventListener('resize', fit)
  watcher.disconnect()
})
</script>

<template>
  <div ref="box" class="topology-page" :style="{ height: height + 'px' }">
    <iframe ref="frame" :src="src" :title="menuName('topology')" @load="app()?.setLang(locale)" />
  </div>
</template>

<style scoped>
.topology-page iframe { display: block; width: 100%; height: 100%; border: 0; background: var(--page-bg); }
</style>
