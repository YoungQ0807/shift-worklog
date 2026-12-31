<script setup>
import {
  ElAlert, ElButton, ElCard, ElCollapse, ElCollapseItem,
  ElDatePicker, ElOption, ElRadioButton, ElRadioGroup, ElSelect,
  ElTable, ElTableColumn, ElTag,
} from 'element-plus'
// AI 工作量分析（管理员）：发起分析、历史报告、报告正文 + 统计数据（供核对）
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import ReportSchedule from '../components/ReportSchedule.vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import dayjs from 'dayjs'
import api, { download } from '../api'
import { translateError } from '../apiErrors'
import { LANGS, localName, personName } from '../i18n'
import { fmtFull } from '../format'
import { useAuth } from '../stores/auth'
import { useNarrow } from '../rowActions'

const { t, locale } = useI18n()
const narrow = useNarrow()
const auth = useAuth()
const route = useRoute()

const form = reactive({
  range: [dayjs().subtract(1, 'month').startOf('month').format('YYYY-MM-DD'), dayjs().subtract(1, 'month').endOf('month').format('YYYY-MM-DD')],
  team_id: null,
  lang: locale.value,
})
const configured = ref(true)
const list = ref([])
const current = ref(null)
const starting = ref(false)
const reportHtml = ref('')
const htmlFailed = ref(false)
const htmlId = computed(() => current.value?.status === 'done' && current.value.has_html ? current.value.id : null)
const reportPath = (id) => `/analysis/${id}/html`
let selection = 0

watch(htmlId, async (id, _, onCleanup) => {
  reportHtml.value = ''
  htmlFailed.value = false
  if (!id) return
  let stale = false
  onCleanup(() => { stale = true })
  try {
    const { data } = await api.get(reportPath(id))
    if (!stale) reportHtml.value = data
  } catch {
    if (!stale) htmlFailed.value = true
  }
}, { flush: 'sync' })

async function loadList() {
  list.value = (await api.get('/analysis')).data
}
async function open(id) {
  const target = ++selection
  const { data } = await api.get(`/analysis/${id}`)
  if (target === selection) {
    current.value = data
    poll()
  }
}
onMounted(async () => {
  if (auth.isAdmin) configured.value = (await api.get('/settings/llm')).data.api_key_set
  await loadList()
  // 飞书消息里的「查看完整报告」链接：/analysis?open=报告编号
  const wanted = Number(route.query.open)
  if (wanted) open(wanted).catch(() => {}) // 打不开时由 api.js 提示，不能换成别的报告
  else if (list.value.length) open(list.value[0].id)
})
const resending = ref(false)
async function resendFeishu() {
  resending.value = true
  try {
    const { data } = await api.post(`/analysis/${current.value.id}/feishu`)
    current.value = { ...current.value, feishu_status: data.feishu_status }
    loadList()
  } finally {
    resending.value = false
  }
}
const by = (r) => (r.kind && r.kind !== 'manual' ? t('rs.auto', { kind: t(`rs.kind.${r.kind}`) }) : t('ai.by', { name: personName(r.created_by_name) }))

async function start() {
  starting.value = true
  try {
    const { data } = await api.post('/analysis', { start: form.range[0], end: form.range[1], team_id: form.team_id, lang: form.lang })
    await loadList()
    await open(data.id)
  } finally {
    starting.value = false
  }
}
async function retry() {
  await api.post(`/analysis/${current.value.id}/retry`)
  await open(current.value.id)
}

// 分析中：每 3 秒刷新
let timer = null
function poll() {
  clearTimeout(timer)
  if (!current.value || !['pending', 'running'].includes(current.value.status)) return
  timer = setTimeout(async () => {
    const target = selection
    const id = current.value.id
    const fresh = (await api.get(`/analysis/${id}`)).data
    if (target !== selection || current.value?.id !== id) return
    current.value = fresh
    if (!['pending', 'running'].includes(fresh.status)) loadList()
    poll()
  }, 3000)
}
onUnmounted(() => {
  selection++
  clearTimeout(timer)
})

