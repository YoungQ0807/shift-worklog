<script setup>
// 挑题目：只列已核对的题；不显示答案（发卷的人不一定能看答案）
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCheckbox, ElDialog, ElInput, ElOption, ElPagination, ElSelect } from 'element-plus'
import api from '../api'
import { triText } from '../examTime'

const visible = defineModel({ type: Boolean })
const props = defineProps({ exclude: { type: Array, default: () => [] } })
const emit = defineEmits(['add'])
const { t, locale } = useI18n()
const SIZE = 30
const rows = ref([]), total = ref(0), categories = ref([]), page = ref(1), loading = ref(false), chosen = ref(new Map())
const q = ref(''), category = ref(''), type = ref(''), difficulty = ref('')
const tri = (v) => triText(v, locale.value)
const n = computed(() => chosen.value.size)
let seq = 0, timer
async function load() {
  const me = ++seq
  loading.value = true
  try {
    const d = (await api.get('/exams/papers/questions', { params: { q: q.value.trim() || undefined, category: category.value || undefined, type: type.value || undefined, difficulty: difficulty.value || undefined, exclude: props.exclude.join(',') || undefined, page: page.value, size: SIZE } })).data
    if (me === seq) { rows.value = d.items; total.value = d.total; categories.value = d.categories }
  } finally { if (me === seq) loading.value = false }
}
const reload = () => { page.value = 1; load() }
const search = () => { clearTimeout(timer); timer = setTimeout(reload, 250) }
function toggle(r) { const m = new Map(chosen.value); if (!m.delete(r.question_id)) m.set(r.question_id, r); chosen.value = m }
function add() { emit('add', [...chosen.value.values()]); visible.value = false }
watch(visible, (v) => { if (v) { chosen.value = new Map(); reload() } })
</script>

<template>
  <el-dialog v-model="visible" data-enter="ctrl" :title="t('exam.pickQ')" width="min(820px,96vw)" top="4vh" append-to-body>
    <div class="toolbar">
      <el-input v-model="q" clearable :placeholder="t('exam.search')" class="xp-q" @input="search" />
      <el-select v-model="category" clearable filterable :placeholder="t('exam.allCategory')" class="xp-q" @change="reload"><el-option v-for="c in categories" :key="c.en" :value="c.en" :label="tri(c)" /></el-select>
      <el-select v-model="type" clearable :placeholder="t('exam.allType')" class="xp-s" @change="reload"><el-option v-for="k in ['single', 'multi', 'tf', 'blank']" :key="k" :value="k" :label="t('exam.type.' + k)" /></el-select>
      <el-select v-model="difficulty" clearable :placeholder="t('exam.allDifficulty')" class="xp-s" @change="reload"><el-option v-for="k in ['easy', 'medium', 'hard']" :key="k" :value="k" :label="t('exam.difficulty.' + k)" /></el-select>
    </div>
    <div v-rove v-loading="loading" class="xp-list">
      <p v-if="!rows.length && !loading">{{ t('exam.noChecked') }}</p>
      <label v-for="r in rows" :key="r.question_id" class="xp-row">
        <el-checkbox :model-value="chosen.has(r.question_id)" :aria-label="r.code" @change="toggle(r)" />
        <img v-if="r.image_url" :src="r.image_url" alt="" loading="lazy" />
        <span class="xp-text"><b>{{ r.code }}</b> {{ tri(r.stem) }}<small>{{ [t('exam.type.' + r.type), t('exam.difficulty.' + (r.difficulty || 'none')), tri(r.category)].join(' · ') }}</small></span>
      </label>
    </div>
    <template #footer>
      <div class="xp-foot"><el-pagination v-model:current-page="page" :page-size="SIZE" :total="total" layout="total,prev,pager,next" :pager-count="5" size="small" @current-change="load" />
        <el-button type="primary" :disabled="!n" @click="add">{{ t('exam.addPicked', { n }) }}</el-button></div>
    </template>
  </el-dialog>
</template>

<style scoped>
.xp-q { width: 200px; } .xp-s { width: 150px; }
.xp-list { height: min(480px, calc(100dvh - 330px)); min-height: 180px; overflow-y: auto; border: 1px solid var(--el-border-color); border-radius: 6px; }
.xp-list > p { padding: 16px; }
.xp-row { display: flex; align-items: center; gap: 10px; padding: 6px 12px; border-bottom: 1px solid var(--el-border-color-lighter); cursor: pointer; text-align: left; }
.xp-row img { width: 56px; height: 40px; object-fit: contain; background: var(--image-bg); }
.xp-text { min-width: 0; overflow-wrap: anywhere; line-height: 1.45; }
.xp-text small { display: block; color: var(--el-text-color-secondary); }
.xp-foot { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; }
</style>
