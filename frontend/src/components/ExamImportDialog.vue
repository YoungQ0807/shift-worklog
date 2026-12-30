<script setup>
// 题库导入：选 Excel → 服务器检查（不写入）→ 看结果 → 确认导入
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElAlert, ElButton, ElCheckbox, ElDialog, ElMessage, ElPagination, ElTable, ElTableColumn, ElTag } from 'element-plus'
import api from '../api'

const visible = defineModel({ type: Boolean })
const emit = defineEmits(['saved'])
const { t, te } = useI18n()
const file = ref(null), input = ref(), preview = ref(null), busy = ref(''), page = ref(1), onlyIssues = ref(false)
const SIZE = 50
// 有错误的排最前，没变化的排最后
const ORDER = { error: 0, create: 1, update: 1, unchanged: 2 }
const rows = computed(() => (preview.value?.rows || []).filter((r) => !onlyIssues.value || r.errors.length || r.warnings.length).sort((a, b) => ORDER[a.action] - ORDER[b.action]))
const shown = computed(() => rows.value.slice((page.value - 1) * SIZE, page.value * SIZE))
const summary = computed(() => {
  const p = preview.value
  if (!p) return []
  return [t('exam.sum.total', { n: p.total }), ...['create', 'update', 'unchanged', 'images', 'approve', 'no_answer', 'errors'].filter((k) => p.summary[k]).map((k) => t('exam.sum.' + k, { n: p.summary[k] }))]
})
const errText = (c) => (te('exam.err.' + c) ? t('exam.err.' + c) : c)
const TAG = { create: 'success', update: 'warning', unchanged: 'info', error: 'danger' }

function reset() { preview.value = null; page.value = 1; onlyIssues.value = false }
function pick(e) {
  file.value = e.target.files[0] || null
  e.target.value = ''
  reset()
}
async function check() {
  if (!file.value || busy.value) return
  busy.value = 'check'
  reset()
  try {
    const fd = new FormData()
    fd.append('file', file.value)
    preview.value = (await api.post('/exams/import/preview', fd, { timeout: 180000 })).data
    onlyIssues.value = !preview.value.valid
  } finally { busy.value = '' }
}
async function commit() {
  if (!preview.value?.valid || busy.value) return
  busy.value = 'commit'
  try {
    const r = (await api.post('/exams/import/commit', { token: preview.value.token }, { timeout: 180000 })).data
    ElMessage.success(t('exam.done', { c: r.created, u: r.updated, s: r.unchanged }))
    visible.value = false
    emit('saved')
  } finally { busy.value = '' }
}
function closed() { reset(); file.value = null }
</script>

<template>
  <!-- kb-ok: 要先选文件、检查，再点导入；按钮都能用 Tab 到，不给快捷导入 -->
  <el-dialog v-model="visible" :title="t('exam.importTitle')" width="min(960px,96vw)" append-to-body :close-on-click-modal="false"
             :show-close="!busy" :close-on-press-escape="!busy" @closed="closed">
    <p class="ximp-hint">{{ t('exam.importHint') }}</p>
    <div class="ximp-tools">
      <el-button :disabled="!!busy" @click="input.click()">{{ t('exam.choose') }}</el-button>
      <span class="ximp-file">{{ file?.name || '' }}</span>
      <el-button type="primary" :disabled="!file || busy === 'commit'" :loading="busy === 'check'" @click="check">{{ t('exam.check') }}</el-button>
      <input ref="input" type="file" accept=".xlsx" hidden @change="pick" />
    </div>
    <template v-if="preview">
      <el-alert :type="preview.valid ? 'success' : 'error'" :closable="false" :title="t(preview.valid ? 'exam.importOk' : 'exam.importBad')" />
      <p class="ximp-sum">{{ summary.join(' · ') }}</p>
      <p v-if="preview.summary.approve" class="ximp-hint">{{ t('exam.approveNote', { n: preview.summary.approve }) }}</p>
      <el-checkbox v-model="onlyIssues" @change="page = 1">{{ t('exam.onlyIssues') }}</el-checkbox>
      <el-table :data="shown" size="small" border height="380" :empty-text="t('exam.empty')">
        <el-table-column :label="t('exam.code')" width="110"><template #default="{ row }"><b>{{ row.code || '—' }}</b><div class="ximp-muted">{{ row.sheet }} / {{ row.row }}</div></template></el-table-column>
        <el-table-column :label="t('exam.actionLabel')" width="120"><template #default="{ row }"><el-tag size="small" :type="TAG[row.action]">{{ t('exam.action.' + row.action) }}</el-tag></template></el-table-column>
        <el-table-column :label="t('exam.question')" min-width="260"><template #default="{ row }">{{ row.stem }}<div class="ximp-muted">{{ [row.type && t('exam.type.' + row.type), row.has_image && t('exam.image')].filter(Boolean).join(' · ') }}</div></template></el-table-column>
        <el-table-column :label="t('exam.issues')" min-width="200"><template #default="{ row }"><div v-for="c in row.errors" :key="c" class="ximp-err">{{ errText(c) }}</div><div v-for="c in row.warnings" :key="c" class="ximp-warn">{{ t('exam.warn.' + c) }}</div></template></el-table-column>
      </el-table>
      <el-pagination v-model:current-page="page" class="ximp-page" :page-size="SIZE" :total="rows.length" layout="prev,pager,next" :pager-count="5" size="small" />
    </template>
    <template #footer>
      <el-button :disabled="!!busy" @click="visible = false">{{ t('common.close') }}</el-button>
      <el-button type="primary" :disabled="!preview?.valid || busy === 'check'" :loading="busy === 'commit'" @click="commit">{{ t('exam.commit') }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.ximp-hint { color: var(--el-text-color-regular); line-height: 1.6; margin: 0 0 8px; }
.ximp-tools { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }
.ximp-tools .el-button { margin-left: 0; }
.ximp-file { overflow-wrap: anywhere; min-width: 0; font-size: 13px; }
.ximp-sum { margin: 10px 0 6px; font-weight: 600; }
.ximp-muted { color: var(--el-text-color-secondary); font-size: 12px; }
.ximp-err { color: var(--el-color-danger-dark-2); }
.ximp-warn { color: var(--el-color-warning-dark-2); }
.ximp-page { margin-top: 8px; }
</style>
