<script setup>
// 系统设置 → 车间（系统管理员）：选矿厂等下面的车间。单位（电工班组……）在下面的卡片里指定归哪个车间。
import { reactive, ref } from 'vue'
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

const open = ref(false)
const editing = ref(null)
const form = reactive({ name_zh: '', name_sr: '', name_en: '', plant: 'concentrator' })
const plantName = (code) => localName(auth.plants.find((p) => p.code === code))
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

const plantOpen = ref(false)
const plantEditing = ref(null)
const plantForm = reactive({ name_zh: '', name_sr: '', name_en: '' })
function editPlant(p) {
  plantEditing.value = p
  Object.assign(plantForm, { name_zh: p?.name_zh || '', name_sr: p?.name_sr || '', name_en: p?.name_en || '' })
  plantOpen.value = true
}
async function savePlant() {
  if (plantEditing.value) await api.put(`/plants/${plantEditing.value.id}`, plantForm, SLOW)
  else await api.post('/plants', plantForm, SLOW)
  plantOpen.value = false
  await auth.loadTeams()
  ElMessage.success(t('common.saved'))
}
async function removePlant(p) {
  await confirmBox(t('dept.delConfirm', { n: localName(p) }), t('common.delete'), { type: 'warning' })
  await api.delete(`/plants/${p.id}`)
  await auth.loadTeams()
}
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
      <div class="hd"><b>{{ t('plant.divisions') }}</b><el-button size="small" type="primary" @click="editPlant(null)">{{ t('plant.divisionAdd') }}</el-button></div>
    </template>
    <el-table :data="auth.plants" size="small" border>
      <el-table-column :label="t('plant.divisions')" min-width="180">
        <template #default="{ row }"><b>{{ localName(row) }}</b></template>
      </el-table-column>
      <el-table-column :label="t('plant.shopName')" min-width="200">
        <template #default="{ row }">{{ shopsOf(row.code).map(localName).join('、') || '—' }}</template>
      </el-table-column>
      <el-table-column :label="t('common.actions')" :width="actW" fixed="right">
        <template #default="{ row }">
          <!-- 选矿厂不能删：MPP MES 和「全厂导航」在它下面 -->
          <RowActions :items="[...arrows('/plants/order', auth.plants, row),
                               { label: t('common.edit'), type: 'primary', onClick: () => editPlant(row) },
                               ...(row.code === 'concentrator' || shopsOf(row.code).length ? [] : [{ label: t('common.delete'), type: 'danger', onClick: () => removePlant(row) }])]" />
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="plantOpen" data-enter="save" :title="plantEditing ? t('common.edit') : t('plant.divisionAdd')" width="min(520px, 94vw)" append-to-body>
      <el-form label-position="top">
        <el-form-item :label="t('dept.name')"><TriNames v-model="plantForm" :maxlength="100" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="plantOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!(plantForm.name_zh || plantForm.name_sr || plantForm.name_en)?.trim()" @click="savePlant">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
  </el-card>

  <el-card shadow="never" class="workshops-card">
    <template #header>
      <div class="hd"><b>{{ t('plant.shopName') }}</b><el-button size="small" type="primary" @click="edit(null)">{{ t('plant.shopAdd') }}</el-button></div>
    </template>
    <el-table :data="auth.workshops" size="small" border>
      <el-table-column :label="t('plant.shopName')" min-width="160">
        <template #default="{ row }"><b>{{ localName(row) }}</b></template>
      </el-table-column>
      <el-table-column :label="t('plant.of')" min-width="100">
        <template #default="{ row }">{{ plantName(row.plant) }}</template>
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
        <el-form-item :label="t('plant.of')">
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
