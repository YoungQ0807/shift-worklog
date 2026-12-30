<script setup>
// 只选「几点几分」（精确到分钟），值是 'HH:mm'，没填是 ''：
// - 手机（触屏）：手机自带的时间选择器，不弹键盘（和 DateTimeField.vue 一样）
// - 电脑：可以从下拉里点整点 / 半点，也可以直接打：0715 / 715 / 7:15 / 7 → 07:15、07:00（dtParse.js 的 parseTime）
// 打的字认不出时框变红、值是 ''，页面上的「保存」跟着不能点。
// 不用 el-time-picker：认不出的字它会自己猜一个时间填上（试过 77777 存成 06:17）
import { computed, nextTick, ref, watch } from 'vue'
import { ElAutocomplete, useFormDisabled } from 'element-plus'
import { parseTime } from '../dtParse'

const model = defineModel({ type: String, default: '' })
const mobile = typeof window !== 'undefined' && !!window.matchMedia?.('(pointer: coarse)').matches
const disabled = useFormDisabled()
// 结束在半夜存的是 24:00，框里显示 00:00；拼成时间段时再写回 24:00（cycle.js 的 joinRanges）
const shown = computed(() => (model.value === '24:00' ? '00:00' : model.value))

// ---------- 电脑 ----------
const TIMES = Array.from({ length: 48 }, (_, i) => ({ value: `${String(i >> 1).padStart(2, '0')}:${i % 2 ? '30' : '00'}` }))
const box = ref(null)
const text = ref(shown.value)
const typing = ref(false) // 正在打字：框里保留原样，离开框再写成 HH:mm
const bad = computed(() => !typing.value && !!text.value && !parseTime(text.value))
watch(shown, (v) => { if (!typing.value && (v || !bad.value)) text.value = v })

function onInput(v) {
  typing.value = true
  text.value = v
  model.value = parseTime(v) || ''
}
function finish() {
  typing.value = false
  text.value = parseTime(text.value) || text.value.trim()
}
function onSelect({ value }) {
  typing.value = false
  text.value = value
  model.value = value
}
// 点开列出全部并滚到当前时间；打字时只留开头一样的
function suggest(q, cb) {
  if (typing.value) {
    const digits = q.replace(/\D/g, '')
    return cb(TIMES.filter((x) => digits && [x.value.replace(':', ''), x.value.replace(':', '').replace(/^0/, '')].some((s) => s.startsWith(digits))))
  }
  cb(TIMES)
  nextTick(() => {
    const i = TIMES.findLastIndex((x) => x.value <= (shown.value || '07:00'))
    const list = box.value?.popperRef?.popperRef?.contentRef?.querySelector('.el-scrollbar__wrap')
    const li = list?.querySelectorAll('li')[i]
    if (li) list.scrollTop = li.offsetTop
    if (TIMES[i]?.value === shown.value) box.value.highlight(i) // 上下键从当前时间开始
  })
}
// 打完字按回车 = 用打的；用上下键在列表里选的交给 Element
function onKeydown(e) {
  if (e.key !== 'Enter' || !typing.value) return
  e.stopPropagation()
  e.preventDefault()
  finish()
  box.value?.close()
}
</script>

<template>
  <input v-if="mobile" class="time-native" type="time" :value="shown" :disabled="disabled" @change="model = $event.target.value" />
  <span v-else :class="['time-desk', { bad }]" @keydown.capture="onKeydown">
    <el-autocomplete ref="box" :model-value="text" :fetch-suggestions="suggest" :debounce="0" placeholder="--:--" maxlength="5"
                     style="width: 100%" @update:model-value="onInput" @select="onSelect" @blur="finish" />
  </span>
</template>

<style scoped>
.time-desk { display: inline-flex; flex: 1; min-width: 0; }
.time-desk.bad :deep(.el-input__wrapper) { box-shadow: 0 0 0 1px var(--el-color-danger) inset; }
.time-native { flex: 1; min-width: 0; height: 36px; padding: 0 8px; font: inherit; font-size: 15px; color: var(--el-text-color-regular);
  background: var(--el-fill-color-blank); border: 1px solid var(--el-border-color); border-radius: 4px; }
.time-native:focus { outline: none; border-color: var(--el-color-primary); }
.time-native:disabled { background: var(--el-disabled-bg-color); color: var(--el-disabled-text-color); }
</style>
