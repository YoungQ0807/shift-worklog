<script setup>
// 培训考核 → 题库
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCheckbox, ElInput, ElOption, ElPagination, ElSelect, ElTable, ElTableColumn, ElTag } from 'element-plus'
import api, { download } from '../api'
import { useAuth } from '../stores/auth'
import { onNetworkRecovery } from '../net'
import { colWidth, useActionsWidth, useNarrow } from '../rowActions'
import RowActions from './RowActions.vue'
import ExamApproveDialog from './ExamApproveDialog.vue'
import ExamImportDialog from './ExamImportDialog.vue'
import ExamQuestionDialog from './ExamQuestionDialog.vue'

const { t, locale } = useI18n(), auth = useAuth(), narrow = useNarrow()
const SIZE = 50
const COUNTS = ['all', 'draft', 'approved', 'disabled', 'no_answer']
const TYPES = ['single', 'multi', 'tf', 'blank'], LEVELS = ['easy', 'medium', 'hard']
const TAG = { draft: 'warning', approved: 'success', disabled: 'info' }
const rows = ref([]), total = ref(0), counts = ref({}), categories = ref([]), page = ref(1), loading = ref(false), loaded = ref(false)
const q = ref(''), category = ref(''), type = ref(''), difficulty = ref(''), state = ref('all'), image = ref(false), warn = ref(false)
const importOpen = ref(false), open = ref(false), current = ref(null), ids = ref([])
const actW = useActionsWidth(() => [t('exam.view')])
const stateW = computed(() => colWidth(t('exam.state'), ['draft', 'approved', 'disabled'].map((s) => t('exam.status.' + s)), 18))
const typeW = computed(() => colWidth(t('exam.typeLabel'), [...TYPES.map((k) => t('exam.type.' + k)), ...LEVELS.map((k) => t('exam.difficulty.' + k))]))
const tri = (v) => v?.[locale.value] || v?.en || v?.sr || v?.zh || ''
// 缺译文只在详情里说，列表里只标影响使用的
const flags = (r) => r.warnings.filter((w) => !['no_sr', 'no_zh'].includes(w))

function params() {
  return { q: q.value.trim() || undefined, category: category.value || undefined, type: type.value || undefined, difficulty: difficulty.value || undefined,
    status: ['draft', 'approved', 'disabled'].includes(state.value) ? state.value : undefined, answer: state.value === 'no_answer' ? 'none' : undefined, image: image.value || undefined, warn: warn.value || undefined }
}
let seq = 0
async function load() {
  const n = ++seq
  loading.value = true
  try {
    const d = (await api.get('/exams/questions', { params: { ...params(), page: page.value, size: SIZE } })).data
    if (n !== seq) return
    rows.value = d.items; total.value = d.total; counts.value = d.counts; categories.value = d.categories
    loaded.value = true
    if (!d.items.length && page.value > 1) { page.value = Math.max(1, Math.ceil(d.total / SIZE)); load() }
  } finally { if (n === seq) loading.value = false }
}
// 勾选的题（id → 版本），翻页保留，换筛选条件就清空，免得核对到看不见的题
const picked = ref(new Map()), approveOpen = ref(false), picking = ref(false)
const pickedList = computed(() => [...picked.value].map(([id, version]) => ({ id, version })))
const onPage = computed(() => rows.value.filter((r) => picked.value.has(r.id)).length)
function pick(list, on) { const m = new Map(picked.value); for (const r of list) on ? m.set(r.id, r.version) : m.delete(r.id); picked.value = m }
const toggle = (r) => pick([r], !picked.value.has(r.id))
async function pickAll() {
  picking.value = true
  const n = seq
  try {
    const all = []
    for (let p = 1; p === 1 || all.length < total.value; p++) {
      const d = (await api.get('/exams/questions', { params: { ...params(), page: p, size: 500 }, timeout: 60000 })).data
      all.push(...d.items)
      if (d.items.length < 500) break
    }
    if (n === seq) pick(all, true)
  } finally { picking.value = false }
}
const reload = () => { page.value = 1; picked.value = new Map(); load() }
let timer
const search = () => { clearTimeout(timer); timer = setTimeout(reload, 250) }
function rowClick(row, column) { column?.columnKey === 'pick' ? toggle(row) : view(row) }
function view(row) { ids.value = rows.value.map((r) => r.id); current.value = row; open.value = true }
function add() { ids.value = []; current.value = null; open.value = true }
let changed = false
function onChanged(item) {
  changed = true
  const i = rows.value.findIndex((r) => r.id === item.id)
  if (i >= 0) rows.value[i] = item
  if (picked.value.has(item.id)) pick([item], true) // 自己刚改过，按新版本算
}
// 核对时列表不重新读（否则正在核对的题会从「待核对」里消失，上一题 / 下一题就乱了），关掉窗口再刷新
watch(open, (v) => { if (!v && changed) { changed = false; load() } })
watch(() => auth.dept, () => { rows.value = []; loaded.value = false; category.value = ''; reload() })
onMounted(load)
onNetworkRecovery(() => { if (!open.value) load() })
</script>

