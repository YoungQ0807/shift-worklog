<script setup>
import { ElButton, ElTag } from 'element-plus'
// 任务表单里的「推荐人员」：按历史统计（修过这台设备 / 这个部件 / 类似问题、平均用时、现在忙不忙）排序，
// 只在这个班次能分配的人里排；纯程序统计，不调用 AI。点一个人 = 加进参与人员（没带队人时设为带队人）
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import api from '../api'
import { translateError } from '../apiErrors'

const props = defineProps({ query: { type: Object, required: true }, picked: { type: Array, default: () => [] } })
const emit = defineEmits(['pick'])
const { t, locale } = useI18n()
const errText = (e) => { const d = e.response?.data?.detail; return typeof d === 'string' ? translateError(d, locale.value, t) : t('common.requestFailed') }
const open = ref(false)
const loading = ref(false)
const items = ref([])
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    const params = Object.fromEntries(Object.entries(props.query).filter(([, v]) => v !== null && v !== undefined && v !== ''))
    const { data } = await api.get('/dispatch/recommend', { params, silent: true })
    items.value = data.items
  } catch (e) {
    items.value = []
    error.value = errText(e)
  } finally {
    loading.value = false
  }
}
function toggle() {
  open.value = !open.value
  if (open.value) load()
}
// 内容文字改了不自动重查（每打一个字查一次太频繁）；设备、部件、类型、班组变了才重查
watch(() => JSON.stringify({ ...props.query, text: undefined }), () => { if (open.value) load() })

function reasons(r) {
  const out = []
  if (r.part) out.push(t('rec.part', { n: r.part }))
  if (r.equipment) out.push(t('rec.equipment', { n: r.equipment }) + (r.avg_hours != null ? t('rec.avg', { h: r.avg_hours }) : ''))
  if (r.similar) out.push(t('rec.similar', { n: r.similar }))
  if (r.kind) out.push(t('rec.kind', { n: r.kind }))
  if (!out.length) out.push(t('rec.total', { n: r.total }))
  return out.join(' · ')
}
</script>

<template>
  <div class="trec-box">
    <el-button size="small" link type="primary" @click="toggle">{{ open ? t('rec.hide') : t('rec.btn') }}</el-button>
    <div v-if="open" v-loading="loading" v-rove class="trec-list">
      <div class="trec-hint muted small">{{ t('rec.hint') }}</div>
      <div v-if="error" class="trec-err small">{{ error }}</div>
      <div v-else-if="!loading && !items.length" class="muted small">{{ t('rec.none') }}</div>
      <button v-for="r in items" :key="r.worker_id" type="button" class="trec-row" :class="{ picked: picked.includes(r.worker_id) }"
              @click="emit('pick', r.worker_id)">
        <span class="trec-name">{{ $pn(r.name) }}</span>
        <el-tag v-if="r.busy" type="danger" size="small">{{ t('rec.busy') }}</el-tag>
        <el-tag v-else-if="r.assigned" type="warning" size="small">{{ t('rec.assigned', { n: r.assigned }) }}</el-tag>
        <el-tag v-else type="success" size="small">{{ t('rec.free') }}</el-tag>
        <span class="trec-why">{{ reasons(r) }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.trec-box { margin: -6px 0 10px; }
.trec-list { border: 1px solid var(--el-border-color-lighter); border-radius: 6px; padding: 6px; min-height: 40px; }
.trec-hint { margin-bottom: 4px; line-height: 1.4; }
.trec-err { color: var(--el-color-danger); }
.trec-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; width: 100%; text-align: left; background: none; border: 0; border-bottom: 1px dashed var(--el-border-color-lighter); padding: 5px 2px; cursor: pointer; font: inherit; color: inherit; }
.trec-row:hover { background: var(--el-fill-color-light); }
.trec-row.picked .trec-name::after { content: ' ✓'; color: var(--el-color-success); }
.trec-name { font-weight: 600; }
.trec-why { color: var(--el-text-color-secondary); font-size: 12px; flex-basis: 100%; }
</style>
