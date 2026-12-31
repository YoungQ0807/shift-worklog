<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { ElButton, ElDialog } from 'element-plus'
import { useI18n } from 'vue-i18n'
import PdfReader from './PdfReader.vue'
import CadReader from './CadReader.vue'
import { isCad, isPdf } from '../docPreview'
import { inApp } from '../nativeApp'
import api, { download } from '../api'
import { cadTexts } from '../docTranslate'
import { sendTexts } from '../cadIndex'
import { termsOf } from '../docSearch'
import { useAuth } from '../stores/auth'

const emit = defineEmits(['read']) // CAD 图的文字存好了：资料列表上改成「可检索」
const { t, locale } = useI18n()
const doc = ref(null)
const url = ref('')
// 下载原件要单独的权限（用户 2026-12-31），「新标签页打开」等于下载，一起管
const auth = useAuth()
const canDownload = computed(() => doc.value?.can_download ?? auth.can('equipment.docs_download'))
const failed = ref(false)
let loadId = 0 // 预览只认最后一次请求

// 全屏：浏览器支持就用真正的全屏；iPhone 网页和安卓 App 外壳不支持，改成铺满整个页面
const box = ref(null)
const full = ref(false)
let native = false
async function toggleFull() {
  if (full.value) return leaveFull()
  if (!inApp && box.value.requestFullscreen) {
    try {
      await box.value.requestFullscreen()
      native = true
    } catch { /* 被浏览器拒绝：用铺满页面的方式 */ }
  }
  full.value = true
}
function leaveFull() {
  full.value = false
  if (native && document.fullscreenElement) document.exitFullscreen().catch(() => {})
  native = false
}
function onFullChange() {
  if (native && !document.fullscreenElement) leaveFull() // 按 Esc 或手机返回退出的
}
// 先退出全屏，再按一次才关预览
function beforeClose(done) {
  if (full.value) leaveFull()
  else done()
}
onMounted(() => document.addEventListener('fullscreenchange', onFullChange))
onUnmounted(() => document.removeEventListener('fullscreenchange', onFullChange))

function close() {
  leaveFull()
  loadId++
  cadOpen.value = cadBroken.value = false
  turn++
  clearSearch()
  query.value = wanted = ''
  lang.value = shown.value = progress.value = ''
  state.value = null
  options.value = {}
  doc.value = null
  url.value = ''
  failed.value = false
}
onUnmounted(close)

// row.search：从资料搜索结果点进来的，接着在这一份里找；row.lang：命中的是译文，直接打开那种语言的
async function show(row) {
  close()
  doc.value = { ...row } // 跳页时要改 page，别动别人的数据
  const search = searchable.value && row.search
  if (search) query.value = search
  if (isCad(row.filename)) {
    if (row.lang) pick(row.lang)
    else load()
    wanted = search || '' // 图读完再找，见 cadReady
    return
  }
  if (row.lang) {
    const opening = pick(row.lang), current = turn
    wanted = search
    await opening
    // 等的时候换了语言、关掉了或自己搜过了：不再跳回去
    if (current === turn && search && query.value === search && !found.value && !searching.value) find(row.page)
    return
  }
  if (search) find(row.page)
  await load()
}

