<script setup>
import { menuName } from '../branding'
// 项目：一个项目下面多个子项目（子项目就是普通任务，出现在对应班组的交接班里）。
// 子项目分给班组（班长再安排人）或具体的人；可移交的项目，子项目本班没做完下班后自动交给下一班；全部完成（或废弃）才算完成。
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElDatePicker, ElDialog, ElDrawer, ElForm,
  ElFormItem, ElInput, ElMessage, ElOption, ElProgress,
  ElRadioButton, ElRadioGroup, ElSelect, ElSwitch, ElTabPane,
  ElTabs, ElTag,
} from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import dayjs from 'dayjs'
import api from '../api'
import { localName, localText } from '../i18n'
import { isNarrow } from '../format'
import { useAuth } from '../stores/auth'
import TaskCard from '../components/TaskCard.vue'
import DateTimeField from '../components/DateTimeField.vue'
import TaskDetail from '../components/TaskDetail.vue'
import TargetPicker from '../components/TargetPicker.vue'
import Inspections from './Inspections.vue'
import MaintenancePlanning from '../components/MaintenancePlanning.vue'
import WorkPlanFields from '../components/WorkPlanFields.vue'
import WorkPlanBadge from '../components/WorkPlanBadge.vue'
import EquipmentSparePreview from '../components/EquipmentSparePreview.vue'
import { isMaintenancePlan, planBody, planInput, validWorkPlan } from '../workPlanning'
import { useRoute, useRouter } from 'vue-router'

const { t, locale } = useI18n()
const auth = useAuth()
// 两个标签：项目 / 定期巡查（定期巡查有小项目时，每次派发生成一个项目）
const route = useRoute()
const router = useRouter()
const tabs = ['projects', 'inspections', 'maintenance']
const tab = ref(tabs.includes(route.query.tab) ? route.query.tab : 'projects')
watch(tab, (v) => router.replace({ query: { ...route.query, tab: v === 'projects' ? undefined : v } }))
watch(() => route.query.tab, (v) => { if (tabs.includes(v)) tab.value = v })
const maintenanceRef = ref()
const state = ref('open')
const rows = ref([])
const loading = ref(false)
let loadNo = 0
async function load() {
  const mine = ++loadNo
  loading.value = true
  try {
    const { data } = await api.get('/projects', { params: { state: state.value } })
    if (mine === loadNo) rows.value = data // 用方向键连着换筛选：旧的结果后到也不要
  } finally {
    if (mine === loadNo) loading.value = false
  }
}
watch(state, load)
onMounted(load)

// 选人用：员工名单 + 每个人下一个班
const workers = ref([])
const slots = ref({})
const equipment = ref([])
async function loadEquipment() { equipment.value = (await api.get('/equipment')).data }
async function loadPeople() {
  if (workers.value.length) return
  const [w, p] = await Promise.all([api.get('/workers'), api.get('/projects/people')])
  workers.value = w.data
  slots.value = Object.fromEntries(p.data.map((x) => [x.worker_id, x]))
}

const name = (p) => localText(p.name, p.source_lang).text
const pct = (p) => (p.total ? Math.round(((p.done + p.discarded) / p.total) * 100) : 0)
const overdue = (p) => !p.closed_at && (p.work_plan ? !p.work_plan.waiting && p.work_plan.due_at && dayjs(p.work_plan.due_at).isBefore(dayjs()) : p.deadline && p.deadline < dayjs().format('YYYY-MM-DD'))
// 计划开始时间还没到：子项目到「开始时间 - 提前分钟」才出现在待办里
const LEADS = [0, 15, 30, 60, 120, 240]
const pending = (p) => p.start_at && dayjs(p.start_at).isAfter(dayjs())
const startText = (p) => t('proj.startTag', { t: dayjs(p.start_at).format('MM-DD HH:mm') })
const pastDate = (d) => dayjs(d).isBefore(dayjs(), 'day')
async function setStart(patch) {
  const body = { ...patch }
  if ('start_at' in body) body.start_at = body.start_at ? new Date(body.start_at).toISOString() : null
  detail.value = (await api.patch(`/projects/${detail.value.id}`, body)).data
  load()
}

