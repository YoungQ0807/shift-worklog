<script setup>
import { computed, reactive, ref, watch, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCheckbox, ElAlert, ElDialog, ElForm, ElFormItem, ElInput, ElInputNumber, ElMessage, ElOption, ElSelect } from 'element-plus'
import api from '../api'
import ChangesDialog from './ChangesDialog.vue'
import FixHint from './FixHint.vue'
import { localText } from '../i18n'
import { offerUndo, photoSaved, raiseUndo } from '../undo'
import { confirmLeave } from '../unsaved'
import { isBlank, norm, partMatches } from '../spareMatch'
import { noteWithMetadata, requireStockOnline, spareEquipmentLabel, spareName, visibleSpareNote } from '../spareUi'
const visible = defineModel({ type: Boolean })
// fixes：从异常提醒打开时要改的几栏 [{ field, reason, value?, need?, options? }]，标红并滚动过去；preset：新增备件时预填的名称、型号、厂家
const props = defineProps({ part: { type: Object, default: null }, fixes: { type: Array, default: () => [] }, preset: { type: Object, default: null } })
// conflict：期间被别人改过、没有保存，列表要刷新，重新打开才是最新内容
const emit = defineEmits(['saved', 'done', 'conflict'])
const { t, locale } = useI18n()
const form = reactive({})
const editor = ref()
const equipment = ref([]), saving = ref(false), photo = ref(null), fileInput = ref(), savedPart = ref(null)
const changesDialog = ref(), conflict = ref(false)
let initial // 打开时的界面语言，和名称、备注当时显示的文字（没有这种语言时显示的是别的语言）
let blank = '' // 新增时：打开时的内容，用来判断有没有填过
let opened = 0
const fixOf = field => props.fixes.find(f => f.field === field) || null
// 这一栏现在填的内容已经对上（规则同后端）：红框和提示消失，改回错的又出现。只管显示，不影响保存和保存后的复查
function fixDone(field) {
  const fix = fixOf(field)
  if (!fix) return false
  if (field === 'equipment') return linksLoaded.value && !invalidLinks.value.length
  if (fix.need === 'filled') return !isBlank(form[field])
  if (fix.need === 'match') return !!text(form.no_part_note) || fix.options.some(part => partMatches(part, form))
  if (fix.value === undefined) return false
  return norm(form[field]) === norm(fix.value)
}
const fixClass = field => ({ 'is-error': !!fixOf(field) && !fixDone(field) })
async function scrollToField(field) {
  await nextTick()
  editor.value?.$el.querySelector(`[data-field="${field}"]`)?.scrollIntoView({ block: 'center' })
}
// 适用设备里已经停用、别的车间、全厂共用或不存在的：后端不接受，要人工点「去掉」，不悄悄删
const links = ref([]), linksLoaded = ref(false), dropped = ref(false)
const invalidLinks = computed(() => links.value.filter(e => !e.usable && (e.states.includes('missing') ? !dropped.value : form.equipment_ids?.includes(e.id))))
const linkText = e => (e.code ? spareEquipmentLabel(e) : t('spare.alert.explain.unknownEquipment')) + '（' + e.states.map(s => t('spare.alert.explain.states.' + s)).join('、') + '）'
const equipmentOptions = computed(() => [...equipment.value, ...links.value.filter(e => e.code && !equipment.value.some(x => x.id === e.id))])
function dropInvalid() {
  const ids = new Set(invalidLinks.value.map(e => e.id))
  form.equipment_ids = form.equipment_ids.filter(id => !ids.has(id))
  dropped.value = true
}
watch(visible, async open => {
  if (!open) { raiseUndo(); return }
  const session_ = ++opened
  const p = props.part
  Object.assign(form, { code: p?.code || '', name: localText(p?.name || {}, p?.source_lang).text, model: p?.model || '', technical_parameters: p?.technical_parameters || '', manufacturer: p?.manufacturer || '', order_number: p?.order_number || '', unit: p?.unit || 'piece', minimum_qty: Number(p?.minimum_qty || 0), equipment_ids: [...(p?.equipment_ids || [])], note: visibleSpareNote(p?.note || {}, p?.source_lang), is_active: p?.is_active ?? true, deletePhoto: false, no_part_note: p?.no_part_note || '' })
  if (!p && props.preset) { form.name = localText(props.preset.name || {}).text; form.model = props.preset.model || ''; form.manufacturer = props.preset.manufacturer || '' }
  links.value = []
  linksLoaded.value = false
  dropped.value = false
  initial = { lang: locale.value, name: form.name, note: form.note }
  photo.value = null
  if (fileInput.value) fileInput.value.value = ''
  savedPart.value = null
  conflict.value = false
  blank = JSON.stringify(form)
  await nextTick()
  editor.value?.$el.scrollTo(0, 0)
  if (props.fixes.length) scrollToField(props.fixes[0].field)
  const [machines, linked] = await Promise.all([api.get('/equipment'), p ? api.get(`/spares/${p.id}/equipment-links`) : null])
  if (session_ !== opened) return
  equipment.value = machines.data
  links.value = linked?.data || []
  linksLoaded.value = true
  if (props.fixes.length) scrollToField(props.fixes[0].field)
})
const valid = computed(() => form.name?.trim() && form.model?.trim() && Number.isFinite(form.minimum_qty) && form.minimum_qty >= 0)
const text = v => (v ?? '').trim()
// 和打开时比，改了哪几栏（结构同后端 change_undo.describe）
function changes(p) {
  const out = []
  const add = (field, old, now) => { if (old !== now) out.push({ field, old, new: now }) }
  add('code', p.code, form.code.trim() || p.code)
  if (form.name.trim() !== initial.name.trim()) out.push({ field: 'name', lang: initial.lang, old: initial.name, new: form.name.trim() })
  add('model', text(p.model), form.model.trim())
  add('manufacturer', text(p.manufacturer), text(form.manufacturer))
  add('order_number', text(p.order_number), text(form.order_number))
  add('technical_parameters', text(p.technical_parameters), text(form.technical_parameters))
  add('unit', p.unit, form.unit)
  add('minimum_qty', Number(p.minimum_qty || 0), form.minimum_qty)
  const before = p.equipment_ids || [], now = form.equipment_ids
  const machine = id => equipmentOptions.value.find(e => e.id === id) || null
  const removed = before.filter(id => !now.includes(id)).map(machine), added = now.filter(id => !before.includes(id)).map(machine)
  if (dropped.value) removed.push(...links.value.filter(e => !e.code && !before.includes(e.id)).map(() => null))
  if (removed.length || added.length || dropped.value) out.push({ field: 'equipment', removed, added })
  if (form.note !== initial.note) out.push({ field: 'note', old: initial.note, new: form.note })
  add('is_active', p.is_active, form.is_active)
  add('no_part_note', text(p.no_part_note), text(form.no_part_note))
  return out
}
const photoChanged = p => !!photo.value || (form.deletePhoto && !!p?.photo_url && !p.photo_from_part)
function dirty() {
  const p = savedPart.value || props.part
  return photoChanged(p) || (p ? changes(p).length > 0 : JSON.stringify(form) !== blank)
}
async function close() {
  if (saving.value) return
  if (dirty() && !await confirmLeave(t)) return
  visible.value = false
}
/** 只提交改了的栏目，带上打开时的原值；期间被别人改过后端返回 409 */
function patchBody(p, list) {
  const body = {}, expected = {}
  const set = (field, now, old) => { body[field] = now; expected[field] = old ?? null }
  for (const { field, new: now } of list) {
    if (field === 'equipment') {
      set('equipment_ids', form.equipment_ids, p.equipment_ids || [])
      if (dropped.value) body.drop_missing_equipment = true
    } else if (field === 'note') {
      set('note', { ...p.note, [initial.lang]: noteWithMetadata(form.note || null, p.note?.[initial.lang]) }, p.note || {})
    } else if (field === 'name') set('name', { ...p.name, [initial.lang]: now }, p.name)
    else set(field, now, p[field])
  }
  if (body.name || body.note) body.lang = initial.lang
  return { ...body, expected }
}
// 从设备部件带来的名称没改过：三种语言一起存
const presetName = () => (form.name === initial.name && props.preset?.name) || {}
const createBody = () => ({
  name: { ...presetName(), [initial.lang]: form.name.trim() }, lang: initial.lang, code: form.code.trim() || null, model: form.model.trim(), manufacturer: text(form.manufacturer),
  technical_parameters: text(form.technical_parameters), order_number: text(form.order_number), unit: form.unit,
  minimum_qty: form.minimum_qty, equipment_ids: form.equipment_ids, is_active: form.is_active, note: { [initial.lang]: form.note || null },
})
let asking = false
async function save() {
  if (!valid.value || saving.value || asking || !requireStockOnline(t)) return
  if (invalidLinks.value.some(e => e.code)) {
    ElMessage.warning({ message: t('spare.alert.explain.dropFirst'), duration: 6000 })
    scrollToField('equipment')
    return
  }
  const p = savedPart.value || props.part
  const list = p ? changes(p) : [], withPhoto = photoChanged(p)
  if (props.part) {
    if (!list.length && !withPhoto) {
      visible.value = false
      ElMessage.info(t('guard.none'))
      emit('done', p)
      return
    }
    asking = true
    try {
      if (!await changesDialog.value.ask({ kind: 'spare', changes: withPhoto ? [...list, { field: 'photo' }] : list,
        title: t('guard.title'), intro: t('guard.intro'), back: t('guard.back'), ok: t('guard.save') })) return
    } finally { asking = false }
    if (!visible.value) return
  }
  saving.value = true
  conflict.value = false
  try {
    let result = p
    if (!p || list.length) {
      const response = p ? await api.patch(`/spares/${p.id}`, patchBody(p, list)) : await api.post('/spares', createBody())
      result = response.data
      savedPart.value = result
      // 照片没传成功时可以再点保存：从这次保存好的内容重新比较
      initial = { ...initial, name: form.name, note: form.note }
      dropped.value = false
      links.value = links.value.filter(e => e.code)
      if (p) offerUndo('spare', result.id, response, `${result.code} · ${spareName(result)}`)
      emit('saved', result)
    }
    const id = result.id
    if (withPhoto) {
      if (photo.value) { const data = new FormData(); data.append('file', photo.value); await api.post(`/spares/${id}/photo`, data) }
      else await api.delete(`/spares/${id}/photo`)
      photoSaved(list.length > 0)
    }
    visible.value = false
    ElMessage.success(t('common.saved')); emit('saved', result); emit('done', result)
  } catch (err) {
    if (err.response?.status === 409 && err.response.data?.detail === 'record changed by others') {
      conflict.value = true
      emit('conflict')
      await nextTick()
      editor.value?.$el.scrollTo(0, 0)
    } else if (!err.response && !err.isAxiosError) throw err
  } finally { saving.value = false }
}
</script>
<template>
  <el-dialog v-model="visible" data-enter="ctrl" :title="part ? t('common.edit') + ' · ' + part.code : t('spare.add')" width="min(600px, 96vw)" top="5vh" append-to-body :close-on-click-modal="false" :before-close="close">
    <el-form ref="editor" label-position="top" @submit.prevent="save" class="spare-form">
      <el-alert v-if="conflict" type="error" show-icon :closable="false" class="spf-conflict" :title="t('guard.conflictTitle')" :description="t('guard.conflict')" />
      <el-form-item :label="t('spare.code')"><el-input v-model="form.code" :placeholder="t('spare.autoCode')" maxlength="60" /></el-form-item>
      <el-form-item data-field="name" :class="fixClass('name')" :label="t('spare.name')" required><el-input v-model="form.name" maxlength="200" /><FixHint :fix="fixOf('name')" :ok="fixDone('name')" /></el-form-item>
      <el-form-item data-field="model" :class="fixClass('model')" :label="t('spare.model')" required><el-input v-model="form.model" maxlength="200" /><FixHint :fix="fixOf('model')" :ok="fixDone('model')" @apply="v => { form.model = v }" /></el-form-item>
      <el-form-item data-field="manufacturer" :class="fixClass('manufacturer')" :label="t('spare.manufacturer')"><el-input v-model="form.manufacturer" maxlength="200" /><FixHint :fix="fixOf('manufacturer')" :ok="fixDone('manufacturer')" @apply="v => { form.manufacturer = v }" /></el-form-item>
      <el-form-item data-field="order_number" :class="fixClass('order_number')" :label="t('spare.orderNumber')"><el-input v-model="form.order_number" maxlength="200" /><FixHint :fix="fixOf('order_number')" :ok="fixDone('order_number')" @apply="v => { form.order_number = v }" /></el-form-item>
      <el-form-item :label="t('spare.technicalParameters')"><el-input v-model="form.technical_parameters" type="textarea" :rows="3" maxlength="10000" /></el-form-item>
      <div class="spf-grid">
        <el-form-item :label="t('spare.unit')"><el-select v-model="form.unit"><el-option v-for="u in ['piece','set','device','m','kg','l']" :key="u" :value="u" :label="t('spare.units.' + u)" /></el-select></el-form-item>
        <el-form-item :label="t('spare.minimum')"><el-input-number v-model="form.minimum_qty" :min="0" :precision="3" /></el-form-item>
      </div>
      <el-form-item data-field="equipment" :class="{ 'is-error': fixClass('equipment')['is-error'] || invalidLinks.length }" :label="t('spare.equipment')">
        <el-select v-model="form.equipment_ids" multiple filterable style="width:100%"><el-option v-for="e in equipmentOptions" :key="e.id" :value="e.id" :label="spareEquipmentLabel(e)" /></el-select>
        <FixHint :fix="fixOf('equipment')" :ok="fixDone('equipment')" />
        <div v-if="invalidLinks.length" class="spf-invalid">
          <p>{{ t('spare.alert.explain.invalidTitle') }}</p>
          <ul><li v-for="e in invalidLinks" :key="e.id">{{ linkText(e) }}</li></ul>
          <el-button size="small" type="danger" plain @click="dropInvalid">{{ t('spare.alert.explain.dropInvalid') }}</el-button>
        </div>
        <small v-else-if="dropped" class="spf-hint">{{ t('spare.alert.explain.droppedHint') }}</small>
      </el-form-item>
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
    <template #footer><el-button @click="close">{{ t('common.cancel') }}</el-button><el-button type="primary" :loading="saving" :disabled="!valid" @click="save">{{ t('common.save') }}</el-button></template>
  </el-dialog>
  <ChangesDialog ref="changesDialog" />
</template>
<style scoped>
.spf-conflict { margin-bottom: 14px }
.spf-invalid { width: 100%; margin-top: 6px; padding: 8px 10px; border: 1px solid var(--el-color-danger-light-5); border-radius: 4px; line-height: 1.6; font-size: 13px }
.spf-invalid p { margin: 0 }
.spf-invalid ul { margin: 4px 0 8px; padding-left: 18px; overflow-wrap: anywhere }
.spare-form { max-height: calc(90dvh - 150px); overflow-y: auto; padding: 0 10px 0 2px; scrollbar-gutter: stable }
.spf-grid { display:grid;grid-template-columns:1fr 1fr;gap:12px }.spf-grid .el-input-number { max-width:100% }.spf-photo { display:flex;flex-direction:column;gap:8px;max-width:100% }.spf-photo img { width:120px;height:100px;object-fit:contain }.spf-photo input { max-width:100% }.spf-hint,.spf-photo small { color:var(--el-text-color-secondary);line-height:1.5 }@media(max-width:480px){.spf-grid{grid-template-columns:1fr}}
</style>