// ---- 在这份 PDF 里找关键词（用户 2026-12-25）：服务器给出哪几页有，逐页看，页面上标黄。正在看哪种语言就搜哪种 ----
const searchable = computed(() => !!doc.value?.equipment_id && (isPdf(doc.value.filename) || isCad(doc.value.filename)))
const reader = ref(null)
const query = ref('')
const found = ref(null) // {query, pages, total, at}；at = 正在看第几个命中页
const searching = ref(false)
const terms = ref([])
let searchId = 0, again, wanted = '' // wanted：从译文的搜索结果点进来、还没开始找的词
function clearSearch() {
  searchId++
  clearTimeout(again)
  searching.value = false
  found.value = null
  terms.value = []
  if (cadOpen.value) reader.value?.find([]) // 去掉图上的框
}
async function find(page) {
  const text = query.value.trim()
  if (!text) return clearSearch()
  if (found.value?.query === text && found.value.pages.length && !page) return step(1) // 再按一次回车 = 下一处
  clearSearch()
  if (isCad(doc.value.filename)) return findCad(text)
  const current = searchId, id = doc.value.id
  searching.value = true
  try {
    const { data } = await api.get(`/equipment/${doc.value.equipment_id}/docs/search`, { params: { q: text, doc_id: id, lang: shown.value || 'original' } })
    if (current !== searchId) return
    const hit = data.items[0]
    const pages = (hit?.hits || []).map(h => h.page).filter(Boolean)
    const at = page ? Math.max(0, pages.findIndex(p => p >= page)) : 0
    found.value = { query: text, pages, total: hit?.total_pages_matched || 0, at, pending: data.pending }
    if (data.pending) again = setTimeout(() => { if (current === searchId && query.value.trim() === text) find(page || 1) }, 3000) // 译文刚做好，文字还在存：过一会儿再找
    terms.value = termsOf(text)
    if (pages.length) jump(pages[at])
  } catch { /* api.js 已提示 */ } finally {
    if (current === searchId) searching.value = false
  }
}
// CAD 图在浏览器里找：正在显示的原文或译文，逐处放大过去
const cadOpen = ref(false)
const cadBroken = ref(false) // 打不开：没法找
function findCad(text) {
  if (cadBroken.value || failed.value) return
  if (!cadOpen.value) { wanted = text; searching.value = true; return } // 图还没读完：读完再找
  const words = termsOf(text), n = reader.value.find(words)
  found.value = { query: text, pages: Array.from({ length: n }, (_, i) => i), total: n, at: 0 }
  if (n) jump(0)
}
function cadReady(texts) {
  cadOpen.value = true
  cadBroken.value = searching.value = false
  const id = doc.value.id
  if (texts && doc.value.equipment_id && (doc.value.text_status === 'unread' || shown.value)) {
    sendTexts(id, texts).then(saved => emit('read', id, saved.text_status)).catch(() => {}) // 没存上不影响看图，下次打开再交
  }
  const text = wanted
  wanted = ''
  if (text && query.value.trim() === text) findCad(text)
}
function cadFailed() {
  cadBroken.value = true
  searching.value = false
  wanted = ''
}
function step(by) {
  const f = found.value
  if (!f?.pages.length) return
  f.at = (f.at + by + f.pages.length) % f.pages.length
  jump(f.pages[f.at])
}
function jump(page) {
  if (isCad(doc.value.filename)) return reader.value?.locate(page)
  doc.value.page = page // 图还没打开完、换语言重新打开时也到这一页
  reader.value?.go(page)
}
const findState = computed(() => {
  const f = found.value
  if (searching.value) return t('docs.find.searching')
  if (!f) return ''
  if (isCad(doc.value.filename)) return f.total ? t('docs.find.atCad', { n: f.at + 1, total: f.total }) : t('docs.find.nothing')
  if (!f.pages.length) return t((shown.value ? f.pending : doc.value.text_status === 'pending') ? 'docs.find.pending' : 'docs.find.nothing')
  return t('docs.find.at', { page: f.pages[f.at], n: f.at + 1, total: f.total }) + (f.total > f.pages.length ? ' ' + t('docs.find.truncated') : '')
})

// ---- 看原文还是译文（用户 2026-12-24）：PDF 看服务器做好的译文文件；CAD 在浏览器里换字 ----
const LANGS = [['', 'docs.tr.original'], ['en', 'English'], ['sr', 'Srpski']]
const lang = ref('') // 选中的语言；shown 是正在显示的（PDF 翻译的时候先接着看原图）
const shown = ref('')
const round = ref(0)
const state = ref(null) // {status, reason, info, twin}，和后端 translation 接口一致
const refind = () => { if (doc.value && !isCad(doc.value.filename) && (found.value || searching.value)) find(doc.value.page || 1) }
watch(shown, refind) // 换了语言：同一个词在这种语言里重新找
const progress = ref('')
const options = ref({})
const translatable = computed(() => !!doc.value && (isPdf(doc.value.filename) || isCad(doc.value.filename)))
const count = computed(() => state.value?.info?.kept || 0)
const message = computed(() => {
  const s = state.value
  if (!lang.value) return t('docs.tr.hint')
  const language = t('docs.tr.' + lang.value)
  if (!s || ['new', 'pending', 'running'].includes(s.status)) return t('docs.tr.working', { progress: s?.progress ? t('docs.tr.stage.' + s.progress.stage, s.progress) : progress.value })
  if (s.twin) return t('docs.tr.twin', { lang: language, name: s.twin['title_' + locale.value] || s.twin.title, page: s.twin.page })
  if (s.status === 'done' && s.info?.redo_failed) return t('docs.tr.redoFail') + ' ' + t('docs.tr.fail.' + (['config', 'ai'].includes(s.info.redo_failed) ? s.info.redo_failed : 'error'))
  if (s.status === 'done') return t('docs.tr.done') + (count.value ? ' ' + t('docs.tr.kept', { n: count.value }) : '')
  if (s.status === 'skipped') return t('docs.tr.already', { lang: language })
  if (s.status === 'none') return t('docs.tr.none')
  return t('docs.tr.fail.' + (['config', 'ai', 'locked', 'tooManyPages'].includes(s.reason) ? s.reason : 'error'))
})

