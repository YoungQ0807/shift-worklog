<script setup>
// 新建 / 编辑任务。新建时图片随任务一起进离线发件箱；编辑时只改文字和人员，图片在详情里补充。
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElDialog, ElForm, ElFormItem, ElInput,
  ElInputNumber, ElMessage, ElOption, ElOptionGroup,
  ElRadioButton, ElRadioGroup, ElSelect, ElSwitch,
} from 'element-plus'
import dayjs from 'dayjs'
import api from '../api'
import { localName, localText } from '../i18n'
import { isNarrow } from '../format'
import { uuid } from '../offline'
import { preparePhotos } from '../photo'
import { useAuth } from '../stores/auth'
import { useOutbox } from '../stores/outbox'
import { translateError, translateValidation } from '../apiErrors'
import DateTimeField from './DateTimeField.vue'
import LocalPhotos from './LocalPhotos.vue'
import PhotoPicker from './PhotoPicker.vue'
import WorkPlanFields from './WorkPlanFields.vue'
import TaskRecommend from './TaskRecommend.vue'
import TaskDevices from './TaskDevices.vue'
import WorkPlanBadge from './WorkPlanBadge.vue'
import { isMaintenancePlan, planBody, planInput, validWorkPlan } from '../workPlanning'
import { confirmBox } from '../confirm'

// preset：新建时预先填好的人员 / 班组（首页「人员状态」里快捷添加任务用）{ worker_ids, lead_worker_id, team_id }
const props = defineProps({ task: { type: Object, default: null }, preset: { type: Object, default: null } })
const visible = defineModel({ type: Boolean })
const emit = defineEmits(['saved'])
const { t, locale } = useI18n()
const auth = useAuth()
// 选班组：管理员、车间管理员（新建任务范围是本车间 / 全厂）、当前车间里没有自己班组的人
const assignOnly = computed(() => props.task?.can_assign_round && !props.task.can_edit)
const chooseTeam = computed(() => auth.isAdmin || !auth.hasOwnTeamHere || auth.wide('task.create'))
const outbox = useOutbox()

const workers = ref([])
const form = reactive({ equipment_ids: [], devices: [] })
const photos = ref([])
const saving = ref(false)
const original = ref({})
const maintenanceWaiting = computed(() => isMaintenancePlan(form.work_plan))
const workPlanOk = computed(() => validWorkPlan(form.work_plan))
watch(() => form.work_plan?.mode, () => {
  if (!maintenanceWaiting.value) return
  form.booked = false
  if (props.task) return
  form.status = 'not_started'
  form.start_at = form.end_at = null
})

const DT = 'YYYY-MM-DDTHH:mm:ssZ'
const toLocal = (iso) => (iso ? dayjs(iso).format(DT) : null)

// 「到时在班的主班组」：能给全车间新建任务的人，以及新建范围是「本班组」的人（班长、在班能新建任务的人；2026-11-30 起）
const canAuto = computed(() => auth.deptOk('task.create') || (auth.user?.perms?.['task.create'] === 'team'
  && (auth.departments.length <= 1 || auth.user?.department_id === auth.dept)))
const canBook = computed(() => auth.can('task.create') && (!props.task || (
  props.task.status === 'not_started' && !props.task.source_task_id && !props.task.handover_count &&
  !props.task.project && !props.task.inspection_id &&
  (auth.teamOk('task.create', props.task.team_id) || canAuto.value)
)))
const autoBooking = computed(() => form.booked && form.plan_auto)
const preview = ref(null)
const previewFailed = ref(false)
const fixedTeam = computed(() => form.team_id ?? auth.user?.team_id)
const planLimit = (now) => now.add(60 * 24, 'hour')
const disablePlanDay = (d) => {
  const now = dayjs()
  return dayjs(d).isBefore(now, 'day') || dayjs(d).isAfter(planLimit(now), 'day')
}
const planChanged = computed(() => form.booked !== original.value.booked || (form.booked && (
  form.planned_at !== original.value.planned_at || form.lead_minutes !== original.value.lead_minutes ||
  form.plan_auto !== original.value.plan_auto
)))
const planError = computed(() => {
  if (!form.booked || (props.task && !planChanged.value)) return ''
  const at = dayjs(form.planned_at)
  const now = dayjs()
  if (!form.planned_at || !at.isValid() || (form.planned_at !== original.value.planned_at &&
      (!at.isAfter(now) || at.isAfter(planLimit(now))))) return t('booking.timeRange')
  if (!Number.isInteger(form.lead_minutes)) return t('booking.leadRange')
  if (!form.plan_auto && !fixedTeam.value) return t('task.team')
  return ''
})
const previewText = computed(() => {
  if (planError.value) return planError.value
  const slot = preview.value
  if (!slot) return previewFailed.value ? t('booking.previewUnavailable') : ''
  if (slot.note_code === 'no_main_team') return t('booking.noMain')
  const values = {
    at: dayjs(form.planned_at).format('MM-DD HH:mm'), team: localName(auth.teamById(slot.team_id)),
    date: slot.shift_date.slice(5), shift: t('shift.' + slot.shift_kind),
  }
  return t(slot.on_duty ? 'booking.preview' : 'booking.offDuty', values)
})

