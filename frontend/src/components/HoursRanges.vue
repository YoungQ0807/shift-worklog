<script setup>
// 自定义上班时间的几段时间（最多 4 段）+「我的时间模板」：出勤、循环排班、班组调班共用，时间精确到分钟。
// v-model = [['07:00', '12:00'], ['14:00', '17:00']]，和字符串互转用 cycle.js 的 toRanges / joinRanges
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton } from 'element-plus'
import HoursTemplates from './HoursTemplates.vue'
import TimeField from './TimeField.vue'
import { joinRanges, toRanges } from '../cycle'

const ranges = defineModel({ type: Array, required: true })
const { t } = useI18n()
const hours = computed(() => joinRanges(ranges.value))
</script>

<template>
  <div class="hours-ranges">
    <HoursTemplates :hours="hours" @apply="(h) => { ranges = toRanges(h) }" />
    <div v-for="(pair, i) in ranges" :key="i" class="range">
      <TimeField v-model="pair[0]" />
      <span>–</span>
      <TimeField v-model="pair[1]" />
      <el-button v-if="ranges.length > 1" class="del" link type="danger" @click="ranges.splice(i, 1)">✕</el-button>
    </div>
    <el-button v-if="ranges.length < 4" size="small" @click="ranges.push(['', ''])">+ {{ t('cyc.addRange') }}</el-button>
    <div class="hours-hint">{{ t('cyc.hoursHint') }}</div>
  </div>
</template>

<style scoped>
.hours-ranges { width: 100%; }
.range { display: flex; align-items: center; gap: 6px; margin: 6px 0; max-width: 310px; }
.hours-hint { margin-top: 6px; color: var(--el-text-color-secondary); font-size: 12px; line-height: 1.5; }
</style>
