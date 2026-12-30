<script setup>
// 系统设置：要不要让 AI 自动起草维修经验卡（只有系统管理员）
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElCard, ElMessage, ElSwitch } from 'element-plus'
import api from '../api'

// ai 变了（上面保存 / 恢复了 AI 接口）就重新读，提示才对得上
const props = defineProps({ ai: { type: Object, default: null } })
const { t } = useI18n()
const cfg = ref(null)
const saving = ref(false)
watch(() => props.ai, async () => { cfg.value = (await api.get('/experience-cards/settings')).data }, { immediate: true })
async function change(enabled) {
  saving.value = true
  try {
    cfg.value = (await api.put('/experience-cards/settings', { enabled })).data
    ElMessage.success(t('common.saved'))
  } catch { /* 错误提示由 api.js 弹；开关保持原样 */ } finally {
    saving.value = false
  }
}
</script>

<template>
  <el-card shadow="never" class="mb rcard-setting">
    <template #header>{{ t('rcard.setTitle') }}</template>
    <label class="rcset-row">
      <el-switch :model-value="!!cfg?.enabled" :disabled="!cfg || saving" @change="change" />
      <span>{{ t('rcard.setLabel') }}</span>
    </label>
    <p class="rcset-hint">{{ t('rcard.setHint') }}<template v-if="cfg && !cfg.configured"> {{ t('rcard.setNoAi') }}</template></p>
  </el-card>
</template>

<style scoped>
.rcard-setting { margin-bottom: 16px; }
.rcset-row { display: flex; gap: 10px; align-items: center; min-height: 32px; }
.rcset-hint { color: var(--el-text-color-secondary); font-size: 12px; margin: 6px 0 0; min-height: 18px; }
</style>
