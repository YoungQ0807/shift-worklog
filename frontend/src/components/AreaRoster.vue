<script setup>
// 公司 / 厂部 / 车间一级的人员名册和账号（四级，用户 2026-12-30）。班组一级在班组里的「员工名册」。
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCard, ElDialog, ElForm, ElFormItem, ElInput, ElMessage, ElOption, ElSelect, ElSwitch, ElTable, ElTableColumn, ElTag } from 'element-plus'
import api from '../api'
import { confirmBox } from '../confirm'
import { localName } from '../i18n'
import { useAuth } from '../stores/auth'
import AccountDialog from './AccountDialog.vue'
import RowActions from './RowActions.vue'

const props = defineProps({ plant: { type: String, default: null }, workshop: { type: Number, default: null } })
const { t } = useI18n()
const auth = useAuth()
const data = ref({ units: [], roles: [], workers: [] })
const ready = ref(false)
const unitFilter = ref('all')
const search = ref('')
const showInactive = ref(false)

async function load() {
  const params = props.workshop ? { workshop: props.workshop } : props.plant ? { plant: props.plant } : {}
  data.value = (await api.get('/area-roster', { params })).data
}
onMounted(async () => { await auth.loadTeams(); await load(); ready.value = true })

const unitName = (key) => {
  const u = data.value.units.find((x) => x.key === key)
  if (!u) return ''
  if (key === 'c') return t('roster.company')
  return key[0] === 'd' ? localName(u) : t('roster.direct', { n: localName(u) })
}
const memberId = computed(() => data.value.roles.find((r) => r.code === 'member')?.id)
const roleName = (id) => localName(data.value.roles.find((r) => r.id === (id ?? memberId.value)))
const teamName = (id) => (id ? localName(auth.allTeams.find((x) => x.id === id)) : '')
const shown = computed(() => data.value.workers.filter((w) => (showInactive.value || w.is_active)
  && (unitFilter.value === 'all' || w.unit === unitFilter.value)
  && (!search.value || `${w.name} ${w.employee_no || ''} ${w.username || ''}`.toLowerCase().includes(search.value.trim().toLowerCase()))))

const open = ref(false)
const editing = ref(null) // 空 = 新增
const form = reactive({ name: '', employee_no: '', unit: '', team_id: null, role_id: null, is_active: true })
const teams = computed(() => (form.unit[0] === 'd' ? auth.allTeams.filter((x) => `d${x.department_id}` === form.unit) : []))
// 能分的角色；人现在的角色即使自己分不了也要能显示出来
const roleChoices = computed(() => data.value.roles.filter((r) => (r.department_id == null || `d${r.department_id}` === form.unit)
  && (r.assignable || r.id === (editing.value?.role_id ?? memberId.value))))
function edit(w) {
  editing.value = w
  Object.assign(form, w ? { name: w.name, employee_no: w.employee_no || '', unit: w.unit, team_id: w.team_id, role_id: w.role_id ?? memberId.value, is_active: w.is_active }
    : { name: '', employee_no: '', unit: unitFilter.value !== 'all' ? unitFilter.value : data.value.units[0]?.key || '', team_id: null, role_id: memberId.value, is_active: true })
  open.value = true
}
function onUnit() {
  form.team_id = null
  if (!roleChoices.value.some((r) => r.id === form.role_id)) form.role_id = memberId.value
}
function place() {
  const id = Number(form.unit.slice(1))
  if (form.unit[0] === 'd') return { department_id: id, team_id: form.team_id }
  return { direct: true, workshop_id: form.unit[0] === 'w' ? id : null, plant_id: form.unit[0] === 'p' ? id : null }
}
const saving = ref(false)
async function save() {
  const name = form.name.trim()
  if (!name || saving.value) return
  saving.value = true
  try {
    const w = editing.value
    const body = { name, employee_no: form.employee_no.trim() || null }
    const roleChanged = form.role_id !== (w ? w.role_id ?? memberId.value : memberId.value)
    if (roleChanged) body.role_id = form.role_id
    if (w) {
      if (form.unit !== w.unit || form.team_id !== w.team_id) Object.assign(body, place())
      if (form.is_active !== w.is_active) body.is_active = form.is_active
      await api.patch(`/workers/${w.id}`, body)
    } else await api.post('/workers', { ...body, ...place() })
    open.value = false
    ElMessage.success(t('common.saved'))
    await load()
  } finally {
    saving.value = false
  }
}

