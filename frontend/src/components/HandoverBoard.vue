<script setup>
import { ElButton, ElCheckbox, ElDialog, ElEmpty, ElInput, ElTag, ElTooltip } from 'element-plus'
// 首页的交接班：上一班移交过来的 + 本班待办 + 本班完成（不在班时显示上个班完成的），可多选一起移交
// 常白班上班的日子，常白班和当天白班的倒班班组合并成一块（两边班长都能操作）
// 看哪个班组由首页传进来（teamId，0 = 默认：有本班组的人看本班组，其他人看当前在班的）；
// 显示的不是「此刻在班」的班时，标题旁边写明是哪个班，免得看错
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import api from '../api'
import { localName, localText } from '../i18n'
import { useAuth } from '../stores/auth'
import { useOutbox } from '../stores/outbox'
import { warmTasks } from '../offline'
import ShiftTag from './ShiftTag.vue'
import TaskCard from './TaskCard.vue'
import TaskDetail from './TaskDetail.vue'
import HandoverDialog from './HandoverDialog.vue'
import ProjectDrawer from './ProjectDrawer.vue'
import HomeSection from './HomeSection.vue'

const { t, locale } = useI18n()
const auth = useAuth()
const outbox = useOutbox()
const router = useRouter()
const props = defineProps({ teamId: { type: Number, default: 0 } })
const teamId = computed(() => props.teamId)
const board = ref(null)
const noTeams = ref(false) // 车间里还没有班组（刚装好的系统）：显示怎么开始，不弹错误
const loading = ref(false)
const selected = ref([])

async function load() {
  loading.value = true
  try {
    if (!auth.teams.length) { noTeams.value = true; board.value = null; return } // 登录时已经取了班组列表
    let r
    try {
      r = await api.get('/board', { params: { team_id: teamId.value || undefined }, silent: true })
    } catch (e) {
      noTeams.value = e.response?.status === 404 && /^no teams/.test(e.response?.data?.detail || '')
      if (!noTeams.value) throw e
      board.value = null
      return
    }
    noTeams.value = false
    board.value = r.data
    if (!r.headers['x-from-cache']) { // 联网时顺便缓存任务详情，离线也能打开
      const ids = [...board.value.received, ...board.value.todo, ...(board.value.planned || []), ...(board.value.incoming || [])].filter((x) => ['not_started', 'in_progress'].includes(x.status)).map((x) => x.id)
      setTimeout(() => warmTasks(api, ids), 1500)
    }
    const openIds = new Set(openTasks.value.filter((x) => x.perms?.handover).map((x) => x.id))
    if (!hoOpen.value) selected.value = selected.value.filter((id) => openIds.has(id)) // 移交窗口开着时不改，免得悄悄少交几条
    watchTranslations([...(board.value.incoming || []), ...board.value.received, ...board.value.todo, ...board.value.done_recent, ...(board.value.planned || []), ...(board.value.previous_done || [])])
  } finally {
    loading.value = false
  }
}
watch(teamId, () => { selected.value = []; load() })
watch(() => outbox.lastSyncedTaskIds.length, () => load()) // 离线草稿 / 状态同步上去了
onMounted(load)
defineExpose({ load })
const emit = defineEmits(['changed', 'reset'])
function changed() { // 任务有变化：自己刷新，并通知首页刷新在岗人数
  load()
  emit('changed')
}

// 有任务还在后台翻译时，每 4 秒刷新一次（最多 1 分钟）
let trTimer = null
let trTries = 0
function watchTranslations(list) {
  clearTimeout(trTimer)
  if (!list.some((x) => x.translation_status === 'pending')) { trTries = 0; return }
  if (trTries++ >= 15) return
  trTimer = setTimeout(() => load(), 4000)
}
onUnmounted(() => clearTimeout(trTimer))

const openTasks = computed(() => (board.value ? [...board.value.received, ...board.value.todo] : []))
const selectable = computed(() => openTasks.value.filter((x) => x.perms?.handover))
const handoverTeamId = computed(() => {
  const sourceTeams = new Set(openTasks.value.filter((task) => selected.value.includes(task.id)).map((task) => task.team_id))
  return sourceTeams.size === 1 ? sourceTeams.values().next().value : board.value?.team_id
})
const allSelected = computed(() => selectable.value.length > 0 && selected.value.length === selectable.value.length)
function toggleAll(v) {
  selected.value = v ? selectable.value.map((x) => x.id) : []
}
function toggle(id, v) {
  selected.value = v ? [...selected.value, id] : selected.value.filter((x) => x !== id)
}