/** 编辑时显示当前语言的文字（有译文用译文，否则原文），并记住这段文字属于哪种语言 */
function pick(tri, src) {
  if (tri?.[locale.value]) return { text: tri[locale.value], lang: locale.value }
  return { text: (src && tri?.[src]) || '', lang: src || locale.value }
}

// 新建任务归哪个班组、哪个班（用户 2026-12-23）：「自动」= 服务器按录的人当天的出勤算（提前到岗、顶班都算进去）；
// 选了具体班组 → 就归它。班组此刻没在上班时，可以选补录刚结束的班还是归下一个班
const canAutoTeam = computed(() => auth.hasOwnTeamHere) // 自己的班组不在当前车间的人没有「自动」，要选班组
const teamChosen = ref(false)
const slot = ref(null) // 服务器算的归属 { team_id, shift_date, shift_kind, options }；重新查的时候先不清空，免得闪
const slotBusy = ref(false) // 正在重新查：这时不能保存，免得存成上一次的班次
const slotRefresh = ref(0) // 保存时服务器说这个班次已经不能选了 → 重新查一遍
const slotPick = ref(null) // 亲手选的班次 'YYYY-MM-DD|kind'
const slotId = (s) => (s ? `${s.shift_date}|${s.shift_kind}` : null)
const slotLabel = (s) => `${s.shift_date.slice(5)} ${t('shift.' + s.shift_kind)}`
// 只列有权建任务的班组：选了没权限的，服务器会改记到自己的班组
const teamOptions = computed(() => auth.teams.filter((tm) => auth.teamOk('task.create', tm.id)))
const defaultTeam = () => (auth.hasOwnTeamHere ? auth.user.team_id : teamOptions.value[0]?.id)
// 看别的车间、又没有那里的建任务权限：不能保存
const noTeam = computed(() => !props.task && chooseTeam.value && !auth.isHere(auth.user) && !teamOptions.value.length)
const suggestion = ref(null) // 「自动」这一项后面写的建议班组
const autoLabel = computed(() => (suggestion.value
  ? t('assign.autoTeam', { team: localName(auth.teamById(suggestion.value)) }) : t('assign.auto')))
const teamValue = computed(() => (teamChosen.value || form.booked ? form.team_id : 0)) // 0 = 自动；预订的班组单独算，不用「自动」
function pickTeam(id) {
  slotPick.value = null
  teamChosen.value = id !== 0
  form.team_id = id || defaultTeam()
}
// 归还没开始的班，却已经在干 / 干完了：只提示，不拦（提前到岗的人是正常的，下班后选到「下一个班」多半是选错）
const futureSlot = computed(() => {
  const o = slot.value?.options?.find((x) => slotId(x) === slotId(slot.value))
  return !props.task && !form.booked && form.status !== 'not_started' && o?.key === 'next' && slot.value.options.length > 1
})