const accountOpen = ref(false)
const accountWorker = ref(null)
function account(w) { accountWorker.value = w; accountOpen.value = true }
async function remove(w) {
  await confirmBox(t('workers.deleteConfirm', { n: w.name }), t('common.delete'),
    { type: 'warning', confirmButtonText: t('common.delete'), cancelButtonText: t('common.cancel'), confirmButtonClass: 'el-button--danger' })
  await api.delete(`/workers/${w.id}`)
  ElMessage.success(t('workers.deleted', { n: w.name }))
  await load()
}
const actions = (w) => [
  ...(w.editable ? [{ label: t('common.edit'), type: 'primary', onClick: () => edit(w) }] : []),
  ...(w.account ? [{ label: t('roster.account'), type: 'primary', onClick: () => account(w) }] : []),
  ...(w.editable && w.id !== auth.user?.worker_id ? [{ label: t('common.delete'), type: 'danger', onClick: () => remove(w) }] : []),
]
</script>

<template>
  <el-card shadow="never" class="area-roster-card">
    <template #header>
      <div class="head"><b>{{ t('roster.title') }}</b>
        <el-button type="primary" size="small" :disabled="!ready" @click="edit(null)">{{ t('roster.add') }}</el-button></div>
    </template>
    <div class="filters">
      <el-select v-model="unitFilter" class="unit-filter">
        <el-option value="all" :label="t('roster.allUnits')" />
        <el-option v-for="u in data.units" :key="u.key" :value="u.key" :label="unitName(u.key)" />
      </el-select>
      <el-input v-model="search" class="search" clearable :placeholder="t('roster.search')" />
      <label class="inactive"><el-switch v-model="showInactive" /> {{ t('workers.showInactive') }}</label>
    </div>
    <el-table v-rove :data="shown" row-key="id" size="small">
      <el-table-column :label="t('workers.name')" min-width="140">
        <template #default="{ row }">{{ $pn(row.name) }} <el-tag v-if="!row.is_active" type="info" size="small">{{ t('roster.inactive') }}</el-tag></template>
      </el-table-column>
      <el-table-column :label="t('workers.no')" prop="employee_no" min-width="90" />
      <el-table-column :label="t('roster.unit')" min-width="180">
        <template #default="{ row }">{{ unitName(row.unit) }}<span v-if="row.team_id" class="muted"> · {{ teamName(row.team_id) }}</span></template>
      </el-table-column>
      <el-table-column :label="t('workers.role')" min-width="140"><template #default="{ row }">{{ roleName(row.role_id) }}</template></el-table-column>
      <el-table-column :label="t('roster.username')" prop="username" min-width="110" />
      <el-table-column :label="t('common.actions')" width="200">
        <template #default="{ row }"><RowActions :items="actions(row)" /></template>
      </el-table-column>
    </el-table>
    <p class="muted small">{{ t('roster.hint') }}</p>

    <el-dialog v-model="open" data-enter="save" :title="t(editing ? 'common.edit' : 'roster.add')" width="min(480px, 94vw)">
      <el-form label-position="top" @submit.prevent="save">
        <el-form-item :label="t('workers.name')"><el-input v-model="form.name" maxlength="100" /></el-form-item>
        <el-form-item :label="t('workers.no')"><el-input v-model="form.employee_no" maxlength="50" /></el-form-item>
        <el-form-item :label="t('roster.unit')">
          <el-select v-model="form.unit" @change="onUnit">
            <el-option v-for="u in data.units" :key="u.key" :value="u.key" :label="unitName(u.key)" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('workers.team')">
          <el-select v-model="form.team_id" :disabled="!teams.length" clearable :placeholder="t('workers.noTeam')" :value-on-clear="null">
            <el-option v-for="x in teams" :key="x.id" :value="x.id" :label="localName(x)" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('workers.role')">
          <el-select v-model="form.role_id">
            <el-option v-for="r in roleChoices" :key="r.id" :value="r.id" :label="localName(r)" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="editing" :label="t('roster.active')"><el-switch v-model="form.is_active" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="open = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" data-save :loading="saving" :disabled="!form.name.trim() || !form.unit" @click="save">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
    <AccountDialog v-model="accountOpen" :worker="accountWorker" @saved="load" />
  </el-card>
</template>

<style scoped>
.area-roster-card { margin-bottom: 16px; }
.head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.filters { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; margin-bottom: 10px; }
.unit-filter { width: 240px; }
.search { width: 220px; }
.inactive { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; }
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; }
@media (max-width: 767px) { .unit-filter, .search { width: 100%; } }
</style>
