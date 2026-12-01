<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElDialog, ElDrawer, ElForm, ElFormItem,
  ElMessageBox, ElOption, ElSelect, ElTable, ElTableColumn,
  ElTag,
} from 'element-plus'
import api from '../api'
import { localText } from '../i18n'
import RowActions from './RowActions.vue'
import TriNames from './TriNames.vue'
import { useActionsWidth } from '../rowActions'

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
onUnmounted(() => { generation++; clearTimeout(timer) })

function edit(row) {
  editing.value = row
  name.value = { ...row?.name }
  editor.value = true
}

async function write(method, suffix = '', data) {
  if (busy.value) return false
  const current = ++generation
  const url = base.value
  clearTimeout(timer)
  busy.value = true
  try {
    const response = await api.request({ method, url: url + suffix, data })
    if (method === 'delete') {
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
  const row = editing.value
  if (await write(row ? 'patch' : 'post', row ? `/${row.id}` : '', { name: name.value })) editor.value = false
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
    await ElMessageBox.confirm(t('parts.confirmDelete', { name: localText(row.name).text }), { type: 'warning' })
  } catch { return }
  return write('delete', `/${row.id}`)
}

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
        <el-table-column :label="t('eq.name')" min-width="135">
          <template #default="{ row }">
            {{ localText(row.name).text }}
            <el-tag v-if="!row.is_active" size="small" type="info">{{ t('eq.inactive') }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column :label="t('common.actions')" :width="actionsWidth" fixed="right">
          <template #default="{ row, $index }"><RowActions :items="actions(row, $index)" :max="1" :keep="1" /></template>
        </el-table-column>
      </el-table>
    </div>
  </el-drawer>

  <el-dialog v-model="editor" :title="t(editing ? 'parts.rename' : 'parts.add')" width="min(460px, 94vw)" append-to-body>
    <el-form label-position="top" @submit.prevent="save">
      <el-form-item :label="t('eq.name')" required>
        <TriNames v-model="name" prefix="" :maxlength="200" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="editor = false">{{ t('common.cancel') }}</el-button>
      <el-button type="primary" :loading="busy" :disabled="!langs.some((l) => name[l]?.trim())" @click="save">{{ t('common.save') }}</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="copier" :title="t('parts.copy')" width="min(460px, 94vw)" append-to-body>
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
.toolbar { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
.toolbar :deep(.el-button) { margin-left: 0; white-space: normal; min-height: 32px; height: auto; }
</style>
