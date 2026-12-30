<script setup>
// 定期巡查：巡查项列表、编辑（带「接下来 5 次」实时预览）、立即派发、派发记录
// 管理员管理全部；班长只能管理「固定派给本班组」的巡查项，其他的只读
import RowActions from '../components/RowActions.vue'
import { useActionsWidth } from '../rowActions'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElCheckboxButton, ElCheckboxGroup, ElDatePicker, ElDialog,
  ElDrawer, ElForm, ElFormItem, ElInput, ElInputNumber,
  ElMessage, ElOption, ElRadio, ElRadioButton,
  ElRadioGroup, ElSelect, ElSwitch, ElTable, ElTableColumn,
  ElTag, ElTimeSelect,
} from 'element-plus'
import dayjs from 'dayjs'
import api from '../api'
import { localName } from '../i18n'
import { fmtFull, isNarrow } from '../format'
import { useAuth } from '../stores/auth'
import ShiftTag from '../components/ShiftTag.vue'
import TaskDetail from '../components/TaskDetail.vue'
import TargetPicker from '../components/TargetPicker.vue'
import WorkPlanFields from '../components/WorkPlanFields.vue'
import { Plus } from '@element-plus/icons-vue'
import { confirmBox } from '../confirm'

// embedded：放在「项目」页的标签里时不显示页面标题
const props = defineProps({ embedded: { type: Boolean, default: false } })
const emit = defineEmits(['open-project'])
const { t, tm, locale } = useI18n()
const actW = useActionsWidth(() => [t('common.edit'), t('insp.runNow'), t('insp.history'), t('common.delete')])
const auth = useAuth()
const rows = ref([])
const workers = ref([])

async function load() {
  rows.value = (await api.get('/inspections')).data
}
onMounted(async () => {
  await load()
  workers.value = (await api.get('/workers')).data
})

const hhmm = (v) => (v || '').slice(0, 5)
const teamName = (id) => localName(auth.teamById(id))
function summary(r) {
  const tt = hhmm(r.at_time)
  const k = (r.shift_kinds || []).map((x) => t(`shift.${x}`)).join('/')
  let s
  if (r.kind === 'daily') s = r.every_n > 1 ? t('insp.sum.dailyN', { n: r.every_n, t: tt }) : t('insp.sum.daily', { t: tt })
  else if (r.kind === 'weekly') s = t('insp.sum.weekly', { d: r.weekdays.map((d) => tm('insp.wd')[d]).join('、'), t: tt })
  else if (r.kind === 'ten_day') s = t('insp.sum.ten_day', { t: tt })
  else if (r.kind === 'monthly') s = t('insp.sum.monthly', { d: r.month_days.join('、'), t: tt })
  else if (r.kind === 'yearly') {
    const d = r.year_dates.map(ymd).join('、')
    s = r.every_n > 1 ? t('insp.sum.yearlyN', { n: r.every_n, d, t: tt }) : t('insp.sum.yearly', { d, t: tt })
  }
  else s = r.every_n > 1 ? t('insp.sum.shiftN', { n: r.every_n, k }) : t('insp.sum.shift', { k })
  if (r.kind === 'shift' && r.assign === 'fixed') s += t('insp.sum.own', { team: teamName(r.team_id) })
  return s
}
// "MM-DD" → 按界面语言显示：3月15日 / 15.3. / Mar 15
function ymd(v) {
  const [m, d] = v.split('-').map(Number)
  if (locale.value === 'zh') return `${m}月${d}日`
  if (locale.value === 'sr') return `${d}.${m}.`
  return dayjs(new Date(2024, m - 1, d)).format('MMM D')
}
const who = (r) => (r.assign === 'fixed' ? teamName(r.team_id) : t('insp.onDuty'))

async function toggle(r, v) {
  const { subs, ...rest } = payloadOf(r)
  await api.put(`/inspections/${r.id}`, { ...rest, sub_items: r.sub_items || [], enabled: v })
  ElMessage.success(t('common.saved'))
  load()
}

