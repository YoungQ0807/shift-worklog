<script setup>
import { ElTag } from 'element-plus'

const props = defineProps({ value: { type: String, required: true } })
const selected = defineModel({ type: String, required: true })
function toggle() {
  selected.value = selected.value === props.value ? 'all' : props.value
}
</script>

<template>
  <el-tag class="filter-tag" role="button" tabindex="0" :aria-pressed="selected === value"
          @click="toggle" @keydown.enter.prevent="toggle" @keydown.space.prevent @keyup.space.prevent="toggle">
    <slot />
  </el-tag>
</template>

<style scoped>
.filter-tag { cursor: pointer; }
.filter-tag[aria-pressed="true"] { box-shadow: inset 0 0 0 2px currentColor; }
.filter-tag:focus-visible { outline: 2px solid currentColor; outline-offset: 1px; }
</style>
