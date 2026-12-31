<script setup>
// 设备资料（图纸、说明书）：所有人能看、下载；能管这台设备的人能上传、删除。
// PDF / Word / 文本会抽出文字给 AI 问答查；图片、CAD 图纸不抽文字，可以在网页里预览。
import { computed, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElAlert, ElButton, ElDrawer, ElInput, ElMessage, ElOption, ElSelect, ElTag,
} from 'element-plus'
import api, { download } from '../api'
import DocumentPreview from './DocumentPreview.vue'
import { localText } from '../i18n'
import { canPreview, isCad, isPdf } from '../docPreview'
import { readUnread } from '../cadIndex'
import { splitHits, termsOf } from '../docSearch'
import { confirmBox } from '../confirm'

const props = defineProps({ equipment: { type: Object, default: null } })
const canManage = ref(false) // 角色权限「设备资料（上传、删除）」，服务器按这台设备的车间判断
const open = defineModel({ type: Boolean })
const { t, locale } = useI18n()
const displayTitle = row => row['title_' + locale.value] || row.title
const preview = ref(null)
const canDownload = ref(false)
const findable = name => isPdf(name) || isCad(name) // 预览里能接着找
function showPreview(row, hit) {
  const search = result.value && findable(row.filename) && hitsOf(row).total_pages_matched ? result.value.query : ''
  const to = hit || (search && hitsOf(row).hits[0]) || {}
  preview.value.show({ ...row, title: displayTitle(row), can_manage: canManage.value, can_download: canDownload.value, search, page: to.page, lang: to.lang })
}

// ---- 搜索（用户 2026-12-25）：标题、文件名、正文；按回车或点「搜索」才查，不调 AI ----
const query = ref('')
const result = ref(null) // {query, terms, items, truncated}
const searching = ref(false)
let searchId = 0
function clearSearch() {
  searchId++
  searching.value = false
  result.value = null
}
async function search() {
  const text = query.value.trim()
  if (!text) return clearSearch()
  const current = ++searchId
  searching.value = true
  try {
    const { data } = await api.get(`/equipment/${props.equipment.id}/docs/search`, { params: { q: text } })
    if (current === searchId) result.value = { ...data, query: text, terms: termsOf(text) }
  } catch { /* api.js 已提示 */ } finally {
    if (current === searchId) searching.value = false
  }
}
const NO_HITS = { hits: [], total_pages_matched: 0 }
const hitsOf = row => result.value?.items.find(i => i.doc_id === row.id) || NO_HITS
const shownRows = computed(() => {
  if (!result.value) return rows.value
  return result.value.items.map(i => rows.value.find(r => r.id === i.doc_id)).filter(Boolean)
})
const parts = text => (result.value ? splitHits(text, result.value.terms) : [{ text, hit: false }])
const searchState = computed(() => {
  if (searching.value) return t('docs.find.searching')
  if (!result.value) return t('docs.find.hint')
  const unread = rows.value.filter(r => r.text_status !== 'ok').length
  return [t('docs.find.count', { n: shownRows.value.length }), result.value.truncated && result.value.items.length >= 50 && t('docs.find.truncated'),
    unread && t('docs.find.unread', { n: unread })].filter(Boolean).join(' ')
})
const progress = ref(0)
const speed = ref(0)
let timer
let generation = 0
function stopPolling() {
  clearTimeout(timer)
  generation++
  loading.value = false
}
onUnmounted(stopPolling)
const rows = ref([])
const loading = ref(false)
const uploading = ref(false)
const dragging = ref(false)
const currentFile = ref('')
function handlePaste(event) {
  if (!open.value || !canManage.value || !event.clipboardData?.files.length) return
  event.preventDefault()
  uploadFiles(event.clipboardData.files)
}
watch(open, value => {
  dragging.value = false
  if (value) document.addEventListener('paste', handlePaste)
  else document.removeEventListener('paste', handlePaste)
}, { immediate: true })
onUnmounted(() => document.removeEventListener('paste', handlePaste))

