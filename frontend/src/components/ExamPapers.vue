<script setup>
// 考试管理：列表；点开看进度、名单、试卷
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCheckbox, ElDialog, ElDrawer, ElMessage, ElMessageBox, ElSwitch, ElTabPane, ElTabs, ElTag } from 'element-plus'
import dayjs from 'dayjs'
import api, { download } from '../api'
import { onNetworkRecovery } from '../net'
import { useAuth } from '../stores/auth'
import { PAPER_TAG, PERSON_TAG, SCORE_TAG, range, scoreKey, shuffled, triText } from '../examTime'
import ExamKeyDialog from './ExamKeyDialog.vue'
import ExamPaperEditor from './ExamPaperEditor.vue'
import ExamPeople from './ExamPeople.vue'
import ExamPersonResult from './ExamPersonResult.vue'
import ExamReview from './ExamReview.vue'
import { confirmBox } from '../confirm'

const { t, locale } = useI18n(), auth = useAuth()
const rows = ref([]), loaded = ref(false), editor = ref(false), editing = ref(null), open = ref(false), d = ref(null), tab = ref('progress'), busy = ref(false)
const adding = ref(false), groups = ref([]), more = ref([])
const tri = (v) => triText(v, locale.value)
const at = (v) => (v ? dayjs(v).format('MM-DD HH:mm') : '—')
const live = (p) => ['scheduled', 'open'].includes(p.status)
// 隐藏：只在这个列表里收起，考生和成绩不受影响
const showHidden = ref(false)
const hiddenCount = computed(() => rows.value.filter((p) => p.hidden).length)
const shown = computed(() => rows.value.filter((p) => showHidden.value || !p.hidden))
async function load() { rows.value = (await api.get('/exams/papers')).data; loaded.value = true }
// 列表里的人数跟着一起更新
function sync(x) { d.value = x; const i = rows.value.findIndex((r) => r.id === x.id); if (i >= 0) rows.value[i] = { ...rows.value[i], status: x.status, people: x.people, revision: x.revision, pending: x.pending, hidden: x.hidden } }
// 成绩：发布后才有
const res = ref(null), review = ref(), person = ref(null), personOpen = ref(false), keyItem = ref(null), keyOpen = ref(false)
const scoreOf = computed(() => new Map((res.value?.people || []).map((p) => [p.worker_id, p])))
const statOf = computed(() => new Map((res.value?.items || []).map((i) => [i.id, i])))
const retryable = computed(() => d.value?.can.grade && d.value.status === 'closed' && ai.value?.on !== false && (res.value?.people || []).some((p) => ['failed', 'outdated'].includes(p.comment_status)))
const rate = (s) => { const n = s.correct + s.wrong; return n ? Math.floor((s.correct * 100) / n) + '%' : '—' }
function openPerson(w) { person.value = w.worker_id; personOpen.value = true }
function openKey(i) { keyItem.value = i; keyOpen.value = true }
async function rekeyed(x) { sync(x); res.value = (await api.get(`/exams/papers/${x.id}/results`)).data; review.value?.load() }
async function retry() { const n = (await api.post(`/exams/papers/${d.value.id}/comments/retry`, {})).data.queued; ElMessage.success(t('exam.cmtQueued') + ` (${n})`); detail(d.value.id) }
const xlsx = () => download(`/exams/papers/${d.value.id}/results.xlsx`, { lang: locale.value }, 'exam-results.xlsx')
// AI 评语总开关：只有系统管理员
const ai = ref(null)
async function loadAi() { if (auth.isAdmin) { const x = (await api.get('/exams/settings', { silent: true })).data; ai.value = { on: x.ai_comments, configured: x.configured } } }
async function setAi(v) { try { await api.put('/exams/settings', { ai_comments: v }); ai.value.on = v } catch { /* 已提示 */ } }
async function detail(id) {
  const [a, b] = await Promise.all([api.get(`/exams/papers/${id}`), api.get(`/exams/papers/${id}/results`)])
  res.value = b.data
  sync(a.data)
}
function create() { editing.value = null; editor.value = true }
async function view(p) {
  if (p.status === 'draft') { editing.value = (await api.get(`/exams/papers/${p.id}`)).data; editor.value = true; return }
  await detail(p.id)
  tab.value = p.pending && p.can.grade ? 'review' : 'progress'
  open.value = true
}
async function hide(p, hidden) {
  try {
    if (hidden) {
      // 列表可能是旧的，名称、状态和待复核数都取最新的
      p = (await api.get(`/exams/papers/${p.id}`)).data
      const n = tri(p.title)
      if (live(p)) {
        await confirmBox(t('exam.hideLive', { n }), t('exam.hide'), { type: 'warning', confirmButtonText: t('exam.opened'), lockScroll: false })
        return await view(p)
      }
      const text = p.status === 'draft' ? t('exam.hideDraft', { n }) : t('exam.hideConfirm', { n }) + (p.pending ? ' ' + t('exam.hidePending', { n: p.pending }) : '')
      await confirmBox(text, t('exam.hide'), { type: 'warning', confirmButtonText: t('exam.hide'), lockScroll: false })
    }
    const r = (await api.put(`/exams/papers/${p.id}/hidden`, { hidden, revision: p.revision })).data
    rows.value = rows.value.map((x) => (x.id === r.id ? { ...x, title: r.title, status: r.status, people: r.people, revision: r.revision, pending: r.pending, hidden: r.hidden } : x))
    ElMessage.success(t(hidden ? 'exam.hideDone' : 'exam.unhideDone'))
  } catch (e) { if (e !== 'cancel' && e !== 'close') load().catch(() => {}) /* 错误已提示，换成最新的 */ }
}
async function close() {
  try { await confirmBox(t('exam.closeConfirm'), t('exam.closeEarly'), { type: 'warning', lockScroll: false }) } catch { return }
  d.value = (await api.post(`/exams/papers/${d.value.id}/close`, { revision: d.value.revision })).data
  load()
}
const saving = ref(false)
async function setShow(v) {
  saving.value = true
  try { sync((await api.put(`/exams/papers/${d.value.id}/show-answers`, { show: v, revision: d.value.revision })).data) } catch { /* 已提示 */ detail(d.value.id) } finally { saving.value = false }
}
async function openAdd() { groups.value = (await api.get('/exams/papers/people')).data.teams; more.value = []; adding.value = true }
async function add() {
  busy.value = true
  try {
    const r = (await api.post(`/exams/papers/${d.value.id}/people`, { worker_ids: more.value })).data
    d.value = r
    if (r.skipped?.length) ElMessage.warning(t('exam.skipped', { n: r.skipped.map((s) => s.name).join(', ') }))
    adding.value = false
    load()
  } catch { /* 已提示 */ } finally { busy.value = false }
}
async function withdraw(w) {
  let reason
  try { reason = (await ElMessageBox.prompt(t('exam.withdrawReason', { n: w.name }), t('exam.withdraw'), { inputValidator: (v) => !!v?.trim(), inputErrorMessage: ' ', lockScroll: false })).value } catch { return }
  await api.delete(`/exams/papers/${d.value.id}/people/${w.worker_id}`, { params: { reason } })
  await detail(d.value.id)
  load()
}
let timer
onMounted(() => { load(); loadAi(); timer = setInterval(() => { if (!document.hidden && open.value && live(d.value)) detail(d.value.id) }, 30_000) }) // 只有开着进度时才刷新
onUnmounted(() => clearInterval(timer))
watch(() => auth.dept, () => { open.value = false; load() })
onNetworkRecovery(load)
</script>