// ---------------- 编辑 ----------------
const dlg = ref(false)
const editing = ref(null)
const form = reactive({})
const blank = () => ({
  name: '', content: '', lang: locale.value, enabled: true, kind: 'daily', at_time: '08:00', every_n: 1,
  weekdays: [], month_days: [], year_dates: [], shift_kinds: [], start_date: dayjs().format('YYYY-MM-DD'),
  ...(auth.wide('inspection.manage') ? { assign: 'on_duty', team_id: null } : { assign: 'fixed', team_id: auth.user.team_id }), worker_ids: [],
  transferable: true, open_items: false, subs: [], plan_days: null, lead_minutes: 0,
})
// 完成安排：表单里用 WorkPlanFields 的 { mode, days }，存成 plan_days（空 = 普通工作）
const planModel = computed({
  get: () => (form.plan_days ? { mode: 'duration', days: form.plan_days } : { mode: 'normal' }),
  set: (v) => { form.plan_days = v?.mode === 'duration' ? (v.days || 30) : null },
})
// 小项目：表单里用 { content, target: { mode: default / team / person, team_id, worker_id } }，提交时转成 sub_items
const subOf = (it) => ({ content: it.content, target: { mode: it.worker_id ? 'person' : it.team_id ? 'team' : 'default',
  team_id: it.team_id ?? null, worker_id: it.worker_id ?? null } })
const itemOf = (s) => ({ content: s.content.trim(), team_id: s.target.mode === 'team' ? s.target.team_id : null,
  worker_id: s.target.mode === 'person' ? s.target.worker_id : null })
function body() {
  const { subs, ...rest } = form
  return { ...rest, sub_items: (subs || []).filter((x) => x.content.trim()).map(itemOf) }
}
const subsOk = computed(() => (form.subs || []).every((x) => x.content.trim()
  && (x.target.mode === 'default' || (x.target.mode === 'team' ? x.target.team_id : x.target.worker_id))))
const canSave = computed(() => form.name?.trim() && subsOk.value && (form.open_items || form.content?.trim() || form.subs?.length))
// 选人时显示每个人下一个班
const slots = ref({})
async function loadSlots() {
  if (Object.keys(slots.value).length) return
  try { slots.value = Object.fromEntries((await api.get('/projects/people')).data.map((x) => [x.worker_id, x])) } catch { /* 不影响编辑 */ }
}
function payloadOf(r) {
  const p = {}
  for (const k of Object.keys(blank())) p[k] = r[k]
  p.at_time = hhmm(r.at_time)
  p.year_dates = [...(r.year_dates || [])]
  p.subs = (r.sub_items || []).map(subOf)
  return p
}
function openEdit(r) {
  editing.value = r || null
  Object.assign(form, r ? payloadOf(r) : blank())
  preview.value = []
  dlg.value = true
  loadSlots()
}
// 每年：选月、日，加到列表里
const ym = ref(1)
const yd = ref(1)
const daysIn = (m) => new Date(2024, m, 0).getDate() // 2024 是闰年，2 月可选 29 日
watch(ym, (m) => { if (yd.value > daysIn(m)) yd.value = daysIn(m) })
function addYearDate() {
  const v = `${String(ym.value).padStart(2, '0')}-${String(yd.value).padStart(2, '0')}`
  if (!form.year_dates.includes(v)) form.year_dates = [...form.year_dates, v].sort()
}
const teamWorkers = computed(() => workers.value.filter((w) => w.team_id === form.team_id))
watch(() => form.team_id, (v, old) => { if (old !== undefined && v !== old) form.worker_ids = [] })

