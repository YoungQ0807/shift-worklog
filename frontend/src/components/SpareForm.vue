<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCheckbox, ElDialog, ElForm, ElFormItem, ElInput, ElInputNumber, ElMessage, ElOption, ElSelect } from 'element-plus'
import api from '../api'
import { localText } from '../i18n'
import { noteWithMetadata, requireStockOnline, spareEquipmentLabel, visibleSpareNote } from '../spareUi'
const visible = defineModel({ type: Boolean })
const props = defineProps({ part: { type: Object, default: null } })
const emit = defineEmits(['saved'])
const { t, locale } = useI18n()
const form = reactive({})
const equipment = ref([]), saving = ref(false), photo = ref(null), fileInput = ref(), savedPart = ref(null)
watch(visible, async open => {
  if (!open) return
  const p = props.part
  Object.assign(form, { code: p?.code || '', name: localText(p?.name || {}, p?.source_lang).text, model: p?.model || '', technical_parameters: p?.technical_parameters || '', manufacturer: p?.manufacturer || '', order_number: p?.order_number || '', unit: p?.unit || 'piece', minimum_qty: Number(p?.minimum_qty || 0), equipment_ids: [...(p?.equipment_ids || [])], note: visibleSpareNote(p?.note || {}, p?.source_lang), is_active: p?.is_active ?? true, deletePhoto: false, no_part_note: p?.no_part_note || '' })
  photo.value = null
  savedPart.value = null
  equipment.value = (await api.get('/equipment')).data
})
const valid = computed(() => form.name?.trim() && form.model?.trim() && Number.isFinite(form.minimum_qty) && form.minimum_qty >= 0)
async function save() {
  if (!valid.value || saving.value || !requireStockOnline(t)) return
  saving.value = true
  try {
    const p = props.part || savedPart.value
    const body = { code: form.code.trim() || null, name: { ...(p?.name || {}), [locale.value]: form.name.trim() }, lang: locale.value, model: form.model.trim(), technical_parameters: form.technical_parameters?.trim() || '', manufacturer: form.manufacturer?.trim() || '', order_number: form.order_number?.trim() || '', unit: form.unit, minimum_qty: form.minimum_qty, equipment_ids: form.equipment_ids, note: { ...(p?.note || {}), [locale.value]: noteWithMetadata(form.note || null, p?.note?.[locale.value]) }, is_active: form.is_active, ...(p ? { no_part_note: form.no_part_note?.trim() || '' } : {}) }
    const result = p ? await api.patch(`/spares/${p.id}`, body) : await api.post('/spares', body)
    savedPart.value = result.data
    emit('saved', result.data)
    const id = result.data.id
    if (photo.value) { const data = new FormData(); data.append('file', photo.value); await api.post(`/spares/${id}/photo`, data) }
    else if (form.deletePhoto && p?.photo_url && !p.photo_from_part) await api.delete(`/spares/${id}/photo`)
    visible.value = false
    ElMessage.success(t('common.saved')); emit('saved', result.data)
  } finally { saving.value = false }
}
</script>
<template>
  <el-dialog v-model="visible" data-enter="ctrl" :title="part ? t('common.edit') + ' · ' + part.code : t('spare.add')" width="min(600px, 96vw)" append-to-body :close-on-click-modal="false">
    <el-form label-position="top" @submit.prevent="save" class="spare-form">
      <el-form-item :label="t('spare.code')"><el-input v-model="form.code" :placeholder="t('spare.autoCode')" maxlength="60" /></el-form-item>
      <el-form-item :label="t('spare.name')" required><el-input v-model="form.name" maxlength="200" /></el-form-item>
      <el-form-item :label="t('spare.model')" required><el-input v-model="form.model" maxlength="200" /></el-form-item>
      <el-form-item :label="t('spare.manufacturer')"><el-input v-model="form.manufacturer" maxlength="200" /></el-form-item>
      <el-form-item :label="t('spare.orderNumber')"><el-input v-model="form.order_number" maxlength="200" /></el-form-item>
      <el-form-item :label="t('spare.technicalParameters')"><el-input v-model="form.technical_parameters" type="textarea" :rows="3" maxlength="10000" /></el-form-item>
      <div class="spf-grid">
        <el-form-item :label="t('spare.unit')"><el-select v-model="form.unit"><el-option v-for="u in ['piece','set','device','m','kg','l']" :key="u" :value="u" :label="t('spare.units.' + u)" /></el-select></el-form-item>
        <el-form-item :label="t('spare.minimum')"><el-input-number v-model="form.minimum_qty" :min="0" :precision="3" /></el-form-item>
      </div>
      <el-form-item :label="t('spare.equipment')"><el-select v-model="form.equipment_ids" multiple filterable style="width:100%"><el-option v-for="e in equipment" :key="e.id" :value="e.id" :label="spareEquipmentLabel(e)" /></el-select></el-form-item>
      <el-form-item :label="t('spare.note')"><el-input v-model="form.note" type="textarea" :rows="2" maxlength="2000" /></el-form-item>
      <el-form-item :label="t('spare.photo')">
        <div class="spf-photo"><img v-if="part?.photo_url && !form.deletePhoto && !photo" :src="part.photo_url" :alt="form.name" />
          <input ref="fileInput" type="file" accept="image/*" @change="photo = $event.target.files[0] || null" />
          <small v-if="part?.photo_from_part && !photo">{{ t('spare.photoFromPart') }}</small>
          <small>{{ t('spare.photoHint') }}</small><el-checkbox v-if="part?.photo_url && !part.photo_from_part" v-model="form.deletePhoto">{{ t('spare.deletePhoto') }}</el-checkbox>
        </div>
      </el-form-item>
      <el-form-item v-if="part" :label="t('spare.noPartNote')"><el-input v-model="form.no_part_note" maxlength="500" clearable /><small class="spf-hint">{{ t('spare.noPartNoteHint') }}</small></el-form-item>
      <el-checkbox v-model="form.is_active">{{ t('spare.enabled') }}</el-checkbox>
      <p class="spf-hint">{{ t('spare.newPartHint') }}</p>
    </el-form>
    <template #footer><el-button @click="visible = false">{{ t('common.cancel') }}</el-button><el-button type="primary" :loading="saving" :disabled="!valid" @click="save">{{ t('common.save') }}</el-button></template>
  </el-dialog>
</template>
<style scoped>
.spf-grid { display:grid;grid-template-columns:1fr 1fr;gap:12px }.spf-grid .el-input-number { max-width:100% }.spf-photo { display:flex;flex-direction:column;gap:8px;max-width:100% }.spf-photo img { width:120px;height:100px;object-fit:contain }.spf-photo input { max-width:100% }.spf-hint,.spf-photo small { color:var(--el-text-color-secondary);line-height:1.5 }@media(max-width:480px){.spf-grid{grid-template-columns:1fr}}
</style>
