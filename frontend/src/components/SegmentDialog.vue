<script setup>
// 修改移交链里的一段（任务详情「各段」里的「修改」）：起止时间、带队人、参与人员、每个人单独设的上班时间。
// 用户 2026-12-01：已移交 / 已完成的段权限同「修改已完成的任务」；每个人默认按这一段的起止时间算，
// 中途离开的（例如中午回去吃饭）可以单独设最多 4 段。工时按人算（后端 app/work_periods.py）。
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElDialog, ElForm, ElFormItem, ElMessage,
  ElOption, ElOptionGroup, ElSelect, ElTag,
} from 'element-plus'
import dayjs from 'dayjs'
import api from '../api'
import { localName } from '../i18n'
import { useAuth } from '../stores/auth'
import DateTimeField from './DateTimeField.vue'

const props = defineProps({ segment: { type: Object, default: null } })
const visible = defineModel({ type: Boolean })
const emit = defineEmits(['saved'])
const { t } = useI18n()
const auth = useAuth()

const DT = 'YYYY-MM-DDTHH:mm:ssZ'
const MAX = 4
const form = reactive({ start_at: null, end_at: null, lead_worker_id: null, worker_ids: [], custom: {} })
const busy = ref(false)
const workers = ref([])
const assignable = ref(null) // { restricted, worker_ids }

const open = computed(() => props.segment?.status === 'in_progress' && !props.segment?.paused) // 进行中：没有结束时间
const fmt = (v) => (v ? dayjs(v).format(DT) : null)

watch(visible, async (v) => {
  if (!v || !props.segment) return
  const s = props.segment
  const lead = s.workers.find((w) => w.lead)
  Object.assign(form, {
    start_at: fmt(s.start_at), end_at: fmt(s.end_at), lead_worker_id: lead?.id ?? null,
    worker_ids: s.workers.filter((w) => !w.lead).map((w) => w.id),
    custom: Object.fromEntries(s.workers.filter((w) => w.periods)
      .map((w) => [w.id, w.periods.map((p) => ({ start_at: fmt(p.start_at), end_at: fmt(p.end_at) }))])),
  })
  assignable.value = null
  const [ws, asg] = await Promise.all([
    api.get('/workers', { silent: true }).then((r) => r.data).catch(() => []),
    api.get('/assignable', { params: { task_id: s.id }, silent: true }).then((r) => r.data).catch(() => null),
  ])
  workers.value = ws
  assignable.value = asg
}, { immediate: true })

// 选人：这个班次在岗的人在最前；班长（restricted）只能选在岗的人和这一段里本来就有的人
const options = computed(() => {
  const have = new Map((props.segment?.workers || []).map((w) => [w.id, { id: w.id, name: w.name }]))
  const ok = new Set(assignable.value?.worker_ids || [])
  const all = new Map([...workers.value.map((w) => [w.id, w]), ...have])
  const onDuty = [...all.values()].filter((w) => ok.has(w.id))
  const rest = [...all.values()].filter((w) => !ok.has(w.id) && (!assignable.value?.restricted || have.has(w.id)))
  return [
    { label: t('assign.onDuty'), list: onDuty },
    { label: assignable.value?.restricted ? t('assign.current') : t('seg.others'), list: rest },
  ].filter((g) => g.list.length)
})
const nameOf = (id) => workers.value.find((w) => w.id === id)?.name
  ?? props.segment?.workers.find((w) => w.id === id)?.name ?? `#${id}`
watch(() => form.lead_worker_id, (id) => {
  if (id && form.worker_ids.includes(id)) form.worker_ids = form.worker_ids.filter((x) => x !== id)
})

// 这一段的人（带队人在前）
const people = computed(() => [...(form.lead_worker_id ? [form.lead_worker_id] : []), ...form.worker_ids])

function setCustom(id) {
  form.custom[id] = [{ start_at: form.start_at, end_at: open.value ? null : form.end_at }]
}
function addRange(id) {
  const list = form.custom[id]
  const last = list[list.length - 1]
  list.push({ start_at: last?.end_at || null, end_at: null })
}
function removeRange(id, i) {
  form.custom[id].splice(i, 1)
  if (!form.custom[id].length) delete form.custom[id]
}

