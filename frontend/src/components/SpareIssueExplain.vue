<script setup>
// 异常提醒里展开的「问题出在哪里」：展开时才查，写明对象现在的情况、差在哪里、去哪里改
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElTag } from 'element-plus'
import api from '../api'
import { localText } from '../i18n'
import { qty, spareName } from '../spareUi'

const props = defineProps({
  issue: { type: Object, required: true },
  problem: { type: String, default: '' }, source: { type: String, default: '' }, raw: { type: String, default: '' },
  canManage: Boolean, canUnlink: Boolean, busy: Boolean,
})
const emit = defineEmits(['edit-spare', 'edit-part', 'new-spare', 'no-spare', 'unlink', 'merge', 'resolve', 'recheck'])
const { t, te } = useI18n()
const x = (key, params) => t('spare.alert.explain.' + key, params || {})
const data = ref(null), failed = ref(false)
let alive = true

async function load() {
  failed.value = false
  try {
    const result = (await api.get(`/spares/issues/${props.issue.id}/explain`, { silent: true })).data
    if (alive) data.value = result
  } catch { if (alive) failed.value = true }
}
onMounted(load)
onUnmounted(() => { alive = false })

const type = computed(() => data.value?.type || '')
const spare = computed(() => data.value?.spare)
const item = computed(() => data.value?.part)
const manage = computed(() => props.canManage && data.value?.can_manage)
const open = computed(() => props.issue.status === 'open')
const machineText = e => [e.code, localText(e.name || {}, e.source_lang).text].filter(Boolean).join(' · ')
const partText = p => localText(p.name || {}).text
const maker = s => s.manufacturer || x('blank')
const stateType = s => ({ active: 'success', shared: 'primary', inactive: 'info', other_department: 'warning', missing: 'danger' }[s])
const gone = computed(() => data.value && ((type.value.startsWith('part.') && type.value !== 'part.duplicate' && !spare.value) ||
  (type.value.startsWith('equipment_part.') && !item.value) || (type.value === 'part.duplicate' && !data.value.spares.length)))
const invalid = computed(() => (data.value?.equipment || []).filter(e => !e.usable))

// 相近的一条差在哪里
function differences(c) {
  const out = []
  if (c.maker === 'different') out.push(x('makerDiffers'))
  if (c.maker === 'spare_blank') out.push(x('spareMakerBlank'))
  if (c.model_differs) out.push(x('modelDiffers'))
  return out
}
// 打开修改窗口时标红哪几栏、建议改成什么。没有建议值的写明怎样算改好：
// need 'filled' = 填了；'match' = 和 options（列出来的相近型号）里的某一个对上
function spareFixes(c, other, own) {
  const out = []
  if (c.model_differs) {
    out.push({ field: 'model', value: other.model, reason: x('reasonModelOther', { value: other.model }) })
    if (c.order_follows) out.push({ field: 'order_number', value: other.model, reason: x('reasonOrder') })
  }
  if (c.maker !== 'same') out.push({ field: 'manufacturer', value: other.manufacturer, reason: own.manufacturer
    ? x('reasonMakerOther', { value: other.manufacturer }) : x('reasonMakerBlank', { value: other.manufacturer }) })
  return out
}
function partFixes(c, other) {
  const out = []
  if (c.model_differs) out.push({ field: 'model', value: other.model, reason: x('reasonModelSpare', { value: other.model }) })
  if (c.maker !== 'same') out.push({ field: 'manufacturer', value: other.manufacturer || '', reason: other.manufacturer
    ? x('reasonMakerSpare', { value: other.manufacturer }) : x('reasonMakerSpareBlank') })
  return out
}
const editSpare = (id, fixes) => emit('edit-spare', { id, fixes })
const editPart = (p, fixes) => emit('edit-part', { equipment: p.equipment, partId: p.id, fixes })
const fixAll = () => editSpare(spare.value.id, [{ field: 'model', reason: x('reasonNoPart'), need: 'match', options: data.value.candidates.map(c => c.part) }])
const fixEquipment = () => editSpare(spare.value.id, [{ field: 'equipment', reason: x('reasonEquipment') }])
const fixMissing = () => editSpare(spare.value.id, data.value.missing.map(field => ({ field, reason: x('reasonMissing'), need: 'filled' })))
const fixPartModel = () => editPart(item.value, [{ field: 'model', ...(type.value === 'equipment_part.no_model' ? { reason: x('reasonPartModel'), need: 'filled' }
  : { reason: x('reasonNoSpare'), need: 'match', options: data.value.candidates.map(c => c.spare) }) }])