// 实时预览（防抖）
const preview = ref([])
const previewErr = ref('')
let pt = null
watch(form, () => {
  if (!dlg.value) return
  clearTimeout(pt)
  pt = setTimeout(async () => {
    try {
      preview.value = (await api.post('/inspections/preview', { ...body(), name: form.name || 'x', content: form.content || 'x', sub_items: [] }, { silent: true })).data
      previewErr.value = preview.value.length ? '' : t('insp.noRule')
    } catch {
      preview.value = []
      previewErr.value = t('insp.noRule')
    }
  }, 300)
}, { deep: true })

async function save() {
  if (editing.value) await api.put(`/inspections/${editing.value.id}`, body())
  else await api.post('/inspections', body())
  dlg.value = false
  ElMessage.success(t('common.saved'))
  load()
}
async function remove(r) {
  if (r.runs) return ElMessage.warning(t('insp.noDelete'))
  await confirmBox(t('insp.confirmDelete'), r.name, { type: 'warning' })
  await api.delete(`/inspections/${r.id}`)
  load()
}
async function runNow(r) {
  await api.post(`/inspections/${r.id}/run-now`)
  ElMessage.success(t('insp.dispatched'))
  load()
}

// ---------------- 派发记录 ----------------
const hist = ref(false)
const histOf = ref(null)
const runs = ref([])
async function openHistory(r) {
  histOf.value = r
  runs.value = (await api.get(`/inspections/${r.id}/runs`)).data
  hist.value = true
}
const detailOpen = ref(false)
const detailId = ref(null)
const runType = { created: 'success', manual: 'primary', skipped: 'info', failed: 'danger' }
</script>

