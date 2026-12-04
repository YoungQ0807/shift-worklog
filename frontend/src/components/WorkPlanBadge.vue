<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElTag } from 'element-plus'
import { workPlanText } from '../workPlanning'

const props = defineProps({ plan: { type: Object, default: null } })
const { t } = useI18n()
const text = computed(() => props.plan && props.plan.mode !== 'normal' ? workPlanText(props.plan, t) : '')
</script>

<template>
  <el-tag v-if="text" class="work-plan-badge" type="primary" effect="plain" size="small">{{ text }}</el-tag>
</template>

<style scoped>
.work-plan-badge { max-width: 100%; height: auto; min-height: 24px; white-space: normal; line-height: 1.5; padding: 2px 6px; }
</style>
