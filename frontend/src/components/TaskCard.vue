<script setup>
import WorkPlanBadge from './WorkPlanBadge.vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { Picture } from '@element-plus/icons-vue'
import { localName, localText } from '../i18n'
import { fmtTime, shownShift, STATUS_TYPE } from '../format'
import { useAuth } from '../stores/auth'
import { useOutbox } from '../stores/outbox'
import ShiftTag from './ShiftTag.vue'
import TransText from './TransText.vue'
import { ElIcon, ElTag } from 'element-plus'

const props = defineProps({ task: { type: Object, required: true }, showHandoverCount: Boolean,
  originalShift: Boolean, // 按日期查的地方（任务页选了日期、出勤某天的任务）：显示归属班次，和查的日期对得上
  incoming: Boolean }) // incoming：接班的人在看（交接班「待接班」）
const { t } = useI18n()
const auth = useAuth()
const outbox = useOutbox()
// 离线时点了开始 / 完成还没同步的，按点的状态显示
const pending = computed(() => { const p = outbox.pendingStatus(props.task.id); return p && p !== props.task.status ? p : null })
// 移交过来、上一班已经开始干的：显示为进行中（开始时间等接手的人选）
const status = computed(() => pending.value || (props.task.continued ? 'continued' : props.task.taken_over ? 'in_progress' : props.task.status))
const leftover = computed(() => localText(props.task.leftover, props.task.leftover_source_lang))
// 项目设了计划开始、还没到：写「计划 … 开始」（这之前它不在待办里，只在项目、任务页能看到）
const pendingDevices = computed(() => (props.task.devices || []).filter((d) => d.result === 'pending').length)
// 换班：接班的人看到「待接班 / 可接班」，原班下班后看到「待移交」
const takeover = computed(() => {
  const phase = props.task.takeover?.phase
  if (props.incoming || (phase === 'ready' && props.task.perms?.takeover)) return phase
  return phase === 'ready' ? 'leaving' : null
})
const shift = computed(() => (props.originalShift ? props.task : shownShift(props.task, pending.value || props.task.status)))
const planned = computed(() => props.task.visible_from && (props.task.status === 'not_started' || new Date(props.task.chain_started_at) > new Date()))
</script>

