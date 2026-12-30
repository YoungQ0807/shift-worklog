<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCheckbox, ElDrawer, ElInput, ElMessage, ElOption, ElSelect, ElTag } from 'element-plus'
import api from '../api'
import { useAuth } from '../stores/auth'
import { confirmBox } from '../confirm'

const open = defineModel({ type: Boolean })
const { t, locale } = useI18n()
const auth = useAuth()
const base = '/assistant/imports'
const rows = ref([])
const devices = ref([])
const ai = ref(false)
const ocr = ref(false)
watch(ai, enabled => { if (!enabled) ocr.value = false })
const supportsOCR = row => /\.(pdf|png|jpe?g|webp)$/i.test(row.filename)
const instruction = ref('')
const bulkTargets = ref([])
const bulkKind = ref('')
const files = ref()
const folder = ref()
const busy = ref(false)
const progress = ref('')
const drafts = computed(() => rows.value.filter(r => r.state === 'draft'))
const selected = computed(() => drafts.value.filter(r => r.checked))
const ready = computed(() => selected.value.length && selected.value.every(r => r.targets.length && r.title.trim()))
const label = e => e.code + ' · ' + (e[locale.value] || e.zh || e.en || e.sr || '')
const candidateDevices = row => devices.value.filter(e => row.candidates?.includes(e.id))
const hasIssues = row => Object.keys(row.issues || {}).length > 0
function reviewed(row, field) {
  if (row.issues) delete row.issues[field]
  if (row.method === 'partial' && !hasIssues(row)) row.method = 'checked'
}
const kinds = ['manual', 'drawing', 'other']
const duplicate = r => r.targets.length && r.targets.every(id => r.existing.includes(id))
const accept = '.pdf,.docx,.doc,.xlsx,.xls,.txt,.png,.jpg,.jpeg,.webp,.dwg,.dxf,.zip'
let generation = 0
let loaded = false

async function refresh() {
  const current = ++generation
  busy.value = true
  try {
    const { data } = await api.get(base)
    if (current !== generation) return
    ai.value = false
    devices.value = data.equipment
    rows.value = data.rows
    loaded = true
  } finally { if (current === generation) busy.value = false }
}
function paste(e) {
  if (open.value && !busy.value && e.clipboardData?.files.length) {
    e.preventDefault()
    upload(e.clipboardData.files)
  }
}
watch(open, value => {
  if (value) {
    if (!loaded || !rows.value.some(r => r.state === 'draft')) refresh()
    document.addEventListener('paste', paste)
  } else document.removeEventListener('paste', paste)
})
watch(() => [auth.dept, auth.user?.id], () => {
  generation++
  loaded = busy.value = ai.value = open.value = false
  devices.value = []
  rows.value = []
  bulkTargets.value = []
  progress.value = instruction.value = bulkKind.value = ''
})
onUnmounted(() => { generation++; document.removeEventListener('paste', paste) })

async function each(items, action) {
  if (busy.value || !items.length) return
  const current = generation
  let failed = 0
  busy.value = true
  try {
    for (const [i, item] of items.entries()) {
      if (current !== generation) break
      progress.value = (i + 1) + ' / ' + items.length + ' · ' + (item.filename || item.name)
      try {
        const data = await action(item)
        if (current !== generation) return
        if (data?.token) {
          const old = rows.value.find(r => r.token === data.token)
          if (data.repeated) {
            ElMessage.info(t('review.repeated'))
            if (old) continue
          }
          if (old) Object.assign(old, data, { checked: false })
          else rows.value.unshift({ ...data, checked: !hasIssues(data) && !!data.targets.length && !duplicate(data) })
        } else if (data?.ok) rows.value = rows.value.filter(r => r.token !== item.token)
        else if (data?.targets) {
          Object.assign(item, data, { method: hasIssues(data) ? 'partial' : 'ai', reason: null })
          if (hasIssues(data)) item.checked = false
        }
      } catch { failed++ }
    }
  } finally {
    if (current === generation) {
      busy.value = false
      progress.value = ''
      if (failed) ElMessage.warning(t('review.failed', { n: failed }))
    }
  }
}
function upload(input) {
  if (busy.value || !devices.value.length) return
  const list = Array.from(input)
  const useAI = ai.value
  const useOCR = useAI && ocr.value
  const supported = list.filter(f => accept.split(',').some(ext => f.name.toLowerCase().endsWith(ext)))
  if (supported.length !== list.length) ElMessage.warning(t('docs.unsupported'))
  each(supported, async f => {
    const fd = new FormData()
    fd.append('file', f)
    fd.append('use_ai', String(useAI))
    fd.append('use_ocr', String(useOCR))
    return (await api.post(base + '/preview', fd, { timeout: 1800000 })).data
  })
}
function pick(e) {
  upload(e.target.files)
  e.target.value = ''
}
function apply() {
  for (const row of selected.value) {
    if (bulkTargets.value.length) {
      row.targets = [...bulkTargets.value]
      reviewed(row, 'targets')
    }
    if (bulkKind.value) {
      row.kind = bulkKind.value
      reviewed(row, 'kind')
    }
  }
}
const choice = ({ title, title_en, title_sr, kind, targets }) => ({ title, title_en, title_sr, kind, targets })
async function recognize(items) {
  const current = generation
  const useOCR = ocr.value
  const message = t('review.retryHint', { n: items.length }) + (useOCR ? ' ' + t('review.ocrPrivacy') : '')
  if (!await confirmBox(message, t('review.retry'), { danger: true }).catch(() => false)) return
  if (current !== generation || !ai.value) return
  await each(items, async row => (await api.post(base + '/' + row.token + '/recognize',
    { ocr: useOCR && supportsOCR(row) }, { timeout: 420000 })).data)
}
function revise() {
  const prompt = instruction.value.trim()
  each([...selected.value], async r => (await api.post(base + '/' + r.token + '/revise',
    { current: choice(r), instruction: prompt }, { timeout: 180000 })).data)
}
async function confirm() {
  const items = [...selected.value]
  const current = generation
  if (!ready.value || !await confirmBox(t('review.confirm', { n: items.length }), t('review.open'), { danger: true }).catch(() => false)) return
  if (current !== generation) return
  const batch = Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2, '0')).join('')
  await each(items, async r => (await api.post(base + '/' + r.token + '/confirm',
    { ...choice(r), confirm: true, batch }, { timeout: 1800000 })).data)
}
function batchRows(row) {
  return rows.value.filter(r => r.state === 'done' && r.batch && r.batch === row.batch)
}
async function remove(items) {
  const current = generation
  if (!await confirmBox(t('review.remove', { n: items.length }), t('review.open'), { danger: true }).catch(() => false)) return
  if (current !== generation) return
  await each(items, async r => (await api.delete(base + '/' + r.token)).data)
}
</script>

