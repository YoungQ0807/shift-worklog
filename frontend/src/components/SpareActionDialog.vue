<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElAutocomplete, ElButton, ElDialog, ElForm, ElFormItem, ElInput, ElInputNumber, ElMessage, ElOption, ElSelect, ElTag } from 'element-plus'
import { useAuth } from '../stores/auth'
import api from '../api'
import { uuid } from '../offline'
import { qty, quantityPrecision, requireStockOnline, spareName } from '../spareUi'
const visible = defineModel({ type: Boolean })
const props = defineProps({ kind: String, part: { type:Object,default:null }, usage: { type:Object,default:null }, movement: { type:Object,default:null } })
const emit = defineEmits(['saved'])
const { t } = useI18n()
const auth = useAuth()
// 库位 = 库房 / 货架 / 号（用户 2026-12-10：「XXX货架XXX号」），存成一个字符串「主仓库 / A / 12」，以前只填一段的照旧
const SEP = ' / '
const splitLoc = (v) => { const p = String(v || '').split(SEP); return p.length > 3 ? [p.slice(0, -2).join(SEP), p.at(-2), p.at(-1)] : [p[0] || '', p[1] || '', p[2] || ''] }
const joinLoc = () => [form.locArea, form.locShelf, form.locSlot].map((x) => String(x || '').trim()).filter(Boolean).join(SEP)
function setLoc(v) { [form.locArea, form.locShelf, form.locSlot] = splitLoc(v) }
const knownLocs = ref([])
function suggestAreas(q, cb) {
  const areas = [...new Set(knownLocs.value.map((l) => splitLoc(l)[0]).filter(Boolean))]
  const k = (q || '').trim().toLowerCase()
  cb(areas.filter((a) => !k || a.toLowerCase().includes(k)).map((value) => ({ value })))
}
const saving = ref(false), loading = ref(false), current = ref(null), form = reactive({})
let opening = 0
watch(visible, async open => {
  const token = ++opening
  if (!open) return
  loading.value = true
  current.value = null
  Object.assign(form, { client_id:uuid(), quantity:null, balance_id:null, locArea:'', locShelf:'', locSlot:'', unit:null, note:'', expected_version:undefined })
  if (['receive','return','transfer'].includes(props.kind) && !knownLocs.value.length) api.get('/spares/locations', { silent:true }).then((r) => { knownLocs.value = r.data }).catch(() => {})
  try {
    const source = props.part || props.usage?.spare || (props.movement ? { id: props.movement.spare_id } : null)
    const fresh = source?.id ? (await api.get(`/spares/${source.id}`)).data : null
    if (!visible.value || token !== opening) return
    current.value = fresh
    const b = fresh?.balances?.[0]
    Object.assign(form, { client_id:uuid(), quantity:props.kind === 'count' ? Number(b?.quantity || 0) : 1, balance_id:b?.id || null, unit:fresh?.unit || 'piece', note:'', expected_version:b?.version })
    setLoc(props.kind === 'return' ? props.usage?.location : props.kind === 'transfer' ? '' : b?.location)
  } finally { if (token === opening) loading.value = false }
})