<template>
  <div :class="{ page: !embedded }">
    <div class="toolbar">
      <h1 v-if="!embedded" class="page-title" style="margin: 0; flex: 1">{{ t('insp.title') }}</h1>
      <span v-else style="flex: 1" />
      <el-button v-if="auth.can('inspection.manage')" type="primary" @click="openEdit(null)">{{ t('insp.add') }}</el-button>
    </div>
    <div v-if="auth.scope('inspection.manage') === 'team'" class="muted small hint">{{ t('insp.leaderHint') }}</div>

    <el-table :data="rows" size="small" border>
      <el-table-column :label="t('insp.enabled')" width="70" align="center">
        <template #default="{ row }"><el-switch :model-value="row.enabled" size="small" :disabled="!row.can_edit" @change="(v) => toggle(row, v)" /></template>
      </el-table-column>
      <el-table-column :label="t('insp.name')" min-width="140">
        <template #default="{ row }">{{ row.name }} <el-tag v-if="row.sub_items?.length" size="small" effect="plain">📁 {{ t('insp.subsCount', { n: row.sub_items.length }) }}</el-tag>
          <el-tag v-if="row.open_items" size="small" effect="plain">📁 {{ t('insp.openItemsTag') }}</el-tag>
          <el-tag v-if="!row.transferable" size="small" type="info" effect="plain">{{ t('task.notTransferable') }}</el-tag>
          <el-tag v-if="row.plan_days" size="small" type="success" effect="plain">{{ t('insp.planTag', { n: row.plan_days }) }}</el-tag>
          <el-tag v-if="row.lead_minutes" size="small" effect="plain">{{ t('insp.leadTag', { n: row.lead_minutes }) }}</el-tag></template>
      </el-table-column>
      <el-table-column :label="t('insp.kind')" min-width="150"><template #default="{ row }">{{ summary(row) }}</template></el-table-column>
      <el-table-column :label="t('insp.assign')" min-width="140"><template #default="{ row }">{{ who(row) }}</template></el-table-column>
      <el-table-column :label="t('insp.nextRun')" width="130"><template #default="{ row }">{{ row.next_run_at ? fmtFull(row.next_run_at) : '—' }}</template></el-table-column>
      <el-table-column :label="t('insp.lastRun')" width="130"><template #default="{ row }">{{ row.last_run_at ? fmtFull(row.last_run_at) : '—' }}</template></el-table-column>
      <el-table-column prop="runs" :label="t('insp.runs')" width="90" align="center" />
      <el-table-column :label="t('common.actions')" :width="actW" fixed="right">
        <template #default="{ row }">
          <RowActions :items="row.can_edit ? [
            { label: t('common.edit'), type: 'primary', onClick: () => openEdit(row) },
            { label: t('insp.runNow'), type: 'success', onClick: () => runNow(row) },
            { label: t('insp.history'), onClick: () => openHistory(row) },
            { label: t('common.delete'), type: 'danger', onClick: () => remove(row) },
          ] : [{ label: t('insp.history'), onClick: () => openHistory(row) }]" />
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dlg" data-enter="ctrl" :title="editing ? `${t('common.edit')} · ${editing.name}` : t('insp.add')" width="min(760px, 96vw)" :fullscreen="isNarrow()" append-to-body>
      <div class="edit">
        <el-form label-width="auto" class="f">
          <el-form-item :label="t('insp.name')"><el-input v-model="form.name" maxlength="100" /></el-form-item>
          <el-form-item :label="t('insp.openItems')">
            <div class="row">
              <el-switch v-model="form.open_items" />
              <small class="muted">{{ t('insp.openItemsHint') }}</small>
            </div>
          </el-form-item>
          <el-form-item v-if="!form.open_items" :label="t('insp.content')">
            <el-input v-model="form.content" type="textarea" :autosize="{ minRows: 2, maxRows: 6 }" maxlength="2000"
                      :placeholder="form.subs?.length ? t('insp.contentOptional') : t('task.contentPh')" />
          </el-form-item>
          <el-form-item :label="t('insp.subs')">
            <div class="subs">
              <div class="muted small">{{ t('insp.subsHint') }}</div>
              <div v-for="(x, i) in form.subs" :key="i" class="sub">
                <span class="no">{{ i + 1 }}</span>
                <div class="grow">
                  <el-input v-model="x.content" type="textarea" :autosize="{ minRows: 1, maxRows: 4 }" maxlength="2000" :placeholder="t('proj.subPh')" />
                  <TargetPicker v-model="x.target" :workers="workers" :slots="slots" allow-default perm="inspection.manage" class="mt4" />
                </div>
                <el-button link type="danger" @click="form.subs.splice(i, 1)">✕</el-button>
              </div>
              <el-button size="small" :icon="Plus" @click="form.subs.push({ content: '', target: { mode: 'default', team_id: null, worker_id: null } })">{{ t('proj.addSub') }}</el-button>
            </div>
          </el-form-item>
          <el-form-item :label="t('task.transferable')">
            <div class="row">
              <el-switch v-model="form.transferable" />
              <small class="muted">{{ form.transferable ? (form.subs?.length ? t('proj.transferableHint') : '') : t('insp.transferHint') }}</small>
            </div>
          </el-form-item>
          <WorkPlanFields v-model="planModel" :modes="['normal', 'duration']" :duration-hint="t('insp.planHint')" />
          <el-form-item :label="t('insp.kind')">
            <el-radio-group v-model="form.kind">
              <el-radio-button v-for="k in ['daily', 'weekly', 'ten_day', 'monthly', 'yearly', 'shift']" :key="k" :value="k">{{ t(`insp.kinds.${k}`) }}</el-radio-button>
            </el-radio-group>
            <div v-if="form.kind === 'ten_day'" class="muted small">{{ t('insp.tenDayHint') }}</div>
          </el-form-item>

          <template v-if="form.kind === 'weekly'">
            <el-form-item :label="t('insp.weekdays')">
              <el-checkbox-group v-model="form.weekdays">
                <el-checkbox-button v-for="(d, i) in tm('insp.wd')" :key="i" :value="i">{{ d }}</el-checkbox-button>
              </el-checkbox-group>
            </el-form-item>
          </template>
          <template v-if="form.kind === 'monthly'">
            <el-form-item :label="t('insp.monthDays')">
              <el-select v-model="form.month_days" multiple style="width: 100%">
                <el-option v-for="d in 31" :key="d" :label="d" :value="d" />
              </el-select>
              <div class="muted small">{{ t('insp.monthHint') }}</div>
            </el-form-item>
          </template>
          <template v-if="form.kind === 'yearly'">
            <el-form-item :label="t('insp.yearDates')">
              <div class="ypick">
                <el-select v-model="ym" style="width: 90px">
                  <el-option v-for="m in 12" :key="m" :label="locale === 'en' ? dayjs(new Date(2024, m - 1, 1)).format('MMM') : m" :value="m" />
                </el-select>
                <el-select v-model="yd" style="width: 80px">
                  <el-option v-for="d in daysIn(ym)" :key="d" :label="d" :value="d" />
                </el-select>
                <el-button @click="addYearDate">+</el-button>
              </div>
              <div class="ytags">
                <el-tag v-for="v in form.year_dates" :key="v" closable @close="form.year_dates = form.year_dates.filter((x) => x !== v)">{{ ymd(v) }}</el-tag>
                <span v-if="!form.year_dates.length" class="muted small">{{ t('insp.yearPick') }}</span>
              </div>
              <div class="muted small">{{ t('insp.yearHint') }}</div>
            </el-form-item>
            <el-form-item :label="t('insp.everyYears')"><el-input-number v-model="form.every_n" :min="1" :max="10" /></el-form-item>
          </template>
          <template v-if="form.kind === 'shift'">
            <el-form-item :label="t('insp.shiftKinds')">
              <el-checkbox-group v-model="form.shift_kinds">
                <el-checkbox-button v-for="k in ['day', 'middle', 'night']" :key="k" :value="k">{{ t(`shift.${k}`) }}</el-checkbox-button>
              </el-checkbox-group>
            </el-form-item>
            <el-form-item :label="t('insp.everyShifts')"><el-input-number v-model="form.every_n" :min="1" :max="365" /></el-form-item>
          </template>
          <el-form-item v-if="form.kind === 'daily'" :label="t('insp.everyDays')"><el-input-number v-model="form.every_n" :min="1" :max="365" /></el-form-item>
          <el-form-item v-if="form.kind !== 'shift'" :label="t('insp.atTime')">
            <el-time-select v-model="form.at_time" start="00:00" step="00:15" end="23:45" :clearable="false" style="width: 130px" />
          </el-form-item>
          <!-- 提前显示：提前 N 分钟派发，仍归触发时间那个班（用户 2026-12-14：设 07:00、提前 30 → 06:30 出现在白班，赶得上 06:45 交接班） -->
          <el-form-item :label="t('insp.lead')">
            <div class="insp-lead">
              <el-input-number v-model="form.lead_minutes" :min="0" :max="720" :step="5" step-strictly style="width: 130px" />
              <span>{{ t('insp.leadUnit') }}</span>
            </div>
            <div class="muted small insp-lead-hint">{{ t('insp.leadHint') }}</div>
          </el-form-item>
          <!-- 每种周期都从这天起才派（例如设下周一开始，之前一次都不派） -->
          <el-form-item :label="t('insp.startDate')">
            <el-date-picker v-model="form.start_date" value-format="YYYY-MM-DD" :clearable="false" style="width: 160px" />
          </el-form-item>

          <el-form-item :label="t('insp.assign')">
            <el-radio-group v-model="form.assign" :disabled="!auth.wide('inspection.manage')">
              <el-radio value="on_duty">{{ t('insp.onDuty') }}</el-radio>
              <el-radio value="fixed">{{ t('insp.fixed') }}</el-radio>
            </el-radio-group>
          </el-form-item>
          <template v-if="form.assign === 'fixed'">
            <el-form-item :label="t('insp.team')">
              <el-select v-model="form.team_id" :disabled="!auth.wide('inspection.manage')" style="width: 160px">
                <el-option v-for="tm2 in auth.teams" :key="tm2.id" :label="localName(tm2)" :value="tm2.id" />
              </el-select>
              <div class="muted small">{{ t('insp.fixedHint') }}</div>
            </el-form-item>
            <el-form-item :label="t('insp.workers')">
              <el-select v-model="form.worker_ids" multiple filterable style="width: 100%">
                <el-option v-for="w in teamWorkers" :key="w.id" :label="w.name" :value="w.id" />
              </el-select>
            </el-form-item>
          </template>
          <el-form-item :label="t('insp.enabled')"><el-switch v-model="form.enabled" /></el-form-item>
        </el-form>

        <aside class="pv">
          <h4>{{ t('insp.preview') }}</h4>
          <div v-if="previewErr" class="muted small">{{ previewErr }}</div>
          <div v-for="(o, i) in preview" :key="i" class="pvrow">
            <div><b>{{ o.at.slice(form.kind === 'yearly' ? 0 : 5, 16).replace('T', ' ') }}</b> <span class="muted small">{{ tm('insp.wd')[(dayjs(o.at).day() + 6) % 7] }}</span></div>
            <div class="small">{{ teamName(o.team_id) || '—' }} · <ShiftTag :kind="o.shift_kind" /> <span class="muted">{{ o.shift_date.slice(5) }}</span></div>
            <div v-if="form.lead_minutes" class="muted small">{{ t('insp.showAt', { t: o.show_at.slice(11, 16) }) }}</div>
          </div>
        </aside>
      </div>
      <template #footer>
        <el-button @click="dlg = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!canSave || !!previewErr" @click="save">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="hist" :title="histOf ? `${t('insp.history')} · ${histOf.name}` : ''" :size="isNarrow() ? '100%' : '460px'" append-to-body>
      <div v-rove>
      <div v-for="r in runs" :key="r.id" class="run">
        <div><b>{{ fmtFull(r.occurrence_at) }}</b> <el-tag :type="runType[r.status]" size="small">{{ t(`insp.st.${r.status}`) }}</el-tag></div>
        <div class="small muted">
          {{ r.team_id ? teamName(r.team_id) : '' }}
          <el-button v-if="r.task_id" link type="primary" size="small" @click="detailId = r.task_id; detailOpen = true">#{{ r.task_id }}</el-button>
          <el-button v-if="r.project_id" link type="primary" size="small" @click="hist = false; emit('open-project', r.project_id)">📁 {{ t('insp.openProject') }}</el-button>
          {{ r.note }}
        </div>
      </div>
      </div>
    </el-drawer>
    <TaskDetail v-model="detailOpen" :task-id="detailId" />
  </div>
