<script setup>
import { ElAlert, ElButton, ElCard } from 'element-plus'
// 首页：未闭环警示 → 当前在班 / 下一个接班（含在岗人数，点开看人员状态）→ 今日排班（默认收起，
// 点里面的班组 = 在下面看它的交接班）→ 交接班（合并在首页）
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'
import api from '../api'
import { onNetworkRecovery } from '../net'
import { localName } from '../i18n'
import { useAuth } from '../stores/auth'
import { warmTasks } from '../offline'
import ShiftTag from '../components/ShiftTag.vue'
import TaskCard from '../components/TaskCard.vue'
import TaskDetail from '../components/TaskDetail.vue'
import TaskForm from '../components/TaskForm.vue'
import HandoverBoard from '../components/HandoverBoard.vue'
import DutyDrawer from '../components/DutyDrawer.vue'
import HomeSection from '../components/HomeSection.vue'
import RepairCardsDialog from '../components/RepairCardsDialog.vue'

const { t } = useI18n()
const auth = useAuth()
const now = ref(null)
const duty = ref({ current: null, next: null })
const overdue = ref([])
const today = ref(null)
const boardRef = ref()

async function load() {
  const [od, nw] = await Promise.all([api.get('/overdue'), api.get('/shifts/now')])
  overdue.value = od.data
  if (!od.headers['x-from-cache']) setTimeout(() => warmTasks(api, od.data.map((x) => x.id)), 2500) // 离线也能打开
  now.value = nw.data
  const d = now.value.current.shift_date
  const [cal, cur, nxt] = await Promise.all([
    api.get('/shifts/calendar', { params: { start: d, end: d } }),
    api.get('/duty', { params: { which: 'current' } }),
    api.get('/duty', { params: { which: 'next' } }),
  ])
  today.value = cal.data[0]
  duty.value = { current: cur.data, next: nxt.data }
}

// 管理员：备份失败、磁盘快满等报警（服务停了由服务器上的看门狗弹窗）
const alerts = ref([])
async function loadAlerts() {
  if (!auth.isAdmin) return
  try { alerts.value = (await api.get('/alerts', { silent: true })).data } catch { /* 离线时不显示 */ }
}
function alertText(a) {
  if (a.code === 'disk_low') return t('alert.disk', { path: a.path, gb: a.free_gb, pct: a.free_pct })
  if (a.code === 'backup_failed') return t('alert.backupFailed', { at: a.at || '' }) + (a.message ? ' · ' + a.message : '')
  if (a.code === 'backup_old') return t('alert.backupOld', { at: a.at || '?' })
  return t('alert.backupNever')
}

const exams = ref(0) // 现在能考的考试
async function loadExams() {
  if (auth.isAdmin) return
  try { exams.value = (await api.get('/exams/mine/summary', { silent: true })).data.open } catch { /* 离线时不显示 */ }
}

const cardsWaiting = ref(0) // 等我确认的维修经验卡
const cardsOpen = ref(false)
const cardsRef = ref()
let cardsRequest = 0
async function loadCards() {
  if (!auth.can('experience.confirm')) return
  const mine = ++cardsRequest
  try {
    const { data } = await api.get('/experience-cards/pending', { params: { limit: 1 }, silent: true })
    if (mine === cardsRequest) cardsWaiting.value = data.count
  } catch { /* 离线时不显示 */ }
}

let timer
onNetworkRecovery(() => { refreshAll(); loadExams(); loadCards(); return loadAlerts() })
onMounted(() => {
  load()
  loadAlerts()
  loadExams()
  loadCards()
  timer = setInterval(() => { refreshAll(); loadAlerts(); loadCards() }, 60_000)
})
onUnmounted(() => clearInterval(timer))

const fmt = (s) => dayjs(s.slice(0, 16)).format('MM-DD HH:mm')
// 卡片上显示这个班次合在一起的所有班组（主班组在前），和交接班里合并显示的一致
const mainTeam = (s) => [...s.team_ids].sort((a, b) => !!auth.teamById(b)?.is_main - !!auth.teamById(a)?.is_main)
  .map((id) => localName(auth.teamById(id))).join(' + ')
// 交接班看哪个班组：0 = 默认；在「今日排班」里点班组切换
const boardTeam = ref(0)
// 主班组（本车间1～4班）作为入口，常白班等任务由交接班接口合并。
// 没有配置主班组的车间仍保留可用入口。
const todayTeams = computed(() => {
  const main = auth.teams.filter((team) => team.is_main)
  return main.length ? main : auth.teams
})
function viewTeam(id) {
  boardTeam.value = id
}
const cards = computed(() => now.value && [
  { key: 'current', s: now.value.current, d: duty.value.current },
  { key: 'next', s: now.value.next, d: duty.value.next },
])

