<script setup>
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElAlert, ElButton, ElCheckbox, ElDialog, ElMessage } from 'element-plus'
import api from '../api'
import { useAuth } from '../stores/auth'
import { spareName, requireStockOnline, qty as fmt, visibleSpareNote } from '../spareUi'

const props = defineProps({ issue: Object })
const emit = defineEmits(['close', 'merged'])
const { t } = useI18n()
const auth = useAuth()
const plan = ref(null), accepted = ref(false), busy = ref(false), saving = ref(false)
const allowed = computed(() => auth.deptOk('spare.adjust') && auth.deptOk('spare.manage'))
let sequence = 0
const label = key => t('spare.merge.' + key)

async function inspect(keepId) {
  if (!props.issue || !requireStockOnline(t)) return
  const request = ++sequence
  busy.value = true
  accepted.value = false
  plan.value = null
  try {
    const { data } = await api.post('/spares/merge/preview', {issue_id:props.issue.id, keep_id:keepId})
    if (sequence === request) plan.value = data
  } catch (error) {
    if (sequence === request) emit('close')
  } finally {
    if (sequence === request) busy.value = false
  }
}
watch(() => props.issue, issue => {
  ++sequence
  plan.value = null
  if (issue) inspect(issue.raw.ids[0])
}, {immediate:true})

async function confirm() {
  const p = plan.value
  if (!p?.token || !accepted.value || !allowed.value || saving.value || !requireStockOnline(t)) return
  saving.value = true
  try {
    await api.post('/spares/merge/confirm', {issue_id:p.issue_id, keep_id:p.keep.id, token:p.token, confirm:true})
    ElMessage.success(t('spare.merge.done', {code:p.keep.code}))
    emit('merged')
  } catch (error) {
    accepted.value = false
    emit('close')
  } finally { saving.value = false }
}
</script>

<template>
  <el-dialog :model-value="!!issue" data-enter="cancel" :title="label('title')" width="min(900px,96vw)" append-to-body
             :close-on-click-modal="false" :show-close="!saving" :close-on-press-escape="!saving"
             @update:model-value="v => { if (!v) emit('close') }">
    <div v-loading="busy" class="preview">
      <template v-if="plan">
        <strong>{{ label(plan.basis) }}</strong>
        <div class="pair">
          <section v-for="side in ['keep', 'source']" :key="side" :class="side">
            <header>
              <strong>{{ label(side === 'keep' ? 'primary' : 'archive') }}</strong>
              <el-button v-if="side === 'source'" size="small" :disabled="saving" @click="inspect(plan.source.id)">{{label('keep')}}</el-button>
            </header>
            <h3>{{ plan[side].code }} · {{ spareName(plan[side]) }}</h3>
            <dl>
              <template v-for="[key, field] in [['model','model'], ['manufacturer','manufacturer'], ['orderNumber','order_number'], ['technicalParameters','technical_parameters'], ['minimum','minimum_qty']]" :key="key">
                <dt>{{ t('spare.' + key) }}</dt><dd>{{ plan[side][field] || '—' }}</dd>
              </template>
              <template v-if="plan[side].no_part_note"><dt>{{t('spare.noPartNote')}}</dt><dd>{{plan[side].no_part_note}}</dd></template>
              <dt>{{t('spare.note')}}</dt><dd>{{visibleSpareNote(plan[side].note,plan[side].source_lang) || '—'}}</dd>
              <dt>{{label('qty')}} / {{label('reserved')}}</dt>
              <dd>{{fmt(plan[side].quantity)}} / {{fmt(plan[side].reserved)}} {{t('spare.units.'+plan[side].unit)}}</dd>
              <dt>{{t('spare.equipment')}}</dt><dd>{{plan[side].equipment.join(', ') || '—'}}</dd>
              <template v-if="plan[side].aliases.length"><dt>{{label('aliases')}}</dt><dd>{{plan[side].aliases.join(', ')}}</dd></template>
            </dl>
          </section>
        </div>
        <el-alert v-for="reason in plan.blocked" :key="reason" type="error" :closable="false" :title="label('block_'+reason)" />
        <template v-if="!plan.blocked.length">
          <h4>{{label('result')}} · {{label('qty')}} {{fmt(plan.quantity)}} · {{label('reserved')}} {{fmt(plan.reserved)}}</h4>
          <div v-if="plan.locations.length" class="scroll">
            <table>
              <thead><tr><th>{{label('location')}}</th><th>{{plan.keep.code}}</th><th>{{plan.source.code}}</th><th>{{label('result')}}</th><th>{{label('reserved')}}</th></tr></thead>
              <tbody><tr v-for="b in plan.locations" :key="b.location"><td>{{b.location}}</td><td>{{fmt(b.keep)}}</td><td>{{fmt(b.source)}}</td><td><b>{{fmt(b.total)}}</b></td><td>{{fmt(b.reserved)}}</td></tr></tbody>
            </table>
          </div>
          <p>{{t('spare.equipment')}} · {{plan.equipment.join(', ') || '—'}}</p>
          <p>{{t('spare.merge.history', {movements:plan.movements, usages:plan.usages})}}</p>
          <el-alert type="warning" :closable="false" :title="label('policy')" />
          <el-checkbox v-if="allowed" v-model="accepted" :disabled="saving">
            {{t('spare.merge.confirm', {keep:plan.keep.code, source:plan.source.code})}}
          </el-checkbox>
          <p v-else>{{label('noPermission')}}</p>
        </template>
        <small>{{label('different')}}</small>
      </template>
    </div>
    <template #footer>
      <el-button :disabled="saving" @click="emit('close')">{{ t('common.cancel') }}</el-button>
      <el-button v-if="allowed" type="primary" :disabled="!accepted || busy || !plan?.token" :loading="saving" @click="confirm">{{label('apply')}}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.preview{min-height:100px;overflow-wrap:anywhere}
.pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:12px 0}
section{padding:14px;border:1px solid var(--el-border-color);border-radius:6px}
.keep{border-color:var(--el-color-primary);background:var(--el-color-primary-light-9)}
header{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;min-height:26px}
h3,h4,p{margin:10px 0}
dl{display:grid;grid-template-columns:34% 1fr;gap:6px;margin-bottom:0}
dt,small{color:var(--el-text-color-regular)}
dd{white-space:pre-wrap;margin:0}
.scroll{overflow:auto}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{text-align:right;padding:6px;border-bottom:1px solid var(--el-border-color)}
th:first-child,td:first-child{text-align:left}
.el-checkbox{display:flex;white-space:normal;height:auto;margin:14px 0}
@media(max-width:620px){.pair{grid-template-columns:1fr}}
</style>
