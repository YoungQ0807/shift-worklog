<script setup>
// 系统设置 → 车间（系统管理员）：选矿厂等下面的车间。单位（电工班组……）在下面的卡片里指定归哪个车间。
import { reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCard, ElDialog, ElForm, ElFormItem, ElMessage, ElOption, ElSelect, ElTable, ElTableColumn } from 'element-plus'
import api, { SLOW } from '../api'
import { confirmBox } from '../confirm'
import { localName } from '../i18n'
import { PLANTS } from '../plants'
import { useActionsWidth } from '../rowActions'
import { useAuth } from '../stores/auth'
import RowActions from './RowActions.vue'
import TriNames from './TriNames.vue'

const { t } = useI18n()
const actW = useActionsWidth(() => [t('common.edit'), t('common.delete')])
const auth = useAuth()

const open = ref(false)
const editing = ref(null)
const form = reactive({ name_zh: '', name_sr: '', name_en: '', plant: 'concentrator' })
const unitsOf = (id) => auth.departments.filter((d) => d.workshop_id === id)

function edit(w) {
  editing.value = w
  Object.assign(form, w ? { name_zh: w.name_zh, name_sr: w.name_sr, name_en: w.name_en, plant: w.plant }
    : { name_zh: '', name_sr: '', name_en: '', plant: 'concentrator' })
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
    <el-table :data="auth.workshops" size="small" border>
      <el-table-column :label="t('plant.shopName')" min-width="160">
        <template #default="{ row }"><b>{{ localName(row) }}</b></template>
      </el-table-column>
      <el-table-column :label="t('plant.of')" min-width="100">
        <template #default="{ row }">{{ t('plant.' + row.plant) }}</template>
      </el-table-column>
      <el-table-column :label="t('plant.unit')" min-width="180">
        <template #default="{ row }">{{ unitsOf(row.id).map(localName).join('、') || '—' }}</template>
      </el-table-column>
      <el-table-column :label="t('common.actions')" :width="actW" fixed="right">
        <template #default="{ row }">
          <RowActions :items="[{ label: t('common.edit'), type: 'primary', onClick: () => edit(row) },
                               ...(unitsOf(row.id).length ? [] : [{ label: t('common.delete'), type: 'danger', onClick: () => remove(row) }])]" />
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="open" data-enter="save" :title="editing ? t('common.edit') : t('plant.shopAdd')" width="min(520px, 94vw)" append-to-body>
      <el-form label-position="top">
        <el-form-item :label="t('dept.name')"><TriNames v-model="form" :maxlength="100" /></el-form-item>
        <el-form-item :label="t('plant.of')">
          <el-select v-model="form.plant" class="full">
            <el-option v-for="p in PLANTS" :key="p" :value="p" :label="t('plant.' + p)" />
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
