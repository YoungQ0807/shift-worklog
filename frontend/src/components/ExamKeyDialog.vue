<script setup>
// 改正这场考试里一道题的标准答案，或作废这道题；全场成绩马上按新的算。题库里的答案要另外改
import { reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElAlert, ElButton, ElDialog, ElInput, ElMessage, ElRadio, ElRadioGroup } from 'element-plus'
import api from '../api'
import { triText } from '../examTime'

const visible = defineModel({ type: Boolean })
const props = defineProps({ paper: { type: Object, default: null }, item: { type: Object, default: null } })
const emit = defineEmits(['saved'])
const { t, locale } = useI18n()
const f = reactive({ mode: 'answer', value: null, blanks: [], reason: '' }), busy = ref(false)
const tri = (v) => triText(v, locale.value)
watch(visible, (v) => {
  if (!v) return
  const a = props.item.answer
  Object.assign(f, { mode: props.item.override === 'void' ? 'void' : 'answer', reason: '', value: Array.isArray(a) && props.item.type === 'multi' ? [...a] : a, blanks: props.item.type === 'blank' ? a.map((g) => g.join('\n')) : [] })
})
const on = (k) => (props.item.type === 'multi' ? f.value.includes(k) : f.value === k)
function pick(k) { f.value = props.item.type === 'multi' ? (on(k) ? f.value.filter((x) => x !== k) : [...f.value, k].sort()) : k }
async function save() {
  if (!f.reason.trim()) return ElMessage.warning(t('exam.needReason'))
  const body = { reason: f.reason.trim(), revision: props.paper.revision }
  if (f.mode === 'void') body.void = true
  if (f.mode === 'answer') body.answer = props.item.type === 'blank' ? f.blanks.map((b) => b.split('\n').map((x) => x.trim()).filter(Boolean)) : f.value
  busy.value = true
  try {
    emit('saved', (await api.put(`/exams/papers/${props.paper.id}/items/${props.item.id}/key`, body)).data)
    ElMessage.success(t('common.saved'))
    visible.value = false
  } catch { /* 已提示 */ } finally { busy.value = false }
}
</script>

<template>
  <el-dialog v-model="visible" data-enter="cancel" :title="`${t('exam.fixKey')} · ${item?.code || ''}`" width="min(600px,96vw)" append-to-body :close-on-click-modal="false">
    <div v-if="item" class="xk">
      <p>{{ tri(item.stem) }}</p>
      <el-radio-group v-model="f.mode"><el-radio value="answer">{{ t('exam.keyAnswer') }}</el-radio><el-radio value="void">{{ t('exam.keyVoid') }}</el-radio><el-radio v-if="item.override" value="restore">{{ t('exam.keyRestore') }}</el-radio></el-radio-group>
      <div :class="['xk-keys', { off: f.mode !== 'answer' }]" :inert="f.mode !== 'answer'">
        <template v-if="item.options.length"><button v-for="o in item.options" :key="o.key" type="button" :class="{ on: on(o.key) }" :aria-pressed="on(o.key)" @click="pick(o.key)"><b>{{ o.key }}</b><span>{{ tri(o) }}</span></button></template>
        <template v-else-if="item.type === 'tf'"><button v-for="v in [true, false]" :key="String(v)" type="button" :class="{ on: f.value === v }" :aria-pressed="f.value === v" @click="pick(v)"><span>{{ t(v ? 'exam.yes' : 'exam.no') }}</span></button></template>
        <label v-for="(_, i) in f.blanks" v-else :key="i">{{ t('exam.accepted', { n: i + 1 }) }}<el-input v-model="f.blanks[i]" type="textarea" :rows="3" /><small>{{ t('exam.acceptedHint') }}</small></label>
      </div>
      <el-input v-model="f.reason" maxlength="300" :placeholder="t('exam.keyReason')" />
      <el-alert type="warning" :closable="false" :title="t('exam.keyNote')" />
    </div>
    <template #footer><el-button @click="visible = false">{{ t('common.cancel') }}</el-button><el-button type="primary" :loading="busy" @click="save">{{ t('exam.regrade') }}</el-button></template>
  </el-dialog>
</template>

<style scoped>
.xk { display: grid; gap: 14px; line-height: 1.5; }
.xk p { margin: 0; overflow-wrap: anywhere; }
.xk :deep(.el-radio) { height: auto; min-height: 30px; white-space: normal; }
.xk-keys { display: grid; gap: 6px; }
.xk-keys.off { opacity: 0.45; }
.xk-keys button { display: flex; gap: 10px; padding: 8px 12px; border: 1px solid var(--el-border-color); border-radius: 6px; background: none; color: inherit; font: inherit; text-align: left; cursor: pointer; overflow-wrap: anywhere; }
.xk-keys button.on { border-color: var(--el-color-success); background: var(--el-color-success-light-9); }
.xk-keys label { display: grid; gap: 4px; }
.xk-keys small { color: var(--el-text-color-secondary); }
</style>
