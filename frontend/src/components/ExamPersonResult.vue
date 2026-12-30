<script setup>
// 管理人员看一个人的成绩，改评语
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElDialog, ElInput, ElMessage, ElTag } from 'element-plus'
import api, { SLOW } from '../api'
import { shuffled } from '../examTime'
import { fmtFull } from '../format'
import { byKeyboard } from '../keyboard'
import ExamResult from './ExamResult.vue'

const visible = defineModel({ type: Boolean })
const props = defineProps({ paper: { type: Object, default: null }, workerId: { type: Number, default: null }, closed: { type: Boolean, default: false } })
const emit = defineEmits(['changed'])
const { t } = useI18n()
const LANGS = ['zh', 'sr', 'en']
const r = ref(null), editing = ref(false), busy = ref(false), form = reactive({ zh: '', sr: '', en: '' })
const url = computed(() => `/exams/papers/${props.paper?.id}/results/${props.workerId}`)
const text = computed(() => r.value?.comment?.manual || (r.value?.comment?.outdated ? null : r.value?.comment?.ai))
const source = computed(() => (r.value?.comment?.manual ? 'manual' : text.value ? 'ai' : 'auto'))
watch(visible, async (v) => { if (v) { r.value = null; editing.value = false; r.value = (await api.get(url.value)).data } })
let before = {}
function edit() { for (const l of LANGS) form[l] = (r.value.comment?.manual || r.value.comment?.ai)?.[l] || ''; before = { ...form }; editing.value = true }
async function run(fn, ok) {
  busy.value = true
  try { await fn(); if (editing.value) { editing.value = false; if (byKeyboard()) nextTick(() => setTimeout(() => document.querySelector('.xpr-edit')?.focus())) } emit('changed'); if (ok) ElMessage.success(ok) } catch { /* 已提示 */ } finally { busy.value = false }
}
const save = (v) => run(async () => { r.value = (await api.put(url.value + '/comment', { text: v })).data }, t('common.saved'))
// 只改了一种语言：另外两种跟着翻译，不能留着旧评语（考生看的是自己的语言）。/translate 每次最多 500 字，按句子分段
async function translated() {
  const changed = LANGS.filter((l) => form[l].trim() !== before[l].trim())
  if (changed.length !== 1 || !form[changed[0]].trim()) return { ...form }
  const [from] = changed, out = { zh: '', sr: '', en: '', [from]: form[from] }, others = LANGS.filter((l) => l !== from)
  try {
    const lines = []
    for (const line of form[from].split('\n')) {
      const parts = []
      for (const s of line.match(/[^.!?。！？]+[.!?。！？]*\s*/g) || []) parts.length && (parts.at(-1) + s).length <= 500 ? (parts[parts.length - 1] += s) : parts.push(s)
      const done = await Promise.all(parts.map((p) => api.post('/translate', { text: p.trim() }, { ...SLOW, silent: true }).then((x) => x.data)))
      lines.push(done)
    }
    for (const l of others) out[l] = lines.map((d) => d.map((x) => x[l]).join(l === 'zh' ? '' : ' ')).join('\n')
  } catch { ElMessage.warning(t('exam.cmtNoTrans')) }
  return out
}
const saveEdit = () => run(async () => { r.value = (await api.put(url.value + '/comment', { text: await translated() })).data }, t('common.saved'))
const again = () => run(async () => { await api.post(`/exams/papers/${props.paper.id}/comments/retry`, { worker_ids: [props.workerId] }); r.value = (await api.get(url.value)).data }, t('exam.cmtQueued'))
</script>

<template>
  <el-dialog v-model="visible" data-enter="ctrl" :title="r ? $pn(r.name) : ' '" width="min(760px,96vw)" top="4vh" append-to-body>
    <div v-loading="!r" class="xs-body">
      <exam-result v-if="r" :result="r" :comment="text" :notice="shuffled(paper) === 'none' ? '' : t('exam.paperOrder')">
        <template v-if="editing" #comment>
          <p class="xs-hint">{{ t('exam.cmtHint') }}</p>
          <label v-for="l in LANGS" :key="l" class="xs-lang">{{ t('exam.langs.' + l) }}<el-input v-model="form[l]" type="textarea" :rows="5" maxlength="4000" /></label>
          <div class="xs-row"><el-button type="primary" class="kb-main" :loading="busy" @click="saveEdit">{{ t('common.save') }}</el-button><el-button @click="editing = false">{{ t('common.cancel') }}</el-button></div>
        </template>
      </exam-result>
    </div>
    <template #footer>
      <div v-if="r" class="xs-row xs-foot">
        <span class="xs-src"><el-tag size="small" type="info">{{ t('exam.cmtSource.' + source) }}</el-tag> <small>{{ source === 'manual' ? `${$pn(r.comment.edited_by)} ${fmtFull(r.comment.edited_at)}` : r.comment?.outdated ? t('exam.cmtStatus.outdated') : ['queued', 'running', 'failed'].includes(r.comment?.status) ? t('exam.cmtStatus.' + r.comment.status) : '' }}</small></span>
        <template v-if="paper.can.grade && r.score && !editing">
          <el-button v-if="source === 'manual'" :disabled="busy" @click="save({ zh: '', sr: '', en: '' })">{{ t('exam.cmtRestore') }}</el-button>
          <el-button v-else-if="closed && source === 'auto' && !r.score.pending && !['queued', 'running'].includes(r.comment?.status)" :disabled="busy" @click="again">{{ t('exam.cmtAgain') }}</el-button>
          <el-button class="xpr-edit" @click="edit">{{ t('exam.cmtEdit') }}</el-button>
        </template>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
.xs-body { height: min(680px, calc(100dvh - 210px)); overflow-y: auto; scrollbar-gutter: stable; padding-right: 6px; }
.xs-hint { margin: 0 0 8px; color: var(--el-text-color-regular); font-size: 14px; }
.xs-lang { display: grid; gap: 4px; margin-bottom: 10px; }
.xs-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.xs-row .el-button { margin: 0; }
.xs-foot { justify-content: flex-end; min-height: 32px; }
.xs-src { margin-right: auto; text-align: left; }
.xs-src small { color: var(--el-text-color-regular); }
</style>
