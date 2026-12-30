<script setup>
// 一份故障快照：故障前后的 WinCC 曲线，每个测点单独一栏、共用时间轴，故障时刻画竖线。
// 接口给的时间都已换算成服务器时钟。数据在后台截取，busy 时每 3 秒问一次。
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'
import { ElAlert, ElButton, ElDialog, ElMessage, ElButtonGroup, ElRadio, ElRadioGroup, ElTag } from 'element-plus'
import api from '../api'
import { translateError } from '../apiErrors'
import { fmtFull } from '../format'
import { localText } from '../i18n'
import { useNarrow } from '../rowActions'
import { H, W, cellAt, domain, paths, ticks, xOf, yOf } from '../snapshotPlot'
import DateTimeField from './DateTimeField.vue'

const props = defineProps({ snapshot: { type: Object, default: null } })
const emit = defineEmits(['changed'])
const open = defineModel({ type: Boolean })
const { t, locale } = useI18n()
const narrow = useNarrow()
const MIN = 60000, DAY = 86400000
// 看哪一段：精度 + 故障时刻前后多久（空 = 存下来的全部）
const VIEWS = [
  { key: 'm10', precision: 'sec', around: 10 * MIN },
  { key: 'sec', precision: 'sec' },
  { key: 'd1', precision: 'minute', around: DAY },
  { key: 'all', precision: 'minute' },
]
const item = ref(null)
const data = ref(null)
const view = ref('sec')
const loading = ref(false)
const failed = ref(false)
const saving = ref(false)
const hover = ref(null) // 光标所在的时间（毫秒）
let session = 0
let request = 0
let timer
let polls = 0
let writes = 0 // 每次保存加一：保存前发出的读取回来就不要了

const title = computed(() => (item.value
  ? `${t('snap.title')} · ${item.value.equipment.code} ${localText(item.value.equipment.name, item.value.equipment.source_lang).text}` : ''))
const tri = (n) => n?.[locale.value] || n?.zh || n?.en || n?.sr || ''
// 刚改了时刻、还没截完（或截失败）：文件是按旧时刻存的，不拿来画新的；还没有文件也不去取
const fileReady = computed(() => item.value?.file_at != null && item.value.file_at === item.value.fault_at)
const hasSec = computed(() => !!item.value?.sec && item.value.points.some((p) => p.sec_ratio > 0))
const enabled = (v) => v.precision === 'minute' || hasSec.value
function windowOf(v) {
  const range = item.value[v.precision]
  if (!range) return null
  if (!v.around) return range
  const start = Math.max(range[0], item.value.fault_at - v.around)
  const end = Math.min(range[1], item.value.fault_at + v.around)
  return end > start ? [start, end] : range
}

async function loadData() {
  const mine = ++request
  const v = VIEWS.find((x) => x.key === view.value)
  const range = item.value && windowOf(v)
  hover.value = null
  failed.value = false
  if (!range || !fileReady.value || item.value.status === 'empty') { data.value = null; loading.value = false; return }
  loading.value = true
  try {
    const max = item.value.points.length > 40 ? 500 : 1200 // 点很多时少取一些
    const r = await api.get(`/fault-snapshots/${item.value.id}/data`,
      { params: { precision: v.precision, start: range[0], end: range[1], max }, silent: true })
    if (mine === request) data.value = r.data
  } catch (err) {
    if (mine !== request) return
    data.value = null
    failed.value = translateError(err.response?.data?.detail || '', locale.value, t) || t('common.requestFailed')
  } finally {
    if (mine === request) loading.value = false
  }
}
/** 重新读这一份；数据有变化（换了文件）才重画 */
async function refresh() {
  const mine = session, wrote = writes
  const { data: r } = await api.get('/fault-snapshots', { params: { task_id: item.value.task_id }, silent: true })
  if (mine !== session || wrote !== writes || saving.value) return
  const next = r.items.find((x) => x.id === item.value.id)
  if (!next) { open.value = false; emit('changed'); return } // 任务移交走了，看不了了
  const changed = next.updated_at !== item.value.updated_at || next.busy !== item.value.busy
  item.value = next
  if (changed && !next.busy) { pickView(); loadData(); emit('changed') }
}
function poll() {
  clearTimeout(timer)
  if (!open.value || !item.value?.busy) return
  timer = setTimeout(async () => {
    const mine = session
    try { await refresh() } catch { /* 断网：下一轮再问 */ }
    if (mine === session) poll()
  }, polls++ < 60 ? 3000 : 15000) // 排队久了就问得慢一点，不停下
}
function pickView() {
  if (!enabled(VIEWS.find((v) => v.key === view.value))) view.value = 'all'
}
watch(open, async (v) => {
  session++
  request++
  clearTimeout(timer)
  editing.value = false
  if (!v) return
  const mine = session
  item.value = props.snapshot
  data.value = null
  polls = 0
  view.value = 'sec'
  pickView()
  loadData()
  try { await refresh() } catch { /* 用列表里那份 */ }
  if (mine === session) poll()
})
onUnmounted(() => { session++; clearTimeout(timer); cancelAnimationFrame(frame) })

