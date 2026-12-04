<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElDialog, ElForm, ElFormItem, ElMessage, ElMessageBox, ElOption, ElSelect, ElTag } from 'element-plus'
import api from '../api'
import { useAuth } from '../stores/auth'
import { isNarrow } from '../format'
import TaskCard from './TaskCard.vue'

const emit = defineEmits(['open-task'])
const { t } = useI18n()
const auth = useAuth()
const canManage = computed(() => auth.wide('project.manage'))
const windows = ref([])
const waiting = ref([])
const loading = ref(false)
const dialog = ref(false)
const saving = ref(false)
const editing = ref(null)
const form = reactive({ kind: 'monthly', start_date: '', end_date: '' })
const valid = computed(() => !!form.start_date && !!form.end_date && form.end_date >= form.start_date)
async function load() {
  loading.value = true
  try {
    const [w, tasks] = await Promise.all([api.get('/work-planning/windows'), api.get('/work-planning/reminders')])
    windows.value = w.data
    waiting.value = tasks.data.waiting
  } finally { loading.value = false }
}
onMounted(load)
watch(() => auth.dept, load)
function open(row = null) {
  editing.value = row?.id || null
  Object.assign(form, { kind: row?.kind || 'monthly', start_date: row?.start_date || '', end_date: row?.end_date || '' })
  dialog.value = true
}
async function save() {
  if (!valid.value || saving.value) return
  saving.value = true
  try {
    if (editing.value) await api.put(`/work-planning/windows/${editing.value}`, { ...form })
    else await api.post('/work-planning/windows', { ...form })
    dialog.value = false
    ElMessage.success(t('common.saved'))
    await load()
  } finally { saving.value = false }
}
async function remove(row) {
  try { await ElMessageBox.confirm(t('workPlan.deleteWindow'), t('common.confirm'), { type: 'warning' }) } catch { return }
  await api.delete(`/work-planning/windows/${row.id}`)
  ElMessage.success(t('common.deleted'))
  await load()
}
defineExpose({ load })
</script>

<template>
  <div v-loading="loading" class="maintenance-planning">
    <div class="mp-intro">
      <p>{{ t('workPlan.maintenanceHint') }}</p>
      <el-button v-if="canManage" type="primary" @click="open()">+ {{ t('workPlan.addWindow') }}</el-button>
      <small v-else class="mp-muted">{{ t('workPlan.managerHint') }}</small>
    </div>
    <h3>{{ t('workPlan.windows') }}</h3>
    <div v-if="!windows.length" class="mp-muted">{{ t('workPlan.noWindows') }}</div>
    <div v-for="row in windows" :key="row.id" class="mp-window">
      <el-tag effect="plain">{{ t('workPlan.' + row.kind) }}</el-tag>
      <span class="mp-dates">{{ row.start_date }} – {{ row.end_date }}</span>
      <div v-if="row.can_manage" class="mp-actions">
        <el-button size="small" @click="open(row)">{{ t('common.edit') }}</el-button>
        <el-button size="small" type="danger" plain @click="remove(row)">{{ t('common.delete') }}</el-button>
      </div>
    </div>
    <h3>{{ t('workPlan.waitingList') }} ({{ waiting.length }})</h3>
    <p class="mp-muted">{{ t('workPlan.waitingHint') }}</p>
    <div v-if="!waiting.length" class="mp-muted">{{ t('workPlan.noWaiting') }}</div>
    <TaskCard v-for="task in waiting" :key="task.id" :task="task" class="mp-task" @click="emit('open-task', task.id)" />

    <el-dialog v-model="dialog" :title="t(editing ? 'workPlan.editWindow' : 'workPlan.addWindow')" width="min(480px, 94vw)" append-to-body>
      <el-form label-position="top" @submit.prevent="save">
        <el-form-item :label="t('workPlan.maintenanceKind')">
          <el-select v-model="form.kind" :disabled="!!editing" style="width: 100%">
            <el-option v-for="kind in ['monthly', 'annual']" :key="kind" :value="kind" :label="t('workPlan.' + kind)" />
          </el-select>
        </el-form-item>
        <div class="mp-date-grid">
          <el-form-item :label="t('workPlan.from')" required><input v-model="form.start_date" type="date" class="mp-date" :aria-label="t('workPlan.from')" /></el-form-item>
          <el-form-item :label="t('workPlan.to')" required><input v-model="form.end_date" type="date" class="mp-date" :min="form.start_date || undefined" :aria-label="t('workPlan.to')" /></el-form-item>
        </div>
        <p class="mp-muted">{{ t('workPlan.windowHint') }}</p>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!valid" :loading="saving" @click="save">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.maintenance-planning { min-height: 120px; }
.mp-intro { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.mp-intro p { flex: 1 1 320px; line-height: 1.6; margin: 0; }
.mp-muted { color: #909399; font-size: 13px; line-height: 1.6; }
.mp-window { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; padding: 12px; border-radius: 8px; background: white; margin-bottom: 8px; }
.mp-dates { font-size: 14px; }
.mp-actions { display: flex; gap: 8px; margin-left: auto; }
.mp-actions .el-button + .el-button { margin-left: 0; }
.mp-date-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.mp-date { width: 100%; min-width: 0; box-sizing: border-box; border: 1px solid #dcdfe6; border-radius: 4px; padding: 7px 10px; font: inherit; background: white; color: #303133; }
.mp-task { margin-bottom: 8px; }
@media(max-width: 480px) { .mp-date-grid { grid-template-columns: 1fr; gap: 0; } .mp-actions { flex-basis: 100%; margin-left: 0; } }
</style>
