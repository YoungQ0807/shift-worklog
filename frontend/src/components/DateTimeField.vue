<script setup>
import { ElDatePicker } from 'element-plus'
// 选「日期 + 时间」：
// - 手机（触屏）：手机自带的选择器（<input type="datetime-local">，点了弹系统的日历和表盘，不弹键盘）+「现在」按钮
//   （以前 Element Plus 的选择框在手机上一点就弹键盘，键盘挡住时间滚轮滑不动；用户 2026-11-29 试过演示页选的这种）
// - 电脑：原样用 Element Plus 的 el-date-picker（用户要求电脑页面先不改），另外能「只打数字」：11300810 → 11-30 08:10
//   （dtParse.js；打字时框下面显示会认成什么，回车或离开框就填上；不是这种写法的照旧交给 Element 自己认）
// v-model 的值和原来一样：给了 valueFormat 就是那个格式的字符串，没给就是 Date
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'
import { parseQuick, shapeDayFirst } from '../dtParse'

defineOptions({ inheritAttrs: false })
const props = defineProps({
  modelValue: { type: [String, Date, Number], default: null },
  valueFormat: { type: String, default: '' },
  format: { type: String, default: 'YYYY-MM-DD HH:mm' }, // 只用在电脑上
  placeholder: { type: String, default: '' },
  disabledDate: { type: Function, default: undefined }, // 电脑上的日历用；手机上用下面的 min / max
  min: { type: [String, Date], default: null }, // 能选的最早 / 最晚时间：手机上交给系统选择器，电脑上日历里超出的日子变灰、
  max: { type: [String, Date], default: null }, // 选了或打了超出的时间不接受（框下面提示「这个时间不能选」）；'now' = 检查那一刻的现在
  disabled: { type: Boolean, default: false },
  clearable: { type: Boolean, default: true }, // 和 el-date-picker 默认一样（电脑上不变）
  size: { type: String, default: 'default' },
  showNow: { type: Boolean, default: true }, // 手机上的「现在」按钮（预订只能选将来的时间，不给）
})
const emit = defineEmits(['update:modelValue'])
const { t, locale } = useI18n()

// 触屏设备（手机、平板）用手机自带的选择器；有鼠标的电脑照旧
const mobile = typeof window !== 'undefined' && !!window.matchMedia?.('(pointer: coarse)').matches

const LOCAL = 'YYYY-MM-DDTHH:mm'
const local = computed(() => (props.modelValue ? dayjs(props.modelValue).format(LOCAL) : ''))
// 'now' 每次用的时候现取（表单开着几分钟后再选「现在」也不会被当成超出）
const at = (v) => (v === 'now' ? dayjs() : v ? dayjs(v) : null)
const minAttr = computed(() => (props.min ? at(props.min).format(LOCAL) : undefined))
const maxAttr = () => (props.max ? at(props.max).format(LOCAL) : undefined)
const out = (d) => (props.valueFormat ? d.format(props.valueFormat) : d.toDate())

// 超出 min / max（按分钟比，选择器只到分钟）
const outOfRange = (d) => (props.min && d.isBefore(at(props.min).second(0).millisecond(0)))
  || (props.max && d.second(0).millisecond(0).isAfter(at(props.max)))

function onNative(e) {
  const v = e.target.value
  if (!v) { emit('update:modelValue', null); return }
  const d = dayjs(v)
  if (!d.isValid()) return
  if (outOfRange(d)) { e.target.value = local.value; return } // 有的手机不管 min / max，选了照样能填
  emit('update:modelValue', out(d))
}
function setNow() {
  emit('update:modelValue', out(dayjs().second(0)))
}

// ---------- 电脑：数字快速输入 ----------
const picker = ref(null)
const hint = ref('') // 框下面的小字：会认成什么 / 没看懂
const hintErr = ref(false)
// 塞语习惯「日.月.」；但打的和框里显示的格式一样（例如把「12-09 00:00」改成「12-09 00:01」）就按显示的顺序认，
// 否则塞语界面改个分钟月、日就对调了（用户 2026-12-10）
const quick = (text) => parseQuick(text, { dayFirst: shapeDayFirst(props.format, text) ?? locale.value === 'sr' })
const isInput = (e) => e.target?.tagName === 'INPUT'
// 电脑日历：页面给的 disabledDate，再加上 min / max 以外的日子
const deskDisabled = computed(() => {
  if (!props.min && !props.max) return props.disabledDate
  return (date) => (props.disabledDate?.(date))
    || (props.min && dayjs(date).endOf('day').isBefore(at(props.min)))
    || (props.max && dayjs(date).startOf('day').isAfter(at(props.max)))
})
function notAllowed() {
  hintErr.value = true
  hint.value = t('dtf.notAllowed')
}
// 日历里选的：同一天里超出的钟点（例如 max = 现在，选了今天晚上）也不接受
function onPicked(v) {
  if (v && outOfRange(dayjs(v))) { notAllowed(); return }
  hint.value = ''
  emit('update:modelValue', v)
}
function onTyping(e) {
  if (!isInput(e)) return
  const r = quick(e.target.value)
  hintErr.value = false
  hint.value = r?.date ? `→ ${r.date.format('YYYY-MM-DD HH:mm')}` : ''
}
// 回车 / 离开框：是快速写法就自己填，不让 Element 再去按它的格式认（认不出会把字清掉）
function tryApply(e) {
  if (!isInput(e)) return
  const r = quick(e.target.value)
  if (!r) return
  e.stopPropagation()
  if (r.error) {
    hintErr.value = true
    hint.value = t('dtf.bad')
    return
  }
  if (deskDisabled.value?.(r.date.toDate()) || outOfRange(r.date)) { notAllowed(); return }
  hint.value = ''
  emit('update:modelValue', out(r.date.second(0)))
  picker.value?.handleClose?.()
}
const onKeydown = (e) => { if (e.key === 'Enter') tryApply(e) }
</script>

