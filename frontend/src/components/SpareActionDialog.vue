<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElDialog, ElForm, ElFormItem, ElInput, ElInputNumber, ElMessage, ElOption, ElSelect } from 'element-plus'
import api from '../api'
import { uuid } from '../offline'
import { qty, quantityPrecision, requireStockOnline, spareName } from '../spareUi'
const visible = defineModel({ type: Boolean })
const props = defineProps({ kind: String, part: { type:Object,default:null }, usage: { type:Object,default:null }, movement: { type:Object,default:null } })
const emit = defineEmits(['saved'])
const { t } = useI18n()
const saving = ref(false), loading = ref(false), current = ref(null), form = reactive({})
let opening = 0
watch(visible, async open => {
  const token = ++opening
  if (!open) return
  loading.value = true
  current.value = null
  Object.assign(form, { client_id:uuid(), quantity:null, balance_id:null, location:'', note:'', expected_version:undefined })
  try {
    const source = props.part || props.usage?.spare || (props.movement ? { id: props.movement.spare_id } : null)
    const fresh = source?.id ? (await api.get(`/spares/${source.id}`)).data : null
    if (!visible.value || token !== opening) return
    current.value = fresh
    const b = fresh?.balances?.[0]
    Object.assign(form, { client_id:uuid(), quantity:props.kind === 'count' ? Number(b?.quantity || 0) : 1, balance_id:b?.id || null, location:props.kind === 'return' ? props.usage?.location || '' : b?.location || '', note:'', expected_version:b?.version })
  } finally { if (token === opening) loading.value = false }
})

const balances = computed(() => current.value?.balances || [])
watch(() => form.balance_id, id => { const b = balances.value.find(x => x.id === id); if (b) { form.expected_version = b.version; if (props.kind === 'count') form.quantity = Number(b.quantity) } })
const valid = computed(() => {
  if (props.kind === 'reverse') return !!form.note?.trim() && !loading.value
  if (!current.value?.id) return false
  if (!Number.isFinite(form.quantity) || (props.kind === 'count' ? form.quantity < 0 : form.quantity <= 0)) return false
  if (['count','transfer'].includes(props.kind) && !form.balance_id) return false
  if (['receive','transfer','return'].includes(props.kind) && !form.location.trim()) return false
  return props.kind !== 'count' || !!form.note.trim()
})
async function save() {
  if (!valid.value || saving.value || !requireStockOnline(t)) return
  saving.value = true
  try {
    const b = { client_id:form.client_id, quantity:form.quantity, note:form.note.trim() }
    if (props.kind === 'reverse') await api.post(`/spares/movements/${props.movement.id}/reverse`, { client_id:form.client_id, note:form.note.trim() })
    else if (props.kind === 'return') await api.post(`/spares/usages/${props.usage.id}/return`, { ...b, location:form.location.trim() })
    else if (props.kind === 'count') await api.post(`/spares/${current.value.id}/count`, { ...b, balance_id:form.balance_id, expected_version:form.expected_version })
    else if (props.kind === 'transfer') await api.post(`/spares/${current.value.id}/transfer`, { ...b, from_balance_id:form.balance_id, location:form.location.trim() })
    else await api.post(`/spares/${current.value.id}/receive`, { ...b, location:form.location.trim() })
    visible.value = false; ElMessage.success(t('common.saved')); emit('saved')
  } finally { saving.value = false }
}
</script>
<template>
  <el-dialog v-model="visible" :title="t('spare.' + (kind || 'receive'))" width="min(480px, 96vw)" append-to-body :close-on-click-modal="false">
    <p v-if="current" class="spa-part"><b>{{ spareName(current) }}</b><br>{{ current.model }} · {{ current.code }}</p>
    <p v-if="kind === 'reverse'" class="spa-hint">{{ t('spare.reverseQuestion') }}</p>
    <el-form v-loading="loading" label-position="top" @submit.prevent="save">
      <el-form-item v-if="['count','transfer'].includes(kind)" :label="t(kind === 'transfer' ? 'spare.fromLocation' : 'spare.location')" required>
        <el-select v-model="form.balance_id" :disabled="loading" style="width:100%"><el-option v-for="b in balances" :key="b.id" :value="b.id" :label="b.location + ' · ' + t('spare.available') + ' ' + qty(b.available_qty)" /></el-select>
      </el-form-item>
      <el-form-item v-if="['receive','return','transfer'].includes(kind)" :label="t(kind === 'transfer' ? 'spare.toLocation' : 'spare.location')" required><el-input v-model="form.location" :disabled="loading" maxlength="100" /></el-form-item>
      <el-form-item v-if="kind !== 'reverse'" :label="t(kind === 'count' ? 'spare.actual' : 'spare.quantity')" required>
        <el-input-number v-model="form.quantity" :disabled="loading" :min="kind === 'count' ? 0 : quantityPrecision(current?.unit) === 0 ? 1 : 0.001" :precision="quantityPrecision(current?.unit)" :max="kind === 'return' ? Number(usage.quantity) - Number(usage.returned_qty || 0) : 1000000000" />
        <span v-if="current" class="spa-unit">{{ t('spare.units.' + current.unit) }}</span>
      </el-form-item>
      <el-form-item :label="t('spare.note')" :required="['count','reverse'].includes(kind)"><el-input v-model="form.note" :disabled="loading" type="textarea" :rows="2" maxlength="1000" /></el-form-item>
      <p v-if="kind === 'count'" class="spa-hint">{{ t('spare.countHint') }}</p>
    </el-form>
    <template #footer><el-button @click="visible = false">{{ t('common.cancel') }}</el-button><el-button type="primary" :loading="saving" :disabled="!valid || loading" @click="save">{{ t('common.confirm') }}</el-button></template>
  </el-dialog>
</template>
<style scoped>.spa-part { overflow-wrap:anywhere;line-height:1.6 }.spa-hint{color:#909399;line-height:1.6}.spa-unit{margin-left:8px}</style>