const detailOpen = ref(false)
const detailId = ref(null)
function open(task) {
  detailId.value = task.id
  detailOpen.value = true
}
const hoOpen = ref(false)
const teamName = (id) => localName(auth.teamById(id))
// 「小项目由当班自己添加」的项目（例如停送电）：本班每做一次就加一个小项目
const projName = (p) => p.name[locale.value] || p.name[p.source_lang] || p.name.zh || p.name.sr || p.name.en || ''
const projOpen = ref(false)
const projId = ref(null)
const projDrawer = ref(null)
function openProj(p) { projId.value = p.id; projOpen.value = true }
const itemOpen = ref(false)
const itemProj = ref(null)
const itemText = ref('')
const itemBusy = ref(false)
function openItem(p) { itemProj.value = p; itemText.value = ''; itemOpen.value = true }
async function saveItem() {
  itemBusy.value = true
  try {
    await api.post(`/projects/${itemProj.value.id}/subs`, { lang: locale.value, subs: [{ content: itemText.value.trim() }] })
    itemOpen.value = false
    load()
    if (projOpen.value) projDrawer.value?.load()
  } finally { itemBusy.value = false }
}

// 正在看的不是此刻在班的班（不在班 → 它的下一个班；或者从「今日排班」点了别的班组）：标题旁边写明
const viewing = computed(() => board.value && (props.teamId || !board.value.on_duty))
// 同一个项目交过来的几条合成一行（项目名 + 进度），点开再一条条看（用户 2026-12-25）
const openGroups = ref([])
const toggleGroup = (key) => { openGroups.value = openGroups.value.includes(key) ? openGroups.value.filter((k) => k !== key) : [...openGroups.value, key] }
function rowsOf(sec) {
  if (!sec.grouped) return sec.list.map((task) => ({ key: task.id, task }))
  const byProject = new Map()
  for (const task of sec.list) if (task.project) byProject.set(task.project.id, [...(byProject.get(task.project.id) || []), task])
  const rows = [], seen = new Set()
  for (const task of sec.list) {
    const same = task.project ? byProject.get(task.project.id) : []
    if (same.length < 2) { rows.push({ key: task.id, task }); continue }
    if (seen.has(task.project.id)) continue
    seen.add(task.project.id)
    const key = `${sec.key}-${task.project.id}`
    const ids = same.filter((x) => sec.selectable && x.perms?.handover).map((x) => x.id)
    const picked = ids.filter((id) => selected.value.includes(id)).length
    rows.push({ key, group: task.project, tasks: same, ids, all: !!ids.length && picked === ids.length, some: picked > 0 && picked < ids.length,
      overdue: same.some((x) => x.overdue), phase: sec.key === 'incoming' ? same[0].takeover?.phase : null })
    if (openGroups.value.includes(key)) rows.push(...same.map((x) => ({ key: x.id, task: x, inner: true })))
  }
  return rows
}
function toggleMany(ids, v) {
  selected.value = v ? [...new Set([...selected.value, ...ids])] : selected.value.filter((id) => !ids.includes(id))
}
const sections = computed(() => board.value && [
  // 待接班：上一班还没交过来的。下班前 15 分钟起能看，换班后能接，接完或自动转过来就没有这一栏了
  ...(board.value.incoming?.length ? [{ key: 'incoming', title: t('takeover.section'), list: board.value.incoming, folders: [], grouped: true }] : []),
  { key: 'received', title: t('board.received'), list: board.value.received, selectable: true, folders: [], grouped: true },
  { key: 'todo', title: t('board.todo'), list: board.value.todo, selectable: true, folders: (board.value.projects || []).filter((p) => !p.closed) },
  // 四栏标题固定（用户 2026-12-14）：看的不是此刻在班的班时，「本班完成」列这个班组最近上过的那个班，下面一行写明是哪个班
  { key: 'done', title: t('board.doneRecent'), list: board.value.done_recent, folders: (board.value.projects || []).filter((p) => p.closed),
    hint: board.value.done_shift_date && board.value.done_shift_kind
      ? t('board.previousDoneHint', { date: board.value.done_shift_date, shift: t('shift.' + board.value.done_shift_kind) }) : '' },
  { key: 'previous-done', title: t('board.previousDone'), list: board.value.previous_done || [],
    folders: board.value.previous_projects || [],
    hint: board.value.previous_shift_date && board.value.previous_shift_kind
      ? t('board.previousDoneHint', { date: board.value.previous_shift_date, shift: t('shift.' + board.value.previous_shift_kind) }) : '' },
])
</script>

