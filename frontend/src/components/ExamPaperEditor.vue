<script setup>
// 编辑考试草稿：名称和时间 → 题目（挑 / 随机抽）→ 考试的人 → 存草稿或发布
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElAlert, ElButton, ElDialog, ElForm, ElFormItem, ElInputNumber, ElMessage, ElOption, ElSelect, ElSwitch } from 'element-plus'
import dayjs from 'dayjs'
import api, { SLOW } from '../api'
import { byType, triText } from '../examTime'
import DateTimeField from './DateTimeField.vue'
import ExamPeople from './ExamPeople.vue'
import ExamPicker from './ExamPicker.vue'
import TriNames from './TriNames.vue'
import { confirmBox } from '../confirm'

const visible = defineModel({ type: Boolean })
const props = defineProps({ paper: { type: Object, default: null } })
const emit = defineEmits(['saved'])
const { t, locale } = useI18n()
const LANGS = ['en', 'sr', 'zh']
const form = reactive({ title: {}, opens_at: null, closes_at: null, duration_min: 60, pass_percent: 60, show_answers: true, shuffle_questions: false, shuffle_options: true, items: [], team_ids: [], worker_ids: [] })
const rule = reactive({ category: '', type: '', difficulty: '', count: 10 })
const id = ref(null), revision = ref(null), groups = ref([]), categories = ref([]), picker = ref(false), busy = ref(''), snap = ref('')
const tri = (v) => triText(v, locale.value)
const langs = computed(() => LANGS.filter((l) => form.items.length && form.items.every((i) => i.langs.includes(l))))
const people = computed(() => groups.value.flatMap((g) => g.workers.filter((w) => !w.blocked && (form.team_ids.includes(g.id) || form.worker_ids.includes(w.id)))).length)
const badItem = computed(() => form.items.some((i) => i.usable === false))
const saving = computed(() => ['save', 'publish'].includes(busy.value)) // 保存要等翻译几秒，这时改的会被返回的数据盖掉
const ids = computed(() => form.items.map((i) => i.question_id))

function fill(p) {
  id.value = p?.id || null
  revision.value = p?.revision ?? null
  Object.assign(form, { title: { zh: p?.title.zh || '', sr: p?.title.sr || '', en: p?.title.en || '' }, opens_at: p?.opens_at ? new Date(p.opens_at) : null, closes_at: p?.closes_at ? new Date(p.closes_at) : null,
    duration_min: p?.duration_min || 60, pass_percent: p?.pass_percent ?? 60, show_answers: p?.show_answers ?? true, shuffle_questions: p?.shuffle_questions ?? false, shuffle_options: p?.shuffle_options ?? true, items: byType(p?.items || []), team_ids: [...(p?.team_ids || [])], worker_ids: [...(p?.worker_ids || [])] })
  snap.value = JSON.stringify(form)
}
watch(visible, async (v) => {
  if (!v) return
  fill(props.paper)
  const [a, b] = await Promise.all([api.get('/exams/papers/people'), api.get('/exams/papers/questions', { params: { size: 1 } })])
  groups.value = a.data.teams
  categories.value = b.data.categories
})
const add = (items) => { form.items = byType([...form.items, ...items.filter((i) => !ids.value.includes(i.question_id))]) }
async function random() {
  busy.value = 'random'
  try {
    const d = (await api.post('/exams/papers/random', { rules: [{ ...rule }], exclude: ids.value })).data
    add(d.items)
    if (d.short.length) ElMessage.warning(t('exam.randomShort', { n: d.short.reduce((s, x) => s + x.missing, 0) }))
  } finally { busy.value = '' }
}
function up(i) { if (i) form.items.splice(i - 1, 2, form.items[i], form.items[i - 1]) }
const iso = (d) => (d ? dayjs(d).toISOString() : null)
async function store() {
  if (!Object.values(form.title).some((x) => x?.trim())) { ElMessage.warning(t('exam.needTitle')); return false }
  const body = { title: form.title, opens_at: iso(form.opens_at), closes_at: iso(form.closes_at), duration_min: form.duration_min || 60, pass_percent: form.pass_percent ?? 60, show_answers: form.show_answers, shuffle_questions: form.shuffle_questions, shuffle_options: form.shuffle_options, question_ids: ids.value, team_ids: form.team_ids, worker_ids: form.worker_ids }
  const wait = SLOW // 空着的标题语言在保存时翻译，要等几秒
  const d = (await (id.value ? api.put(`/exams/papers/${id.value}`, { ...body, revision: revision.value }, wait) : api.post('/exams/papers', body, wait))).data
  fill(d)
  emit('saved', d)
  return true
}
async function save() {
  busy.value = 'save'
  try { if (await store()) { ElMessage.success(t('common.saved')); visible.value = false } } catch { /* 已提示 */ } finally { busy.value = '' }
}
async function publish() {
  try { await confirmBox(t('exam.publishConfirm', { n: form.items.length, p: people.value }), t('exam.publish'), { type: 'warning', lockScroll: false }) } catch { return }
  busy.value = 'publish'
  try {
    if (!(await store())) return
    const d = (await api.post(`/exams/papers/${id.value}/publish`, { revision: revision.value })).data
    ElMessage.success(t('exam.published'))
    if (d.skipped?.length) ElMessage.warning(t('exam.skipped', { n: d.skipped.map((s) => s.name).join(', ') }))
    snap.value = JSON.stringify(form)
    visible.value = false
    emit('saved', d)
  } catch { /* 已提示 */ } finally { busy.value = '' }
}
async function beforeClose(done) {
  if (saving.value) return
  if (JSON.stringify(form) !== snap.value) try { await confirmBox(t('exam.dirty'), t('common.confirm'), { type: 'warning', lockScroll: false }) } catch { return }
  done()
}
</script>

