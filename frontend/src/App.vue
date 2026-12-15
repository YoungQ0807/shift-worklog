<script setup>
import { computed, watchEffect } from 'vue'
import { useI18n } from 'vue-i18n'
import { elementLocales } from './i18n'
import { appTitle, loadBranding, windowTitle } from './branding'
import { ElConfigProvider } from 'element-plus'

const { locale } = useI18n()
const elLocale = computed(() => elementLocales[locale.value])
loadBranding()
watchEffect(() => {
  document.title = windowTitle(locale.value) // 浏览器标签页 / 桌面应用窗口上的名称
  // 苹果「添加到主屏幕」时用的名称
  document.querySelector('meta[name="apple-mobile-web-app-title"]')?.setAttribute('content', appTitle(locale.value))
})
</script>

<template>
  <el-config-provider :locale="elLocale">
    <router-view />
  </el-config-provider>
</template>
