<script setup>
// 全厂只有一份的设置：有多个车间时提醒「改了所有车间都会变」；只有一个车间时不显示
import { useI18n } from 'vue-i18n'
import { useAuth } from '../stores/auth'

const { t } = useI18n()
const auth = useAuth()
</script>

<template>
  <p v-if="auth.departments.length > 1" class="shared-note">{{ t('dept.sharedNote') }}</p>
</template>

<style scoped>
.shared-note { margin: 0 0 12px; font-size: 13px; line-height: 1.5; color: var(--el-color-warning-dark-2); }
</style>
