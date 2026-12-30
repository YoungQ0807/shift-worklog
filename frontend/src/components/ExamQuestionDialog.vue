<script setup>
// 一道题：查看 / 修改 / 核对。核对完自动跳到本页下一题，方便连续核对几百道题。
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElAlert, ElButton, ElCheckbox, ElCheckboxGroup, ElDialog, ElForm, ElFormItem, ElImage, ElInput, ElMessage, ElOption, ElRadioButton, ElRadioGroup, ElSelect, ElTag } from 'element-plus'
import api from '../api'
import { fmtFull } from '../format'
import { confirmBox } from '../confirm'

const visible = defineModel({ type: Boolean })
const props = defineProps({ question: { type: Object, default: null }, ids: { type: Array, default: () => [] }, categories: { type: Array, default: () => [] } })
const emit = defineEmits(['changed'])
const { t, locale } = useI18n()
const LANGS = ['en', 'sr', 'zh']
const KEYS = 'ABCDEFGH'
const q = ref(null), editing = ref(false), busy = ref(false), lang = ref('en'), langs = ref([]), form = reactive({}), imageInput = ref(), body = ref(), snapshot = ref('')
const isNew = computed(() => !q.value?.id)
const index = computed(() => props.ids.indexOf(q.value?.id))
const text = (tri) => tri?.[lang.value] || ''
const complete = (l) => !!q.value?.stem?.[l] && q.value.options.every((o) => o[l])
const right = (k) => (Array.isArray(q.value.answer) ? q.value.answer.includes(k) : q.value.answer === k)
const dirty = () => editing.value && JSON.stringify(form) !== snapshot.value
// 核对的语言：默认英语 + 界面语言，不替人勾没看过的；勾选后沿用到下一题
let wanted = ['en', locale.value]
const STATUS = { draft: 'warning', approved: 'success', disabled: 'info' }