<template>
  <el-dialog v-model="visible" data-enter="ctrl" :title="t(id ? 'exam.editPaper' : 'exam.newPaper')" width="min(860px,96vw)" top="4vh" append-to-body :close-on-click-modal="false" :before-close="beforeClose">
    <el-form :disabled="saving" :inert="saving" label-position="top" class="xe-body" @submit.prevent>
      <el-form-item :label="t('exam.titleLabel')"><tri-names v-model="form.title" prefix="" :maxlength="100" /></el-form-item>
      <div class="xe-cols">
        <el-form-item :label="t('exam.opensAt')"><date-time-field v-model="form.opens_at" :placeholder="t('exam.opensHint')" /></el-form-item>
        <el-form-item :label="t('exam.closesAt')" required><date-time-field v-model="form.closes_at" min="now" :show-now="false" /></el-form-item>
        <el-form-item :label="t('exam.duration')"><el-input-number v-model="form.duration_min" :min="1" :max="600" :step="5" :precision="0" /></el-form-item>
        <el-form-item :label="t('exam.pass')"><el-input-number v-model="form.pass_percent" :min="0" :max="100" :step="5" :precision="0" /></el-form-item>
      </div>
      <label class="xe-show"><el-switch v-model="form.show_answers" /><span>{{ t('exam.showAnswers') }}<small>{{ t('exam.showAnswersHint') }}</small></span></label>

      <h3>{{ t('exam.stepQuestions') }} · {{ t('exam.pickedN', { n: form.items.length }) }}</h3>
      <div class="xe-random">
        <b>{{ t('exam.randomQ') }}</b>
        <el-select v-model="rule.category" clearable filterable :placeholder="t('exam.allCategory')" class="xe-w"><el-option v-for="c in categories" :key="c.en" :value="c.en" :label="tri(c)" /></el-select>
        <el-select v-model="rule.type" clearable :placeholder="t('exam.allType')" class="xe-s"><el-option v-for="k in ['single', 'multi', 'tf', 'blank']" :key="k" :value="k" :label="t('exam.type.' + k)" /></el-select>
        <el-select v-model="rule.difficulty" clearable :placeholder="t('exam.allDifficulty')" class="xe-s"><el-option v-for="k in ['easy', 'medium', 'hard']" :key="k" :value="k" :label="t('exam.difficulty.' + k)" /></el-select>
        <el-input-number v-model="rule.count" :min="1" :max="200" :precision="0" :aria-label="t('exam.countN')" class="xe-n" />
        <el-button :loading="busy === 'random'" @click="random">{{ t('exam.randomGo') }}</el-button>
      </div>
      <div class="xe-row"><el-button @click="picker = true">{{ t('exam.pickQ') }}</el-button><el-button :disabled="!form.items.length" @click="form.items = []">{{ t('exam.clearQ') }}</el-button></div>
      <p class="xe-order">{{ t('exam.orderHint') }}</p>
      <ol class="xe-items">
        <li v-for="(it, i) in form.items" :key="it.question_id">
          <span class="xe-text"><b>{{ i + 1 }}. {{ it.code }}</b> {{ tri(it.stem) }}<small>{{ [t('exam.type.' + it.type), tri(it.category)].join(' · ') }}</small><small v-if="it.options?.length">{{ it.options.map((o) => `${o.key}. ${tri(o)}`).join('　') }}</small><small v-if="it.usable === false" class="xe-bad">{{ t('exam.notUsable') }}</small></span>
          <el-button link :disabled="!i || form.items[i - 1].type !== it.type" @click="up(i)">{{ t('exam.up') }}</el-button><el-button link type="danger" @click="form.items.splice(i, 1)">{{ t('exam.remove') }}</el-button>
        </li>
      </ol>
      <div class="xe-shuffle">
        <label class="xe-show"><el-switch v-model="form.shuffle_questions" /><span>{{ t('exam.shuffleQuestions') }}<small>{{ t('exam.shuffleQuestionsHint') }}</small></span></label>
        <label class="xe-show"><el-switch v-model="form.shuffle_options" /><span>{{ t('exam.shuffleOptions') }}<small>{{ t('exam.shuffleOptionsHint') }}</small></span></label>
      </div>
      <el-alert v-if="form.items.length" :type="langs.length ? 'info' : 'error'" :closable="false" :title="langs.length ? t('exam.langsAll', { l: langs.map((l) => t('exam.langs.' + l)).join(', ') }) : t('exam.langsNone')" />

      <h3>{{ t('exam.stepPeople') }} · {{ t('exam.peopleN', { n: people }) }}</h3>
      <exam-people v-model:teams="form.team_ids" v-model:workers="form.worker_ids" :groups="groups" />
    </el-form>
    <template #footer>
      <el-button class="kb-main" :disabled="!!busy" :loading="busy === 'save'" @click="save">{{ t('exam.saveDraft') }}</el-button>
      <el-button type="primary" :loading="busy === 'publish'" :disabled="!!busy || !form.items.length || !langs.length || !people || !form.closes_at || badItem" @click="publish">{{ t('exam.publish') }}</el-button>
    </template>
    <exam-picker v-model="picker" :exclude="ids" @add="add" />
  </el-dialog>
