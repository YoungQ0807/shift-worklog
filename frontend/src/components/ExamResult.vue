<script setup>
// 一份成绩：得分、分类、评语、逐题对错。考生和管理人员共用；能看到什么由服务器决定
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElImage, ElProgress, ElRadioButton, ElRadioGroup, ElTag } from 'element-plus'
import { SCORE_TAG, scoreKey, triText } from '../examTime'

const props = defineProps({ result: { type: Object, required: true }, comment: { type: Object, default: null }, notice: { type: String, default: '' } })
const { t, locale } = useI18n()
const STATE = { correct: 'success', wrong: 'danger', blank: 'danger', pending: 'warning', void: 'info' }
const only = ref('wrong')
const tri = (v) => triText(v, locale.value)
const pct = (c) => (c.total ? Math.floor((c.correct * 100) / c.total) : 0)
const score = computed(() => props.result.score)
const cats = computed(() => (props.result.by_category || []).filter((c) => c.total))
const items = computed(() => props.result.items || [])
const shown = computed(() => (only.value === 'all' ? items.value : items.value.filter((i) => !['correct', 'void'].includes(i.state))))
// 没有人写的或 AI 写的评语时，按分类得分由程序写
const auto = computed(() => {
  const list = (f) => cats.value.filter((c) => !c.pending && f(pct(c))).map((c) => tri(c.category) || t('exam.noCategory')).join(locale.value === 'zh' ? '、' : ', ')
  const good = list((p) => p >= 80), weak = list((p) => p < 60)
  return [good && t('exam.cmtGood', { l: good }), weak && t('exam.cmtWeak', { l: weak }), !good && !weak && t('exam.cmtMid')].filter(Boolean).join('\n\n')
})
const words = computed(() => tri(props.comment) || auto.value)
const chosen = (i, k) => (Array.isArray(i.value) ? i.value.includes(k) : i.value === k)
const right = (i, k) => (Array.isArray(i.answer) ? i.answer.includes(k) : i.answer === k)
const yes = (v) => (v === true ? t('exam.yes') : v === false ? t('exam.no') : '—')
const typed = (v) => (v?.length ? v.map((x) => x || '—').join(' | ') : '—')
const accepted = (v) => v.map((g) => g.join(' / ')).join(' | ')
</script>

<template>
  <div class="exam-result">
    <div v-if="score" class="xr-score">
      <b class="xr-pct">{{ score.percent }}%</b>
      <div><el-tag :type="SCORE_TAG[scoreKey(score)]">{{ t('exam.scoreState.' + scoreKey(score)) }}</el-tag>
        <div class="xr-muted">{{ t('exam.scoreOf', { c: score.correct, n: score.total }) }}<template v-if="score.pending"> · {{ t('exam.pendingN', { n: score.pending }) }}</template></div></div>
    </div>
    <p v-if="notice" class="xr-muted">{{ notice }}</p>
    <section v-if="cats.length"><h3>{{ t('exam.byCategory') }}</h3>
      <div v-for="(c, i) in cats" :key="i" class="xr-cat"><span>{{ tri(c.category) || t('exam.noCategory') }}</span><el-progress :percentage="pct(c)" :show-text="false" :stroke-width="8" /><span class="xr-num">{{ c.correct }} / {{ c.total }}</span></div>
    </section>
    <section><h3>{{ t('exam.comment') }}</h3><slot name="comment"><p class="xr-words">{{ words }}</p></slot></section>
    <section v-if="items.length">
      <div class="xr-head"><h3>{{ t('exam.answersTitle') }}</h3><el-radio-group v-model="only" size="small"><el-radio-button value="wrong">{{ t('exam.onlyWrong') }}</el-radio-button><el-radio-button value="all">{{ t('exam.allItems') }}</el-radio-button></el-radio-group></div>
      <p v-if="!shown.length" class="xr-muted">{{ t('exam.noWrong') }}</p>
      <article v-for="i in shown" :key="i.id" class="xr-item">
        <div class="xr-head"><span class="xr-stem"><b>{{ i.no }}.</b> {{ tri(i.stem) }}</span><el-tag size="small" :type="STATE[i.state]">{{ t('exam.itemState.' + i.state) }}</el-tag></div>
        <el-image v-press v-if="i.image_url" :src="i.image_url" :preview-src-list="[i.image_url]" fit="contain" class="xr-img" preview-teleported lazy />
        <ul v-if="i.options.length" class="xr-opts"><li v-for="o in i.options" :key="o.key" :class="{ mine: chosen(i, o.key), ok: right(i, o.key) }"><b>{{ o.key }}</b><span>{{ tri(o) }}</span><small v-if="chosen(i, o.key)">{{ t('exam.chosen') }}</small><small v-if="right(i, o.key)">✓ {{ t('exam.rightAnswer') }}</small></li></ul>
        <template v-else><div>{{ t('exam.chosen') }}: {{ i.type === 'tf' ? yes(i.value) : typed(i.value) }}</div><div v-if="i.answer != null" class="xr-ok">{{ t('exam.rightAnswer') }}: {{ i.type === 'tf' ? yes(i.answer) : accepted(i.answer) }}</div></template>
        <p v-if="tri(i.explanation)" class="xr-exp">{{ tri(i.explanation) }}</p>
      </article>
    </section>
  </div>
</template>

<style scoped>
.exam-result { display: grid; gap: 18px; text-align: left; }
.exam-result h3 { font-size: 15px; margin: 0 0 8px; }
.exam-result p { margin: 0; }
.xr-score { display: flex; align-items: center; gap: 16px; }
.xr-pct { font-size: 38px; line-height: 1; font-variant-numeric: tabular-nums; }
.xr-muted { color: var(--el-text-color-regular); font-size: 14px; line-height: 1.6; }
.xr-cat { display: grid; grid-template-columns: minmax(0, 1fr) 30% 60px; align-items: center; gap: 12px; padding: 4px 0; font-size: 14px; overflow-wrap: anywhere; }
.xr-num { text-align: right; font-variant-numeric: tabular-nums; }
.xr-words { white-space: pre-line; line-height: 1.65; overflow-wrap: anywhere; }
.xr-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 8px; }
.xr-item { border-top: 1px solid var(--el-border-color); padding: 12px 0; display: grid; gap: 8px; line-height: 1.5; }
.xr-item .xr-head { flex-wrap: nowrap; }
.xr-stem { min-width: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
.xr-img { height: 200px; background: var(--image-bg); border-radius: 6px; }
.xr-opts { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; }
.xr-opts li { display: flex; align-items: baseline; gap: 8px; padding: 5px 10px; border: 1px solid transparent; border-radius: 6px; }
.xr-opts span { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.xr-opts small { white-space: nowrap; }
.xr-opts .mine { background: var(--el-color-danger-light-9); }
.xr-opts .ok { background: var(--el-color-success-light-9); border-color: var(--el-color-success-light-5); }
.xr-ok, .xr-opts .ok small { color: var(--el-color-success-dark-2); }
.xr-exp { color: var(--el-text-color-regular); font-size: 14px; white-space: pre-wrap; }
</style>