const newSpare = () => emit('new-spare', { name: item.value.name, model: item.value.model, manufacturer: item.value.manufacturer })

const FIELD = { name: 'name', model: 'model', manufacturer: 'manufacturer', order_number: 'orderNumber', unit: 'unit', quantity: 'onHand' }
function cell(row, i) {
  const s = data.value.spares[i]
  if (row.field === 'name') return spareName(s) || x('blank')
  if (row.field === 'manufacturer') return maker(s)
  if (row.field === 'unit') return t('spare.units.' + row.values[i])
  if (row.field === 'quantity') return qty(row.values[i])
  return row.values[i] || x('blank')
}
const originText = computed(() => {
  const module = props.issue.raw?.module
  if (props.issue.origin !== 'self_check') return t(props.issue.origin === 'import' ? 'spare.alert.kindImport' : 'spare.alert.kindManual')
  return x('selfCheck') + (module && te('spare.alert.modules.' + module) ? ' · ' + t('spare.alert.modules.' + module) : '')
})
</script>

<template>
  <div class="spare-explain">
    <p v-if="failed" class="sx-line">{{ x('failed') }} <el-button link type="primary" @click="load">{{ x('retry') }}</el-button></p>
    <p v-else-if="!data" class="sx-line sx-muted">{{ x('loading') }}</p>
    <template v-else>
      <p v-if="data.present === false && open" class="sx-gone">
        {{ x('fixedAlready') }}
        <el-button v-if="manage" size="small" type="primary" plain :disabled="busy" @click="emit('recheck')">{{ x('recheck') }}</el-button>
      </p>
      <p v-if="gone" class="sx-line">{{ x('objectGone') }}</p>

      <template v-else-if="type === 'part.no_part'">
        <p class="sx-line">{{ x('noPart') }}</p>
        <dl class="sx-facts">
          <dt>{{ x('thisSpare') }}</dt><dd>{{ spare.code }} · {{ spareName(spare) }}</dd>
          <dt>{{ t('spare.model') }}</dt><dd>{{ spare.model }}</dd>
          <template v-if="spare.order_number && spare.order_number !== spare.model"><dt>{{ t('spare.orderNumber') }}</dt><dd>{{ spare.order_number }}</dd></template>
          <dt>{{ t('spare.manufacturer') }}</dt><dd>{{ maker(spare) }}</dd>
        </dl>
      </template>
      <template v-else-if="type === 'part.equipment_mapping'"><p class="sx-line">{{ x('mapping') }}</p></template>
      <template v-else-if="type === 'part.missing_fields'">
        <p class="sx-line"><b>{{ spare.code }}<template v-if="spareName(spare)"> · {{ spareName(spare) }}</template></b></p>
        <p v-if="data.missing.length" class="sx-line">{{ x('missing', { fields: data.missing.map(f => t('spare.' + f)).join(' · ') }) }}</p>
      </template>
      <template v-else-if="type.startsWith('equipment_part.')">
        <p class="sx-line">{{ x(type === 'equipment_part.no_model' ? 'noModel' : 'noSpare') }}</p>
        <dl class="sx-facts">
          <dt>{{ x('machine') }}</dt><dd>{{ machineText(item.equipment) }}</dd>
          <dt>{{ x('component') }}</dt><dd>{{ partText(item) }}</dd>
          <dt>{{ t('spare.model') }}</dt><dd>{{ item.model || x('blank') }}</dd>
          <dt>{{ t('spare.manufacturer') }}</dt><dd>{{ item.manufacturer || x('blank') }}</dd>
        </dl>
      </template>

      <section v-if="!gone && data.equipment">
        <h4>{{ t('spare.equipment') }}</h4>
        <p v-if="!data.equipment.length" class="sx-line sx-muted">{{ x('noEquipment') }}</p>
        <ul class="sx-list">
          <li v-for="e in data.equipment" :key="e.id">
            <span>{{ e.code ? machineText(e) : x('unknownEquipment') }}</span>
            <el-tag v-for="s in e.states" :key="s" size="small" :type="stateType(s)">{{ x('states.' + s) }}</el-tag>
          </li>
        </ul>
      </section>

      <section v-if="!gone && data.candidates">
        <h4>{{ x(spare ? 'similarParts' : 'similarSpares') }}</h4>
        <p v-if="!data.candidates.length" class="sx-line sx-muted">{{ x('noSimilar') }}</p>
        <article v-for="c in data.candidates" :key="(c.part || c.spare).id" class="sx-near">
          <div class="sx-near-main">
            <b v-if="c.part">{{ machineText(c.part.equipment) }} → {{ partText(c.part) }}</b>
            <b v-else>{{ c.spare.code }} · {{ spareName(c.spare) }}</b>
            <div>{{ x('modelLabel') }}
              <span class="sx-model"><span v-for="(p, i) in (c.part ? c.compare.part_model : c.compare.spare_model)" :key="i" :class="{ 'sx-red': p.changed }">{{ p.text }}</span></span></div>
            <div v-if="c.compare.model_differs" class="sx-muted">{{ x('thisModel') }}
              <span class="sx-model"><span v-for="(p, i) in (c.part ? c.compare.spare_model : c.compare.part_model)" :key="i" :class="{ 'sx-red': p.changed }">{{ p.text }}</span></span></div>
            <div>{{ x('makerLabel') }} <span :class="{ 'sx-red': c.compare.maker !== 'same' }">{{ c.part ? c.part.manufacturer || x('blank') : maker(c.spare) }}</span></div>
            <div class="sx-tags"><el-tag v-for="d in differences(c.compare)" :key="d" size="small" type="danger">{{ d }}</el-tag></div>
          </div>
          <div v-if="open" class="sx-buttons">
            <template v-if="c.part">
              <el-button v-if="manage" size="small" @click="editSpare(spare.id, spareFixes(c.compare, c.part, spare))">{{ x('editSpare') }}</el-button>
              <el-button v-if="manage && c.part.can_manage" size="small" @click="editPart(c.part, partFixes(c.compare, spare))">{{ x('editPart') }}</el-button>
            </template>
            <template v-else>
              <el-button v-if="manage && item.can_manage" size="small" @click="editPart(item, partFixes(c.compare, c.spare))">{{ x('editPart') }}</el-button>
              <el-button v-if="manage" size="small" @click="editSpare(c.spare.id, spareFixes(c.compare, item, c.spare))">{{ x('editSpare') }}</el-button>
            </template>
          </div>
        </article>
      </section>

      <template v-if="type === 'part.duplicate' && !gone">
        <p class="sx-line">{{ x('duplicate') }}</p>
        <div class="sx-scroll"><table class="sx-pair">
          <thead><tr><th></th><th v-for="s in data.spares" :key="s.id">{{ s.code }}</th><th></th></tr></thead>
          <tbody><tr v-for="row in data.rows" :key="row.field">
            <th>{{ t('spare.' + FIELD[row.field]) }}</th>
            <td v-for="(s, i) in data.spares" :key="s.id" :class="{ 'sx-red': row.state === 'different' }">{{ cell(row, i) }}</td>
            <td><el-tag size="small" :type="{ same: 'success', different: 'danger', missing: 'info' }[row.state]">{{ x('compare.' + row.state) }}</el-tag></td>
          </tr></tbody>
        </table></div>
      </template>

      <template v-if="type === 'other'">
        <dl class="sx-facts">
          <dt>{{ t('spare.alert.problem') }}</dt><dd>{{ problem }}</dd>
          <template v-if="data.object">
            <dt>{{ x('object') }}</dt>
            <dd>{{ [x('objects.' + data.object.type), data.object.code, localText(data.object.name).text, data.object.location].filter(Boolean).join(' · ') }}</dd>
          </template>
          <template v-if="issue.spare"><dt>{{ t('spare.alert.relatedPart') }}</dt><dd>{{ issue.spare.code }} · {{ spareName(issue.spare) }}</dd></template>
          <template v-if="issue.equipment"><dt>{{ x('machine') }}</dt><dd>{{ machineText(issue.equipment) }}</dd></template>
          <dt>{{ t('spare.alert.source') }}</dt><dd>{{ [originText, source].filter(Boolean).join(' · ') }}</dd>
        </dl>
      </template>

      <div v-if="manage && open && !gone && type !== 'other'" class="sx-buttons sx-main">
        <template v-if="type === 'part.no_part'">
          <el-button size="small" type="primary" @click="fixAll">{{ x('editSpare') }}</el-button>
          <el-button v-if="canUnlink" size="small" @click="emit('unlink')">{{ t('spare.alert.unlink') }}</el-button>
        </template>
        <template v-else-if="type === 'part.equipment_mapping'">
          <el-button size="small" type="primary" @click="fixEquipment">{{ x('editEquipment') }}</el-button>
          <el-button v-if="canUnlink && invalid.length" size="small" @click="emit('unlink')">{{ t('spare.alert.unlink') }}</el-button>
        </template>
        <template v-else-if="type === 'part.missing_fields'">
          <el-button size="small" type="primary" @click="fixMissing">{{ x('editSpare') }}</el-button>
        </template>
        <template v-else-if="type === 'part.duplicate'">
          <el-button size="small" type="primary" @click="emit('merge')">{{ t('spare.merge.compare') }}</el-button>
          <el-button v-for="s in data.spares" :key="s.id" size="small" @click="editSpare(s.id, [])">{{ x('editCode', { code: s.code }) }}</el-button>
          <el-button size="small" @click="emit('resolve')">{{ x('notSame') }}</el-button>
        </template>
        <template v-else>
          <el-button v-if="item.can_manage" size="small" type="primary" @click="fixPartModel">{{ x(type === 'equipment_part.no_model' ? 'fillModel' : 'editPart') }}</el-button>
          <el-button v-if="type === 'equipment_part.no_spare'" size="small" @click="newSpare">{{ x('newSpare') }}</el-button>
          <el-button v-if="item.can_manage" size="small" :disabled="busy" @click="emit('no-spare', item)">{{ x('markNoSpare') }}</el-button>
        </template>
      </div>
    </template>
    <details v-if="raw" class="sx-raw"><summary>{{ t('spare.alert.original') }}</summary><pre>{{ raw }}</pre></details>
  </div>
