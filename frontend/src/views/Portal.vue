<script setup>
// 一个厂的全厂导航页（/portal = 选矿厂）：先列车间，点进车间列出它的单位和此刻在班的班组，点单位进入
// （没登录就去登录页，登录页只列这个单位的班组账号）。不归任何车间的单位直接列在选矿厂下面。
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import api from '../api'
import { getDept } from '../dept'
import { localName } from '../i18n'
import { useAuth } from '../stores/auth'
import MicaHeader from '../components/MicaHeader.vue'
import ShiftTag from '../components/ShiftTag.vue'
import { ElButton, ElEmpty } from 'element-plus'

const { t } = useI18n()
const auth = useAuth()
const router = useRouter()
const route = useRoute()

const data = ref(null)
const loading = ref(true)
async function load() {
  try {
    data.value = (await api.get('/departments', { silent: true })).data
  } finally {
    loading.value = false
  }
}
let timer
onMounted(() => {
  if (localStorage.getItem('token')) auth.restore()
  load()
  timer = setInterval(load, 60 * 1000)
})
onUnmounted(() => clearInterval(timer))

const plant = computed(() => route.params.plant || 'concentrator')
const active = computed(() => (data.value?.departments || []).filter((d) => d.is_active))
const shops = computed(() => (data.value?.workshops || []).filter((w) => w.plant === plant.value))
const unitsOf = (id) => active.value.filter((d) => d.workshop_id === id)
const shop = computed(() => shops.value.find((w) => w.id === Number(route.query.w)))
const deps = computed(() => {
  if (shop.value) return unitsOf(shop.value.id)
  return plant.value === 'concentrator' ? active.value.filter((d) => !d.workshop_id) : []
})
const openShop = (w) => router.push({ name: route.name, params: route.params, query: { w: w.id } })
const upShop = () => router.push({ name: route.name, params: route.params })
const last = getDept()

async function enter(d) {
  const loggedIn = !!localStorage.getItem('token') && (await auth.restore())
  if (loggedIn && auth.user.department_id !== d.id && !auth.canSwitchDept) {
    auth.logout() // 别的车间的账号：退出后用那个车间的账号登录
  }
  auth.setDept(d.id)
  if (auth.user) {
    router.push('/')
  } else {
    router.push({ name: 'login' })
  }
}
</script>

<template>
  <MicaHeader />
  <div class="portal">
    <div class="head">
      <el-button v-if="shop" link type="primary" @click="upShop">← {{ t('plant.' + plant) }}</el-button>
      <el-button v-else-if="auth.user && auth.isWide" link type="primary" @click="router.push({ name: 'mica' })">← {{ t('plant.home') }}</el-button>
      <h1>{{ shop ? localName(shop) : t('plant.' + plant) }}</h1>
    </div>
    <p class="sub">{{ shop ? t('plant.chooseUnit') : t('dept.choose') }}</p>
    <el-empty v-if="!loading && !deps.length && (shop || !shops.length)" :description="shop ? t('plant.noUnits') : t('plant.empty')" />
    <div v-loading="loading" class="grid">
      <template v-if="!shop">
        <button v-for="w in shops" :key="'w' + w.id" type="button" class="card shop" @click="openShop(w)">
          <div class="name">{{ localName(w) }}</div>
          <div class="duty muted">{{ unitsOf(w.id).map(localName).join('、') || t('plant.noUnits') }}</div>
          <div class="foot">
            <span class="muted">{{ t('plant.units', { n: unitsOf(w.id).length }) }}</span>
            <span class="go">{{ t('dept.enter') }} →</span>
          </div>
        </button>
      </template>
      <button v-for="d in deps" :key="d.id" type="button" :class="['card', { last: d.id === last }]" @click="enter(d)">
        <div class="name">{{ localName(d) }}</div>
        <div v-if="d.on_duty_teams.length" class="duty">
          <ShiftTag :kind="data.shift_kind" />
          <span>{{ d.on_duty_teams.map((x) => localName(x)).join(' + ') }}</span>
        </div>
        <div v-else class="duty muted">{{ d.teams ? t('shift.off') : t('dept.noTeams') }}</div>
        <div class="foot">
          <span class="muted">{{ t('dept.teams', { n: d.teams }) }}</span>
          <span class="go">{{ t('dept.enter') }} →</span>
        </div>
      </button>
    </div>
  </div>
</template>

<style scoped>
.portal { max-width: 960px; margin: 0 auto; padding: 24px 16px calc(24px + env(safe-area-inset-bottom)); box-sizing: border-box; }
.head { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; min-height: 56px; }
.head h1 { margin: 0; font-size: 22px; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sub { color: #606266; margin: 8px 0 16px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 14px; min-height: 120px; }
.card {
  display: flex; flex-direction: column; gap: 10px; text-align: left; padding: 18px; border-radius: 10px;
  border: 1px solid #e4e7ed; background: #fff; cursor: pointer; font-family: inherit; font-size: 14px;
  transition: border-color .15s, box-shadow .15s;
}
.card:hover { border-color: #409eff; box-shadow: 0 2px 10px rgba(64, 158, 255, .15); }
.card.last { border-color: #a0cfff; }
.card.shop { border-top: 3px solid #c9a227; }
.name { font-size: 18px; font-weight: 600; color: #303133; }
.duty { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; min-height: 24px; }
.foot { display: flex; justify-content: space-between; align-items: center; margin-top: auto; }
.go { color: #409eff; }
.muted { color: #909399; }
</style>
