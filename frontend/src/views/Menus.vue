<script setup>
// 菜单设置（权限 menu.manage，车间管理员默认有）：当前车间的顶部菜单改名、隐藏 / 显示
import { computed, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElDialog, ElMessage, ElTable, ElTableColumn, ElTag } from 'element-plus'
import api, { SLOW } from '../api'
import RowActions from '../components/RowActions.vue'
import TriNames from '../components/TriNames.vue'
import { MENU_NAMES, defaultMenuName, menuHidden, menuName, menus, setMenus } from '../branding'
import { LANGS, localName } from '../i18n'
import { useActionsWidth, useNarrow } from '../rowActions'
import { useAuth } from '../stores/auth'

const { t } = useI18n()
const auth = useAuth()
const narrow = useNarrow()
const KEEP = ['home', 'admin'] // 只能改名，和后端 MENU_KEEP 一致
const PARENT = { topology: 'topo_menu', camera_topology: 'topo_menu', attendance: 'people', schedule: 'people' } // 「拓扑图」下拉里的、「人员与排班」的标签

const rows = computed(() => Object.keys(MENU_NAMES).map((key) => ({
  key, child: key in PARENT, name: menuName(key), def: defaultMenuName(key), hidden: menuHidden(key),
  parentHidden: key in PARENT && menuHidden(PARENT[key]),
})))

async function put(key, change) {
  const { data } = await api.put(`/branding/menu/${key}`, { ...menus[key], ...change }, SLOW)
  setMenus(data, auth.dept)
  ElMessage.success(t('common.saved'))
}
const actions = (row) => [
  { label: t('common.edit'), type: 'primary', onClick: () => openEdit(row.key) },
  ...(KEEP.includes(row.key) ? [] : row.hidden
    ? [{ label: t('mm.restore'), type: 'success', onClick: () => put(row.key, { hidden: false }) }]
    : [{ label: t('mm.hide'), type: 'warning', onClick: () => put(row.key, { hidden: true }) }]),
]

const actionsWidth = useActionsWidth(() => [t('common.edit'), [t('mm.hide'), t('mm.restore')].sort((a, b) => b.length - a.length)[0]])

const open = ref(false)
const busy = ref(false)
const editing = ref('home')
const form = reactive({ zh: '', sr: '', en: '' })
const defaults = computed(() => Object.fromEntries(LANGS.map((l) => [l.code, defaultMenuName(editing.value, l.code)])))
function openEdit(key) {
  editing.value = key
  for (const l in form) form[l] = menus[key][l]
  open.value = true
}
async function save() {
  busy.value = true
  try {
    await put(editing.value, { ...form })
    open.value = false
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="page">
    <h1 class="page-title">{{ t('mm.title') }}</h1>
    <p class="menus-hint">
      <template v-if="auth.multiDept">{{ t('mm.forDept', { n: localName(auth.currentDept) }) }}<br></template>
      {{ t('mm.hint') }} {{ t('mm.keep') }}
    </p>
    <el-table :data="rows" row-key="key" border class="menus-table">
      <el-table-column :label="t('mm.name')" min-width="130">
        <template #default="{ row }">
          <span :class="{ child: row.child, off: row.hidden || row.parentHidden }">{{ row.name }}</span>
          <div v-if="narrow && (row.hidden || row.parentHidden)" class="note">{{ t(row.hidden ? 'mm.removed' : 'mm.inRemoved') }}</div>
        </template>
      </el-table-column>
      <el-table-column v-if="!narrow" :label="t('mm.def')" prop="def" min-width="150" />
      <el-table-column v-if="!narrow" :label="t('mm.state')" width="230">
        <template #default="{ row }">
          <el-tag v-if="row.hidden" type="info" size="small">{{ t('mm.removed') }}</el-tag>
          <el-tag v-else-if="row.parentHidden" type="info" size="small">{{ t('mm.inRemoved') }}</el-tag>
          <el-tag v-else type="success" size="small">{{ t('mm.shown') }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column :label="t('common.actions')" :width="actionsWidth">
        <template #default="{ row }"><RowActions :items="actions(row)" /></template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="open" data-enter="save" :title="`${t('mm.edit')} · ${defaultMenuName(editing)}`" width="min(460px, 94vw)" append-to-body>
      <TriNames v-model="form" prefix="" :maxlength="40" :placeholders="defaults" />
      <p class="menus-hint">{{ t('mm.editHint') }}</p>
      <template #footer>
        <el-button @click="open = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="busy" @click="save">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.menus-hint { color: var(--el-text-color-secondary); font-size: 13px; line-height: 1.6; margin: 0 0 12px; max-width: 820px; }
.menus-table { max-width: 820px; }
.child { display: inline-block; padding-left: 20px; }
.off { color: var(--el-text-color-placeholder); }
.note { color: var(--el-text-color-secondary); font-size: 12px; line-height: 1.4; }
</style>
