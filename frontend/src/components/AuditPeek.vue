<script setup>
import { ElDescriptions, ElDescriptionsItem, ElDrawer } from 'element-plus'
// 从操作记录打开设备 / 备件：只看，不能改。按它所属的单位查，不改变当前单位
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import api from '../api'
import { isNarrow } from '../format'
import { localText } from '../i18n'
import { qty, spareEquipmentLabel } from '../spareUi'

const props = defineProps({ target: { type: Object, required: true } }) // { type: 'equipment' | 'spare', id, department_id, department }
const open = defineModel({ type: Boolean })
const { t } = useI18n()
const item = ref(null)
const loading = ref(false)
let seq = 0
watch(() => [open.value, props.target.id], async ([on]) => {
  const current = ++seq
  if (!on) return
  item.value = null
  loading.value = true
  const { type, id, department_id } = props.target
  try {
    const { data } = await api.get(type === 'spare' ? `/spares/${id}` : `/equipment/${id}`,
      department_id ? { headers: { 'X-Department': String(department_id) } } : {})
    if (current === seq) item.value = data
  } catch { if (current === seq) open.value = false } finally {
    if (current === seq) loading.value = false
  }
})
const tri = (o, k) => localText(o[k] && typeof o[k] === 'object' ? o[k] : { zh: o[k + '_zh'], sr: o[k + '_sr'], en: o[k + '_en'] }).text
const rows = computed(() => {
  const x = item.value
  if (!x) return []
  const list = props.target.type === 'spare'
    ? [['spare.model', x.model], ['spare.manufacturer', x.manufacturer], ['spare.orderNumber', x.order_number], ['spare.technicalParameters', x.technical_parameters],
        ['spare.onHand', qty(x.quantity)], ['spare.reserved', qty(x.reserved_qty)], ['spare.available', qty(x.available_qty)],
        ['spare.location', x.balances?.map((b) => `${b.location}: ${qty(b.quantity)}`).join('\n')],
        ['spare.equipment', x.equipment?.map(spareEquipmentLabel).join('\n')]]
    : [['log.field.model', x.model], ['log.ui.dept', props.target.department], ['log.field.is_active', t(x.is_active ? 'common.yes' : 'common.no')], ['log.field.note', tri(x, 'note')]]
  return list.map(([k, v]) => ({ label: t(k), value: v || '—' }))
})
const title = computed(() => (item.value ? `${item.value.code} · ${tri(item.value, 'name')}` : ''))
</script>

<template>
  <el-drawer v-model="open" :title="title" :size="isNarrow() ? '100%' : '520px'" append-to-body>
    <div v-loading="loading" class="ap-body">
      <img v-if="item?.photo_url" :src="item.photo_url" :alt="title" class="ap-photo">
      <el-descriptions v-if="item" :column="1" border>
        <el-descriptions-item v-for="r in rows" :key="r.label" :label="r.label"><div class="ap-val">{{ r.value }}</div></el-descriptions-item>
      </el-descriptions>
    </div>
  </el-drawer>
</template>

<style scoped>
.ap-body { min-height: 160px; }
.ap-photo { max-width: 100%; max-height: 260px; border-radius: 8px; margin-bottom: 12px; }
.ap-val { white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
