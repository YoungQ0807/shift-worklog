<script setup>
// 任务详情里的「故障快照」：这件事每台设备一份，点开看故障前后的 WinCC 曲线（用户 2026-12-27，docs/LEARNING_DESIGN.md）。
// 没有快照也占一行，填检查结果时布局不跳。
import { onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton } from 'element-plus'
import api from '../api'
import { fmtFull } from '../format'
import FaultSnapshotDialog from './FaultSnapshotDialog.vue'

// version 变了（填了检查结果、改了类型）就重新读；程序每分钟才找一次故障，所以没有时过一会儿再读一次
const props = defineProps({ taskId: { type: Number, required: true }, version: { type: String, default: '' } })
const { t } = useI18n()
const items = ref([])
const loaded = ref(false)
const failed = ref(false)
const open = ref(false)
const current = ref(null)
let request = 0
let timer
async function load(again = 1) {
  const mine = ++request
  clearTimeout(timer)
  try {
    const { data } = await api.get('/fault-snapshots', { params: { task_id: props.taskId }, silent: true })
    if (mine !== request) return
    items.value = data.items
    failed.value = false
    if (again) timer = setTimeout(() => load(again - 1), 75000)
  } catch {
    if (mine === request) failed.value = true
  } finally {
    if (mine === request) loaded.value = true
  }
}
watch(() => props.taskId, () => { items.value = []; loaded.value = false; load() }, { immediate: true })
watch(() => props.version, () => load())
onUnmounted(() => { request++; clearTimeout(timer) })
function show(s) { current.value = s; open.value = true }
</script>

<template>
  <section class="fault-snaps">
    <h4>{{ t('snap.title') }}</h4>
    <div v-rove="'.fsn-btn'" class="fsn-line">
      <el-button v-for="s in items" :key="s.id" size="small" class="fsn-btn" @click="show(s)">
        📈 {{ s.equipment.code }} · {{ fmtFull(s.fault_at) }}<template v-if="s.ignored"> · {{ t('snap.ignored') }}</template>
      </el-button>
      <span v-if="loaded && !items.length" class="fsn-none">{{ failed ? t('common.requestFailed') : t('snap.none') }}</span>
    </div>
    <FaultSnapshotDialog v-model="open" :snapshot="current" @changed="load()" />
  </section>
</template>

<style scoped>
.fsn-line { display: flex; flex-wrap: wrap; gap: 8px; min-height: 24px; align-items: center; }
.fsn-btn { margin: 0; height: auto; min-height: 24px; white-space: normal; }
.fsn-none { color: var(--el-text-color-secondary); font-size: 12px; }
</style>