async function load() {
  const current = ++loadId, row = doc.value, showing = shown.value
  failed.value = false
  try {
    const query = showing && isPdf(row.filename) ? '?lang=' + showing : ''
    const { data } = await api.post('/equipment/docs/' + row.id + '/preview' + query)
    if (doc.value?.id === row.id) doc.value.can_download = data.can_download // 按这份资料所在车间算，问答里点开的也准
    if (current !== loadId || !doc.value || showing !== shown.value) return
    url.value = data.url + (query && '&v=' + turn) + (Number.isInteger(row.page) && row.page > 0 ? '#page=' + row.page : '')
  } catch {
    if (current === loadId && doc.value && showing === shown.value) {
      failed.value = true
      if (isCad(row.filename)) searching.value = false
    }
  }
}

let turn = 0 // 换语言、关掉以后，前一次的结果作废
function pick(value, more = {}) {
  if (value === lang.value && !more.anyway && !more.redo && state.value?.status !== 'failed') return
  const current = ++turn
  lang.value = value
  state.value = null
  progress.value = ''
  const cad = isCad(doc.value.filename), again = cad ? found.value?.query || wanted : ''
  if (!cad && !value && wanted && query.value === wanted && !found.value && !searching.value) find(doc.value.page) // 译文还没打开就切回原文：在原文里找
  wanted = ''
  options.value = { ...more } // 每次都是新的：「重试」时 cadAsk 才会重新算，不会还用已经作废的那次
  if (cad) { // 图要重新打开，打开后接着找原来的词
    clearSearch()
    url.value = '' // 先关掉现在这张，等新的预览凭证来了再开
    cadOpen.value = cadBroken.value = false
    wanted = again
    searching.value = !!again
  }
  if (cad || !value) {
    if (!value && !shown.value && url.value && !failed.value) return // 译文还没做好或不用做：眼前一直就是原文
    shown.value = value
    round.value++ // 同一种语言重新来时，CAD 图也要重新打开
    return load()
  }
  return translatePdf(value, more, current)
}
async function translatePdf(value, more, current) {
  const path = '/equipment/docs/' + doc.value.id + '/translation'
  const mine = () => current === turn && doc.value
  try {
    let { data } = await api.post(path, { lang: value, ...more }), lost = 0, first = true
    if (!mine()) return
    options.value = {} // 服务器已经记下了：以后点「重试」只是接着问，不会又从头翻一遍
    while (mine() && ['pending', 'running'].includes(data.status)) {
      state.value = data
      if (first && !url.value) load() // 从搜索结果直接打开译文、正好在重新翻译：先看原文
      first = false
      await new Promise(done => setTimeout(done, 3000))
      if (!mine()) return
      try {
        data = (await api.get(path, { params: { lang: value } })).data
        lost = 0
      } catch (error) {
        if (++lost >= 5) throw error // 网络断一下不算失败，服务器还在翻
      }
    }
    if (!mine()) return
    state.value = data
    const before = shown.value
    shown.value = data.status === 'done' ? value : ''
    if (shown.value && before === shown.value) refind() // 重新翻译过：词可能换了页
    await load()
  } catch {
    if (!mine()) return
    state.value = { status: 'failed', reason: 'error' }
    if (!url.value) load()
  }
}
// CadReader 读完图来要译文；要不到就按原文显示，上面一行说明原因
function asker() {
  const current = turn, id = doc.value.id, value = lang.value, more = options.value
  const mine = () => current === turn && doc.value
  return async items => {
    let result
    try {
      result = await cadTexts(id, { lang: value, ...more }, items, mine, (done, all) => { if (mine()) progress.value = `${done}/${all}` })
    } catch {
      result = { error: 'error' }
    }
    if (mine() && !result.answers) state.value = result.twin ? { status: 'skipped', twin: result.twin } : { status: 'failed', reason: result.error }
    return result.answers || []
  }
}
function onTranslated(info) {
  if (state.value) return
  const status = !info.found ? 'none' : info.replaced ? 'done' : info.kept ? 'failed' : 'skipped'
  state.value = { status, info }
}
const cadAsk = computed(() => (shown.value ? asker() : null))
const fileQuery = computed(() => (shown.value && isPdf(doc.value.filename) ? { lang: shown.value } : {}))
const fileName = computed(() => (fileQuery.value.lang ? doc.value.filename.replace(/\.pdf$/i, '') + `.${shown.value}.pdf` : doc.value.filename))
// 新标签页里能直接另存，按下载留痕（服务器也核对权限）
async function openTab() {
  const to = url.value
  try { await api.post('/equipment/docs/' + doc.value.id + '/preview', null, { params: { ...fileQuery.value, tab: 1 } }) } catch { return } // 原因由 api 统一提示
  window.open(to, '_blank', 'noopener')
}
defineExpose({ show, close })
</script>