</template>

<style scoped>
.edit { display: grid; grid-template-columns: 1fr 210px; gap: 16px; }
@media (max-width: 640px) { .edit { grid-template-columns: 1fr; } }
.pv { background: var(--el-fill-color-light); border-radius: 8px; padding: 10px 12px; align-self: start; }
.pv h4 { margin: 0 0 8px; }
.pvrow { padding: 6px 0; border-bottom: 1px solid var(--el-border-color-lighter); }
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; }
.hint { margin: -4px 0 10px; }
.ypick { display: flex; gap: 6px; }
.ytags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; width: 100%; }
.run { padding: 8px 0; border-bottom: 1px solid var(--line-soft); }
.f :deep(.el-checkbox-button__inner) { padding: 6px 10px; }
.subs { display: flex; flex-direction: column; gap: 8px; width: 100%; }
.sub { display: flex; gap: 6px; align-items: flex-start; }
.no { width: 18px; text-align: right; color: var(--el-text-color-secondary); padding-top: 6px; }
.grow { flex: 1; min-width: 0; }
.mt4 { margin-top: 4px; }
.row { display: flex; gap: 8px; align-items: center; }
.insp-lead { display: flex; align-items: center; gap: 8px; }
.insp-lead-hint { line-height: 1.5; margin-top: 4px; width: 100%; }
</style>
