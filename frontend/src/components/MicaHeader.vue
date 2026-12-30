<script setup>
// 总览、各厂看板、MPP MES 共用的顶栏：总览 / 采矿厂 / 选矿厂 / 市场处固定在最上面。
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElButton } from 'element-plus'
import { appTitle } from '../branding'
import { localName } from '../i18n'
import { useLogout } from '../logout'
import { fixedName, navRow } from '../navRow'
import { useAuth } from '../stores/auth'
import LangSwitch from './LangSwitch.vue'
import ThemeSwitch from './ThemeSwitch.vue'
import { themeChosen } from '../theme'

const { t, locale } = useI18n()
const auth = useAuth()
const route = useRoute()

const tabs = computed(() => navRow(
  auth.plants.map((p) => ({ key: p.code, label: localName(p), to: { name: 'plant', params: { plant: p.code } } })),
  ['overview', 'ask', 'admin'], auth.fixed,
).flatMap((x) => {
  if (!x.fixed) return [x]
  const show = x.key === 'overview' ? auth.can('overview.view') : !!auth.user && auth.isAdmin
  if (!show || auth.fixed[x.key]?.hidden) return []
  const name = { overview: 'overview', ask: 'company-ask', admin: 'org' }[x.key]
  return [{ ...x, label: fixedName(auth.fixed, x.key, locale.value), to: { name } }]
}))
const current = computed(() => {
  if (route.meta.system) return 'admin'
  if (route.name === 'overview') return 'overview'
  if (route.name === 'company-ask') return 'ask'
  if (route.name === 'plant') return route.params.plant
  return 'concentrator' // /portal、MPP MES
})

const logout = useLogout()
onMounted(() => { auth.loadNav() })
</script>

<template>
  <header :class="['mica-header', { night: !themeChosen }]">
    <span class="name">{{ appTitle(locale) }}</span>
    <nav>
      <router-link v-for="x in tabs" :key="x.key" :to="x.to" :class="['tab', { on: x.key === current }]">{{ x.label || t('plant.' + x.key) }}</router-link>
    </nav>
    <span class="right">
      <ThemeSwitch />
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
  background: var(--bar-bg); border-bottom: 2px solid var(--bar-line); color: var(--bar-text); padding: 8px 16px;
}
.name { color: var(--bar-name); font-size: 20px; font-weight: 700; }
nav { display: flex; flex-wrap: wrap; gap: 4px; }
.tab { color: var(--bar-link); text-decoration: none; padding: 8px 14px; border-radius: 5px; font-weight: 600; }
.tab.on { background: var(--bar-on); color: var(--bar-on-text); }
.right { display: flex; align-items: center; gap: 12px; margin-left: auto; }
.user { font-size: 14px; }
@media (min-width: 1700px) { .mica-header { zoom: 1.2; } }
@media (min-width: 2300px) { .mica-header { zoom: 1.5; } }
/* 手机：名称和语言一行，标签另起一行，放不下就换行（不横着滑，免得有的标签看不见） */
@media (max-width: 767px) {
  .mica-header { padding-top: calc(8px + env(safe-area-inset-top)); column-gap: 8px; }
  .right { gap: 6px; } /* 塞语：名称、切换、语言、退出要在一行里 */
  .right :deep(.theme-btn) { padding: 4px 0; }
  nav { order: 3; width: 100%; }
  .tab { white-space: nowrap; padding: 7px 10px; }
  .user { display: none; }
}
</style>