// ---------------- 新建 ----------------
const formOpen = ref(false)
const form = reactive({})
const blankSub = () => ({ content: '', target: { mode: 'team', team_id: (auth.user?.team_id && auth.defaultTeam) || null, worker_id: null } })
function openCreate() {
  Object.assign(form, { work_plan: planInput(null), name: '', equipment_id: null, transferable: true, deadline: null, start_at: null, lead_minutes: 30, team_id: auth.hasOwnTeamHere ? auth.user.team_id : auth.teams[0]?.id, subs: [blankSub()] })
  loadPeople()
  loadEquipment()
  formOpen.value = true
}
const subBody = (s) => ({ content: s.content.trim(), ...(s.target.mode === 'team' ? { team_id: s.target.team_id } : { worker_id: s.target.worker_id }) })
const subOk = (s) => s.content.trim() && (s.target.mode === 'team' ? s.target.team_id : s.target.worker_id)
const formOk = computed(() => form.name?.trim() && form.subs?.length && form.subs.every(subOk) && validWorkPlan(form.work_plan))
watch(() => form.work_plan?.mode, () => { if (isMaintenancePlan(form.work_plan)) form.start_at = null })
async function create() {
  const body = { name: form.name.trim(), equipment_id: form.equipment_id || null, lang: locale.value, transferable: form.transferable, deadline: form.work_plan?.mode === 'normal' ? form.deadline || null : null, work_plan: planBody(form.work_plan),
    start_at: form.start_at ? new Date(form.start_at).toISOString() : null, lead_minutes: form.lead_minutes,
    subs: form.subs.map(subBody), ...(auth.wide('project.manage') || !auth.hasOwnTeamHere ? { team_id: form.team_id } : {}) }
  const p = (await api.post('/projects', body)).data
  formOpen.value = false
  ElMessage.success(t('common.saved'))
  await load()
  openDetail(p.id)
}

// ---------------- 详情 ----------------
const detailOpen = ref(false)
const detail = ref(null)
async function openDetail(id) {
  detail.value = (await api.get(`/projects/${id}`)).data
  detailOpen.value = true
  loadEquipment()
  loadPeople()
}
// 从任务详情跳过来（「转成项目」、点任务上的 📁）：直接打开这个项目（已经在项目页时也一样）
watch(() => route.query.open, (v) => {
  const id = Number(v)
  if (!id) return
  tab.value = 'projects'
  openDetail(id).catch(() => {})
  router.replace({ query: { ...route.query, open: undefined } })
}, { immediate: true })
async function reloadDetail() {
  if (detail.value) detail.value = (await api.get(`/projects/${detail.value.id}`)).data
  load()
}
async function setEquipment(v) {
  detail.value = (await api.patch(`/projects/${detail.value.id}`, { equipment_id: v || null })).data
  load()
}
async function setTransferable(v) {
  detail.value = (await api.patch(`/projects/${detail.value.id}`, { transferable: v })).data
  load()
}
// 加子项目
const addOpen = ref(false)
const adding = ref([])
function openAdd() { adding.value = [blankSub()]; addOpen.value = true }
async function saveAdd() {
  detail.value = (await api.post(`/projects/${detail.value.id}/subs`, { lang: locale.value, subs: adding.value.map(subBody) })).data
  addOpen.value = false
  load()
}
// 改派
const asOpen = ref(false)
const asTask = ref(null)
const asOnly = ref(null)
const asTarget = reactive({ mode: 'person', team_id: null, worker_id: null })
function openAssign(task) {
  asTask.value = task
  Object.assign(asTarget, { mode: task.lead ? 'person' : 'team', team_id: task.team_id, worker_id: task.lead?.id ?? null })
  asOnly.value = null
  asOpen.value = true
  if (!task.current_shift || task.status !== 'not_started') return
  api.get('/assignable', { params: { task_id: task.id }, silent: true }).then(({ data }) => {
    if (!data.restricted || asTask.value !== task) return
    asOnly.value = { team_id: data.team_id, ids: data.worker_ids }
    // 原来的人现在不在岗：清掉，重新选
    if (asTarget.worker_id === task.lead?.id && !data.worker_ids.includes(asTarget.worker_id)) asTarget.worker_id = null
  }).catch(() => {}) // 查不到就都列出来，保存时服务器再检查
}
async function saveAssign() {
  await api.post(`/projects/${detail.value.id}/subs/${asTask.value.id}/assign`,
    asTarget.mode === 'team' ? { team_id: asTarget.team_id } : { worker_id: asTarget.worker_id })
  asOpen.value = false
  ElMessage.success(t('common.saved'))
  reloadDetail()
}
const planOpen = ref(false)
const editingPlan = ref(planInput(null))
const planSaving = ref(false)
function editPlan() { editingPlan.value = planInput(detail.value.work_plan); planOpen.value = true }
async function savePlan() {
  if (!validWorkPlan(editingPlan.value)) return
  planSaving.value = true
  try {
    detail.value = (await api.patch('/projects/' + detail.value.id, { work_plan: planBody(editingPlan.value), ...(isMaintenancePlan(editingPlan.value) ? { start_at: null } : {}), ...(editingPlan.value.mode === 'normal' ? {} : { deadline: null }) })).data
    planOpen.value = false
    ElMessage.success(t('common.saved'))
    await load()
  } finally { planSaving.value = false }
}
const taskOpen = ref(false)
const taskId = ref(null)
function openTask(task) { taskId.value = task.id; taskOpen.value = true }
const open = (s) => ['not_started', 'in_progress'].includes(s.status)
</script>

