<script setup>
// 系统设置（管理员）：系统名称、AI 接口、未闭环警示
import { onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCard, ElCheckbox, ElForm, ElFormItem, ElInput, ElInputNumber, ElMessage } from 'element-plus'
import api, { SLOW } from '../api'
import AiSettings from '../components/AiSettings.vue'
import FeishuBotsCard from '../components/FeishuBotsCard.vue'
import SharedNote from '../components/SharedNote.vue'
import TriNames from '../components/TriNames.vue'
import RepairCardSetting from '../components/RepairCardSetting.vue'
import StorageCard from '../components/StorageCard.vue'
import ServerAddressCard from '../components/ServerAddressCard.vue'
import SystemUpdateCard from '../components/SystemUpdateCard.vue'
import { i18n } from '../i18n'
import { branding, loadBranding } from '../branding'

const { t } = useI18n()

const llm = ref(null) // AI 接口当前生效的设置（AiSettings 读写）

// ---------------- 系统名称 ----------------
const nameForm = reactive({ zh: '', sr: '', en: '' })
const defaultName = (l) => i18n.global.t('app.title', {}, { locale: l })
// 新员工默认密码（只有管理员能看、能改）
const dp = ref('')
const dpShow = ref(true) // 登录页写出默认密码
async function loadDp() {
  try {
    const d = (await api.get('/users/default-password', { silent: true })).data
    dp.value = d.password
    dpShow.value = d.show_on_login
  } catch { /* 不是管理员 */ }
}
async function saveDp() {
  const d = (await api.put('/users/default-password', { password: dp.value.trim(), show_on_login: dpShow.value })).data
  dp.value = d.password
  dpShow.value = d.show_on_login
  ElMessage.success(t('common.saved'))
}
async function saveName() {
  Object.assign(branding, (await api.put('/branding', nameForm, SLOW)).data)
  ElMessage.success(t('common.saved'))
}

// ---------------- 未闭环警示 ----------------
const alertCfg = reactive({ overdue_hours: 24, overdue_handovers: 3 })
async function saveAlert() {
  Object.assign(alertCfg, (await api.put('/settings', alertCfg)).data)
  ElMessage.success(t('common.saved'))
}

onMounted(async () => {
  loadDp()
  await loadBranding()
  Object.assign(nameForm, branding)
  Object.assign(alertCfg, (await api.get('/settings')).data)
})
</script>

<template>
  <div class="page">
    <h1 class="page-title">{{ t('sys.title') }}</h1>
    <el-card shadow="never" class="mb">
      <template #header><b>{{ t('sys.appName') }}</b></template>
      <el-form label-width="auto" style="max-width: 520px">
        <el-form-item :label="t('sys.appName')">
          <TriNames v-model="nameForm" prefix="" :maxlength="100" :placeholders="{ zh: defaultName('zh'), sr: defaultName('sr'), en: defaultName('en') }" />
        </el-form-item>
        <el-form-item><span class="muted">{{ t('sys.appNameHint', { def: defaultName($i18n.locale) }) }}</span></el-form-item>
        <el-form-item><el-button type="primary" @click="saveName">{{ t('common.save') }}</el-button></el-form-item>
      </el-form>
    </el-card>

    <!-- 新员工默认密码 -->
    <el-card shadow="never" class="mb">
      <template #header>{{ t('dp.title') }}</template>
      <SharedNote />
      <el-form label-width="auto" style="max-width: 520px" @submit.prevent>
        <el-form-item :label="t('dp.label')">
          <el-input v-model="dp" maxlength="50" style="width: 220px" />
        </el-form-item>
        <el-form-item><span class="muted">{{ t('dp.hint') }}</span></el-form-item>
        <el-form-item>
          <el-checkbox v-model="dpShow">{{ t('dp.showOnLogin') }}</el-checkbox>
          <span class="muted dp-show-hint">{{ t('dp.showHint') }}</span>
        </el-form-item>
        <el-form-item><el-button type="primary" :disabled="dp.trim().length < 6" @click="saveDp">{{ t('common.save') }}</el-button></el-form-item>
      </el-form>
    </el-card>

    <!-- 存储与备份 -->
    <StorageCard />
    <ServerAddressCard />
    <SystemUpdateCard />

    <AiSettings v-model="llm" />
    <RepairCardSetting v-if="llm" :ai="llm" />
    <FeishuBotsCard />

    <el-card shadow="never">
      <template #header><b>{{ t('overdue.settings') }}</b></template>
      <SharedNote />
      <el-form label-width="auto" label-position="left" style="max-width: 520px">
        <el-form-item :label="t('overdue.hoursLabel')"><el-input-number v-model="alertCfg.overdue_hours" :min="1" :max="1440" /></el-form-item>
        <el-form-item :label="t('overdue.handoversLabel')"><el-input-number v-model="alertCfg.overdue_handovers" :min="1" :max="100" /></el-form-item>
        <el-form-item><span class="muted">{{ t('overdue.hint') }}</span></el-form-item>
        <el-form-item><el-button type="primary" @click="saveAlert">{{ t('common.save') }}</el-button></el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<style scoped>
.dp-show-hint { display: block; width: 100%; line-height: 1.5; }
.mb { margin-bottom: 12px; }
.muted { color: var(--el-text-color-secondary); font-size: 13px; }
</style>