async function init() {
  // 先重置表单（新的 client_id），再加载员工名单；断网时用本机缓存的名单
  photos.value = []
  preview.value = null
  const tk = props.task
  if (tk) {
    const c = pick(tk.content, tk.source_lang)
    const l = pick(tk.leftover, tk.leftover_source_lang)
    original.value = {
      content: c.text, contentLang: c.lang, leftover: l.text, leftoverLang: l.lang,
      equipment_ids: tk.equipment_ids ?? (tk.equipment ? [tk.equipment.id] : []),
      devices: deviceRows(tk),
      worker_ids: tk.workers.map((w) => w.id), lead_worker_id: tk.lead?.id ?? null, equipment_id: tk.equipment?.id ?? null, kind: tk.kind || 'other', transferable: tk.transferable !== false,
      start_at: toLocal(tk.start_at), end_at: toLocal(tk.end_at),
      team_id: tk.team_id, booked: canBook.value && !!tk.visible_from,
      planned_at: tk.visible_from ? toLocal(tk.chain_started_at) : null,
      lead_minutes: tk.visible_from ? dayjs(tk.chain_started_at).diff(tk.visible_from, 'minute') : 30,
      plan_auto: !!tk.plan_auto, work_plan: planInput(tk.work_plan),
    }
    Object.assign(form, { ...original.value, equipment_ids: [...original.value.equipment_ids], devices: original.value.devices.map((d) => ({ ...d })), work_plan: { ...original.value.work_plan }, worker_ids: [...original.value.worker_ids] })
  } else {
    original.value = {}
    slot.value = slotPick.value = suggestion.value = null
    // 首页某个班次卡片上带来的别的班组 = 选好的；自己的班组 = 自动
    teamChosen.value = !canAutoTeam.value || (props.preset?.team_id != null && props.preset.team_id !== auth.user.team_id)
    Object.assign(form, {
      work_plan: planInput(null), booked: false, planned_at: null, lead_minutes: 30, plan_auto: auth.deptOk('task.create'), // 班长默认「固定班组」（本班组），车间管理员默认自动
      client_id: uuid(), content: '', leftover: '', status: 'not_started',
      worker_ids: [...(props.preset?.worker_ids || [])], lead_worker_id: props.preset?.lead_worker_id ?? null,
      equipment_ids: props.preset?.equipment_id ? [props.preset.equipment_id] : [], devices: [],
      equipment_id: props.preset?.equipment_id ?? null, kind: props.preset?.kind || 'other', transferable: true, start_at: null, end_at: null, team_id: props.preset?.team_id ?? defaultTeam(),
    })
  }
  workers.value = await loadWorkers()
  loadEquipment()
}

// 设备台账（可不选）；断网时用 Service Worker 缓存的
const equipment = ref([])
async function loadEquipment() {
  try {
    equipment.value = (await api.get('/equipment', { silent: true })).data
  } catch { /* 没有也能录入 */ }
  const current = props.task?.equipments ?? (props.task?.equipment ? [props.task.equipment] : [])
  const loaded = new Set(equipment.value.map(e => e.id))
  equipment.value.push(...current.filter(e => !loaded.has(e.id)))
  if (form.devices.length !== form.equipment_ids.length) equipmentChanged(form.equipment_ids) // 预先带的设备（设备页「新建任务」）
}
const eqLabel = (e) => `${e.code} ${localText(e.name, e.source_lang).text}`

// 每台设备一行：检查结果、部件、故障类别（TaskDevices.vue）
function deviceRows(tk) {
  if (tk.devices?.length) {
    return tk.devices.map((d) => ({ equipment: d.equipment, result: d.result ?? null, part_id: d.part_id ?? null,
      part: d.part, fault_category: d.fault_category ?? null, classify_source: d.classify_source ?? null }))
  }
  return (tk.equipments ?? (tk.equipment ? [tk.equipment] : [])).map((e) => blankDevice(e))
}
// 车间默认故障类别：只在人操作时预先选上（设成有问题、故障维修任务加设备、改成故障维修），打开旧任务不自动改
const defaultCategory = computed(() => auth.defaultFaultCategory(props.task?.team_id ?? form.team_id ?? auth.user?.team_id))
function fillDefault(d) {
  if (defaultCategory.value && !d.fault_category && form.kind === 'fault') {
    Object.assign(d, { fault_category: defaultCategory.value, classify_source: 'manual' })
  }
  return d
}
watch(() => form.kind, (kind, old) => {
  if (visible.value && kind === 'fault' && old && old !== 'fault') form.devices.forEach(fillDefault)
})
const blankDevice = (e) => ({ equipment: e, result: null, part_id: null, part: null, fault_category: null, classify_source: null })
function equipmentChanged(ids) {
  form.equipment_ids = ids
  form.equipment_id = ids[0] ?? null
  const byId = new Map(equipment.value.map((e) => [e.id, e]))
  const kept = new Map(form.devices.map((d) => [d.equipment.id, d]))
  const old = new Map((original.value.devices || []).map((d) => [d.equipment.id, d]))
  form.devices = ids.map((id) => kept.get(id) ?? (old.get(id) ? { ...old.get(id) }
    : fillDefault(blankDevice(byId.get(id) ?? { id, code: '#' + id, name: {} }))))
}
function deviceChanged(i, change) {
  const d = form.devices[i]
  Object.assign(d, change)
  if ('part_id' in change || 'fault_category' in change) d.classify_source = 'manual'
  if ('part_id' in change) d.part = null
}
// 发给服务器的每台设备：新建只带填了的，修改只带和原来不一样的
function devicesBody(edit) {
  const old = new Map((edit ? original.value.devices : []).map((d) => [d.equipment.id, d]))
  return form.devices.map((d) => {
    const o = old.get(d.equipment.id) ?? blankDevice(d.equipment)
    const out = { equipment_id: d.equipment.id }
    for (const k of ['result', 'part_id', 'fault_category']) if ((d[k] ?? null) !== (o[k] ?? null)) out[k] = d[k] ?? null
    return out
  })
}

