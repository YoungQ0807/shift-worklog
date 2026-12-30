<script setup>
// 填空复核：没匹配上的写法逐条判对错。不显示姓名；同样的写法只判一次，对全场生效。
// AI 只给建议，人点了才算分
import { computed, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElImage, ElMessage, ElTag } from 'element-plus'
import api from '../api'
import { triText } from '../examTime'
import { confirmBox } from '../confirm'

const props = defineProps({ paperId: { type: Number, required: true } })
const emit = defineEmits(['changed'])
const { t, locale } = useI18n()
const VERDICT = { right: 'success', wrong: 'danger', unsure: 'info' }
const rows = ref([]), ai = ref({ available: false, left: 0 }), loaded = ref(false), busy = ref(false), asking = ref(false)
const tri = (v) => triText(v, locale.value)
const url = computed(() => `/exams/papers/${props.paperId}/review`)
let alive = true
onUnmounted(() => { alive = false })
function show(x) { rows.value = x.items; ai.value = x.ai; loaded.value = true }
async function load() { show((await api.get(url.value)).data) }
// 还没判、AI 有把握的
const ready = computed(() => rows.value.flatMap((r) => r.answers.filter((a) => a.state === 'pending' && ['right', 'wrong'].includes(a.suggestion?.verdict)).map((a) => ({ item_id: r.item_id, value: a.value, correct: a.suggestion.verdict === 'right' }))))
async function send(path, body) {
  busy.value = true
  try { show((await api.post(url.value + path, body)).data); emit('changed'); return true } catch { return false } finally { busy.value = false }
}
function rule(r, a, correct) { if (a.state !== (correct ? 'correct' : 'wrong')) send('', { item_id: r.item_id, value: a.value, correct }) }
async function ask() { // 一次一批，直到问完
  asking.value = true
  const at = url.value
  try {
    for (let left = Infinity; alive && at === url.value && ai.value.left && ai.value.left < left;) {
      left = ai.value.left
      const x = (await api.post(at + '/suggest', {}, { timeout: 300000 })).data
      if (at === url.value) show(x)
    }
  } catch { /* 已提示 */ } finally { asking.value = false }
}
async function accept() {
  const list = ready.value, right = list.filter((x) => x.correct).length
  try { await confirmBox(t('exam.aiAcceptConfirm', { r: right, w: list.length - right }), t('exam.aiAccept'), { type: 'warning', lockScroll: false }) } catch { return }
  if (await send('/batch', { rulings: list })) ElMessage.success(t('common.saved'))
}
watch(() => props.paperId, load, { immediate: true })
defineExpose({ load })
</script>

<template>
  <div class="exam-review">
    <p class="xv-muted">{{ t(loaded && !rows.length ? 'exam.reviewNone' : 'exam.reviewHint') }}</p>
    <div v-if="rows.length && ai.available" class="xv-ai">
      <el-button :loading="asking" :disabled="busy || !ai.left" @click="ask">{{ t('exam.aiAsk', { n: ai.left }) }}</el-button>
      <el-button type="primary" :disabled="busy || asking || !ready.length" @click="accept">{{ t('exam.aiAccept') }} ({{ ready.length }})</el-button>
      <span class="xv-muted">{{ t('exam.aiHint') }}</span>
    </div>
    <article v-for="r in rows" :key="r.item_id" class="xv-item">
      <div><b>{{ r.no }}. {{ r.code }}</b> {{ tri(r.stem) }}</div>
      <el-image v-press v-if="r.image_url" :src="r.image_url" :preview-src-list="[r.image_url]" fit="contain" class="xv-img" preview-teleported />
      <div class="xv-ok">{{ t('exam.rightAnswer') }}: {{ r.answer.map((g) => g.join(' / ')).join(' | ') }}</div>
      <div v-for="a in r.answers" :key="JSON.stringify(a.value)" class="xv-row">
        <span class="xv-text"><b>{{ a.value.join(' | ') }}</b><small>{{ t('exam.writtenBy', { n: a.count }) }}</small>
          <small v-if="a.suggestion" class="xv-sug"><el-tag size="small" effect="plain" :type="VERDICT[a.suggestion.verdict]">{{ t('exam.aiVerdict.' + a.suggestion.verdict) }}</el-tag> {{ tri(a.suggestion.reason) }}</small></span>
        <el-tag size="small" class="xv-tag" :type="{ pending: 'warning', correct: 'success', wrong: 'danger' }[a.state]">{{ t('exam.itemState.' + a.state) }}</el-tag>
        <el-button size="small" type="success" :plain="a.state !== 'correct'" :disabled="busy" @click="rule(r, a, true)">{{ t('exam.ruleRight') }}</el-button>
        <el-button size="small" type="danger" :plain="a.state !== 'wrong'" :disabled="busy" @click="rule(r, a, false)">{{ t('exam.ruleWrong') }}</el-button>
      </div>
    </article>
  </div>
</template>

<style scoped>
.exam-review { display: grid; gap: 14px; }
.xv-muted { color: var(--el-text-color-regular); font-size: 14px; margin: 0; }
.xv-ai { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.xv-ai .el-button { margin: 0; }
.xv-item { border: 1px solid var(--el-border-color); border-radius: 8px; padding: 12px 14px; display: grid; gap: 8px; line-height: 1.5; overflow-wrap: anywhere; }
.xv-img { height: 180px; background: var(--image-bg); }
.xv-ok { color: var(--el-color-success-dark-2); }
.xv-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding-top: 8px; border-top: 1px solid var(--el-border-color-lighter); }
.xv-row .el-button { margin: 0; }
.xv-text { flex: 1 1 160px; min-width: 0; }
.xv-text small { display: block; color: var(--el-text-color-secondary); }
.xv-text .xv-sug { color: var(--el-text-color-regular); font-size: 13px; margin-top: 2px; }
.xv-tag { min-width: 96px; } /* 判完后标签变短，按钮不能挪位 */
@media (max-width: 600px) { .xv-text { flex-basis: 100%; } }
</style>