function show(item) {
  if (body.value && item.id !== q.value?.id) body.value.scrollTop = 0
  q.value = item
  editing.value = false
  langs.value = wanted.filter(complete)
}
watch(visible, (v) => {
  if (!v) return
  lang.value = props.question?.id && !props.question.stem[locale.value] ? 'en' : props.question?.id ? locale.value : 'en'
  if (props.question?.id) show(props.question)
  else {
    q.value = { id: null, code: '', type: 'single', difficulty: 'medium', category: { en: '', sr: '', zh: '' }, stem: { en: '', sr: '', zh: '' },
      options: ['A', 'B', 'C', 'D'].map((key) => ({ key, en: '', sr: '', zh: '' })), answer: null, explanation: { en: '', sr: '', zh: '' }, note: '', warnings: [], status: 'draft', image_url: null }
    edit()
  }
})
function edit() {
  const { code, type, difficulty, category, stem, options, answer, explanation, note } = JSON.parse(JSON.stringify(q.value))
  const tri = (v) => ({ en: v?.en || '', sr: v?.sr || '', zh: v?.zh || '' })
  Object.assign(form, { code, type, difficulty: difficulty || 'none', category: tri(category), stem: tri(stem), options: options.map((o) => ({ key: o.key, ...tri(o) })), explanation: tri(explanation), note: note || '',
    single: type === 'single' ? answer : null, multi: type === 'multi' ? answer || [] : [], tf: type === 'tf' ? answer : null, blanks: type === 'blank' && answer ? answer.map((a) => a.join('\n')) : [''] })
  snapshot.value = JSON.stringify(form)
  editing.value = true
}
function changeType() {
  if (['single', 'multi'].includes(form.type) && !form.options.length) form.options = ['A', 'B', 'C', 'D'].map((key) => ({ key, en: '', sr: '', zh: '' }))
}
function pickCategory(v) {
  const c = props.categories.find((x) => x.en === v)
  form.category = c ? { en: c.en, sr: c.sr || '', zh: c.zh || '' } : { en: v || '', sr: '', zh: '' }
}
function addOption() { form.options.push({ key: KEYS[form.options.length], en: '', sr: '', zh: '' }) }
function dropOption() {
  const { key } = form.options.pop()
  if (form.single === key) form.single = null
  form.multi = form.multi.filter((k) => k !== key)
}
function toggle(key) {
  if (form.type === 'single') form.single = form.single === key ? null : key
  else form.multi = (form.multi.includes(key) ? form.multi.filter((k) => k !== key) : [...form.multi, key]).sort()
}
const marked = (key) => (form.type === 'single' ? form.single === key : form.multi.includes(key))
function answerOf() {
  if (form.type === 'single') return form.single
  if (form.type === 'multi') return form.multi.length ? form.multi : null
  if (form.type === 'tf') return form.tf
  const groups = form.blanks.map((b) => b.split('\n').map((x) => x.trim()).filter(Boolean))
  return groups.some((g) => g.length) ? groups : null
}
async function discard() {
  if (!dirty()) return true
  try { await confirmBox(t('exam.dirty'), t('common.confirm'), { type: 'warning', lockScroll: false }); return true } catch { return false }
}
async function cancelEdit() {
  if (!(await discard())) return
  if (isNew.value) { editing.value = false; visible.value = false } else editing.value = false
}
async function beforeClose(done) { if (await discard()) { editing.value = false; done() } }
async function run(fn) {
  if (busy.value) return false
  busy.value = true
  try { show((await fn()).data); emit('changed', q.value); return true } catch { return false } finally { busy.value = false }
}
async function save() {
  if (!form.code.trim() || !form.stem.en.trim()) return ElMessage.warning(t('exam.required'))
  const choice = ['single', 'multi'].includes(form.type)
  const data = { code: form.code.trim(), type: form.type, difficulty: form.difficulty === 'none' ? null : form.difficulty, category: form.category, stem: form.stem, options: choice ? form.options : [], answer: answerOf(), explanation: form.explanation, note: form.note }
  if (await run(() => (isNew.value ? api.post('/exams/questions', data) : api.put(`/exams/questions/${q.value.id}`, { ...data, version: q.value.version })))) ElMessage.success(t('common.saved'))
}
async function approve() {
  let confirmAll = false
  if (q.value.warnings.includes('all_correct')) {
    try { await confirmBox(t('exam.allCorrectConfirm'), t('common.confirm'), { type: 'warning', lockScroll: false }); confirmAll = true } catch { return }
  }
  const at = index.value
  if (!(await run(() => api.post(`/exams/questions/${q.value.id}/approve`, { version: q.value.version, langs: langs.value, confirm_all_correct: confirmAll })))) return
  if (at >= 0 && at < props.ids.length - 1) await move(at + 1)
  else ElMessage.success(t('exam.last'))
}
const setState = (what) => run(() => api.post(`/exams/questions/${q.value.id}/${what}`, { version: q.value.version }))
async function move(i) {
  if (busy.value || !(await discard())) return
  const id = props.ids[i]
  if (!id) return
  busy.value = true
  try { show((await api.get(`/exams/questions/${id}`)).data) } finally { busy.value = false }
}
async function upload(e) {
  const f = e.target.files[0]
  e.target.value = ''
  if (!f) return
  const fd = new FormData()
  fd.append('file', f)
  fd.append('version', q.value.version)
  await run(() => api.post(`/exams/questions/${q.value.id}/image`, fd, { timeout: 60000 }))
}
async function dropImage() {
  try { await confirmBox(t('exam.removeImageConfirm'), t('common.confirm'), { type: 'warning', lockScroll: false }) } catch { return }
  await run(() => api.delete(`/exams/questions/${q.value.id}/image`, { params: { version: q.value.version } }))
}
</script>

