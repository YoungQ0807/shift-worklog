<script setup>
// 选矿厂页面最上面一排：「全厂」和 MPP MES 两个固定按钮。各车间在页面的标题卡片里（用户 2026-12-31）。
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { fixedName, navRow } from '../navRow'
import { useAuth } from '../stores/auth'
import '../dashboard.css'

const props = defineProps({
  plant: { type: String, default: 'concentrator' },
  active: { type: [String, Number], default: 'all' },
})
const { t, locale } = useI18n()
const auth = useAuth()
const mes = computed(() => props.plant === 'concentrator' && (auth.can('wincc.view') || auth.can('wincc.edit')) && !!auth.user)
const to = (query) => ({ name: 'plant', params: { plant: props.plant }, query })
const chips = computed(() => navRow(
  [], ['mes', 'whole'], auth.fixed,
).flatMap((x) => {
  if (auth.fixed[x.key]?.hidden || (x.key === 'mes' && !mes.value)) return []
  const label = fixedName(auth.fixed, x.key, locale.value) || (x.key === 'mes' ? 'MPP MES' : t('plant.allPlant'))
  return [{ key: x.key, label, to: x.key === 'mes' ? { name: 'wincc' } : to({}) }]
}))
const isOn = (key) => props.active === (key === 'whole' ? 'all' : key)
</script>

<template>
  <div class="shop-strip"><nav class="shop-row">
    <router-link v-for="c in chips" :key="c.key" :to="c.to" :class="['shop-chip', { on: isOn(c.key) }]">{{ c.label }}</router-link>
  </nav></div>
</template>

<style scoped>
/* 整条在这里定（边距、大屏放大），选矿厂页和 MPP MES 页一样，点来点去按钮不变大小、不挪位置 */
.shop-strip { padding: 12px 16px 0; background: var(--page-bg); }
@media (min-width: 1700px) { .shop-strip { zoom: 1.2; } }
@media (min-width: 2300px) { .shop-strip { zoom: 1.5; } }
.shop-row { display: flex; flex-wrap: wrap; gap: 8px; }
@media (max-width: 767px) { .shop-row { flex-wrap: nowrap; overflow-x: auto; } }
</style>
