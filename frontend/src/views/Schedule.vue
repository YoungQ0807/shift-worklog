<script setup>
import HoursRanges from '../components/HoursRanges.vue'
import TeamShiftPreview from '../components/TeamShiftPreview.vue'
import RowActions from '../components/RowActions.vue'
import { useActionsWidth } from '../rowActions'
import { computed, inject, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElAlert, ElButton, ElDatePicker, ElDialog, ElDropdown, ElDropdownItem, ElDropdownMenu, ElForm, ElFormItem, ElIcon, ElInput, ElMessage, ElOption, ElRadioButton, ElRadioGroup, ElSelect, ElTable, ElTableColumn } from 'element-plus'
import { ArrowDown } from '@element-plus/icons-vue'
import dayjs from 'dayjs'
import { confirmBox } from '../confirm'
import api from '../api'
import { localName } from '../i18n'
import { isNarrow } from '../format'
import { useAuth } from '../stores/auth'
import ShiftTag from '../components/ShiftTag.vue'
import WhyPanel from '../components/WhyPanel.vue'
import WhyDialog from '../components/WhyDialog.vue'
import ScheduleGuide from '../components/ScheduleGuide.vue'
import { useRoute, useRouter } from 'vue-router'
import { fullHours, joinRanges, shortEntry, toRanges } from '../cycle'

const { t, tm, locale } = useI18n()
const actW1 = useActionsWidth(() => [t('schedule.restore')])
const auth = useAuth()
const route = useRoute()
const router = useRouter()
// 从「怎么改排班？」「为什么？」的链接进来：?shift=班组 id&day=日期（打开这天的班组调班）
async function applyQuery() {
  const q = route.query
  if (route.name !== 'schedule' || !q.shift || !q.day) return // 正在离开时别处理下一页的参数
  if (month.value !== q.day.slice(0, 7)) {
    month.value = q.day.slice(0, 7) // watch(month) 会开始加载
    await nextTick()
    await loadingCal
    if (route.query !== q) return // 等的时候已经去了别处
  }
  openTeamShift(Number(q.shift), q.day)
  if (route.query === q) router.replace({ query: {} }) // 刷新页面时不再自动弹出
}
watch(() => route.query, applyQuery)
// 「设置」下拉：班组管理 / 班次时间 / 节假日，各是一个子页面，按权限显示
const settings = computed(() => [
  ...(auth.deptOk('team.manage') ? [{ name: 'schedule-teams', label: t('schedule.teams') }] : []),
  ...(auth.isAdmin ? [{ name: 'schedule-config', label: t('schedule.config') }, { name: 'schedule-holidays', label: t('schedule.holidays') }] : []),
])