<template>
  <el-drawer v-model="open" data-enter="ctrl" :title="t('review.open')" size="min(1080px, 100%)" append-to-body>
    <div class="review" @dragover.prevent @drop.prevent="upload($event.dataTransfer.files)">
      <div class="drop">
        <strong>{{ t('review.drop') }}</strong>
        <p>{{ t('review.hint') }}</p>
        <input ref="files" hidden multiple type="file" :accept="accept" @change="pick">
        <input ref="folder" hidden multiple type="file" webkitdirectory @change="pick">
        <el-button type="primary" :disabled="busy || !devices.length" @click="files.click()">{{ t('review.files') }}</el-button>
        <el-button :disabled="busy || !devices.length" @click="folder.click()">{{ t('review.folder') }}</el-button>
      </div>
      <el-checkbox v-model="ai" :disabled="busy">{{ t('review.ai') }}</el-checkbox>
      <p class="note">{{ t('review.privacy') }}</p>
      <div v-if="ai" class="ocr">
        <el-checkbox v-model="ocr" :disabled="busy">{{ t('review.enableOCR') }}</el-checkbox>
        <p class="note">{{ t('review.ocrPrivacy') }}</p>
        <el-button v-if="drafts.length" :disabled="busy || !selected.length"
          @click="recognize([...selected])">{{ t('review.retry') }} ({{ selected.length }})</el-button>
      </div>
      <p v-if="!busy && !devices.length">{{ t('review.noEquipment') }}</p>
      <p v-if="progress" role="status">{{ progress }}</p>
      <div v-if="drafts.length" class="tools">
        <el-checkbox :model-value="selected.length === drafts.length" :disabled="busy"
          @change="value => drafts.forEach(r => r.checked = value)">{{ t('review.all') }}</el-checkbox>
        <el-select v-model="bulkTargets" multiple filterable collapse-tags :multiple-limit="30" :disabled="busy" :placeholder="t('review.device')">
          <el-option v-for="e in devices" :key="e.id" :label="label(e)" :value="e.id" />
        </el-select>
        <el-select v-model="bulkKind" clearable :disabled="busy" :placeholder="t('review.category')">
          <el-option v-for="k in kinds" :key="k" :label="t('docs.kind.' + k)" :value="k" />
        </el-select>
        <el-button :disabled="busy || !selected.length" @click="apply">{{ t('review.apply') }}</el-button>
      </div>
      <div v-if="ai && drafts.length" class="tools">
        <el-input v-model="instruction" maxlength="500" :disabled="busy" :placeholder="t('review.prompt')" />
        <el-button :disabled="busy || !selected.length || !instruction.trim()" @click="revise">{{ t('review.revise') }}</el-button>
      </div>
      <article v-for="r in rows" :key="r.token">
        <div class="filename">
          <el-checkbox v-if="r.state === 'draft'" v-model="r.checked" :disabled="busy" :aria-label="r.filename" />
          <b>{{ r.filename }}</b>
          <el-tag v-if="r.state === 'done'" type="success">{{ t('review.done', { n: r.created.length, d: r.existing.length }) }}</el-tag>
          <template v-else>
            <el-tag :type="hasIssues(r) ? 'warning' : r.method === 'ai' ? 'success' : 'info'">{{ t('review.' + (r.method === 'ai' ? 'classified' : r.reason || r.method)) }}</el-tag>
            <el-button v-if="ai" size="small" :disabled="busy" @click="recognize([r])">{{ t('review.retry') }}</el-button>
            <el-tag v-if="!r.targets.length" type="warning">{{ t('review.unmatched') }}</el-tag>
            <el-tag v-else-if="duplicate(r)" type="info">{{ t('review.duplicate') }}</el-tag>
          </template>
          <el-button v-if="r.state === 'done' && batchRows(r).length > 1 && batchRows(r)[0] === r"
            link type="danger" :disabled="busy" @click="remove(batchRows(r))">{{ t('review.undoBatch') }} ({{ batchRows(r).length }})</el-button>
          <el-button link type="danger" :disabled="busy" @click="remove([r])">{{ t(r.state === 'done' ? 'review.undo' : 'common.delete') }}</el-button>
        </div>
        <div v-if="r.reading && r.state === 'draft'" class="reading">
          <span>{{ t('review.reading.' + r.reading) }} · {{ t('review.chars', { n: r.characters }) }}</span>
          <span v-if="r.page_count"> · {{ t('docs.pages', { n: r.page_count }) }}</span>
          <details v-if="r.sample"><summary>{{ t('review.sample') }}</summary>{{ r.sample }}</details>
        </div>
        <div v-if="r.state === 'draft' && hasIssues(r)" class="issues">
          <div v-for="(issue, field) in r.issues" :key="field">
            {{ { title: 'ZH', title_en: 'EN', title_sr: 'SR' }[field] || '' }} {{ t('review.' + issue) }}
          </div>
        </div>
        <div v-if="r.state === 'draft' && !r.targets.length && r.candidates?.length" class="tools">
          <span>{{ t('review.suggested') }}</span>
          <el-button v-for="e in candidateDevices(r)" :key="e.id" plain size="small" :disabled="busy"
            @click="r.targets = [e.id]; reviewed(r, 'targets')">{{ label(e) }} {{ e.model }}</el-button>
        </div>
        <div class="fields">
          <div>
            <el-input v-for="(field, lang) in { ZH: 'title', EN: 'title_en', SR: 'title_sr' }" :key="field" class="lang-input"
              v-model="r[field]" @input="reviewed(r, field)" :disabled="busy || r.state === 'done'" :maxlength="field === 'title' ? 200 : 500">
              <template #prepend>{{ lang }}</template>
            </el-input>
          </div>
          <div>
            <el-select v-model="r.targets" @change="reviewed(r, 'targets')" multiple filterable :multiple-limit="30" :disabled="busy || r.state === 'done'" :placeholder="t('review.device')">
              <el-option v-for="e in devices" :key="e.id" :label="label(e)" :value="e.id" />
            </el-select>
            <el-select v-model="r.kind" @change="reviewed(r, 'kind')" :disabled="busy || r.state === 'done'">
              <el-option v-for="k in kinds" :key="k" :label="t('docs.kind.' + k)" :value="k" />
            </el-select>
          </div>
        </div>
      </article>
    </div>
    <template #footer>
      <div class="footer">
        <span>{{ t('review.count', { n: drafts.length, s: selected.length }) }}</span>
        <el-button :disabled="busy || !selected.length" @click="remove([...selected])">{{ t('common.delete') }}</el-button>
        <el-button type="primary" :disabled="busy || !ready" @click="confirm">{{ t('review.submit') }}</el-button>
      </div>
    </template>
  </el-drawer>
