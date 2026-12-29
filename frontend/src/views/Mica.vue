<script setup>
// MICA 首页：运营总览 / 采矿厂 / 选矿厂 / 市场处。
import { computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import MicaHeader from '../components/MicaHeader.vue'
import { PLANTS } from '../plants'
import { useAuth } from '../stores/auth'

const { t } = useI18n()
const auth = useAuth()
const router = useRouter()

const items = computed(() => [...(auth.can('overview.view') ? ['overview'] : []), ...PLANTS])
const shops = (plant) => auth.workshops.filter((w) => w.plant === plant).length
const open = (key) => router.push(key === 'overview' ? { name: 'overview' } : { name: 'plant', params: { plant: key } })
onMounted(() => { auth.loadTeams().catch(() => {}) })
</script>

<template>
  <div class="mica-home">
    <MicaHeader />
    <main>
      <button v-for="key in items" :key="key" type="button" :class="['tile', key]" @click="open(key)">
        <span class="title">{{ t('plant.' + key) }}</span>
        <span v-if="key !== 'overview' && shops(key)" class="count">{{ t('plant.shopName') }} · {{ shops(key) }}</span>
      </button>
    </main>
  </div>
</template>

<style scoped>
.mica-home main {
  max-width: 960px; margin: 0 auto; padding: 32px 16px; display: grid; gap: 16px;
  grid-template-columns: repeat(auto-fit, minmax(min(200px, 100%), 1fr));
}
.tile {
  display: flex; flex-direction: column; justify-content: center; gap: 8px; min-height: 140px; border: 0; border-radius: 10px;
  border-bottom: 4px solid #c9a227; background: #3d1f63; color: #fff; font: inherit; cursor: pointer; padding: 20px;
}
.tile:hover { background: #4d2a7a; }
.title { font-size: 24px; font-weight: 600; }
.count { color: #e4d6f5; font-size: 14px; }
</style>
