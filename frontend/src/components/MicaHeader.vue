<script setup>
// 总览、各厂看板、MPP MES 共用的顶栏：总览 / 采矿厂 / 选矿厂 / 市场处固定在最上面。
import { computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElButton } from 'element-plus'
import { appTitle } from '../branding'
import { PLANTS } from '../plants'
import { useAuth } from '../stores/auth'
import LangSwitch from './LangSwitch.vue'

const { t, locale } = useI18n()
const auth = useAuth()
const route = useRoute()
const router = useRouter()

const tabs = computed(() => [
  ...(auth.can('overview.view') ? [{ key: 'overview', to: { name: 'overview' } }] : []),
  ...PLANTS.map((p) => ({ key: p, to: { name: 'plant', params: { plant: p } } })),
  ...(auth.user && auth.isAdmin ? [{ key: 'admin', to: { name: 'settings' } }] : []),
])
const current = computed(() => {
  if (route.name === 'overview') return 'overview'
  if (route.name === 'plant') return route.params.plant
  return 'concentrator' // /portal、MPP MES
})

function logout() {
  auth.logout()
  router.push({ name: 'login' })
}
// 班组账号（共用手机）和里面的页面一样：30 分钟没操作自动退出
let lastActive = Date.now()
const touch = () => { lastActive = Date.now() }
let timer
onMounted(() => {
  ;['pointerdown', 'keydown'].forEach((ev) => window.addEventListener(ev, touch, { passive: true }))
  timer = setInterval(() => {
    if (auth.user?.role_info?.login_mode === 'pin' && Date.now() - lastActive > 30 * 60 * 1000) logout()
  }, 60 * 1000)
})
onUnmounted(() => {
  ;['pointerdown', 'keydown'].forEach((ev) => window.removeEventListener(ev, touch))
  clearInterval(timer)
})
</script>

<template>
  <header class="mica-header">
    <span class="name">{{ appTitle(locale) }}</span>
    <nav>
      <router-link v-for="x in tabs" :key="x.key" :to="x.to" :class="['tab', { on: x.key === current }]">{{ t('plant.' + x.key) }}</router-link>
    </nav>
    <span class="right">
      <LangSwitch />
      <template v-if="auth.user">
        <span class="user">{{ $pn(auth.user.display_name) }}</span>
        <el-button size="small" @click="logout">{{ t('plant.logout') }}</el-button>
      </template>
    </span>
  </header>
</template>

<style scoped>
.mica-header {
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px;
  background: #171031; border-bottom: 2px solid #c9a227; color: #fff; padding: 8px 16px;
}
.name { color: #ffd76a; font-size: 20px; font-weight: 700; }
nav { display: flex; flex-wrap: wrap; gap: 4px; }
.tab { color: #fff; text-decoration: none; padding: 8px 14px; border-radius: 5px; font-weight: 600; }
.tab.on { background: #5b2a86; color: #ffe08a; }
.right { display: flex; align-items: center; gap: 12px; margin-left: auto; }
.user { font-size: 14px; }
/* 手机：名称和语言一行，四个标签另起一行横着滑 */
@media (max-width: 767px) {
  .mica-header { padding-top: calc(8px + env(safe-area-inset-top)); }
  nav { order: 3; width: 100%; flex-wrap: nowrap; overflow-x: auto; }
  .tab { white-space: nowrap; padding: 7px 10px; }
  .user { display: none; }
}
</style>