// 历史 Markdown 报告沿用原来的清洗和渲染。
const html = computed(() => !htmlId.value && current.value?.report_md ? DOMPurify.sanitize(marked.parse(current.value.report_md)) : '')
const teamLabel = (id) => (id ? localName(auth.teamById(id)) : t('ai.allTeams'))
const statusType = { pending: 'info', running: 'warning', done: 'success', failed: 'danger' }

function downloadMd() {
  const r = current.value
  const blob = new Blob([`# ${t('ai.title')} ${r.start} ~ ${r.end} · ${teamLabel(r.team_id)}\n\n${r.report_md}\n`], { type: 'text/markdown;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `ai-report-${r.start}_${r.end}.md`
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
function downloadHtml() {
  const { id, start, end } = current.value
  return download(reportPath(id), { download: 1 }, `ai-report-${start}-${end}.html`)
}
function printReport() {
  if (!htmlId.value) {
    window.print()
    return
  }
  const url = URL.createObjectURL(new Blob([reportHtml.value], { type: 'text/html;charset=utf-8' }))
  const popup = window.open(url, '_blank')
  if (!popup) {
    URL.revokeObjectURL(url)
    return downloadHtml()
  }
  popup.opener = null
  const deadline = Date.now() + 5000
  const ready = setInterval(() => {
    const loaded = !popup.closed && popup.location.href === url && popup.document.readyState === 'complete'
    if (!loaded && !popup.closed && Date.now() < deadline) return
    clearInterval(ready)
    URL.revokeObjectURL(url)
    if (loaded) {
      popup.focus()
      popup.print()
    }
  }, 100)
}
const fmtNum = (v) => (v == null ? '—' : v)
const perMember = (p) => (p ? `${p.min} / ${p.median} / ${p.max}` : '—')
</script>

<template>
  <div class="page">
    <h1 class="page-title">{{ t('ai.title') }}</h1>
    <el-alert v-if="!configured" type="error" :title="t('ai.notConfigured')" :closable="false" show-icon class="mb" />
    <ReportSchedule v-if="auth.isAdmin" class="no-print" />

    <el-card shadow="never" class="mb no-print">
      <div class="form">
        <el-date-picker v-model="form.range" type="daterange" :single-panel="narrow" value-format="YYYY-MM-DD" unlink-panels :clearable="false" style="max-width: 280px" />
        <el-select v-model="form.team_id" clearable :placeholder="t('ai.allTeams')" style="width: 140px">
          <el-option v-for="tm in auth.teams" :key="tm.id" :label="localName(tm)" :value="tm.id" />
        </el-select>
        <el-radio-group v-model="form.lang">
          <el-radio-button v-for="l in LANGS" :key="l.code" :value="l.code">{{ l.label }}</el-radio-button>
        </el-radio-group>
        <el-button type="primary" :loading="starting" :disabled="!configured || !form.range" @click="start">{{ t('ai.start') }}</el-button>
      </div>
    </el-card>

    <div class="cols">
      <aside v-rove="'.hitem'" class="history no-print">
        <h4>{{ t('ai.history') }}</h4>
        <div v-if="!list.length" class="muted">{{ t('ai.empty') }}</div>
        <div v-for="r in list" :key="r.id" :class="['hitem', { active: current?.id === r.id }]" @click="open(r.id)">
          <div>
            <el-tag v-if="r.kind && r.kind !== 'manual'" size="small" type="primary" effect="plain">{{ t(`rs.kind.${r.kind}`) }}</el-tag>
            <b>{{ r.start === r.end ? r.start.slice(5) : `${r.start.slice(5)} ~ ${r.end.slice(5)}` }}</b> · {{ teamLabel(r.team_id) }}
          </div>
          <div class="muted small">
            <el-tag :type="statusType[r.status]" size="small">{{ t(`ai.st.${r.status}`) }}</el-tag>
            {{ fmtFull(r.created_at) }} · {{ LANGS.find((l) => l.code === r.lang)?.label || r.lang }}
          </div>
        </div>
      </aside>

      <section class="report">
        <template v-if="current">
          <div class="rhead">
            <div>
              <b>{{ current.start }} ~ {{ current.end }} · {{ teamLabel(current.team_id) }}</b>
              <div class="muted small">
                {{ by(current) }} · {{ fmtFull(current.created_at) }} · <code>{{ current.model }}</code>
                <template v-if="current.usage?.prompt_tokens"> · {{ t('ai.tokens', { i: current.usage.prompt_tokens, o: current.usage.completion_tokens }) }}</template>
              </div>
              <div v-if="current.feishu_status" :class="['small', current.feishu_status === 'sent' ? 'fs-ok' : 'fs-bad']">
                {{ current.feishu_status === 'sent' ? t('rs.fsSent') : t('rs.fsFailed', { x: current.feishu_status }) }}
              </div>
            </div>
            <div v-if="current.status === 'done'" class="no-print btns">
              <el-button v-if="htmlId" size="small" @click="downloadHtml">{{ t('ai.downloadHtml') }}</el-button>
              <el-button v-else size="small" @click="downloadMd">{{ t('ai.download') }}</el-button>
              <el-button size="small" :disabled="!!htmlId && !reportHtml" @click="printReport">{{ t('ai.print') }}</el-button>
              <el-button v-if="auth.isAdmin" size="small" :loading="resending" @click="resendFeishu">{{ t('rs.resend') }}</el-button>
            </div>
          </div>

          <div v-if="htmlId" class="html-preview" v-loading="!reportHtml && !htmlFailed">
            <iframe v-if="reportHtml" sandbox="" :title="t('ai.title')" :srcdoc="reportHtml" />
            <el-alert v-if="htmlFailed" type="error" :title="t('ai.previewFailed')" :closable="false" />
          </div>
          <div v-else class="legacy-preview">
            <el-alert v-if="['pending', 'running'].includes(current.status)" type="info" :closable="false" show-icon :title="t('ai.running')" class="mb" />
            <el-alert v-if="current.status === 'failed'" type="error" :closable="false" show-icon :title="t('ai.failed')" :description="current.error ? translateError(current.error, locale, t) : undefined" class="mb">
            </el-alert>
            <el-button v-if="current.status === 'failed'" class="mb no-print" @click="retry">{{ t('ai.retry') }}</el-button>

            <!-- eslint-disable-next-line vue/no-v-html  已用 DOMPurify 清洗 -->
            <article v-if="html" class="md" v-html="html" />

            <el-collapse v-if="current.stats" class="mt">
              <el-collapse-item :title="t('ai.stats')" name="s">
                <p class="muted small">{{ t('ai.note') }}</p>
                <h4>{{ t('ai.teams') }}</h4>
                <el-table :data="current.stats.teams" size="small" border>
                  <el-table-column prop="team" :label="t('ai.col.team')" width="110" fixed />
                  <el-table-column prop="tasks" :label="t('ai.col.tasks')" width="70" />
                  <el-table-column :label="t('ai.col.done')" width="70"><template #default="{ row }">{{ row.by_status.done }}</template></el-table-column>
                  <el-table-column :label="t('ai.col.open')" width="80"><template #default="{ row }">{{ row.by_status.not_started + row.by_status.in_progress }}</template></el-table-column>
                  <el-table-column prop="handovers_out" :label="t('ai.col.hoOut')" width="70" />
                  <el-table-column prop="handovers_in" :label="t('ai.col.hoIn')" width="70" />
                  <el-table-column prop="open_overdue" :label="t('ai.col.overdue')" width="90" />
                  <el-table-column :label="t('ai.col.avgH')" width="90"><template #default="{ row }">{{ fmtNum(row.avg_task_hours_done) }}</template></el-table-column>
                  <el-table-column prop="tasks_without_workers" :label="t('ai.col.noWorkers')" width="100" />
                  <el-table-column prop="members" :label="t('ai.col.members')" width="70" />
                  <el-table-column :label="t('ai.col.perMember')" min-width="170"><template #default="{ row }">{{ perMember(row.tasks_per_member) }}</template></el-table-column>
                  <el-table-column :label="t('ai.col.idle')" min-width="160"><template #default="{ row }">{{ row.members_present_but_no_tasks.join('、') }}</template></el-table-column>
                </el-table>
                <h4>{{ t('ai.people') }}</h4>
                <el-table :data="current.stats.people" size="small" border max-height="480">
                  <el-table-column prop="name" :label="t('ai.col.name')" width="140" fixed />
                  <el-table-column prop="team" :label="t('ai.col.team')" width="100" />
                  <el-table-column prop="scheduled_shifts" :label="t('ai.col.sched')" width="90" />
                  <el-table-column prop="present_shifts" :label="t('ai.col.present')" width="90" />
                  <el-table-column prop="leave" :label="t('ai.col.leave')" width="65" />
                  <el-table-column prop="sick" :label="t('ai.col.sick')" width="65" />
                  <el-table-column prop="absent" :label="t('ai.col.absent')" width="65" />
                  <el-table-column prop="cover_shifts_for_other_teams" :label="t('ai.col.cover')" width="65" />
                  <el-table-column prop="tasks" :label="t('ai.col.tasks')" width="65" />
                  <el-table-column prop="done" :label="t('ai.col.done')" width="65" />
                  <el-table-column prop="open" :label="t('ai.col.open')" width="75" />
                  <el-table-column prop="handed_over" :label="t('ai.col.ho')" width="75" />
                  <el-table-column prop="task_hours" :label="t('ai.col.hours')" width="70" />
                  <el-table-column :label="t('ai.col.hps')" width="90"><template #default="{ row }">{{ fmtNum(row.hours_per_present_shift) }}</template></el-table-column>
                  <el-table-column prop="open_overdue" :label="t('ai.col.overdue')" width="90" />
                </el-table>
              </el-collapse-item>
            </el-collapse>
          </div>
        </template>
      </section>
    </div>
  </div>
</template>

<style scoped>
.mb { margin-bottom: 12px; }
.mt { margin-top: 16px; }
.form { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
.cols { display: grid; grid-template-columns: 240px 1fr; gap: 16px; align-items: start; }
@media (max-width: 900px) { .cols { grid-template-columns: 1fr; } }
.history { background: var(--el-bg-color); border-radius: 8px; padding: 8px 12px; }
.history h4 { margin: 4px 0 8px; }
.hitem { padding: 8px; border-radius: 6px; cursor: pointer; border-bottom: 1px solid var(--line-soft); font-size: 13px; }
.hitem:hover { background: var(--el-fill-color-light); }
.hitem.active { background: var(--el-color-primary-light-9); }
.report { background: var(--el-bg-color); border-radius: 8px; padding: 16px; min-width: 0; }
.report { height: calc(max(80vh, 600px) + 112px); display: flex; flex-direction: column; }
.html-preview, .legacy-preview { flex: 1; min-height: 0; }
.html-preview iframe { display: block; width: 100%; height: 80vh; min-height: 600px; border: 0; }
.legacy-preview { overflow: auto; scrollbar-gutter: stable; }
.rhead { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; min-height: 72px; margin-bottom: 8px; flex-wrap: wrap; }
.btns { display: flex; gap: 6px; flex-wrap: wrap; }
.btns .el-button + .el-button { margin-left: 0; }
.fs-ok { color: var(--el-color-success); }
.fs-bad { color: var(--el-color-danger); }
.hitem .el-tag { margin-right: 4px; }
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; }
code { background: var(--el-color-info-light-9); padding: 1px 4px; border-radius: 3px; }
.md { line-height: 1.7; font-size: 14px; overflow-x: auto; }
.md :deep(h1), .md :deep(h2) { font-size: 18px; margin: 18px 0 8px; border-bottom: 1px solid var(--el-border-color-lighter); padding-bottom: 4px; }
.md :deep(h3) { font-size: 15px; margin: 14px 0 6px; }
.md :deep(table) { border-collapse: collapse; margin: 8px 0; font-size: 13px; }
.md :deep(th), .md :deep(td) { border: 1px solid var(--el-border-color); padding: 4px 8px; text-align: left; }
.md :deep(th) { background: var(--el-fill-color-light); }
.md :deep(ul), .md :deep(ol) { padding-left: 22px; }
@media print {
  .no-print { display: none !important; }
  .cols { grid-template-columns: 1fr; }
  .report { height: auto; }
  .legacy-preview { overflow: visible; }
}
</style>