// 秋天拨回一小时那天有两个 2:30：这种时刻后面加上时区，平时不加
const zone = (x) => dayjs(x).format('Z')
const F = 'YYYY-MM-DD HH:mm:ss'
const twice = (x) => [x - 60 * MIN, x + 60 * MIN].some((y) => dayjs(y).format(F) === dayjs(x).format(F))
const show = (x, f) => dayjs(x).format(f) + (twice(x) ? ` (UTC${zone(x)})` : '')

// ---- 曲线 ----
const lanes = computed(() => {
  if (!data.value) return []
  const { start, end, step, series } = data.value
  const byId = new Map(series.map((s) => [s.id, s]))
  return item.value.points.filter((p) => byId.has(p.id)).map((p) => {
    const s = byId.get(p.id), dom = domain(s, p.kind)
    const limits = dom && p.kind !== 'bool' ? [p.lo, p.hi].filter((x) => x != null && x >= dom[0] && x <= dom[1]).map((x) => yOf(x, dom)) : []
    const fmt = new Intl.NumberFormat('en', { useGrouping: false, maximumFractionDigits: p.decimals ?? 2 })
    return { p, s, dom, limits, num: (v) => fmt.format(v), some: s.avg.some((v) => v != null), ...paths(s, step, start, end, dom, p.kind) }
  })
})
const axis = computed(() => {
  if (!data.value) return []
  const { start, end } = data.value
  const { step, at } = ticks(start, end, narrow.value ? 4 : 8)
  return at.map((x) => ({ x: xOf(x, start, end) / W * 100, text: show(x, step >= DAY ? 'MM-DD' : step >= MIN * 60 && end - start > DAY ? 'MM-DD HH:mm' : step < MIN ? 'HH:mm:ss' : 'HH:mm') }))
})
const faultX = computed(() => {
  if (!data.value) return null
  const x = xOf(item.value.fault_at, data.value.start, data.value.end) / W * 100
  return x >= 0 && x <= 100 ? x : null
})
const hoverX = computed(() => (hover.value == null || !data.value ? null : xOf(hover.value, data.value.start, data.value.end) / W * 100))
let frame = 0
function setHover(at) { // 每帧最多更新一次：测点多时鼠标动得快也不卡
  cancelAnimationFrame(frame)
  frame = requestAnimationFrame(() => { hover.value = data.value ? at : null })
}
// 键盘：Tab 到曲线区，← → 移动光标，一次一个采样点（按住 Shift 走得快）
function key(e) {
  if (!data.value || !lanes.value.length || !['ArrowLeft', 'ArrowRight'].includes(e.key) || e.target !== e.currentTarget) return
  e.preventDefault()
  const { start, end, step } = data.value
  const by = e.shiftKey ? Math.max(step, Math.round((end - start) / 200 / step) * step) * 10 : step
  const from = hover.value ?? Math.min(end - 1, Math.max(start, item.value.fault_at))
  setHover(Math.min(end - 1, Math.max(start, hover.value == null ? from : from + (e.key === 'ArrowLeft' ? -by : by))))
}
function move(e) {
  const plot = e.target.closest?.('.fsd-plot')
  if (!plot || !data.value) return
  const r = plot.getBoundingClientRect()
  const { start, end } = data.value
  setHover(start + Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)) * (end - start))
}
function readout(l) {
  const { s, p, dom, num } = l
  if (!dom || !l.some) return t('snap.noData')
  if (hover.value == null) {
    return p.kind === 'bool' ? '' : `${num(dom[0])} … ${num(dom[1])} ${p.unit}`
  }
  const i = cellAt(s, data.value.step, data.value.start, hover.value)
  if (i < 0) return '—'
  const v = s.avg[i]
  if (p.kind === 'bool') return v === 1 ? t('snap.on') : v === 0 ? t('snap.off') : `${t('snap.on')} ${Math.round(v * 100)}%`
  const range = s.min[i] !== s.max[i] ? ` (${num(s.min[i])} … ${num(s.max[i])})` : ''
  return `${num(v)} ${p.unit}${range}`
}
const pct = (x) => { const n = x * 100; return n > 0 && n < 1 ? '<1%' : n > 99 && n < 100 ? '>99%' : `${Math.round(n)}%` }
const meta = ({ p, num }) => [`${p.source_name} · ${p.item_id}`, p.role !== 'other' && t('epts.' + p.role), p.part && tri(p.part),
  p.lo != null && `${t('snap.lo')} ${num(p.lo)}`, p.hi != null && `${t('snap.hi')} ${num(p.hi)}`,
  `${t('snap.valid')} ${pct(VIEWS.find((v) => v.key === view.value).precision === 'sec' ? p.sec_ratio : p.minute_ratio)}`].filter(Boolean).join(' · ')

