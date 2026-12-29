<script setup>
// MICA 首页、运营总览、厂导航页共用的顶栏：名称、语言；登录了还有用户名和退出。
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElButton } from 'element-plus'
import { appTitle } from '../branding'
import { useAuth } from '../stores/auth'
import LangSwitch from './LangSwitch.vue'

const { t, locale } = useI18n()
const auth = useAuth()
const router = useRouter()

function logout() {
  auth.logout()
  router.push({ name: 'login' })
}
</script>

<template>
  <header class="mica-header">
    <router-link v-if="auth.user && auth.isWide" :to="{ name: 'mica' }" class="name">{{ appTitle(locale) }}</router-link>
    <span v-else class="name">{{ appTitle(locale) }}</span>
    <span class="right">
      <LangSwitch />
      <template v-if="auth.user">
        <span class="user">{{ $pn(auth.user.display_name) }}</span>
        <el-button size="small" @click="logout">{{ t('plant.logout') }}</el-button>
      </template>
    </span>
  </header>
</template>

<style scoped>
.mica-header {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 16px;
  background: #1f2d3d; border-bottom: 3px solid #c9a227; color: #fff; padding: 10px 16px;
}
.name { color: #fff; text-decoration: none; font-size: 20px; font-weight: 600; }
.right { display: flex; align-items: center; gap: 12px; }
.user { font-size: 14px; }
</style>