</template>

<style scoped>
.review { overflow-wrap:anywhere; }
.issues { color:var(--el-color-warning-dark-2); font-size:13px; margin:8px 0; }
.tools .el-button { white-space:normal; height:auto; max-width:100%; }
.ocr,.reading { font-size:13px; margin:8px 0; padding:10px; background:var(--el-fill-color-light); border-radius:6px; }
.reading summary { cursor:pointer; color:var(--el-color-primary); }
.reading details { white-space:pre-line; }
.drop { text-align:center; border:1px dashed var(--el-color-primary); background:var(--el-color-primary-light-9); padding:16px; border-radius:9px; }
.note,.drop p { font-size:13px; color:var(--el-text-color-regular); line-height:1.5; margin:4px 0 12px; }
.tools,.filename,.footer { display:flex; gap:10px; align-items:center; flex-wrap:wrap; }
.tools { margin-bottom:12px; }
.tools .el-select,.tools .el-input { flex:1 1 180px; }
article { border-top:1px solid var(--el-border-color); padding:12px 0; }
.filename b { flex:1 1 180px; }
.fields { display:grid; grid-template-columns:1.3fr 1fr; gap:12px; margin-top:8px; }
.fields > div { display:grid; align-content:start; gap:6px; min-width:0; }
.footer { justify-content:flex-end; }
@media(max-width:650px){.fields{grid-template-columns:1fr}}
</style>
