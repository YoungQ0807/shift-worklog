<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElCheckbox, ElDialog, ElForm, ElFormItem, ElInput, ElMessage,
  ElOption, ElPagination, ElSelect, ElTable, ElTableColumn, ElTag,
} from 'element-plus'
import api from '../api'
import { localText } from '../i18n'
import { fmtFull } from '../format'
import { onNetworkRecovery } from '../net'
import { useAuth } from '../stores/auth'
import { useActionsWidth, useNarrow } from '../rowActions'
import { uuid } from '../offline'
import { asItems, requireStockOnline, spareEquipmentLabel, spareName } from '../spareUi'
import RowActions from './RowActions.vue'
import SpareMergeDialog from './SpareMergeDialog.vue'

const emit = defineEmits(['count', 'open-spare', 'edit-spare', 'merged'])
const { t, te, locale } = useI18n()
const auth = useAuth()
const narrow = useNarrow()
const canManage = computed(() => auth.deptOk('spare.manage'))
const duplicatesOnly = ref(false)
const status = ref('open'), q = ref(''), page = ref(1)
const rows = ref([]), total = ref(0), openCount = ref(0)
const loading = ref(false), checking = ref(false)
const lastCheck = ref(null), merging = ref(null)
const dialog = ref(false), saving = ref(false), editing = ref(null), formLoading = ref(false)
const form = reactive({})
const parts = ref([]), equipment = ref([])
const categories = ['model', 'equipment', 'data', 'import', 'stock', 'system', 'other']
let loadSequence = 0, editSequence = 0, searchTimer
const actionWidth = useActionsWidth(() => [t('spare.alert.edit'), t(canManage.value ? 'spare.alert.editPart' : 'spare.alert.viewPart'), ...(canManage.value ? [t('spare.alert.unlink')] : [])])
const rowCanManage = row => typeof row.can_manage === 'boolean' ? row.can_manage : canManage.value
const categoryLabel = value => te('spare.alert.categories.' + value) ? t('spare.alert.categories.' + value) : value
const equipmentName = spareEquipmentLabel
const source = row => [row.source_file, row.source_sheet, row.source_row ? t('spare.alert.sourceRow', { n: row.source_row }) : ''].filter(Boolean).join(' · ')
// 自检的问题文字存的是中文；按问题代码换成当前界面语言（人工 / 导入记的问题原样显示）
const FIELD_LABELS = { '名称': 'name', '规格型号': 'model', '备件编码': 'code', '生产厂家': 'manufacturer', '主要技术参数': 'technicalParameters', '适用设备': 'equipment' }
function problemText(row) {
  const raw = row?.raw || {}
  if (row?.origin !== 'self_check' || !raw.object_type || !raw.check_code) return row?.problem || ''
  const code = String(raw.check_code)
  if (code === 'duplicate' && raw.codes && raw.basis) {
    const strong = ['order', 'exact'].includes(raw.basis) && !raw.conflicts?.length
    return [t(strong ? 'spare.merge.high' : 'spare.merge.suspect'), raw.codes.join(' / '),
      t('spare.merge.' + raw.basis), ...(raw.conflicts || []).map(reason => t('spare.merge.block_' + reason))].join(' · ')
  }
  const base = 'spare.alert.checks.' + raw.object_type + '.'
  if (code === 'missing_fields' && te(base + code)) {
    const fields = (Array.isArray(raw.missing_fields) ? raw.missing_fields : []).map(f => FIELD_LABELS[f] ? t('spare.' + FIELD_LABELS[f]) : f)
    return t(base + code, { fields: fields.join(locale.value === 'zh' ? '、' : ', ') })
  }
  if (raw.object_type === 'equipment_part' && te(base + code)) {
    return t(base + code, { part: localText(raw.part_name || {}).text, model: [raw.model, raw.manufacturer].filter(Boolean).join(' · ') })
  }
  if (code.startsWith('missing_') && te(base + 'missing_ref')) return t(base + 'missing_ref', { field: raw.field || code.slice(8) })
  if (te(base + code)) return t(base + code)
  if (raw.object_type === 'health' && te(base + 'other')) return t(base + 'other')
  return row.problem
}
const rawText = row => row.raw && Object.keys(row.raw).length ? JSON.stringify(row.raw, null, 2) : ''
const checkedModules = computed(() => {
  const values = lastCheck.value?.modules_checked || []
  const keys = Array.isArray(values) ? values : Object.keys(values)
  return keys.map(key => te('spare.alert.modules.' + key) ? t('spare.alert.modules.' + key) : key).join(' · ')
})

