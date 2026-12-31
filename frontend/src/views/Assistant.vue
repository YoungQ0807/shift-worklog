<script setup>
import { menuName } from '../branding'
import { ElButton, ElCheckbox, ElInput, ElMessage, ElTag } from 'element-plus'
// AI 智能问答：AI 只调用系统里固定的查询（按提问人的权限），数字来自系统
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import api, { download } from '../api'
import AiProposal from '../components/AiProposal.vue'
import DocumentPreview from '../components/DocumentPreview.vue'
import { canPreview } from '../docPreview'
import { translateError } from '../apiErrors'
import { fmtFull } from '../format'
import { useAuth } from '../stores/auth'
import TaskDetail from '../components/TaskDetail.vue'

const { t, locale } = useI18n()
// company：顶栏的公司级问答（系统管理员），查全部班组
const props = defineProps({ company: Boolean })
const auth = useAuth()
const router = useRouter()
const errText = (e) => { const d = e.response?.data?.detail; return typeof d === 'string' ? translateError(d, locale.value, t) : t('common.requestFailed') }
const msgs = ref([]) // {role, content, id?, rating?, error?}
const input = ref('')
const busy = ref(false)
const box = ref(null)
const detailOpen = ref(false)
const detailId = ref(null)
const preview = ref(null)
watch(() => auth.dept, () => {
  preview.value?.close()
  detailOpen.value = false
  msgs.value = []
})
const openDevice = (name) => router.push({ name: 'topology', query: { device: name } })
async function viewSource(source) {
  if (source.type === 'task') {
    detailId.value = source.id
    detailOpen.value = true
    return
  }
  if (source.type === 'topology') return openDevice(source.id)
  const path = '/equipment/docs/' + source.id + '/file'
  if (!canPreview(source.filename)) return auth.can('equipment.docs_download') ? download(path, {}, source.filename) : ElMessage.warning(t('docs.noDownload'))
  return preview.value.show(source)
}
const past = ref([])
const allUsers = ref(false)
const onlyBad = ref(false)
const examples = computed(() => props.company ? [t('asst.cx1'), t('asst.cx2'), t('asst.cx3')] : [t('asst.ex1'), t('asst.ex2'), t('asst.ex3'), t('asst.ex4'), t('asst.ex5'), ...(auth.can('topology.view') ? [t('asst.ex6')] : [])])

function render(text) {
  const html = DOMPurify.sanitize(marked.parse(text || ''))
  return html.replace(/\[#(\d+)\]/g, '<a href="#" class="asst-task" data-id="$1">#$1</a>')
}
function onClick(e) {
  const a = e.target.closest('a.asst-task')
  if (!a) return
  e.preventDefault()
  detailId.value = Number(a.dataset.id)
  detailOpen.value = true
}
async function scroll() {
  await nextTick()
  if (box.value) box.value.scrollTop = box.value.scrollHeight
}
// 追问时让 AI 知道它提的改动后来确认了没有
const proposalNote = (p) => (p ? `\n[proposed change: ${{ applied: 'confirmed and saved', cancelled: 'cancelled', pending: 'not confirmed yet' }[p.status]}]` : '')
async function send(q) {
  const question = (q ?? input.value).trim()
  if (!question || busy.value) return
  const dept = auth.dept
  const history = msgs.value.filter((m) => !m.error).map((m) => ({ role: m.role, content: m.content + proposalNote(m.proposal) })).slice(-12)
  msgs.value.push({ role: 'user', content: question })
  input.value = ''
  busy.value = true
  scroll()
  try {
    const { data } = await api.post('/assistant/ask', { question, lang: locale.value, history, company: props.company }, { silent: true, timeout: 300000 })
    if (dept !== auth.dept) return
    msgs.value.push({ role: 'assistant', content: data.answer, id: data.id, sources: data.sources, proposal: data.proposal, rating: null })
  } catch (e) {
    msgs.value.push({ role: 'assistant', content: errText(e), error: true })
  } finally {
    busy.value = false
    scroll()
    loadPast().catch(() => {})
  }
}
async function rate(m, r) {
  const v = m.rating === r ? 0 : r
  await api.post(`/assistant/${m.id}/rating`, { rating: v })
  m.rating = v || null
}
function onKey(e) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send() }
}
async function loadPast() {
  const { data } = await api.get('/assistant/history', { params: { all_users: allUsers.value, only_bad: onlyBad.value, limit: 50 } })
  past.value = data
}
onMounted(loadPast)
</script>

