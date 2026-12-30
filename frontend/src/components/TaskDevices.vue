<script setup>
// 任务里的每台设备：检查结果（正常 / 问题已处理 / 问题待处理）、部件、故障类别，一台一块。
// 任务表单（TaskForm）和任务详情（TaskDetail）共用。行 = { equipment, result, part_id, part, fault_category, classify_source }。
// 第二行（部件 / 类别）始终占位，用不上时隐藏，点结果时布局不跳。
import { computed, reactive } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElOption, ElSelect, ElTag } from 'element-plus'
import api from '../api'
import { localText } from '../i18n'

const props = defineProps({
  rows: { type: Array, required: true },
  kind: { type: String, default: 'other' },
  readonly: { type: Boolean, default: false },
  // 车间的默认故障类别：设成「有问题」时类别还空着就预先选上（人能改）
  defaultCategory: { type: String, default: null },
})
// change(index, { result? , part_id?, fault_category? })：只给改了的字段
const emit = defineEmits(['change'])
const { t } = useI18n()

const RESULTS = [
  { key: 'normal', type: 'success' },
  { key: 'fixed', type: 'warning' },
  { key: 'pending', type: 'danger' },
]
const CATEGORIES = ['electrical', 'mechanical', 'hydraulic', 'lubrication', 'instrument', 'other']
const problem = (r) => r.result === 'fixed' || r.result === 'pending'
const categoryOk = (r) => props.kind === 'fault' || problem(r)
const partOk = (r) => props.kind === 'fault' || props.kind === 'maintenance' || problem(r) || r.part_id != null

// 部件按设备在打开下拉时才取，取过的记住
const parts = reactive({})
async function loadParts(id) {
  if (parts[id]) return
  parts[id] = []
  try {
    parts[id] = (await api.get(`/equipment/${id}/parts`, { silent: true })).data
  } catch { delete parts[id] }
}
function partOptions(r) {
  const list = (parts[r.equipment.id] || []).filter((p) => p.is_active || p.id === r.part_id)
  if (r.part_id != null && !list.some((p) => p.id === r.part_id)) list.push({ id: r.part_id, name: r.part || {} })
  return list
}

function setResult(i, key) {
  const r = props.rows[i]
  const result = r.result === key ? null : key
  const change = { result }
  if (props.defaultCategory && !r.fault_category && (result === 'fixed' || result === 'pending')) {
    change.fault_category = props.defaultCategory
  }
  emit('change', i, change)
}
const allNormalShown = computed(() => !props.readonly && props.rows.length > 1)
function allNormal() {
  props.rows.forEach((r, i) => { if (!r.result) emit('change', i, { result: 'normal' }) })
}
const eqText = (e) => `${e.code} ${localText(e.name, e.source_lang).text}`
</script>

<template>
  <div class="task-devices-list">
    <div v-if="allNormalShown" class="tdev-tools">
      <span class="muted small">{{ t('devres.hint') }}</span>
      <el-button size="small" @click="allNormal">✓ {{ t('devres.allNormal') }}</el-button>
    </div>
    <div v-for="(r, i) in rows" :key="r.equipment.id" class="tdev-row">
      <div class="tdev-line">
        <span class="tdev-name" :title="eqText(r.equipment)">⚙ {{ eqText(r.equipment) }}</span>
        <div v-if="!readonly" class="tdev-results" role="group" :aria-label="t('devres.title')">
          <el-button v-for="x in RESULTS" :key="x.key" size="small" :type="r.result === x.key ? x.type : ''"
                     :plain="r.result !== x.key" :aria-pressed="r.result === x.key"
                     :title="r.result === x.key ? t('devres.clear') : ''" @click="setResult(i, x.key)">
            {{ t('devres.' + x.key) }}
          </el-button>
        </div>
        <el-tag v-else-if="r.result" size="small" effect="plain"
                :type="RESULTS.find((x) => x.key === r.result).type">{{ t('devres.' + r.result) }}</el-tag>
      </div>
      <div v-if="!readonly" class="tdev-line tdev-detail">
        <el-select :model-value="r.part_id" :style="{ visibility: partOk(r) ? 'visible' : 'hidden' }"
                   clearable filterable size="small" :placeholder="t('parts.part')" :aria-label="t('parts.part')"
                   @visible-change="(open) => open && loadParts(r.equipment.id)"
                   @update:model-value="(v) => emit('change', i, { part_id: v ?? null })">
          <el-option v-for="p in partOptions(r)" :key="p.id" :value="p.id"
                     :label="localText(p.name).text + (p.model ? ` · ${p.model}` : '')" />
        </el-select>
        <el-select :model-value="r.fault_category" :style="{ visibility: categoryOk(r) ? 'visible' : 'hidden' }"
                   clearable size="small" :placeholder="t('parts.category')" :aria-label="t('parts.category')"
                   @update:model-value="(v) => emit('change', i, { fault_category: v ?? null })">
          <el-option v-for="k in CATEGORIES" :key="k" :value="k" :label="t('parts.categories.' + k)" />
        </el-select>
        <span class="tdev-ai">{{ r.classify_source === 'ai' && (r.part_id || r.fault_category) ? t('parts.ai') : '' }}</span>
      </div>
      <div v-else-if="r.part_id || r.fault_category" class="tdev-line muted small">
        <span v-if="r.part_id">{{ t('parts.part') }}: {{ localText(r.part || {}).text }}</span>
        <span v-if="r.fault_category">{{ t('parts.fault') }}: {{ t('parts.categories.' + r.fault_category) }}</span>
        <span v-if="r.classify_source === 'ai'">· {{ t('parts.ai') }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.task-devices-list { display: flex; flex-direction: column; gap: 6px; width: 100%; }
.tdev-tools { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.tdev-row { border: 1px solid var(--el-border-color-lighter); border-radius: 6px; padding: 6px 8px; display: flex; flex-direction: column; gap: 6px; }
.tdev-line { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; min-width: 0; }
.tdev-name { flex: 1 1 160px; min-width: 0; overflow-wrap: anywhere; line-height: 1.4; }
.tdev-results { display: flex; flex-wrap: wrap; gap: 4px; }
.tdev-results .el-button + .el-button { margin-left: 0; }
.tdev-detail .el-select { flex: 1 1 140px; min-width: 0; }
.tdev-ai { flex: 0 0 auto; min-width: 4.5em; font-size: 12px; color: var(--el-text-color-secondary); }
@media (max-width: 640px) {
  .tdev-results { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); width: 100%; }
  .tdev-results .el-button { height: auto; min-height: 28px; white-space: normal; line-height: 1.2; padding: 4px 6px; }
}
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; line-height: 1.4; }
</style>
