<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElAutocomplete, ElInputNumber, ElButton, ElCheckbox, ElDialog, ElDrawer, ElForm, ElFormItem, ElImage, ElInput, ElOption, ElSelect, ElTable, ElTableColumn,
  ElTag,
} from 'element-plus'
import api from '../api'
import { useAuth } from '../stores/auth'
import { localText } from '../i18n'
import RowActions from './RowActions.vue'
import TriNames from './TriNames.vue'
import { useActionsWidth } from '../rowActions'
import { isNarrow } from '../format'
import { confirmBox } from '../confirm'

const props = defineProps({ equipment: { type: Object, default: null } })
const open = defineModel({ type: Boolean })
const { t } = useI18n()
const rows = ref([])
const equipmentList = ref([])
const busy = ref(false)
const editor = ref(false)
const copier = ref(false)
const editing = ref(null)
const sourceId = ref(null)
const name = ref({})
const auth = useAuth()
const quantity = ref(1)
const model = ref('')
let searchId = 0

async function findModels(query, done) {
  const request = ++searchId
  const dept = auth.dept
  if (!auth.can('spare.view') || !editor.value) return done([])
  try {
    const { data } = await api.get('/spares', { params: { q: query.trim(), page_size: 50 } })
    if (request !== searchId) return
    if (!editor.value || dept !== auth.dept || !auth.can('spare.view') || model.value !== query) return done([])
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
  } catch { /* API interceptor displays the error */ }
  finally { if (current === generation) busy.value = false }
})
onUnmounted(() => { generation++; clearTimeout(timer); window.removeEventListener('resize', onResize); pickPhoto(null) })

function edit(row) {
  editing.value = row
  name.value = { ...row?.name }
  searchId++
  quantity.value = row?.quantity ?? 1
  model.value = row?.model || ''
  maker.value = row?.manufacturer || ''
  noSpare.value = !!row?.no_spare
  pickPhoto(null)
  dropPhoto.value = false
  if (fileInput.value) fileInput.value.value = ''
  editor.value = true
}

function pickPhoto(file) {
  if (preview.value) URL.revokeObjectURL(preview.value)
  photo.value = file
  preview.value = file ? URL.createObjectURL(file) : ''
  if (file) dropPhoto.value = false
}

async function write(method, suffix = '', data) {
  if (busy.value) return false
  const current = ++generation
  const url = base.value
  clearTimeout(timer)
  busy.value = true
  try {
    const response = await api.request({ method, url: url + suffix, data })
    if (method === 'delete' && !suffix.endsWith('/photo')) {
      const id = Number(suffix.slice(1))
      setRows(rows.value.filter((row) => row.id !== id), current)
    } else {
      setRows(response.data, current)
    }
    return current === generation
  } catch {
    if (open.value && current === generation) {
      try { setRows((await api.get(url, { silent: true })).data, current) } catch { /* retain rows */ }
    }
    return false
  } finally {
    if (current === generation) busy.value = false
  }
}

async function save() {
  if (!Number.isInteger(quantity.value) || quantity.value < 1) return
  const row = editing.value
  const before = new Set(rows.value.map((r) => r.id))
  if (!await write(row ? 'patch' : 'post', row ? `/${row.id}` : '', { name: name.value, quantity: quantity.value, model: model.value.trim(), manufacturer: maker.value.trim(), no_spare: noSpare.value })) return
  // 新加的部件：保存后才有编号，再传图片
  const id = row?.id ?? rows.value.find((r) => !before.has(r.id))?.id
  if (id && photo.value) {
    const data = new FormData()
    data.append('file', photo.value)
    if (!await write('post', `/${id}/photo`, data)) return
  } else if (id && dropPhoto.value && ownPhoto(row)) {
    if (!await write('delete', `/${id}/photo`)) return
  }
  editor.value = false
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
  <el-drawer v-model="open" :title="equipment ? `${t('parts.title')} · ${label(equipment)}` : t('parts.title')"
             size="min(660px, 100%)" append-to-body>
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

  <el-dialog v-model="editor" data-enter="save" :title="t(editing ? 'parts.rename' : 'parts.add')" width="min(460px, 94vw)" append-to-body>
    <el-form label-position="top" @submit.prevent="save">
      <el-form-item :label="t('eq.name')" required>
        <TriNames v-model="name" prefix="" :maxlength="200" />
      </el-form-item>
      <el-form-item :label="t('parts.model')">
        <el-autocomplete v-if="auth.can('spare.view')" :key="auth.dept" v-model="model"
          :fetch-suggestions="findModels" :debounce="300" :placeholder="t('parts.searchModel')"
          maxlength="200" clearable style="width: 100%" @select="chooseModel">
          <template #default="{ item }">
            <div>{{ item.model }} · {{ item.manufacturer || '—' }}</div>
            <div class="ep-sub">{{ spareText(item) }}</div>
          </template>
        </el-autocomplete>
        <el-input v-else v-model="model" maxlength="200" :placeholder="t('parts.modelPh')" />
      </el-form-item>
      <el-form-item :label="t('parts.quantity')">
        <el-input-number v-model="quantity" :min="1" :max="2147483647" :precision="0" />
      </el-form-item>
      <el-form-item :label="t('parts.maker')">
        <el-input v-model="maker" maxlength="200" />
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
      <el-button @click="editor = false">{{ t('common.cancel') }}</el-button>
      <el-button type="primary" :loading="busy" :disabled="!quantity || !langs.some((l) => name[l]?.trim())" @click="save">{{ t('common.save') }}</el-button>
    </template>
  </el-dialog>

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
