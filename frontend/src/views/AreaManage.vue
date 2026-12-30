<script setup>
// 厂部管理（/plant/:plant/manage：本厂部的车间）和车间管理（/workshop/:id/manage：本车间的班组）。
// 管理员由系统管理员在同一页指定。能进谁由后端判定，这里只是不显示没用的内容。
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import AreaAdminsCard from '../components/AreaAdminsCard.vue'
import AreaRoster from '../components/AreaRoster.vue'
import GroupsCard from '../components/GroupsCard.vue'
import MicaHeader from '../components/MicaHeader.vue'
import WorkshopsCard from '../components/WorkshopsCard.vue'
import { localName } from '../i18n'
import { useAuth } from '../stores/auth'

const { t } = useI18n()
const auth = useAuth()
const route = useRoute()
const ready = ref(false)
onMounted(async () => {
  await auth.loadTeams()
  ready.value = true
})

const shop = computed(() => auth.workshops.find((w) => w.id === Number(route.params.id)))
const code = computed(() => route.params.plant || shop.value?.plant)
const plant = computed(() => auth.plants.find((p) => p.code === code.value))
const isShop = computed(() => route.name === 'shop-manage')
const allowed = computed(() => (isShop.value ? !!shop.value && auth.canShop(shop.value.id) : !!plant.value && auth.canPlant(code.value)))
const back = computed(() => ({ name: 'plant', params: { plant: code.value || 'concentrator' }, query: isShop.value ? { w: route.params.id } : {} }))
</script>

<template>
  <div class="area-manage">
    <MicaHeader />
    <main>
      <div class="bar">
        <router-link :to="back">← {{ t('plant.back') }}</router-link>
        <h1 v-if="ready && allowed">{{ isShop ? localName(shop) : localName(plant) }} · {{ t(isShop ? 'plant.shopManage' : 'plant.manage') }}</h1>
      </div>
      <template v-if="ready && allowed">
        <template v-if="isShop">
          <GroupsCard :key="shop.id" :workshop="shop.id" />
          <AreaAdminsCard v-if="auth.isAdmin" :target="{ workshop_id: shop.id }" :title="t('plant.shopAdmins')" />
          <AreaRoster :key="`w${shop.id}`" :workshop="shop.id" />
        </template>
        <template v-else>
          <WorkshopsCard :key="code" :plant="code" />
          <!-- 不归任何车间的班组直接列在选矿厂下面 -->
          <GroupsCard v-if="code === 'concentrator' && auth.departments.some((d) => !d.workshop_id)" />
          <AreaAdminsCard v-if="auth.isAdmin && plant.id" :target="{ plant_id: plant.id }" :title="t('plant.plantAdmins')" />
          <AreaRoster :key="code" :plant="code" />
        </template>
      </template>
      <p v-else-if="ready" class="muted">{{ t('plant.notYours') }}</p>
    </main>
  </div>
</template>

<style scoped>
main { padding: 16px; }
.bar { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; margin-bottom: 12px; }
h1 { font-size: 20px; margin: 0; }
.muted { color: var(--el-text-color-secondary); }
@media (max-width: 767px) { main { padding: 10px; } }
</style>
