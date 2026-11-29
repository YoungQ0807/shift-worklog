<script setup>
// 选「日期 + 时间」：
// - 手机（触屏）：手机自带的选择器（<input type="datetime-local">，点了弹系统的日历和表盘，不弹键盘）+「现在」按钮
//   （以前 Element Plus 的选择框在手机上一点就弹键盘，键盘挡住时间滚轮滑不动；用户 2026-11-29 试过演示页选的这种）
// - 电脑：原样用 Element Plus 的 el-date-picker（用户要求电脑页面先不改）
// v-model 的值和原来一样：给了 valueFormat 就是那个格式的字符串，没给就是 Date
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'

defineOptions({ inheritAttrs: false })
const props = defineProps({
  modelValue: { type: [String, Date, Number], default: null },
  valueFormat: { type: String, default: '' },
  format: { type: String, default: 'YYYY-MM-DD HH:mm' }, // 只用在电脑上
  placeholder: { type: String, default: '' },
  disabledDate: { type: Function, default: undefined }, // 电脑上的日历用；手机上用下面的 min / max
  min: { type: [String, Date], default: null }, // 手机上能选的最早 / 最晚时间
  max: { type: [String, Date], default: null },
  disabled: { type: Boolean, default: false },
  clearable: { type: Boolean, default: true }, // 和 el-date-picker 默认一样（电脑上不变）
  size: { type: String, default: 'default' },
  showNow: { type: Boolean, default: true }, // 手机上的「现在」按钮（预订只能选将来的时间，不给）
})
const emit = defineEmits(['update:modelValue'])
const { t } = useI18n()

// 触屏设备（手机、平板）用手机自带的选择器；有鼠标的电脑照旧
const mobile = typeof window !== 'undefined' && !!window.matchMedia?.('(pointer: coarse)').matches

const LOCAL = 'YYYY-MM-DDTHH:mm'
const local = computed(() => (props.modelValue ? dayjs(props.modelValue).format(LOCAL) : ''))
const minAttr = computed(() => (props.min ? dayjs(props.min).format(LOCAL) : undefined))
const maxAttr = computed(() => (props.max ? dayjs(props.max).format(LOCAL) : undefined))
const out = (d) => (props.valueFormat ? d.format(props.valueFormat) : d.toDate())

function onNative(e) {
  const v = e.target.value
  if (!v) { emit('update:modelValue', null); return }
  const d = dayjs(v)
  if (d.isValid()) emit('update:modelValue', out(d))
}
function setNow() {
  emit('update:modelValue', out(dayjs().second(0)))
}
</script>

<template>
  <div v-if="mobile" :class="['dtf-mobile', `dtf-${size}`, $attrs.class]"><!-- 手机上不用页面给的固定宽度：带「现在」按钮要占满一行 -->
    <span class="dtf-box">
      <input class="dtf-input" type="datetime-local" :value="local" :min="minAttr" :max="maxAttr" :disabled="disabled"
             :aria-label="placeholder || undefined" @change="onNative" />
      <span v-if="!local && placeholder" class="dtf-ph">{{ placeholder }}</span>
      <button v-if="clearable && local && !disabled" type="button" class="dtf-clear" aria-label="×" @click="emit('update:modelValue', null)">×</button>
    </span>
    <button v-if="showNow && !disabled" type="button" class="dtf-now" @click="setNow">{{ t('shift.now') }}</button>
  </div>
  <el-date-picker v-else v-bind="$attrs" :model-value="modelValue" type="datetime" :value-format="valueFormat || undefined"
                  :format="format" :placeholder="placeholder || undefined" :disabled-date="disabledDate" :disabled="disabled"
                  :clearable="clearable" :size="size" @update:model-value="(v) => emit('update:modelValue', v)" />
</template>

<style scoped>
.dtf-mobile { display: flex; align-items: stretch; gap: 6px; width: 100%; max-width: 100%; }
.dtf-box { position: relative; flex: 1; min-width: 0; display: flex; }
.dtf-input { flex: 1; min-width: 0; width: 100%; height: 36px; padding: 0 30px 0 10px; font: inherit; font-size: 15px; color: var(--el-text-color-regular, #606266);
  background: var(--el-fill-color-blank, #fff); border: 1px solid var(--el-border-color, #dcdfe6); border-radius: 4px; }
.dtf-small .dtf-input { height: 28px; font-size: 13px; }
.dtf-input:focus { outline: none; border-color: var(--el-color-primary, #409eff); }
.dtf-input:disabled { background: var(--el-disabled-bg-color, #f5f7fa); color: var(--el-disabled-text-color, #a8abb2); }
/* 空的时候系统框里是「年 / 月 / 日 --:--」，盖一层说明文字（点它照样打开选择器） */
.dtf-ph { position: absolute; left: 1px; top: 1px; bottom: 1px; right: 30px; display: flex; align-items: center; padding-left: 10px;
  color: var(--el-text-color-placeholder, #a8abb2); font-size: 14px; pointer-events: none; background: var(--el-fill-color-blank, #fff);
  border-radius: 4px 0 0 4px; white-space: nowrap; overflow: hidden; }
.dtf-clear { position: absolute; right: 2px; top: 2px; bottom: 2px; width: 26px; border: 0; background: none;
  color: var(--el-text-color-placeholder, #a8abb2); font-size: 18px; cursor: pointer; }
.dtf-now { flex: none; min-width: 56px; padding: 0 12px; font: inherit; font-size: 14px; border-radius: 4px; cursor: pointer;
  color: var(--el-color-primary, #409eff); background: var(--el-color-primary-light-9, #ecf5ff); border: 1px solid var(--el-color-primary-light-5, #a0cfff); }
</style>
