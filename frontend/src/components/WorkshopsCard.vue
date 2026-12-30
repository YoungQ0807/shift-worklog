<script setup>
// 厂部页面 → 厂部管理：本厂部的车间（厂部管理员和系统管理员）。
import { computed, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCard, ElDialog, ElForm, ElFormItem, ElMessage, ElOption, ElSelect, ElTable, ElTableColumn } from 'element-plus'
import api, { SLOW } from '../api'
import { confirmBox } from '../confirm'
import { localName } from '../i18n'
import { useActionsWidth } from '../rowActions'
import { useAuth } from '../stores/auth'
import RowActions from './RowActions.vue'
import TriNames from './TriNames.vue'

const { t } = useI18n()
const actW = useActionsWidth(() => [t('plant.up'), t('plant.down'), t('common.edit'), t('common.delete')])
const auth = useAuth()
const props = defineProps({ plant: { type: String, required: true } })
const shops = computed(() => shopsOf(props.plant))

const open = ref(false)
const editing = ref(null)
const form = reactive({ name_zh: '', name_sr: '', name_en: '', plant: props.plant })
const shopsOf = (code) => auth.workshops.filter((w) => w.plant === code)
/** 在同一个厂部里上移 / 下移一位 */
async function move(path, list, item, step) {
  const ids = list.map((x) => x.id)
  const i = ids.indexOf(item.id)
  ;[ids[i], ids[i + step]] = [ids[i + step], ids[i]]
  await api.put(path, { ids })
  await auth.loadTeams()
}
const arrows = (path, list, item) => {
  const i = list.findIndex((x) => x.id === item.id)
  return [
    ...(i > 0 ? [{ label: t('plant.up'), type: 'primary', onClick: () => move(path, list, item, -1) }] : []),
    ...(i < list.length - 1 ? [{ label: t('plant.down'), type: 'primary', onClick: () => move(path, list, item, 1) }] : []),
  ]
}

const unitsOf = (id) => auth.departments.filter((d) => d.workshop_id === id)

function edit(w) {
  editing.value = w
  Object.assign(form, w ? { name_zh: w.name_zh, name_sr: w.name_sr, name_en: w.name_en, plant: w.plant }
    : { name_zh: '', name_sr: '', name_en: '', plant: props.plant })
  open.value = true
}
async function save() {
  if (editing.value) await api.put(`/workshops/${editing.value.id}`, form, SLOW)
  else await api.post('/workshops', form, SLOW)
  open.value = false
  await auth.loadTeams()
  ElMessage.success(t('common.saved'))
}
async function remove(w) {
  await confirmBox(t('dept.delConfirm', { n: localName(w) }), t('common.delete'), { type: 'warning' })
  await api.delete(`/workshops/${w.id}`)
  await auth.loadTeams()
}
</script>

<template>
  <el-card shadow="never" class="workshops-card">
    <template #header>
      <div class="hd"><b>{{ t('plant.shopName') }}</b><el-button size="small" type="primary" @click="edit(null)">{{ t('plant.shopAdd') }}</el-button></div>
    </template>
    <el-table :data="shops" size="small" border>
      <el-table-column :label="t('plant.shopName')" min-width="160">
        <template #default="{ row }"><b>{{ localName(row) }}</b></template>
      </el-table-column>
      <el-table-column :label="t('plant.unit')" min-width="180">
        <template #default="{ row }">{{ unitsOf(row.id).map(localName).join('、') || '—' }}</template>
      </el-table-column>
      <el-table-column :label="t('common.actions')" :width="actW" fixed="right">
        <template #default="{ row }">
          <RowActions :items="[...arrows('/workshops/order', shopsOf(row.plant), row),
                               { label: t('common.edit'), type: 'primary', onClick: () => edit(row) },
                               ...(unitsOf(row.id).length ? [] : [{ label: t('common.delete'), type: 'danger', onClick: () => remove(row) }])]" />
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="open" data-enter="save" :title="editing ? t('common.edit') : t('plant.shopAdd')" width="min(520px, 94vw)" append-to-body>
      <el-form label-position="top">
        <el-form-item :label="t('dept.name')"><TriNames v-model="form" :maxlength="100" /></el-form-item>
        <!-- 挪到别的厂部只有系统管理员能做 -->
        <el-form-item v-if="auth.isAdmin" :label="t('plant.of')">
          <el-select v-model="form.plant" class="full">
            <el-option v-for="p in auth.plants" :key="p.code" :value="p.code" :label="localName(p)" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="open = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!(form.name_zh || form.name_sr || form.name_en)?.trim()" @click="save">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<style scoped>
.workshops-card { margin-bottom: 16px; }
.hd { display: flex; justify-content: space-between; align-items: center; }
.full { width: 100%; }
</style>
