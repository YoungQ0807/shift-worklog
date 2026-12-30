<script setup>
// 设备关联 WinCC 测点（用户 2026-12-27，docs/LEARNING_DESIGN.md）：程序按设备编号给建议，人勾选、保存后才算。
// 分「已选」「全部测点」两页：勾选时行高不变，用途和部件只在「已选」里填。
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElCheckbox, ElDialog, ElInput, ElMessage, ElOption, ElRadioButton, ElRadioGroup, ElSelect, ElTag,
} from 'element-plus'
import api from '../api'
import { translateError } from '../apiErrors'
import { confirmBox } from '../confirm'
import { localText } from '../i18n'

const props = defineProps({ equipment: { type: Object, default: null } })
const open = defineModel({ type: Boolean })
const { t, locale } = useI18n()
const MAX = 200 // 一次最多画这么多行，再多就搜索
const LIMIT = 200 // 一台设备最多关联这么多点（和后端一致）
const ROLES = ['run', 'fault', 'other']
const data = ref(null)
const links = ref(new Map()) // 点 id → { part_id, role }
let drafts = new Map() // 取消勾选时留着填过的用途和部件，再勾回来不用重填
const view = ref('pick')
const q = ref('')
const loading = ref(false)
const saving = ref(false)
let saved = ''
let request = 0

const title = computed(() => (props.equipment
  ? `${t('epts.title')} · ${props.equipment.code} ${localText(props.equipment.name, props.equipment.source_lang).text}` : ''))
const items = computed(() => data.value?.items || [])
const pointName = (p) => p.name[locale.value] || p.alias || p.name.zh || p.name.en || p.name.sr || p.item_id
const partName = (p) => p.name[locale.value] || p.name.zh || p.name.sr || p.name.en
const text = (p) => [p.item_id, p.alias, p.name.zh, p.name.sr, p.name.en].join(' ').toLowerCase()
const found = computed(() => {
  const words = q.value.toLowerCase().split(/\s+/).filter(Boolean)
  return items.value.filter((p) => (view.value === 'pick' ? p.usable || p.linked || links.value.has(p.id) : links.value.has(p.id))
    && words.every((w) => text(p).includes(w)))
})
const shown = computed(() => found.value.slice(0, MAX))
const suggestions = computed(() => items.value.filter((p) => p.suggested && p.usable && !links.value.has(p.id)))
const state = () => JSON.stringify([...links.value].sort((a, b) => a[0] - b[0]).map(([id, l]) => [id, l.part_id, l.role]))
const dirty = computed(() => state() !== saved)

function fill(body) {
  data.value = body
  drafts = new Map()
  links.value = new Map(body.items.filter((p) => p.linked).map((p) => [p.id, { part_id: p.part_id, role: p.role }]))
  saved = state()
}
watch(open, async (v) => {
  const mine = ++request
  if (!v) return
  data.value = null
  links.value = new Map()
  saved = state()
  q.value = ''
  loading.value = true
  try {
    const r = await api.get(`/equipment/${props.equipment.id}/wincc-points`)
    if (mine !== request) return
    fill(r.data)
    view.value = links.value.size ? 'chosen' : 'pick'
  } catch { if (mine === request) open.value = false } finally {
    if (mine === request) loading.value = false
  }
})
function toggle(p, on) {
  if (on) {
    links.value.set(p.id, drafts.get(p.id) || { part_id: p.linked ? p.part_id : null, role: p.role })
  } else {
    drafts.set(p.id, { ...links.value.get(p.id) })
    links.value.delete(p.id)
  }
}
const full = computed(() => links.value.size >= LIMIT)
const addable = computed(() => Math.min(suggestions.value.length, LIMIT - links.value.size))
function addAll() {
  for (const p of suggestions.value.slice(0, addable.value)) toggle(p, true)
}
// 光标在下拉框里时 Ctrl + 回车会被它截走，先接住；下拉正开着就不管
function quickSave(e) {
  if (e.target.getAttribute?.('aria-expanded') === 'true') return
  e.stopPropagation()
  e.preventDefault()
  save()
}
// 停用的部件只有已经选着时才列出来
const partsFor = (id) => data.value.parts.filter((x) => x.is_active || x.id === links.value.get(id)?.part_id)

async function save() {
  if (!dirty.value || saving.value) return
  saving.value = true
  try {
    const body = { rev: data.value.rev, items: [...links.value].map(([point_id, l]) => ({ point_id, part_id: l.part_id || null, role: l.role })) }
    fill((await api.put(`/equipment/${props.equipment.id}/wincc-points`, body, { silent: true })).data)
    ElMessage.success(t('common.saved'))
    open.value = false
  } catch (err) {
    ElMessage.error(translateError(err.response?.data?.detail || '', locale.value, t) || t('common.requestFailed'))
  } finally {
    saving.value = false
  }
}
async function beforeClose(done) {
  if (saving.value) return
  if (dirty.value) {
    try { await confirmBox(t('epts.leave'), { type: 'warning' }) } catch { return }
  }
  done()
}
const cancel = () => beforeClose(() => { open.value = false })
</script>