// 按已保存的任务查能派谁：普通任务；没改计划、已经留到后面的班的不可移交预订（服务器按现在的班次检查）
const byTask = computed(() => !!props.task && (form.booked
  ? !!original.value.booked && !!props.task.current_shift && !planChanged.value : !original.value.booked))
// 能分配的人：同一班次在岗的人（班长只能选这些；管理员不限，但「本班在岗」排在最前）
const assignable = ref(null) // { shift_date, shift_kind, restricted, worker_ids }
watch(() => [visible.value, form.booked, form.planned_at, form.plan_auto, fixedTeam.value, teamChosen.value, slotPick.value, byTask.value, slotRefresh.value],
  async ([open, booked, at, auto, team, chosen, picked, saved], _, onCleanup) => {
    let current = true
    onCleanup(() => { current = false })
    preview.value = null
    previewFailed.value = false
    assignable.value = null
    slotBusy.value = false
    if (!open) return
    if (booked && at && (auto || team)) {
      api.get('/tasks/plan-preview', { params: { at, team_id: auto ? undefined : team }, silent: true })
        .then(({ data }) => { if (current) preview.value = data })
        .catch(() => { if (current) previewFailed.value = true })
    }
    if (booked && (auto || !at || !team)) return
    if (!booked && !props.task && !team) return // 表单还没初始化（管理员没有自己的班组）：等选了班组再查
    const checkSlot = !booked && !props.task
    slotBusy.value = checkSlot
    // 网络不好时最多等 4 秒，之后照样能保存（不带旧的班次，由服务器按录入时间算）
    const timer = checkSlot && setTimeout(() => { if (current) { slot.value = null; slotBusy.value = false } }, 4000)
    try {
      const params = saved ? { task_id: props.task.id } : booked ? { at, team_id: team } : { team_id: team, team_chosen: chosen, ...slotBody(picked) }
      const { data } = await api.get('/assignable', { params, silent: true })
      if (!current) return
      assignable.value = data
      if (!checkSlot) return
      slot.value = data
      if (!chosen) suggestion.value = data.team_id
    } catch { // 断网时服务器会再检查；不知道归哪个班，就不显示旧的
      if (current && checkSlot) slot.value = null
    } finally {
      clearTimeout(timer)
      if (current) slotBusy.value = false
    }
  }, { immediate: true })

const slotBody = (id) => (id ? { shift_date: id.split('|')[0], shift_kind: id.split('|')[1] } : {})

async function loadWorkers() {
  const key = 'workers_cache:' + auth.user.id + ':' + auth.dept
  try {
    const list = (await api.get('/workers', { silent: true })).data
    try { localStorage.setItem(key, JSON.stringify(list)) } catch { /* 存不下就算了 */ }
    return list
  } catch {
    try { return JSON.parse(localStorage.getItem(key)) || [] } catch { return [] }
  }
}
watch(visible, (v) => v && init(), { immediate: true })

// 参与人员按班组分组，本班组排最前
const workerGroups = computed(() => {
  const myTeam = props.task?.team_id ?? form.team_id
  const groups = new Map()
  for (const w of workers.value) {
    if (!groups.has(w.team_id)) groups.set(w.team_id, [])
    groups.get(w.team_id).push(w)
  }
  // 编辑时保留已停用但仍在任务里的人
  for (const w of [...(props.task?.workers || []), ...(props.task?.lead ? [props.task.lead] : [])]) {
    if (!workers.value.some((x) => x.id === w.id)) {
      if (!groups.has(w.team_id)) groups.set(w.team_id, [])
      groups.get(w.team_id).push(w)
    }
  }
  const ok = assignable.value ? new Set(assignable.value.worker_ids) : null
  const keep = new Set([...(props.task?.workers || []), ...(props.task?.lead ? [props.task.lead] : [])].map((w) => w.id))
  const out = []
  if (ok) { // 最前面一组：这个班次在岗的人（含合并班组、来支援的）
    const onDuty = workers.value.filter((w) => ok.has(w.id))
    if (onDuty.length) out.push({ label: t('assign.onDuty'), list: onDuty })
  }
  if (!assignable.value?.restricted) {
    out.push(...[...groups.entries()]
      .sort(([a], [b]) => (a === myTeam ? -1 : b === myTeam ? 1 : (a ?? 999) - (b ?? 999)))
      .map(([tid, list]) => ({ label: tid ? auth.teamLabel(tid) : t('workers.noTeam'), list: list.filter((w) => !ok?.has(w.id)) }))
      .filter((g) => g.list.length))
  } else {
    // 只能选在岗的人；编辑时已经在任务里的人保留显示
    const kept = workers.value.filter((w) => keep.has(w.id) && !ok.has(w.id))
    if (kept.length) out.push({ label: t('assign.current'), list: kept })
  }
  return out
})

