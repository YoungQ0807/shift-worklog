<script setup>
// MPP MES（原「WinCC 监控」）：放在选矿厂车间栏最前面，不再是某个单位里的菜单。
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
    <div class="bar"><ShopRow :shops="shops" active="mes" /></div>
    <div class="body"><Wincc /></div>
  </div>
</template>

<style scoped>
.mes-page .bar { background: #0f0b1e; padding: 8px 16px; }
.mes-page .body { padding: 8px 16px; }
</style>