<template>
  <!-- kb-ok: 看文件的窗口，没有要保存的 -->
  <el-dialog :model-value="!!doc" width="min(1160px, 96vw)" top="4vh" append-to-body
    :title="doc?.title" :before-close="beforeClose" @update:model-value="value => { if (!value) close() }">
    <div v-if="doc" ref="box" class="preview-box" :class="{ full }">
      <div class="preview-actions">
        <span>{{ doc.filename }}</span>
        <a v-if="canDownload && url && !isCad(doc.filename)" :href="url" target="_blank" rel="noopener noreferrer" @click.prevent="openTab">{{ t('docs.openTab') }} ↗</a>
        <el-button v-if="canDownload" size="small" @click="download('/equipment/docs/' + doc.id + '/file', fileQuery, fileName)">{{ t('docs.download') }}</el-button>
        <el-button size="small" type="primary" plain class="preview-full" @click="toggleFull">{{ t(full ? 'docs.exitFull' : 'docs.full') }}</el-button>
      </div>
      <div v-if="translatable" class="preview-tr">
        <div class="preview-langs" role="group" :aria-label="t('docs.tr.label')">
          <button v-for="[value, label] in LANGS" :key="value" type="button" :aria-pressed="lang === value"
            :class="{ on: lang === value }" @click="pick(value)">{{ value ? label : t(label) }}</button>
        </div>
        <div class="preview-state" role="status">
          <span>{{ message }}</span>
          <template v-if="lang && state">
            <button v-if="state.twin" type="button" @click="show({ ...state.twin, title: state.twin['title_' + locale] || state.twin.title, can_manage: doc.can_manage, can_download: doc.can_download, equipment_id: doc.equipment_id })">{{ t('docs.tr.openTwin') }}</button>
            <button v-if="state.twin" type="button" @click="pick(lang, { anyway: true })">{{ t('docs.tr.anyway') }}</button>
            <button v-if="state.status === 'failed'" type="button" @click="pick(lang, options)">{{ t('docs.tr.retry') }}</button>
            <button v-if="state.status === 'done' && doc.can_manage" type="button" @click="pick(lang, { ...options, redo: true })">{{ t('docs.tr.redo') }}</button>
          </template>
        </div>
      </div>
      <form v-if="searchable" class="preview-find" :class="{ active: found }" @submit.prevent="find()">
        <input v-model="query" type="search" maxlength="100" enterkeyhint="search" :placeholder="t(shown ? 'docs.find.inTranslation' : 'docs.find.inDoc')" :aria-label="t(shown ? 'docs.find.inTranslation' : 'docs.find.inDoc')"
          @input="!query && clearSearch()">
        <button type="submit">{{ t('docs.find.go') }}</button>
        <button type="button" :aria-label="t('docs.find.prev')" :title="t('docs.find.prev')" :disabled="!found?.pages.length" @click="step(-1)">↑</button>
        <button type="button" :aria-label="t('docs.find.next')" :title="t('docs.find.next')" :disabled="!found?.pages.length" @click="step(1)">↓</button>
        <span role="status">{{ findState }}</span>
      </form>
      <div class="preview-body" v-loading="!url && !failed">
        <el-button v-if="failed" @click="load">{{ t('docs.retryPreview') }}</el-button>
        <template v-else-if="url">
          <PdfReader v-if="isPdf(doc.filename)" ref="reader" :key="url" :src="url" :terms="terms" :hits="found?.pages" @failed="failed = true" />
          <CadReader v-else-if="isCad(doc.filename)" ref="reader" :key="'cad' + url + round" :src="url" :name="doc.filename" :ask="cadAsk" @translated="onTranslated" @ready="cadReady" @failed="cadFailed" />
          <img v-else :src="url" :alt="doc.title" @error="failed = true">
        </template>
      </div>
    </div>
  </el-dialog>
