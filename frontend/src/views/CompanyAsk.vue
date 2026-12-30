<script setup>
// 顶栏「AI问答」：公司级，查全部班组。只给系统管理员（后端判定）。
import MicaHeader from '../components/MicaHeader.vue'
import Assistant from './Assistant.vue'
</script>

<template>
  <div class="company-ask">
    <MicaHeader />
    <Assistant company />
  </div>
</template>