<template>
  <div v-rove="'.xl-btns button'" class="exam-papers">
    <div class="toolbar"><el-button v-if="auth.can('exam.assign')" type="primary" @click="create">+ {{ t('exam.newPaper') }}</el-button><el-button @click="load">{{ t('exam.refresh') }}</el-button><el-checkbox v-model="showHidden" class="xl-hid">{{ t('exam.showHidden', { n: hiddenCount }) }}</el-checkbox><label v-if="ai" class="xl-ai"><el-switch :model-value="ai.on" @change="setAi" /> {{ t(ai.configured ? 'exam.aiSwitch' : 'exam.aiMissing') }}</label></div>
    <p v-if="loaded && !shown.length" class="xl-muted">{{ t(rows.length ? 'exam.allHidden' : 'exam.papersNone') }}</p>
    <article v-for="p in shown" :key="p.id" class="xl-card">
      <div class="xl-main"><div class="xl-head"><b>{{ tri(p.title) }}</b><el-tag size="small" :type="PAPER_TAG[p.status]">{{ t('exam.paperStatus.' + p.status) }}</el-tag><el-tag v-if="p.hidden" size="small" type="info" effect="plain">{{ t('exam.hiddenTag') }}</el-tag><el-tag v-if="p.pending && !p.hidden" size="small" type="warning">{{ t('exam.pendingN', { n: p.pending }) }}</el-tag></div>
        <div class="xl-muted">{{ range(p.opens_at, p.closes_at) }} · {{ t('exam.paperFacts', { n: p.item_count, m: p.duration_min, p: p.pass_percent }) }}</div>
        <div v-if="p.status !== 'draft'" class="xl-muted">{{ t('exam.peopleN', { n: p.people.total }) }} · {{ ['submitted', 'in_progress', 'assigned', 'absent'].filter((k) => p.people[k]).map((k) => t('exam.person.' + k) + ' ' + p.people[k]).join(' · ') }}</div></div>
      <div class="xl-btns"><el-button type="primary" plain @click="view(p)">{{ t(p.status === 'draft' ? 'common.edit' : 'exam.opened') }}</el-button><el-button v-if="p.can.assign" @click="hide(p, !p.hidden)">{{ t(p.hidden ? 'exam.unhide' : 'exam.hide') }}</el-button></div>
    </article>

    <el-drawer v-model="open" :title="tri(d?.title)" size="min(760px,100vw)" append-to-body>
      <template v-if="d">
        <div class="xl-head"><el-tag :type="PAPER_TAG[d.status]">{{ t('exam.paperStatus.' + d.status) }}</el-tag><span class="xl-muted">{{ range(d.opens_at, d.closes_at) }}</span></div>
        <p class="xl-muted">{{ t('exam.paperFacts', { n: d.item_count, m: d.duration_min, p: d.pass_percent }) }} · {{ t('exam.langsAll', { l: d.langs.map((l) => t('exam.langs.' + l)).join(', ') }) }}</p>
        <div class="toolbar"><el-button @click="detail(d.id)">{{ t('exam.refresh') }}</el-button><el-button @click="xlsx">{{ t('exam.exportBtn') }}</el-button><el-button v-if="retryable" @click="retry">{{ t('exam.cmtRetryAll') }}</el-button><template v-if="live(d) && d.can.assign"><el-button @click="openAdd">{{ t('exam.addPeople') }}</el-button><el-button type="danger" plain @click="close">{{ t('exam.closeEarly') }}</el-button></template></div>
        <label class="xl-ai xl-show"><el-switch :model-value="d.show_answers" :disabled="!d.can.assign" :loading="saving" @change="setShow" /> {{ t('exam.showAnswers') }}</label>
        <p v-if="res?.summary.submitted" class="xl-sum">{{ t('exam.sumLine', { a: res.summary.average ?? '—', p: res.summary.passed, f: res.summary.failed, u: res.summary.undecided }) }}</p>
        <el-tabs v-model="tab"><el-tab-pane name="progress" :label="`${t('exam.progress')} (${d.people.submitted}/${d.people.total})`" /><el-tab-pane v-if="d.can.grade" name="review" :label="`${t('exam.review')} (${d.pending})`" /><el-tab-pane name="paper" :label="`${t('exam.paper')} (${d.items.length})`" /></el-tabs>
        <div v-if="tab === 'progress'" v-rove>
          <div v-for="w in d.people_list" :key="w.worker_id" class="xl-person">
            <div class="xl-main"><b>{{ $pn(w.name) }}</b> <span class="xl-muted">{{ tri(w.team) }}</span>
              <div class="xl-muted">{{ w.status === 'withdrawn' ? w.withdraw_reason : w.started_at ? `${t('exam.startedAt')} ${at(w.started_at)} · ${t('exam.answeredCol')} ${w.answered}/${d.item_count}` + (w.submitted_at ? ` · ${t('exam.submittedAt')} ${at(w.submitted_at)}${w.submit_kind === 'auto' ? ' (' + t('exam.autoSubmit') + ')' : ''}` : '') : '—' }}</div></div>
            <template v-if="scoreOf.get(w.worker_id)?.score"><b class="xl-pct">{{ scoreOf.get(w.worker_id).score.percent }}%</b><el-tag size="small" :type="SCORE_TAG[scoreKey(scoreOf.get(w.worker_id).score)]">{{ t('exam.scoreState.' + scoreKey(scoreOf.get(w.worker_id).score)) }}</el-tag><el-button link type="primary" @click="openPerson(w)">{{ t('exam.view') }}</el-button></template>
            <el-tag v-else size="small" :type="PERSON_TAG[w.status]">{{ t('exam.person.' + w.status) }}</el-tag>
            <el-button v-if="live(d) && d.can.assign && w.status === 'assigned'" link type="danger" @click="withdraw(w)">{{ t('exam.withdraw') }}</el-button>
          </div>
        </div>
        <exam-review v-else-if="tab === 'review'" ref="review" :paper-id="d.id" @changed="detail(d.id)" />
        <template v-else>
        <p class="xl-muted">{{ t('exam.shuffleFacts.' + shuffled(d)) }} {{ shuffled(d) === 'none' ? '' : t('exam.paperOrder') }}</p>
        <ol v-rove class="xl-paper">
          <li v-for="it in d.items" :key="it.question_id"><b>{{ it.code }}</b> {{ tri(it.stem) }} <el-tag v-if="it.override" size="small" type="warning">{{ t('exam.override.' + it.override) }}</el-tag><img v-if="it.image_url" :src="it.image_url" alt="" loading="lazy" />
            <div v-for="o in it.options" :key="o.key" :class="['xl-muted', { ok: d.can.answers && [it.answer].flat().includes(o.key) }]">{{ o.key }}. {{ tri(o) }}</div>
            <div v-if="d.can.answers && !it.options.length" class="xl-muted ok">{{ t('exam.rightAnswer') }}: {{ it.type === 'tf' ? t(it.answer ? 'exam.yes' : 'exam.no') : it.answer.map((g) => g.join(' / ')).join(' | ') }}</div>
            <div v-if="it.override_reason" class="xl-muted">{{ it.override_reason }}</div>
            <div class="xl-stat"><span v-if="statOf.get(it.id)" class="xl-muted">{{ t('exam.rateOf', { r: rate(statOf.get(it.id)) }) }}</span><el-button v-if="d.can.grade" link type="primary" @click="openKey(it)">{{ t('exam.fixKey') }}</el-button></div></li>
        </ol>
        </template>
      </template>
    </el-drawer>
    <el-dialog v-model="adding" data-enter="cancel" :title="t('exam.addPeople')" width="min(640px,96vw)" append-to-body>
      <div class="xl-add"><exam-people v-model:workers="more" :groups="groups" only-people :exclude="d?.people_list.filter((w) => w.status !== 'withdrawn').map((w) => w.worker_id)" /></div>
      <template #footer><el-button @click="adding = false">{{ t('common.cancel') }}</el-button><el-button type="primary" :disabled="!more.length" :loading="busy" @click="add">{{ t('exam.addPeople') }} ({{ more.length }})</el-button></template>
    </el-dialog>
    <exam-person-result v-model="personOpen" :paper="d" :worker-id="person" :closed="d?.status === 'closed'" @changed="detail(d.id)" />
    <exam-key-dialog v-model="keyOpen" :paper="d" :item="keyItem" @saved="rekeyed" />
    <exam-paper-editor v-model="editor" :paper="editing" @saved="load" />
  </div>