<template>
  <div class="page asst-page">
    <h2 class="asst-h">{{ props.company ? t('asst.companyTitle') : menuName('assistant') }}</h2>
    <DocumentPreview ref="preview" />
    <div class="asst-hint">{{ t(props.company ? 'asst.companyHint' : 'asst.hint') }}{{ !props.company && auth.can('topology.edit') ? ' ' + t('prop.hint') : '' }}</div>
    <!-- kb-ok: 点的是回答里的链接，链接自己能用键盘 -->
    <div ref="box" class="asst-chat" @click="onClick">
      <div v-if="!msgs.length" v-rove class="asst-empty">
        <div class="asst-try">{{ t('asst.try') }}</div>
        <button v-for="ex in examples" :key="ex" type="button" class="asst-chip" @click="send(ex)">{{ ex }}</button>
      </div>
      <div v-for="(m, i) in msgs" :key="i" class="asst-msg" :class="[m.role, { err: m.error }]">
        <div v-if="m.role === 'user'" class="asst-bubble">{{ m.content }}</div>
        <div v-else class="asst-bubble">
          <div class="asst-md" v-html="render(m.content)" />
          <AiProposal v-if="m.proposal" v-model="m.proposal" :question-id="m.id" @open="openDevice" />
          <details v-if="m.sources?.length" :open="m.sources.length <= 5" class="asst-sources">
            <summary>{{ t('review.sources') }} ({{ m.sources.length }})</summary>
            <div v-for="(s, ix) in m.sources" :key="ix" class="source-row">
              <button type="button" class="asst-chip" @click="viewSource(s)">
                {{ s.type === 'task' ? '#' + s.id : s.type === 'topology' ? t('topo.device') : s.equipment }} · {{ s.title }}
                <span v-if="s.page"> · {{ t('review.page', { n: s.page }) }}</span>
              </button>
              <el-button v-if="s.type === 'doc' && auth.can('equipment.docs_download')" link type="primary"
                @click="download('/equipment/docs/' + s.id + '/file', {}, s.filename)">{{ t('docs.download') }}</el-button>
            </div>
          </details>
          <div v-if="m.id" class="asst-rate">
            <button type="button" :class="{ on: m.rating === 1 }" :title="t('asst.good')" @click="rate(m, 1)">👍</button>
            <button type="button" :class="{ on: m.rating === -1 }" :title="t('asst.bad')" @click="rate(m, -1)">👎</button>
          </div>
        </div>
      </div>
      <div class="asst-thinking" :style="{ visibility: busy ? 'visible' : 'hidden' }">{{ t('asst.thinking') }}</div>
    </div>
    <div class="asst-input">
      <el-input v-model="input" type="textarea" :autosize="{ minRows: 2, maxRows: 5 }" :maxlength="1000"
        :placeholder="t('asst.ph')" @keydown="onKey" />
      <el-button type="primary" :loading="busy" :disabled="!input.trim()" @click="send()">{{ t('asst.send') }}</el-button>
    </div>

    <h3 class="asst-h3">{{ t('asst.past') }}</h3>
    <div class="asst-filters">
      <el-checkbox v-if="auth.isAdmin" v-model="allUsers" @change="loadPast">{{ t('asst.allUsers') }}</el-checkbox>
      <el-checkbox v-model="onlyBad" @change="loadPast">{{ t('asst.onlyBad') }}</el-checkbox>
    </div>
    <div v-if="!past.length" class="asst-none">{{ t('asst.noPast') }}</div>
    <div v-rove="'summary'">
    <details v-for="p in past" :key="p.id" class="asst-past">
      <summary>
        <span class="asst-ptime">{{ fmtFull(p.created_at) }}</span>
        <span v-if="allUsers" class="asst-puser">{{ $pn(p.user) }}</span>
        <el-tag v-if="p.status !== 'ok'" type="danger" size="small">{{ t('asst.failed') }}</el-tag>
        <span v-if="p.rating === 1">👍</span><span v-if="p.rating === -1">👎</span>
        {{ p.question }}
      </summary>
      <!-- kb-ok: 同上，点的是链接 -->
      <div class="asst-md" @click="onClick" v-html="render(p.status === 'ok' ? p.answer : p.error)" />
      <AiProposal v-if="p.proposal" v-model="p.proposal" :question-id="p.id" @open="openDevice" />
    </details>
    </div>
    <TaskDetail v-model="detailOpen" :task-id="detailId" />
  </div>