// ---- 人员状态 / 快捷添加任务 ----
const dutyOpen = ref(false)
const dutyWhich = ref('current')
function openDuty(which) {
  dutyWhich.value = which
  dutyOpen.value = true
}
const formOpen = ref(false)
const preset = ref(null)
function quickAdd(p) {
  preset.value = p
  formOpen.value = true
}
const drawerRef = ref()
// 任务有变化（新建、改状态、移交……）：卡片人数、交接班、打开着的人员状态都刷新
function refreshAll() {
  load()
  boardRef.value?.load()
  if (dutyOpen.value) drawerRef.value?.load()
}
const afterAdd = refreshAll
function detailChanged() { refreshAll(); loadCards(); cardsRef.value?.load() }

const detailOpen = ref(false)
const detailId = ref(null)
function open(id) {
  detailId.value = id
  detailOpen.value = true
}
</script>

<template>
  <div v-rove="'.card, .shift-card, .hb-fmain, .hb-group'" class="page">
    <h1 class="page-title">{{ t('home.welcome', { name: $pn(auth.user?.full_name) }) }}</h1>
    <HomeSection v-if="alerts.length" section="system-alerts" :title="t('home.systemAlerts')" :count="alerts.length">
    <el-alert v-for="(a, i) in alerts" :key="i" type="error" show-icon :closable="false" class="sys-alert"
              :title="alertText(a)">
      <router-link to="/settings">{{ t('alert.go') }} →</router-link>
    </el-alert>
    </HomeSection>
    <el-alert v-if="exams" type="warning" show-icon :closable="false" class="sys-alert" :title="t('exam.homeOpen', { n: exams })">
      <router-link :to="{ name: 'exams', query: { tab: 'mine' } }">{{ t('exam.homeGo') }} →</router-link>
    </el-alert>
    <el-alert v-if="cardsWaiting || cardsOpen" type="info" show-icon :closable="false" class="sys-alert" :title="t('rcard.home', { n: cardsWaiting })">
      <el-button link type="primary" @click="cardsOpen = true">{{ t('rcard.homeGo') }} →</el-button>
    </el-alert>
    <!-- 未闭环警示：标红置顶 -->
    <HomeSection v-if="overdue.length" section="overdue" :title="t('overdue.title')" :count="overdue.length" class="overdue">
      <div class="od-list">
        <TaskCard v-for="task in overdue" :key="task.id" :task="task" show-handover-count @click="open(task.id)" />
      </div>
    </HomeSection>


    <div v-if="cards" class="cards">
      <HomeSection v-for="c in cards" :key="c.key" :section="'shift-' + c.key" :title="t(`shift.${c.key}`)"
                   :class="['home-shift-section', c.key]">
        <template #actions><el-button link type="primary" @click="openDuty(c.key)">{{ t('home.viewPeople') }}</el-button></template>
        <el-card shadow="never" :class="['shift-card', { mine: c.s.team_ids.includes(auth.user?.team_id) }]"
                 role="button" tabindex="0" :aria-label="t('home.viewPeople')" @click="openDuty(c.key)"
                 @keydown.enter.prevent="openDuty(c.key)" @keydown.space.prevent="openDuty(c.key)">
        <div class="teams">{{ mainTeam(c.s) }}</div>
        <div class="meta"><ShiftTag :kind="c.s.kind" /> {{ fmt(c.s.start) }} – {{ fmt(c.s.end) }}
          <!-- 下一个接班有预订任务：放在时间这一行末尾，不另占一行（两张卡片的人数行要对齐） -->
          <span v-if="c.key === 'next' && c.d?.planned_count" class="home-booked-count">⏰ {{ t('booking.count', { n: c.d.planned_count }) }}</span>
        </div>
        <!-- 两行：管理人员、电工（班组里的人），各自在岗 / 忙碌 / 已安排 / 空闲 -->
        <div class="counts" :class="{ pending: !c.d }" :aria-hidden="!c.d">
          <!-- 网格：标签一列、在岗 / 忙碌 / 已安排 / 空闲各一列，两行上下对齐（塞语标签长短差很多）；手机上标签单独一行 -->
          <span class="who mgr">👔 {{ t('duty.mgrShort') }}</span>
          <span class="cnt">{{ t('duty.onDuty', { n: c.d?.counts.managers ?? 0 }) }}</span>
          <span class="cnt busy">{{ t('duty.busy', { n: c.d?.counts.managers_busy ?? 0 }) }}</span>
          <span class="cnt assigned">{{ t('duty.assigned', { n: c.d?.counts.managers_assigned ?? 0 }) }}</span>
          <span class="cnt idle">{{ t('duty.idle', { n: c.d?.counts.managers_idle ?? 0 }) }}</span>
          <span class="who">👷 {{ t('duty.staffShort') }}</span>
          <span class="cnt">{{ t('duty.onDuty', { n: c.d?.counts.on_duty ?? 0 }) }}</span>
          <span class="cnt busy">{{ t('duty.busy', { n: c.d?.counts.busy ?? 0 }) }}</span>
          <span class="cnt assigned">{{ t('duty.assigned', { n: c.d?.counts.assigned ?? 0 }) }}</span>
          <span class="cnt idle">{{ t('duty.idle', { n: c.d?.counts.idle ?? 0 }) }}</span>
          <span class="extra">
            <span :class="{ pending: !c.d?.counts.absent }" class="cnt absent">{{ t('duty.absent', { n: c.d?.counts.absent ?? 0 }) }}</span>
            <span :class="{ pending: !c.d?.counts.off_hours }" class="cnt absent">{{ t('duty.offHours', { n: c.d?.counts.off_hours ?? 0 }) }}</span>
            <span class="hint">{{ t('duty.clickHint') }} ›</span>
          </span>
        </div>
        </el-card>
      </HomeSection>
    </div>

    <HomeSection v-if="today" section="today" :title="t('home.today') + ' · ' + today.day"
                 :default-open="false" legacy-key="home_today_open" class="today">
        <div class="muted small">{{ t('home.todayHint') }}</div>
        <div v-rove class="today-grid">
          <button v-for="team in todayTeams" :key="team.id" type="button" @click="viewTeam(team.id)"
                  :class="['today-item', { mine: team.id === auth.user?.team_id, on: team.id === boardTeam }]">
            <span>{{ localName(team) }}</span>
            <ShiftTag :kind="today.shifts[team.id]" />
          </button>
        </div>
    </HomeSection>

    <HandoverBoard ref="boardRef" :team-id="boardTeam" @changed="refreshAll" @reset="boardTeam = 0" />


    <DutyDrawer ref="drawerRef" v-model="dutyOpen" :which="dutyWhich" @add="quickAdd" @open-task="open"
                @loaded="(w, d) => (duty[w] = d)" />
    <TaskForm v-model="formOpen" :preset="preset" @saved="afterAdd" />
    <RepairCardsDialog ref="cardsRef" v-model="cardsOpen" @changed="loadCards" @open-task="open" />
    <TaskDetail v-model="detailOpen" :task-id="detailId" @changed="detailChanged" />
  </div>