</template>

<style scoped>
.exam-papers { display: grid; gap: 10px; }
.xl-card { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; border: 1px solid var(--el-border-color); border-radius: 8px; padding: 12px 14px; background: var(--el-bg-color); }
.xl-main { flex: 1 1 260px; min-width: 0; overflow-wrap: anywhere; }
.xl-head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.xl-muted { color: var(--el-text-color-regular); font-size: 13px; line-height: 1.6; }
.xl-btns { display: flex; gap: 8px; } .xl-btns .el-button { margin: 0; }
.xl-person { display: flex; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid var(--el-border-color-lighter); }
.xl-person .xl-main { flex-basis: 0; }
@media (max-width: 600px) { .xl-person { flex-wrap: wrap; } .xl-person .xl-main { flex-basis: 100%; } }
.xl-pct { font-variant-numeric: tabular-nums; }
.xl-sum { margin: 4px 0; }
.xl-ai { display: inline-flex; align-items: center; gap: 8px; font-size: 14px; }
.toolbar .xl-hid { margin: 0; font-variant-numeric: tabular-nums; }
.xl-show { display: flex; margin-bottom: 8px; }
.xl-stat { display: flex; align-items: center; gap: 12px; min-height: 24px; }
.xl-muted.ok { color: var(--el-color-success-dark-2); font-weight: 600; }
.xl-paper { padding-left: 22px; } .xl-paper li { margin-bottom: 14px; line-height: 1.5; }
.xl-paper img { display: block; max-width: 100%; max-height: 220px; margin: 6px 0; background: var(--image-bg); }
.xl-add { height: min(460px, calc(100dvh - 240px)); overflow-y: auto; }
</style>
