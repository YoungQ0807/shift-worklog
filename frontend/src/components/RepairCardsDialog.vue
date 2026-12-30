<script setup>
// 首页「待确认的维修经验卡」点开的窗口。确认过的留在原处、只变状态，下面的不会往上跳
import { onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElDialog } from 'element-plus'
import api from '../api'
import RepairCard from './RepairCard.vue'

const emit = defineEmits(['changed', 'open-task'])
const open = defineModel({ type: Boolean })
const { t } = useI18n()
const items = ref([])
const loading = ref(false)
const failed = ref(false)
let request = 0
let timer
let polls = 0
async function load() {
  const mine = ++request
  clearTimeout(timer)
  loading.value = true
  failed.value = false
  try {
    const { data } = await api.get('/experience-cards/pending', { params: { limit: 200 }, silent: true })
    if (mine === request) items.value = data.items
  } catch {
    if (mine === request) failed.value = true
  } finally {
    if (mine === request) loading.value = false
  }
}
watch(open, (v) => { if (v) { items.value = []; load() } else { request++; clearTimeout(timer) } })
onUnmounted(() => { request++; clearTimeout(timer) })
defineExpose({ load: () => open.value && load() })
/** 重新起草、等翻译的卡：待确认接口里没有它们，按任务读回来换上 */
function wait() {
  clearTimeout(timer)
  const busy = items.value.filter((c) => c.status === 'queued' || c.translation_status === 'pending')
  if (!busy.length || polls > 60) return
  timer = setTimeout(async () => {
    const mine = request
    for (const id of new Set(busy.map((c) => c.task_id))) {
      const r = await api.get('/experience-cards', { params: { task_id: id }, silent: true }).catch(() => null)
      if (mine !== request) return
      const fresh = new Map((r?.data.items || []).map((c) => [c.id, c]))
      items.value = items.value.map((c) => fresh.get(c.id) || c)
    }
    wait()
  }, polls++ < 20 ? 4000 : 20000)
}
function update(card) {
  request++
  loading.value = false
  items.value = items.value.map((c) => (c.id === card.id ? card : c))
  polls = 0
  wait()
  emit('changed')
}
</script>

<template>
  <el-dialog v-model="open" class="rcards-dlg" :title="t('rcard.pending')" width="min(760px, 96vw)" top="5vh" append-to-body>
    <div v-loading="loading" v-rove="'.rcard'" class="rcd-list">
      <RepairCard v-for="c in items" :key="c.id" :card="c" @update="update" @stale="load" @open-task="emit('open-task', $event)" />
      <p v-if="!loading && !items.length" class="rcd-none">{{ failed ? t('common.requestFailed') : t('rcard.noPending') }}</p>
    </div>
  </el-dialog>
</template>

<style scoped>
.rcd-list { height: min(70vh, 680px); overflow-y: auto; scrollbar-gutter: stable; }
.rcd-none { color: var(--el-text-color-secondary); }
</style>