<template>
  <el-dialog v-model="open" class="epts-dlg" data-enter="ctrl" :title="title" width="min(760px, 94vw)" top="6vh"
             append-to-body :close-on-click-modal="false" :before-close="beforeClose">
    <p class="epts-muted epts-hint">{{ t('epts.hint') }}</p>
    <div class="epts-bar">
      <el-radio-group v-model="view" size="small">
        <el-radio-button value="chosen">{{ t('epts.chosen', { n: links.size }) }}</el-radio-button>
        <el-radio-button value="pick">{{ t('epts.pick') }}</el-radio-button>
      </el-radio-group>
      <el-input v-model="q" class="epts-q" size="small" clearable :placeholder="t('epts.search')" />
    </div>
    <div class="epts-line">
      <template v-if="view === 'pick'">
        <el-button size="small" :disabled="!suggestions.length || full || saving" @click="addAll">{{ t('epts.addAll', { n: addable }) }}</el-button>
        <span v-if="full" class="epts-muted epts-full">{{ t('epts.full', { n: LIMIT }) }}</span>
      </template>
      <span v-else class="epts-muted">{{ t('epts.roleHint') }}</span>
    </div>
    <div v-loading="loading" class="epts-list" :key="view" @keydown.ctrl.enter.capture="quickSave">
      <template v-if="data">
        <div v-for="p in shown" :key="p.id" class="epts-row">
          <el-checkbox v-if="view === 'pick'" :model-value="links.has(p.id)" :disabled="saving || (full && !links.has(p.id))" class="epts-check" @change="(v) => toggle(p, v)">
            <span class="epts-name">{{ pointName(p) }}</span>
          </el-checkbox>
          <div v-else class="epts-name"><b>{{ pointName(p) }}</b></div>
          <div class="epts-muted epts-sub">
            <el-tag v-if="p.suggested" size="small" type="success">{{ t('epts.suggested') }}</el-tag>
            <el-tag v-if="!p.usable" size="small" type="info">{{ t('epts.off') }}</el-tag>
            {{ [`${p.source_name} · ${p.item_id}`, p.unit, p.others.length && t('epts.also', { c: p.others.join(', ') })].filter(Boolean).join(' · ') }}
          </div>
          <div v-if="view === 'chosen' && links.has(p.id)" class="epts-set">
            <el-select v-model="links.get(p.id).role" size="small" :disabled="saving" :aria-label="t('epts.role')" class="epts-sel">
              <el-option v-for="r in ROLES" :key="r" :value="r" :label="t('epts.' + r)" :disabled="r !== 'other' && p.kind !== 'bool'" />
            </el-select>
            <el-select v-model="links.get(p.id).part_id" size="small" :disabled="saving" clearable :placeholder="t('epts.part')" :aria-label="t('epts.part')" class="epts-sel">
              <el-option v-for="x in partsFor(p.id)" :key="x.id" :value="x.id" :label="partName(x)" />
            </el-select>
            <el-button size="small" link type="danger" :disabled="saving" @click="toggle(p, false)">{{ t('epts.remove') }}</el-button>
          </div>
        </div>
        <p v-if="!shown.length" class="epts-muted">{{ t(q ? 'epts.empty' : view === 'chosen' ? 'epts.none' : 'epts.nopts') }}</p>
        <p v-if="found.length > MAX" class="epts-muted">{{ t('epts.more', { n: MAX }) }}</p>
      </template>
    </div>
    <template #footer>
      <el-button @click="cancel">{{ t('common.cancel') }}</el-button>
      <el-button type="primary" :loading="saving" :disabled="!data || !dirty" @click="save">{{ t('common.save') }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.epts-muted { color: var(--el-text-color-secondary); font-size: 12px; line-height: 1.5; }
.epts-hint { margin: 0 0 8px; }
.epts-bar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.epts-q { flex: 1; min-width: 180px; }
.epts-line { min-height: 40px; display: flex; align-items: center; }
.epts-full { margin-left: 8px; }
.epts-list { height: min(48vh, 460px); overflow-y: auto; scrollbar-gutter: stable; border: 1px solid var(--el-border-color-lighter); border-radius: 4px; padding: 0 10px; }
.epts-row { padding: 6px 0; border-bottom: 1px solid var(--el-border-color-lighter); }
.epts-check { height: auto; min-height: 24px; white-space: normal; margin: 0; max-width: 100%; }
.epts-name { overflow-wrap: anywhere; line-height: 1.4; }
.epts-sub { overflow-wrap: anywhere; }
.epts-set { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-top: 4px; }
.epts-sel { width: 180px; }
@media (max-width: 767px) { .epts-line { min-height: 48px; } .epts-sel { width: 100%; } }
</style>
