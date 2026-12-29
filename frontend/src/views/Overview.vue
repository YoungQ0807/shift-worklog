<script setup>
// 运营总览（全公司）。日报填报和指标汇总是下一步，现在只占位置。
import { useI18n } from 'vue-i18n'
import { ElEmpty } from 'element-plus'

const { t } = useI18n()
</script>

<template>
  <div class="overview-page">
    <h2>{{ t('plant.overview') }}</h2>
    <el-empty :description="t('plant.soon')" />
  </div>
</template>

<style scoped>
.overview-page { max-width: 1100px; margin: 0 auto; padding: 16px; }
.overview-page h2 { margin: 0; font-size: 20px; color: #3d1f63; }
</style>
