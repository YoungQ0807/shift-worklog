<script setup>
import { ElButton, ElDialog, ElTable, ElTableColumn } from 'element-plus'
// 操作详情（操作记录页点开一条）：这次改了什么，全部列出来；对象还在的，可以再打开看现在的样子
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import api from '../api'
import { useAuditFormat } from '../auditFormat'
import { fmtFull, isNarrow } from '../format'
import { useAuth } from '../stores/auth'
import AuditPeek from './AuditPeek.vue'
import EquipmentDocs from './EquipmentDocs.vue'
import EquipmentParts from './EquipmentParts.vue'
import ProjectDrawer from './ProjectDrawer.vue'
import TaskDetail from './TaskDetail.vue'

// entry = { ids, title, at, who }：同一次操作的几条字段改动合在一起
const props = defineProps({ entry: { type: Object, default: null } })
const open = defineModel({ type: Boolean })
const { t, te, locale } = useI18n()
const auth = useAuth()
const router = useRouter()
const fmt = useAuditFormat({ t, te, auth })

const data = ref(null)
const loading = ref(false)
let seq = 0
watch(() => [open.value, props.entry, locale.value], async ([on]) => {
  const current = ++seq
  if (!on || !props.entry) return
  data.value = null
  loading.value = true
  try {
    const r = await api.get('/audit/detail', { params: { ids: props.entry.ids.join(','), lang: locale.value } })
    if (current === seq) data.value = r.data
  } catch { /* 出错提示由 api.js 统一弹出 */ } finally {
    if (current === seq) loading.value = false
  }
}, { immediate: true })

const shown = computed(() => {
  const omitted = { n: 0 }
  if (!data.value) return { rows: [], omitted: 0, compare: false }
  const names = { ...data.value.names, equipment_codes: data.value.equipment_codes, part_names: data.value.part_names }
  const rows = data.value.items.flatMap((r) => fmt.lines(r, { names, full: true, omitted }))
  return { rows, omitted: omitted.n, compare: rows.some((r) => r.old != null) }
})

const target = computed(() => data.value?.target)
const NOUN = { equipment_part: 'equipment_part', equipment_doc: 'equipment_doc', spare: 'spare_part' }
const openLabel = computed(() => target.value && t('log.ui.open', { n: t('log.ent.' + (NOUN[target.value.kind] || target.value.kind)) }))
const view = ref({ kind: null, id: null }) // 正在看的对象
const equipment = ref(null)
const shows = (kind) => computed({ get: () => view.value.kind === kind, set: (v) => { if (!v) view.value = { ...view.value, kind: null } } })
const taskOpen = shows('task'), projectOpen = shows('project'), partsOpen = shows('equipment_part'), docsOpen = shows('equipment_doc'), peekOpen = shows('peek')
const opening = ref(false)
async function openTarget() {
  const g = target.value
  if (g.kind === 'ai_report') { // 分析页按当前单位列报告：先换到报告所属的单位
    if (g.department_id && g.department_id !== auth.dept) auth.setDept(g.department_id)
    return router.push({ name: 'analysis', query: { open: g.id } })
  }
  const current = seq
  if (['equipment', 'spare'].includes(g.kind)) { view.value = { ...g, kind: 'peek', type: g.kind }; return }
  if (g.equipment_id) {
    opening.value = true
    let found
    try { found = (await api.get(`/equipment/${g.equipment_id}`)).data } catch { return } finally { opening.value = false }
    if (current !== seq || !open.value) return // 等的时候已经关掉或换了一条
    equipment.value = found
  }
  view.value = { ...g }
}
watch(open, (v) => { if (!v) view.value = { kind: null, id: null } })
</script>

<template>
  <el-dialog v-model="open" class="audit-dlg" :title="t('log.ui.detail')" width="min(760px, 96vw)" :top="isNarrow() ? '3vh' : '8vh'" append-to-body>
    <div v-if="entry" class="ad-head">
      <div class="ad-title">{{ entry.title }}</div>
      <div class="ad-muted">{{ fmtFull(entry.at) }}<template v-if="target?.department"> · {{ t('log.ui.dept') }}: {{ target.department }}</template></div>
    </div>
    <div v-loading="loading" class="ad-body">
      <template v-if="data">
        <el-table v-if="shown.rows.length" :data="shown.rows" size="small" border>
          <el-table-column prop="label" :label="t('audit.field')" :width="isNarrow() ? 96 : 170" />
          <el-table-column v-if="shown.compare" :label="t('log.ui.before')"><template #default="{ row }"><div class="ad-val">{{ row.old ?? '' }}</div></template></el-table-column>
          <el-table-column :label="t(shown.compare ? 'log.ui.after' : 'log.ui.value')"><template #default="{ row }"><div class="ad-val">{{ row.new }}</div></template></el-table-column>
        </el-table>
        <p v-else class="ad-muted">{{ t('log.ui.noDetail') }}</p>
        <p v-if="shown.omitted" class="ad-muted">{{ t('log.ui.omitted', { n: shown.omitted }) }}</p>
        <p v-if="!target" class="ad-muted">{{ t('log.ui.gone') }}</p>
      </template>
    </div>
    <template #footer>
      <el-button @click="open = false">{{ t('common.close') }}</el-button>
      <el-button v-if="target" type="primary" :loading="opening" @click="openTarget">{{ openLabel }}</el-button>
    </template>
  </el-dialog>
  <TaskDetail v-model="taskOpen" :task-id="view.id" />
  <ProjectDrawer v-model="projectOpen" :project-id="view.id" />
  <EquipmentParts v-model="partsOpen" :equipment="equipment" />
  <EquipmentDocs v-model="docsOpen" :equipment="equipment" />
  <AuditPeek v-model="peekOpen" :target="view" />
</template>

<style scoped>
.ad-head { margin-bottom: 12px; }
.ad-title { font-weight: 600; line-height: 1.5; overflow-wrap: anywhere; }
.ad-muted { color: var(--el-text-color-secondary); font-size: 13px; margin: 6px 0 0; }
.ad-body { min-height: 200px; max-height: 62vh; overflow-y: auto; }
.ad-val { white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
