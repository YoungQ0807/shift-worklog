<script setup>
import { ElButton, ElDatePicker, ElInput, ElOption, ElSelect } from 'element-plus'
// 操作记录（管理员）：像任务的修改记录一样逐条成句显示；左边下拉选账号，看这个人改了什么
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'
import api from '../api'
import { MENU_NAMES, defaultMenuName } from '../branding'
import { localName, personName } from '../i18n'
import { fmtFull } from '../format'
import { parseValue, useAuditFormat } from '../auditFormat'
import { useAuth } from '../stores/auth'
import AuditDetail from '../components/AuditDetail.vue'
import TaskDetail from '../components/TaskDetail.vue'
import { useNarrow } from '../rowActions'

const { t, te, locale } = useI18n()
const narrow = useNarrow()
const auth = useAuth()
const PAGE = 100
const users = ref([])
const filters = reactive({ user: 'all', entity: '', dates: null, q: '' })
const rows = ref([])
const total = ref(0)
const names = ref({}) // 记录里的设备 / 部件只有 id，编号和名称由服务器随这一页带回
const loading = ref(false)

async function loadUsers() {
  users.value = (await api.get('/audit/users')).data
}
let loadId = 0 // 只认最新一次请求：先发的后返回时丢弃
async function load(append = false) {
  if (append && loading.value) return // 正在换筛选或已在加载更多：不能把新一页接到旧列表后面
  const current = ++loadId
  loading.value = true
  try {
    const params = { lang: locale.value, limit: PAGE, offset: append ? rows.value.length : 0 }
    if (filters.user === 'system') params.user_id = -1
    else if (filters.user !== 'all') params.user_id = filters.user
    if (filters.entity) params.entity = filters.entity
    if (filters.q.trim()) params.q = filters.q.trim() // 只查备件和设备部件
    if (filters.dates) [params.date_from, params.date_to] = filters.dates
    const { data } = await api.get('/audit', { params })
    if (current !== loadId) return
    const old = append ? names.value : {}
    names.value = { equipment_codes: { ...old.equipment_codes, ...data.equipment_codes }, part_names: { ...old.part_names, ...data.part_names } }
    for (const k of Object.keys(data.names || {})) names.value[k] = { ...old[k], ...data.names[k] }
    rows.value = append ? [...rows.value, ...data.items] : data.items
    total.value = data.total
  } finally {
    if (current === loadId) loading.value = false
  }
}
let searchTimer
function search() { clearTimeout(searchTimer); searchTimer = setTimeout(() => load(), 250) }
onUnmounted(() => clearTimeout(searchTimer))
watch(() => [filters.user, filters.entity, filters.dates, locale.value], () => load())
onMounted(() => { loadUsers(); load() })

const ENTITIES = [
  'task', 'task_log', 'project', 'work_plan', 'maintenance_window', 'inspection',
  'equipment', 'equipment_part', 'equipment_doc', 'fault_snapshot', 'experience_card',
  'spare_part', 'spare_issue', 'spare_usage', 'spare_movement', 'spare_import',
  'worker', 'user', 'role', 'attendance', 'overtime', 'team', 'holiday', 'shift_config',
  'plant', 'workshop', 'department', 'area_admin',
  'exam_paper', 'exam_question', 'exam_import', 'exam_settings', 'feedback', 'ai_report', 'report_schedule',
  'glossary', 'translation', 'topology', 'camera_topology', 'camera_photo',
  'wincc', 'wincc_screen', 'wincc_screen_check', 'wincc_part', 'wincc_point', 'wincc_point_table', 'wincc_trend_group', 'wincc_report', 'wincc_source', 'wincc_view',
  'wincc_settings', 'wincc_history', 'wincc_out_client', 'wincc_out_push', 'wincc_bot', 'feishu_webhook',
  'setting', 'app_setting', 'menu', 'export', 'system',
]

// ---- 把同一次操作（同一人、同一对象、同一动作、2 秒内）的多条字段改动合成一句 ----
const entries = computed(() => {
  const out = []
  for (const r of rows.value) {
    const last = out[out.length - 1]
    if (last && last.user_id === r.user_id && last.entity === r.entity && last.entity_id === r.entity_id
        && last.action === r.action && Math.abs(dayjs(last.at).diff(r.at, 'second')) <= 2) {
      last.changes.push(r)
    } else {
      out.push({ ...r, changes: [r] })
    }
  }
  return out
})