function handleDrop(event) {
  dragging.value = false
  uploadFiles(event.dataTransfer.files)
}
const title = ref('')
const kind = ref('manual')
const fileInput = ref(null)
const ACCEPT = '.pdf,.docx,.doc,.xlsx,.xls,.txt,.png,.jpg,.jpeg,.webp,.dwg,.dxf,.zip'
const label = computed(() => props.equipment ? `${props.equipment.code} · ${localText(props.equipment.name, props.equipment.source_lang).text}` : '')

// 后台补读 CAD 图上的文字：列表会反复刷新，补读只跟着窗口走，关掉或换设备才停
let session = 0, reading = -1
function textRead(id, status) {
  const row = rows.value.find(r => r.id === id)
  if (row) row.text_status = status
}
async function readCads() {
  const mine = session
  if (reading === mine) return
  reading = mine
  await readUnread(() => rows.value, () => mine === session && open.value, textRead)
  if (reading === mine) reading = -1
}
onUnmounted(() => { session++ })

async function load(retries = 12, silent = false) {
  stopPolling()
  if (!props.equipment || !open.value) return
  const current = generation
  loading.value = !silent
  try {
    const { data } = await api.get(`/equipment/${props.equipment.id}/docs`)
    if (generation !== current) return
    rows.value = data.items
    if (retries && rows.value.some(row => row.text_status === 'pending' || !row['title_' + locale.value])) {
      timer = setTimeout(() => load(retries - 1, true).catch(() => {}), 5000)
    }
    canManage.value = data.can_upload
    canDownload.value = data.can_download
    readCads()
  } finally {
    if (generation === current) loading.value = false
  }
}
watch([open, () => props.equipment?.id], ([v]) => {
  session++
  stopPolling()
  preview.value?.close()
  canManage.value = false
  query.value = ''
  clearSearch()
  if (v) { rows.value = []; title.value = ''; load() }
})
watch(locale, () => { if (open.value) load() })

