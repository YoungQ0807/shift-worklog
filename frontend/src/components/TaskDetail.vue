<script setup>
// 任务详情抽屉：内容、状态操作、人员、时间、图片、班次日志、修改记录
import { computed, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import {
  ElAlert, ElButton, ElCollapse, ElCollapseItem, ElDescriptions,
  ElDescriptionsItem, ElDialog, ElDrawer, ElIcon, ElInput,
  ElMessage, ElMessageBox, ElSkeleton, ElTag, ElTimeline,
  ElTimelineItem,
} from 'element-plus'
import { Loading } from '@element-plus/icons-vue'
import api from '../api'
import { onNetworkRecovery } from '../net'
import { localName, localText } from '../i18n'
import { fmtFull, isNarrow, STATUS_TYPE } from '../format'
import { preparePhotos } from '../photo'
import { useAuth } from '../stores/auth'
import { useOutbox } from '../stores/outbox'
import { translateError } from '../apiErrors'
import PhotoPicker from './PhotoPicker.vue'
import ShiftTag from './ShiftTag.vue'
import TaskForm from './TaskForm.vue'
import TaskPhotos from './TaskPhotos.vue'
import HandoverDialog from './HandoverDialog.vue'
import SegmentDialog from './SegmentDialog.vue'
import TransText from './TransText.vue'
import TaskLogs from './TaskLogs.vue'
import TranslationEditor from './TranslationEditor.vue'

const props = defineProps({ taskId: { type: Number, default: null } })
const visible = defineModel({ type: Boolean })
const emit = defineEmits(['changed'])
const { t, te, locale } = useI18n()
const auth = useAuth()
const outbox = useOutbox()
const router = useRouter()

const currentId = ref(null) // 可以在移交链上前后跳转
const task = ref(null)
const parts = ref(null)
const hoOpen = ref(false)
const trOpen = ref(false)
const retranslating = ref(false)

// 翻译在后台进行：待翻译时每 3 秒刷新一次，最多 1 分钟
let pollTimer = null
let pollCount = 0
function schedulePoll() {
  clearTimeout(pollTimer)
  if (!visible.value || task.value?.translation_status !== 'pending' || pollCount >= 20) return
  pollTimer = setTimeout(async () => {
    pollCount++
    const id = currentId.value
    const fresh = (await api.get(`/tasks/${id}`)).data
    if (id === currentId.value) task.value = overlay(fresh)
    if (fresh.translation_status !== 'pending') emit('changed') // 翻译好了，让列表也刷新
    schedulePoll()
  }, 3000)
}
watch(() => task.value?.translation_status, () => schedulePoll())
watch(visible, (v) => !v && clearTimeout(pollTimer))
onUnmounted(() => clearTimeout(pollTimer))

async function retranslate() {
  retranslating.value = true
  try {
    task.value = (await api.post(`/tasks/${task.value.id}/retranslate`)).data
    emit('changed')
  } finally {
    retranslating.value = false
  }
}
const history = ref([])
const showHistory = ref(false)
const editOpen = ref(false)
const busy = ref(false)

// 离线时点了开始 / 完成、还没同步的：先按点的状态显示，标「待同步」
function overlay(tk) {
  const p = tk && outbox.pendingStatus(tk.id)
  return p && p !== tk.status ? { ...tk, status: p, pendingSync: true } : tk
}
async function load() {
  const id = currentId.value
  if (!id) return
  const [fresh, chain] = await Promise.all([
    api.get(`/tasks/${id}`),
    api.get(`/tasks/${id}/segments`, { silent: true }).catch(() => null),
  ])
  if (id !== currentId.value) return
  task.value = overlay(fresh.data)
  parts.value = chain?.data ?? null
  if (showHistory.value) await loadHistory()
}
// 「各段」里修改一段（起止时间、人员、每个人单独设的时间）
const segEdit = ref(null)
const segOpen = ref(false)
function editSegment(part) {
  segEdit.value = part
  segOpen.value = true
}
async function segmentSaved(data) {
  parts.value = data
  await load()
  emit('changed')
}
const hm = (iso) => (iso ? fmtFull(iso).slice(5) : '')
const periodText = (ps) => ps.map((p) => `${hm(p.start_at)}–${p.end_at ? hm(p.end_at).slice(-5) : t('seg.toEnd')}`).join(', ')

async function loadHistory() {
  history.value = (await api.get(`/tasks/${currentId.value}/history`)).data
}
watch(() => [visible.value, props.taskId], ([v]) => {
  if (v) goTo(props.taskId)
}, { immediate: true })

function goTo(id) {
  currentId.value = id
  pollCount = 0
  task.value = null
  parts.value = null
  history.value = []
  showHistory.value = false
  load()
}
onNetworkRecovery(() => visible.value && load())
watch(showHistory, (v) => v && loadHistory())

const leftover = computed(() => task.value && localText(task.value.leftover, task.value.leftover_source_lang))

async function changed() {
  await load()
  emit('changed')
}

// 点「完成」：弹出确认窗口，可以顺手写一条班次日志（选填）。写了就先存日志（自动翻译、导出里有），再改成已完成
const doneOpen = ref(false)
const doneLog = ref('')
function askDone() {
  doneLog.value = ''
  doneOpen.value = true
}
async function confirmDone() {
  const text = doneLog.value.trim()
  busy.value = true
  try {
    if (text && task.value.perms?.log) {
      const log = await outbox.submitLog(task.value, text, locale.value)
      if (!log) ElMessage.warning({ message: t(outbox.queuedMsg()), duration: 5000 })
    }
  } catch (err) {
    const d = err.response?.data?.detail
    ElMessage.error(typeof d === 'string' ? translateError(d, locale.value, t) : t('common.requestFailed'))
    busy.value = false
    return // 日志没存上：不关窗口，写的字还在
  }
  busy.value = false
  doneOpen.value = false
  await setStatus('done')
}

async function setStatus(status) {
  busy.value = true
  try {
    const res = await outbox.submitStatus(task.value, status)
    if (res) {
      await changed()
    } else { // 断网：存在手机上，联网后自动提交
      task.value = { ...task.value, status, pendingSync: true }
      ElMessage.warning({ message: t(outbox.queuedMsg('outbox.statusSaved')), duration: 5000 })
      emit('changed')
    }
  } catch (err) {
    const d = err.response?.data?.detail
    ElMessage.error(typeof d === 'string' ? translateError(d, locale.value, t) : t('common.requestFailed'))
    await load()
  } finally {
    busy.value = false
  }
}
// 发件箱同步完了 → 重新读一次
watch(() => outbox.lastSyncedTaskIds.length, () => visible.value && task.value && load())

async function addPhotos(files) {
  busy.value = true
  try {
    const ok = await outbox.submitPhotos(task.value.id, await preparePhotos(files))
    if (ok) await changed()
    else ElMessage.warning({ message: t(outbox.queuedMsg()), duration: 5000 })
  } catch (err) {
    const d = err.response?.data?.detail
    ElMessage.error(typeof d === 'string' ? translateError(d, locale.value, t) : t('common.requestFailed'))
  } finally {
    busy.value = false
  }
}

async function discard() {
  const { value } = await ElMessageBox.prompt(t('ho.discardReason'), t('ho.discard'), {
    inputType: 'textarea', inputPlaceholder: t('ho.discardPh'), confirmButtonClass: 'el-button--danger',
    inputValidator: (v) => !!v?.trim() || t('ho.discardPh'),
  })
  await api.post(`/tasks/${task.value.id}/discard`, { reason: value.trim(), lang: locale.value })
  await changed()
}

// 转成项目（用户 2026-12-01）：这条任务（连同移交链）成为新项目的第一个子项目，然后去项目页加别的子项目
async function toProject() {
  const tk = task.value
  const name = localText(tk.content, tk.source_lang).text.replace(/\s+/g, ' ').trim().slice(0, 200)
  const { value } = await ElMessageBox.prompt(t('proj.fromTaskHint'), t('proj.fromTask'), {
    inputValue: name, inputPlaceholder: t('proj.name'), confirmButtonText: t('proj.fromTask'),
    inputValidator: (v) => (!!v?.trim() && v.trim().length <= 200) || t('proj.nameRule'),
    customClass: 'to-project-box',
  })
  const { data } = await api.post(`/projects/from-task/${tk.id}`, { name: value.trim(), lang: locale.value })
  ElMessage.success(t('proj.fromTaskDone'))
  emit('changed')
  visible.value = false
  router.push({ path: '/projects', query: { open: data.id } })
}
function openProject(id) {
  visible.value = false
  router.push({ path: '/projects', query: { open: id } })
}

async function deletePhoto(p) {
  await ElMessageBox.confirm(t('photo.confirmRemove'), { type: 'warning' })
  await api.delete(`/attachments/${p.id}`)
  await changed()
}

// 修改记录：状态变更只显示状态那一行（附带的时间、确认人等字段仍在留痕里），语言标记字段不显示
const shownHistory = computed(() => history.value.filter((h) => {
  if (['source_lang', 'leftover_source_lang'].includes(h.field)) return false
  if (h.action === 'status') return h.field === 'status'
  if (h.action === 'handover') return ['to_team', 'end_at'].includes(h.field)
  if (h.action === 'discard') return /^discard_reason_(zh|sr|en)$/.test(h.field)
  return true
}))
const teamLabel = (id) => auth.teamLabel(Number(id))

function parse(v) {
  if (v == null) return null
  try { return JSON.parse(v) } catch { return v }
}
function fieldLabel(f) {
  const m = /^(content|leftover|discard_reason)_(zh|sr|en)$/.exec(f)
  if (m) return `${t('tr.fields.' + m[1])} (${m[2]})`
  if (f === 'kind') return t('task.kind') // 审计字段表里的 kind 是巡查的「周期」，任务这里是任务类型
  return te(`log.field.${f}`) ? t(`log.field.${f}`) : f
}
function fmtVal(f, v) {
  v = parse(v)
  if (v == null || v === '') return '∅'
  if (Array.isArray(v)) return v.join('、') || '∅'
  if (['start_at', 'end_at', 'chain_started_at', 'visible_from'].includes(f)) return fmtFull(String(v).replace(' ', 'T'))
  if (f === 'team_id' || f === 'origin_team_id') return teamLabel(v)
  if (f === 'project_id') return `📁 #${v}`
  // 每人单独的时间：「名字: 12-01 08:00-12:00, 12-01 13:00-…」；* = 整段，… = 到结束
  if (f === 'work_periods') return String(v).replace(/: \*$/, `: ${t('seg.full')}`).replace(/-…/g, `–${t('seg.toEnd')}`)
  if (f === 'shift_kind') return t('shift.' + v)
  if (f === 'plan_auto') return t('common.' + (v ? 'yes' : 'no'))
  if (f === 'kind') return te('task.kinds.' + v) ? t('task.kinds.' + v) : String(v)
  const str = String(v)
  return str.length > 60 ? str.slice(0, 60) + '…' : str
}
function histText(h) {
  if (h.action === 'attach' || h.action === 'detach') return h.new_value || h.old_value
  if (h.action === 'create') return ''
  if (h.action === 'handover' && h.field === 'to_team') return `→ ${teamLabel(h.new_value)}`
  if (h.action === 'discard') return parse(h.new_value)
  if (h.action === 'translate') {
    const v = parse(h.new_value) || {}
    return `${fieldLabel(h.field + '_' + locale.value)}: ${fmtVal('', v[h.field + '_' + locale.value])}`
  }
  if (h.action === 'retranslate') return ''
  if (h.action === 'log') return fmtVal('', h.new_value)
  if (h.action === 'log_delete') return fmtVal('', h.old_value)
  if (h.action === 'receive') {
    const v = parse(h.new_value) || {}
    return `${teamLabel(v.from_team_id)} → ${teamLabel(v.to_team_id)}${v.note ? ' · ' + v.note : ''}`
  }
  if (h.field === 'status') return `${t('status.' + h.old_value)} → ${t('status.' + h.new_value)}`
  return `${fieldLabel(h.field)}: ${fmtVal(h.field, h.old_value)} → ${fmtVal(h.field, h.new_value)}`
}
</script>

<template>
  <el-drawer v-model="visible" :size="isNarrow() ? '100%' : '560px'" :title="task ? `#${task.id}` : ''" append-to-body>
    <div v-if="task" class="detail">
      <div class="head">
        <el-tag :type="STATUS_TYPE[task.status]" effect="dark">{{ t(`status.${task.status}`) }}</el-tag>
        <span class="team">{{ auth.teamLabel(task.team_id) }}</span>
        <ShiftTag :kind="task.shift_kind" />
        <el-tag v-if="task.source_task_id != null" size="small" effect="plain">{{ t('ho.continued', { n: task.handover_count + 1 }) }}</el-tag>
        <span class="muted">{{ task.shift_date }}</span>
        <el-tag v-if="task.inspection_id" size="small" type="success" effect="plain">{{ t('insp.tag') }} · {{ task.inspection_name }}</el-tag>
        <el-tag v-if="task.equipment" size="small" type="info" effect="plain">⚙ {{ task.equipment.code }} {{ localText(task.equipment.name, task.equipment.source_lang).text }}</el-tag>
        <el-tag v-if="task.project" size="small" type="primary" effect="plain" class="proj-link" role="link" tabindex="0"
                @click="openProject(task.project.id)" @keydown.enter="openProject(task.project.id)">📁 {{ localText(task.project.name, task.project.source_lang).text }} · {{ task.project.done }}/{{ task.project.total }}</el-tag>
        <el-tag v-if="task.transferable === false" size="small" type="info" effect="plain">🔒 {{ t('task.notTransferable') }}</el-tag>
      </div>

      <div v-if="task.equipment" class="classification">
        <span v-if="task.equipment_part" class="classification-part" :title="localText(task.equipment_part).text">{{ t('parts.part') }}: {{ localText(task.equipment_part).text }}</span>
        <span v-if="task.equipment_part && task.fault_category" aria-hidden="true"> · </span>
        <span v-if="task.fault_category">{{ t('parts.fault') }}: {{ t('parts.categories.' + task.fault_category) }}</span>
        <el-tag v-if="task.classify_source === 'ai'" size="small" type="info" effect="plain">{{ t('parts.ai') }}</el-tag>
      </div>

      <el-alert v-if="task.overdue" type="error" :closable="false" show-icon class="mt"
                :title="`${t('overdue.badge')} · ${t('overdue.hours', { n: Math.floor(task.age_hours) })}${task.handover_count ? ' · ' + t('ho.times', { n: task.handover_count }) : ''}`" />
      <el-alert v-if="task.handover_in" type="info" :closable="false" class="mt"
                :title="`${t('ho.from', { team: teamLabel(task.handover_in.team_id) })} · ${$pn(task.handover_in.by_name)} · ${fmtFull(task.handover_in.at)}`">
        <el-button link type="primary" @click="goTo(task.handover_in.task_id)">{{ t('ho.viewSource') }} #{{ task.handover_in.task_id }}</el-button>
      </el-alert>
      <el-alert v-if="task.handover_out" type="warning" :closable="false" class="mt"
                :title="`${t('ho.toTeam', { team: teamLabel(task.handover_out.team_id) })} · ${$pn(task.handover_out.by_name)} · ${fmtFull(task.handover_out.at)}`">
        <div v-if="task.handover_out.note" class="pre">{{ task.handover_out.note }}</div>
        <el-button link type="primary" @click="goTo(task.handover_out.task_id)">{{ t('ho.viewTarget') }} #{{ task.handover_out.task_id }}</el-button>
      </el-alert>
      <el-alert v-if="task.status === 'discarded'" type="error" :closable="false" class="mt"
                :title="`${t('ho.discarded')} · ${$pn(task.discarded_by_name)} · ${fmtFull(task.discarded_at)}`">
        <b>{{ t('ho.discardReason') }}:</b>
        <TransText :tri="task.discard_reason" :src-lang="task.discard_reason_lang" field="discard_reason" :manual-fields="task.manual_fields" />
      </el-alert>

      <TransText class="content" :tri="task.content" :src-lang="task.source_lang" field="content" :manual-fields="task.manual_fields" />
      <div class="trbar small">
        <span v-if="task.translation_status === 'pending'" class="muted"><el-icon class="is-loading"><Loading /></el-icon> {{ t('tr.translating') }}</span>
        <span v-if="task.translation_status === 'failed'" class="err">{{ t('tr.failed') }}<template v-if="task.translation_error">: {{ task.translation_error }}</template></span>
        <el-button v-if="task.can_correct" link type="primary" size="small" @click="trOpen = true">{{ t('tr.correct') }}</el-button>
        <el-button v-if="task.translation_status !== 'done' && task.can_correct" link type="primary" size="small" :loading="retranslating" @click="retranslate">{{ t('tr.retry') }}</el-button>
      </div>

      <el-alert v-if="task.pendingSync" type="warning" :closable="false" class="mt" show-icon :title="t('outbox.pendingStatus')" />
      <div v-if="task.status === 'done' && !task.perms?.edit && !task.perms?.status" class="muted small mt">🔒 {{ t('task.doneLocked') }}</div>
      <div v-if="task.perms?.status || task.perms?.edit || task.perms?.handover || task.perms?.discard || task.perms?.project" class="actions">
        <template v-if="task.perms?.status">
        <el-button v-if="task.status === 'not_started'" type="warning" :loading="busy" @click="setStatus('in_progress')">{{ t('task.start_action') }}</el-button>
        <el-button v-if="['not_started', 'in_progress'].includes(task.status)" type="success" :loading="busy" @click="askDone">{{ t('task.done_action') }}</el-button>
        <el-button v-if="task.status === 'in_progress'" :loading="busy" @click="setStatus('not_started')">{{ t('task.undo_start') }}</el-button>
        <el-button v-if="task.status === 'done'" :loading="busy" @click="setStatus('in_progress')">{{ t('task.reopen') }}</el-button>
        </template>
        <el-button v-if="task.perms?.edit" @click="editOpen = true">{{ t('common.edit') }}</el-button>
        <el-button v-if="task.perms?.handover" type="primary" plain @click="hoOpen = true">{{ t('ho.handover') }}</el-button>
        <el-button v-if="task.perms?.discard" type="danger" plain @click="discard">{{ t('ho.discard') }}</el-button>
        <el-button v-if="task.perms?.project" plain @click="toProject">📁 {{ t('proj.fromTask') }}</el-button>
      </div>

      <el-descriptions :column="1" border size="small" class="meta">
        <el-descriptions-item :label="t('lead.title')">
          <el-tag v-if="task.lead" size="small" type="warning" class="wtag">★ {{ task.lead.name }}</el-tag>
          <span v-else class="muted">{{ t('lead.none') }}</span>
        </el-descriptions-item>
        <el-descriptions-item :label="t('lead.members')">
          <el-tag v-for="w in task.workers" :key="w.id" size="small" class="wtag">{{ w.name }}</el-tag>
          <span v-if="!task.workers.length" class="muted">{{ t('task.noWorkers') }}</span>
        </el-descriptions-item>
        <el-descriptions-item :label="t('task.start')">{{ fmtFull(task.start_at) }}</el-descriptions-item>
        <el-descriptions-item :label="t('task.end')">{{ fmtFull(task.end_at) }}</el-descriptions-item>
        <el-descriptions-item v-if="task.confirmed_by" :label="t('task.confirmedBy')">{{ $pn(task.confirmed_by_name) }} · {{ fmtFull(task.confirmed_at) }}</el-descriptions-item>
        <el-descriptions-item :label="t('task.publisher')">{{ $pn(task.created_by_name) }} · {{ fmtFull(task.recorded_at) }}</el-descriptions-item>
        <el-descriptions-item :label="t('task.updater')">{{ $pn(task.updated_by_name) }} · {{ fmtFull(task.updated_at) }}</el-descriptions-item>
        <el-descriptions-item v-if="leftover.text" :label="t('task.leftover')">
          <TransText :tri="task.leftover" :src-lang="task.leftover_source_lang" field="leftover" :manual-fields="task.manual_fields" />
        </el-descriptions-item>
      </el-descriptions>

      <h4>{{ t('photo.title') }} ({{ task.attachments.length }})</h4>
      <TaskPhotos :photos="task.attachments" :can-delete="(p) => p.can_delete" @delete="deletePhoto" />
      <PhotoPicker v-if="task.perms?.photo" class="mt" @pick="addPhotos" />

      <TaskLogs :task="task" />

      <section class="task-parts">
        <h4>{{ t('ho.parts') }} <small v-if="parts">{{ t('ho.totalHours', { n: parts.total_hours }) }}<template v-if="parts.total_person_hours !== parts.total_hours"> · {{ t('seg.totalPerson', { n: parts.total_person_hours }) }}</template></small></h4>
        <ol v-if="parts">
          <li v-for="part in parts.segments" :key="part.id">
            <div class="part-line">
              <span>{{ part.shift_date }}</span>
              <ShiftTag :kind="part.shift_kind" short />
              <b>{{ teamLabel(part.team_id) }}</b>
              <el-tag :type="STATUS_TYPE[part.status]" size="small">{{ t(`status.${part.status}`) }}</el-tag>
            </div>
            <div class="part-line">
              <span>{{ fmtFull(part.start_at) || '—' }} → {{ fmtFull(part.end_at) || '—' }}</span>
              <b>{{ part.hours == null ? '—' : t('ho.partHours', { n: part.hours }) }}</b>
              <span v-if="part.person_hours != null && part.workers.length > 1" class="muted">{{ t('seg.personHours', { n: part.person_hours }) }}</span>
              <el-button v-if="part.can_edit" class="part-edit" size="small" link type="primary" @click="editSegment(part)">{{ t('seg.edit') }}</el-button>
            </div>
            <div v-if="!part.workers.length" class="part-line muted">{{ t('task.noWorkers') }}</div>
            <div v-for="w in part.workers" :key="w.id" class="part-line part-person">
              <span :title="w.lead ? t('lead.title') : undefined">{{ w.lead ? '★ ' : '' }}{{ $pn(w.name) }}</span>
              <span v-if="w.periods" class="part-own">{{ periodText(w.periods) }}</span>
              <span class="muted">{{ w.hours == null ? '' : t('ho.partHours', { n: w.hours }) }}</span>
            </div>
          </li>
        </ol>
      </section>

      <el-collapse class="mt" @change="(v) => (showHistory = v.includes('h'))">
        <el-collapse-item :title="t('task.history')" name="h">
          <el-timeline v-if="shownHistory.length">
            <el-timeline-item v-for="h in shownHistory" :key="h.id" :timestamp="`${fmtFull(h.at)} · ${h.user_name ?? ''}`" placement="top">
              <b>{{ t('history.' + h.action) }}</b> <span class="small">{{ histText(h) }}</span>
            </el-timeline-item>
          </el-timeline>
        </el-collapse-item>
      </el-collapse>
    </div>
    <el-skeleton v-else :rows="6" animated />
    <el-dialog v-model="doneOpen" :title="t('task.confirmDone')" width="min(480px, 94vw)" append-to-body>
      <template v-if="task?.perms?.log">
        <el-input v-model="doneLog" type="textarea" :autosize="{ minRows: 3, maxRows: 8 }" maxlength="5000" :placeholder="t('tlog.placeholder')" />
      </template>
      <template #footer>
        <el-button @click="doneOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="success" :loading="busy" @click="confirmDone">{{ t('task.done_action') }}</el-button>
      </template>
    </el-dialog>
    <TaskForm v-if="task" v-model="editOpen" :task="task" @saved="changed" />
    <TranslationEditor v-if="task" v-model="trOpen" :task="task" @saved="changed" />
    <HandoverDialog v-if="task" v-model="hoOpen" :task-ids="[task.id]" :team-id="task.team_id" @done="changed" />
    <SegmentDialog v-model="segOpen" :segment="segEdit" @saved="segmentSaved" />
  </el-drawer>
</template>

<style scoped>
.classification { display: flex; align-items: center; gap: 4px; min-height: 24px; font-size: 12px; }
.classification-part { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.classification > :not(.classification-part) { flex-shrink: 0; }
.task-parts { min-height: 104px; }
.task-parts h4 small { margin-inline-start: 8px; font-weight: normal; }
.task-parts ol { padding-inline-start: 24px; }
.task-parts li { margin-bottom: 6px; padding: 6px; background: var(--el-fill-color-light); overflow-wrap: anywhere; }
.part-line { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; font-size: 12px; }
.part-edit { margin-inline-start: auto; }
.proj-link { cursor: pointer; }
.part-person { padding-inline-start: 8px; }
.part-own { color: var(--el-color-warning-dark-2, #b88230); }
.head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.team { font-weight: 600; }
.content { font-size: 16px; line-height: 1.6; margin: 12px 0 4px; white-space: pre-wrap; word-break: break-word; }
.muted { color: #909399; display: inline-flex; align-items: center; gap: 4px; }
.trbar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; min-height: 20px; }
.err { color: #f56c6c; }
.small { font-size: 12px; }
.actions { display: flex; gap: 8px; flex-wrap: wrap; margin: 12px 0; }
.actions .el-button + .el-button { margin-left: 0; }
.meta { margin: 12px 0; }
.wtag { margin: 2px 4px 2px 0; }
.pre { white-space: pre-wrap; }
.mt { margin-top: 12px; }
h4 { margin: 16px 0 8px; }
</style>
