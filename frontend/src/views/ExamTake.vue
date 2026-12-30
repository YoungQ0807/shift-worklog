<script setup>
// 答题页（全屏，不带菜单）。手机题号在上面、左右滑换题；电脑题号在右边，单选 / 判断答完自动到下一题。
// 计时以服务器为准；每改一题就保存，断网时先记在本机，连上后补传。
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ElButton, ElDialog, ElImage, ElInput, ElRadioButton, ElRadioGroup, ElSwitch, ElTag } from 'element-plus'
import api from '../api'
import { translateError } from '../apiErrors'
import { useAuth } from '../stores/auth'
import { desktop } from '../keyboard'
import { clock, triText, SCORE_TAG, scoreKey } from '../examTime'

const { t, locale } = useI18n(), route = useRoute(), router = useRouter(), auth = useAuth()
const id = route.params.id
const STORE = `exam:${auth.user?.id}:${id}`
const paper = ref(null), at = ref(0), lang = ref('en'), left = ref(0), failed = ref(''), done = ref(null), confirming = ref(false), submitting = ref(false)
const values = reactive({}), pending = reactive({}) // pending：还没存到服务器的 {题: {seq, value}}
const seqs = {}
let offset = 0, tick, retry, idle, sending = null, stopped = false
const item = computed(() => paper.value?.items[at.value])
const text = (v) => triText(v, lang.value)
// none 没答 / part 填空没填完 / full 答了
function progress(it) {
  const v = values[it.id]
  if (!Array.isArray(v)) return v === null || v === undefined ? 'none' : 'full'
  const n = v.filter((x) => String(x || '').trim()).length
  return !n ? 'none' : it.type === 'blank' && n < v.length ? 'part' : 'full'
}
const filled = (it) => progress(it) === 'full'
const answered = computed(() => paper.value?.items.filter(filled).length || 0)
// 待定记号和「自动下一题」只记在本机
const MARKS = STORE + ':marks', AUTO = `exam-auto-next:${auth.user?.id}`
const read = (k) => { try { return JSON.parse(localStorage.getItem(k)) } catch { return null } }
const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)) } catch { /* 存不了就只在这次有效 */ } }
const marks = ref(new Set(read(MARKS) || []))
function mark() { const s = new Set(marks.value), k = item.value.id; s.has(k) ? s.delete(k) : s.add(k); marks.value = s; write(MARKS, [...s]) }
const autoNext = ref(read(AUTO) ?? window.matchMedia('(hover: hover) and (pointer: fine)').matches) // 默认电脑开、手机关
function setAuto(v) { autoNext.value = v; clearTimeout(jump); write(AUTO, v) }
const todo = computed(() => {
  const list = (f) => (paper.value?.items || []).map((it, i) => ({ it, i })).filter((x) => f(x.it)).map((x) => x.i)
  return [['todoNone', list((it) => progress(it) === 'none')], ['todoPart', list((it) => progress(it) === 'part')], ['todoMark', list((it) => marks.value.has(it.id))]].filter(([, l]) => l.length)
})
const finished = computed(() => answered.value === paper.value?.items.length)
const map = ref(null), dir = ref('')
let jump
function go(i) {
  clearTimeout(jump)
  if (i < 0 || i >= paper.value.items.length || i === at.value) return
  dir.value = i > at.value ? 'fwd' : 'back'
  at.value = i
}
// 题号条把当前题移到中间；只滚题号条自己，页面不动
function centre(smooth = true) {
  const box = map.value, el = box?.children[at.value]
  if (el) box.scrollTo({ left: el.offsetLeft - (box.clientWidth - el.offsetWidth) / 2, top: el.offsetTop - (box.clientHeight - el.offsetHeight) / 2, behavior: smooth ? 'smooth' : 'auto' })
}
watch(at, () => nextTick(centre))
// 左右滑换题：只认明显的横滑；屏幕边缘（系统返回手势）、输入框上不算
let touch = null
function down(e) {
  const p = e.touches[0]
  touch = e.touches.length > 1 || p.clientX < 24 || p.clientX > window.innerWidth - 24 || e.target.closest('input') ? null : { x: p.clientX, y: p.clientY, at: Date.now() }
}
/** 一开始就是横着的才归换题管：拦住浏览器的滚动，否则它会中断手势，或滑完后吞掉紧接着的一次点击 */
function move(e) {
  if (!touch) return
  const dx = Math.abs(e.touches[0].clientX - touch.x), dy = Math.abs(e.touches[0].clientY - touch.y)
  if (e.touches.length > 1 || (!touch.side && dy >= dx && dy > 0)) { touch = null; return }
  touch.side = true
  if (e.cancelable) e.preventDefault()
}
function up(e) {
  const p = e.changedTouches[0], s = touch
  touch = null
  if (!s || e.touches.length || Date.now() - s.at > 800) return
  const dx = p.clientX - s.x
  if (Math.abs(dx) < 60 || Math.abs(dx) < 2 * Math.abs(p.clientY - s.y)) return
  if (e.cancelable) e.preventDefault() // 滑动时手指落在选项上，不算点
  go(at.value + (dx < 0 ? 1 : -1))
}
/** 填空按回车：下一个空，最后一空到下一题。输入法选字的回车不算 */
function enter(e) {
  if (e.isComposing || e.keyCode === 229) return
  const all = [...e.target.closest('.xt-blanks').querySelectorAll('input')], next = all[all.indexOf(e.target) + 1]
  if (next) next.focus()
  else if (desktop && at.value === paper.value.items.length - 1) { // 最后一题的最后一空：停到「交卷」上，还要自己按
    e.preventDefault()
    document.querySelector('.xt-foot button:last-child')?.focus()
  } else { byKey = desktop; e.target.blur(); go(at.value + 1) }
}
/** 电脑键盘：↑↓ 在选项里移动（不改答案），空格 / 回车选中，←→ 上一题 / 下一题；换题后光标在第一个选项或第一个空 */
const main = ref(null)
const choices = () => [...(main.value?.querySelectorAll('.xt-opts button, .xt-blanks input') || [])]
let byKey = false
function keys(e) {
  if (!desktop || !paper.value || stopped || confirming.value || e.defaultPrevented || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return
  if (e.key === ' ' || e.key === 'Enter') { byKey = true; return }
  if (!/^Arrow/.test(e.key) || e.isComposing || document.querySelector('.el-image-viewer__wrapper')) return
  if (e.target.closest?.('input[type="radio"], .el-radio-group')) return // 换语言的单选组自己用方向键
  const typing = e.target.matches?.('input[type="text"], textarea')
  if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
    if (typing) return // 左右归输入框里的光标
    e.preventDefault()
    byKey = true
    go(at.value + (e.key === 'ArrowRight' ? 1 : -1))
    return
  }
  const list = choices(), i = list.indexOf(e.target)
  if (!list.length) return
  e.preventDefault()
  list[i < 0 ? 0 : Math.min(list.length - 1, Math.max(0, i + (e.key === 'ArrowDown' ? 1 : -1)))].focus()
}
const mouse = () => { byKey = false }
watch(at, () => { if (byKey) nextTick(() => choices()[0]?.focus({ preventScroll: true })) })
const unsaved = computed(() => Object.keys(pending).length)
const offline = ref(false)

