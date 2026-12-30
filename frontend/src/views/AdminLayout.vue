<script setup>
// 系统管理（公司级，只有系统管理员）：厂部管理、系统设置、账号与权限、术语表、操作记录、意见反馈。
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElOption, ElSelect } from 'element-plus'
import MicaHeader from '../components/MicaHeader.vue'
import { localName } from '../i18n'
import { themeChosen } from '../theme'
import { enterDept } from '../plants'
import { useAuth } from '../stores/auth'
import { unitBack } from '../unitBack'

const { t } = useI18n()
const auth = useAuth()
const route = useRoute()
const router = useRouter()

const items = computed(() => [
  { name: 'org', label: t('plant.divisions') }, { name: 'org-roster', label: t('roster.title') }, { name: 'settings', label: t('sys.title') },
  { name: 'accounts', label: t('people.accounts') }, { name: 'glossary', label: t('nav2.glossary') },
  { name: 'audit', label: t('nav.audit') }, { name: 'feedback', label: t('fb.title') },
])
const isOn = (name) => route.matched.some((r) => r.name === name)
// 账号、角色里有一部分按班组分：在这里选看哪个班组
const byUnit = computed(() => isOn('accounts') && auth.multiDept)

// 从班组页面进来的：回到那个班组刚才那一页（在这里换看过别的班组的，回它的首页）
const backUnit = computed(() => unitBack.value?.user === auth.user?.id && auth.departments.find((d) => d.is_active && d.id === unitBack.value?.dept))
const goBack = () => (auth.dept === backUnit.value.id ? router.push(unitBack.value.path) : enterDept(auth, router, backUnit.value.id))

async function switchUnit(id) {
  const back = route.fullPath
  // 和单位页面换班组一样：先离开当前页面（有没保存的改动会先问），再换，再回来
  if (await router.push({ name: 'org' })) return
  auth.setDept(id)
  await router.push(back)
}
</script>

<template>
  <div class="admin-layout">
    <MicaHeader />
    <nav :class="['sub', { keep: !themeChosen }]">
      <router-link v-for="x in items" :key="x.name" :to="{ name: x.name }" :class="['chip', { on: isOn(x.name) }]">{{ x.label }}</router-link>
      <button v-if="backUnit" type="button" class="chip back" @click="goBack">← {{ t('plant.backTo', { n: localName(backUnit) }) }}</button>
      <el-select v-if="byUnit" :model-value="auth.dept" class="unit" @change="switchUnit">
        <el-option v-for="d in auth.departments.filter((x) => x.is_active)" :key="d.id" :value="d.id" :label="localName(d)" />
      </el-select>
    </nav>
    <main><router-view :key="auth.dept" /></main>
  </div>
</template>

<style scoped>
.sub { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 10px 16px; background: var(--el-bg-color); border-bottom: 1px solid var(--el-border-color-light); }
.chip { padding: 7px 16px; border: 1px solid var(--el-border-color); border-radius: 5px; color: var(--el-text-color-primary); text-decoration: none; white-space: nowrap; }
.chip.on { background: var(--chip-on-bg); border-color: var(--chip-on-bg); color: var(--chip-on-text); }
.back { margin-left: auto; background: none; font: inherit; cursor: pointer; }
.unit { width: 200px; margin-left: auto; }
.back + .unit { margin-left: 0; }
main { padding: 16px; }
@media (max-width: 767px) { .sub { gap: 6px; } .chip { padding: 6px 10px; } .back { margin-left: 0; white-space: normal; text-align: left; } .unit { width: 100%; } main { padding: 10px; } }
</style>