const listName = (e) => t((locale.value === 'sr' && te(`log.list.${e}`) ? 'log.list.' : 'log.ent.') + e)
const fmt = useAuditFormat({ t, te, auth })
const fieldLabel = (f, entity) => fmt.label(f, entity) ?? t('log.ui.other')
const fmtVal = (f, v, entity) => fmt.value(f, parseValue(v, f), { entity, names: names.value })
const Q = computed(() => (locale.value === 'zh' ? ['「', '」'] : locale.value === 'sr' ? ['„', '”'] : ['“', '”']))
function who(e) {
  return e.user_id == null ? t('log.system') : (personName(e.user_name) || '#' + e.user_id)
}
function verb(e) {
  if (e.entity === 'experience_card' && te(`rcard.log.${e.action}`)) return t(`rcard.log.${e.action}`)
  if (e.entity === 'exam_import' && e.action === 'import') return t('log.examImport')
  if (e.action === 'restore' && e.entity !== 'setting') return t('log.verb.restore_item') // 「从备份恢复了数据」只用于系统恢复
  return te(`log.verb.${e.action}`) ? t(`log.verb.${e.action}`) : e.action
}
function target(e) {
  if (['login', 'change_password', 'seed', 'retry_failed', 'swap'].includes(e.action)) return ''
  if (e.action === 'locked') return `${t('log.ent.user')} ${e.label || ''}`
  const noun = te(`log.ent.${e.entity}`) ? t(`log.ent.${e.entity}`) : e.entity
  if (e.entity === 'menu') { // entity_id = 车间编号/菜单键
    const [code, key] = e.entity_id.split('/')
    const dept = auth.multiDept ? auth.departments.find((d) => d.code === code) : null
    return `${noun} ${Q.value[0]}${MENU_NAMES[key] ? defaultMenuName(key) : key}${Q.value[1]}${dept ? `（${localName(dept)}）` : ''}`
  }
  const name = e.label ? `${Q.value[0]}${e.label}${Q.value[1]}` : ''
  // 自检、导出题库记的是单位编号
  const dept = /^department:(\d+)$/.exec(e.entity_id)?.[1] || (e.entity === 'exam_question' && e.action === 'export' && e.entity_id)
  if (dept) {
    const d = auth.departments.find((x) => x.id === Number(dept))
    return d ? `${noun}（${localName(d)}）` : noun
  }
  const item = `log.item.${e.entity_id.replace(/-/g, '_')}`
  if (!e.label && te(item)) return `${noun} ${Q.value[0]}${t(item)}${Q.value[1]}`
  // 导入批次号、内部代号对人没有意义，不显示
  const internal = /^[0-9a-f]{8}-[0-9a-f-]{27}$|^\w+:\d+$/.test(e.entity_id) || ['setting', 'app_setting', 'exam_settings'].includes(e.entity)
  const id = /^\d+$/.test(e.entity_id) && e.entity !== 'holiday' ? ` #${e.entity_id}` : ((e.label && e.entity !== 'holiday') || internal ? '' : ` ${e.entity_id}`)
  return `${noun}${id} ${name}`.trim()
}
// 每条记录下面显示的细节：字段改动 / 移交去向 / 图片名 / 废弃原因……
function details(e) {
  const out = []
  for (const c of e.changes) {
    if (['source_lang', 'leftover_source_lang', 'discard_reason_lang'].includes(c.field)) continue
    if (c.action === 'status' && c.field !== 'status') continue
    if (c.action === 'discard' && !/^discard_reason_/.test(c.field || '')) continue
    if (['handover', 'continue'].includes(c.action) && c.field === 'status') continue
    if (c.action === 'translate' && c.field !== 'devices') continue // devices = 自动判断的部件 / 故障类别
    if (c.action === 'create' || c.action === 'auto_create' || c.action === 'receive') continue
    if ((c.action === 'attach' || c.action === 'detach') && (c.new_value || c.old_value)) {
      out.push(c.new_value || c.old_value)
      continue
    }
    if (!c.field) continue
    if (c.action === 'discard') { out.push(`${t('ho.discardReason')}: ${fmtVal('', c.new_value)}`); continue }
    if (c.field === 'to_team') { out.push(`→ ${fmtVal('to_team', c.new_value, e.entity)}`); continue }
    out.push(`${fieldLabel(c.field, e.entity)}: ${fmtVal(c.field, c.old_value, e.entity)} → ${fmtVal(c.field, c.new_value, e.entity)}`)
  }
  return out
}

