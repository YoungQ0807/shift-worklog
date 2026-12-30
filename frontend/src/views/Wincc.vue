<script setup>
// WinCC 监控：嵌入纯 HTML 页面 public/wincc-app/（也能单独全屏打开），数据走 /api/wincc。
// 这一层只管：跟着系统切语言、离开前问一下没保存的画面、登录过期。
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { useI18n } from 'vue-i18n'
import api from '../api'
import { menuName } from '../branding'
import { confirmBox } from '../confirm'
import { useAuth } from '../stores/auth'

const { t, locale } = useI18n()
const auth = useAuth()
const frame = ref(null)
const app = () => frame.value?.contentWindow?.winccApp
const src = `/wincc-app/index.html?${new URLSearchParams({ lang: locale.value })}` // 之后换语言直接调里面的函数，不重新加载

// 占满顶栏（手机还有底部标签栏）以外的空间
const box = ref(null)
const height = ref(400)
function fit() {
  if (!box.value) return
  const top = box.value.getBoundingClientRect().top + window.scrollY
  height.value = Math.max(320, window.innerHeight - top - parseFloat(getComputedStyle(box.value.parentElement).paddingBottom || 0))
}
const watcher = new ResizeObserver(fit)

// 里面点了全屏：铺满整个窗口（安卓 App、iPhone 没有真全屏也能用），手机竖着拿时把画面转 90° 当横屏看
const full = ref(false)
const turn = ref(false)
function setFull(on, wide) {
  // 压一条历史：手机按返回先退出全屏，不离开监控页
  if (on && !full.value) history.pushState({ ...history.state, winccFull: true }, '')
  else if (!on && full.value && history.state?.winccFull) history.back()
  full.value = on
  turn.value = on && !!wide
}
function onPop() {
  // 退掉的是上面弹窗那条历史时，当前这条还带着全屏标记：不退出全屏
  if (!full.value || history.state?.winccFull) return
  full.value = turn.value = false
  app()?.leaveFull()
}

watch(locale, (l) => app()?.setLang(l))

onBeforeRouteLeave(async () => {
  if (!auth.user || !app()?.dirty()) return true
  try {
    await confirmBox(t('wincc.leave'), menuName('wincc'), {
      type: 'warning', confirmButtonText: t('topo.leaveOk'), cancelButtonText: t('topo.stay'), lockScroll: false,
    })
    return true
  } catch {
    return false
  }
})
// 在里面点、按键也算有人在用：共用手机的「30 分钟没操作自动退出」听的是外层窗口
function onLoad() {
  app()?.setLang(locale.value)
  for (const ev of ['pointerdown', 'keydown']) frame.value.contentWindow.addEventListener(ev, () => window.dispatchEvent(new Event(ev)), { passive: true })
}
// 里面的请求遇到登录过期：让系统自己的请求再碰一次，走统一的「回到登录页」
function onMessage(e) {
  if (e.origin !== location.origin) return
  if (e.data?.type === 'topology-auth') api.get('/auth/me').catch(() => {})
  else if (e.data?.type === 'wincc-full' && e.source === frame.value?.contentWindow) setFull(!!e.data.on, e.data.wide)
}
onMounted(() => {
  window.addEventListener('message', onMessage)
  window.addEventListener('resize', fit)
  window.addEventListener('popstate', onPop)
  // 在单位页面里是顶栏，在 MPP MES 页面里是总顶栏和车间栏
  for (const el of document.querySelectorAll('.topbar, .mica-header, .shop-strip')) watcher.observe(el)
  fit()
})
onBeforeUnmount(() => {
  window.removeEventListener('message', onMessage)
  window.removeEventListener('resize', fit)
  window.removeEventListener('popstate', onPop)
  watcher.disconnect()
})
</script>

<template>
  <div ref="box" class="wincc-page" :class="{ full, turn }" :style="full ? null : { height: height + 'px' }">
    <iframe ref="frame" :src="src" :title="menuName('wincc')" allow="fullscreen; clipboard-write" @load="onLoad" />
  </div>
</template>

<style scoped>
.wincc-page iframe { display: block; width: 100%; height: 100%; border: 0; background: var(--page-bg); }
.wincc-page.full { position: fixed; inset: 0; z-index: 1999; background: var(--page-bg); box-sizing: border-box;
  padding: env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left); /* 让开手机状态栏 */ }
/* 手机竖着、锁不了横屏时：整个画面转 90°（里面的点按、拖动由浏览器换算好） */
@media (orientation: portrait) and (pointer: coarse) and (max-width: 600px) {
  .wincc-page.full.turn iframe { position: absolute; transform-origin: 0 0; transform: rotate(90deg);
    top: env(safe-area-inset-top); left: calc(100% - env(safe-area-inset-right));
    width: calc(100vh - env(safe-area-inset-top) - env(safe-area-inset-bottom)); width: calc(100dvh - env(safe-area-inset-top) - env(safe-area-inset-bottom));
    height: calc(100vw - env(safe-area-inset-left) - env(safe-area-inset-right)); }
}
</style>

<style>
/* 全屏时外层页面不留滚动条的位置（否则右边一条黑边） */
html:has(.wincc-page.full) { overflow: hidden; scrollbar-gutter: auto; }
</style>