// ---- 改故障时刻 / 重新截取 ----
const editing = ref(false)
const newTime = ref(null)
const minTime = computed(() => (item.value ? new Date(item.value.started_at - 30 * DAY) : null))
const maxTime = ref(null)
let editRev // 打开「改时刻」那一刻的版本：中间别人改过，保存时服务器会拒绝，不会盖掉
function edit() {
  newTime.value = new Date(item.value.fault_at)
  maxTime.value = new Date(Math.min(Date.now(), item.value.started_at + DAY))
  editRev = item.value.rev
  editing.value = true
}
// 秋天拨回一小时那天，2:30 有两个：让人选是哪一个
const twin = computed(() => {
  const at = +new Date(newTime.value)
  const text = (x) => dayjs(x).format('YYYY-MM-DD HH:mm')
  const other = newTime.value && [at - 60 * MIN, at + 60 * MIN].find((x) => text(x) === text(at))
  return other ? [at, other].sort((a, b) => a - b) : null
})
const faultText = computed(() => show(item.value.fault_at, F))
async function send(method, path, body, rev = item.value.rev) {
  if (saving.value) return
  saving.value = true
  const mine = session
  let again = false
  writes++
  try {
    const { data: r } = await api[method](`/fault-snapshots/${item.value.id}${path}`, { rev, ...body }, { silent: true })
    if (mine !== session) { // 没等存完就关了：又打开了的话重新读
      emit('changed')
      if (open.value) again = true
      return
    }
    item.value = r
    editing.value = false
    polls = 0
    pickView()
    loadData()
    emit('changed')
    poll()
  } catch (err) {
    ElMessage.error(translateError(err.response?.data?.detail || '', locale.value, t) || t('common.requestFailed'))
    if (err.response?.status === 409 && mine === session) {
      editing.value = false
      nextTick(() => refresh().then(poll, () => {}))
    }
  } finally {
    saving.value = false
    if (again) refresh().then(poll, () => {})
  }
}
const saveTime = () => newTime.value && send('put', '', { fault_at: +new Date(newTime.value) }, editRev)
const recapture = () => send('post', '/recapture', {})