<template>
  <el-dialog v-model="visible" :data-enter="editing ? 'ctrl' : null" :title="isNew ? t('exam.add') : q?.code" width="min(820px,96vw)" top="4vh" append-to-body :close-on-click-modal="false" :before-close="beforeClose">
    <div v-if="q" ref="body" class="xq-body">
      <div class="xq-bar">
        <el-radio-group v-model="lang" size="small"><el-radio-button v-for="l in LANGS" :key="l" :value="l">{{ t('exam.langs.' + l) }}</el-radio-button></el-radio-group>
        <span class="xq-grow" />
        <template v-if="!isNew"><el-tag size="small" :type="STATUS[q.status]">{{ t('exam.status.' + q.status) }}</el-tag><span class="xq-pos">{{ index >= 0 ? `${index + 1} / ${ids.length}` : '' }}</span></template>
      </div>

      <template v-if="!editing">
        <p class="xq-meta">{{ [q.category[lang] || q.category.en, t('exam.type.' + q.type), t('exam.difficulty.' + (q.difficulty || 'none'))].filter(Boolean).join(' · ') }}</p>
        <el-alert v-if="q.warnings.length" type="warning" :closable="false" class="xq-gap"><div v-for="w in q.warnings" :key="w">{{ t('exam.warn.' + w) }}<template v-if="w === 'note'">: {{ q.note }}</template></div></el-alert>
        <el-image v-press v-if="q.image_url" :src="q.image_url" :preview-src-list="[q.image_url]" fit="contain" class="xq-img" preview-teleported />
        <p class="xq-stem">{{ text(q.stem) || t('exam.missingLang') }}</p>
        <ul v-if="q.options.length" class="xq-opts"><li v-for="o in q.options" :key="o.key" :class="{ right: right(o.key) }"><b>{{ o.key }}</b><span>{{ text(o) || '—' }}</span><i>{{ right(o.key) ? '✓' : '' }}</i></li></ul>
        <ul v-else-if="q.type === 'tf'" class="xq-opts"><li :class="{ right: q.answer === true }"><span>{{ t('exam.yes') }}</span><i>{{ q.answer === true ? '✓' : '' }}</i></li><li :class="{ right: q.answer === false }"><span>{{ t('exam.no') }}</span><i>{{ q.answer === false ? '✓' : '' }}</i></li></ul>
        <ul v-else-if="q.answer" class="xq-opts"><li v-for="(a, i) in q.answer" :key="i" class="right"><b>{{ t('exam.accepted', { n: i + 1 }) }}</b><span>{{ a.join(' / ') }}</span></li></ul>
        <p v-if="q.answer === null" class="xq-none">{{ t('exam.noAnswer') }}</p>
        <p v-if="text(q.explanation)" class="xq-exp"><b>{{ t('exam.explanation') }}</b> {{ text(q.explanation) }}</p>
        <p v-if="q.status === 'approved' && q.reviewed_at" class="xq-meta">{{ t('exam.reviewed', { n: q.reviewed_by ? $pn(q.reviewed_by) : '—', at: fmtFull(q.reviewed_at) }) }} · {{ t('exam.langsOk', { l: q.approved_langs.map((l) => t('exam.langs.' + l)).join(', ') }) }}</p>
      </template>

      <el-form v-else label-position="top" class="xq-form" @submit.prevent>
        <p class="xq-meta">{{ t('exam.editHint') }}</p>
        <div class="xq-cols">
          <el-form-item :label="t('exam.code')"><el-input v-model="form.code" maxlength="50" :disabled="!isNew" /></el-form-item>
          <el-form-item :label="t('exam.typeLabel')"><el-select v-model="form.type" @change="changeType"><el-option v-for="k in ['single', 'multi', 'tf', 'blank']" :key="k" :value="k" :label="t('exam.type.' + k)" /></el-select></el-form-item>
          <el-form-item :label="t('exam.diffLabel')"><el-select v-model="form.difficulty"><el-option v-for="k in ['none', 'easy', 'medium', 'hard']" :key="k" :value="k" :label="t('exam.difficulty.' + k)" /></el-select></el-form-item>
          <el-form-item :label="t('exam.category')"><el-select :model-value="form.category.en" filterable allow-create default-first-option clearable @update:model-value="pickCategory"><el-option v-for="c in categories" :key="c.en" :value="c.en" :label="c[locale] || c.en" /></el-select></el-form-item>
        </div>
        <el-form-item :label="`${t('exam.question')} (${t('exam.langs.' + lang)})`"><el-input v-model="form.stem[lang]" type="textarea" :autosize="{ minRows: 2 }" maxlength="4000" /></el-form-item>
        <el-form-item v-if="['single', 'multi'].includes(form.type)" :label="`${t('exam.options')} (${t('exam.langs.' + lang)}) · ${t('exam.pickAnswer')}`">
          <div v-for="o in form.options" :key="o.key" class="xq-edit"><button type="button" :class="{ on: marked(o.key) }" :aria-pressed="marked(o.key)" @click="toggle(o.key)">{{ o.key }}</button><el-input v-model="o[lang]" maxlength="1000" /></div>
          <div class="xq-row"><el-button size="small" :disabled="form.options.length >= 8" @click="addOption">{{ t('exam.addOption') }}</el-button><el-button size="small" :disabled="form.options.length <= 2" @click="dropOption">{{ t('exam.removeOption') }}</el-button></div>
        </el-form-item>
        <el-form-item v-else-if="form.type === 'tf'" :label="t('exam.answer')"><el-radio-group v-model="form.tf"><el-radio-button :value="true">{{ t('exam.yes') }}</el-radio-button><el-radio-button :value="false">{{ t('exam.no') }}</el-radio-button></el-radio-group></el-form-item>
        <el-form-item v-else :label="`${t('exam.answer')} · ${t('exam.acceptedHint')}`">
          <div v-for="(b, i) in form.blanks" :key="i" class="xq-blank"><span>{{ t('exam.accepted', { n: i + 1 }) }}</span><el-input v-model="form.blanks[i]" type="textarea" :autosize="{ minRows: 2 }" /></div>
          <div class="xq-row"><el-button size="small" :disabled="form.blanks.length >= 10" @click="form.blanks.push('')">{{ t('exam.addBlank') }}</el-button><el-button size="small" :disabled="form.blanks.length <= 1" @click="form.blanks.pop()">{{ t('exam.removeBlank') }}</el-button></div>
        </el-form-item>
        <el-form-item :label="`${t('exam.explanation')} (${t('exam.langs.' + lang)})`"><el-input v-model="form.explanation[lang]" type="textarea" :autosize="{ minRows: 2 }" maxlength="4000" /></el-form-item>
        <el-form-item :label="t('exam.note')"><el-input v-model="form.note" type="textarea" :autosize="{ minRows: 1 }" maxlength="2000" /></el-form-item>
      </el-form>
      <div v-if="!isNew && !editing" class="xq-row xq-imgbtns">
        <el-button size="small" :disabled="busy" @click="imageInput.click()">{{ t(q.image_url ? 'exam.replaceImage' : 'exam.chooseImage') }}</el-button>
        <el-button v-if="q.image_url" size="small" :disabled="busy" @click="dropImage">{{ t('exam.removeImage') }}</el-button>
        <input ref="imageInput" type="file" accept="image/*" hidden @change="upload" />
      </div>
    </div>
    <template #footer>
      <div v-if="editing" class="xq-foot"><span class="xq-grow" /><el-button :disabled="busy" @click="cancelEdit">{{ t('common.cancel') }}</el-button><el-button type="primary" :loading="busy" @click="save">{{ t('common.save') }}</el-button></div>
      <div v-else-if="q" class="xq-foot">
        <el-button :disabled="busy || index <= 0" @click="move(index - 1)">{{ t('exam.prev') }}</el-button>
        <el-button :disabled="busy || index < 0 || index >= ids.length - 1" @click="move(index + 1)">{{ t('exam.next') }}</el-button>
        <span class="xq-grow" />
        <el-button v-if="q.status !== 'disabled'" :disabled="busy" @click="setState('disable')">{{ t('exam.disable') }}</el-button>
        <el-button v-else :disabled="busy" @click="setState('enable')">{{ t('exam.enable') }}</el-button>
        <el-button :disabled="busy" @click="edit">{{ t('exam.edit') }}</el-button>
        <div v-if="q.status === 'draft'" class="xq-approve">
          <el-checkbox-group v-model="langs" size="small" @change="(v) => { wanted = [...v] }" :aria-label="t('exam.approveLangs')"><span class="xq-pos">{{ t('exam.approveLangs') }}</span><el-checkbox v-for="l in LANGS" :key="l" :value="l" :disabled="!complete(l)">{{ t('exam.langs.' + l) }}</el-checkbox></el-checkbox-group>
          <el-button type="primary" :loading="busy" :disabled="!langs.length || q.answer === null" @click="approve">{{ t('exam.approve') }}</el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
