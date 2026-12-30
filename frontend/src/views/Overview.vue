<script setup>
// 运营总览（全公司，MICA 首页）。生产指标要等每日数据录入做好；任务、在岗等是现有数据。
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'
import { computed } from 'vue'
import { localName } from '../i18n'
import { useAuth } from '../stores/auth'
import MicaHeader from '../components/MicaHeader.vue'
import Kpi from '../components/Kpi.vue'
import LiveCounts from '../components/LiveCounts.vue'
import '../dashboard.css'

const { t } = useI18n()
const auth = useAuth()
const today = dayjs().format('YYYY-MM-DD')
const panels = [
  { plant: 'mining', rows: ['oreOut', 'belt', 'backfill', 'tunnel', 'highGrade', 'waste'] },
  { plant: 'concentrator', rows: ['ore', 'cuGrade', 'cuRec', 'auRec', 'conc'] },
  { plant: 'market', rows: ['cuSale', 'auSale', 'shipped', 'concStock', 'pyriteStock'] },
]
// 删掉的厂部不再显示它的指标栏
const shown = computed(() => panels.map((p) => ({ ...p, info: auth.plants.find((x) => x.code === p.plant) })).filter((p) => p.info))
</script>

<template>
  <div class="dash-page overview-page">
    <MicaHeader />
    <main>
      <div class="dash-card head">
        <h1>{{ t('plant.overview') }}</h1>
        <div><small>{{ t('plant.date') }}</small>{{ today }}</div>
      </div>
      <div class="dash-grid">
        <Kpi v-for="k in ['oreOut', 'ore', 'cu', 'au', 'cuSale', 'auSale']" :key="k" :name="k" />
      </div>
      <div class="dash-grid wide">
        <article v-for="p in shown" :key="p.plant" class="dash-card">
          <h2>{{ localName(p.info) }}</h2>
          <div v-for="r in p.rows" :key="r" class="line"><span>{{ t('plant.' + r) }}</span><span>{{ t('plant.toFill') }}</span></div>
        </article>
      </div>
      <LiveCounts />
    </main>
  </div>
</template>
