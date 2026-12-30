<script setup>
// 系统管理 → 厂部：固定按钮（运营总览、系统管理、MPP MES、全厂）改名、隐藏、调位置。
import { computed, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCard, ElDialog, ElForm, ElFormItem, ElMessage } from 'element-plus'
import api, { SLOW } from '../api'
import { localName } from '../i18n'
import { fixedName, indexesOf, navRow } from '../navRow'
import { useAuth } from '../stores/auth'
import TriNames from './TriNames.vue'

const { t, locale } = useI18n()
const auth = useAuth()
const DEFAULT_LABEL = { overview: () => t('plant.overview'), admin: () => t('plant.admin'), ask: () => t('plant.ask'), mes: () => 'MPP MES', whole: () => t('plant.allPlant') }
const label = (x) => (x.fixed ? fixedName(auth.fixed, x.key, locale.value) || DEFAULT_LABEL[x.key]() : x.label)
const rows = computed(() => [
  { title: t('plant.topRow'), fixed: ['overview', 'ask', 'admin'], items: auth.plants.map((p) => ({ key: p.code, label: localName(p) })) },
  { title: t('plant.shopRow'), fixed: ['mes', 'whole'], items: auth.workshops.filter((w) => w.plant === 'concentrator').map((w) => ({ key: w.id, label: localName(w) })) },
].map((r) => ({ ...r, all: navRow(r.items, r.fixed, auth.fixed) })))

async function put(body) {
  const { data } = await api.put('/nav-fixed', body, SLOW)
  auth.fixed = data
}
const current = (key) => ({ name_zh: '', name_sr: '', name_en: '', hidden: false, index: null, ...auth.fixed[key] })

/** 和旁边的按钮换位置，这一排两个固定按钮的位置一起存 */
async function move(row, key, delta) {
  const all = [...row.all]
  const i = all.findIndex((x) => x.key === key)
  const [item] = all.splice(i, 1)
  all.splice(i + delta, 0, item)
  await put(Object.fromEntries(Object.entries(indexesOf(all)).map(([k, index]) => [k, { ...current(k), index }])))
}

const editing = ref(null)
const form = reactive({ name_zh: '', name_sr: '', name_en: '' })
const open = ref(false)
function edit(key) {
  editing.value = key
  const c = current(key)
  Object.assign(form, { name_zh: c.name_zh, name_sr: c.name_sr, name_en: c.name_en })
  open.value = true
}
async function save() {
  await put({ [editing.value]: { ...current(editing.value), ...form } })
  open.value = false
  ElMessage.success(t('common.saved'))
}
</script>

<template>
  <el-card shadow="never" class="fixed-buttons-card">
    <template #header><b>{{ t('plant.fixedButtons') }}</b></template>
    <div v-for="row in rows" :key="row.title" class="row">
      <div class="muted small">{{ row.title }}</div>
      <div class="preview">
        <span v-for="x in row.all" :key="x.key" :class="['chip', { fixed: x.fixed, off: x.fixed && current(x.key).hidden }]">{{ label(x) }}</span>
      </div>
      <div v-for="key in row.fixed" :key="key" class="line">
        <b class="name">{{ label({ key, fixed: true }) }}</b>
        <el-button size="small" :disabled="row.all.findIndex((x) => x.key === key) === 0" @click="move(row, key, -1)">{{ t('plant.left') }}</el-button>
        <el-button size="small" :disabled="row.all.findIndex((x) => x.key === key) === row.all.length - 1" @click="move(row, key, 1)">{{ t('plant.right') }}</el-button>
        <el-button size="small" @click="edit(key)">{{ t('plant.rename') }}</el-button>
        <el-button v-if="key !== 'admin'" size="small" class="toggle" @click="put({ [key]: { ...current(key), hidden: !current(key).hidden } })">
          {{ t(current(key).hidden ? 'plant.show' : 'plant.hide') }}
        </el-button>
      </div>
    </div>
    <p class="muted small">{{ t('plant.fixedHint') }}</p>

    <el-dialog v-model="open" data-enter="save" :title="t('plant.rename')" width="min(480px, 94vw)">
      <el-form label-position="top" @submit.prevent="save">
        <el-form-item :label="DEFAULT_LABEL[editing]?.()">
          <TriNames v-model="form" :maxlength="30" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="open = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" data-save @click="save">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<style scoped>
.fixed-buttons-card { margin-bottom: 16px; }
.row { margin-bottom: 16px; }
.preview { display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0 10px; }
.chip { padding: 4px 10px; border: 1px solid var(--el-border-color); border-radius: 4px; color: var(--el-text-color-secondary); font-size: 13px; }
.chip.fixed { border-color: var(--el-color-primary); color: var(--link-text); font-weight: 600; }
.chip.off { text-decoration: line-through; opacity: 0.5; }
.line { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 6px 0; border-top: 1px solid var(--el-border-color-lighter); }
.line .name { min-width: 180px; }
.line .el-button + .el-button { margin-left: 0; }
.toggle { min-width: 76px; }
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; }
@media (max-width: 767px) { .line .name { width: 100%; } }
</style>