</template>

<style scoped>
.asst-sources { margin-top:12px; border-top:1px solid var(--el-border-color); padding-top:8px; }
.asst-sources summary { cursor:pointer; }
.source-row { display:flex; gap:8px; align-items:center; margin-top:6px; }
.source-row .asst-chip { text-align:left; white-space:normal; overflow-wrap:anywhere; }
/* 居中，左右留白（用户 2026-12-15）；.page 给 16px 内边距和 margin auto */
.asst-page { max-width: 960px; }
.asst-h { margin: 0 0 4px; }
.asst-hint { color: var(--el-text-color-secondary); font-size: 13px; margin-bottom: 10px; line-height: 1.5; }
.asst-chat { border: 1px solid var(--el-border-color); border-radius: 8px; padding: 12px; height: 55vh; min-height: 300px; overflow-y: auto; background: var(--el-fill-color-blank); }
.asst-empty { display: flex; flex-wrap: wrap; gap: 8px; }
.asst-try { width: 100%; color: var(--el-text-color-secondary); }
.asst-chip { border: 1px solid var(--el-color-primary-light-5); background: var(--el-color-primary-light-9); color: var(--el-color-primary); border-radius: 16px; padding: 6px 12px; cursor: pointer; font-size: 13px; text-align: left; }
.asst-msg { display: flex; margin: 8px 0; }
.asst-msg.user { justify-content: flex-end; }
.asst-bubble { max-width: 85%; padding: 8px 12px; border-radius: 10px; line-height: 1.6; overflow-wrap: anywhere; }
.asst-msg.user .asst-bubble { background: var(--primary-solid); color: #fff; white-space: pre-wrap; }
.asst-msg.assistant .asst-bubble { background: var(--el-fill-color-light); }
.asst-msg.err .asst-bubble { background: var(--el-color-danger-light-9); color: var(--el-color-danger); }
.asst-md :deep(p) { margin: 4px 0; }
.asst-md :deep(table) { border-collapse: collapse; display: block; overflow-x: auto; }
.asst-md :deep(td), .asst-md :deep(th) { border: 1px solid var(--el-border-color); padding: 2px 6px; }
.asst-md :deep(a.asst-task) { color: var(--el-color-primary); }
.asst-rate { margin-top: 4px; display: flex; gap: 4px; }
.asst-rate button { border: 1px solid transparent; background: none; cursor: pointer; border-radius: 4px; opacity: .5; padding: 0 4px; }
.asst-rate button.on { opacity: 1; border-color: var(--el-border-color); }
.asst-thinking { color: var(--el-text-color-secondary); font-size: 13px; height: 20px; }
.asst-input { display: flex; gap: 8px; margin-top: 8px; align-items: flex-end; }
.asst-input .el-textarea { flex: 1; }
.asst-h3 { margin: 20px 0 6px; font-size: 15px; }
.asst-filters { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 6px; }
.asst-none { color: var(--el-text-color-secondary); font-size: 13px; }
.asst-past { border-bottom: 1px solid var(--el-border-color-lighter); padding: 6px 0; }
.asst-past summary { cursor: pointer; overflow-wrap: anywhere; }
.asst-ptime, .asst-puser { color: var(--el-text-color-secondary); font-size: 12px; margin-right: 6px; }
</style>