function size(n) {
  return n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`
}

function onFile(e) {
  const files = Array.from(e.target.files)
  e.target.value = ''
  uploadFiles(files)
}

async function uploadFiles(input) {
  const files = Array.from(input)
  if (!files.length || !canManage.value || !open.value || uploading.value) return
  const eid = props.equipment.id
  const category = kind.value
  const customTitle = title.value.trim()
  const allowed = ACCEPT.split(',')
  uploading.value = true
  let saved = false
  try {
    for (const [index, f] of files.entries()) {
      if (!open.value || props.equipment?.id !== eid || !canManage.value) break
      if (f.size > 200 * 1048576) { ElMessage.error(f.name + ' · ' + t('docs.tooLarge')); continue }
      if (!allowed.some(ext => f.name.toLowerCase().endsWith(ext))) {
        ElMessage.error(f.name + ' · ' + t('docs.unsupported'))
        continue
      }
      currentFile.value = `${index + 1}/${files.length} · ${f.name}`
      progress.value = speed.value = 0
      const fd = new FormData()
      fd.append('file', f)
      fd.append('title', files.length === 1 ? customTitle : '')
      fd.append('kind', category)
      try {
        const { data } = await api.post(`/equipment/${eid}/docs`, fd, {
          timeout: 1800000,
          onUploadProgress({ loaded, total, rate }) {
            progress.value = Math.min(100, Math.floor(100 * loaded / (total || f.size || 1)))
            speed.value = rate || 0
          },
        })
        saved = true
        if (data.duplicate) ElMessage.info(f.name + ' · ' + t('docs.duplicate'))
        else if (data.text_status === 'pending') ElMessage.success(t('docs.text.pending'))
        else ElMessage.success(t({ ok: 'docs.uploadedText', unread: 'docs.uploadedCad' }[data.text_status] || 'docs.uploadedNoText'))
      } catch { /* api.js 已提示错误，继续下一份 */ }
    }
    if (saved && open.value && eid === props.equipment?.id) {
      if (files.length === 1 && title.value.trim() === customTitle) title.value = ''
      query.value = '' // 回到完整列表，看得见刚传的
      clearSearch()
      await load()
    }
  } finally {
    uploading.value = false
  }
}

async function remove(row) {
  await confirmBox(t('docs.confirmDelete', { name: displayTitle(row) }), t('common.delete'), { type: 'warning' })
  await api.delete(`/equipment/docs/${row.id}`)
  await load()
}
</script>

<template>
  <el-drawer v-model="open" :title="`${t('docs.title')} · ${label}`" size="min(660px, 100%)" append-to-body>
    <div class="eqdocs-box" v-rove="'.eqdocs-row button:not(:disabled)'" v-loading="loading" @dragover.prevent="dragging = canManage && !uploading"
      @dragleave.self="dragging = false" @drop.prevent="handleDrop">
      <form class="eqdocs-search" @submit.prevent="search">
        <el-input v-model="query" clearable maxlength="100" enterkeyhint="search" :placeholder="t('docs.find.ph')" :aria-label="t('docs.find.ph')" @clear="clearSearch" @input="value => { if (!value) clearSearch() }" />
        <el-button type="primary" native-type="submit" plain>{{ t('docs.find.go') }}</el-button>
        <div role="status">{{ searchState }}</div>
      </form>
      <el-alert type="info" :closable="false" show-icon :title="t('docs.hint')" class="eqdocs-hint" />
      <div v-if="canManage" class="eqdocs-upload">
        <el-input v-model="title" :placeholder="t('docs.titlePh')" maxlength="200" class="eqdocs-title" />
        <el-select v-model="kind" class="eqdocs-kind">
          <el-option v-for="k in ['manual', 'drawing', 'other']" :key="k" :value="k" :label="t('docs.kind.' + k)" />
        </el-select>
        <el-button type="primary" :loading="uploading" @click="fileInput.click()">{{ t('docs.upload') }}</el-button>
        <input ref="fileInput" type="file" multiple :accept="ACCEPT" hidden @change="onFile">
      </div>
      <button v-if="canManage" type="button" class="eqdocs-drop" :class="{ active: dragging }"
        :disabled="uploading" @click="fileInput.click()">{{ t('docs.drop') }}</button>
      <div v-if="uploading" role="status">
        <div style="overflow-wrap: anywhere">{{ currentFile }}</div>
        <progress :value="progress" max="100"></progress> {{ progress }}%
        <span v-if="progress === 100">{{ t('docs.processing') }}</span>
        <span v-else-if="speed">{{ size(speed) }}/s</span>
      </div>
      <div v-if="!rows.length && !loading" class="eqdocs-empty">{{ t('docs.empty') }}</div>
      <div v-else-if="result && !shownRows.length" class="eqdocs-empty">{{ t('docs.find.none', { q: result.query }) }}</div>
      <div v-for="row in shownRows" :key="row.id" class="eqdocs-row">
        <div class="eqdocs-main">
          <div class="eqdocs-name">
            <el-tag size="small" :type="row.kind === 'drawing' ? 'warning' : row.kind === 'manual' ? 'primary' : 'info'">{{ t('docs.kind.' + row.kind) }}</el-tag>
            <button v-if="canPreview(row.filename)" type="button" class="eqdocs-link" :title="row.title"
              @click="showPreview(row)"><component :is="p.hit ? 'mark' : 'span'" v-for="(p, i) in parts(displayTitle(row))" :key="i">{{ p.text }}</component></button>
            <span v-else :title="row.title"><component :is="p.hit ? 'mark' : 'span'" v-for="(p, i) in parts(displayTitle(row))" :key="i">{{ p.text }}</component></span>
          </div>
          <div class="eqdocs-meta">
            <component :is="p.hit ? 'mark' : 'span'" v-for="(p, i) in parts(row.filename)" :key="i">{{ p.text }}</component> · {{ size(row.size) }}<template v-if="row.pages"> · {{ t('docs.pages', { n: row.pages }) }}</template>
            · <span :class="row.text_status === 'ok' ? 'eqdocs-ok' : 'eqdocs-no'">{{ t('docs.text.' + row.text_status) }}</span>
          </div>
        </div>
        <div class="eqdocs-act">
          <el-button v-if="canPreview(row.filename)" size="small" type="primary" plain @click="showPreview(row)">{{ t('docs.preview') }}</el-button>
          <span v-if="!canDownload && !canPreview(row.filename)" class="muted small">{{ t('docs.noDownload') }}</span>
          <el-button v-if="canDownload" size="small" @click="download(`/equipment/docs/${row.id}/file`, {}, row.filename)">{{ t('docs.download') }}</el-button>
          <el-button v-if="row.can_delete" size="small" type="danger" plain @click="remove(row)">{{ t('common.delete') }}</el-button>
        </div>
        <div v-if="hitsOf(row).hits.length" class="eqdocs-hits">
          <component :is="findable(row.filename) ? 'button' : 'div'" v-for="(hit, n) in hitsOf(row).hits" :key="n"
            :type="findable(row.filename) ? 'button' : null" class="eqdocs-hit" @click="findable(row.filename) && showPreview(row, hit)">
            <b v-if="hit.page">{{ t('docs.find.page', { n: hit.page }) }}</b>
            <span><em v-if="hit.lang">{{ hit.lang === 'en' ? 'English' : 'Srpski' }}</em><component :is="p.hit ? 'mark' : 'span'" v-for="(p, i) in parts(hit.snippet)" :key="i">{{ p.text }}</component></span>
          </component>
          <div v-if="hitsOf(row).total_pages_matched > hitsOf(row).hits.length" class="eqdocs-more">
            {{ t('docs.find.more', { n: hitsOf(row).total_pages_matched - hitsOf(row).hits.length }) }}</div>
        </div>
      </div>
    </div>
  </el-drawer>
  <DocumentPreview ref="preview" @read="textRead" />
</template>

<style scoped>
.eqdocs-drop { width: 100%; margin-bottom: 12px; border: 1px dashed var(--el-color-primary); padding: 16px;
  border-radius: 8px; background: var(--el-fill-color-blank); color: var(--el-color-primary); cursor: pointer; }
.eqdocs-drop.active, .eqdocs-drop:hover { background: var(--el-color-primary-light-9); }
.eqdocs-hint { margin-bottom: 12px; }
.eqdocs-upload { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.eqdocs-title { flex: 1 1 200px; }
.eqdocs-kind { width: 150px; }
.eqdocs-search { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:4px; }
.eqdocs-search .el-input { flex:1 1 160px; width:auto; }
.eqdocs-search > div[role] { flex-basis:100%; min-height:36px; font-size:12px; line-height:18px; color:var(--el-text-color-secondary); }
.eqdocs-hits { flex-basis:100%; display:grid; gap:4px; }
.eqdocs-hit { display:flex; gap:8px; border:0; border-radius:6px; padding:6px 8px; font:inherit; font-size:13px; line-height:1.5; text-align:left; color:inherit; background:var(--el-fill-color-light); overflow-wrap:anywhere; }
button.eqdocs-hit { cursor:pointer; }
button.eqdocs-hit:hover { background:var(--el-color-primary-light-9); }
.eqdocs-hit b { flex:none; color:var(--el-color-primary); font-weight:500; }
.eqdocs-hit > span { min-width:0; }
.eqdocs-hit em { margin-right:6px; padding:0 5px; border:1px solid var(--el-border-color); border-radius:4px; font-style:normal; font-size:12px; color:var(--el-text-color-secondary); }
.eqdocs-more { font-size:12px; color:var(--el-text-color-secondary); padding:0 8px; }
.eqdocs-row mark { background:var(--mark-bg); color:inherit; padding:0; }
.eqdocs-empty { color: var(--el-text-color-secondary); padding: 24px 0; text-align: center; }
.eqdocs-row { display: flex; gap: 10px; align-items: center; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid var(--el-border-color-lighter); flex-wrap: wrap; }
.eqdocs-main { min-width: 0; flex: 1 1 260px; }
.eqdocs-name { display: flex; gap: 6px; align-items: center; font-weight: 500; word-break: break-word; }
.eqdocs-meta { color: var(--el-text-color-secondary); font-size: 12px; margin-top: 4px; word-break: break-all; }
.eqdocs-ok { color: var(--el-color-success); }
.eqdocs-no { color: var(--el-color-warning); }
.eqdocs-link { border:0; padding:0; font:inherit; background:none; color:var(--el-color-primary); cursor:pointer; text-align:left; overflow-wrap:anywhere; }
.eqdocs-link:hover { text-decoration:underline; }
.eqdocs-act { display: flex; flex-wrap:wrap; gap: 6px; flex-shrink: 0; }
.eqdocs-act .el-button + .el-button { margin-left: 0; }
</style>