</template>

<style scoped>
.xe-body { height: min(680px, calc(100dvh - 200px)); overflow-y: auto; scrollbar-gutter: stable; padding-right: 6px; }
.xe-body h3 { font-size: 16px; margin: 20px 0 10px; }
.xe-cols { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 16px; }
.xe-show { display: flex; align-items: flex-start; gap: 10px; cursor: pointer; line-height: 1.5; } .xe-show .el-switch { flex: none; height: 24px; }
.xe-show small { display: block; color: var(--el-text-color-regular); } .xe-shuffle { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 16px; margin-bottom: 12px; }
.xe-order { margin: 0 0 6px; color: var(--el-text-color-regular); font-size: 13px; }
.xe-random, .xe-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 10px; }
.xe-random .el-button, .xe-row .el-button { margin: 0; }
.xe-w { width: 210px; } .xe-s { width: 145px; } .xe-n { width: 120px; }
.xe-items { list-style: none; margin: 0 0 10px; padding: 0; height: 250px; overflow-y: auto; border: 1px solid var(--el-border-color); border-radius: 6px; }
.xe-items li { display: flex; align-items: center; gap: 8px; padding: 6px 12px; border-bottom: 1px solid var(--el-border-color-lighter); }
.xe-items .el-button { margin: 0; }
.xe-text { flex: 1; min-width: 0; overflow-wrap: anywhere; line-height: 1.45; }
.xe-text small { display: block; color: var(--el-text-color-secondary); }
.xe-text small.xe-bad { color: var(--el-color-danger); }
@media (max-width: 600px) { .xe-cols, .xe-shuffle { grid-template-columns: 1fr; } .xe-w, .xe-s { width: 100%; } }
</style>
