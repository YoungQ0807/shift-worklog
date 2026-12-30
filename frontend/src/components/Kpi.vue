<script setup>
// 生产指标卡。每日数据录入做好之前没有数，显示「待填报」，不放假数字。
import { useI18n } from 'vue-i18n'
defineProps({ name: { type: String, required: true } })
const { t } = useI18n()
</script>

<template>
  <article class="dash-card kpi">
    <h2>{{ t('plant.' + name) }}</h2>
    <div class="day">{{ t('plant.today') }} <b>{{ t('plant.toFill') }}</b></div>
    <div class="line"><span>{{ t('plant.month') }}</span><span>—</span></div>
    <div class="line"><span>{{ t('plant.year') }}</span><span>—</span></div>
  </article>
</template>
