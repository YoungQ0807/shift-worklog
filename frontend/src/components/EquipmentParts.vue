<script setup>
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElAlert, ElAutocomplete, ElInputNumber, ElButton, ElCheckbox, ElDialog, ElDrawer, ElForm, ElFormItem, ElImage, ElInput,
  ElMessage, ElOption, ElSelect, ElTable, ElTableColumn,
  ElTag,
} from 'element-plus'
import api from '../api'
import { useAuth } from '../stores/auth'
import { localText } from '../i18n'
import { spareName } from '../spareUi'
import { triChanges } from '../spareChanges'
import { offerUndo, photoSaved, raiseUndo, undo } from '../undo'
import { confirmLeave } from '../unsaved'
import { isBlank, makerMatches, norm, partMatches } from '../spareMatch'
import ChangesDialog from './ChangesDialog.vue'
import FixHint from './FixHint.vue'
import RowActions from './RowActions.vue'
import TriNames from './TriNames.vue'
import { useActionsWidth } from '../rowActions'
import { isNarrow } from '../format'
import { confirmBox } from '../confirm'

// focus：从异常提醒直接改一个部件 { partId, fixes: [{ field, reason, value?, need?, options? }] }，只开修改窗口，不显示部件列表
const props = defineProps({ equipment: { type: Object, default: null }, focus: { type: Object, default: null } })
const open = defineModel({ type: Boolean })
const emit = defineEmits(['saved'])
const fixOf = field => (editing.value && props.focus?.fixes?.find(f => f.field === field)) || null
// 这一栏现在填的内容已经对上（规则同后端）：红框和提示消失，改回错的又出现。只管显示，不影响保存和保存后的复查
function fixDone(field) {
  const fix = fixOf(field)
  if (!fix) return false
  if (fix.need && noSpare.value) return true
  if (fix.need === 'filled') return !isBlank(model.value)
  if (fix.need === 'match') return [...fix.options, ...foundSpares.value].some(s => partMatches({ model: model.value, manufacturer: maker.value }, s))
  if (fix.value === undefined) return false
  return field === 'manufacturer' ? makerMatches(maker.value, fix.value) : norm(model.value) === norm(fix.value)
}
const fixClass = field => ({ 'is-error': !!fixOf(field) && !fixDone(field) })
async function openFocused(current) {
  const row = rows.value.find(r => r.id === props.focus.partId)
  if (!row) {
    if (current === generation) { open.value = false; ElMessage.warning(t('spare.alert.explain.objectGone')) }
    return
  }
  edit(row)
  await nextTick()
  const first = props.focus.fixes?.[0]
  if (first) form.value?.$el.querySelector(`[data-field="${first.field}"]`)?.scrollIntoView({ block: 'center' })
}
const { t } = useI18n()
const rows = ref([])
const equipmentList = ref([])
const busy = ref(false)
const editor = ref(false)
const form = ref()
watch(editor, shown => { if (!shown) raiseUndo(); if (!shown && props.focus) open.value = false })
const changesDialog = ref(), conflict = ref(false)
let blank = '' // 新增时：打开时的内容，用来判断有没有填过
const copier = ref(false)
const editing = ref(null)
const sourceId = ref(null)
const name = ref({})
const auth = useAuth()
const quantity = ref(1)
const model = ref('')
let searchId = 0
const foundSpares = ref([]) // 填型号时查到过的在用备件，用来判断型号有没有对上

async function findModels(query, done) {
  const request = ++searchId
  const dept = auth.dept
  if (!auth.can('spare.view') || !editor.value) return done([])
  try {
    const { data } = await api.get('/spares', { params: { q: query.trim(), page_size: 50 } })
    if (request !== searchId) return
    if (!editor.value || dept !== auth.dept || !auth.can('spare.view') || model.value !== query) return done([])
    foundSpares.value.push(...data.items)
    done(data.items.filter(s => s.model?.trim()).map(s => ({ ...s, value: s.model, dept })))
  } catch {
    if (request === searchId) done([])
  }
}