<template>
  <div :class="['card', `st-${status}`, { overdue: task.overdue }]">
    <div class="row1">
      <el-tag :type="STATUS_TYPE[status]" size="small" effect="dark">{{ task.continued ? t('continuation.continued') : t(`status.${status}`) }}</el-tag>
      <el-tag v-if="pending" type="warning" size="small" effect="plain">⏳ {{ t('outbox.pendingShort') }}</el-tag>
      <el-tag v-if="takeover" :type="takeover === 'ready' ? 'warning' : 'info'" size="small" :effect="takeover === 'ready' ? 'dark' : 'plain'">⇄ {{ t('takeover.' + takeover) }}</el-tag>
      <span class="team">{{ auth.teamLabel(task.team_id) }}</span>
      <ShiftTag :kind="shift.shift_kind" />
      <span class="muted">{{ shift.shift_date.slice(5) }}</span>
      <el-tag v-if="task.late_start" type="danger" size="small" effect="plain">⏰ {{ t('booking.late', { at: fmtTime(task.chain_started_at) }) }}</el-tag>
      <el-tag v-else-if="planned" type="warning" size="small" effect="plain">⏰ {{ t('proj.startTag', { t: fmtTime(task.chain_started_at) }) }}</el-tag>
      <el-tag v-if="task.overdue && !task.late_start" type="danger" size="small" effect="dark">{{ task.work_plan ? t('workPlan.plannedLate') : t('overdue.badge') + ' ' + Math.floor(task.age_hours) + 'h' }}</el-tag>
      <el-tag v-if="task.inspection_id" size="small" type="success" effect="plain">{{ t('insp.tag') }}</el-tag>
      <el-tag v-if="task.project" size="small" type="primary" effect="plain" class="ptag">📁 {{ localText(task.project.name, task.project.source_lang).text }} {{ task.project.done }}/{{ task.project.total }}</el-tag>
      <el-tag v-if="task.kind === 'fault' || task.kind === 'maintenance'" size="small" :type="task.kind === 'fault' ? 'danger' : 'warning'" effect="plain" class="ptag">{{ t('task.kinds.' + task.kind) }}</el-tag>
      <el-tag v-if="task.log_count" size="small" type="info" effect="plain" class="ptag" :title="t('tlog.countHint', { n: task.log_count })">📝 {{ task.log_count }}</el-tag>
      <el-tag v-if="task.equipment" size="small" type="info" effect="plain" class="ptag equipment-tag">
        <span>⚙ {{ task.equipment.code }} {{ localText(task.equipment.name, task.equipment.source_lang).text }}<template v-if="task.equipment_part && !(task.equipments?.length > 1)"> · {{ localText(task.equipment_part).text }}</template></span>
        <strong v-if="task.equipments?.length > 1">+{{ task.equipments.length - 1 }}</strong>
      </el-tag>
      <el-tag v-if="pendingDevices" size="small" type="danger" effect="plain" class="ptag">⚠ {{ t('devres.pendingN', { n: pendingDevices }) }}</el-tag>
      <el-tag v-if="task.transferable === false" size="small" type="info" effect="plain">🔒 {{ t('task.notTransferable') }}</el-tag>
      <el-tag v-if="task.round_no" size="small" effect="plain">{{ t('continuation.round', { n: task.round_no }) }}</el-tag>
      <el-tag v-else-if="task.source_task_id != null" size="small" effect="plain">{{ t('ho.continued', { n: task.handover_count + 1 }) }}</el-tag>
      <el-tag v-if="showHandoverCount && task.handover_count > 0" size="small" type="danger" effect="plain">{{ t('ho.times', { n: task.handover_count }) }}</el-tag>
      <el-tag v-if="task.handover_in?.kind !== 'continue' && task.handover_in" size="small" effect="plain">← {{ auth.teamLabel(task.handover_in.team_id) }}</el-tag>
      <el-tag v-if="!task.continued && task.handover_out" size="small" type="warning" effect="plain">→ {{ auth.teamLabel(task.handover_out.team_id) }}</el-tag>
      <WorkPlanBadge :plan="task.work_plan" />
      <span class="spacer" />
      <span v-if="task.attachments.length" class="muted"><el-icon><Picture /></el-icon> {{ task.attachments.length }}</span>
    </div>
    <TransText class="content" :tri="task.content" :src-lang="task.source_lang" field="content" :manual-fields="task.manual_fields || []" compact />
    <div v-if="leftover.text" class="leftover">⚠ {{ leftover.text }}</div>
    <div class="row3 muted">
      <span v-if="status === 'in_progress'" :class="{ 'pause-placeholder': !task.paused }" :aria-hidden="!task.paused">⏸ {{ t('continuation.pause') }} {{ task.end_at ? fmtTime(task.end_at).slice(-5) : '00:00' }}</span>
      <span v-if="task.lead" class="lead">★ {{ t('lead.title') }}：{{ task.lead.name }}</span>
      <span v-if="task.workers.length">👷 {{ task.workers.map((w) => w.name).join('、') }}</span>
      <span>✎ {{ $pn(task.created_by_name) }} {{ fmtTime(task.recorded_at) }}</span>
      <span v-if="task.updated_by !== task.created_by || task.updated_at !== task.created_at">↻ {{ $pn(task.updated_by_name) }} {{ fmtTime(task.updated_at) }}</span>
    </div>
  </div>
</template>

<style scoped>
.card { background: var(--el-bg-color); border-radius: 8px; padding: 10px 12px; border-left: 4px solid var(--el-text-color-disabled); cursor: pointer; }
.card:hover { box-shadow: 0 2px 8px rgba(0,0,0,.08); }
.st-in_progress { border-left-color: var(--el-color-warning); }
.st-done { border-left-color: var(--el-color-success); }
.st-discarded { border-left-color: var(--el-color-danger); opacity: .75; }
.pause-placeholder { visibility: hidden; }
.st-continued { opacity: .8; }
.st-handed_over { border-left-color: var(--el-color-primary); opacity: .8; }
.card.overdue { border-left-color: var(--el-color-danger); background: var(--el-color-danger-light-9); }
.row1 { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.team { font-weight: 600; }
.spacer { flex: 1; }
.content { margin: 6px 0 4px; line-height: 1.5; }
.content :deep(.text) { display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.lead { color: var(--warn-text); }
.orig { color: var(--el-text-color-placeholder); font-size: 12px; }
.leftover { color: var(--warn-text); font-size: 13px; margin-bottom: 4px; }
.row3 { display: flex; gap: 12px; flex-wrap: wrap; font-size: 12px; }
.muted { color: var(--el-text-color-secondary); display: inline-flex; align-items: center; gap: 2px; }
.ptag { max-width: 240px; overflow: hidden; text-overflow: ellipsis; }
.equipment-tag :deep(.el-tag__content) { display: flex; min-width: 0; gap: 5px; }
.equipment-tag span { overflow: hidden; text-overflow: ellipsis; }
.equipment-tag strong { flex: none; }
</style>
