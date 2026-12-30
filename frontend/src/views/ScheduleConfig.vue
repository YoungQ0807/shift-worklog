<script setup>
// 排班 → 设置 → 班次时间（系统管理员，全厂共用）。各班组的循环在「班组管理」里设置
import { onMounted, reactive } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElForm, ElFormItem, ElMessage, ElTimeSelect } from 'element-plus'
import api from '../api'
import SharedNote from '../components/SharedNote.vue'
import ScheduleBack from '../components/ScheduleBack.vue'
import { useAuth } from '../stores/auth'

const { t } = useI18n()
const auth = useAuth()
const cfg = reactive({ day_start: '', middle_start: '', night_start: '' })
async function loadConfig() {
  const c = (await api.get('/shifts/config')).data
  Object.assign(cfg, { day_start: c.day_start.slice(0, 5), middle_start: c.middle_start.slice(0, 5), night_start: c.night_start.slice(0, 5) })
}
async function saveConfig() {
  await api.put('/shifts/config', cfg)
  await auth.loadTeams()
  ElMessage.success(t('common.saved'))
}
onMounted(loadConfig)
</script>

<template>
  <div class="page">
    <ScheduleBack :title="t('schedule.config')" />
    <SharedNote />
    <el-form label-width="auto" style="max-width: 520px">
      <el-form-item :label="t('schedule.dayStart')"><el-time-select v-model="cfg.day_start" start="00:00" step="00:30" end="23:30" format="HH:mm" /></el-form-item>
      <el-form-item :label="t('schedule.middleStart')"><el-time-select v-model="cfg.middle_start" start="00:00" step="00:30" end="23:30" format="HH:mm" /></el-form-item>
      <el-form-item :label="t('schedule.nightStart')">
        <el-time-select v-model="cfg.night_start" start="00:00" step="00:30" end="23:30" format="HH:mm" />
        <small class="night-hint">{{ t('schedule.nightHint') }}</small>
      </el-form-item>
      <el-form-item><el-button type="primary" @click="saveConfig">{{ t('common.save') }}</el-button></el-form-item>
    </el-form>
  </div>
</template>

<style scoped>
.night-hint { display: block; width: 100%; color: var(--el-text-color-secondary); line-height: 1.5; margin-top: 4px; }
</style>