<template>
  <div class="page">
    <el-tabs v-model="tab">
      <el-tab-pane :label="menuName('projects')" name="projects" />
      <el-tab-pane :label="t('insp.title')" name="inspections" lazy />
      <el-tab-pane :label="t('workPlan.maintenanceTab')" name="maintenance" lazy />
    </el-tabs>
    <Inspections v-if="tab === 'inspections'" embedded @open-project="openDetail" />
    <MaintenancePlanning v-else-if="tab === 'maintenance'" ref="maintenanceRef" @open-task="(id) => openTask({ id })" />
    <template v-else>
    <div class="toolbar">
      <span style="flex: 1" />
      <el-radio-group v-model="state" size="small">
        <el-radio-button value="open">{{ t('proj.open') }}</el-radio-button>
        <el-radio-button value="closed">{{ t('proj.closed') }}</el-radio-button>
        <el-radio-button value="all">{{ t('proj.all') }}</el-radio-button>
      </el-radio-group>
      <el-button v-if="auth.can('project.manage')" type="primary" :icon="Plus" @click="openCreate">{{ t('proj.add') }}</el-button>
    </div>
    <p class="muted small">{{ t('proj.hint') }}</p>

    <div v-rove="'.pcard'" v-loading="loading" class="list">
      <div v-if="!rows.length && !loading" class="muted">{{ t('proj.none') }}</div>
      <div v-for="p in rows" :key="p.id" :class="['pcard', { done: p.closed_at, late: overdue(p) }]" @click="openDetail(p.id)">
        <div class="ptop">
          <b class="pname">{{ name(p) }}</b>
          <el-tag size="small" effect="plain">{{ localName(auth.teamById(p.team_id)) }}</el-tag>
          <el-tag v-if="!p.transferable" size="small" type="info">{{ t('proj.fixed') }}</el-tag>
          <el-tag v-if="p.closed_at" size="small" type="success">{{ t('proj.closedTag') }}</el-tag>
          <el-tag v-else-if="overdue(p)" size="small" type="danger">{{ t('proj.late') }}</el-tag>
          <el-tag v-if="p.closed_empty" size="small" type="info">{{ t('proj.emptyTag') }}</el-tag>
          <el-tag v-if="!p.closed_at && pending(p)" size="small" type="warning">⏰ {{ startText(p) }}</el-tag>
          <span class="muted small grow" />
          <span v-if="p.open_items && p.shift_date" class="muted small">{{ p.shift_date.slice(5) }} {{ t(`shift.${p.shift_kind}`) }}</span>
          <WorkPlanBadge :plan="p.work_plan" />
          <span v-if="p.deadline && !p.work_plan" class="muted small">{{ t('proj.deadline') }} {{ p.deadline }}</span>
        </div>
        <el-progress :percentage="pct(p)" :status="p.closed_at ? 'success' : undefined" :stroke-width="10" />
        <div class="muted small">{{ t('proj.counts', { done: p.done, total: p.total, open: p.open }) }}<template v-if="p.discarded"> · {{ t('proj.discarded', { n: p.discarded }) }}</template> · {{ $pn(p.created_by_name) }}</div>
      </div>
    </div>
    </template>

    <!-- 新建项目 -->
    <el-dialog v-model="formOpen" data-enter="ctrl" :title="t('proj.add')" width="min(760px, 96vw)" :fullscreen="isNarrow()" append-to-body :close-on-click-modal="false">
      <el-form label-width="auto">
        <el-form-item :label="t('proj.name')"><el-input v-model="form.name" maxlength="200" /></el-form-item>
        <el-form-item :label="t('spare.equipment')"><div class="col" style="width:100%"><el-select v-model="form.equipment_id" clearable filterable style="width:100%"><el-option v-for="e in equipment" :key="e.id" :value="e.id" :label="e.code+' · '+localText(e.name,e.source_lang).text" /></el-select><EquipmentSparePreview :equipment-id="form.equipment_id" /></div></el-form-item>
        <el-form-item v-if="auth.wide('project.manage') || !auth.hasOwnTeamHere" :label="t('proj.team')">
          <el-select v-model="form.team_id" style="width: 160px"><el-option v-for="tm in auth.teams" :key="tm.id" :label="localName(tm)" :value="tm.id" /></el-select>
        </el-form-item>
        <el-form-item :label="t('proj.transferable')">
          <div class="col">
            <el-switch v-model="form.transferable" />
            <small class="muted">{{ form.transferable ? t('proj.transferableHint') : t('proj.fixedHint') }}</small>
          </div>
        </el-form-item>
        <WorkPlanFields v-model="form.work_plan" />
        <el-form-item v-if="form.work_plan?.mode === 'normal'" :label="t('proj.deadline')"><el-date-picker v-model="form.deadline" value-format="YYYY-MM-DD" /></el-form-item>
        <el-form-item v-if="!isMaintenancePlan(form.work_plan)" :label="t('proj.start')">
          <div class="start-row">
            <DateTimeField v-model="form.start_at" format="YYYY-MM-DD HH:mm" :placeholder="t('proj.startNow')"
                           :disabled-date="pastDate" :min="dayjs().startOf('day')" clearable style="width: 210px" />
            <template v-if="form.start_at">
              <span>{{ t('proj.lead') }}</span>
              <el-select v-model="form.lead_minutes" style="width: 120px">
                <el-option v-for="n in LEADS" :key="n" :value="n" :label="t('proj.leadOpt', { n })" />
              </el-select>
            </template>
            <small class="muted">{{ t('proj.startHint') }}</small>
          </div>
        </el-form-item>
        <el-form-item :label="t('proj.subs')">
          <div class="subs">
            <div v-for="(s, i) in form.subs" :key="i" class="sub">
              <span class="no">{{ i + 1 }}</span>
              <div class="grow">
                <el-input v-model="s.content" type="textarea" :autosize="{ minRows: 1, maxRows: 4 }" :placeholder="t('proj.subPh')" maxlength="5000" />
                <TargetPicker v-model="s.target" :workers="workers" :slots="slots" class="mt4" />
              </div>
              <el-button v-if="form.subs.length > 1" link type="danger" @click="form.subs.splice(i, 1)">✕</el-button>
            </div>
            <el-button size="small" :icon="Plus" @click="form.subs.push(blankSub())">{{ t('proj.addSub') }}</el-button>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!formOk" @click="create">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>

    <!-- 项目详情 -->
    <el-drawer v-model="detailOpen" :size="isNarrow() ? '100%' : '640px'" :title="detail ? name(detail) : ''" append-to-body>
      <template v-if="detail">
        <div class="dhead">
          <div class="row"><el-select :model-value="detail.equipment_id" clearable filterable :disabled="!detail.can_manage" :placeholder="t('spare.equipment')" style="width:min(100%,320px)" @update:model-value="setEquipment"><el-option v-for="e in equipment" :key="e.id" :value="e.id" :label="e.code+' · '+localText(e.name,e.source_lang).text" /></el-select><EquipmentSparePreview :equipment-id="detail.equipment_id" /></div>
          <el-progress :percentage="pct(detail)" :status="detail.closed_at ? 'success' : undefined" :stroke-width="12" />
          <div class="muted small">{{ t('proj.counts', { done: detail.done, total: detail.total, open: detail.open }) }}<template v-if="detail.discarded"> · {{ t('proj.discarded', { n: detail.discarded }) }}</template></div>
          <div class="row">
            <el-tag effect="plain">{{ localName(auth.teamById(detail.team_id)) }}</el-tag>
            <span v-if="detail.deadline && !detail.work_plan" :class="{ red: overdue(detail) }">{{ t('proj.deadline') }} {{ detail.deadline }}</span>
            <el-tag v-if="detail.closed_at" type="success">{{ t('proj.closedTag') }} {{ dayjs(detail.closed_at).format('MM-DD HH:mm') }}</el-tag>
            <el-tag v-if="detail.closed_empty" type="info">{{ t('proj.emptyTag') }}</el-tag>
          </div>
          <div class="row">
            <WorkPlanBadge :plan="detail.work_plan" />
            <el-button v-if="detail.can_manage && !detail.closed_at && !detail.open_items" size="small" @click="editPlan">{{ t('workPlan.editPlan') }}</el-button>
          </div>
          <div v-if="!isMaintenancePlan(detail.work_plan) && !detail.open_items && !detail.closed_at && (detail.can_manage || detail.start_at)" class="row">
            <span>{{ t('proj.start') }}</span>
            <DateTimeField :model-value="detail.start_at ? new Date(detail.start_at) : null" format="YYYY-MM-DD HH:mm"
                           :placeholder="t('proj.startNow')" :disabled-date="pastDate" :min="dayjs().startOf('day')" :disabled="!detail.can_manage"
                           clearable size="small" style="width: 190px" @update:model-value="(v) => setStart({ start_at: v })" />
            <el-select v-if="detail.start_at" :model-value="detail.lead_minutes" :disabled="!detail.can_manage" size="small" style="width: 180px"
                       @update:model-value="(v) => setStart({ lead_minutes: v })">
              <el-option v-for="n in LEADS" :key="n" :value="n" :label="t('proj.lead') + ' ' + t('proj.leadOpt', { n })" />
            </el-select>
          </div>
          <div class="row">
            <el-switch :model-value="detail.transferable" :disabled="!detail.can_manage" @change="setTransferable" />
            <span>{{ detail.transferable ? t('proj.transferableHint') : t('proj.fixedHint') }}</span>
          </div>
          <div v-if="detail.name.zh || detail.name.sr || detail.name.en" class="muted small">
            <template v-for="l in ['zh', 'sr', 'en'].filter((x) => x !== locale && detail.name[x])" :key="l">{{ l.toUpperCase() }}: {{ detail.name[l] }}　</template>
          </div>
        </div>
        <div class="subhead">
          <h4>{{ t('proj.subs') }}</h4>
          <el-button v-if="detail.can_add" size="small" :icon="Plus" @click="openAdd">{{ t('proj.addSub') }}</el-button>
        </div>
        <div v-rove="'.card'">
          <div v-for="s in detail.subs" :key="s.id" class="drow">
            <TaskCard :task="s" class="grow" @click="openTask(s)" />
            <el-button v-if="detail.can_manage && open(s)" size="small" link type="primary" @click="openAssign(s)">{{ t('proj.reassign') }}</el-button>
          </div>
        </div>
      </template>
    </el-drawer>

    <el-dialog v-model="addOpen" data-enter="ctrl" :title="t('proj.addSub')" width="min(640px, 96vw)" append-to-body>
      <div class="subs">
        <div v-for="(s, i) in adding" :key="i" class="sub">
          <span class="no">{{ i + 1 }}</span>
          <div class="grow">
            <el-input v-model="s.content" type="textarea" :autosize="{ minRows: 1, maxRows: 4 }" :placeholder="t('proj.subPh')" />
            <TargetPicker v-model="s.target" :workers="workers" :slots="slots" class="mt4" />
          </div>
          <el-button v-if="adding.length > 1" link type="danger" @click="adding.splice(i, 1)">✕</el-button>
        </div>
        <el-button size="small" :icon="Plus" @click="adding.push(blankSub())">{{ t('proj.addSub') }}</el-button>
      </div>
      <template #footer>
        <el-button @click="addOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!adding.every(subOk)" @click="saveAdd">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="asOpen" data-enter="ctrl" :title="t('proj.reassign')" width="min(480px, 94vw)" append-to-body>
      <p v-if="asTask" class="muted small">{{ localText(asTask.content, asTask.source_lang).text }}</p>
      <TargetPicker v-model="asTarget" :workers="workers" :slots="slots" :only="asOnly" />
      <p class="muted small">{{ t('proj.reassignHint') }}</p>
      <template #footer>
        <el-button @click="asOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="asTarget.mode === 'team' ? !asTarget.team_id : !asTarget.worker_id" @click="saveAssign">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="planOpen" data-enter="ctrl" :title="t('workPlan.editPlan')" width="min(540px, 94vw)" append-to-body>
      <el-form label-position="top"><WorkPlanFields v-model="editingPlan" :started="detail?.subs?.some((s) => s.start_at || s.status === 'in_progress')" /></el-form>
      <template #footer>
        <el-button @click="planOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="planSaving" :disabled="!validWorkPlan(editingPlan)" @click="savePlan">{{ t('workPlan.savePlan') }}</el-button>
      </template>
    </el-dialog>
    <TaskDetail v-model="taskOpen" :task-id="taskId" @changed="() => { reloadDetail(); maintenanceRef?.load() }" />
  </div>