</template>

<style scoped>
.sys-alert { margin-bottom: 10px; }
.sys-alert a { color: var(--el-color-primary); text-decoration: none; }
.overdue { margin-bottom: 12px; border: 1px solid var(--el-color-danger); }
.overdue :deep(.home-section-header) { background: var(--el-color-danger-light-9); padding: 10px 16px; }
.overdue :deep(.home-section-toggle) { color: var(--el-color-danger); }
.od-list { display: flex; flex-direction: column; gap: 8px; max-height: 50vh; overflow: auto; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; margin-bottom: 4px; }
.home-shift-section { margin: 0; }
.shift-card { cursor: pointer; container-type: inline-size; border: 0; }
.shift-card:focus-visible { outline: 2px solid var(--el-color-primary); outline-offset: 2px; }
.shift-card :deep(.el-card__body) { padding: 2px 4px 4px; }
.shift-card .label { color: var(--el-text-color-secondary); font-size: 13px; }
.shift-card .teams { font-size: 26px; font-weight: 600; margin: 6px 0; }
.shift-card .meta { color: var(--el-text-color-regular); display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.home-shift-section.current { border-left: 4px solid var(--el-color-success); }
.home-booked-count { font-size: 12px; color: var(--el-color-warning); white-space: nowrap; }
.home-shift-section.next { border-left: 4px solid var(--el-color-primary); }
.mine .teams, .today-item.mine span { color: var(--el-color-primary); }
.counts { display: grid; grid-template-columns: max-content repeat(4, max-content); gap: 4px 8px;
  align-items: center; margin-top: 10px; font-size: 13px; }
.counts .who { font-weight: 600; white-space: nowrap; }
.counts .cnt { white-space: nowrap; }
.counts .pending, .counts.pending { visibility: hidden; }
.counts .extra { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 4px 8px; align-items: center; min-width: 0; }
@container (max-width: 475px) {
  .counts { grid-template-columns: repeat(4, max-content); justify-content: space-between; }
  .counts .who { grid-column: 1 / -1; }
}
@container (max-width: 370px) {
  .counts { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@container (max-width: 305px) {
  .counts .hint { flex-basis: 100%; text-align: end; }
}
.cnt { color: var(--el-text-color-primary); font-variant-numeric: tabular-nums; }
.who.mgr { color: var(--el-color-primary); }
.cnt.busy { color: var(--warn-text); }
.cnt.assigned { color: var(--el-color-primary); }
.cnt.idle { color: var(--ok-text); }
.cnt.absent { color: var(--el-text-color-secondary); }
.hint { margin-left: auto; color: var(--el-color-primary); font-size: 12px; }
.today { margin: 12px 0 4px; }
.today :deep(.el-collapse-item__header), .today :deep(.el-collapse-item__wrap) { border-bottom: 0; }
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; margin-bottom: 8px; }
.today-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; }
.today-item { display: flex; justify-content: space-between; align-items: center; padding: 8px 10px; background: var(--el-fill-color-light); border-radius: 6px;
  border: 0; font: inherit; color: inherit; cursor: pointer; text-align: left; }
.today-item:hover, .today-item.on { background: var(--el-color-primary-light-9); }
.today-item.mine { outline: 1px solid var(--el-color-primary); font-weight: 600; }
.today-item:focus-visible { outline: 3px solid var(--el-color-primary); outline-offset: 2px; }
</style>