<template>
  <div class="exam-bank">
    <p class="xb-hint">{{ t('exam.intro') }}</p>
    <div class="xb-counts">
      <button v-for="k in COUNTS" :key="k" type="button" :class="{ on: state === k }" :aria-pressed="state === k" @click="state = k; reload()"><b>{{ counts[k] ?? '–' }}</b><span>{{ t('exam.count.' + k) }}</span></button>
    </div>
    <div class="toolbar">
      <el-input v-model="q" :placeholder="t('exam.search')" clearable class="xb-q" @input="search" />
      <el-select v-model="category" clearable filterable :placeholder="t('exam.allCategory')" class="xb-cat" @change="reload"><el-option v-for="c in categories" :key="c.en" :value="c.en" :label="tri(c)" /></el-select>
      <el-select v-model="type" clearable :placeholder="t('exam.allType')" class="xb-sel" @change="reload"><el-option v-for="k in TYPES" :key="k" :value="k" :label="t('exam.type.' + k)" /></el-select>
      <el-select v-model="difficulty" clearable :placeholder="t('exam.allDifficulty')" class="xb-sel" @change="reload"><el-option v-for="k in LEVELS" :key="k" :value="k" :label="t('exam.difficulty.' + k)" /></el-select>
      <el-checkbox v-model="image" @change="reload">{{ t('exam.withImage') }}</el-checkbox>
      <el-checkbox v-model="warn" @change="reload">{{ t('exam.withWarn') }}</el-checkbox>
    </div>
    <div class="xb-acts">
      <el-checkbox v-if="narrow" :model-value="rows.length > 0 && onPage === rows.length" :indeterminate="onPage > 0 && onPage < rows.length" :disabled="!rows.length" @change="(v) => pick(rows, v)">{{ t('exam.pickPage') }}</el-checkbox>
      <el-button type="success" :disabled="!picked.size" @click="approveOpen = true">{{ t('exam.bulkBtn') }} ({{ picked.size }})</el-button>
      <el-button :loading="picking" :disabled="!total || picked.size >= total" @click="pickAll">{{ t('exam.pickAll', { n: total }) }}</el-button>
      <el-button :disabled="!picked.size" @click="picked = new Map()">{{ t('exam.pickNone') }}</el-button>
      <span class="xb-files">
        <el-button @click="importOpen = true">{{ t('exam.importBtn') }}</el-button>
        <el-button :disabled="!total" @click="download('/exams/export', params(), 'exam-questions.xlsx')">{{ t('exam.exportBtn') }}</el-button>
        <el-button type="primary" @click="add">+ {{ t('exam.add') }}</el-button>
      </span>
    </div>

    <div v-if="narrow" v-rove="'.xb-card'" v-loading="loading" class="xb-cards">
      <p v-if="loaded && !rows.length" class="xb-hint">{{ t(counts.all ? 'exam.empty' : 'exam.emptyBank') }}</p>
      <article v-for="r in rows" :key="r.id" class="xb-card" @click="view(r)">
        <div class="xb-head"><el-checkbox :model-value="picked.has(r.id)" :aria-label="r.code" @click.stop @change="toggle(r)" /><b class="xb-code">{{ r.code }}</b><el-tag size="small" :type="TAG[r.status]">{{ t('exam.status.' + r.status) }}</el-tag></div>
        <div class="xb-text"><img v-if="r.image_url" :src="r.image_url" alt="" loading="lazy" /><span>{{ tri(r.stem) }}</span></div>
        <div class="xb-muted">{{ [t('exam.type.' + r.type), t('exam.difficulty.' + (r.difficulty || 'none')), tri(r.category)].filter(Boolean).join(' · ') }}</div>
        <div v-for="w in flags(r)" :key="w" class="xb-warn">{{ t('exam.warn.' + w) }}</div>
      </article>
    </div>
    <el-table v-else v-rove="'.el-table__body tbody tr'" v-loading="loading" :data="rows" border size="small" class="xb-table" :empty-text="loaded ? t(counts.all ? 'exam.empty' : 'exam.emptyBank') : ' '" @row-click="rowClick">
      <el-table-column column-key="pick" width="44" align="center"><template #header><el-checkbox :model-value="rows.length > 0 && onPage === rows.length" :indeterminate="onPage > 0 && onPage < rows.length" :disabled="!rows.length" :aria-label="t('exam.pickPage')" @change="(v) => pick(rows, v)" /></template>
        <template #default="{ row }"><el-checkbox :model-value="picked.has(row.id)" :aria-label="row.code" @click.stop @change="toggle(row)" /></template></el-table-column>
      <el-table-column :label="t('exam.code')" width="100"><template #default="{ row }"><b>{{ row.code }}</b></template></el-table-column>
      <el-table-column :label="t('exam.question')" min-width="320"><template #default="{ row }">
        <div class="xb-text"><img v-if="row.image_url" :src="row.image_url" alt="" loading="lazy" /><span>{{ tri(row.stem) }}</span></div>
        <div v-for="w in flags(row)" :key="w" class="xb-warn">{{ t('exam.warn.' + w) }}</div>
      </template></el-table-column>
      <el-table-column :label="t('exam.category')" min-width="150"><template #default="{ row }">{{ tri(row.category) }}</template></el-table-column>
      <el-table-column :label="t('exam.typeLabel')" :width="typeW"><template #default="{ row }">{{ t('exam.type.' + row.type) }}<div class="xb-muted">{{ t('exam.difficulty.' + (row.difficulty || 'none')) }}</div></template></el-table-column>
      <el-table-column :label="t('exam.state')" :width="stateW"><template #default="{ row }"><el-tag size="small" :type="TAG[row.status]">{{ t('exam.status.' + row.status) }}</el-tag></template></el-table-column>
      <el-table-column :label="t('common.actions')" :width="actW" fixed="right"><template #default="{ row }"><row-actions :items="[{ label: t('exam.view'), type: 'primary', onClick: () => view(row) }]" /></template></el-table-column>
    </el-table>
    <el-pagination v-model:current-page="page" class="xb-page" :page-size="SIZE" :total="total" layout="total,prev,pager,next" :pager-count="5" @current-change="load" />

    <exam-import-dialog v-model="importOpen" @saved="reload" />
    <exam-approve-dialog v-model="approveOpen" :questions="pickedList" @saved="picked = new Map(); load()" />
    <exam-question-dialog v-model="open" :question="current" :ids="ids" :categories="categories" @changed="onChanged" />
  </div>
