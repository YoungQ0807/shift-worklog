<script setup>
// 译文表：全系统共用的短文字译文（画面文字、名称、图纸短语）。术语表页的一个标签
import RowActions from './RowActions.vue'
import { useActionsWidth } from '../rowActions'
import { onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElDialog, ElForm, ElFormItem, ElInput, ElMessage,
  ElOption, ElPagination, ElSelect, ElTable, ElTableColumn, ElTag,
} from 'element-plus'
import api from '../api'

const { t } = useI18n()
const actW = useActionsWidth(() => [t('common.edit')])
const SIZE = 50, LANGS = ['zh', 'sr', 'en'], STATES = ['all', 'auto', 'manual', 'pending', 'failed']
const rows = ref([]), total = ref(0), failed = ref(0), pending = ref(0), page = ref(1), q = ref(''), state = ref('all')

let seq = 0
async function load() {
  const my = ++seq
  const { data } = await api.get('/translations', { params: { q: q.value.trim(), state: state.value === 'all' ? '' : state.value, page: page.value, size: SIZE } })
  if (my !== seq) return // 打字快时，后发的请求算数
  rows.value = data.items; total.value = data.total; failed.value = data.failed; pending.value = data.pending
}
onMounted(load)
let timer
const first = () => { if (page.value === 1) load(); else page.value = 1 }
watch(q, () => { clearTimeout(timer); timer = setTimeout(first, 300) })
watch(state, first)
watch(page, load)
onBeforeUnmount(() => clearTimeout(timer))

const stateOf = (r) => (r.manual ? 'manual' : ['pending', 'failed'].includes(r.status) ? r.status : 'auto')
const TAG = { manual: 'success', failed: 'danger', pending: 'warning', auto: 'info' }

const editing = ref(null), dialog = ref(false), form = reactive({})
function openEdit(r) {
  editing.value = r
  for (const l of LANGS) form[l] = r[l]
  dialog.value = true
}
async function save() {
  if (LANGS.some((l) => !form[l].trim())) return
  await api.put(`/translations/${editing.value.id}`, { ...form })
  dialog.value = false
  ElMessage.success(t('common.saved'))
  load()
}
async function retry() {
  const { data } = await api.post('/translations/retry')
  ElMessage.success(t('memo.queued', { n: data.queued }))
  load()
}
</script>

<template>
  <div class="tr-table">
    <p class="tr-hint">{{ t('memo.hint') }}</p>
    <div class="toolbar">
      <el-input v-model="q" :placeholder="t('memo.search')" clearable style="width: 220px" />
      <el-select v-model="state" :aria-label="t('memo.state')" style="width: 170px">
        <el-option v-for="s in STATES" :key="s" :value="s" :label="t('memo.' + s)" />
      </el-select>
      <el-button :disabled="!failed" @click="retry">{{ t('memo.retry') }}{{ failed ? ` (${failed})` : '' }}</el-button>
      <span class="tr-hint">{{ t('memo.sum', { n: total, p: pending }) }}</span>
    </div>
    <el-table v-rove :data="rows" size="small" border>
      <el-table-column prop="text" :label="t('memo.text')" min-width="150" />
      <el-table-column v-for="l in LANGS" :key="l" :label="t('glossary.' + l)" min-width="150">
        <template #default="{ row }">{{ row[l] || '—' }}</template>
      </el-table-column>
      <el-table-column :label="t('memo.state')" width="120">
        <template #default="{ row }"><el-tag size="small" :type="TAG[stateOf(row)]">{{ t('memo.' + stateOf(row)) }}</el-tag></template>
      </el-table-column>
      <el-table-column :label="t('common.actions')" :width="actW" fixed="right">
        <template #default="{ row }"><RowActions :items="[{ label: t('common.edit'), type: 'primary', onClick: () => openEdit(row) }]" /></template>
      </el-table-column>
    </el-table>
    <el-pagination v-model:current-page="page" class="tr-page" :page-size="SIZE" :total="total" layout="prev, pager, next" />

    <el-dialog v-model="dialog" data-enter="save" :title="t('memo.edit')" width="min(520px, 94vw)">
      <p class="tr-hint">{{ t('memo.text') }}: {{ editing?.text }}</p>
      <el-form label-width="auto">
        <el-form-item v-for="l in LANGS" :key="l" :label="t('glossary.' + l)"><el-input v-model="form[l]" maxlength="200" :placeholder="editing?.text" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="LANGS.some((l) => !form[l]?.trim())" @click="save">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.tr-hint { color: var(--el-text-color-secondary); font-size: 13px; margin: 0 0 10px; }
.toolbar .tr-hint { margin: 0; }
.tr-page { margin-top: 12px; }
</style>
