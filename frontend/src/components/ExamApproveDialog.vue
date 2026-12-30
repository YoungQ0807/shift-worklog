<script setup>
// 批量核对：选语言 → 确认 → 说明哪些没有核对成功、为什么
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElAlert, ElButton, ElCheckbox, ElCheckboxGroup, ElDialog, ElMessage } from 'element-plus'
import api from '../api'

const visible = defineModel({ type: Boolean })
const props = defineProps({ questions: { type: Array, default: () => [] } }) // [{ id, version }]
const emit = defineEmits(['saved'])
const { t, locale } = useI18n()
const LANGS = ['en', 'sr', 'zh']
const langs = ref([]), all = ref(false), busy = ref(false), result = ref(null)
const reasons = computed(() => {
  const m = {}
  for (const s of result.value?.skipped || []) (m[s.reason] ||= []).push(s.code)
  return Object.entries(m)
})
watch(visible, (v) => { if (v) { langs.value = [...new Set(['en', locale.value])]; all.value = false; result.value = null } })
async function run() {
  busy.value = true
  try {
    const r = (await api.post('/exams/questions/approve', { questions: props.questions, langs: langs.value, confirm_all_correct: all.value }, { timeout: 120000 })).data
    emit('saved', r)
    if (r.skipped.length) result.value = r
    else { ElMessage.success(t('exam.bulkDone', { n: r.approved })); visible.value = false }
  } catch { /* 已提示 */ } finally { busy.value = false }
}
</script>

<template>
  <el-dialog v-model="visible" data-enter="cancel" :title="t('exam.bulkTitle')" width="min(520px,94vw)" append-to-body :close-on-click-modal="false">
    <div class="xad">
      <template v-if="!result">
        <p>{{ t('exam.bulkText', { n: questions.length }) }}</p>
        <div><div class="xad-label">{{ t('exam.approveLangs') }}</div><el-checkbox-group v-model="langs"><el-checkbox v-for="l in LANGS" :key="l" :value="l">{{ t('exam.langs.' + l) }}</el-checkbox></el-checkbox-group><small>{{ t('exam.bulkLangs') }}</small></div>
        <el-checkbox v-model="all" class="xad-all">{{ t('exam.bulkAllCorrect') }}</el-checkbox>
      </template>
      <template v-else>
        <el-alert type="warning" :closable="false" :title="t('exam.bulkPart', { n: result.approved, s: result.skipped.length })" />
        <div v-for="[k, codes] in reasons" :key="k"><b>{{ t('exam.bulkSkip.' + k) }}: {{ codes.length }}</b><div class="xad-codes">{{ codes.join(', ') }}</div></div>
      </template>
    </div>
    <template #footer>
      <template v-if="!result"><el-button @click="visible = false">{{ t('common.cancel') }}</el-button><el-button type="primary" :loading="busy" :disabled="!langs.length || !questions.length" @click="run">{{ t('exam.approve') }} ({{ questions.length }})</el-button></template>
      <el-button v-else type="primary" @click="visible = false">{{ t('common.close') }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.xad { display: grid; gap: 14px; line-height: 1.55; min-height: 210px; align-content: start; }
.xad p { margin: 0; }
.xad-label { font-weight: 600; }
.xad small { color: var(--el-text-color-regular); }
.xad-all { height: auto; white-space: normal; }
.xad-codes { max-height: 120px; overflow-y: auto; color: var(--el-text-color-regular); font-size: 13px; overflow-wrap: anywhere; }
</style>
