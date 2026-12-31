<script setup>
import WorkPlanBadge from './WorkPlanBadge.vue'
import EquipmentSparePreview from './EquipmentSparePreview.vue'
import { ElButton, ElDrawer, ElProgress, ElTag } from 'element-plus'
// 项目详情（首页交接班里点项目文件夹打开）：项目信息、进度、全部小项目；点小项目打开任务详情，右上角「添加小项目」
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'
import api from '../api'
import { localName, localText } from '../i18n'
import { isNarrow } from '../format'
import { useAuth } from '../stores/auth'
import ShiftTag from './ShiftTag.vue'
import TaskCard from './TaskCard.vue'
import TaskDetail from './TaskDetail.vue'

const props = defineProps({ modelValue: Boolean, projectId: { type: Number, default: null } })
const emit = defineEmits(['update:modelValue', 'add', 'changed'])
const { t } = useI18n()
const auth = useAuth()
const visible = computed({ get: () => props.modelValue, set: (v) => emit('update:modelValue', v) })
const p = ref(null)
const loading = ref(false)

let seq = 0
async function load() {
  const id = props.projectId
  if (!id) return
  const current = ++seq
  if (p.value?.id !== id) p.value = null // 换了项目：不能先显示上一个
  loading.value = true
  try {
    const { data } = await api.get(`/projects/${id}`)
    if (current === seq) p.value = data
  } finally { if (current === seq) loading.value = false }
}
watch(() => [props.modelValue, props.projectId], ([open]) => { if (open) load() }, { immediate: true })
defineExpose({ load })

const name = computed(() => (p.value ? localText(p.value.name, p.value.source_lang).text : ''))
const pct = computed(() => (p.value?.total ? Math.round(((p.value.done + p.value.discarded) / p.value.total) * 100) : 0))
const taskOpen = ref(false)
const taskId = ref(null)
function openTask(s) { taskId.value = s.id; taskOpen.value = true }
function changed() { load(); emit('changed') }
</script>

<template>
  <el-drawer v-model="visible" :size="isNarrow() ? '100%' : '600px'" :title="name" append-to-body class="proj-drawer-x">
    <div v-rove="'.card'" v-loading="loading" class="pd-body">
      <template v-if="p">
        <div class="pd-row">
          <el-tag effect="plain">{{ localName(auth.teamById(p.team_id)) }}</el-tag>
          <template v-if="p.shift_date"><ShiftTag :kind="p.shift_kind" /> <span>{{ p.shift_date.slice(5) }}</span></template>
          <el-tag v-if="p.closed_at" type="success">{{ t('proj.closedTag') }} {{ dayjs(p.closed_at).format('MM-DD HH:mm') }}</el-tag>
          <span class="pd-grow" />
          <el-button v-if="p.can_add" type="primary" size="small" @click="emit('add', p)">+ {{ t('proj.addItem') }}</el-button>
        </div>
        <WorkPlanBadge :plan="p.work_plan" />
        <div v-if="p.equipment" class="pd-row">{{ p.equipment.code }} · {{ localText(p.equipment.name, p.equipment.source_lang).text }} <EquipmentSparePreview :equipment-id="p.equipment_id" /></div>
        <el-progress :percentage="pct" :status="p.closed_at ? 'success' : undefined" :stroke-width="12" />
        <div class="pd-muted">
          {{ t('proj.counts', { done: p.done, total: p.total, open: p.open }) }}<template v-if="p.discarded"> · {{ t('proj.discarded', { n: p.discarded }) }}</template>
          · {{ $pn(p.created_by_name) }} {{ dayjs(p.created_at).format('MM-DD HH:mm') }}
          · {{ p.transferable ? t('proj.transferableHint') : t('proj.fixedHint') }}
        </div>
        <h4 class="pd-h">{{ t('proj.subs') }}</h4>
        <div v-if="!p.subs.length" class="pd-muted">{{ t('proj.noItems') }}</div>
        <TaskCard v-for="s in p.subs" :key="s.id" :task="s" class="pd-card" @click="openTask(s)" />
      </template>
    </div>
    <TaskDetail v-model="taskOpen" :task-id="taskId" @changed="changed" />
  </el-drawer>
</template>

<style scoped>
.pd-body { display: flex; flex-direction: column; gap: 10px; min-height: 120px; }
.pd-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; font-size: 13px; }
.pd-grow { flex: 1; }
.pd-muted { color: var(--el-text-color-secondary); font-size: 13px; line-height: 1.5; }
.pd-h { margin: 8px 0 0; font-size: 15px; }
.pd-card { cursor: pointer; }
</style>