const state = computed(() => {
  const s = item.value
  if (!s) return ''
  if (s.busy) return t('snap.busy')
  if (s.status === 'partial') return s.next_at && !s.ignored ? t('snap.partial', { d: fmtFull(s.next_at) }) : t('snap.partialOnly')
  if (s.status === 'failed' && s.ignored) return t('snap.failedOnly')
  return t('snap.' + s.status)
})
const STATE_TYPE = { done: 'success', partial: 'warning', empty: 'info', failed: 'danger' }
const notes = computed(() => (item.value ? [
  item.value.fault_source !== 'manual' && t('snap.guessNote') + (item.value.can_edit ? ' ' + t('snap.guessFix') : ''),
  !item.value.offset_known && t('snap.offsetNote'),
  !item.value.busy && ['partial', 'done'].includes(item.value.status) && !hasSec.value && t('snap.noSec'),
  item.value.ignored && t('snap.ignoredNote'),
].filter(Boolean) : []))
</script>

<template>
  <!-- kb-ok: 看曲线的窗口，没有要保存的；图上的方向键在下面 key() -->
  <el-dialog v-model="open" class="fsd-dlg" :title="title" width="min(1080px, 96vw)" top="4vh" append-to-body>
    <template v-if="item">
      <div class="fsd-info">
        <span>{{ t('snap.faultAt') }} <b>{{ faultText }}</b></span>
        <el-tag size="small" :type="item.fault_source === 'manual' ? 'success' : 'info'" effect="plain">{{ t('snap.src.' + item.fault_source) }}</el-tag>
        <el-tag size="small" :type="item.busy ? 'primary' : STATE_TYPE[item.status]" effect="plain">{{ state }}</el-tag>
        <span v-if="item.can_edit" class="fsd-acts">
          <el-button size="small" :disabled="saving" @click="edit">{{ t('snap.edit') }}</el-button>
          <el-button size="small" :disabled="saving || item.busy" @click="recapture">{{ t('snap.recapture') }}</el-button>
        </span>
      </div>
      <p v-for="n in notes" :key="n" class="fsd-muted fsd-note">{{ n }}</p>
      <el-button-group class="fsd-views">
        <el-button v-for="v in VIEWS" :key="v.key" size="small" :type="view === v.key ? 'primary' : ''" :aria-pressed="view === v.key"
                   :disabled="!enabled(v)" @click="view = v.key; loadData()">{{ t('snap.view.' + v.key) }}</el-button>
      </el-button-group>
      <div v-loading="loading" class="fsd-body" tabindex="0" @keydown="key" @blur="setHover(null)" @pointermove="move" @pointerdown="move" @pointerleave="setHover(null)">
        <el-alert v-if="failed" type="error" :closable="false" :title="failed" />
        <p v-else-if="!loading && !lanes.length" class="fsd-muted">{{ item.busy || !fileReady ? state : t('snap.empty') }}</p>
        <div v-for="l in lanes" :key="l.p.id" class="fsd-lane">
          <div class="fsd-head"><b>{{ tri(l.p.name) || l.p.item_id }}</b><span class="fsd-read">{{ readout(l) }}</span></div>
          <div class="fsd-muted fsd-meta">{{ meta(l) }}</div>
          <div class="fsd-plot">
            <svg :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none" role="img" :aria-label="tri(l.p.name) || l.p.item_id">
              <line v-for="a in axis" :key="a.x" class="fsd-grid" :x1="a.x * 10" :x2="a.x * 10" y1="0" :y2="H" />
              <line v-for="y in l.limits" :key="y" class="fsd-limit" x1="0" :x2="W" :y1="y" :y2="y" />
              <path v-if="l.band" class="fsd-band" :d="l.band" />
              <path class="fsd-line" :d="l.line" />
            </svg>
            <i v-if="faultX != null" class="fsd-fault" :style="{ left: faultX + '%' }" />
            <i v-if="hoverX != null" class="fsd-cross" :style="{ left: hoverX + '%' }" />
          </div>
        </div>
        <div v-if="lanes.length" class="fsd-axis">
          <span v-for="a in axis" :key="a.x" class="fsd-tick" :style="{ left: a.x + '%' }">{{ a.x < (narrow ? 7 : 3) || a.x > (narrow ? 93 : 97) ? '' : a.text }}</span>
          <span v-if="hoverX != null" class="fsd-now" :style="{ left: Math.min(90, Math.max(10, hoverX)) + '%' }">{{ show(hover, 'MM-DD HH:mm:ss') }}</span>
        </div>
      </div>
      <p class="fsd-muted fsd-legend"><i class="fsd-key" /> {{ t('snap.legend') }}</p>
    </template>
    <el-dialog v-model="editing" data-enter="save" :title="t('snap.edit')" width="min(420px, 94vw)" append-to-body>
      <p class="fsd-muted">{{ t('snap.editHint') }}</p>
      <DateTimeField v-model="newTime" :min="minTime" :max="maxTime" :clearable="false" :show-now="false" />
      <div class="fsd-twin">
        <el-radio-group v-if="twin" :model-value="+newTime" @update:model-value="newTime = new Date($event)">
          <el-radio v-for="x in twin" :key="x" :value="x">UTC{{ zone(x) }}</el-radio>
        </el-radio-group>
      </div>
      <template #footer>
        <el-button @click="editing = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="saving" :disabled="!newTime" @click="saveTime">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
  </el-dialog>
