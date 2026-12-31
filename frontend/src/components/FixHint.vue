<script setup>
// 从「问题出在哪里」打开修改窗口时，写在要改的那一栏下面：为什么要改，和「改成「…」」（只填进去，不保存）。
// ok：填的内容已经对上，提示隐藏但留着位置，页面不跳；改回错的会重新出现
import { useI18n } from 'vue-i18n'
import { ElButton } from 'element-plus'

defineProps({ fix: { type: Object, default: null }, ok: Boolean })
const emit = defineEmits(['apply'])
const { t } = useI18n()
</script>

<template>
  <div v-if="fix" class="fix-hint" :class="{ 'is-ok': ok }">
    <span>{{ fix.reason }}</span>
    <el-button v-if="fix.value !== undefined" size="small" type="primary" plain @click="emit('apply', fix.value)">
      {{ fix.value ? t('spare.alert.explain.changeTo', { value: fix.value }) : t('spare.alert.explain.clearField') }}
    </el-button>
  </div>
</template>

<style scoped>
.fix-hint { width: 100%; margin-top: 6px; padding: 6px 10px; border-radius: 4px; background: var(--el-color-danger-light-9); color: var(--el-color-danger); font-size: 13px; line-height: 1.6; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; }
.fix-hint .el-button { height: auto; min-height: 24px; white-space: normal; text-align: left; overflow-wrap: anywhere; }
.fix-hint.is-ok { visibility: hidden; }
</style>