</template>

<style scoped>
.preview-actions { display:flex; align-items:center; gap:12px; margin-bottom:10px; flex-wrap:wrap; }
.preview-actions span { flex:1 1 160px; overflow-wrap:anywhere; }
.preview-actions a { color:var(--el-color-primary); }
.preview-tr { display:flex; align-items:center; gap:6px 12px; flex-wrap:wrap; margin-bottom:10px; }
.preview-langs { display:flex; flex:none; border:1px solid var(--el-border-color); border-radius:6px; overflow:hidden; }
.preview-langs button { border:0; padding:0 12px; height:34px; background:var(--el-bg-color); color:inherit; font-size:14px; cursor:pointer; }
.preview-langs button + button { border-left:1px solid var(--el-border-color); }
.preview-langs button.on { background:var(--primary-solid); color:#fff; }
/* 说明文字长短不一：留够位置，换语言时下面的图纸不跳 */
.preview-state { flex:1 1 320px; min-width:0; min-height:38px; display:flex; flex-wrap:wrap; align-items:center; align-content:center; gap:0 12px; font-size:13px; line-height:19px; color:var(--el-text-color-secondary); }
.preview-state span { overflow-wrap:anywhere; }
.preview-state button { border:0; padding:0; background:none; color:var(--el-color-primary); font-size:13px; line-height:19px; cursor:pointer; }
@media (max-width:700px) { .preview-state { flex-basis:100%; height:76px; overflow:auto; } }
.preview-find { display:flex; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:10px; }
.preview-find input { flex:0 1 260px; min-width:120px; height:34px; box-sizing:border-box; padding:0 10px; border:1px solid var(--el-border-color); border-radius:6px; background:var(--el-bg-color); color:inherit; font-size:14px; }
.preview-find button { height:34px; min-width:36px; padding:0 10px; border:1px solid var(--el-border-color); border-radius:6px; background:var(--el-bg-color); color:inherit; font-size:14px; cursor:pointer; }
.preview-find button:disabled { opacity:.4; cursor:default; }
.preview-find span { flex:1 1 200px; font-size:13px; line-height:19px; min-height:19px; color:var(--el-text-color-secondary); }
@media (max-width:700px) { .preview-find input { flex:1 1 120px; font-size:16px; } .preview-find span { flex-basis:100%; } }
.preview-box.full .preview-tr, .preview-box.full .preview-find:not(.active) { display:none; }
.preview-box.full .preview-find { margin:0; padding:0 10px 6px; }
.preview-body { display:grid; place-items:center; height:70vh; height:70dvh; background:var(--el-fill-color-light); }
.preview-body { grid-template: minmax(0, 1fr) / minmax(0, 1fr); }
.preview-body img { max-width:100%; max-height:100%; object-fit:contain; }
.preview-actions .el-button { margin-left:0; }
.preview-box.full { position:fixed; inset:0; z-index:3000; display:flex; flex-direction:column; background:var(--el-bg-color);
  padding:env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left); }
.preview-box.full .preview-actions { flex-wrap:nowrap; margin:0; padding:6px 10px; }
.preview-box.full .preview-actions span { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.preview-box.full .preview-actions > :not(span):not(.preview-full) { display:none; }
.preview-box.full .preview-body { flex:1; height:auto; min-height:0; }
</style>

<style>
/* 真正全屏时不留页面滚动条的位置，否则右边一条黑边 */
html:has(.preview-box:fullscreen) { scrollbar-gutter:auto; overflow:hidden; }
</style>