const keep = () => { try { unsaved.value ? localStorage.setItem(STORE, JSON.stringify(pending)) : localStorage.removeItem(STORE) } catch { /* 存不了就只在内存里 */ } }
const drop = () => { for (const k of Object.keys(pending)) delete pending[k]; try { localStorage.removeItem(STORE); localStorage.removeItem(MARKS) } catch { /* 同上 */ } }
function stop() { stopped = true; clearInterval(tick); clearTimeout(retry); clearTimeout(jump) }
function fail(e) {
  stop()
  failed.value = translateError(String(e.response?.data?.detail || ''), locale.value, t) || t('common.requestFailed')
}
async function open() {
  failed.value = ''
  try {
    const p = (await api.post(`/exams/mine/${id}/start`, {}, { silent: true })).data
    offset = new Date(p.server_now) - Date.now()
    let saved = {}
    try { saved = JSON.parse(localStorage.getItem(STORE) || '{}') } catch { /* 坏了就不用 */ }
    for (const it of p.items) {
      seqs[it.id] = it.seq || 0
      const shape = (v) => (it.type === 'multi' ? v || [] : it.type === 'blank' ? v || Array(it.blanks).fill('') : v ?? null)
      values[it.id] = shape(it.value)
      const s = saved[it.id]
      if (s && s.seq > seqs[it.id]) { values[it.id] = shape(s.value); seqs[it.id] = s.seq; pending[it.id] = s }
    }
    paper.value = p
    lang.value = p.langs.includes(locale.value) ? locale.value : p.langs[0]
    at.value = Math.max(0, p.items.findIndex((it) => !filled(it)))
    nextTick(() => centre(false))
    stopped = false
    tick = setInterval(count, 500)
    count()
    flush()
  } catch (e) {
    if (e.response) fail(e)
    else failed.value = t('exam.noNet')
  }
}
function count() {
  left.value = (new Date(paper.value.deadline_at) - Date.now() - offset) / 1000
  if (left.value < 3 && unsaved.value && !stopped) flush() // 正在打字的也赶在截止前存上
  if (left.value <= 0 && !stopped) timeUp()
}
let typing
function change(it, value, slow = false) {
  if (stopped) return
  values[it.id] = value
  const empty = Array.isArray(value) && !value.some((x) => String(x || '').trim())
  pending[it.id] = { seq: ++seqs[it.id], value: empty ? null : JSON.parse(JSON.stringify(value)) }
  keep()
  clearTimeout(typing)
  if (slow) typing = setTimeout(flush, 700)
  else flush()
}
function toggle(it, key) {
  clearTimeout(jump)
  if (it.type === 'multi') { const v = values[it.id]; change(it, v.includes(key) ? v.filter((k) => k !== key) : [...v, key].sort()); return }
  const first = values[it.id] === null
  change(it, first || values[it.id] !== key ? key : null)
  // 只有第一次作答才跳，回头改答案不跳；停半秒让人看清选了什么
  if (autoNext.value && first && at.value < paper.value.items.length - 1) jump = setTimeout(() => go(at.value + 1), 500)
}
function askSubmit() { clearTimeout(jump); confirming.value = true }
/** 一题一题存；同时只跑一个。返回是否全部存好 */
function flush() {
  if (!sending) sending = run().finally(() => { sending = null })
  return sending
}
async function run() {
  clearTimeout(retry)
  while (!stopped && unsaved.value) {
    const key = Object.keys(pending)[0], one = pending[key]
    try {
      await api.put(`/exams/mine/${id}/answers/${key}`, { session: paper.value.session, ...one }, { silent: true, timeout: 8000 })
      offline.value = false
      if (pending[key]?.seq === one.seq) delete pending[key]
      keep()
    } catch (e) {
      const d = String(e.response?.data?.detail || '')
      if (e.response?.status === 409) { if (/time over|finished/.test(d)) finish(); else fail(e); return false }
      if (e.response && e.response.status < 500) { if (e.response.status !== 401) fail(e); return false }
      offline.value = true
      retry = setTimeout(flush, 3000)
      return false
    }
  }
  return !unsaved.value
}
async function finish() { // 服务器说已经结束：用列表里的结果
  stop()
  drop()
  confirming.value = false
  const r = await api.get('/exams/mine', { silent: true }).then((x) => x.data.find((y) => String(y.id) === String(id))).catch(() => null)
  done.value = { answered: r?.answered ?? answered.value, total: paper.value?.items.length || r?.item_count || 0, auto: r?.submit_kind === 'auto', score: r?.score }
}
async function timeUp() { stop(); await new Promise((r) => setTimeout(r, 1200)); finish() }
async function submit() {
  submitting.value = true
  try {
    clearTimeout(typing)
    if (!(await flush())) return // 没存完不能交：提示行会显示「还有没保存的」
    const r = (await api.post(`/exams/mine/${id}/submit`, { session: paper.value.session }, { silent: true })).data
    stop(); drop(); confirming.value = false
    done.value = { answered: r.answered, total: r.total, auto: false, score: null }
    api.get(`/exams/mine/${id}/result`, { silent: true }).then((x) => { done.value.score = x.data.score }).catch(() => { /* 回到列表也能看 */ })
  } catch (e) {
    if (e.response?.status === 409 && /time over|finished/.test(String(e.response.data?.detail))) finish()
    else if (e.response) { confirming.value = false; fail(e) } else offline.value = true
  } finally { submitting.value = false }
}
// 共用手机：交卷后没人管就回到带菜单的页面，那里 30 分钟没操作会自动退出
watch(done, (v) => { if (v) idle = setTimeout(back, 120_000) })
function back() { router.replace({ name: 'exams', query: { tab: 'mine' } }) }
const wake = () => { if (!document.hidden && paper.value && !stopped) { count(); flush() } }
const leave = (e) => { if (paper.value && !stopped && unsaved.value) e.preventDefault() }
onMounted(() => { window.addEventListener('keydown', keys); window.addEventListener('pointerdown', mouse, true); open(); document.addEventListener('visibilitychange', wake); window.addEventListener('online', wake); window.addEventListener('beforeunload', leave) })
onUnmounted(() => { window.removeEventListener('keydown', keys); window.removeEventListener('pointerdown', mouse, true); stop(); clearTimeout(idle); clearTimeout(typing); clearTimeout(jump); document.removeEventListener('visibilitychange', wake); window.removeEventListener('online', wake); window.removeEventListener('beforeunload', leave) })
</script>

