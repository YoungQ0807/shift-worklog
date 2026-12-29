<script setup>
// 厂级导航：运营总览 / 采矿厂 / 选矿厂 / 市场处。点一个厂：能进的车间直接进首页，没有就打开那个厂的车间列表。
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { PLANTS, enterDept } from '../plants'
import { useAuth } from '../stores/auth'

const { t } = useI18n()
const auth = useAuth()
const route = useRoute()
const router = useRouter()

const active = computed(() => {
  if (route.name === 'overview') return 'overview'
  if (route.name === 'plant') return route.params.plant
  return auth.currentDept?.plant
})
const items = computed(() => [...(auth.can('overview.view') ? ['overview'] : []), ...PLANTS])

function open(key) {
  if (key === 'overview') return router.push({ name: 'overview' })
  const inside = auth.departments.filter((d) => d.is_active && d.plant === key)
  const target = inside.find((d) => d.id === auth.dept)
    || (auth.canSwitchDept ? inside[0] : inside.find((d) => d.id === auth.user?.department_id))
  return target ? enterDept(auth, router, target.id) : router.push({ name: 'plant', params: { plant: key } })
}
</script>

<template>
  <nav class="plant-bar">
    <button v-for="key in items" :key="key" type="button" :class="['plant-item', { on: key === active }]"
      :aria-current="key === active ? 'page' : undefined" @click="open(key)">{{ t('plant.' + key) }}</button>
  </nav>
</template>

<style scoped>
.plant-bar {
  display: flex; gap: 4px; overflow-x: auto; background: #3d1f63; border-bottom: 3px solid #c9a227; padding: 4px 16px;
}
.plant-item {
  flex: none; background: none; border: 0; border-radius: 4px; color: #e4d6f5; font: inherit; font-size: 14px;
  padding: 6px 14px; cursor: pointer;
}
.plant-item.on { background: #c9a227; color: #2b1446; font-weight: 600; }
@media (max-width: 767px) {
  .plant-bar { gap: 2px; padding-inline: 8px; }
  .plant-item { padding: 6px 7px; font-size: 13px; }
}
</style>