async function load() {
  if (!auth.user) return
  const sequence = ++loadSequence, department = auth.dept
  loading.value = true
  try {
    const data = (await api.get('/spares/issues', { params: { status: status.value, duplicates_only: duplicatesOnly.value, q: q.value || undefined, page: page.value, page_size: 30 } })).data
    if (sequence !== loadSequence || department !== auth.dept) return
    rows.value = data.items || []
    total.value = data.total || 0
    openCount.value = data.open_count || 0
    emit('count', openCount.value)
  } finally { if (sequence === loadSequence) loading.value = false }
}
function search() { clearTimeout(searchTimer); searchTimer = setTimeout(() => { page.value = 1; load() }, 250) }
async function check() {
  if (checking.value || !requireStockOnline(t)) return
  checking.value = true
  try {
    const result = (await api.post('/spares/self-check', {}, { timeout: 120000 })).data
    lastCheck.value = result
    ElMessage.success(t('spare.alert.checked', { n: result.scanned || 0, open: result.open_count || 0 }))
    page.value = 1
    status.value = 'open'
    await load()
  } finally { checking.value = false }
}
async function searchParts(text = '') {
  parts.value = asItems((await api.get('/spares', { params: { q: text || undefined, include_inactive: true, page_size: 100 } })).data)
  const related = editing.value?.spare
  if (related && related.id === form.spare_id && !parts.value.some(part => part.id === related.id)) parts.value.unshift(related)
}
async function edit(row = null) {
  if (!canManage.value || (row && !rowCanManage(row))) return
  const sequence = ++editSequence
  editing.value = row
  Object.assign(form, { client_id: uuid(), category: row?.category || 'other', problem: row?.problem || '', note: row?.note || '', status: row?.status || 'open', spare_id: row?.spare_id || null, equipment_id: row?.equipment_id || null })
  dialog.value = true
  formLoading.value = true
  try {
    const [found, machines] = await Promise.all([
      api.get('/spares', { params: { include_inactive: true, page_size: 100 } }),
      api.get('/equipment'),
    ])
    if (sequence !== editSequence) return
    parts.value = asItems(found.data)
    equipment.value = asItems(machines.data)
    if (row?.spare && !parts.value.some(p => p.id === row.spare_id)) parts.value.unshift(row.spare)
    if (row?.equipment && !equipment.value.some(e => e.id === row.equipment_id)) equipment.value.unshift(row.equipment)
  } finally { if (sequence === editSequence) formLoading.value = false }
}
const valid = computed(() => !formLoading.value && (editing.value || form.problem?.trim()))
async function save() {
  if (!valid.value || saving.value || !requireStockOnline(t)) return
  saving.value = true
  try {
    const body = { note: form.note?.trim() || '', spare_id: form.spare_id || null, equipment_id: form.equipment_id || null }
    if (editing.value) await api.patch(`/spares/issues/${editing.value.id}`, { ...body, status: form.status })
    else await api.post('/spares/issues', { ...body, client_id: form.client_id, category: form.category, problem: form.problem.trim() })
    dialog.value = false
    ElMessage.success(t('common.saved'))
    await load()
  } finally { saving.value = false }
}
function merged() {
  merging.value = null
  lastCheck.value = null
  page.value = 1
  emit('merged')
  load()
}
// 设备取消了、备件还在：人工去掉停用设备的关联并写原因，自检就不再报（用户 2026-12-15）
const UNLINK_CODES = ['no_part', 'equipment_mapping']
const canUnlink = row => row.status === 'open' && row.spare_id && rowCanManage(row) && row.raw?.object_type === 'part' && UNLINK_CODES.includes(row.raw?.check_code)
const unlinkOpen = ref(false), unlinkRow = ref(null), unlinkNote = ref(''), unlinking = ref(false)
function openUnlink(row) { unlinkRow.value = row; unlinkNote.value = t('spare.alert.unlinkDefault'); unlinkOpen.value = true }
async function unlink() {
  if (!unlinkNote.value.trim() || unlinking.value || !requireStockOnline(t)) return
  unlinking.value = true
  try {
    await api.post(`/spares/${unlinkRow.value.spare_id}/unlink`, { note: unlinkNote.value.trim() })
    unlinkOpen.value = false
    ElMessage.success(t('spare.alert.unlinked'))
    await load()
  } finally { unlinking.value = false }
}
function actions(row) {
  const review = row.origin === 'self_check' && row.raw?.check_code === 'duplicate' &&
    row.status === 'open' && rowCanManage(row)
  return [
    ...(review ? [{ label:t('spare.merge.compare'), type:'primary', onClick:() => { merging.value = row } }] : []),
    ...(canUnlink(row) ? [{ label: t('spare.alert.unlink'), onClick: () => openUnlink(row) }] : []),
    ...(row.spare_id ? [{ label: t(rowCanManage(row) ? 'spare.alert.editPart' : 'spare.alert.viewPart'), onClick: () => emit(rowCanManage(row) ? 'edit-spare' : 'open-spare', row.spare_id) }] : []),
    ...(rowCanManage(row) ? [{ label: t('spare.alert.edit'), type: 'primary', onClick: () => edit(row) }] : []),
  ]
}
onMounted(load)
watch([status, duplicatesOnly], () => { page.value = 1; if (!checking.value) load() })
watch(() => auth.dept, () => { ++editSequence; merging.value = null; dialog.value = false; rows.value = []; parts.value = []; equipment.value = []; lastCheck.value = null; page.value = 1; load() })
onNetworkRecovery(load)
onUnmounted(() => { clearTimeout(searchTimer); ++loadSequence; ++editSequence })
defineExpose({ load })
</script>