/* 高度固定、里面滚动：换题、出图时下面的按钮不能跳 */
.xq-body { height: min(620px, calc(100vh - 260px)); height: min(620px, calc(100dvh - 260px)); padding-top: 1px; overflow-y: auto; scrollbar-gutter: stable; }
.xq-foot { min-height: 72px; align-content: flex-end; }
.xq-bar, .xq-foot, .xq-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.xq-foot .el-button, .xq-row .el-button { margin-left: 0; }
.xq-grow { flex: 1; }
.xq-pos { color: var(--el-text-color-secondary); font-size: 13px; }
.xq-meta { color: var(--el-text-color-secondary); font-size: 13px; margin: 10px 0; }
.xq-gap { margin-bottom: 10px; }
.xq-img { display: block; height: min(340px, 42vh); border: 1px solid var(--el-border-color-lighter); border-radius: 6px; background: var(--image-bg); }
.xq-stem { font-size: 16px; line-height: 1.6; white-space: pre-wrap; overflow-wrap: anywhere; margin: 12px 0; }
.xq-opts { list-style: none; padding: 0; margin: 0 0 12px; display: grid; gap: 6px; }
.xq-opts li { display: flex; gap: 10px; padding: 8px 12px; border: 1px solid var(--el-border-color); border-radius: 6px; line-height: 1.5; text-align: left; }
.xq-opts li span { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.xq-opts li b { white-space: nowrap; }
.xq-opts li i { font-style: normal; width: 1em; }
.xq-opts li.right { border-color: var(--el-color-success); background: var(--el-color-success-light-9); }
.xq-none { color: var(--el-color-danger-dark-2); }
.xq-exp { line-height: 1.6; }
.xq-imgbtns { margin-top: 12px; }
.xq-cols { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 12px; }
.xq-edit { display: flex; gap: 8px; width: 100%; margin-bottom: 6px; }
.xq-edit button { flex: 0 0 36px; height: 32px; border: 1px solid var(--el-border-color); border-radius: 4px; background: none; color: inherit; font: inherit; font-weight: 600; cursor: pointer; }
.xq-edit button.on { background: var(--el-color-success); border-color: var(--el-color-success); color: #fff; }
.xq-blank { width: 100%; margin-bottom: 6px; }
.xq-approve { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 8px 12px; flex: 1 1 100%; }
.xq-approve .el-checkbox-group { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; }
.xq-approve .el-checkbox { margin-right: 0; }
@media (max-width: 600px) { .xq-body { height: calc(100vh - 350px); height: calc(100dvh - 350px); } .xq-foot { min-height: 148px; } .xq-cols { grid-template-columns: 1fr; } .xq-foot > .el-button { flex: 1 1 40%; } .xq-foot > .xq-grow { display: none; } .xq-approve > .el-button { flex: 1 1 100%; } }
</style>
