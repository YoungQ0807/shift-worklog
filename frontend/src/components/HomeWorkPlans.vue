<script setup>
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElCollapse, ElCollapseItem } from 'element-plus'
import api from '../api'
import { useAuth } from '../stores/auth'
import TaskCard from './TaskCard.vue'

const emit = defineEmits(['open-task'])
const { t } = useI18n()
const auth = useAuth()
const plans = ref({ active: [], waiting: [] })
const expanded = ref(['plans'])
async function load() {
  try { plans.value = (await api.get('/work-planning/reminders', { silent: true })).data } catch { /* Keep the last list when offline. */ }
}
onMounted(load)
watch(() => auth.dept, load)
defineExpose({ load })
</script>

<template>
  <el-collapse v-if="plans.active.length || plans.waiting.length" v-model="expanded" class="home-work-plans">
    <el-collapse-item name="plans">
      <template #title>
        <span class="hwp-title">{{ t('workPlan.homeTitle') }} · {{ t('workPlan.activeCount', { n: plans.active.length }) }}</span>
      </template>
      <div class="hwp-hint">{{ t('workPlan.homeHint') }}</div>
      <router-link v-if="plans.waiting.length" :to="{ name: 'projects', query: { tab: 'maintenance' } }" class="hwp-waiting">
        {{ t('workPlan.waitingCount', { n: plans.waiting.length }) }} →
      </router-link>
      <div class="hwp-list">
        <TaskCard v-for="task in plans.active" :key="task.id" :task="task" @click="emit('open-task', task.id)" />
      </div>
    </el-collapse-item>
  </el-collapse>
</template>

<style scoped>
.home-work-plans { border: 1px solid #c6e2ff; border-radius: 8px; padding: 0 12px; margin: 10px 0 14px; background: #f2f8ff; }
.home-work-plans :deep(.el-collapse-item__header), .home-work-plans :deep(.el-collapse-item__wrap) { background: transparent; }
.hwp-title { color: #337ecc; font-weight: 600; line-height: 1.5; padding: 8px 0; }
.hwp-hint { color: #606266; line-height: 1.5; margin-bottom: 8px; }
.hwp-waiting { display: inline-block; color: #337ecc; margin-bottom: 10px; text-decoration: none; }
.hwp-list { display: flex; flex-direction: column; gap: 8px; max-height: 50vh; overflow: auto; }
</style>