const people = inject('peopleState')
const month = ref(people.calMonth || dayjs().format('YYYY-MM'))
watch(month, (m) => { people.calMonth = m }, { flush: 'sync' })
const days = ref([])
const todayStr = dayjs().format('YYYY-MM-DD')
const WEEK = { zh: '日一二三四五六', sr: ['ned', 'pon', 'uto', 'sre', 'čet', 'pet', 'sub'], en: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'] }
const weekday = (d) => WEEK[locale.value][dayjs(d).day()]

const coverage = ref([])
const narrow = isNarrow() // 手机上日历列宽固定，免得加载后再算一次列宽（表头左右跳）
let loadingCal = null
let calRound = 0
const loadCalendar = () => (loadingCal = readCalendar())
async function readCalendar() {
  const mine = ++calRound
  const m = dayjs(month.value + '-01')
  const params = { start: m.format('YYYY-MM-DD'), end: m.endOf('month').format('YYYY-MM-DD') }
  const [c, cov] = await Promise.all([api.get('/shifts/calendar', { params }), api.get('/shifts/coverage', { params })])
  if (mine !== calRound) return // 又换了月份：旧的结果不要
  days.value = c.data
  coverage.value = cov.data
  // 表格第一次画出来时列宽还没算好（手机上会先窄后宽地跳一下）：等两帧算好列宽再显示
  if (!calReady.value) requestAnimationFrame(() => requestAnimationFrame(() => { calReady.value = true }))
}
const calReady = ref(false)
// 排班提醒：某个班次没有班组上 / 两个主班组同时上
const covText = (p) => {
  const d = `${p.day.slice(5)} ${weekday(p.day)}`
  const sh = t('shift.' + p.shift_kind)
  if (p.problem === 'nomain') return d + ' ' + sh + ' · ' + t('shiftPreview.nomain') + ' · ' + p.team_ids.map(id => localName(auth.teamById(id))).join(' + ')
  return p.problem === 'none' ? t('schedule.covNone', { d, s: sh })
    : t('schedule.covMulti', { d, s: sh, teams: p.team_ids.map((id) => localName(auth.teamById(id))).join(' + ') })
}
const covAt = computed(() => new Set(coverage.value.filter((p) => p.problem === 'none').map((p) => p.day)))
// 临时班组有效期以外显示为「未启用」
const teamActive = (team, day) => (!team.active_from || day >= team.active_from) && (!team.active_to || day <= team.active_to)
watch(month, loadCalendar)

// ---- 班组调班：管理员任何班组；班长本班组（临时调班），或和别的班组互换 ----
const changes = computed(() => days.value.flatMap((d) => Object.entries(d.changed || {}).map(([tid, was]) => (
  { day: d.day, team_id: Number(tid), shift: d.shifts[tid], was }))))
const tsOpen = ref(false)
const canShift = (teamId) => auth.teamOk('schedule.team_shift', teamId)
const canShiftAny = computed(() => auth.can('schedule.team_shift'))
const ts = reactive({ mode: 'set', team_id: null, team_b: null, range: [], shift_kind: 'day', note: '', ranges: [], why: null })
// 「为什么？」：不能调班的人点格子 → 弹窗；能调班的人在调班弹窗里展开看
const why = reactive({ open: false, team: 0, day: '', title: '' })
const tsWhyOpen = ref(false)
function openWhy(teamId, day) {
  Object.assign(why, { open: true, team: teamId, day, title: `${localName(auth.teamById(teamId))} · ${day}` })
}
// 自定义上班时间（shift_kind = 'hours' 时）
const tsHours = computed(() => joinRanges(ts.ranges))
function openTeamShift(teamId, day) {
  if (teamId != null && !canShift(teamId)) return auth.whyOk(teamId) ? openWhy(teamId, day) : undefined
  if (!canShiftAny.value) return
  const d = day || todayStr
  const cur = days.value.find((x) => x.day === d)
  const team = teamId ?? (auth.hasOwnTeamHere ? auth.user.team_id : auth.teams[0]?.id)
  const curHours = cur && teamId && cur.hours?.[teamId]
  Object.assign(ts, { mode: 'set', team_id: team, team_b: null, range: [d, d],
    shift_kind: curHours ? 'hours' : (cur && teamId && cur.shifts[teamId]) || 'day', note: '',
    ranges: toRanges(curHours, '07:00-12:00,14:00-17:00'),
    why: teamId != null ? { team: teamId, day: d } : null })
  tsWhyOpen.value = false
  tsOpen.value = true
}
const impact = ref(null)
const savingShift = ref(false)
let previewRound = 0
watch([tsOpen, () => auth.dept], () => {
  previewRound++
  impact.value = null
}, { flush: 'sync' })

async function previewShift() {
  if (savingShift.value) return
  const [start, end] = ts.range
  const change = ts.mode === 'swap'
    ? { team_a: ts.team_id, team_b: ts.team_b, start, end, note: ts.note }
    : { team_id: ts.team_id, start, end, note: ts.note,
        shift_kind: ts.shift_kind === 'hours' ? 'day' : ts.shift_kind,
        hours: ts.shift_kind === 'hours' ? tsHours.value : null }
  const round = ++previewRound
  savingShift.value = true
  try {
    const { data } = await api.post('/team-shifts/preview', change)
    if (round === previewRound) impact.value = { ...data, change }
  } catch { /* API interceptor displays the error */ }
  finally { savingShift.value = false }
}

async function confirmShift() {
  if (savingShift.value || !impact.value) return
  savingShift.value = true
  const { change, revision } = impact.value
  try {
    await api.post('/team-shifts/confirm', { change, revision })
    tsOpen.value = false
    ElMessage.success(t('common.saved'))
    await loadCalendar()
  } catch {
    // A response can be lost after a successful commit. Never retry a swap blindly.
    impact.value = null
    await loadCalendar().catch(() => {})
  } finally { savingShift.value = false }
}
async function restoreTeamShift(teamId, start, end) {
  try { await confirmBox(`${localName(auth.teamById(teamId))} · ${start === end ? start : `${start} ~ ${end}`}`, t('schedule.restore'), { type: 'warning' }) } catch { return }
  await api.delete('/team-shifts', { params: { team_id: teamId, start, end } })
  tsOpen.value = false
  ElMessage.success(t('common.saved'))
  loadCalendar()
}

onMounted(async () => {
  await loadCalendar()
  applyQuery()
})
</script>

<template>
  <div class="page">
    <div class="toolbar">
      <el-date-picker v-model="month" type="month" value-format="YYYY-MM" :clearable="false" />
      <el-button v-if="canShiftAny" type="primary" plain @click="openTeamShift(null)">{{ t('schedule.teamShift') }}</el-button>
      <span v-if="canShiftAny || auth.canWhy" class="muted">{{ canShiftAny ? t('schedule.clickHint') : t('schedule.clickWhy') }}</span>
      <el-dropdown v-if="settings.length" trigger="click" class="sched-set" @command="(name) => router.push({ name })">
        <el-button>{{ t('people.settings') }}<el-icon class="el-icon--right"><ArrowDown /></el-icon></el-button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item v-for="s in settings" :key="s.name" :command="s.name">{{ s.label }}</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
    <ScheduleGuide />
    <el-alert v-if="coverage.length" type="warning" :closable="false" show-icon class="cov" :title="t('schedule.covTitle')">
      <div v-for="(p, i) in coverage.slice(0, 8)" :key="i">{{ covText(p) }}</div>
      <div v-if="coverage.length > 8">…（{{ coverage.length }}）</div>
    </el-alert>
    <el-table v-rove="{ item: 'span.cell', start: '.is-today' }" :data="days" size="small" border :class="['cal', { hidden: !calReady }]" :row-class-name="({ row }) => [row.day === todayStr ? 'is-today' : '', covAt.has(row.day) ? 'is-gap' : ''].join(' ')">
      <el-table-column :label="t('schedule.date')" :width="narrow ? 86 : 110" fixed>
        <template #default="{ row }">{{ row.day.slice(5) }} <small :class="{ weekend: !row.workday }">{{ weekday(row.day) }}</small></template>
      </el-table-column>
      <el-table-column v-for="team in auth.teams" :key="team.id" :label="localName(team)" :width="narrow ? 84 : undefined" min-width="90" align="center">
        <template #default="{ row }">
          <span :class="['cell', { admin: canShift(team.id) || auth.whyOk(team.id), changed: row.changed?.[team.id] }]" @click="openTeamShift(team.id, row.day)">
            <ShiftTag v-if="teamActive(team, row.day)" :kind="row.shifts[team.id]" :short="narrow" />
            <small v-else class="muted">{{ t('schedule.inactive') }}</small>
            <small v-if="row.hours?.[team.id]" class="hrs" :title="fullHours(row.hours[team.id])">{{ shortEntry(row.hours[team.id], t) }}</small>
            <small v-if="row.by_members?.includes(team.id)" class="was" :title="t('schedule.byMembersHint')">{{ t('schedule.byMembers') }}</small>
            <small v-if="row.changed?.[team.id]" class="was">{{ t('schedule.changedFrom', { s: t('shift.' + row.changed[team.id]) }) }}</small>
          </span>
        </template>
      </el-table-column>
    </el-table>
    <template v-if="changes.length">
      <h4>{{ t('schedule.listTitle') }}</h4>
      <el-table :data="changes" size="small" style="max-width: 640px">
        <el-table-column prop="day" :label="t('schedule.date')" width="120" />
        <el-table-column :label="t('task.team')" width="100"><template #default="{ row }">{{ localName(auth.teamById(row.team_id)) }}</template></el-table-column>
        <el-table-column :label="t('schedule.shiftTo')"><template #default="{ row }"><ShiftTag :kind="row.shift" /> <small class="muted">{{ t('schedule.changedFrom', { s: t('shift.' + row.was) }) }}</small></template></el-table-column>
        <el-table-column v-if="canShiftAny" :label="t('common.actions')" :width="actW1" fixed="right">
          <template #default="{ row }"><RowActions v-if="canShift(row.team_id)" :items="[{ label: t('schedule.restore'), type: 'primary', onClick: () => restoreTeamShift(row.team_id, row.day, row.day) }]" /></template>
        </el-table-column>
      </el-table>
    </template>

    <el-dialog v-model="tsOpen" :data-enter="impact ? 'cancel' : 'ctrl'" destroy-on-close :title="t('schedule.teamShift')" width="min(640px, 94vw)" append-to-body>
      <TeamShiftPreview v-if="impact" :days="impact.days" />
      <template v-else>
      <p class="muted">{{ t('schedule.teamShiftHint') }}</p>
      <template v-if="ts.why && auth.whyOk(ts.why.team)">
        <el-button link type="primary" size="small" @click="tsWhyOpen = !tsWhyOpen">{{ t('why.button') }} {{ localName(auth.teamById(ts.why.team)) }} · {{ ts.why.day }} {{ tsWhyOpen ? '▴' : '▾' }}</el-button>
        <div v-if="tsWhyOpen" class="why-box"><WhyPanel type="team" :id="ts.why.team" :day="ts.why.day" :hide="['team_override']" @navigate="tsOpen = false" /></div>
      </template>
      <el-form label-width="auto" :disabled="savingShift">
        <el-form-item>
          <el-radio-group v-model="ts.mode">
            <el-radio-button value="set">{{ t('schedule.mode.set') }}</el-radio-button>
            <el-radio-button value="swap">{{ t('schedule.mode.swap') }}</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item :label="t('task.team')">
          <el-select v-model="ts.team_id" :disabled="!auth.wide('schedule.team_shift')"><el-option v-for="tm2 in auth.teams" :key="tm2.id" :label="localName(tm2)" :value="tm2.id" /></el-select>
        </el-form-item>
        <el-form-item v-if="ts.mode === 'swap'" :label="t('schedule.teamB')">
          <el-select v-model="ts.team_b"><el-option v-for="tm2 in auth.teams.filter((x) => x.id !== ts.team_id)" :key="tm2.id" :label="localName(tm2)" :value="tm2.id" /></el-select>
        </el-form-item>
        <el-form-item :label="t('schedule.range')">
          <el-date-picker v-model="ts.range" type="daterange" :single-panel="narrow" value-format="YYYY-MM-DD" :clearable="false" style="width: 100%" />
        </el-form-item>
        <el-form-item v-if="ts.mode === 'set'" :label="t('schedule.shiftTo')">
          <el-radio-group v-model="ts.shift_kind">
            <el-radio-button v-for="k in ['day', 'middle', 'night', 'off']" :key="k" :value="k">{{ t('shift.' + k) }}</el-radio-button>
            <el-radio-button value="hours">⏱ {{ t('schedule.customHours') }}</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="ts.mode === 'set' && ts.shift_kind === 'hours'" :label="t('cyc.setHours')">
          <HoursRanges v-model="ts.ranges" />
        </el-form-item>
        <el-form-item :label="t('schedule.note')"><el-input v-model="ts.note" maxlength="200" /></el-form-item>
      </el-form>
      </template>
      <template #footer>
        <template v-if="impact">
          <el-button :disabled="savingShift" @click="impact = null">{{ t('shiftPreview.back') }}</el-button>
          <el-button type="primary" :loading="savingShift" @click="confirmShift">{{ t('shiftPreview.confirm') }}</el-button>
        </template>
        <template v-else>
        <el-button v-if="ts.mode === 'set'" :disabled="savingShift" @click="restoreTeamShift(ts.team_id, ts.range[0], ts.range[1])">{{ t('schedule.restore') }}</el-button>
        <el-button type="primary" :disabled="!ts.team_id || !ts.range?.length || (ts.mode === 'swap' && !ts.team_b) || (ts.mode === 'set' && ts.shift_kind === 'hours' && !tsHours)" :loading="savingShift" @click="previewShift">{{ t('shiftPreview.preview') }}</el-button>
        </template>
      </template>
    </el-dialog>
    <WhyDialog v-model="why.open" type="team" :id="why.team" :day="why.day" :title="why.title" />
  </div>
</template>

<style scoped>
.weekend { color: var(--el-color-danger); }
.toolbar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-bottom: 8px; }
.sched-set { margin-left: auto; }
@media (max-width: 767px) { .toolbar > .muted { order: 1; } .sched-set { margin-left: 0; flex: 1 1 calc(50% - 8px); } .sched-set .el-button { width: 100%; } }
.cell { display: inline-flex; flex-direction: column; align-items: center; gap: 1px; }
.cell.admin { cursor: pointer; }
.why-box { margin: 4px 0 12px; padding: 8px 12px; border-radius: 6px; background: var(--el-fill-color-light); }
.cell.changed :deep(.el-tag) { outline: 2px dashed var(--el-color-warning); outline-offset: 1px; }
.was { color: var(--el-color-warning); font-size: 11px; }
.hrs { color: var(--teal-text); font-size: 11px; white-space: nowrap; }
.muted { color: var(--el-text-color-secondary); font-size: 13px; }
:deep(.is-today) td { background: var(--el-color-primary-light-9) !important; font-weight: 600; }
:deep(.is-gap) td:first-child { box-shadow: inset 3px 0 0 var(--el-color-warning); }
.cov { margin-bottom: 8px; }
/* 日历表头不换行：手机上列宽算出来之前表头会先换行变高，再缩回去（表格往上跳） */
.cal :deep(th .cell) { white-space: nowrap; }
.cal.hidden { visibility: hidden; }
</style>
