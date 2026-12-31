<script setup>
import WorkPlanBadge from './WorkPlanBadge.vue'
import { workPlanText } from '../workPlanning'
// 任务详情抽屉：内容、状态操作、人员、时间、图片、班次日志、修改记录
import { computed, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import {
  ElAlert, ElButton, ElCollapse, ElCollapseItem, ElDescriptions,
  ElDescriptionsItem, ElDialog, ElDrawer, ElDropdown, ElDropdownItem, ElDropdownMenu, ElForm, ElFormItem, ElIcon, ElInput, ElOption, ElSelect,
  ElMessage, ElMessageBox, ElSkeleton, ElTag, ElTimeline,
  ElTimelineItem,
} from 'element-plus'
import { Loading } from '@element-plus/icons-vue'
import api from '../api'
import { net, onNetworkRecovery } from '../net'
import { localName, localText } from '../i18n'
import { fmtFull, fmtTime, isNarrow, shownShift, STATUS_TYPE } from '../format'
import { preparePhotos } from '../photo'
import { useAuth } from '../stores/auth'
import { useOutbox } from '../stores/outbox'
import { translateError } from '../apiErrors'
import DateTimeField from './DateTimeField.vue'
import PhotoPicker from './PhotoPicker.vue'
import ShiftTag from './ShiftTag.vue'
import TaskForm from './TaskForm.vue'
import TaskPhotos from './TaskPhotos.vue'
import HandoverDialog from './HandoverDialog.vue'
import SegmentDialog from './SegmentDialog.vue'
import TransText from './TransText.vue'
import TaskLogs from './TaskLogs.vue'
import TaskSpareParts from './TaskSpareParts.vue'
import TaskDevices from './TaskDevices.vue'
import FaultSnapshots from './FaultSnapshots.vue'
import RepairCards from './RepairCards.vue'
import TranslationEditor from './TranslationEditor.vue'
import { confirmBox } from '../confirm'
import { useAuditFormat } from '../auditFormat'
import { DEVICE_FIELDS, deviceText } from '../deviceText'

const props = defineProps({ taskId: { type: Number, default: null } })
const visible = defineModel({ type: Boolean })
const emit = defineEmits(['changed'])
const { t, te, locale } = useI18n()
const auth = useAuth()
const outbox = useOutbox()
const router = useRouter()

const currentId = ref(null) // 可以在移交链上前后跳转
const task = ref(null)
// 每台设备的检查结果：能开始 / 完成或修改这条任务的人直接在详情里填（PUT /tasks/{id}/devices，只能联网）
const canFillDevices = computed(() => !!(task.value?.perms?.edit || task.value?.perms?.status) && !task.value?.pendingSync)
// 同一时刻的多处改动（例如「全部正常」）合成一次请求
let deviceBatch = null
function saveDevice(i, change) {
  const tk = task.value
  const row = tk.devices[i]
  if (!deviceBatch) {
    deviceBatch = { task: tk, rows: new Map(), before: tk.devices.map((d) => ({ ...d })) }
    queueMicrotask(flushDevices)
  }
  Object.assign(row, change, 'part_id' in change || 'fault_category' in change ? { classify_source: 'manual' } : {})
  if ('part_id' in change) row.part = null
  const id = row.equipment.id
  deviceBatch.rows.set(id, { ...(deviceBatch.rows.get(id) || { equipment_id: id }), ...change })
}
async function flushDevices() {
  const { task: tk, rows, before } = deviceBatch
  deviceBatch = null
  try {
    const { data } = await api.put(`/tasks/${tk.id}/devices`, { devices: [...rows.values()] })
    if (task.value?.id === tk.id) task.value = overlay(data)
    emit('changed')
  } catch {
    if (task.value === tk) tk.devices = before
  }
}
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
  return p && p !== tk.status ? { ...tk, status: p, savedStatus: tk.status, paused: false, pendingSync: true } : tk
}
let loadSeq = 0 // 只认最后一次读取，先发后到的旧数据不覆盖新的
const cached = ref(false) // 正在看的是缓存（断网）
const now = ref(Date.now())
async function load(opts = {}) {
  const id = currentId.value
  if (!id) return
  const seq = ++loadSeq
  const [fresh, chain] = await Promise.all([
    api.get(`/tasks/${id}`, opts).catch((e) => { // 已经被接走，本班组看不到了：关掉，不留空窗口和旧按钮
      if (id === currentId.value && seq === loadSeq && [403, 404].includes(e.response?.status)) { visible.value = false; emit('changed') }
      throw e
    }),
    api.get(`/tasks/${id}/segments`, { silent: true }).catch(() => null),
  ])
  if (id !== currentId.value || seq !== loadSeq) return
  now.value = Date.now()
  cached.value = !!fresh.headers['x-from-cache']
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

let historySeq = 0 // 跳到别的任务、切换语言后，先发的请求晚回来不能盖掉新的
async function loadHistory() {
  const seq = ++historySeq, id = currentId.value
  const { data } = await api.get(`/tasks/${id}/history`, { params: { lang: locale.value } })
  if (seq === historySeq && id === currentId.value) history.value = data
}
watch(() => [visible.value, props.taskId], ([v]) => {
  if (v) goTo(props.taskId)
}, { immediate: true })

function goTo(id) {
  currentId.value = id
  pollCount = 0
  task.value = null
  parts.value = null
  historySeq++
  history.value = []
  showHistory.value = false
  load()
}
onNetworkRecovery(() => visible.value && load())
watch([showHistory, locale], ([v]) => v && loadHistory()) // 部件名按界面语言返回

const leftover = computed(() => task.value && localText(task.value.leftover, task.value.leftover_source_lang))

async function changed() {
  await load()
  emit('changed')
}

// 点「完成」：弹出确认窗口，可以顺手写一条班次日志（选填）。写了就先存日志（自动翻译、导出里有），再改成已完成
const doneOpen = ref(false)
const doneLog = ref('')
const doneEnd = ref(null)
const savedDoneEnd = ref(null)
// 移交过来、上一班已经开始的：显示为进行中；开始时间由接手的人点「接着干」或完成时自己选
const shift = computed(() => shownShift(task.value, task.value?.status, task.value?.savedStatus))
const shownStatus = computed(() => task.value?.taken_over ? 'in_progress' : task.value?.status)
const takeOpen = ref(false)
const takeStart = ref(null)
const doneStart = ref(null)
const needsStart = computed(() => !!task.value?.taken_over && !task.value.start_at)
function askTake() {
  takeStart.value = new Date()
  takeOpen.value = true
}
async function confirmTake() {
  takeOpen.value = false
  await setStatus('in_progress', undefined, takeStart.value?.toISOString())
}
function askDone() {
  doneLog.value = ''
  doneStart.value = needsStart.value ? new Date() : null
  savedDoneEnd.value = task.value.paused ? new Date(task.value.end_at) : null
  doneEnd.value = savedDoneEnd.value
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
  const endAt = doneEnd.value && +doneEnd.value !== +savedDoneEnd.value ? doneEnd.value.toISOString() : undefined
  await setStatus('done', endAt, needsStart.value ? doneStart.value?.toISOString() : undefined)
}

async function setStatus(status, endAt, startAt) {
  busy.value = true
  try {
    const res = await outbox.submitStatus(task.value, status, endAt, startAt)
    if (res) {
      await changed()
    } else { // 断网：存在手机上，联网后自动提交
      task.value = { ...task.value, status, savedStatus: task.value.savedStatus || task.value.status, paused: false, pendingSync: true }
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
// 换班（用户 2026-12-25）：下班前 15 分钟接班的人能看到，换班后点「接班并开始」；没人接的下班 30 分钟后自动移交
const HALF_HOUR = 30 * 60_000 // 自动移交 = 下班后 30 分钟
const leaving = computed(() => {
  const x = task.value?.takeover
  return !!x && (x.phase === 'ready' || now.value >= Date.parse(x.auto_at) - HALF_HOUR) // 断网时看的是下班前的缓存，到点了也算
})
// 开着详情时换班了 / 别人接走了：每分钟重新读一次（只读会移交的子项目；正在编辑、填窗口时不动）
const shiftTimer = setInterval(() => {
  const tk = task.value
  now.value = Date.now()
  if (!visible.value || !net.online || busy.value || !tk?.project || tk.transferable === false || !['not_started', 'in_progress'].includes(tk.status)
    || editOpen.value || hoOpen.value || doneOpen.value || takeOpen.value || workOpen.value || segOpen.value) return
  load({ silent: true }).catch(() => {})
}, 60_000)
onUnmounted(() => clearInterval(shiftTimer))
const takeoverHint = computed(() => {
  const x = task.value?.takeover
  if (!x) return ''
  const at = new Date(Date.parse(x.auto_at) - (leaving.value ? 0 : HALF_HOUR))
  const key = !leaving.value ? 'previewHint' : task.value.perms?.status && !task.value.perms?.takeover ? 'leavingHint' : 'readyHint'
  return t(`takeover.${key}`, { team: teamLabel(x.to_team_id), at: fmtTime(at.toISOString()).slice(-5) })
})
async function takeOver() {
  if (!net.online || busy.value) return
  busy.value = true
  const id = task.value.id
  try {
    const { data } = await api.post(`/tasks/${id}/takeover`, { lang: locale.value })
    const pick = !!data.perms?.edit // 能改的人接着选参与人员
    ElMessage.success(t(pick ? 'takeover.pick' : 'takeover.done'))
    if (visible.value && currentId.value === id) {
      goTo(data.id)
      task.value = data
      editOpen.value = pick
    }
    emit('changed')
  } catch {
    emit('changed') // 被别人先接走了等：错误由 api.js 提示，这里换成最新的
    await load({ silent: true }).catch(() => {})
  } finally {
    busy.value = false
  }
}
// 「接着干」放最前面：已暂停，或这一段的班已经下班了（昨天留下的）
const needsContinue = computed(() => !!task.value && task.value.status === 'in_progress' && task.value.can_continue
  && (task.value.paused || task.value.shift_over))
// 第 1 个按钮 = 下一步：未开始 → 开始（橙）；今天在做 → 今天先到这（灰）；暂停了 / 昨天留下的 → 接着干（蓝）
const mainLabel = (k) => t({ takeover: 'takeover.action', start: 'task.start_action', pause: 'continuation.pause', continue: 'continuation.continue' }[k])
const mainAction = computed(() => {
  const tk = task.value
  if (!tk) return null
  const offline = !net.online || tk.pendingSync
  if (tk.perms?.takeover) return { key: 'takeover', type: 'warning', disabled: offline || cached.value, run: takeOver }
  // 已经下班（leaving）：原班只能补点完成，「开始 / 接着干」变灰但不消失，后面的按钮不挪位置
  if (needsContinue.value) return { key: 'continue', type: 'primary', disabled: leaving.value || offline || busy.value, run: () => askWork('continue') }
  if (!tk.perms?.status) return null
  if (tk.status === 'not_started' && tk.taken_over) return { key: 'continue', type: 'primary', disabled: leaving.value || !!tk.work_plan?.waiting, run: askTake }
  if (tk.status === 'not_started') return { key: 'start', type: 'warning', disabled: leaving.value || !!tk.work_plan?.waiting, run: () => setStatus('in_progress') }
  if (tk.status === 'in_progress' && !tk.paused) return { key: 'pause', type: 'default', disabled: offline, run: () => askWork('pause') }
  return null
})
// 「更多」里的少用操作
const moreItems = computed(() => {
  const tk = task.value
  if (!tk) return []
  const items = []
  const offline = !net.online || tk.pendingSync
  if (tk.perms?.status && tk.status === 'in_progress') {
    if (leaving.value) { /* 已经下班：不能取消暂停，也不用再暂停 */ } else if (tk.paused) items.push({ key: 'resume', label: t('continuation.resume'), disabled: offline })
    else if (needsContinue.value) items.push({ key: 'pause', label: t('continuation.pause'), disabled: offline })
    items.push({ key: 'undo', label: t('task.undo_start') })
  }
  if (tk.can_continue && tk.status === 'in_progress' && !needsContinue.value && !leaving.value) {
    items.push({ key: 'continue', label: t('continuation.continue'), disabled: offline })
  }
  if (tk.perms?.discard) items.push({ key: 'discard', label: t('ho.discard') })
  return items
})
function runMore(key) {
  if (key === 'resume') changeWork('resume')
  else if (key === 'pause') askWork('pause')
  else if (key === 'undo') setStatus('not_started')
  else if (key === 'continue') askWork('continue')
  else if (key === 'discard') discard()
}
const workOpen = ref(false)
const workAction = ref('pause')
const workEnd = ref(null)
const workDefault = ref(null)
const workTeam = ref(null)

function askWork(action) {
  workAction.value = action
  workDefault.value = action === 'continue' && task.value.continue_end_default
    ? new Date(task.value.continue_end_default) : new Date()
  workEnd.value = workDefault.value
  workTeam.value = null
  workOpen.value = true
}

async function changeWork(action = workAction.value) {
  if (!net.online || busy.value) return
  busy.value = true
  const id = task.value.id
  try {
    const endpoint = action === 'continue' ? 'continue' : 'pause'
    const end = action === 'resume' || (action === 'continue' && +workEnd.value === +workDefault.value)
      ? undefined : workEnd.value?.toISOString()
    const body = action === 'continue' ? { end_at: end, team_id: workTeam.value } : { action, end_at: end }
    const { data } = await api.post(`/tasks/${id}/${endpoint}`, body)
    workOpen.value = false
    if (visible.value && currentId.value === id) {
      task.value = data
      if (action === 'continue') {
        currentId.value = data.id
        pollCount = 0
        editOpen.value = true
      }
      await load()
    }
    emit('changed')
  } catch {
    // API errors are displayed by the shared interceptor.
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

function openProject(id) {
  visible.value = false
  router.push({ path: '/projects', query: { open: id } })
}

async function deletePhoto(p) {
  await confirmBox(t('photo.confirmRemove'), { type: 'warning' })
  await api.delete(`/attachments/${p.id}`)
  await changed()
}

// 修改记录：状态变更只显示状态和归属班次（不可移交的留到后面的班才开始，会改归属；附带的时间、确认人等字段仍在留痕里），语言标记字段不显示
const shownHistory = computed(() => history.value.filter((h) => {
  if (['source_lang', 'leftover_source_lang'].includes(h.field)) return false
  if (h.action === 'status') return ['status', 'shift_date', 'shift_kind'].includes(h.field)
  if (['handover', 'continue'].includes(h.action)) return !h.field || ['to_team', 'end_at'].includes(h.field)
  if (h.action === 'discard') return /^discard_reason_(zh|sr|en)$/.test(h.field)
  return true
}))
const teamLabel = (id) => auth.teamLabel(Number(id))

const auditFmt = useAuditFormat({ t, te, auth })
function parse(v) {
  if (v == null) return null
  try { return JSON.parse(v) } catch { return v }
}
function fieldLabel(f) {
  const m = /^(content|leftover|discard_reason)_(zh|sr|en)$/.exec(f)
  if (m) return `${t('tr.fields.' + m[1])} (${m[2]})`
  if (DEVICE_FIELDS.includes(f)) return t('eq.one')
  if (f === 'kind') return t('task.kind') // 审计字段表里的 kind 是巡查的「周期」，任务这里是任务类型
  return te(`log.field.${f}`) ? t(`log.field.${f}`) : t('log.ui.other')
}
function fmtVal(f, v, h) {
  v = parse(v)
  if (DEVICE_FIELDS.includes(f)) return deviceText(v, h, t)
  if (f === 'work_plan') return workPlanText(v, t)
  if (v == null || v === '') return '∅'
  if (Array.isArray(v)) return v.join('、') || '∅'
  if (typeof v === 'object') return auditFmt.value(f, v, { entity: 'task', names: h }) // 改派：班组、带队人、班次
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
  if (h.action === 'create' || h.action === 'auto_create') return ''
  if (['handover', 'continue'].includes(h.action) && h.field === 'to_team') return `→ ${teamLabel(h.new_value)}`
  if (h.action === 'discard') return parse(h.new_value)
  if (h.action === 'translate' && h.field !== 'devices') { // devices = 自动判断的部件 / 故障类别，按下面的新旧值显示
    const v = parse(h.new_value) || {}
    return `${fieldLabel(h.field + '_' + locale.value)}: ${fmtVal('', v[h.field + '_' + locale.value])}`
  }
  if (h.action === 'retranslate') return ''
  if (h.action === 'log') return fmtVal('', h.new_value)
  if (h.action === 'log_delete') return fmtVal('', h.old_value)
  if (h.action === 'receive' || (h.action === 'continue' && !h.field)) {
    const v = parse(h.new_value) || {}
    return `${teamLabel(v.from_team_id)} → ${teamLabel(v.to_team_id)}${v.note ? ' · ' + v.note : ''}`
  }
  if (h.field === 'status') return `${t('status.' + h.old_value)} → ${t('status.' + h.new_value)}`
  return `${fieldLabel(h.field)}: ${fmtVal(h.field, h.old_value, h)} → ${fmtVal(h.field, h.new_value, h)}`
}
</script>

<template>
  <el-drawer v-model="visible" :size="isNarrow() ? '100%' : '560px'" :title="task ? `#${task.id}` : ''" append-to-body>
    <div v-if="task" class="detail">
      <div class="head">
        <el-tag :type="task.continued ? 'info' : STATUS_TYPE[shownStatus]" effect="dark" :title="task.taken_over ? t('continuation.takenHint') : undefined">{{ task.continued ? t('continuation.continued') : t(`status.${shownStatus}`) }}</el-tag>
        <span class="team">{{ auth.teamLabel(task.team_id) }}</span>
        <ShiftTag :kind="shift.shift_kind" />
        <el-tag v-if="task.round_no" size="small" effect="plain">{{ t('continuation.round', { n: task.round_no }) }}</el-tag>
        <el-tag v-else-if="task.source_task_id != null" size="small" effect="plain">{{ t('ho.continued', { n: task.handover_count + 1 }) }}</el-tag>
        <span class="muted">{{ shift.shift_date }}</span>
        <span v-if="shift !== task" class="muted">{{ t('task.originalShift', { d: task.shift_date.slice(5), s: t('shift.' + task.shift_kind) }) }}</span>
        <el-tag v-if="task.inspection_id" size="small" type="success" effect="plain">{{ t('insp.tag') }} · {{ task.inspection_name }}</el-tag>
        <el-tag v-if="task.equipment" class="device" size="small" type="info" effect="plain">⚙ {{ task.equipment.code }} {{ localText(task.equipment.name, task.equipment.source_lang).text }}<b v-if="task.equipments?.length > 1"> +{{ task.equipments.length - 1 }}</b></el-tag>
        <el-tag v-if="task.project" size="small" type="primary" effect="plain" class="proj-link" role="link" tabindex="0"
                @click="openProject(task.project.id)" @keydown.enter="openProject(task.project.id)">📁 {{ localText(task.project.name, task.project.source_lang).text }} · {{ task.project.done }}/{{ task.project.total }}</el-tag>
        <el-tag v-if="task.transferable === false" size="small" type="info" effect="plain">🔒 {{ t('task.notTransferable') }}</el-tag>
      </div>

      <div v-if="task.work_plan" class="mt"><WorkPlanBadge :plan="task.work_plan" /></div>

      <el-alert v-if="task.overdue" type="error" :closable="false" show-icon class="mt"
                :title="task.work_plan ? t('workPlan.plannedLate') : `${t('overdue.badge')} · ${t('overdue.hours', { n: Math.floor(task.age_hours) })}${task.handover_count ? ' · ' + t('ho.times', { n: task.handover_count }) : ''}`" />
      <el-alert v-if="task.handover_in" type="info" :closable="false" class="mt"
                :title="`${task.handover_in.kind === 'continue' ? t('continuation.round', { n: task.round_no }) : t('ho.from', { team: teamLabel(task.handover_in.team_id) })} · ${$pn(task.handover_in.by_name)} · ${fmtFull(task.handover_in.at)}`">
        <el-button link type="primary" @click="goTo(task.handover_in.task_id)">{{ t('ho.viewSource') }} #{{ task.handover_in.task_id }}</el-button>
      </el-alert>
      <el-alert v-if="task.handover_out" type="warning" :closable="false" class="mt"
                :title="`${task.continued ? t('continuation.continue') : t('ho.toTeam', { team: teamLabel(task.handover_out.team_id) })} · ${$pn(task.handover_out.by_name)} · ${fmtFull(task.handover_out.at)}`">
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

      <el-alert v-if="takeoverHint" type="info" :closable="false" class="mt" show-icon :title="takeoverHint" />
      <el-alert v-if="task.pendingSync" type="warning" :closable="false" class="mt" show-icon :title="t('outbox.pendingStatus')" />
      <div v-if="task.status === 'done' && !task.perms?.edit && !task.perms?.status" class="muted small mt">🔒 {{ t('task.doneLocked') }}</div>
      <div v-if="task.perms?.status || task.perms?.edit || task.can_assign_round || task.perms?.handover || task.perms?.discard || task.perms?.takeover || (needsContinue && !leaving)" class="actions">
        <!-- 位置固定（用户 2026-12-02）：第 1 个 = 下一步（开始 / 今天先到这 / 接着干），第 2 个永远是完成，
             然后编辑、移交、更多。只有第 1 个跟着状态变，颜色按意思固定 -->
        <!-- 第 1 个按钮宽度按三个说法里最长的那个占位，后面的「完成」等在任何状态下都不挪位置 -->
        <el-button v-if="mainAction" :type="mainAction.type" :disabled="mainAction.disabled || busy"
                   class="td-main-action" @click="mainAction.run()">
          <template v-if="mainAction.key === 'takeover'">{{ mainLabel('takeover') }}</template>
          <span v-else class="td-main-label">
            <span v-for="k in ['start', 'pause', 'continue']" :key="k" :class="{ 'reserve-space': k !== mainAction.key }"
                  :aria-hidden="k !== mainAction.key">{{ mainLabel(k) }}</span>
          </span>
        </el-button>
        <template v-if="task.perms?.status">
          <el-button v-if="['not_started', 'in_progress'].includes(task.status)" type="success" :loading="busy" :disabled="!!task.work_plan?.waiting" @click="askDone">{{ t('task.done_action') }}</el-button>
          <el-button v-if="task.status === 'done'" :loading="busy" @click="setStatus('in_progress')">{{ t('task.reopen') }}</el-button>
        </template>
        <el-button v-if="task.perms?.edit || task.can_assign_round" @click="editOpen = true">{{ t('common.edit') }}</el-button>
        <el-button v-if="task.perms?.handover" type="primary" plain @click="hoOpen = true">{{ t('ho.handover') }}</el-button>
        <el-dropdown v-if="moreItems.length" trigger="click" @command="runMore">
          <el-button :loading="busy">{{ t('menu.more') }} ▾</el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item v-for="m in moreItems" :key="m.key" :command="m.key" :disabled="m.disabled"
                                :class="{ 'td-more-danger': m.key === 'discard' }">{{ m.label }}</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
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
        <el-descriptions-item :label="t('task.end')">
          <span v-if="task.status === 'in_progress'" :class="{ 'reserve-space': !task.paused }" :aria-hidden="!task.paused">⏸ {{ t('continuation.pause') }} {{ task.end_at ? fmtTime(task.end_at).slice(-5) : '00:00' }}</span>
          <template v-else>{{ fmtFull(task.end_at) }}</template>
        </el-descriptions-item>
        <el-descriptions-item v-if="task.confirmed_by" :label="t('task.confirmedBy')">{{ $pn(task.confirmed_by_name) }} · {{ fmtFull(task.confirmed_at) }}</el-descriptions-item>
        <el-descriptions-item :label="t('task.publisher')">{{ $pn(task.created_by_name) }} · {{ fmtFull(task.recorded_at) }}</el-descriptions-item>
        <el-descriptions-item :label="t('task.updater')">{{ $pn(task.updated_by_name) }} · {{ fmtFull(task.updated_at) }}</el-descriptions-item>
        <el-descriptions-item v-if="leftover.text" :label="t('task.leftover')">
          <TransText :tri="task.leftover" :src-lang="task.leftover_source_lang" field="leftover" :manual-fields="task.manual_fields" />
        </el-descriptions-item>
      </el-descriptions>

      <section v-if="task.devices?.length" class="task-detail-devices">
        <h4>{{ t('devres.title') }}</h4>
        <TaskDevices :rows="task.devices" :kind="task.kind" :readonly="!canFillDevices"
                     :default-category="auth.defaultFaultCategory(task.team_id)" @change="saveDevice" />
      </section>
      <FaultSnapshots v-if="task.devices?.length && auth.can('wincc.snapshot')" :task-id="task.id" :version="task.updated_at" />
      <RepairCards v-if="task.devices?.length" :task-id="task.id" :version="task.updated_at" @open-task="goTo" @changed="emit('changed')" />

      <h4>{{ t('photo.title') }} ({{ task.attachments.length }})</h4>
      <TaskPhotos :photos="task.attachments" :can-delete="(p) => p.can_delete" @delete="deletePhoto" />
      <PhotoPicker v-if="task.perms?.photo" class="mt" @pick="addPhotos" />

      <TaskSpareParts :task="task" @changed="emit('changed')" />
      <TaskLogs :task="task" />

      <section class="task-parts">
        <h4>{{ t('ho.parts') }} <small v-if="parts">{{ t('ho.totalHours', { n: parts.total_hours }) }}<template v-if="parts.total_person_hours !== parts.total_hours"> · {{ t('seg.totalPerson', { n: parts.total_person_hours }) }}</template></small></h4>
        <ol v-if="parts">
          <li v-for="part in parts.segments" :key="part.id">
            <div class="part-line">
              <span>{{ part.shift_date }}</span>
              <ShiftTag :kind="part.shift_kind" short />
              <b>{{ teamLabel(part.team_id) }}</b>
              <el-tag :type="part.continued ? 'info' : STATUS_TYPE[part.status]" size="small">{{ part.continued ? t('continuation.continued') : t(`status.${part.status}`) }}</el-tag>
              <el-tag v-if="part.round_no" size="small" effect="plain">{{ t('continuation.round', { n: part.round_no }) }}</el-tag>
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
    <el-dialog v-model="takeOpen" data-enter="cancel" :title="t('continuation.continue')" width="min(480px, 94vw)" append-to-body>
      <el-form v-if="task" label-position="top">
        <el-form-item :label="t('continuation.myStart')">
          <DateTimeField v-model="takeStart" :min="task.created_at" :max="'now'" :clearable="false" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="takeOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="busy" :disabled="!takeStart" @click="confirmTake">{{ t('common.confirm') }}</el-button>
      </template>
    </el-dialog>
    <el-dialog v-model="doneOpen" data-enter="cancel" :title="t('task.confirmDone')" width="min(480px, 94vw)" append-to-body>
      <el-form v-if="needsStart" label-position="top">
        <el-form-item :label="t('continuation.myStart')">
          <DateTimeField v-model="doneStart" :min="task.created_at" :max="'now'" :clearable="false" style="width: 100%" />
        </el-form-item>
      </el-form>
      <el-form v-if="task?.paused" label-position="top">
        <el-form-item :label="t('task.end')">
          <DateTimeField v-model="doneEnd" :min="task.start_at" :max="'now'" :clearable="false" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template v-if="task?.perms?.log">
        <el-input v-model="doneLog" type="textarea" :autosize="{ minRows: 3, maxRows: 8 }" maxlength="5000" :placeholder="t('tlog.placeholder')" />
      </template>
      <template #footer>
        <el-button @click="doneOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="success" :loading="busy" @click="confirmDone">{{ t('task.done_action') }}</el-button>
      </template>
    </el-dialog>
    <el-dialog v-model="workOpen" data-enter="cancel" :title="t('continuation.' + workAction)" width="min(480px, 94vw)" append-to-body>
      <el-form v-if="task" label-position="top">
        <el-form-item :label="t(workAction === 'continue' ? 'continuation.previousEnd' : 'task.end')">
          <DateTimeField v-model="workEnd" :min="task.start_at" :max="'now'" :clearable="false" style="width: 100%" />
        </el-form-item>
        <el-form-item v-if="workAction === 'continue' && task.continuation_teams?.length" :label="t('exp.team')">
          <el-select v-model="workTeam" :placeholder="t('continuation.autoTeam')" filterable clearable style="width: 100%">
            <el-option v-for="id in task.continuation_teams" :key="id" :value="id" :label="teamLabel(id)" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="workOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="busy" :disabled="!net.online || !workEnd" @click="changeWork()">{{ t('common.confirm') }}</el-button>
      </template>
    </el-dialog>
    <TaskForm v-if="task" v-model="editOpen" :task="task" @saved="changed" />
    <TranslationEditor v-if="task" v-model="trOpen" :task="task" @saved="changed" />
    <HandoverDialog v-if="task" v-model="hoOpen" :task-ids="[task.id]" :team-id="task.team_id" @done="changed" />
    <SegmentDialog v-model="segOpen" :segment="segEdit" @saved="segmentSaved" />
  </el-drawer>
</template>

<style scoped>
.task-detail-devices { margin-top: 4px; }
.device { max-width: 100%; height: auto; min-height: 20px; white-space: normal; overflow-wrap: anywhere; line-height: 1.4; }
.task-parts { min-height: 104px; }
.task-parts h4 small { margin-inline-start: 8px; font-weight: normal; }
.task-parts ol { padding-inline-start: 24px; }
.task-parts li { margin-bottom: 6px; padding: 6px; background: var(--el-fill-color-light); overflow-wrap: anywhere; }
.part-line { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; font-size: 12px; }
.part-edit { margin-inline-start: auto; }
.proj-link { cursor: pointer; }
.part-person { padding-inline-start: 8px; }
.part-own { color: var(--el-color-warning-dark-2); }
.head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.team { font-weight: 600; }
.content { font-size: 16px; line-height: 1.6; margin: 12px 0 4px; white-space: pre-wrap; word-break: break-word; }
.muted { color: var(--el-text-color-secondary); display: inline-flex; align-items: center; gap: 4px; }
.trbar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; min-height: 20px; }
.err { color: var(--el-color-danger); }
.small { font-size: 12px; }
.actions { display: flex; gap: 8px; flex-wrap: wrap; margin: 12px 0; }
.actions .el-button + .el-button { margin-left: 0; }
.reserve-space { visibility: hidden; }
.td-main-label { display: grid; }
.td-main-label > span { grid-area: 1 / 1; }
:global(.td-more-danger) { color: var(--el-color-danger) !important; }
.meta { margin: 12px 0; }
.wtag { margin: 2px 4px 2px 0; }
.pre { white-space: pre-wrap; }
.mt { margin-top: 12px; }
h4 { margin: 16px 0 8px; }
</style>
