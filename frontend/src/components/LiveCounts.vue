<script setup>
// MICA 现有数据的个数：任务、在岗、故障、备件。units = 要算哪些单位（不给 = 全部）。
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import api from '../api'

const props = defineProps({ units: { type: Array, default: null } })
const { t } = useI18n()
const data = ref(null)
async function load() {
  try { data.value = (await api.get('/dashboard', { silent: true })).data } catch { /* 断网时保留上次的 */ }
}
let timer
onMounted(() => { load(); timer = setInterval(load, 60 * 1000) })
onUnmounted(() => clearInterval(timer))
const sum = (key) => (data.value
  ? data.value.units.filter((u) => !props.units || props.units.includes(u.id)).reduce((n, u) => n + u[key], 0)
  : '')
const groups = computed(() => [
  { title: 'tasks', items: [['inProgress', 'in_progress'], ['notStarted', 'not_started'], ['overdue', 'overdue'], ['faults', 'faults_month']] },
  { title: 'people', items: [['onDuty', 'on_duty'], ['sparePending', 'spare_pending'], ['lowStock', 'low_stock']] },
])
</script>

<template>
  <div class="dash-grid wide">
    <article v-for="g in groups" :key="g.title" class="dash-card">
      <h2>{{ t('plant.' + g.title) }}</h2>
      <div class="dash-boxes">
        <div v-for="[label, key] in g.items" :key="key"><small>{{ t('plant.' + label) }}</small><b>{{ sum(key) }}</b></div>
      </div>
    </article>
  </div>
</template>