// 选了带队人，就把他从参与人员里去掉（带队人本身就算参与）
watch(() => form.lead_worker_id, (id) => {
  if (id && form.worker_ids?.includes(id)) form.worker_ids = form.worker_ids.filter((x) => x !== id)
})

const fullscreen = isNarrow()
const preparing = ref(false)
async function addPhotos(files) {
  preparing.value = true
  try {
    photos.value.push(...(await preparePhotos(files)))
  } finally {
    preparing.value = false
  }
}

// 完成时间：不能早于开始，也不能晚于现在（用户 2026-12-01；服务器那边晚 5 分钟以内按现在记，这里一样宽）
function endError() {
  if (!form.end_at) return ''
  if (form.start_at && form.end_at < form.start_at) return '< ' + t('task.start')
  if (dayjs(form.end_at).isAfter(dayjs().add(5, 'minute'))) return t('task.endFuture')
  return ''
}

// 推荐人员：点一个人 = 没带队人时设为带队人，否则加进参与人员
const recQuery = computed(() => ({
  task_id: byTask.value ? props.task.id : null,
  team_id: byTask.value ? null : fixedTeam.value,
  // 和「归属班次」一致：选了班组 / 班次，就推荐那个班次的人
  ...(!props.task && !form.booked ? { team_chosen: teamChosen.value, ...slotBody(slotPick.value) } : {}),
  equipment_id: form.equipment_id || null, part_id: form.devices[0]?.part_id || null, kind: form.kind,
  text: (form.content || '').slice(0, 500),
}))
function pickRec(id) {
  if (form.lead_worker_id === id || form.worker_ids.includes(id)) return
  if (!form.lead_worker_id) form.lead_worker_id = id
  else form.worker_ids = [...form.worker_ids, id]
}

async function save() {
  if (!form.content?.trim() || !workPlanOk.value) return
  if (planError.value || (form.booked && planChanged.value && preview.value?.note_code)) return
  if (!form.booked && endError()) return
  saving.value = true
  try {
    if (props.task) await saveEdit()
    else await saveNew()
  } catch (err) {
    if (props.task) throw err // 编辑表单的错误由 API 拦截器显示
    const detail = err.response?.data?.detail
    if (detail === 'shift no longer available') { slotPick.value = null; slotRefresh.value++ }
    ElMessage.error(typeof detail === 'string' ? translateError(detail, locale.value, t)
      : Array.isArray(detail) && detail.length ? translateValidation(detail, locale.value, t) : t('common.requestFailed'))
  } finally {
    saving.value = false
  }
}

async function saveNew() {
  equipmentChanged(form.equipment_ids)
  const body = {
    client_id: form.client_id, content: form.content.trim(), lang: locale.value,
    worker_ids: form.worker_ids, lead_worker_id: form.lead_worker_id || null, status: form.status, start_at: form.start_at || null,
    equipment_ids: [...form.equipment_ids], devices: devicesBody(false), kind: form.kind, transferable: form.transferable,
    end_at: form.end_at || null, leftover: form.leftover?.trim() || null,
    recorded_at: new Date().toISOString(), work_plan: planBody(form.work_plan),
    ...(chooseTeam.value ? { team_id: form.team_id, team_chosen: teamChosen.value } : {}),
    // 选了班组或亲手选了班次：表单上显示归哪个班就归哪个班；「自动」没动过的按保存时间算
    ...(!form.booked ? slotBody(slotPick.value ?? (teamChosen.value ? slotId(slot.value) : null)) : {}),
    ...(form.booked ? {
      planned_at: form.planned_at, lead_minutes: form.lead_minutes, plan_auto: form.plan_auto,
      status: 'not_started', start_at: null, end_at: null,
      ...(autoBooking.value ? { worker_ids: [], lead_worker_id: null } : { team_id: fixedTeam.value }),
    } : {}),
  }
  const task = await outbox.submitTask(body, photos.value)
  visible.value = false
  if (task) {
    ElMessage.success(t('task.created'))
    emit('saved', task)
  } else {
    ElMessage.warning({ message: t(outbox.queuedMsg()), duration: 5000 })
  }
}