const balances = computed(() => current.value?.balances || [])
const location = computed(() => joinLoc())
// 还没入过库的备件，入库时可以顺便选单位（入库以后后端不让改）
const unitEditable = computed(() => props.kind === 'receive' && !!current.value && !balances.value.length && auth.can('spare.manage'))
const unit = computed(() => (unitEditable.value ? form.unit : current.value?.unit) || 'piece')
watch(() => form.balance_id, id => { const b = balances.value.find(x => x.id === id); if (b) { form.expected_version = b.version; if (props.kind === 'count') form.quantity = Number(b.quantity) } })
const valid = computed(() => {
  if (props.kind === 'reverse') return !!form.note?.trim() && !loading.value
  if (!current.value?.id) return false
  if (!Number.isFinite(form.quantity) || (props.kind === 'count' ? form.quantity < 0 : form.quantity <= 0)) return false
  if (['count','transfer'].includes(props.kind) && !form.balance_id) return false
  if (['receive','transfer','return'].includes(props.kind) && (!String(form.locArea || '').trim() || location.value.length > 120)) return false
  return props.kind !== 'count' || !!form.note.trim()
})
async function save() {
  if (!valid.value || saving.value || !requireStockOnline(t)) return
  saving.value = true
  try {
    if (unitEditable.value && form.unit !== current.value.unit) current.value = (await api.patch(`/spares/${current.value.id}`, { unit:form.unit })).data
    const b = { client_id:form.client_id, quantity:form.quantity, note:form.note.trim() }
    if (props.kind === 'reverse') await api.post(`/spares/movements/${props.movement.id}/reverse`, { client_id:form.client_id, note:form.note.trim() })
    else if (props.kind === 'return') await api.post(`/spares/usages/${props.usage.id}/return`, { ...b, location:location.value })
    else if (props.kind === 'count') await api.post(`/spares/${current.value.id}/count`, { ...b, balance_id:form.balance_id, expected_version:form.expected_version })
    else if (props.kind === 'transfer') await api.post(`/spares/${current.value.id}/transfer`, { ...b, from_balance_id:form.balance_id, location:location.value })
    else await api.post(`/spares/${current.value.id}/receive`, { ...b, location:location.value })
    visible.value = false; ElMessage.success(t('common.saved')); emit('saved')
  } finally { saving.value = false }
}
</script>
<template>
  <el-dialog v-model="visible" data-enter="cancel" :title="t('spare.' + (kind || 'receive'))" width="min(480px, 96vw)" append-to-body :close-on-click-modal="false">
    <p v-if="current" class="spa-part"><b>{{ spareName(current) }}</b><br>{{ current.model }} · {{ current.code }}</p>
    <p v-if="kind === 'reverse'" class="spa-hint">{{ t('spare.reverseQuestion') }}</p>
    <el-form v-loading="loading" label-position="top" @submit.prevent>
      <el-form-item v-if="['count','transfer'].includes(kind)" :label="t(kind === 'transfer' ? 'spare.fromLocation' : 'spare.location')" required>
        <el-select v-model="form.balance_id" :disabled="loading" style="width:100%"><el-option v-for="b in balances" :key="b.id" :value="b.id" :label="b.location + ' · ' + t('spare.available') + ' ' + qty(b.available_qty)" /></el-select>
      </el-form-item>
      <el-form-item v-if="['receive','return','transfer'].includes(kind)" :label="t(kind === 'transfer' ? 'spare.toLocation' : 'spare.location')" required class="spa-loc-item">
        <div class="spa-loc">
          <label class="spa-loc-area"><small>{{ t('spare.locArea') }}</small><el-autocomplete v-model="form.locArea" :fetch-suggestions="suggestAreas" :disabled="loading" maxlength="80" :placeholder="t('spare.locAreaPh')" /></label>
          <label class="spa-loc-shelf"><small>{{ t('spare.locShelf') }}</small><el-input v-model="form.locShelf" :disabled="loading" maxlength="20" :placeholder="t('spare.locShelfPh')" /></label>
          <label class="spa-loc-slot"><small>{{ t('spare.locSlot') }}</small><el-input v-model="form.locSlot" :disabled="loading" maxlength="20" :placeholder="t('spare.locSlotPh')" /></label>
        </div>
        <div class="spa-loc-preview">{{ location ? t('spare.locPreview', { loc: location }) : '\u00a0' }}</div>
        <div v-if="kind === 'receive' && balances.length" class="spa-loc-used">{{ t('spare.locUsed') }}
          <el-tag v-for="b in balances" :key="b.id" size="small" effect="plain" v-press class="spa-loc-tag" @click="setLoc(b.location)">{{ b.location }}</el-tag>
        </div>
      </el-form-item>
      <el-form-item v-if="kind !== 'reverse'" :label="t(kind === 'count' ? 'spare.actual' : 'spare.quantity')" required>
        <el-input-number v-model="form.quantity" :disabled="loading" :min="kind === 'count' ? 0 : quantityPrecision(unit) === 0 ? 1 : 0.001" :precision="quantityPrecision(unit)" :max="kind === 'return' ? Number(usage.quantity) - Number(usage.returned_qty || 0) : 1000000000" />
        <el-select v-if="unitEditable" v-model="form.unit" class="spa-unit spa-unit-select"><el-option v-for="u in ['piece','set','device','m','kg','l']" :key="u" :value="u" :label="t('spare.units.' + u)" /></el-select>
        <span v-else-if="current" class="spa-unit">{{ t('spare.units.' + current.unit) }}</span>
        <div v-if="unitEditable" class="spa-hint spa-unit-hint">{{ t('spare.unitHint') }}</div>
      </el-form-item>
      <el-form-item :label="t('spare.note')" :required="['count','reverse'].includes(kind)"><el-input v-model="form.note" :disabled="loading" type="textarea" :rows="2" maxlength="1000" /></el-form-item>
      <p v-if="kind === 'count'" class="spa-hint">{{ t('spare.countHint') }}</p>
    </el-form>
    <template #footer><el-button @click="visible = false">{{ t('common.cancel') }}</el-button><el-button type="primary" :loading="saving" :disabled="!valid || loading" @click="save">{{ t('common.confirm') }}</el-button></template>
  </el-dialog>
</template>
<style scoped>.spa-loc{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr) minmax(0,1fr);gap:8px;width:100%}.spa-loc label{display:flex;flex-direction:column;min-width:0}.spa-loc small{color:var(--el-text-color-secondary);line-height:1.6}.spa-loc :deep(.el-autocomplete){width:100%}.spa-loc-preview{width:100%;color:var(--el-text-color-regular);line-height:1.6;min-height:22px;overflow-wrap:anywhere}.spa-loc-used{width:100%;color:var(--el-text-color-secondary);line-height:1.8}.spa-loc-tag{cursor:pointer;margin:0 6px 4px 0}.spa-unit-select{width:110px}.spa-unit-hint{width:100%;margin:4px 0 0}@media(max-width:480px){.spa-loc{grid-template-columns:1fr 1fr}.spa-loc-area{grid-column:1/-1}}.spa-part { overflow-wrap:anywhere;line-height:1.6 }.spa-hint{color:var(--el-text-color-secondary);line-height:1.6}.spa-unit{margin-left:8px}</style>
