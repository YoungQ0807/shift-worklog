<script setup>
// 一张维修经验卡：现象 / 原因 / 处理 / 结果（docs/EXPERIENCE_DESIGN.md）。
// AI 起草的标「草稿」，班长确认后才算经验。line = 只占一行，点开才展开（以前的经验）。
import { computed, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'
import { ElButton, ElMessage, ElTag } from 'element-plus'
import api from '../api'
import { translateError } from '../apiErrors'
import { confirmBox } from '../confirm'
import { localText } from '../i18n'
import RepairCardEdit from './RepairCardEdit.vue'

const props = defineProps({
  card: { type: Object, required: true },
  line: { type: Boolean, default: false },
  link: { type: Boolean, default: true }, // 显示「任务 #12」
})
const emit = defineEmits(['update', 'open-task', 'stale'])
const { t, te, locale } = useI18n()
const FIELDS = ['phenomenon', 'cause', 'action', 'result']
const open = ref(!props.line)
const why = ref(false)
const editing = ref(false)
const saving = ref(false)
let alive = true
let staleLater = false
watch(editing, (v) => { if (!v && staleLater) { staleLater = false; emit('stale') } })
onUnmounted(() => { alive = false })

const show = (tri) => (tri ? localText(tri, props.card.source_lang).text : '')
const text = (f) => show(props.card.fields[f])
const day = computed(() => (props.card.done_at ? dayjs(props.card.done_at).format('YYYY-MM-DD') : ''))
const TYPE = { draft: 'warning', confirmed: 'success', dismissed: 'info', failed: 'danger', queued: 'primary' }
const label = computed(() => (props.card.status === 'draft' && props.card.reopened ? t('rcard.reopened') : t('rcard.st.' + props.card.status)))
const sources = computed(() => {
  const seen = new Map()
  for (const f of FIELDS) for (const e of props.card.evidence?.[f] || []) {
    const key = `${e.type}:${e.id ?? ''}`
    if (!seen.has(key)) seen.set(key, { ...e, key, fields: [] })
    seen.get(key).fields.push(t('rcard.' + f))
  }
  return [...seen.values()]
})
// 检查结果、故障类别给的是代码，其余是原来的文字
const CODES = { result: 'devres.', category: 'parts.categories.' }
const source = (e) => (CODES[e.type] && te(CODES[e.type] + e.text?.zh) ? t(CODES[e.type] + e.text.zh) : show(e.text))

async function send(method, path, body) {
  if (saving.value) return false
  saving.value = true
  try {
    const { data } = await api[method](`/experience-cards/${props.card.id}${path}`, { rev: props.card.rev, ...body }, { silent: true })
    emit('update', data)
    return true
  } catch (err) {
    ElMessage.error(translateError(err.response?.data?.detail || '', locale.value, t) || t('common.requestFailed'))
    // 别人改过、任务重开、权限没了：重新读。正在写的先留着，关掉编辑窗再读，免得写的东西没了
    if (alive && err.response?.status) { if (editing.value) staleLater = true; else emit('stale') }
    return false
  } finally {
    saving.value = false
  }
}
const act = (action, change = {}) => send('put', '', { action, lang: null, fields: null, ...change })
// 版本在弹出确认框之前取：等确认时列表刷新了，不能拿旧内容的决定去改新内容
async function dismiss() {
  const { rev } = props.card
  try { await confirmBox(t('rcard.dismissAsk'), { type: 'warning' }) } catch { return }
  act('dismiss', { rev })
}
async function redraft() {
  const { rev } = props.card
  try { if (props.card.edited) await confirmBox(t('rcard.redraftAsk'), { type: 'warning' }) } catch { return }
  send('post', '/redraft', { rev })
}
async function save({ action, ...change }) {
  if (await act(action, change)) editing.value = false
}
const filled = computed(() => FIELDS.some((f) => text(f)))
</script>

<template>
  <div class="rcard" :class="{ off: card.status === 'dismissed' }">
    <component :is="line ? 'button' : 'div'" :type="line ? 'button' : null" class="rcard-head" :aria-expanded="line ? open : null" @click="line && (open = !open)">
      <span v-if="line" class="rcard-arrow">{{ open ? '▾' : '▸' }}</span>
      <b>{{ card.equipment.code }}</b>
      <span class="rcard-day">{{ day }}<template v-if="card.part"> · {{ show(card.part) }}</template></span>
      <span v-if="line && !open" class="rcard-sum">{{ text('phenomenon') || text('cause') || text('action') }}</span>
      <el-tag v-if="!line" size="small" effect="plain" :type="TYPE[card.status]">{{ label }}</el-tag>
      <span v-if="card.status === 'confirmed' && open" class="rcard-by">{{ t('rcard.by', { name: $pn(card.confirmed_by_name) }) }}</span>
    </component>
    <template v-if="open">
      <p v-if="card.status === 'queued'" class="rcard-note wait">{{ t('rcard.queuedHint') }}</p>
      <p v-else-if="card.status === 'failed' && !filled" class="rcard-note">{{ t('rcard.failedHint') }}</p>
      <dl v-if="card.status !== 'queued' && (card.status !== 'failed' || filled)" class="rcard-body">
        <template v-for="f in FIELDS" :key="f">
          <dt>{{ t('rcard.' + f) }}</dt>
          <dd :class="{ none: !text(f) }">{{ text(f) || t('rcard.empty') }}</dd>
        </template>
      </dl>
      <ul v-if="why" class="rcard-why">
        <li v-for="e in sources" :key="e.key"><b>{{ e.fields.join(' / ') }}</b> ← {{ t('rcard.src.' + e.type) + (e.date ? ` ${e.date}` : '') + ': ' + source(e) }}</li>
      </ul>
      <div class="rcard-acts">
        <template v-if="card.can_confirm">
          <template v-if="card.status === 'draft' || card.status === 'failed'">
            <el-button size="small" type="primary" :disabled="saving || !filled" @click="act('confirm')">{{ t('rcard.confirm') }}</el-button>
            <el-button size="small" :disabled="saving" @click="editing = true">{{ t(filled ? 'rcard.edit' : 'rcard.write') }}</el-button>
            <el-button size="small" :disabled="saving" @click="redraft">{{ t('rcard.redraft') }}</el-button>
            <el-button size="small" :disabled="saving" @click="dismiss">{{ t('rcard.dismiss') }}</el-button>
          </template>
          <el-button v-else-if="card.status === 'confirmed'" size="small" :disabled="saving" @click="editing = true">{{ t('rcard.edit') }}</el-button>
          <el-button v-else-if="card.status === 'dismissed'" size="small" :disabled="saving" @click="act('restore')">{{ t('rcard.restore') }}</el-button>
        </template>
        <el-button v-if="sources.length" size="small" link type="primary" :aria-expanded="why" @click="why = !why">{{ t(why ? 'rcard.hideWhy' : 'rcard.why') }}</el-button>
        <el-button v-if="link && card.can_open" size="small" link type="primary" @click="emit('open-task', card.last_task_id)">{{ t('rcard.task', { n: card.last_task_id }) }}</el-button>
      </div>
    </template>
    <RepairCardEdit v-if="card.can_confirm || editing" v-model="editing" :card="card" :saving="saving" @save="save" />
  </div>
</template>

<style scoped>
.rcard { border: 1px solid var(--el-border-color-lighter); border-radius: 6px; padding: 8px 12px; margin-bottom: 8px; }
.rcard.off { opacity: .65; }
.rcard-head { display: flex; flex-wrap: wrap; gap: 4px 8px; align-items: center; width: 100%; min-height: 24px; padding: 0; border: 0; background: none; font: inherit; color: inherit; text-align: left; }
button.rcard-head { cursor: pointer; flex-wrap: nowrap; }
.rcard-arrow { color: var(--el-text-color-secondary); width: 12px; flex: none; }
.rcard-head b { overflow-wrap: anywhere; }
button.rcard-head b { flex: none; max-width: 40%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
button.rcard-head .rcard-day { flex: 0 1 auto; min-width: 72px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rcard-day, .rcard-by { color: var(--el-text-color-secondary); font-size: 12px; }
.rcard-sum { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 13px; }
.rcard-body { display: grid; grid-template-columns: max-content 1fr; gap: 4px 12px; margin: 8px 0; }
.rcard-body dt { color: var(--el-text-color-regular); font-weight: 600; font-size: 13px; }
.rcard-body dd { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; min-width: 0; }
.rcard-body dd.none { color: var(--el-text-color-placeholder); }
.rcard-note { color: var(--el-text-color-secondary); font-size: 13px; margin: 8px 0; }
.rcard-note.wait { min-height: 108px; }
.rcard-why { overflow-wrap: anywhere; margin: 0 0 8px; padding: 6px 10px 6px 24px; background: var(--el-fill-color-light); border-radius: 4px; font-size: 12px; color: var(--el-text-color-regular); max-height: 180px; overflow-y: auto; }
.rcard-acts { display: flex; flex-wrap: wrap; gap: 6px 8px; min-height: 24px; }
.rcard-acts .el-button { margin: 0; }
@media (max-width: 767px) { .rcard-body { grid-template-columns: 1fr; gap: 2px; } .rcard-body dd { margin-bottom: 6px; } }
</style>
