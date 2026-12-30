<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElFormItem, ElInputNumber, ElOption, ElSelect } from 'element-plus'
import { isMaintenancePlan, planMode } from '../workPlanning'

const model = defineModel({ type: Object, required: true })
// modes：可选的安排（定期巡查只有 普通 / 预计工期）；durationHint：预计工期的说明换成调用方自己的
const props = defineProps({ started: Boolean, disabled: Boolean, modes: { type: Array, default: () => ['normal', 'duration', 'monthly'] }, durationHint: { type: String, default: '' } })
const { t } = useI18n()
const mode = computed({
  get: () => planMode(model.value),
  set: (value) => { model.value = { mode: value, days: model.value?.days ?? 30 } },
})
const days = computed({
  get: () => model.value?.days ?? 30,
  set: (value) => { model.value = { ...model.value, days: value } },
})
</script>

<template>
  <el-form-item :label="t('workPlan.label')" class="work-plan-fields">
    <div class="work-plan-controls">
      <el-select v-model="mode" :disabled="disabled" class="work-plan-select">
        <el-option v-for="value in props.modes" :key="value" :value="value"
                   :label="t('workPlan.modes.' + value)" :disabled="started && value === 'monthly' && mode !== value" />
      </el-select>
      <div v-if="mode === 'duration'" class="work-plan-days">
        <el-input-number v-model="days" :disabled="disabled" :min="1" :max="3650" :precision="0" :aria-label="t('workPlan.days')" />
        <span>{{ t('workPlan.days') }}</span>
      </div>
      <small class="work-plan-hint">
        {{ mode === 'duration' ? (durationHint || t('workPlan.durationHint')) : isMaintenancePlan(model) ? t('workPlan.waitHint') : t('workPlan.normalHint') }}
      </small>
    </div>
  </el-form-item>
</template>

<style scoped>
.work-plan-controls { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; width: 100%; }
.work-plan-select { width: 240px; max-width: 100%; }
.work-plan-days { display: flex; align-items: center; gap: 8px; }
.work-plan-hint { flex-basis: 100%; color: var(--el-text-color-secondary); line-height: 1.5; min-height: 42px; }
@media (max-width: 480px) { .work-plan-select { width: 100%; } }
</style>
