<script setup>
// 选矿厂的车间栏：MPP MES 在最前面，然后是全厂和各车间。
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { localName } from '../i18n'
import { useAuth } from '../stores/auth'

const props = defineProps({
  plant: { type: String, default: 'concentrator' },
  shops: { type: Array, default: () => [] },
  active: { type: [String, Number], default: 'all' },
})
const { t } = useI18n()
const auth = useAuth()
const mes = computed(() => props.plant === 'concentrator' && (auth.can('wincc.view') || auth.can('wincc.edit')) && !!auth.user)
const to = (query) => ({ name: 'plant', params: { plant: props.plant }, query })
</script>

<template>
  <nav class="shop-row">
    <router-link v-if="mes" :to="{ name: 'wincc' }" :class="['chip', { on: active === 'mes' }]">MPP MES</router-link>
    <router-link :to="to({})" :class="['chip', { on: active === 'all' }]">{{ t('plant.allPlant') }}</router-link>
    <router-link v-for="w in shops" :key="w.id" :to="to({ w: w.id })" :class="['chip', { on: active === w.id }]">{{ localName(w) }}</router-link>
  </nav>
</template>

<style scoped>
.shop-row { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { padding: 7px 18px; border: 1px solid #38285f; border-radius: 5px; background: #1a1335; color: #eee9fb; text-decoration: none; }
.chip { white-space: nowrap; }
@media (max-width: 767px) { .shop-row { flex-wrap: nowrap; overflow-x: auto; } .chip { padding: 7px 12px; } }
.chip.on { background: #5b2a86; border-color: #5b2a86; color: #ffe08a; }
</style>