async function saveEdit() {
  const o = original.value
  const patch = {}
  if (form.content.trim() !== o.content) Object.assign(patch, { content: form.content.trim(), lang: o.contentLang })
  if ((form.leftover || '').trim() !== (o.leftover || '')) {
    patch.leftover = form.leftover.trim()
    patch.leftover_lang = o.leftover ? o.leftoverLang : locale.value
  }
  if ([...form.worker_ids].sort().join() !== [...o.worker_ids].sort().join()) patch.worker_ids = form.worker_ids
  if ((form.lead_worker_id || null) !== (o.lead_worker_id || null)) patch.lead_worker_id = form.lead_worker_id || null
  const devices = devicesBody(true)
  if (form.equipment_ids.join() !== o.equipment_ids.join() || devices.some((d) => Object.keys(d).length > 1)) patch.devices = devices
  if (!props.task.project && JSON.stringify(planBody(form.work_plan)) !== JSON.stringify(planBody(o.work_plan))) patch.work_plan = planBody(form.work_plan)
  if (form.transferable !== o.transferable) patch.transferable = form.transferable
  if (form.kind !== o.kind) patch.kind = form.kind
  if (form.start_at !== o.start_at) patch.start_at = form.start_at || null
  if (form.end_at !== o.end_at) patch.end_at = form.end_at || null
  if (canBook.value && planChanged.value) {
    if (!form.booked) patch.planned_at = null
    else {
      if (form.planned_at !== o.planned_at) patch.planned_at = form.planned_at
      if (form.lead_minutes !== o.lead_minutes) patch.lead_minutes = form.lead_minutes
      if (form.plan_auto !== o.plan_auto) patch.plan_auto = form.plan_auto
      patch.start_at = patch.end_at = null
      if (autoBooking.value) {
        patch.worker_ids = []
        patch.lead_worker_id = null
      }
    }
  }
  // 改了原文、且这段有人工校对过的译文：问是重新翻译还是保留
  // 只有改的是原文时才有「保留译文」的选项；改的是某种译文的话，它成为新原文，另外两种必须重翻
  const srcLangOf = { content: props.task.source_lang, leftover: props.task.leftover_source_lang }
  const editLangOf = { content: o.contentLang, leftover: patch.leftover_lang }
  const touched = ['content', 'leftover'].filter((f) => f in patch && editLangOf[f] === srcLangOf[f])
  const hasManual = touched.some((f) => (props.task.manual_fields || []).some((m) => m.startsWith(f + '_')))
  if (hasManual) {
    try {
      await confirmBox(t('tr.keepOrRetranslate'), t('tr.keepOrRetranslateTitle'), {
        confirmButtonText: t('tr.retry'), cancelButtonText: t('tr.keep'), distinguishCancelAndClose: true, type: 'warning',
      })
      patch.retranslate = true
    } catch (action) {
      if (action !== 'cancel') return // 关掉对话框 = 不保存
      patch.retranslate = false
    }
  }
  if (Object.keys(patch).length) await api.patch(`/tasks/${props.task.id}`, patch)
  visible.value = false
  ElMessage.success(t('common.saved'))
  emit('saved', props.task)
}
</script>