<template>
  <div class="exam-take">
    <div v-if="failed || done" class="xt-end">
      <template v-if="done"><h1>{{ t(done.auto ? 'exam.doneAuto' : 'exam.doneOk') }}</h1><p>{{ t('exam.answeredOf', { a: done.answered, n: done.total }) }}</p><div class="xt-score"><template v-if="done.score"><b>{{ done.score.percent }}%</b><el-tag :type="SCORE_TAG[scoreKey(done.score)]">{{ t('exam.scoreState.' + scoreKey(done.score)) }}</el-tag></template></div><p>{{ t('exam.answersLater') }}</p></template>
      <h1 v-else>{{ failed }}</h1>
      <el-button v-if="failed && !paper" size="large" @click="open">{{ t('exam.retry') }}</el-button>
      <el-button type="primary" size="large" @click="back">{{ t('exam.backMine') }}</el-button>
    </div>
    <template v-else-if="paper">
      <header class="xt-top">
        <div class="xt-line"><b class="xt-title">{{ triText(paper.title, lang) }}</b><span :class="['xt-clock', { low: left < 300 }]" role="timer">{{ clock(left) }}</span></div>
        <div class="xt-line">
          <span :class="['xt-save', { bad: offline }]" aria-live="polite">{{ t(offline ? 'exam.saveOffline' : unsaved ? 'exam.saving' : 'exam.savedAll') }}</span>
          <el-radio-group v-if="paper.langs.length > 1" v-model="lang" size="small"><el-radio-button v-for="l in paper.langs" :key="l" :value="l">{{ { zh: '中文', sr: 'Srpski', en: 'English' }[l] }}</el-radio-button></el-radio-group>
        </div>
      </header>
      <nav ref="map" v-rove="{ item: 'button', start: '.here' }" class="xt-map" :aria-label="t('exam.question')">
        <button v-for="(it, i) in paper.items" :key="it.id" type="button" :class="[progress(it), { here: i === at, mark: marks.has(it.id) }]" :aria-current="i === at" :title="marks.has(it.id) ? t('exam.todoMark') : null" @click="go(i)">{{ i + 1 }}</button>
      </nav>
      <main ref="main" :key="item.id" :class="['xt-main', dir]" @touchstart.passive="down" @touchmove="move" @touchend="up" @touchcancel.passive="touch = null">
       <div class="xt-page">
        <div class="xt-row"><p class="xt-no">{{ at + 1 }} / {{ paper.items.length }} · {{ t('exam.type.' + item.type) }}{{ item.type === 'multi' ? ' · ' + t('exam.multiHint') : '' }}</p><button type="button" :class="['xt-flag', { on: marks.has(item.id) }]" :aria-pressed="marks.has(item.id)" @click="mark">⚑ {{ t('exam.mark') }}</button></div>
        <p class="xt-stem">{{ text(item.stem) }}</p>
        <el-image v-press v-if="item.image_url" :src="item.image_url" :preview-src-list="[item.image_url]" fit="contain" class="xt-img" preview-teleported />
        <div v-if="item.options.length" class="xt-opts" :role="item.type === 'multi' ? 'group' : 'radiogroup'">
          <button v-for="o in item.options" :key="o.key" type="button" :role="item.type === 'multi' ? 'checkbox' : 'radio'" :aria-checked="item.type === 'multi' ? values[item.id].includes(o.key) : values[item.id] === o.key"
                  :class="{ on: item.type === 'multi' ? values[item.id].includes(o.key) : values[item.id] === o.key, sq: item.type === 'multi' }" @click="toggle(item, o.key)"><b>{{ o.key }}</b><span>{{ text(o) }}</span></button>
        </div>
        <div v-else-if="item.type === 'tf'" class="xt-opts" role="radiogroup">
          <button v-for="v in [true, false]" :key="String(v)" type="button" role="radio" :aria-checked="values[item.id] === v" :class="{ on: values[item.id] === v }" @click="toggle(item, v)"><b>{{ v ? '✓' : '✗' }}</b><span>{{ t(v ? 'exam.yes' : 'exam.no') }}</span></button>
        </div>
        <div v-else class="xt-blanks">
          <label v-for="(_, i) in values[item.id]" :key="i"><span>{{ t('exam.accepted', { n: i + 1 }) }}</span><el-input :model-value="values[item.id][i]" size="large" maxlength="200" autocomplete="off" enterkeyhint="next" @keydown.enter="enter" @update:model-value="(v) => change(item, values[item.id].map((x, j) => (j === i ? v : x)), true)" /></label>
        </div>
        <label class="xt-auto"><el-switch :model-value="autoNext" @change="setAuto" /> <span>{{ t('exam.autoNext') }}</span></label>
       </div>
      </main>
      <footer class="xt-foot">
        <el-button size="large" :disabled="at === 0" @click="go(at - 1)">{{ t('exam.prev') }}</el-button>
        <el-button size="large" type="primary" plain :disabled="at === paper.items.length - 1" @click="go(at + 1)">{{ t('exam.next') }}</el-button>
        <el-button size="large" :type="at === paper.items.length - 1 ? 'primary' : ''" @click="askSubmit">{{ t('exam.submit') }}</el-button>
      </footer>
    </template>
    <el-dialog v-model="confirming" data-enter="cancel" :title="t('exam.submitTitle')" width="min(420px,92vw)" append-to-body align-center :lock-scroll="false">
      <p>{{ t(finished ? 'exam.submitAll' : 'exam.submitLeft') }}</p>
      <div v-rove class="xt-todo"><div v-for="[k, list] in todo" :key="k"><b>{{ t('exam.' + k) }} ({{ list.length }})</b><div class="xt-todos"><button v-for="i in list" :key="i" type="button" @click="confirming = false; go(i)">{{ i + 1 }}</button></div></div></div>
      <p class="xt-warn">{{ unsaved ? t(offline ? 'exam.saveOffline' : 'exam.saving') : '' }}</p>
      <template #footer><el-button :disabled="submitting" @click="confirming = false">{{ t('exam.keepGoing') }}</el-button><el-button type="primary" :loading="submitting" @click="submit">{{ t('exam.submit') }}</el-button></template>
    </el-dialog>
  </div>