function chooseModel(item) {
  if (item.dept !== auth.dept || !auth.can('spare.view')) return
  model.value = item.model
  maker.value = item.manufacturer || ''
  noSpare.value = false
}
const maker = ref('')
const noSpare = ref(false)
const photo = ref(null) // 新选的图片文件
const preview = ref('') // 新选图片的本地预览
const dropPhoto = ref(false)
const fileInput = ref()
const narrow = ref(isNarrow()) // 手机：型号和图片放进名称那一格，不被固定的「操作」列挡住
const onResize = () => { narrow.value = isNarrow() }
window.addEventListener('resize', onResize)
const langs = ['zh', 'sr', 'en']
const base = computed(() => `/equipment/${props.equipment?.id}/parts`)
const label = (e) => `${e.code} · ${localText(e.name, e.source_lang).text}`
const actionsWidth = useActionsWidth(() => [t('parts.rename'), t('parts.deactivate'), t('parts.reactivate'),
  t('parts.up'), t('parts.down'), t('common.delete')], 1, true, () => 1)
let timer
let generation = 0

function setRows(data, current) {
  if (!open.value || current !== generation) return
  rows.value = data
  clearTimeout(timer)
  if (data.some((row) => row.is_active && langs.some((lang) => !row.name[lang]))) {
    timer = setTimeout(refreshNames, 4000)
  }
}

async function refreshNames() {
  if (busy.value || editor.value || copier.value) {
    timer = setTimeout(refreshNames, 4000)
    return
  }
  const current = generation
  try {
    setRows((await api.get(base.value, { silent: true })).data, current)
  } catch {
    if (open.value && current === generation) timer = setTimeout(refreshNames, 4000)
  }
}

watch(() => [open.value, props.equipment?.id], async ([active, id]) => {
  const current = ++generation
  clearTimeout(timer)
  if (!active || !id) return
  rows.value = []
  busy.value = true
  try {
    setRows((await api.get(base.value)).data, current)
  } catch { if (props.focus && current === generation) open.value = false /* API interceptor displays the error */ }
  finally { if (current === generation) busy.value = false }
  if (props.focus && open.value && current === generation) openFocused(current)
})
watch(() => undo.done, async () => {
  if (!open.value || !props.equipment || busy.value) return
  const current = ++generation
  try { setRows((await api.get(base.value)).data, current) } catch { /* API interceptor displays the error */ }
})
onUnmounted(() => { generation++; clearTimeout(timer); window.removeEventListener('resize', onResize); pickPhoto(null) })

function edit(row) {
  editing.value = row
  foundSpares.value = []
  name.value = { ...row?.name }
  searchId++
  quantity.value = row?.quantity ?? 1
  model.value = row?.model || ''
  maker.value = row?.manufacturer || ''
  noSpare.value = !!row?.no_spare
  pickPhoto(null)
  dropPhoto.value = false
  if (fileInput.value) fileInput.value.value = ''
  conflict.value = false
  blank = typed()
  editor.value = true
}

const typed = () => JSON.stringify([name.value, quantity.value, model.value, maker.value, noSpare.value])
const body = () => ({ name: name.value, quantity: quantity.value, model: model.value.trim(), manufacturer: maker.value.trim(), no_spare: noSpare.value })
const photoChanged = row => !!photo.value || (dropPhoto.value && ownPhoto(row))
// 和打开时比，改了哪几栏（结构同后端 change_undo.describe）
function changes(row) {
  const now = body(), out = triChanges('name', row.name, Object.fromEntries(langs.map(l => [l, (name.value[l] || '').trim()])))
  for (const field of ['model', 'manufacturer', 'quantity', 'no_spare']) {
    const old = typeof now[field] === 'string' ? (row[field] || '') : row[field]
    if (old !== now[field]) out.push({ field, old, new: now[field] })
  }
  return out
}
async function closeEditor() {
  if (busy.value) return
  const row = editing.value
  if ((photoChanged(row) || (row ? changes(row).length > 0 : typed() !== blank)) && !await confirmLeave(t)) return
  editor.value = false
}

function pickPhoto(file) {
  if (preview.value) URL.revokeObjectURL(preview.value)
  photo.value = file
  preview.value = file ? URL.createObjectURL(file) : ''
  if (file) dropPhoto.value = false
}

let written = null, failed = null // 最近一次写入的响应 / 错误
async function write(method, suffix = '', data) {
  written = failed = null
  if (busy.value) return false
  const current = ++generation
  const url = base.value
  clearTimeout(timer)
  busy.value = true
  try {
    const response = await api.request({ method, url: url + suffix, data })
    written = response
    if (method === 'delete' && !suffix.endsWith('/photo')) {
      const id = Number(suffix.slice(1))
      setRows(rows.value.filter((row) => row.id !== id), current)
    } else {
      setRows(response.data, current)
    }
    return current === generation
  } catch (err) {
    failed = err
    if (open.value && current === generation) {
      try { setRows((await api.get(url, { silent: true })).data, current) } catch { /* retain rows */ }
    }
    return false
  } finally {
    if (current === generation) busy.value = false
  }
}