<template>
  <el-dialog v-model="visible" data-enter="ctrl" :title="task ? t('task.edit') : t('task.new')" :fullscreen="fullscreen"
             width="min(640px, 96vw)" :close-on-click-modal="false" append-to-body>
    <el-form label-position="top" @submit.prevent>
      <el-form-item v-if="!task && chooseTeam" :label="t('task.team')">
        <!-- 「到时在班的主班组」：班组由系统到时决定，显示一个灰掉的框（和下拉框一样高，切换时不跳） -->
        <el-input v-if="autoBooking" class="booking-team-auto" :model-value="t('booking.autoTeam')" disabled />
        <el-select v-else :model-value="teamValue" class="task-team" @update:model-value="pickTeam">
          <el-option v-if="canAutoTeam && !form.booked" :label="autoLabel" :value="0" />
          <el-option v-for="tm in teamOptions" :key="tm.id" :label="localName(tm)" :value="tm.id" />
        </el-select>
      </el-form-item>
      <!-- 归属班次：保存前就看得到任务归哪个班；班组此刻没在上班、又刚下班不久时可以选补录还是下一个班。高度固定，页面不跳 -->
      <el-form-item v-if="!task" :label="t('assign.slot')">
        <div class="task-slot" aria-live="polite">
          <span v-if="form.booked" class="muted">{{ t('assign.slotBooked') }}</span>
          <el-radio-group v-else-if="slot?.options?.length > 1" :size="fullscreen ? 'small' : 'default'" :model-value="slotPick ?? slotId(slot)" @update:model-value="(id) => (slotPick = id)">
            <el-radio-button v-for="o in slot.options" :key="o.key" :value="slotId(o)">
              {{ slotLabel(o) }}<small v-if="o.key !== 'current'"> · {{ t('assign.slot_' + o.key) }}</small>
            </el-radio-button>
          </el-radio-group>
          <b v-else-if="slot">{{ slotLabel(slot) }}<template v-if="slot.team_id"> · {{ auth.teamLabel(slot.team_id) }}</template></b>
          <span v-else class="muted">{{ t('assign.slotAuto') }}</span>
        </div>
      </el-form-item>
      <el-form-item v-if="assignOnly" :label="t('task.content')">{{ form.content }}</el-form-item>
      <template v-else>
        <el-form-item :label="t('task.content')" required>
          <el-input v-model="form.content" type="textarea" :autosize="{ minRows: 3, maxRows: 10 }"
                    :placeholder="t('task.contentPh')" maxlength="5000" />
        </el-form-item>
        <el-form-item :label="t('task.kind')">
          <el-radio-group v-model="form.kind" size="small">
            <el-radio-button v-for="k in ['fault', 'maintenance', 'inspection', 'other']" :key="k" :value="k">{{ t('task.kinds.' + k) }}</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item :label="t('eq.one')">
          <el-select :model-value="form.equipment_ids" @update:model-value="equipmentChanged"
                     multiple filterable clearable :reserve-keyword="false" :placeholder="t('devres.pick')" style="width: 100%">
            <el-option v-for="e in equipment" :key="e.id" :label="eqLabel(e)" :value="e.id" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="form.devices.length" :label="t('devres.title')" class="task-form-devices">
          <TaskDevices :rows="form.devices" :kind="form.kind" :default-category="defaultCategory" @change="deviceChanged" />
        </el-form-item>
        <template v-if="!task?.project">
          <WorkPlanFields v-model="form.work_plan" :started="!!task?.start_at || task?.status === 'in_progress'" />
        </template>
        <el-form-item v-else :label="t('workPlan.label')">
          <div><WorkPlanBadge :plan="task.work_plan" /><p class="muted small">{{ t('workPlan.projectHint') }}</p></div>
        </el-form-item>
        <el-form-item v-if="canBook && !maintenanceWaiting">
          <el-switch v-model="form.booked" class="booking-switch" :active-text="t('booking.switch')" />
        </el-form-item>
        <template v-if="form.booked">
          <div class="two">
            <el-form-item :label="t('booking.start')" required>
              <DateTimeField v-model="form.planned_at" :value-format="DT" format="MM-DD HH:mm"
                             :disabled-date="disablePlanDay" :min="dayjs()" :max="planLimit(dayjs())" :show-now="false" style="width: 100%" />
            </el-form-item>
            <el-form-item :label="t('booking.lead')">
              <el-input-number v-model="form.lead_minutes" :min="0" :max="720" :precision="0" />
            </el-form-item>
          </div>
          <el-form-item :label="t('booking.receiver')">
            <div>
              <el-radio-group v-model="form.plan_auto" size="small">
                <el-radio-button v-if="canAuto" :value="true">{{ t('booking.auto') }}</el-radio-button>
                <el-radio-button :value="false">{{ t('booking.fixed') }}</el-radio-button>
              </el-radio-group>
              <small v-if="task && !autoBooking" class="booking-team">{{ localName(auth.teamById(fixedTeam)) }}</small>
            </div>
          </el-form-item>
          <div class="booking-preview muted small" aria-live="polite" :title="previewText">{{ previewText }}</div>
        </template>
      </template>
      <div class="hint muted small" aria-live="polite">
        <template v-if="autoBooking">{{ t('booking.assignLater') }}</template>
        <template v-else-if="assignable?.restricted">
          {{ t('assign.hint', { d: assignable.shift_date.slice(5), s: t('shift.' + assignable.shift_kind) }) }}
        </template>
      </div>
      <el-form-item v-if="!autoBooking" :label="t('lead.title')">
        <el-select v-model="form.lead_worker_id" filterable clearable :placeholder="t('lead.pick')" style="width: 100%">
          <el-option-group v-for="g in workerGroups" :key="g.label" :label="g.label">
            <el-option v-for="w in g.list" :key="w.id" :label="w.name" :value="w.id" />
          </el-option-group>
        </el-select>
      </el-form-item>
      <el-form-item v-if="!autoBooking" :label="t('lead.members')">
        <el-select v-model="form.worker_ids" multiple filterable :placeholder="t('task.noWorkers')" style="width: 100%">
          <el-option-group v-for="g in workerGroups" :key="g.label" :label="g.label">
            <el-option v-for="w in g.list" :key="w.id" :label="w.name" :value="w.id" :disabled="w.id === form.lead_worker_id" />
          </el-option-group>
        </el-select>
      </el-form-item>
      <TaskRecommend v-if="!autoBooking" :query="recQuery" :picked="[form.lead_worker_id, ...form.worker_ids]" @pick="pickRec" />
      <el-form-item v-if="!task && !form.booked && !maintenanceWaiting" :label="t('task.status')">
        <el-radio-group v-model="form.status">
          <el-radio-button v-for="s in ['not_started', 'in_progress', 'done']" :key="s" :value="s">{{ t(`status.${s}`) }}</el-radio-button>
        </el-radio-group>
        <small class="future-slot" aria-live="polite">{{ futureSlot ? t('assign.future', { s: slotLabel(slot) }) : '' }}</small>
      </el-form-item>
      <div v-if="!assignOnly && !form.booked && (!maintenanceWaiting || (task && !task.work_plan?.waiting))" class="two">
        <el-form-item :label="t('task.start')">
          <DateTimeField v-model="form.start_at" :value-format="DT" format="MM-DD HH:mm" style="width: 100%" />
        </el-form-item>
        <el-form-item :label="t('task.end')" :error="endError()">
          <DateTimeField v-model="form.end_at" :value-format="DT" format="MM-DD HH:mm" :max="'now'" style="width: 100%" />
        </el-form-item>
      </div>
      <!-- 项目子项目能不能移交跟着项目设置 -->
      <el-form-item v-if="!assignOnly && !task?.project" :label="t('task.transferable')">
        <div class="tr-row">
          <el-switch v-model="form.transferable" />
          <small class="muted">{{ form.transferable ? '' : t('task.transferableHint') }}</small>
        </div>
      </el-form-item>
      <el-form-item v-if="!assignOnly" :label="t('task.leftover')">
        <el-input v-model="form.leftover" type="textarea" :autosize="{ minRows: 2, maxRows: 6 }" maxlength="5000" />
      </el-form-item>
      <el-form-item v-if="!task" :label="t('photo.title')">
        <PhotoPicker @pick="addPhotos" />
        <LocalPhotos v-loading="preparing" :photos="photos" @remove="(i) => photos.splice(i, 1)" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">{{ t('common.cancel') }}</el-button>
      <el-button type="primary" :loading="saving || preparing" :disabled="noTeam || slotBusy || !form.content?.trim() || !workPlanOk || !!planError || (form.booked && planChanged && !!preview?.note_code)" @click="save">{{ t('common.save') }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.future-slot { width: 100%; min-height: 18px; line-height: 18px; color: var(--el-color-warning-dark-2); }
.task-slot { min-height: 34px; display: flex; align-items: center; line-height: 20px; }
/* 手机：两个班次各占一半，说明放第二行（塞语一行放不下，会折行把页面往下推） */
@media (max-width: 767px) {
  .task-slot { min-height: 44px; }
  .task-slot .el-radio-group { width: 100%; flex-wrap: nowrap; }
  .task-slot .el-radio-button { flex: 1; min-width: 0; }
  .task-slot :deep(.el-radio-button__inner) { width: 100%; height: 44px; padding: 5px 4px; line-height: 16px; }
  .task-slot small { display: block; }
}
.hint { margin: -6px 0 8px; min-height: 32px; }
.booking-preview { height: 52px; line-height: 16px; overflow: auto; margin-bottom: 8px; }
.booking-team { display: block; }
.booking-switch { height: auto; min-height: 32px; white-space: normal; }
.booking-switch :deep(.el-switch__label) { height: auto; line-height: 1.4; }
.booking-switch :deep(.el-switch__core) { flex: none; }
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 0 12px; }
@media (max-width: 480px) { .two { grid-template-columns: 1fr; } }
.tr-row { display: flex; align-items: center; gap: 10px; min-height: 32px; }
</style>
