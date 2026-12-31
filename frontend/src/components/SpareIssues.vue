<script setup>
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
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
import { offerUndo, raiseUndo, undo } from '../undo'
import RowActions from './RowActions.vue'
import EquipmentParts from './EquipmentParts.vue'
import SpareForm from './SpareForm.vue'
import SpareIssueExplain from './SpareIssueExplain.vue'
import SpareMergeDialog from './SpareMergeDialog.vue'
import { confirmBox } from '../confirm'

const emit = defineEmits(['count', 'open-spare', 'edit-spare', 'merged'])
const { t, te, locale } = useI18n()
const auth = useAuth()
const narrow = useNarrow()
const canManage = computed(() => auth.deptOk('spare.manage'))
const duplicatesOnly = ref(false)
const status = ref('open'), q = ref(''), page = ref(1), kind = ref('')
const kinds = ref([])
const rows = ref([]), total = ref(0), openCount = ref(0)
const loading = ref(false), checking = ref(false)
const lastCheck = ref(null), merging = ref(null)
const dialog = ref(false), saving = ref(false), editing = ref(null), formLoading = ref(false)
const form = reactive({})
const parts = ref([]), equipment = ref([])
const categories = ['model', 'equipment', 'data', 'import', 'stock', 'system', 'other']
// 列表现在显示的是按哪些条件查的：「全选当前筛选」只按它处理，不用还没查出来的搜索字
const applied = ref({ status: 'open', q: '', kind: '', duplicates_only: false })
const filtered = computed(() => { const f = applied.value; return !!(f.q || f.kind || f.duplicates_only || f.status !== 'open') })
let loadSequence = 0, editSequence = 0, searchTimer
const actionWidth = useActionsWidth(() => [t('spare.alert.edit'), t(canManage.value ? 'spare.alert.editPart' : 'spare.alert.viewPart'), ...(canManage.value ? [t('spare.alert.unlink')] : [])])
const rowCanManage = row => typeof row.can_manage === 'boolean' ? row.can_manage : canManage.value
const categoryLabel = value => te('spare.alert.categories.' + value) ? t('spare.alert.categories.' + value) : value
const equipmentName = spareEquipmentLabel
const source = row => [row.source_file, row.source_sheet, row.source_row ? t('spare.alert.sourceRow', { n: row.source_row }) : ''].filter(Boolean).join(' · ')
// 自检的问题文字存的是中文；按问题代码换成当前界面语言（人工 / 导入记的问题原样显示）
const FIELD_LABELS = { '名称': 'name', '规格型号': 'model', '备件编码': 'code', '生产厂家': 'manufacturer', '主要技术参数': 'technicalParameters', '适用设备': 'equipment' }
const refLabel = f => te('log.field.' + f) ? t('log.field.' + f) : t('log.ui.other')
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
  if (code.startsWith('missing_') && te(base + 'missing_ref')) return t(base + 'missing_ref', { field: refLabel(raw.field || code.slice(8)) })
  if (te(base + code)) return t(base + code)
  if (raw.object_type === 'health' && te(base + 'other')) return t(base + 'other')
  return row.problem
}
// 异常类型（用户 2026-12-16）：自检按「对象 + 问题代码」，人工 / 导入按「来源 + 分类」，后面写条数
function kindLabel(k) {
  if (k.origin === 'self_check') {
    const key = k.object_type + '.' + k.check_code
    if (te('spare.alert.kindGeneric.' + key)) return t('spare.alert.kindGeneric.' + key)
    if (String(k.check_code).startsWith('missing_') && k.check_code !== 'missing_fields') return t('spare.alert.kindGeneric.missing_ref')
    const base = 'spare.alert.checks.' + key
    return te(base) ? t(base) : key
  }
  return t(k.origin === 'import' ? 'spare.alert.kindImport' : 'spare.alert.kindManual') + ' · ' + categoryLabel(k.category)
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
    const used = { status: status.value, q: q.value.trim(), kind: kind.value || '', duplicates_only: duplicatesOnly.value }
    const filter = { status: used.status, duplicates_only: used.duplicates_only, q: used.q || undefined }
    const [data, found] = await Promise.all([
      api.get('/spares/issues', { params: { ...filter, kind: used.kind || undefined, page: page.value, page_size: 30 } }).then(r => r.data),
      api.get('/spares/issues/kinds', { params: filter }).then(r => r.data),
    ])
    if (sequence !== loadSequence || department !== auth.dept) return
    kinds.value = found || []
    // 筛选的类型在当前状态 / 搜索下没有了：照样留在下拉里（0 条），不自己跳走
    if (kind.value && !kinds.value.some(k => k.kind === kind.value)) {
      const [origin, rest] = kind.value.split(':')
      const [object_type, check_code] = (rest || '').split('.')
      kinds.value.push(origin === 'check' ? { kind: kind.value, origin: 'self_check', object_type, check_code, count: 0 } : { kind: kind.value, origin, category: rest, count: 0 })
    }
    applied.value = used
    rows.value = data.items || []
    version.value++
    clearSelection()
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
// 批量处理：勾选本页的几条，或「选中当前筛选的全部」
const picked = ref([]), allMatching = ref(false), tableRef = ref(null), batching = ref(false)
const selCount = computed(() => allMatching.value ? total.value : picked.value.length)
function clearSelection() { picked.value = []; allMatching.value = false; tableRef.value?.clearSelection() }
function onSelect(list) { picked.value = list.map(r => r.id); if (allMatching.value && list.length < rows.value.length) allMatching.value = false }
function toggleCard(row, on) { picked.value = on ? [...picked.value, row.id] : picked.value.filter(id => id !== row.id); allMatching.value = false }
async function selectAllMatching() {
  // 先把本页都勾上（会触发 selection-change），再标「全部」，否则中途的事件会把「全部」撤掉
  rows.value.forEach(r => tableRef.value?.toggleRowSelection(r, true))
  await nextTick()
  picked.value = rows.value.map(r => r.id)
  allMatching.value = true
}
const unlinkKinds = ['check:part.no_part', 'check:part.equipment_mapping']
const canBatchUnlink = computed(() => allMatching.value ? unlinkKinds.includes(applied.value.kind)
  : rows.value.some(r => picked.value.includes(r.id) && r.raw?.object_type === 'part' && UNLINK_CODES.includes(r.raw?.check_code) && r.status === 'open'))
const batchTarget = () => allMatching.value
  ? { filter: { ...applied.value } }
  : { ids: [...picked.value] }
async function runBatch(action, note = '') {
  if (!selCount.value || batching.value || !requireStockOnline(t)) return false
  batching.value = true
  try {
    const r = (await api.post('/spares/issues/batch', { ...batchTarget(), action, note }, { timeout: 120000 })).data
    ElMessage.success(t('spare.alert.batchDone', { changed: r.changed }) + (r.skipped ? t('spare.alert.batchSkipped', { skipped: r.skipped }) : ''))
    await load()
    return true
  } finally { batching.value = false }
}
async function batchStatus(action) {
  const label = t(action === 'resolve' ? 'spare.alert.batchResolve' : 'spare.alert.batchReopen')
  try { await confirmBox(t('spare.alert.batchConfirm', { n: selCount.value, action: label }), label, { type: 'warning' }) } catch { return }
  await runBatch(action)
}
const batchOpen = ref(false), batchAction = ref('note'), batchNote = ref('')
function openBatch(action) { batchAction.value = action; batchNote.value = action === 'unlink' ? t('spare.alert.unlinkDefault') : ''; batchOpen.value = true }
async function submitBatch() { if (batchNote.value.trim() && await runBatch(batchAction.value, batchNote.value.trim())) batchOpen.value = false }
// 「问题出在哪里」（用户 2026-12-26）：展开时才查；改完只重查这一条，不用跑全部自检
const openIds = ref([]), version = ref(0), fixing = ref(false)
function toggle(row) { openIds.value = openIds.value.includes(row.id) ? openIds.value.filter(id => id !== row.id) : [...openIds.value, row.id] }
const fixRow = ref(null), fixes = ref([]), preset = ref(null)
const spareOpen = ref(false), sparePart = ref(null)
const partOpen = ref(false), partMachine = ref(null), partFocus = ref(null)
async function fixSpare(row, { id, fixes: list }) {
  const department = auth.dept
  const part = (await api.get(`/spares/${id}`)).data
  if (department !== auth.dept) return
  fixRow.value = row; sparePart.value = part; fixes.value = list; preset.value = null; spareOpen.value = true
}
function newSpare(row, values) { fixRow.value = row; sparePart.value = null; fixes.value = []; preset.value = values; spareOpen.value = true }
function fixPart(row, { equipment: machine, partId, fixes: list }) {
  fixRow.value = row; partMachine.value = machine; partFocus.value = { partId, fixes: list }; partOpen.value = true
}
async function recheck(row) {
  if (!row || fixing.value) return
  fixing.value = true
  try {
    const { present } = (await api.post(`/spares/issues/${row.id}/recheck`)).data
    if (present) ElMessage.warning({ message: t('spare.alert.explain.stillThere'), duration: 6000 })
    else ElMessage.success(t('spare.alert.explain.closed'))
  } catch { /* 接口错误已经提示 */ }
  finally { fixing.value = false }
  await load()
}
async function markNoSpare(row, item) {
  if (fixing.value || !requireStockOnline(t)) return
  try { await confirmBox(t('spare.alert.explain.noSpareConfirm', { part: localText(item.name).text }), t('spare.alert.explain.markNoSpare'), { type: 'warning' }) } catch { return }
  offerUndo('part', item.id, await api.patch(`/equipment/${item.equipment.id}/parts/${item.id}`, { no_spare: true }),
    `${item.equipment.code} · ${localText(item.name).text}`)
  raiseUndo()
  await recheck(row)
}
async function notSame(row) {
  if (fixing.value || !requireStockOnline(t)) return
  try { await confirmBox(t('spare.alert.explain.notSameConfirm'), t('spare.alert.explain.notSame'), { type: 'warning' }) } catch { return }
  fixing.value = true
  try {
    await api.patch(`/spares/issues/${row.id}`, { status: 'resolved' })
    ElMessage.success(t('common.saved'))
  } finally { fixing.value = false }
  await load()
}
onMounted(load)
watch(() => undo.done, load) // 撤销后异常可能重新打开
watch([status, duplicatesOnly], () => { page.value = 1; if (!checking.value) load() })
watch(kind, () => { page.value = 1; load() })
watch(() => auth.dept, () => { ++editSequence; merging.value = null; dialog.value = false; spareOpen.value = false; partOpen.value = false; openIds.value = []; rows.value = []; kind.value = ''; parts.value = []; equipment.value = []; lastCheck.value = null; page.value = 1; load() })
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
      <el-select v-model="kind" class="spi-kind" :disabled="checking" :aria-label="t('spare.alert.kind')" :placeholder="t('spare.alert.kindAll')">
        <el-option value="" :label="t('spare.alert.kindAll')" />
        <el-option v-for="k in kinds" :key="k.kind" :value="k.kind" :label="kindLabel(k) + '（' + k.count + '）'">
          <span class="spi-kopt"><span>{{ kindLabel(k) }}</span><b>{{ k.count }}</b></span>
        </el-option>
      </el-select>
      <el-checkbox v-model="duplicatesOnly" :disabled="checking">{{t('spare.merge.only')}}</el-checkbox>
      <el-button v-if="canManage" type="primary" :loading="checking" @click="check">{{ t('spare.alert.check') }}</el-button>
      <el-button v-if="canManage" @click="edit()">{{ t('spare.alert.add') }}</el-button>
    </div>
    <p class="spi-count">{{ t('spare.alert.openCount', { n: openCount }) }}<span v-if="filtered" class="spi-found"> · {{ t('spare.alert.found', { n: total }) }}</span></p>
    <div v-if="canManage" class="spi-batch">
      <span class="spi-sel">{{ allMatching ? t('spare.alert.selectAllOn', { n: total }) : t('spare.alert.selected', { n: picked.length }) }}</span>
      <el-button v-if="!allMatching && total > 0" link type="primary" @click="selectAllMatching">{{ t('spare.alert.selectAll', { n: total }) }}</el-button>
      <el-button v-else-if="allMatching" link @click="clearSelection">{{ t('spare.alert.clearSel') }}</el-button>
      <span class="spi-bbtns">
        <el-button size="small" type="primary" :disabled="!selCount" :loading="batching" @click="batchStatus('resolve')">{{ t('spare.alert.batchResolve') }}</el-button>
        <el-button size="small" :disabled="!selCount" @click="batchStatus('reopen')">{{ t('spare.alert.batchReopen') }}</el-button>
        <el-button size="small" :disabled="!selCount" @click="openBatch('note')">{{ t('spare.alert.batchNote') }}</el-button>
        <el-button size="small" :disabled="!selCount || !canBatchUnlink" @click="openBatch('unlink')">{{ t('spare.alert.batchUnlink') }}</el-button>
      </span>
    </div>
    <p v-if="lastCheck" class="spi-checked">
      {{ t('spare.alert.lastChecked') }} {{ fmtFull(lastCheck.checked_at) }}
      <span v-if="checkedModules"> · {{ t('spare.alert.scope') }}：{{ checkedModules }}</span>
    </p>
    <div v-if="narrow" class="spi-cards">
      <p v-if="!rows.length && !loading" class="spi-muted">{{ t('spare.alert.none') }}</p>
      <article v-for="row in rows" :key="row.id" class="spi-card">
        <div class="spi-head"><el-checkbox v-if="canManage && rowCanManage(row)" :model-value="allMatching || picked.includes(row.id)" @change="v => toggleCard(row, v)" /><el-tag :type="row.status === 'open' ? 'warning' : 'success'" size="small">{{ t('spare.alert.statuses.' + row.status) }}</el-tag><span>{{ categoryLabel(row.category) }}</span></div>
        <p class="spi-problem">{{ problemText(row) }}</p>
        <p v-if="row.spare" class="spi-related"><el-button link type="primary" @click="emit('open-spare', row.spare_id)">{{ spareName(row.spare) }}</el-button> {{ row.spare.model }}</p>
        <p v-if="row.equipment" class="spi-related">{{ equipmentName(row.equipment) }}</p>
        <p v-if="source(row)" class="spi-muted">{{ source(row) }}</p>
        <p v-if="row.note" class="spi-note">{{ t('spare.alert.note') }}：{{ row.note }}</p>
        <button type="button" class="spi-toggle" :aria-expanded="openIds.includes(row.id)" @click="toggle(row)"><span class="spi-arrow" :class="{ on: openIds.includes(row.id) }">▸</span> {{ t('spare.alert.explain.title') }}</button>
        <div class="spi-meta">{{ $pn(row.updated_by_name || row.created_by_name) }} · {{ fmtFull(row.updated_at || row.created_at) }}</div>
        <RowActions :items="actions(row)" :max="2" />
        <SpareIssueExplain v-if="openIds.includes(row.id)" class="spi-panel" :key="row.id + ':' + version" :issue="row" :problem="problemText(row)" :source="source(row)" :raw="rawText(row)" :can-manage="rowCanManage(row)" :can-unlink="!!canUnlink(row)" :busy="fixing"
          @edit-spare="v => fixSpare(row, v)" @edit-part="v => fixPart(row, v)" @new-spare="v => newSpare(row, v)" @no-spare="v => markNoSpare(row, v)" @unlink="openUnlink(row)" @merge="merging = row" @resolve="notSame(row)" @recheck="recheck(row)" />
      </article>
    </div>
    <el-table v-else ref="tableRef" v-rove :data="rows" row-key="id" border size="small" :empty-text="t('spare.alert.none')" :expand-row-keys="openIds" @selection-change="onSelect">
      <el-table-column type="expand" width="1" class-name="spi-expand" label-class-name="spi-expand"><template #default="{ row }"><SpareIssueExplain :key="row.id + ':' + version" :issue="row" :problem="problemText(row)" :source="source(row)" :raw="rawText(row)" :can-manage="rowCanManage(row)" :can-unlink="!!canUnlink(row)" :busy="fixing"
          @edit-spare="v => fixSpare(row, v)" @edit-part="v => fixPart(row, v)" @new-spare="v => newSpare(row, v)" @no-spare="v => markNoSpare(row, v)" @unlink="openUnlink(row)" @merge="merging = row" @resolve="notSame(row)" @recheck="recheck(row)" /></template></el-table-column>
      <el-table-column v-if="canManage" type="selection" width="40" :selectable="row => rowCanManage(row)" />
      <el-table-column :label="t('spare.alert.status')" width="105"><template #default="{ row }"><el-tag :type="row.status === 'open' ? 'warning' : 'success'" size="small">{{ t('spare.alert.statuses.' + row.status) }}</el-tag></template></el-table-column>
      <el-table-column :label="t('spare.alert.problem')" min-width="270"><template #default="{ row }"><small class="spi-muted">{{ categoryLabel(row.category) }}</small><p class="spi-problem">{{ problemText(row) }}</p><button type="button" class="spi-toggle" :aria-expanded="openIds.includes(row.id)" @click="toggle(row)"><span class="spi-arrow" :class="{ on: openIds.includes(row.id) }">▸</span> {{ t('spare.alert.explain.title') }}</button></template></el-table-column>
      <el-table-column :label="t('spare.alert.related')" min-width="180"><template #default="{ row }"><el-button v-if="row.spare" link type="primary" @click="emit('open-spare', row.spare_id)">{{ spareName(row.spare) }}</el-button><div v-if="row.spare" class="spi-model">{{ row.spare.model }}</div><div v-if="row.equipment">{{ equipmentName(row.equipment) }}</div></template></el-table-column>
      <el-table-column :label="t('spare.alert.source')" min-width="190"><template #default="{ row }"><div class="spi-source">{{ source(row) || '—' }}</div></template></el-table-column>
      <el-table-column prop="note" :label="t('spare.alert.note')" min-width="180" />
      <el-table-column :label="t('common.actions')" :width="actionWidth" fixed="right"><template #default="{ row }"><RowActions :items="actions(row)" :max="2" /></template></el-table-column>
    </el-table>
    <el-pagination v-if="total > 30" v-model:current-page="page" :page-size="30" :total="total" layout="prev,pager,next" :small="narrow" @current-change="load" />

    <el-dialog v-model="batchOpen" data-enter="cancel" :title="batchAction === 'unlink' ? t('spare.alert.batchUnlink') : t('spare.alert.batchNoteTitle', { n: selCount })" width="min(520px, 96vw)" append-to-body :close-on-click-modal="false">
      <p class="spi-hint">{{ batchAction === 'unlink' ? t('spare.alert.batchUnlinkHint') : t('spare.alert.batchNoteHint') }}</p>
      <p class="spi-count">{{ allMatching ? t('spare.alert.selectAllOn', { n: total }) : t('spare.alert.selected', { n: picked.length }) }}</p>
      <el-form label-position="top" @submit.prevent="submitBatch">
        <el-form-item :label="t(batchAction === 'unlink' ? 'spare.alert.unlinkNote' : 'spare.alert.note')" required><el-input v-model="batchNote" type="textarea" :rows="3" maxlength="2000" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="batchOpen = false">{{ t('common.cancel') }}</el-button><el-button type="primary" :loading="batching" :disabled="!batchNote.trim()" @click="submitBatch">{{ t('common.confirm') }}</el-button></template>
    </el-dialog>

    <SpareMergeDialog :issue="merging" @close="merging=null" @merged="merged" />
    <SpareForm v-model="spareOpen" :part="sparePart" :fixes="fixes" :preset="preset" @done="recheck(fixRow)" @conflict="load" />
    <EquipmentParts v-model="partOpen" :equipment="partMachine" :focus="partFocus" @saved="recheck(fixRow)" />
    <el-dialog v-model="unlinkOpen" data-enter="cancel" :title="t('spare.alert.unlinkTitle')" width="min(520px, 96vw)" append-to-body :close-on-click-modal="false">
      <p v-if="unlinkRow" class="spi-problem">{{ problemText(unlinkRow) }}</p>
      <p v-if="unlinkRow?.spare" class="spi-related">{{ spareName(unlinkRow.spare) }} · {{ unlinkRow.spare.model }}</p>
      <p class="spi-hint">{{ t('spare.alert.unlinkHint') }}</p>
      <el-form label-position="top" @submit.prevent="unlink">
        <el-form-item :label="t('spare.alert.unlinkNote')" required><el-input v-model="unlinkNote" type="textarea" :rows="2" maxlength="500" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="unlinkOpen = false">{{ t('common.cancel') }}</el-button><el-button type="primary" :loading="unlinking" :disabled="!unlinkNote.trim()" @click="unlink">{{ t('common.confirm') }}</el-button></template>
    </el-dialog>

    <el-dialog v-model="dialog" data-enter="ctrl" :title="t(editing ? 'spare.alert.edit' : 'spare.alert.add')" width="min(620px, 96vw)" append-to-body :close-on-click-modal="false">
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
.spare-issues .toolbar .el-input { width: 360px; }
.spare-issues .toolbar .el-select { width: 190px; }
.spare-issues .toolbar .el-select.spi-kind { width: 320px; }
.spi-kopt { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }
.spi-kopt span { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.spi-kopt b { flex: none; white-space: nowrap; font-variant-numeric: tabular-nums; color: var(--el-text-color-secondary); font-weight: 500; }
.spi-batch { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 12px; min-height: 32px; margin: 4px 0 10px; font-size: 13px; color: var(--el-text-color-regular); }
.spi-bbtns { display: flex; flex-wrap: wrap; gap: 6px; margin-left: auto; }
.spi-bbtns .el-button + .el-button { margin-left: 0; }
.spi-hint, .spi-muted, .spi-meta { color: var(--el-text-color-secondary); font-size: 13px; line-height: 1.6; }
.spi-count { color: var(--el-text-color-regular); font-size: 13px; }
.spi-checked { color: var(--el-text-color-regular); font-size: 13px; line-height: 1.6; overflow-wrap: anywhere; }
.spi-cards { display: flex; flex-direction: column; gap: 10px; }
.spi-card { background: var(--el-bg-color); border: 1px solid var(--el-border-color-light); border-radius: 8px; padding: 12px; overflow-wrap: anywhere; }
.spi-head { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; font-size: 13px; }
.spi-problem { white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.6; margin: 8px 0; }
.spi-note { white-space: pre-wrap; line-height: 1.6; }
.spi-related, .spi-source, .spi-model { overflow-wrap: anywhere; line-height: 1.6; }
.spi-meta { margin: 8px 0; }
.spi-toggle { border: 0; background: none; padding: 2px 0; font: inherit; font-size: 13px; line-height: 1.6; color: var(--el-color-primary); cursor: pointer; text-align: left; }
.spi-toggle:hover { text-decoration: underline; }
.spi-arrow { display: inline-block; transition: transform .15s; }
.spi-arrow.on { transform: rotate(90deg); }
.spi-panel { margin-top: 10px; }
.spare-issues :deep(.spi-expand .cell) { display: none; }
.spare-issues :deep(.el-table__expanded-cell) { padding: 8px 12px; }
/* 表格比页面宽时，展开的内容按看得见的宽度排，不跟着左右滚动 */
.spare-issues :deep(.el-table) { container-type: inline-size; }
.spare-issues :deep(.el-table__expanded-cell .spare-explain) { position: sticky; left: 12px; width: calc(100cqw - 26px); box-sizing: border-box; }
.spare-issues :deep(.el-table .cell) { overflow-wrap: anywhere; }
@media (max-width: 767px) {
  .spare-issues .toolbar .el-input, .spare-issues .toolbar .el-select, .spare-issues .toolbar .el-select.spi-kind { width: 100%; }
  .spi-bbtns { margin-left: 0; width: 100%; }
}
</style>
