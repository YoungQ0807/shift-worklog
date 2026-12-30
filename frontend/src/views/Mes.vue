<script setup>
// MPP MES（原「WinCC 监控」）：放在选矿厂车间栏最前面；班组菜单里也有（/mes，直接用 Wincc.vue）。
import { computed, onMounted } from 'vue'
import MicaHeader from '../components/MicaHeader.vue'
import ShopRow from '../components/ShopRow.vue'
import { useAuth } from '../stores/auth'
import Wincc from './Wincc.vue'

const auth = useAuth()
const shops = computed(() => auth.workshops.filter((w) => w.plant === 'concentrator'))
onMounted(() => { auth.loadTeams().catch(() => {}) })
</script>

<template>
  <div class="mes-page">
    <MicaHeader />
    <ShopRow :shops="shops" active="mes" />
    <div class="body"><Wincc /></div>
  </div>
</template>

<style scoped>
.mes-page { background: var(--page-bg); }
.mes-page .body { padding: 8px 16px; }
</style>