</template>

<style scoped>
.spare-explain { padding: 12px 16px; background: var(--el-fill-color-lighter); border-radius: 6px; line-height: 1.6; font-size: 13px; color: var(--el-text-color-primary); overflow-wrap: anywhere; white-space: normal; }
.sx-line { margin: 0 0 8px; }
.sx-muted { color: var(--el-text-color-secondary); }
.sx-gone { margin: 0 0 10px; padding: 6px 10px; border-radius: 4px; background: var(--el-color-success-light-9); color: var(--ok-text); display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; }
.spare-explain h4 { margin: 12px 0 6px; font-size: 13px; }
.sx-facts { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 4px 14px; margin: 0; }
.sx-facts dt { color: var(--el-text-color-secondary); }
.sx-facts dd { margin: 0; }
.sx-list { margin: 0; padding: 0; list-style: none; }
.sx-list li { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; padding: 3px 0; }
.sx-near { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 8px 16px; padding: 8px 10px; margin-bottom: 6px; background: var(--el-bg-color); border: 1px solid var(--el-border-color-light); border-radius: 6px; }
.sx-near-main { flex: 1 1 260px; min-width: 0; }
.sx-model { font-family: Consolas, Menlo, monospace; white-space: pre-wrap; }
.sx-red { color: var(--el-color-danger); font-weight: 700; }
.sx-tags { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
.sx-buttons { display: flex; flex-wrap: wrap; gap: 8px; }
.sx-buttons .el-button { margin-left: 0; height: auto; min-height: 24px; white-space: normal; }
.sx-main { margin-top: 12px; }
.sx-scroll { overflow-x: auto; }
.sx-pair { border-collapse: collapse; background: var(--el-bg-color); min-width: min(560px, 100%); }
.sx-pair th, .sx-pair td { border: 1px solid var(--el-border-color-light); padding: 5px 10px; text-align: left; vertical-align: top; }
.sx-pair tbody th { font-weight: 500; color: var(--el-text-color-secondary); }
.sx-raw { color: var(--el-text-color-regular); margin-top: 12px; }
.sx-raw pre { white-space: pre-wrap; overflow-wrap: anywhere; max-height: 240px; overflow: auto; font-family: inherit; line-height: 1.5; }
.sx-raw summary { cursor: pointer; color: var(--el-color-primary); }
@media (max-width: 767px) { .spare-explain { padding: 10px; } .sx-facts { grid-template-columns: 1fr; gap: 0; } .sx-facts dd { margin-bottom: 6px; } }
</style>
