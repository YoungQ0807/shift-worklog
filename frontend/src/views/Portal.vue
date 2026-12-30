<script setup>
// 一个厂的看板（/portal = 选矿厂）：车间栏 + 全厂指标；先列车间，点进车间列出它的单位和此刻在班的班组，点单位进入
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
import ShopRow from '../components/ShopRow.vue'
import Kpi from '../components/Kpi.vue'
import LiveCounts from '../components/LiveCounts.vue'
import '../dashboard.css'
import { ElEmpty } from 'element-plus'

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
const plantName = computed(() => localName((data.value?.plants || auth.plants).find((p) => p.code === plant.value)))
const active = computed(() => (data.value?.departments || []).filter((d) => d.is_active))
const shops = computed(() => (data.value?.workshops || []).filter((w) => w.plant === plant.value))
const unitsOf = (id) => active.value.filter((d) => d.workshop_id === id)
// 车间栏：还没读到时先用已有的，按钮不会晚一步才出来
const rowShops = computed(() => (data.value?.workshops || auth.workshops).filter((w) => w.plant === plant.value))
const shop = computed(() => rowShops.value.find((w) => w.id === Number(route.query.w)))
const deps = computed(() => {
  if (shop.value) return unitsOf(shop.value.id)
  return plant.value === 'concentrator' ? active.value.filter((d) => !d.workshop_id) : []
})
const openShop = (w) => router.push({ name: route.name, params: route.params, query: { w: w.id } })
const overview = computed(() => !!auth.user && auth.can('overview.view'))
const liveUnits = computed(() => active.value.filter((d) => shops.value.some((w) => w.id === d.workshop_id)
  || (plant.value === 'concentrator' && !d.workshop_id)).map((d) => d.id))
const KPIS = { mining: ['oreOut'], concentrator: ['ore', 'cuGrade', 'cuRec', 'auRec', 'conc'], market: ['cuSale', 'auSale'] }
const last = getDept()

async function enter(d) {
  const loggedIn = !!localStorage.getItem('token') && (await auth.restore())
  if (loggedIn && !auth.allowedDept(d.id)) {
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
  <div class="dash-page">
  <MicaHeader />
  <ShopRow v-if="rowShops.length || plant === 'concentrator'" :plant="plant" :shops="rowShops" :active="shop ? shop.id : 'all'" />
  <main>
    <div class="dash-card head">
      <h1>{{ shop ? localName(shop) : plantName }}</h1>
      <span>{{ shop ? t('plant.chooseUnit') : shops.length ? t('dept.choose') : '' }}</span>
      <router-link v-if="shop && auth.canShop(shop.id)" class="manage" :to="{ name: 'shop-manage', params: { id: shop.id } }">{{ t('plant.shopManage') }}</router-link>
      <router-link v-else-if="!shop && auth.canPlant(plant)" class="manage" :to="{ name: 'plant-manage', params: { plant } }">{{ t('plant.manage') }}</router-link>
    </div>
    <template v-if="!shop && overview">
      <div class="dash-grid"><Kpi v-for="k in KPIS[plant] || []" :key="k" :name="k" /></div>
      <LiveCounts v-if="liveUnits.length" :units="liveUnits" />
    </template>
    <el-empty v-if="!loading && !deps.length && (shop || !shops.length)" :description="shop ? t('plant.noUnits') : t('plant.empty')" />
    <div v-rove v-loading="loading" class="grid" element-loading-background="transparent">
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
  </main>
  </div>
</template>

<style scoped>
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(240px, 100%), 1fr)); gap: 12px; }
.card {
  display: flex; flex-direction: column; gap: 10px; text-align: left; padding: 14px; border-radius: 8px;
  border: 1px solid var(--el-border-color-light); background: var(--el-bg-color); color: var(--el-text-color-primary); cursor: pointer; font-family: inherit; font-size: 14px;
}
.card:hover { border-color: var(--dash-hover); }
.card.last { border-color: var(--dash-hover); }
.card.shop { border-top: 3px solid var(--dash-accent); }
.name { font-size: 18px; font-weight: 600; }
.duty { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; min-height: 24px; }
.foot { display: flex; justify-content: space-between; align-items: center; margin-top: auto; }
.go { color: var(--dash-go); }
.muted { color: var(--el-text-color-secondary); }
.manage { margin-left: auto; padding: 6px 16px; border: 1px solid var(--dash-accent); border-radius: 5px; color: var(--dash-btn-text); text-decoration: none; white-space: nowrap; }
</style>