<template>
  <div v-if="mobile" :class="['dtf-mobile', `dtf-${size}`, $attrs.class]"><!-- 手机上不用页面给的固定宽度：带「现在」按钮要占满一行 -->
    <span class="dtf-box">
      <input class="dtf-input" type="datetime-local" :value="local" :min="minAttr" :max="maxAttr()" :disabled="disabled"
             :aria-label="placeholder || undefined" @change="onNative" />
      <span v-if="!local && placeholder" class="dtf-ph">{{ placeholder }}</span>
      <button v-if="clearable && local && !disabled" type="button" class="dtf-clear" aria-label="×" @click="emit('update:modelValue', null)">×</button>
    </span>
    <button v-if="showNow && !disabled" type="button" class="dtf-now" @click="setNow">{{ t('shift.now') }}</button>
  </div>
  <span v-else :class="['dtf-desk', $attrs.class]" :style="$attrs.style"
        @input.capture="onTyping" @keydown.capture="onKeydown" @change.capture="tryApply">
    <el-date-picker ref="picker" :model-value="modelValue" type="datetime" :value-format="valueFormat || undefined"
                    :format="format" :placeholder="placeholder || undefined" :disabled-date="deskDisabled" :disabled="disabled"
                    :clearable="clearable" :size="size" :style="$attrs.style ? { width: '100%' } : undefined"
                    @update:model-value="onPicked" />
    <!-- 浮在框下面（表单项本来留着的提示位置），出现 / 消失不挤动别的东西 -->
    <span v-if="hint" :class="['dtf-hint', { err: hintErr }]">{{ hint }}</span>
  </span>
</template>

<style scoped>
.dtf-desk { position: relative; display: inline-flex; vertical-align: middle; }
.dtf-hint { position: absolute; left: 0; top: 100%; margin-top: 1px; font-size: 12px; line-height: 16px; color: var(--el-color-primary);
  white-space: nowrap; pointer-events: none; z-index: 1; }
.dtf-hint.err { color: var(--el-color-danger); }
.dtf-mobile { display: flex; align-items: stretch; gap: 6px; width: 100%; max-width: 100%; }
.dtf-box { position: relative; flex: 1; min-width: 0; display: flex; }
.dtf-input { flex: 1; min-width: 0; width: 100%; height: 36px; padding: 0 30px 0 10px; font: inherit; font-size: 15px; color: var(--el-text-color-regular);
  background: var(--el-fill-color-blank); border: 1px solid var(--el-border-color); border-radius: 4px; }
.dtf-small .dtf-input { height: 28px; font-size: 13px; }
.dtf-input:focus { outline: none; border-color: var(--el-color-primary); }
.dtf-input:disabled { background: var(--el-disabled-bg-color); color: var(--el-disabled-text-color); }
/* 空的时候系统框里是「年 / 月 / 日 --:--」，盖一层说明文字（点它照样打开选择器） */
.dtf-ph { position: absolute; left: 1px; top: 1px; bottom: 1px; right: 30px; display: flex; align-items: center; padding-left: 10px;
  color: var(--el-text-color-placeholder); font-size: 14px; pointer-events: none; background: var(--el-fill-color-blank);
  border-radius: 4px 0 0 4px; white-space: nowrap; overflow: hidden; }
.dtf-clear { position: absolute; right: 2px; top: 2px; bottom: 2px; width: 26px; border: 0; background: none;
  color: var(--el-text-color-placeholder); font-size: 18px; cursor: pointer; }
.dtf-now { flex: none; min-width: 56px; padding: 0 12px; font: inherit; font-size: 14px; border-radius: 4px; cursor: pointer;
  color: var(--el-color-primary); background: var(--el-color-primary-light-9); border: 1px solid var(--el-color-primary-light-5); }
</style>