</template>

<style scoped>
.toolbar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; }
.grow { flex: 1; min-width: 0; }
.list { display: flex; flex-direction: column; gap: 10px; min-height: 80px; }
.pcard { background: var(--el-bg-color); border-radius: 8px; padding: 12px 14px; cursor: pointer; border-left: 4px solid var(--el-color-primary); display: flex; flex-direction: column; gap: 6px; }
.pcard.done { border-left-color: var(--el-color-success); opacity: .85; }
.pcard.late { border-left-color: var(--el-color-danger); }
.pcard:hover .pname { color: var(--el-color-primary); }
.ptop { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.pname { font-size: 15px; }
.col { display: flex; flex-direction: column; gap: 2px; }
.subs { display: flex; flex-direction: column; gap: 10px; width: 100%; }
.sub { display: flex; gap: 8px; align-items: flex-start; }
.no { width: 20px; text-align: right; color: var(--el-text-color-secondary); padding-top: 6px; }
.mt4 { margin-top: 4px; }
.dhead { display: flex; flex-direction: column; gap: 8px; margin-bottom: 10px; }
.row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; font-size: 13px; }
.start-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; width: 100%; }
.start-row .muted { flex-basis: 100%; line-height: 1.5; }
.red { color: var(--el-color-danger); }
.subhead { display: flex; align-items: center; justify-content: space-between; margin: 8px 0; }
.subhead h4 { margin: 0; }
.drow { display: flex; gap: 6px; align-items: center; margin-bottom: 8px; }
</style>