</template>

<style scoped>
.xb-hint { color: var(--el-text-color-regular); margin: 0 0 12px; line-height: 1.6; }
.xb-counts { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 8px; margin-bottom: 12px; }
.xb-counts button { display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 8px 4px; border: 1px solid var(--el-border-color); border-radius: 6px; background: var(--el-bg-color); color: inherit; font: inherit; cursor: pointer; }
.xb-counts button.on { border-color: var(--el-color-primary); background: var(--el-color-primary-light-9); }
.xb-counts b { font-size: 18px; font-variant-numeric: tabular-nums; }
.xb-counts span { font-size: 12px; text-align: center; overflow-wrap: anywhere; }
.xb-q { width: 220px; } .xb-cat { width: 220px; } .xb-sel { width: 150px; }
.xb-acts { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 12px; }
.xb-acts .el-button { margin: 0; font-variant-numeric: tabular-nums; }
.xb-files { display: flex; gap: 8px; margin-left: auto; } /* 导入、导出、新增总在一行 */
.xb-table :deep(.el-table__row) { cursor: pointer; }
.xb-text { display: flex; gap: 8px; align-items: flex-start; overflow-wrap: anywhere; }
.xb-text img { width: 64px; height: 44px; object-fit: contain; background: var(--image-bg); border: 1px solid var(--el-border-color-lighter); border-radius: 4px; flex: none; }
.xb-muted { color: var(--el-text-color-secondary); font-size: 12px; }
.xb-warn { color: var(--el-color-warning-dark-2); font-size: 12px; }
.xb-page { margin-top: 12px; flex-wrap: wrap; }
.xb-cards { display: grid; gap: 8px; min-height: 120px; }
.xb-card { border: 1px solid var(--el-border-color); border-radius: 8px; padding: 10px 12px; background: var(--el-bg-color); display: grid; gap: 6px; }
.xb-head { display: flex; align-items: center; gap: 10px; }
.xb-code { flex: 1; }
@media (max-width: 767px) {
  .xb-counts { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .xb-acts > .el-button { flex: 1 1 calc(50% - 8px); }
  .xb-acts > .el-checkbox { flex: 1 1 calc(50% - 8px); margin: 0; }
  .xb-files { width: 100%; margin: 0; }
  .xb-files .el-button { flex: 1 1 0; min-width: 0; height: auto; min-height: 32px; padding: 6px 8px; }
  .xb-files :deep(.el-button > span) { white-space: normal; line-height: 1.3; }
}
</style>
