<script setup>
// 系统管理 → 厂部（公司级）。车间在各厂部页面里管，班组在各车间里管（用户 2026-12-30）。
import FixedButtonsCard from '../components/FixedButtonsCard.vue'
import PlantsCard from '../components/PlantsCard.vue'
</script>

<template>
  <div class="org-page"><PlantsCard /><FixedButtonsCard /></div>
</template>
