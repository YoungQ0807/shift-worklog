<script setup>
// 排班 → 设置 → 节假日（系统管理员，全厂共用）
import { onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElDatePicker, ElInput, ElInputNumber, ElOption, ElSelect, ElTable, ElTableColumn, ElTag } from 'element-plus'
import dayjs from 'dayjs'
import api from '../api'
import { confirmBox } from '../confirm'
import RowActions from '../components/RowActions.vue'
import SharedNote from '../components/SharedNote.vue'
import ScheduleBack from '../components/ScheduleBack.vue'
import { useActionsWidth } from '../rowActions'

const { t } = useI18n()
const actW3 = useActionsWidth(() => [t('common.delete')])
const year = ref(dayjs().year())
const holidays = ref([])
const newHoliday = reactive({ day: '', name: '', kind: 'holiday' })
async function loadHolidays() {
  holidays.value = (await api.get('/holidays', { params: { year: year.value } })).data
}
async function addHoliday() {
  if (!newHoliday.day) return
  await api.put(`/holidays/${newHoliday.day}`, { ...newHoliday })
  newHoliday.day = newHoliday.name = ''
  newHoliday.kind = 'holiday'
  await loadHolidays()
}
async function removeHoliday(row) {
  try { await confirmBox([row.day, row.name].filter(Boolean).join(' · '), t('common.delete'), { type: 'warning' }) } catch { return }
  await api.delete(`/holidays/${row.day}`)
  await loadHolidays()
}
watch(year, loadHolidays)
onMounted(loadHolidays)
</script>

<template>
  <div class="page">
    <ScheduleBack :title="t('schedule.holidays')" />
    <SharedNote />
    <div class="toolbar">
      <el-input-number v-model="year" :min="2020" :max="2100" controls-position="right" />
      <el-date-picker v-model="newHoliday.day" value-format="YYYY-MM-DD" :placeholder="t('schedule.date')" />
      <el-select v-model="newHoliday.kind" style="width: 210px">
        <el-option value="holiday" :label="t('schedule.kindHoliday')" />
        <el-option value="workday" :label="t('schedule.kindWorkday')" />
      </el-select>
      <el-input v-model="newHoliday.name" :placeholder="t('schedule.holidayName')" style="width: 200px" />
      <el-button type="primary" @click="addHoliday">{{ t('common.add') }}</el-button>
    </div>
    <el-table :data="holidays" size="small" style="max-width: 520px">
      <el-table-column prop="day" :label="t('schedule.date')" width="130" />
      <el-table-column :label="t('schedule.kind')" width="130">
        <template #default="{ row }">
          <el-tag :type="row.kind === 'workday' ? 'warning' : 'success'" size="small">{{ row.kind === 'workday' ? t('schedule.kindWorkday') : t('schedule.kindHoliday') }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="name" :label="t('schedule.holidayName')" />
      <el-table-column :label="t('common.actions')" :width="actW3">
        <template #default="{ row }"><RowActions :items="[{ label: t('common.delete'), type: 'danger', onClick: () => removeHoliday(row) }]" /></template>
      </el-table-column>
    </el-table>
  </div>
</template>