const detailOpen = ref(false)
const detailId = ref(null)
const entry = ref(null)
const entryOpen = ref(false)
// 任务直接打开任务；其他的先看这次操作的详情，里面再打开对象
function openEntity(e) {
  if (e.entity === 'task' && /^\d+$/.test(e.entity_id)) {
    detailId.value = Number(e.entity_id)
    detailOpen.value = true
    return
  }
  entry.value = { ids: e.changes.map((c) => c.id), at: e.at, title: `${who(e)} ${verb(e)} ${target(e)}` }
  entryOpen.value = true
}
const userLabel = (u) => (u.user_id == null ? t('log.system') : u.name === u.username ? u.username : `${personName(u.name)}（${u.username}）`)
</script>

<template>
  <div class="page">
    <h1 class="page-title">{{ t('nav.audit') }}</h1>
    <div class="layout">
      <aside class="filters">
        <el-select v-model="filters.user" filterable class="w">
          <el-option value="all" :label="t('log.allUsers')" />
          <el-option v-for="u in users" :key="u.user_id ?? 'system'" :value="u.user_id ?? 'system'" :label="userLabel(u)">
            <span>{{ userLabel(u) }}</span><span class="cnt">{{ u.count }}</span>
          </el-option>
        </el-select>
        <el-select v-model="filters.entity" clearable :placeholder="t('log.entity')" class="w">
          <el-option v-for="e in ENTITIES" :key="e" :value="e" :label="listName(e)" />
        </el-select>
        <el-input v-model="filters.q" clearable :placeholder="t('guard.auditSearch')" :title="t('guard.auditSearch')" class="w" @input="search" />
        <el-date-picker v-model="filters.dates" type="daterange" :single-panel="narrow" value-format="YYYY-MM-DD" unlink-panels
                        :start-placeholder="t('log.dateRange')" :end-placeholder="t('log.dateRange')" class="w" />
        <div class="muted small">{{ total }}</div>
      </aside>

      <section v-rove="'.entry'" v-loading="loading" class="list">
        <div v-if="!entries.length && !loading" class="muted">{{ t('log.empty') }}</div>
        <div v-for="e in entries" :key="e.id" class="entry" @click="openEntity(e)">
          <div class="when">{{ fmtFull(e.at) }}</div>
          <div class="what">
            <b :class="{ sys: e.user_id == null }">{{ who(e) }}</b>
            {{ verb(e) }}
            <span class="target">{{ target(e) }}</span>
            <small v-if="e.via_ai" class="muted">· {{ t('prop.viaAi') }}</small>
          </div>
          <ul v-if="details(e).length" class="details">
            <li v-for="(d, i) in details(e)" :key="i">{{ d }}</li>
          </ul>
        </div>
        <el-button v-if="rows.length < total" text class="more" @click="load(true)">{{ t('log.more') }} ({{ rows.length }}/{{ total }})</el-button>
      </section>
    </div>
    <TaskDetail v-model="detailOpen" :task-id="detailId" />
    <AuditDetail v-model="entryOpen" :entry="entry" />
  </div>
</template>

<style scoped>
.layout { display: grid; grid-template-columns: 240px 1fr; gap: 16px; align-items: start; }
@media (max-width: 760px) { .layout { grid-template-columns: 1fr; } }
.filters { display: flex; flex-direction: column; gap: 8px; position: sticky; top: 64px; }
.w { width: 100% !important; box-sizing: border-box; }
.filters :deep(.el-date-editor.el-range-editor) { width: 100% !important; box-sizing: border-box; }
.cnt { float: right; color: var(--el-text-color-secondary); font-size: 12px; margin-left: 12px; }
.list { background: var(--el-bg-color); border-radius: 8px; padding: 4px 16px; min-height: 120px; }
.entry { padding: 10px 0; border-bottom: 1px solid var(--line-soft); cursor: pointer; }
.entry:hover .target { color: var(--el-color-primary); }
.when { font-size: 12px; color: var(--el-text-color-secondary); }
.what { margin-top: 2px; line-height: 1.6; }
.sys { color: var(--el-text-color-secondary); }
.target { color: var(--el-text-color-primary); font-weight: 500; }
.details { margin: 4px 0 0; padding-left: 18px; font-size: 13px; color: var(--el-text-color-regular); }
.details li { word-break: break-word; }
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; }
.more { display: block; margin: 8px auto; }
</style>