<template>
  <HomeSection section="handover" :title="t('nav2.board')" class="hb">
    <div class="toolbar">
      <span v-if="viewing" class="viewing">
        {{ t('home.viewing') }}: <b>{{ board.team_ids.map(teamName).join(' + ') }}</b>
        <ShiftTag :kind="board.shift_kind" /> {{ board.shift_date.slice(5) }}<template v-if="!board.on_duty"> · {{ t('home.nextShiftTag') }}</template>
        <el-button v-if="teamId" link type="primary" @click="emit('reset')">{{ t('home.back') }}</el-button>
      </span>
    </div>

    <!-- 批量移交栏一直占位（没有可选的任务时变灰），切换班组时下面的列表不会上下跳 -->
    <div class="batch">
      <el-checkbox :model-value="allSelected" :indeterminate="selected.length > 0 && !allSelected" :disabled="!selectable.length" @change="toggleAll">{{ t('ho.selectAll') }}</el-checkbox>
      <span class="muted">{{ t('ho.selected', { n: selected.length }) }}</span>
      <el-button type="primary" size="small" :disabled="!selected.length" @click="hoOpen = true">{{ t('ho.batch') }}</el-button>
    </div>

    <el-empty v-if="noTeams" :description="t('board.noTeams')" :image-size="80">
      <el-button v-if="auth.isAdmin" type="primary" @click="router.push({ name: 'schedule-teams' })">{{ t('board.addTeams') }}</el-button>
    </el-empty>
    <div v-else v-loading="loading">
      <template v-for="sec in sections" :key="sec.key">
        <HomeSection v-if="sec.key === 'done' && board?.planned?.length" section="board-planned"
                     :title="t('booking.upcoming', { n: board.planned.length })" class="hb-planned">
          <div class="list">
            <div v-for="task in board.planned" :key="task.id" class="row">
              <span class="pick"><el-checkbox disabled /></span>
              <!-- kb-ok: 外层 Home.vue 的 v-rove 管着 -->
              <TaskCard :task="task" class="grow" @click="open(task)" />
            </div>
          </div>
        </HomeSection>
        <HomeSection :section="'board-' + sec.key" :title="sec.title" :count="sec.list.length + sec.folders.length" class="hb-section">
          <p v-if="sec.hint" class="muted hb-section-hint">{{ sec.hint }}</p>
          <div class="list">
          <!-- 项目文件夹（「当班自己加小项目」的项目）：左边点开看详情，右边加小项目；它的小项目不再一条条列出来 -->
          <div v-for="p in sec.folders" :key="'p' + p.id" class="row">
            <span class="pick"><el-checkbox disabled /></span>
            <div :class="['hb-folder', { closed: p.closed }]">
              <div class="hb-fmain" role="button" tabindex="0" @click="openProj(p)" @keydown.enter.prevent="openProj(p)" @keydown.space.prevent="openProj(p)">
                <span class="hb-fname">📁 {{ projName(p) }}</span>
                <span class="hb-fmeta">
                  <ShiftTag v-if="p.shift_kind" :kind="p.shift_kind" /> {{ p.shift_date?.slice(5) }}
                  · {{ t('proj.folderCount', { done: p.done, total: p.total, open: p.open }) }}
                </span>
              </div>
              <el-button v-if="p.can_add" type="primary" plain size="small" class="hb-fadd" @click.stop="openItem(p)">+ {{ t('proj.addItem') }}</el-button>
            </div>
          </div>
          <template v-for="{ key, task, inner, ...g } in rowsOf(sec)" :key="key">
          <div v-if="g.group" class="row">
            <span class="pick"><el-checkbox :model-value="g.all" :indeterminate="g.some" :disabled="!g.ids.length" @change="(v) => toggleMany(g.ids, v)" /></span>
            <button type="button" :class="['hb-group', { overdue: g.overdue }]" :aria-expanded="openGroups.includes(key)" @click="toggleGroup(key)">
              <span class="hb-garrow" aria-hidden="true">{{ openGroups.includes(key) ? '▾' : '▸' }}</span>
              <span class="hb-gmain">
                <span class="hb-fname">📁 {{ localText(g.group.name, g.group.source_lang).text }}</span>
                <span class="hb-fmeta">
                  <el-tag v-if="g.phase" size="small" :type="g.phase === 'ready' ? 'warning' : 'info'" :effect="g.phase === 'ready' ? 'dark' : 'plain'">⇄ {{ t('takeover.' + g.phase) }}</el-tag>
                  <el-tag v-if="g.overdue" size="small" type="danger" effect="dark">{{ t('overdue.badge') }}</el-tag>
                  {{ t('takeover.group', { n: g.tasks.length, done: g.group.done, total: g.group.total }) }}
                </span>
              </span>
            </button>
          </div>
          <div v-else :class="['row', { 'hb-inner': inner }]">
            <!-- 每一行都有方框，卡片左边都对齐：能移交的可以勾；不能移交的（不可移交、没权限、已完成）是灰色方框 -->
            <span class="pick">
              <el-checkbox v-if="sec.selectable && task.perms?.handover" :model-value="selected.includes(task.id)" @change="(v) => toggle(task.id, v)" />
              <el-tooltip v-else-if="task.transferable === false && sec.selectable" :content="t('task.notTransferable')" placement="top">
                <el-checkbox disabled />
              </el-tooltip>
              <el-checkbox v-else disabled />
            </span>
            <!-- kb-ok: 外层 Home.vue 的 v-rove 管着 -->
            <TaskCard :task="task" :incoming="sec.key === 'incoming'" class="grow" @click="open(task)" />
          </div>
          </template>
          <div v-if="!sec.list.length && !sec.folders.length" class="muted empty">{{ t('board.empty') }}</div>
          </div>
        </HomeSection>
      </template>
    </div>

    <el-dialog v-model="itemOpen" data-enter="ctrl" :title="itemProj ? `${projName(itemProj)} · ${t('proj.addItem')}` : ''" width="min(480px, 94vw)" append-to-body>
      <el-input v-model="itemText" type="textarea" :autosize="{ minRows: 2, maxRows: 6 }" maxlength="5000" :placeholder="t('proj.itemPh')" />
      <template #footer>
        <el-button @click="itemOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="itemBusy" :disabled="!itemText.trim()" @click="saveItem">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
    <ProjectDrawer ref="projDrawer" v-model="projOpen" :project-id="projId" @add="openItem" @changed="changed" />
    <TaskDetail v-model="detailOpen" :task-id="detailId" @changed="changed" />
    <HandoverDialog v-if="board" v-model="hoOpen" :task-ids="selected" :team-id="handoverTeamId" @done="() => { selected = []; changed() }" />
  </HomeSection>