</template>

<style scoped>
.exam-take { height: 100vh; height: 100dvh; background: var(--el-bg-color); display: grid; grid-template: 'top' auto 'map' auto 'main' minmax(0, 1fr) 'foot' auto / minmax(0, 1fr); }
.xt-top { grid-area: top; background: var(--bar-bg); color: #fff; padding: calc(8px + env(safe-area-inset-top)) 16px 8px; display: grid; gap: 6px; }
.xt-line { display: flex; justify-content: space-between; align-items: center; gap: 12px; min-height: 26px; }
.xt-title { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.xt-clock { font-size: 22px; font-weight: 700; font-variant-numeric: tabular-nums; }
.xt-clock.low { color: var(--bar-danger); }
.xt-save { font-size: 13px; line-height: 17px; height: 34px; display: flex; align-items: center; min-width: 0; color: var(--bar-link); } /* 固定两行高：断网提示出现时页面不跳 */
.xt-top .el-radio-group { flex-shrink: 0; flex-wrap: nowrap; }
.xt-save.bad { color: var(--bar-warn); }
.xt-main { grid-area: main; overflow: hidden auto; overscroll-behavior: contain; }
.xt-page { max-width: 760px; margin: 0 auto; box-sizing: border-box; padding: 14px 16px 24px; }
.xt-main.fwd .xt-page { animation: xt-fwd 0.18s ease-out; } .xt-main.back .xt-page { animation: xt-back 0.18s ease-out; }
@keyframes xt-fwd { from { transform: translateX(36px); opacity: 0.2; } }
@keyframes xt-back { from { transform: translateX(-36px); opacity: 0.2; } }
@media (prefers-reduced-motion: reduce) { .xt-main .xt-page { animation: none !important; } }
.xt-row { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 8px; min-height: 36px; }
.xt-flag { flex: none; min-height: 36px; padding: 4px 12px; border: 1px solid var(--el-border-color); border-radius: 18px; background: none; color: var(--el-text-color-regular); font: inherit; font-size: 14px; cursor: pointer; }
.xt-flag.on { border-color: var(--el-color-warning); background: var(--el-color-warning-light-9); color: var(--el-color-warning-dark-2); }
.xt-no { color: var(--el-text-color-secondary); font-size: 14px; line-height: 1.45; margin: 0; padding-top: 7px; }
.xt-stem { font-size: 18px; line-height: 1.55; margin: 0 0 14px; white-space: pre-wrap; overflow-wrap: anywhere; }
.xt-img { display: block; height: min(360px, 40vh); margin-bottom: 14px; border: 1px solid var(--el-border-color-lighter); border-radius: 6px; background: var(--image-bg); }
.xt-opts { display: grid; gap: 10px; }
.xt-opts button { display: flex; align-items: center; gap: 12px; min-height: 52px; padding: 10px 12px; border: 1px solid var(--el-border-color); border-radius: 8px; background: none; color: inherit; font: inherit; font-size: 16px; text-align: left; cursor: pointer; }
.xt-opts button span { flex: 1; min-width: 0; overflow-wrap: anywhere; line-height: 1.45; }
.xt-opts button b { flex: 0 0 30px; height: 30px; line-height: 30px; text-align: center; border-radius: 50%; background: var(--el-fill-color); }
.xt-opts button.sq b { border-radius: 6px; }
.xt-opts button.on { border-color: var(--el-color-primary); background: var(--el-color-primary-light-9); box-shadow: inset 0 0 0 1px var(--el-color-primary); }
.xt-opts button.on b { background: var(--primary-solid); color: #fff; }
.xt-blanks { display: grid; gap: 12px; }
.xt-blanks label { display: grid; gap: 4px; }
/* 手机：题号在上面一条，可以横着滑。电脑：右边一块，一眼看全 */
.xt-map { grid-area: map; position: relative; display: flex; gap: 6px; padding: 8px 16px; overflow-x: auto; overscroll-behavior: contain; scrollbar-width: none; border-bottom: 1px solid var(--el-border-color); }
.xt-map::-webkit-scrollbar { display: none; }
.xt-map button { position: relative; flex: 0 0 42px; height: 40px; border: 1px solid var(--el-border-color); border-radius: 6px; background: none; color: inherit; font: inherit; cursor: pointer; }
.xt-map .full { background: var(--el-color-primary-light-8); border-color: var(--el-color-primary-light-5); }
.xt-map .part { background: linear-gradient(to top, var(--el-color-primary-light-8) 50%, transparent 50%); border-color: var(--el-color-primary-light-5); }
.xt-map .here { box-shadow: 0 0 0 2px var(--el-color-primary); font-weight: 700; }
.xt-map .mark::after { content: ''; position: absolute; top: 3px; right: 3px; width: 9px; height: 9px; border-radius: 50%; background: var(--el-color-warning); }
@media (min-width: 900px) {
  .exam-take { grid-template: 'top top' auto 'main map' minmax(0, 1fr) 'foot foot' auto / minmax(0, 1fr) 312px; }
  .xt-map { display: grid; grid-template-columns: repeat(5, 1fr); grid-auto-rows: 40px; align-content: start; gap: 8px; padding: 16px; overflow: hidden auto; border: 0; border-left: 1px solid var(--el-border-color); }
}
.xt-auto { display: inline-flex; align-items: center; gap: 10px; margin-top: 24px; font-size: 14px; line-height: 1.4; color: var(--el-text-color-regular); cursor: pointer; }
.xt-auto .el-switch { flex: none; }
.xt-todo { display: grid; gap: 12px; max-height: 45vh; overflow-y: auto; }
.xt-todos { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
.xt-todos button { min-width: 42px; height: 38px; border: 1px solid var(--el-border-color); border-radius: 6px; background: none; color: inherit; font: inherit; cursor: pointer; }
.xt-foot { grid-area: foot; display: flex; gap: 8px; padding: 10px 16px calc(10px + env(safe-area-inset-bottom)); background: var(--el-bg-color); border-top: 1px solid var(--el-border-color); }
.xt-foot .el-button { flex: 1; margin: 0; min-width: 0; white-space: normal; }
@media (min-width: 760px) { .xt-foot { justify-content: center; } .xt-foot .el-button { flex: 0 1 220px; } }
.xt-end { grid-row: 1 / -1; grid-column: 1 / -1; margin: auto; padding: 24px; text-align: center; display: grid; gap: 12px; max-width: 460px; }
.xt-end h1 { font-size: 22px; margin: 0; }
.xt-score { display: flex; justify-content: center; align-items: center; gap: 12px; height: 48px; } .xt-score b { font-size: 38px; }
.xt-end p { margin: 0; color: var(--el-text-color-regular); }
.xt-end .el-button { margin: 0; }
.xt-warn { min-height: 1.5em; color: var(--el-color-warning-dark-2); }
</style>