// 工时预览（和后端一样：没单独设 = 整段；结束空着 = 到这一段结束；进行中算不出来）
const h = (a, b) => (a && b ? dayjs(b).diff(dayjs(a), 'minute') / 60 : null)
function hoursOf(id) {
  const list = form.custom[id]
  if (!list) return h(form.start_at, form.end_at)
  let sum = 0
  for (const r of list) {
    const x = h(r.start_at, r.end_at || form.end_at)
    if (x == null) return null
    sum += x
  }
  return sum
}
const fmtH = (x) => (x == null ? '—' : t('ho.partHours', { n: Math.round(x * 100) / 100 }))
const totalPerson = computed(() => {
  const xs = people.value.map(hoursOf)
  return xs.some((x) => x == null) ? null : xs.reduce((a, b) => a + b, 0)
})

// 本地先查一遍（服务器还会再查）：时间段按先后、不重叠、在这一段里面
function rangeError(id) {
  const list = form.custom[id]
  if (!list) return ''
  const segEnd = form.end_at ? dayjs(form.end_at) : null
  let prev = null
  for (const [i, r] of list.entries()) {
    if (!r.start_at) return t('seg.needStart')
    const s = dayjs(r.start_at)
    const e = r.end_at ? dayjs(r.end_at) : null
    if (!e && (i < list.length - 1 || !open.value && !segEnd)) return t('seg.needEnd')
    if (e && !e.isAfter(s)) return t('task.end') + ' < ' + t('task.start')
    if (form.start_at && s.isBefore(dayjs(form.start_at))) return t('seg.outside')
    if (segEnd && (e || s).isAfter(segEnd)) return t('seg.outside')
    if (prev && s.isBefore(prev)) return t('seg.overlap')
    prev = e
  }
  return ''
}
const timeError = computed(() => {
  if (!form.start_at) return t('seg.needStart')
  if (!open.value && !form.end_at) return t('seg.needEnd')
  if (form.end_at && form.end_at < form.start_at) return '< ' + t('task.start')
  return ''
})
const invalid = computed(() => !!timeError.value || people.value.some((id) => rangeError(id)))

