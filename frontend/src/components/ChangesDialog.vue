<script setup>
// 「旧值 → 新值」确认框：保存前核对、撤销前说明。键盘操作时光标停在「返回修改」，连按回车不会通过。
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElDialog } from 'element-plus'
import { changeRows } from '../spareChanges'

const { t } = useI18n()
const open = ref(false), options = ref({}), rows = ref([])
let answer = null
/** { kind, changes, title, intro, notes, ok, back } → Promise<boolean> */
function ask(o) {
  finish(false)
  options.value = o
  rows.value = changeRows(o.kind, o.changes, t)
  open.value = true
  return new Promise(resolve => { answer = resolve })
}
function finish(ok) {
  open.value = false
  answer?.(ok)
  answer = null
}
defineExpose({ ask })
</script>

<template>
  <el-dialog :model-value="open" :title="options.title" data-enter="cancel" width="min(560px, 94vw)" top="8vh" append-to-body
             :close-on-click-modal="false" class="changes-dialog" @update:model-value="v => { if (!v) finish(false) }">
    <p class="chg-intro">{{ options.intro }}</p>
    <dl class="chg-list">
      <div v-for="(r, i) in rows" :key="i" class="chg-row">
        <dt>{{ r.label }}</dt>
        <dd v-if="r.text">{{ r.text }}</dd>
        <dd v-else-if="r.removed">
          <template v-for="key in ['removed', 'added']" :key="key">
            <div v-if="r[key].length" :class="'chg-' + key"><b>{{ t('guard.' + key) }}</b><ul><li v-for="(m, j) in r[key]" :key="j">{{ m }}</li></ul></div>
          </template>
        </dd>
        <dd v-else><span class="chg-old">{{ r.old }}</span> <span class="chg-arrow">→</span> <span class="chg-new">{{ r.now }}</span></dd>
      </div>
    </dl>
    <p v-for="n in options.notes || []" :key="n" class="chg-note">{{ n }}</p>
    <template #footer>
      <el-button @click="finish(false)">{{ options.back }}</el-button>
      <el-button type="primary" :disabled="!rows.length" @click="finish(true)">{{ options.ok }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.chg-intro { margin: 0 0 10px; line-height: 1.6; }
.chg-list { margin: 0; max-height: calc(84dvh - 220px); overflow-y: auto; border: 1px solid var(--el-border-color-lighter); border-radius: 6px; }
.chg-row { padding: 8px 12px; }
.chg-row + .chg-row { border-top: 1px solid var(--el-border-color-lighter); }
.chg-row dt { font-size: 13px; color: var(--el-text-color-regular); line-height: 1.6; }
.chg-row dd { margin: 2px 0 0; line-height: 1.6; white-space: normal; overflow-wrap: anywhere; }
.chg-old, .chg-new { white-space: pre-wrap; }
.chg-old { color: var(--el-text-color-secondary); text-decoration: line-through; }
.chg-new { font-weight: 600; color: var(--el-text-color-primary); }
.chg-row ul { margin: 0 0 4px; padding-left: 20px; }
.chg-removed b { color: var(--el-color-danger); }
.chg-added b { color: var(--el-color-success); }
.chg-note { margin: 10px 0 0; line-height: 1.6; color: var(--warn-text); }
</style>