let asking = false
async function save() {
  if (!Number.isInteger(quantity.value) || quantity.value < 1 || busy.value || asking) return
  const row = editing.value
  const list = row ? changes(row) : [], withPhoto = photoChanged(row)
  if (row) {
    if (!list.length && !withPhoto) {
      ElMessage.info(t('guard.none'))
      editor.value = false
      emit('saved')
      return
    }
    asking = true
    try {
      if (!await changesDialog.value.ask({ kind: 'part', changes: withPhoto ? [...list, { field: 'photo' }] : list,
        title: t('guard.title'), intro: t('guard.intro'), back: t('guard.back'), ok: t('guard.save') })) return
    } finally { asking = false }
    if (!editor.value) return
  }
  conflict.value = false
  const before = new Set(rows.value.map((r) => r.id))
  if (!row || list.length) {
    // 修改：只提交改了的栏目，带上打开时的原值；期间被别人改过后端返回 409
    const now = body(), fields = [...new Set(list.map(c => c.field))]
    const pick = from => Object.fromEntries(fields.map(f => [f, from[f] ?? null]))
    const ok = await write(row ? 'patch' : 'post', row ? `/${row.id}` : '', row ? { ...pick(now), expected: pick(row) } : now)
    if (row && written) offerUndo('part', row.id, written, `${props.equipment?.code || ''} · ${localText(name.value).text}`)
    if (failed?.response?.status === 409 && failed.response.data?.detail === 'record changed by others') {
      conflict.value = true
      await nextTick()
      form.value?.$el.scrollIntoView({ block: 'start' })
    }
    if (!ok) return
  }
  // 新加的部件：保存后才有编号，再传图片
  const id = row?.id ?? rows.value.find((r) => !before.has(r.id))?.id
  // 图片没传成功时可以再点保存：从这次保存好的内容重新比较，不会再加一个部件
  if (withPhoto) editing.value = rows.value.find((r) => r.id === id) || row
  if (id && photo.value) {
    const data = new FormData()
    data.append('file', photo.value)
    if (!await write('post', `/${id}/photo`, data)) return
  } else if (id && dropPhoto.value && ownPhoto(row)) {
    if (!await write('delete', `/${id}/photo`)) return
  }
  if (row && withPhoto) photoSaved(list.length > 0)
  editor.value = false
  emit('saved')
}

async function openCopy() {
  sourceId.value = null
  equipmentList.value = []
  copier.value = true
  try {
    const { data } = await api.get('/equipment', { params: { include_inactive: true, all_departments: true } })
    equipmentList.value = data.filter((e) => e.id !== props.equipment.id)
  } catch { /* API interceptor displays the error */ }
}

async function copy() {
  if (await write('post', '/copy', { equipment_id: sourceId.value })) copier.value = false
}

function move(row, delta) {
  const ids = rows.value.map((p) => p.id)
  const i = ids.indexOf(row.id)
  const j = i + delta
  if (j < 0 || j >= ids.length) return
  ids.splice(i, 1)
  ids.splice(j, 0, row.id)
  return write('put', '/order', ids)
}

async function remove(row) {
  try {
    await confirmBox(t('parts.confirmDelete', { name: localText(row.name).text }), { type: 'warning' })
  } catch { return }
  return write('delete', `/${row.id}`)
}

// 自己传的图片才能删；没传时显示的是型号、厂家一样的备件的图片
const ownPhoto = (row) => !!row?.photo_url && !row.photo_from_spare
const spareText = (s) => `${s.code} · ${localText(s.name, s.source_lang).text}`

function actions(row, index) {
  return [
    { label: t('parts.rename'), onClick: () => edit(row) },
    ...(!row.is_active || row.used ? [{
      label: t(row.is_active ? 'parts.deactivate' : 'parts.reactivate'),
      onClick: () => write('patch', `/${row.id}`, { is_active: !row.is_active }),
    }] : []),
    ...(index > 0 ? [{ label: t('parts.up'), onClick: () => move(row, -1) }] : []),
    ...(index < rows.value.length - 1 ? [{ label: t('parts.down'), onClick: () => move(row, 1) }] : []),
    ...(!row.used ? [{ label: t('common.delete'), type: 'danger', onClick: () => remove(row) }] : []),
  ]
}
</script>