</template>

<style scoped>
.fsd-muted { color: var(--el-text-color-secondary); font-size: 12px; line-height: 1.5; }
.fsd-info { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; min-height: 28px; }
.fsd-info .el-tag { height: auto; min-height: 20px; white-space: normal; }
.fsd-acts { margin-left: auto; }
.fsd-note { margin: 4px 0 0; }
.fsd-views { margin: 10px 0 8px; }
.fsd-body { height: min(58vh, 620px); overflow-y: auto; scrollbar-gutter: stable; border: 1px solid var(--el-border-color-lighter); border-radius: 4px; padding: 0 12px; touch-action: pan-y; }
.fsd-lane { padding: 8px 0 6px; border-bottom: 1px solid var(--el-border-color-lighter); content-visibility: auto; contain-intrinsic-size: auto 130px; }
.fsd-head { display: flex; justify-content: space-between; gap: 12px; line-height: 1.4; min-height: 20px; }
.fsd-head b { overflow-wrap: anywhere; min-width: 0; }
.fsd-read { flex: none; font-variant-numeric: tabular-nums; white-space: nowrap; }
.fsd-meta { overflow-wrap: anywhere; }
.fsd-plot { position: relative; height: 76px; margin-top: 4px; cursor: crosshair; }
.fsd-plot svg { width: 100%; height: 100%; display: block; }
.fsd-plot svg * { vector-effect: non-scaling-stroke; pointer-events: none; }
.fsd-line { fill: none; stroke: var(--el-color-primary); stroke-width: 2; stroke-linejoin: round; }
.fsd-band { fill: var(--el-color-primary); opacity: .18; }
.fsd-grid { stroke: var(--el-border-color-lighter); stroke-width: 1; }
.fsd-limit { stroke: var(--el-text-color-secondary); stroke-width: 1; stroke-dasharray: 4 4; }
.fsd-fault, .fsd-cross { position: absolute; top: 0; bottom: 0; width: 0; pointer-events: none; }
.fsd-fault { border-left: 2px solid var(--el-color-danger); }
.fsd-cross { border-left: 1px solid var(--el-text-color-regular); }
.fsd-axis { position: sticky; bottom: 0; height: 22px; background: var(--el-bg-color); font-size: 11px; color: var(--el-text-color-secondary); overflow: hidden; }
.fsd-tick, .fsd-now { position: absolute; top: 4px; transform: translateX(-50%); white-space: nowrap; font-variant-numeric: tabular-nums; }
.fsd-now { background: var(--el-text-color-primary); color: var(--el-bg-color); padding: 0 6px; border-radius: 3px; z-index: 1; }
.fsd-twin { min-height: 32px; }
.fsd-body:focus-visible { outline: 2px solid var(--el-color-primary); outline-offset: -2px; }
.fsd-legend { margin: 6px 0 0; }
.fsd-key { display: inline-block; height: 12px; border-left: 2px solid var(--el-color-danger); vertical-align: -2px; margin-right: 4px; }
@media (max-width: 767px) { .fsd-head { flex-direction: column; gap: 0; min-height: 40px; } .fsd-read { white-space: normal; min-height: 20px; } .fsd-body { height: 56vh; } .fsd-acts { margin-left: 0; } }
</style>
