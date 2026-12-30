<script setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { localText } from '../i18n'
import { ElPopover } from 'element-plus'

defineProps({ count: Number, tasks: Array })
const emit = defineEmits(['open-task'])
const { t } = useI18n()
const popover = ref()
function openTask(id) {
  popover.value?.hide()
  emit('open-task', id)
}
</script>

<template>
  <div class="duty-leftovers">
    <el-popover v-if="count > 0" ref="popover" trigger="click" placement="bottom-start" :width="240">
      <template #reference>
        <button type="button" class="leftover-trigger">{{ t('duty.leftover', { n: count }) }}</button>
      </template>
      <button v-for="task in tasks" :key="task.id" type="button" class="leftover-task"
              @click="openTask(task.id)">
        <span v-if="task.is_lead" aria-hidden="true">★ </span>{{ localText(task.content, task.source_lang).text }}
      </button>
    </el-popover>
  </div>
</template>

<style scoped>
.duty-leftovers { min-height: 18px; }
.leftover-trigger, .leftover-task {
  border: 0; background: transparent; padding: 0; font: inherit; cursor: pointer; text-align: start;
}
.leftover-trigger { display: block; color: var(--alert-text); font-size: 12px; line-height: 18px; }
.leftover-task { display: block; color: var(--el-color-primary); font-size: 13px; padding: 4px; overflow-wrap: anywhere; }
.leftover-trigger:hover, .leftover-task:hover { text-decoration: underline; }
</style>
