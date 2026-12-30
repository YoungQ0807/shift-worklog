<script setup>
// 选矿厂的车间栏：各车间，加上 MPP MES 和「全厂」两个固定按钮（默认排最前）。
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { localName } from '../i18n'
import { fixedName, navRow } from '../navRow'
import { useAuth } from '../stores/auth'

const props = defineProps({
  plant: { type: String, default: 'concentrator' },
  shops: { type: Array, default: () => [] },
  active: { type: [String, Number], default: 'all' },
})
const { t, locale } = useI18n()
const auth = useAuth()
const mes = computed(() => props.plant === 'concentrator' && (auth.can('wincc.view') || auth.can('wincc.edit')) && !!auth.user)
const to = (query) => ({ name: 'plant', params: { plant: props.plant }, query })
const chips = computed(() => navRow(
  props.shops.map((w) => ({ key: w.id, label: localName(w), to: to({ w: w.id }) })),
  ['mes', 'whole'], auth.fixed,
).flatMap((x) => {
  if (!x.fixed) return [x]
  if (auth.fixed[x.key]?.hidden || (x.key === 'mes' && !mes.value)) return []
  const label = fixedName(auth.fixed, x.key, locale.value) || (x.key === 'mes' ? 'MPP MES' : t('plant.allPlant'))
  return [{ key: x.key, label, to: x.key === 'mes' ? { name: 'wincc' } : to({}) }]
}))
const isOn = (key) => props.active === (key === 'whole' ? 'all' : key)
</script>

<template>
  <div class="shop-strip"><nav class="shop-row">
    <router-link v-for="c in chips" :key="c.key" :to="c.to" :class="['chip', { on: isOn(c.key) }]">{{ c.label }}</router-link>
  </nav></div>
</template>

<style scoped>
/* 整条在这里定（边距、大屏放大），选矿厂页和 MPP MES 页一样，点来点去按钮不变大小、不挪位置 */
.shop-strip { padding: 12px 16px 0; background: var(--page-bg); }
@media (min-width: 1700px) { .shop-strip { zoom: 1.2; } }
@media (min-width: 2300px) { .shop-strip { zoom: 1.5; } }
.shop-row { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { padding: 7px 18px; border: 1px solid var(--el-border-color-light); border-radius: 5px; background: var(--el-bg-color); color: var(--el-text-color-primary); text-decoration: none; }
.chip { white-space: nowrap; }
@media (max-width: 767px) { .shop-row { flex-wrap: nowrap; overflow-x: auto; } .chip { padding: 7px 12px; } }
.chip.on { background: var(--chip-on-bg); border-color: var(--chip-on-bg); color: var(--chip-on-text); }
</style>
