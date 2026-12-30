<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElDialog, ElForm, ElFormItem, ElMessage, ElTag } from 'element-plus'
import dayjs from 'dayjs'
import api from '../api'
import { useAuth } from '../stores/auth'
import DateTimeField from './DateTimeField.vue'
import TaskCard from './TaskCard.vue'
import { confirmBox } from '../confirm'

const emit = defineEmits(['open-task'])
const { t } = useI18n()
const auth = useAuth()
const canManage = computed(() => auth.wide('planning.manage'))
const windows = ref([])
const waiting = ref([])
const loading = ref(false)
const dialog = ref(false)
const saving = ref(false)
const editing = ref(null)
const form = reactive({ starts_at: '', ends_at: '' })
const valid = computed(() => !!form.starts_at && !!form.ends_at && dayjs(form.starts_at).isValid()
  && dayjs(form.ends_at).isValid() && dayjs(form.ends_at).isAfter(dayjs(form.starts_at)))
const rangeError = computed(() => form.starts_at && form.ends_at && !valid.value ? t('workPlan.timeRangeError') : '')
const LOCAL = 'YYYY-MM-DDTHH:mm'
const windowStart = (row) => row?.starts_local || (row?.starts_at ? dayjs(row.starts_at).format(LOCAL) : row?.start_date ? row.start_date + 'T00:00' : '')
const windowEnd = (row) => row?.ends_local || (row?.ends_at ? dayjs(row.ends_at).format(LOCAL) : row?.end_date ? dayjs(row.end_date).add(1, 'day').format(LOCAL) : '')
const displayTime = (value) => value.replace('T', ' ')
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
  Object.assign(form, { starts_at: windowStart(row), ends_at: windowEnd(row) })
  dialog.value = true
}
async function save() {
  if (!valid.value || saving.value) return
  saving.value = true
  try {
    const body = { kind: 'monthly', ...form }
    if (editing.value) await api.put(`/work-planning/windows/${editing.value}`, body)
    else await api.post('/work-planning/windows', body)
    dialog.value = false
    ElMessage.success(t('common.saved'))
    await load()
  } finally { saving.value = false }
}
async function remove(row) {
  try { await confirmBox(t('workPlan.deleteWindow'), t('common.confirm'), { type: 'warning' }) } catch { return }
  await api.delete(`/work-planning/windows/${row.id}`)
  ElMessage.success(t('common.deleted'))
  await load()
}
defineExpose({ load })
</script>

<template>
  <div v-rove="'.mp-window button'" v-loading="loading" class="maintenance-planning">
    <div class="mp-intro">
      <p>{{ t('workPlan.maintenanceHint') }}</p>
      <el-button v-if="canManage" type="primary" @click="open()">+ {{ t('workPlan.addWindow') }}</el-button>
      <small v-else class="mp-muted">{{ t('workPlan.managerHint') }}</small>
    </div>
    <h3>{{ t('workPlan.windows') }}</h3>
    <div v-if="!windows.length" class="mp-muted">{{ t('workPlan.noWindows') }}</div>
    <div v-for="row in windows" :key="row.id" class="mp-window">
      <el-tag effect="plain">{{ t('workPlan.monthly') }}</el-tag>
      <span class="mp-dates">{{ displayTime(windowStart(row)) }} – {{ displayTime(windowEnd(row)) }}</span>
      <div v-if="row.can_manage" class="mp-actions">
        <el-button size="small" @click="open(row)">{{ t('common.edit') }}</el-button>
        <el-button size="small" type="danger" plain @click="remove(row)">{{ t('common.delete') }}</el-button>
      </div>
    </div>
    <h3>{{ t('workPlan.waitingList') }} ({{ waiting.length }})</h3>
    <p class="mp-muted">{{ t('workPlan.waitingHint') }}</p>
    <div v-if="!waiting.length" class="mp-muted">{{ t('workPlan.noWaiting') }}</div>
    <div v-rove="'.card'"><TaskCard v-for="task in waiting" :key="task.id" :task="task" class="mp-task" @click="emit('open-task', task.id)" /></div>

    <el-dialog v-model="dialog" data-enter="ctrl" :title="t(editing ? 'workPlan.editWindow' : 'workPlan.addWindow')" width="min(480px, 94vw)" append-to-body>
      <el-form label-position="top" @submit.prevent="save">
        <div class="mp-date-grid">
          <el-form-item :label="t('workPlan.from')" required>
            <DateTimeField v-model="form.starts_at" :value-format="LOCAL" :placeholder="t('workPlan.from')" :show-now="false" style="width: 100%" />
          </el-form-item>
          <el-form-item :label="t('workPlan.to')" :error="rangeError" required>
            <DateTimeField v-model="form.ends_at" :value-format="LOCAL" :placeholder="t('workPlan.to')" :min="form.starts_at || null" :show-now="false" style="width: 100%" />
          </el-form-item>
        </div>
        <p class="mp-muted">{{ t('workPlan.factoryTimeHint') }}</p>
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
.mp-muted { color: var(--el-text-color-secondary); font-size: 13px; line-height: 1.6; }
.mp-window { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; padding: 12px; border-radius: 8px; background: var(--el-bg-color); margin-bottom: 8px; }
.mp-dates { font-size: 14px; }
.mp-actions { display: flex; gap: 8px; margin-left: auto; }
.mp-actions .el-button + .el-button { margin-left: 0; }
.mp-date-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.mp-task { margin-bottom: 8px; }
@media(max-width: 480px) { .mp-date-grid { grid-template-columns: 1fr; gap: 0; } .mp-actions { flex-basis: 100%; margin-left: 0; } }
</style>