<template>
  <section class="spare-issues" v-loading="loading">
    <p class="spi-hint">{{ t('spare.alert.hint') }}</p>
    <div class="toolbar">
      <el-input v-model="q" :placeholder="t('spare.alert.search')" clearable @input="search" />
      <el-select v-model="status" :disabled="checking" :aria-label="t('spare.alert.status')">
        <el-option v-for="value in ['open', 'resolved', 'all']" :key="value" :value="value" :label="t('spare.alert.statuses.' + value)" />
      </el-select>
      <el-checkbox v-model="duplicatesOnly" :disabled="checking">{{t('spare.merge.only')}}</el-checkbox>
      <el-button v-if="canManage" type="primary" :loading="checking" @click="check">{{ t('spare.alert.check') }}</el-button>
      <el-button v-if="canManage" @click="edit()">{{ t('spare.alert.add') }}</el-button>
    </div>
    <p class="spi-count">{{ t('spare.alert.openCount', { n: openCount }) }}</p>
    <p v-if="lastCheck" class="spi-checked">
      {{ t('spare.alert.lastChecked') }} {{ fmtFull(lastCheck.checked_at) }}
      <span v-if="checkedModules"> · {{ t('spare.alert.scope') }}：{{ checkedModules }}</span>
    </p>
    <div v-if="narrow" class="spi-cards">
      <p v-if="!rows.length && !loading" class="spi-muted">{{ t('spare.alert.none') }}</p>
      <article v-for="row in rows" :key="row.id" class="spi-card">
        <div class="spi-head"><el-tag :type="row.status === 'open' ? 'warning' : 'success'" size="small">{{ t('spare.alert.statuses.' + row.status) }}</el-tag><span>{{ categoryLabel(row.category) }}</span></div>
        <p class="spi-problem">{{ problemText(row) }}</p>
        <p v-if="row.spare" class="spi-related"><el-button link type="primary" @click="emit('open-spare', row.spare_id)">{{ spareName(row.spare) }}</el-button> {{ row.spare.model }}</p>
        <p v-if="row.equipment" class="spi-related">{{ equipmentName(row.equipment) }}</p>
        <p v-if="source(row)" class="spi-muted">{{ source(row) }}</p>
        <p v-if="row.note" class="spi-note">{{ t('spare.alert.note') }}：{{ row.note }}</p>
        <details v-if="rawText(row)" class="spi-raw"><summary>{{ t('spare.alert.original') }}</summary><pre>{{ rawText(row) }}</pre></details>
        <div class="spi-meta">{{ $pn(row.updated_by_name || row.created_by_name) }} · {{ fmtFull(row.updated_at || row.created_at) }}</div>
        <RowActions :items="actions(row)" :max="2" />
      </article>
    </div>
    <el-table v-else :data="rows" border size="small" :empty-text="t('spare.alert.none')">
      <el-table-column :label="t('spare.alert.status')" width="105"><template #default="{ row }"><el-tag :type="row.status === 'open' ? 'warning' : 'success'" size="small">{{ t('spare.alert.statuses.' + row.status) }}</el-tag></template></el-table-column>
      <el-table-column :label="t('spare.alert.problem')" min-width="270"><template #default="{ row }"><small class="spi-muted">{{ categoryLabel(row.category) }}</small><p class="spi-problem">{{ problemText(row) }}</p><details v-if="rawText(row)" class="spi-raw"><summary>{{ t('spare.alert.original') }}</summary><pre>{{ rawText(row) }}</pre></details></template></el-table-column>
      <el-table-column :label="t('spare.alert.related')" min-width="180"><template #default="{ row }"><el-button v-if="row.spare" link type="primary" @click="emit('open-spare', row.spare_id)">{{ spareName(row.spare) }}</el-button><div v-if="row.spare" class="spi-model">{{ row.spare.model }}</div><div v-if="row.equipment">{{ equipmentName(row.equipment) }}</div></template></el-table-column>
      <el-table-column :label="t('spare.alert.source')" min-width="190"><template #default="{ row }"><div class="spi-source">{{ source(row) || '—' }}</div></template></el-table-column>
      <el-table-column prop="note" :label="t('spare.alert.note')" min-width="180" />
      <el-table-column :label="t('common.actions')" :width="actionWidth" fixed="right"><template #default="{ row }"><RowActions :items="actions(row)" :max="2" /></template></el-table-column>
    </el-table>
    <el-pagination v-if="total > 30" v-model:current-page="page" :page-size="30" :total="total" layout="prev,pager,next" :small="narrow" @current-change="load" />

    <SpareMergeDialog :issue="merging" @close="merging=null" @merged="merged" />
    <el-dialog v-model="unlinkOpen" :title="t('spare.alert.unlinkTitle')" width="min(520px, 96vw)" append-to-body :close-on-click-modal="false">
      <p v-if="unlinkRow" class="spi-problem">{{ problemText(unlinkRow) }}</p>
      <p v-if="unlinkRow?.spare" class="spi-related">{{ spareName(unlinkRow.spare) }} · {{ unlinkRow.spare.model }}</p>
      <p class="spi-hint">{{ t('spare.alert.unlinkHint') }}</p>
      <el-form label-position="top" @submit.prevent="unlink">
        <el-form-item :label="t('spare.alert.unlinkNote')" required><el-input v-model="unlinkNote" type="textarea" :rows="2" maxlength="500" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="unlinkOpen = false">{{ t('common.cancel') }}</el-button><el-button type="primary" :loading="unlinking" :disabled="!unlinkNote.trim()" @click="unlink">{{ t('common.confirm') }}</el-button></template>
    </el-dialog>

    <el-dialog v-model="dialog" :title="t(editing ? 'spare.alert.edit' : 'spare.alert.add')" width="min(620px, 96vw)" append-to-body :close-on-click-modal="false">
      <el-form label-position="top" v-loading="formLoading" @submit.prevent="save">
        <template v-if="editing">
          <p class="spi-problem">{{ problemText(editing) }}</p>
          <p v-if="source(editing)" class="spi-muted">{{ source(editing) }}</p>
          <p class="spi-hint">{{ t('spare.alert.editHint') }}</p>
        </template>
        <template v-else>
          <el-form-item :label="t('spare.alert.category')"><el-select v-model="form.category" style="width: 100%"><el-option v-for="value in categories" :key="value" :value="value" :label="categoryLabel(value)" /></el-select></el-form-item>
          <el-form-item :label="t('spare.alert.problem')" required><el-input v-model="form.problem" type="textarea" :rows="3" maxlength="5000" /></el-form-item>
        </template>
        <el-form-item :label="t('spare.alert.relatedPart')"><el-select v-model="form.spare_id" filterable remote clearable :remote-method="searchParts" style="width: 100%"><el-option v-for="part in parts" :key="part.id" :value="part.id" :label="part.code + ' · ' + spareName(part) + ' · ' + part.model" /></el-select></el-form-item>
        <el-form-item :label="t('spare.equipment')"><el-select v-model="form.equipment_id" filterable clearable style="width: 100%"><el-option v-for="item in equipment" :key="item.id" :value="item.id" :label="equipmentName(item)" /></el-select></el-form-item>
        <el-form-item :label="t('spare.alert.note')"><el-input v-model="form.note" type="textarea" :rows="4" maxlength="10000" /></el-form-item>
        <el-form-item v-if="editing" :label="t('spare.alert.status')"><el-select v-model="form.status" style="width: 100%"><el-option v-for="value in ['open', 'resolved']" :key="value" :value="value" :label="t('spare.alert.statuses.' + value)" /></el-select></el-form-item>
      </el-form>
      <template #footer><el-button @click="dialog = false">{{ t('common.cancel') }}</el-button><el-button type="primary" :loading="saving" :disabled="!valid" @click="save">{{ t('common.save') }}</el-button></template>
    </el-dialog>
  </section>
