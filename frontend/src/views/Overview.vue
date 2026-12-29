<script setup>
// 运营总览（全公司）。日报填报和指标汇总是下一步，现在只占位置。
import { useI18n } from 'vue-i18n'
import { ElEmpty } from 'element-plus'
import MicaHeader from '../components/MicaHeader.vue'

const { t } = useI18n()
</script>

<template>
  <div class="overview-page">
    <MicaHeader />
    <main>
      <router-link :to="{ name: 'mica' }" class="up">← {{ t('plant.home') }}</router-link>
      <h2>{{ t('plant.overview') }}</h2>
      <el-empty :description="t('plant.soon')" />
    </main>
  </div>
</template>

<style scoped>
.overview-page main { max-width: 960px; margin: 0 auto; padding: 16px; }
.up { color: #409eff; text-decoration: none; font-size: 14px; display: inline-block; margin-bottom: 8px; }
.overview-page h2 { margin: 0; font-size: 20px; color: #3d1f63; }
</style>
