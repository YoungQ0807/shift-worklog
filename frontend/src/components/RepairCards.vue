<script setup>
// 任务详情里的「维修经验」：这件事自己的卡 + 同一台设备以前确认过的卡
import { computed, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElMessage } from 'element-plus'
import api from '../api'
import { translateError } from '../apiErrors'
import RepairCard from './RepairCard.vue'

// version 变了（完成、重开、改检查结果）就重新读
const props = defineProps({ taskId: { type: Number, required: true }, version: { type: String, default: '' } })
const emit = defineEmits(['open-task', 'changed'])
const { t, locale } = useI18n()
const empty = () => ({ items: [], related: [], can_draft: [] })
const data = ref(empty())
const loaded = ref(false)
const failed = ref(false)
const busy = ref(false)
let request = 0
let timer
let polls = 0
let checks = 0
async function load() {
  const mine = ++request
  clearTimeout(timer)
  try {
    const r = await api.get('/experience-cards', { params: { task_id: props.taskId }, silent: true })
    if (mine !== request) return
    data.value = r.data
    failed.value = false
  } catch (err) {
    if (mine !== request) return
    failed.value = true
    if ([403, 404].includes(err.response?.status)) data.value = empty() // 看不了了，旧内容不留
  } finally {
    if (mine === request) { loaded.value = true; wait() }
  }
}
/** 正在起草、正在翻译：过几秒再问，久了就慢一点；完成后约 5 分钟程序才起草，所以还没有卡的隔一分钟看一次，看 8 次 */
function wait() {
  clearTimeout(timer)
  const { items, related, can_draft: todo } = data.value
  if (items.some((c) => c.status === 'queued')) timer = setTimeout(load, polls++ < 20 ? 4000 : 20000)
  else if ([...items, ...related].some((c) => c.translation_status === 'pending') && polls < 20) { polls++; timer = setTimeout(load, 5000) }
  else if (todo.length && checks < 8) { checks++; timer = setTimeout(load, 60000) }
}
watch(() => props.taskId, () => { data.value = empty(); loaded.value = false; polls = checks = 0; load() }, { immediate: true })
watch(() => props.version, () => { polls = checks = 0; load() })
onUnmounted(() => { request++; clearTimeout(timer) })

function update(list, card) {
  request++ // 保存前发出的读取回来就不要了
  data.value = { ...data.value, [list]: data.value[list].map((c) => (c.id === card.id ? card : c)) }
  polls = 0
  wait()
  emit('changed')
}
async function draft(e) {
  if (busy.value) return
  busy.value = true
  const id = props.taskId
  try {
    await api.post('/experience-cards', { task_id: id, equipment_id: e.id }, { silent: true })
    emit('changed')
  } catch (err) {
    ElMessage.error(translateError(err.response?.data?.detail || '', locale.value, t) || t('common.requestFailed'))
  } finally { // 没成也重新读：可能程序刚好起草了
    if (id === props.taskId) { polls = 0; await load() }
    busy.value = false
  }
}
const none = computed(() => loaded.value && !data.value.items.length && !data.value.related.length && !data.value.can_draft.length)
</script>

<template>
  <section class="rcards">
    <h4>{{ t('rcard.title') }}</h4>
    <RepairCard v-for="c in data.items" :key="c.id" :card="c" :link="false" @update="update('items', $event)" @stale="load" />
    <div v-if="data.can_draft.length" class="rcs-draft">
      <el-button v-for="e in data.can_draft" :key="e.id" size="small" :disabled="busy" @click="draft(e)">{{ t('rcard.draft', { code: e.code }) }}</el-button>
    </div>
    <template v-if="data.related.length">
      <p class="rcs-sub">{{ t('rcard.related') }}</p>
      <div v-rove="'.rcard-head'">
        <RepairCard v-for="c in data.related" :key="c.id" :card="c" line @update="update('related', $event)" @stale="load" @open-task="emit('open-task', $event)" />
      </div>
    </template>
    <p v-if="none || !loaded || failed" class="rcs-none">{{ !loaded ? ' ' : failed ? t('common.requestFailed') : t('rcard.none') }}</p>
  </section>
</template>

<style scoped>
.rcs-none, .rcs-sub { color: var(--el-text-color-secondary); font-size: 12px; min-height: 18px; margin: 4px 0 8px; }
.rcs-draft { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
.rcs-draft .el-button { margin: 0; }
</style>