</template>

<style scoped>
.spare-issues { min-height: 160px; }
.spare-issues .toolbar .el-input { width: 300px; }
.spare-issues .toolbar .el-select { width: 190px; }
.spi-hint, .spi-muted, .spi-meta { color: #909399; font-size: 13px; line-height: 1.6; }
.spi-count { color: #606266; font-size: 13px; }
.spi-checked { color: #606266; font-size: 13px; line-height: 1.6; overflow-wrap: anywhere; }
.spi-cards { display: flex; flex-direction: column; gap: 10px; }
.spi-card { background: #fff; border: 1px solid #e4e7ed; border-radius: 8px; padding: 12px; overflow-wrap: anywhere; }
.spi-head { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; font-size: 13px; }
.spi-problem { white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.6; margin: 8px 0; }
.spi-note { white-space: pre-wrap; line-height: 1.6; }
.spi-related, .spi-source, .spi-model { overflow-wrap: anywhere; line-height: 1.6; }
.spi-meta { margin: 8px 0; }
.spi-raw { color: #606266; margin: 8px 0; font-size: 13px; }
.spi-raw pre { white-space: pre-wrap; overflow-wrap: anywhere; max-height: 240px; overflow: auto; font-family: inherit; line-height: 1.5; }
.spi-raw summary { cursor: pointer; color: #409eff; }
.spare-issues :deep(.el-table .cell) { overflow-wrap: anywhere; }
@media (max-width: 767px) { .spare-issues .toolbar .el-input, .spare-issues .toolbar .el-select { width: 100%; } }
</style>