</template>

<style scoped>
.hb-planned { margin-top: 14px; }
.hb-section { margin-top: 10px; }
.hb-section-hint { font-size: 13px; margin: 0 0 8px; line-height: 1.5; }
.hb-planned summary { cursor: pointer; font-size: 15px; font-weight: 600; }
.hb-planned .list { margin-top: 8px; }
.hb { margin-top: 16px; }
.title { font-size: 17px; margin: 0; }
.viewing { display: inline-flex; align-items: center; gap: 6px; flex-wrap: wrap; color: var(--el-text-color-regular); font-size: 13px; }
.toolbar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 8px; }
.head { margin-bottom: 8px; }
.head-row { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
.head-row + .head-row { margin-top: 6px; }
.big { font-size: 18px; }
.muted { color: var(--el-text-color-secondary); font-size: 13px; }
.batch { position: sticky; top: 52px; z-index: 5; display: flex; gap: 12px; align-items: center; background: var(--page-bg); padding: 8px 0; }
.sec { margin: 14px 0 8px; font-size: 15px; display: flex; align-items: center; gap: 6px; }
.list { display: flex; flex-direction: column; gap: 8px; }
.row { display: flex; gap: 8px; align-items: flex-start; }
.pick { flex: 0 0 18px; display: flex; justify-content: center; margin-top: 10px; height: 20px; }
.pick :deep(.el-checkbox) { height: 20px; margin: 0; }
/* 不能勾的：明显的灰色方框 */
.pick :deep(.el-checkbox.is-disabled .el-checkbox__inner) { background: var(--el-border-color); border-color: var(--el-border-color-dark); cursor: default; }

.grow { flex: 1; min-width: 0; }
.empty { padding: 4px 0 8px; }
.hb-folder { flex: 1; min-width: 0; display: flex; align-items: center; gap: 10px; background: var(--el-bg-color); border-radius: 6px;
  border-left: 4px solid var(--el-color-primary); padding: 10px 12px; }
.hb-group { flex: 1; min-width: 0; display: flex; align-items: center; gap: 8px; background: var(--el-bg-color); border: 0; border-left: 4px solid var(--el-color-primary);
  border-radius: 6px; padding: 10px 12px; font: inherit; color: inherit; text-align: left; cursor: pointer; }
.hb-group:hover { box-shadow: 0 2px 8px rgba(0,0,0,.08); }
.hb-group.overdue { border-left-color: var(--el-color-danger); background: var(--el-color-danger-light-9); }
.hb-garrow { flex: none; width: 12px; color: var(--el-text-color-regular); }
.hb-gmain { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.hb-gmain .hb-fname { overflow-wrap: anywhere; }
.hb-inner { margin-left: 18px; }
.hb-folder.closed { border-left-color: var(--el-color-success); }
.hb-fmain { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; cursor: pointer; }
.hb-fname { font-weight: 600; font-size: 15px; }
.hb-fmeta { color: var(--el-text-color-secondary); font-size: 13px; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.hb-fadd { flex: none; }
</style>