<template>
  <el-drawer :model-value="open && !focus" @update:model-value="v => { open = v }" :title="equipment ? `${t('parts.title')} · ${label(equipment)}` : t('parts.title')"
             size="min(660px, 100%)" append-to-body @open="raiseUndo">
    <div class="equipment-parts-manager" v-loading="busy">
      <div class="toolbar">
        <el-button type="primary" @click="edit(null)">{{ t('parts.add') }}</el-button>
        <el-button @click="openCopy">{{ t('parts.copy') }}</el-button>
      </div>
      <el-table :data="rows" row-key="id" border size="small">
        <el-table-column :label="t('eq.name')" min-width="120">
          <template #default="{ row }">
            <div class="ep-name">
              <el-image v-press v-if="narrow && row.photo_url" :src="row.photo_url" :preview-src-list="[row.photo_url]" fit="contain"
                        preview-teleported class="ep-thumb" :alt="localText(row.name).text" />
              <div>
                {{ localText(row.name).text }}
                <el-tag v-if="!row.is_active" size="small" type="info">{{ t('eq.inactive') }}</el-tag>
                <div v-if="narrow" class="ep-sub">{{ t('parts.quantity') }} × {{ row.quantity }}</div>
                <div v-if="narrow && row.model" class="ep-model ep-sub">{{ row.model }}<template v-if="row.manufacturer"> · {{ row.manufacturer }}</template></div>
                <div v-if="narrow" class="ep-sub ep-spares">
                  <template v-if="row.spares.length">{{ t('parts.spare') }}：{{ row.spares.map(spareText).join('；') }}</template>
                  <el-tag v-else-if="row.no_spare" size="small" type="info">{{ t('parts.noSpare') }}</el-tag>
                  <el-tag v-else-if="row.is_active" size="small" type="warning">{{ t('parts.spareNone') }}</el-tag>
                </div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column v-if="!narrow" prop="quantity" :label="t('parts.quantity')" width="95" align="center" />
        <el-table-column v-if="!narrow" :label="t('parts.model')" min-width="120">
          <template #default="{ row }">
            <span class="ep-model">{{ row.model || '' }}</span>
            <div v-if="row.manufacturer" class="ep-sub">{{ row.manufacturer }}</div>
          </template>
        </el-table-column>
        <el-table-column v-if="!narrow" :label="t('parts.spare')" min-width="130">
          <template #default="{ row }">
            <div v-for="s in row.spares" :key="s.id" class="ep-sub ep-spare-line">{{ spareText(s) }} · {{ t('parts.stock', { n: Number(s.available_qty) }) }}</div>
            <el-tag v-if="!row.spares.length && row.no_spare" size="small" type="info">{{ t('parts.noSpare') }}</el-tag>
            <el-tag v-else-if="!row.spares.length && row.is_active" size="small" type="warning">{{ t('parts.spareNone') }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column v-if="!narrow" :label="t('parts.photo')" width="76" align="center">
          <template #default="{ row }">
            <el-image v-press v-if="row.photo_url" :src="row.photo_url" :preview-src-list="[row.photo_url]" fit="contain"
                      preview-teleported class="ep-thumb" :alt="localText(row.name).text" />
          </template>
        </el-table-column>
        <el-table-column :label="t('common.actions')" :width="actionsWidth" fixed="right">
          <template #default="{ row, $index }"><RowActions :items="actions(row, $index)" :max="1" :keep="1" /></template>
        </el-table-column>
      </el-table>
    </div>
  </el-drawer>

  <el-dialog v-model="editor" data-enter="save" :title="t(editing ? 'parts.rename' : 'parts.add')" width="min(460px, 94vw)" append-to-body
             :close-on-click-modal="false" :before-close="closeEditor">
    <el-alert v-if="conflict" type="error" show-icon :closable="false" class="ep-conflict" :title="t('guard.conflictTitle')" :description="t('guard.conflict')" />
    <el-form ref="form" label-position="top" @submit.prevent="save">
      <el-form-item :label="t('eq.name')" required>
        <TriNames v-model="name" prefix="" :maxlength="200" />
      </el-form-item>
      <p v-if="focus && editing && equipment" class="ep-hint">{{ label(equipment) }}</p>
      <el-form-item data-field="model" :class="fixClass('model')" :label="t('parts.model')">
        <el-autocomplete v-if="auth.can('spare.view')" :key="auth.dept" v-model="model"
          :fetch-suggestions="findModels" :debounce="300" :placeholder="t('parts.searchModel')"
          maxlength="200" clearable style="width: 100%" @select="chooseModel">
          <template #default="{ item }">
            <div>{{ item.model }} · {{ item.manufacturer || '—' }}</div>
            <div class="ep-sub">{{ spareText(item) }}</div>
          </template>
        </el-autocomplete>
        <el-input v-else v-model="model" maxlength="200" :placeholder="t('parts.modelPh')" />
        <FixHint :fix="fixOf('model')" :ok="fixDone('model')" @apply="v => { model = v }" />
      </el-form-item>
      <el-form-item :label="t('parts.quantity')">
        <el-input-number v-model="quantity" :min="1" :max="2147483647" :precision="0" />
      </el-form-item>
      <el-form-item data-field="manufacturer" :class="fixClass('manufacturer')" :label="t('parts.maker')">
        <el-input v-model="maker" maxlength="200" />
        <FixHint :fix="fixOf('manufacturer')" :ok="fixDone('manufacturer')" @apply="v => { maker = v }" />
        <small class="ep-hint">{{ t('parts.matchHint') }}</small>
        <el-checkbox v-model="noSpare">{{ t('parts.noSpare') }}</el-checkbox>
      </el-form-item>
      <el-form-item :label="t('parts.photo')">
        <div class="ep-photo">
          <div class="ep-photo-box">
            <img v-if="preview" :src="preview" alt="" />
            <img v-else-if="editing?.photo_url && !dropPhoto" :src="editing.photo_url" alt="" />
          </div>
          <small v-if="!preview && editing?.photo_from_spare">{{ t('parts.photoFromSpare') }}</small>
          <input ref="fileInput" type="file" accept="image/*" @change="pickPhoto($event.target.files[0] || null)" />
          <small>{{ t('parts.photoHint') }}</small>
          <el-checkbox v-if="ownPhoto(editing)" v-model="dropPhoto" :disabled="!!photo">{{ t('parts.deletePhoto') }}</el-checkbox>
        </div>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="closeEditor">{{ t('common.cancel') }}</el-button>
      <el-button type="primary" :loading="busy" :disabled="!quantity || !langs.some((l) => name[l]?.trim())" @click="save">{{ t('common.save') }}</el-button>
    </template>
  </el-dialog>

  <ChangesDialog ref="changesDialog" />

  <el-dialog v-model="copier" data-enter="ctrl" :title="t('parts.copy')" width="min(460px, 94vw)" append-to-body>
    <el-select v-model="sourceId" filterable :placeholder="t('eq.pick')" style="width: 100%">
      <el-option v-for="e in equipmentList" :key="e.id" :value="e.id" :label="label(e)" />
    </el-select>
    <template #footer>
      <el-button @click="copier = false">{{ t('common.cancel') }}</el-button>
      <el-button type="primary" :loading="busy" :disabled="!sourceId" @click="copy">{{ t('common.confirm') }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.equipment-parts-manager { min-height: 160px; }
.ep-conflict { margin-bottom: 14px; }
.ep-model { word-break: break-all; }
.ep-name { display: flex; align-items: center; gap: 8px; }
.ep-name .ep-thumb { margin: 0; flex: none; }
.ep-sub { color: var(--el-text-color-secondary); font-size: 12px; line-height: 1.4; }
.ep-thumb { width: 48px; height: 40px; display: block; margin: 0 auto; cursor: zoom-in; }
.ep-photo { display: flex; flex-direction: column; gap: 8px; max-width: 100%; }
.ep-photo-box { width: 120px; height: 100px; border: 1px dashed var(--el-border-color); border-radius: 4px; display: flex; align-items: center; justify-content: center; }
.ep-photo-box img { max-width: 100%; max-height: 100%; object-fit: contain; }
.ep-photo input { max-width: 100%; }
.ep-photo small { color: var(--el-text-color-secondary); line-height: 1.5; }
.ep-hint { display: block; width: 100%; color: var(--el-text-color-secondary); line-height: 1.5; }
.ep-spare-line { word-break: break-all; }
.ep-spares { margin-top: 2px; }
.toolbar { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
.toolbar :deep(.el-button) { margin-left: 0; white-space: normal; min-height: 32px; height: auto; }
</style>