async function save() {
  if (invalid.value) return
  busy.value = true
  try {
    const periods = {}
    for (const id of people.value) {
      if (form.custom[id]) periods[id] = form.custom[id].map((r) => ({ start_at: r.start_at, end_at: r.end_at || null }))
    }
    const { data } = await api.put(`/tasks/${props.segment.id}/segment`, {
      start_at: form.start_at, end_at: open.value ? null : form.end_at,
      lead_worker_id: form.lead_worker_id || null, worker_ids: form.worker_ids, periods,
    })
    ElMessage.success(t('common.saved'))
    visible.value = false
    emit('saved', data)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <el-dialog v-model="visible" :title="t('seg.title')" width="min(640px, 96vw)" append-to-body class="segment-edit-dialog">
    <div v-if="segment" class="seg-head muted small">
      {{ segment.shift_date }} · {{ t('shift.' + segment.shift_kind) }} · {{ localName(auth.teamById(segment.team_id)) || '' }}
    </div>
    <el-form label-position="top" class="seg-form">
      <div class="seg-two">
        <el-form-item :label="t('task.start')" :error="timeError && !form.start_at ? timeError : ''">
          <DateTimeField v-model="form.start_at" :value-format="DT" format="MM-DD HH:mm" :max="'now'" :clearable="false" style="width: 100%" />
        </el-form-item>
        <el-form-item :label="t('task.end')" :error="form.start_at ? timeError : ''">
          <DateTimeField v-if="!open" v-model="form.end_at" :value-format="DT" format="MM-DD HH:mm" :max="'now'" :clearable="false" style="width: 100%" />
          <span v-else class="muted seg-open">{{ t('status.in_progress') }}</span>
        </el-form-item>
      </div>
      <el-form-item :label="t('lead.title')">
        <el-select v-model="form.lead_worker_id" filterable clearable :placeholder="t('lead.pick')" style="width: 100%">
          <el-option-group v-for="g in options" :key="g.label" :label="g.label">
            <el-option v-for="w in g.list" :key="w.id" :label="w.name" :value="w.id" />
          </el-option-group>
        </el-select>
      </el-form-item>
      <el-form-item :label="t('lead.members')">
        <el-select v-model="form.worker_ids" multiple filterable :placeholder="t('task.noWorkers')" style="width: 100%">
          <el-option-group v-for="g in options" :key="g.label" :label="g.label">
            <el-option v-for="w in g.list" :key="w.id" :label="w.name" :value="w.id" :disabled="w.id === form.lead_worker_id" />
          </el-option-group>
        </el-select>
      </el-form-item>

      <div class="seg-people-head">
        <b>{{ t('seg.people') }}</b>
        <span class="muted small">{{ totalPerson == null ? '' : t('seg.personHours', { n: Math.round(totalPerson * 100) / 100 }) }}</span>
      </div>
      <p class="muted small seg-hint">{{ t(open ? 'seg.hintOpen' : 'seg.hint') }}</p>
      <div v-if="!people.length" class="muted small">{{ t('task.noWorkers') }}</div>
      <div v-for="id in people" :key="id" class="seg-person">
        <div class="seg-person-top">
          <span class="seg-name">{{ id === form.lead_worker_id ? '★ ' : '' }}{{ $pn(nameOf(id)) }}</span>
          <span class="seg-hours">{{ fmtH(hoursOf(id)) }}</span>
          <el-tag v-if="!form.custom[id]" size="small" type="info">{{ t('seg.full') }}</el-tag>
          <span class="seg-spacer" />
          <el-button v-if="!form.custom[id]" size="small" :disabled="!form.start_at" @click="setCustom(id)">{{ t('seg.custom') }}</el-button>
          <el-button v-else size="small" @click="delete form.custom[id]">{{ t('seg.backToFull') }}</el-button>
        </div>
        <template v-if="form.custom[id]">
          <div v-for="(r, i) in form.custom[id]" :key="i" class="seg-range">
            <DateTimeField v-model="r.start_at" :value-format="DT" format="MM-DD HH:mm" :min="form.start_at" :max="form.end_at || 'now'" :clearable="false" :show-now="false" />
            <span class="seg-dash">→</span>
            <DateTimeField v-model="r.end_at" :value-format="DT" format="MM-DD HH:mm" :min="r.start_at || form.start_at" :max="form.end_at || 'now'"
                           :placeholder="t('seg.toEnd')" :show-now="false" />
            <el-button size="small" text :aria-label="t('common.delete')" @click="removeRange(id, i)">✕</el-button>
          </div>
          <div class="seg-range-foot">
            <el-button v-if="form.custom[id].length < MAX" size="small" text type="primary" @click="addRange(id)">+ {{ t('seg.addRange') }}</el-button>
            <span class="seg-err">{{ rangeError(id) }}</span>
          </div>
        </template>
      </div>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">{{ t('common.cancel') }}</el-button>
      <el-button type="primary" :loading="busy" :disabled="invalid" @click="save">{{ t('common.save') }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.seg-head { margin: -8px 0 8px; }
.seg-two { display: grid; grid-template-columns: 1fr 1fr; gap: 0 12px; }
.seg-open { line-height: 32px; }
.seg-people-head { display: flex; align-items: baseline; gap: 8px; margin: 4px 0 2px; }
.seg-hint { margin: 0 0 8px; line-height: 1.5; }
.seg-person { padding: 8px; margin-bottom: 6px; background: var(--el-fill-color-light); border-radius: 4px; }
.seg-person-top { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; min-height: 24px; }
.seg-name { font-weight: 600; overflow-wrap: anywhere; }
.seg-hours { font-size: 12px; }
.seg-spacer { flex: 1; }
.seg-range { display: grid; grid-template-columns: 1fr auto 1fr auto; align-items: center; gap: 6px; margin-top: 6px; }
.seg-dash { opacity: .6; }
.seg-range-foot { display: flex; align-items: center; gap: 8px; min-height: 24px; margin-top: 2px; }
.seg-err { font-size: 12px; color: var(--el-color-danger); }
@media (max-width: 640px) {
  .seg-two { grid-template-columns: 1fr; }
  .seg-range { grid-template-columns: 1fr auto; padding-top: 6px; border-top: 1px dashed var(--el-border-color); }
  .seg-range .seg-dash { display: none; }
  .seg-range > :nth-child(3) { grid-column: 1; }
}
</style>
