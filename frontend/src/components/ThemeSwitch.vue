<script setup>
// 顶栏上的日间 / 黑夜切换：图标是现在的模式，点一下换另一种
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElIcon } from 'element-plus'
import { Moon, Sunny } from '@element-plus/icons-vue'
import { isDark, toggleTheme } from '../theme'

const { t } = useI18n()
const label = computed(() => t(isDark.value ? 'theme.toDay' : 'theme.toDark'))
</script>

<template>
  <button type="button" class="theme-btn" :title="label" :aria-label="label" @click="toggleTheme"><el-icon :size="22"><Moon v-if="isDark" /><Sunny v-else /></el-icon></button>
</template>

<style scoped>
.theme-btn { background: none; border: 0; color: var(--bar-text); padding: 4px; display: flex; cursor: pointer; }
.theme-btn:focus-visible { outline: 2px solid var(--bar-text); outline-offset: -2px; }
</style>
