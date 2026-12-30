<script setup>
// 排班 → 设置 → 班组管理（权限 team.manage）：新增长期 / 临时班组，改循环
import { onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ElButton, ElDatePicker, ElDialog, ElForm, ElFormItem, ElMessage, ElRadio, ElRadioGroup, ElSwitch, ElTable, ElTableColumn, ElTag } from 'element-plus'
import dayjs from 'dayjs'
import api, { SLOW } from '../api'
import CycleEditor from '../components/CycleEditor.vue'
import RowActions from '../components/RowActions.vue'
import ScheduleBack from '../components/ScheduleBack.vue'
import TriNames from '../components/TriNames.vue'
import { shortEntry } from '../cycle'
import { isNarrow } from '../format'
import { localName } from '../i18n'
import { useActionsWidth } from '../rowActions'
import { useAuth } from '../stores/auth'
import { confirmBox } from '../confirm'

const { t } = useI18n()
const auth = useAuth()
const route = useRoute()
const router = useRouter()
const actW2 = useActionsWidth(() => [t('common.edit'), t('common.delete')])
const todayStr = dayjs().format('YYYY-MM-DD')

const teamDlg = ref(false)
const teamEditing = ref(null)
const tf = reactive({})
// 循环的简短写法：「白白中中夜夜休休（8 天）」
const cycleText = (team) => (team.kind === 'cycle' && team.pattern
  ? `${team.pattern.map((k) => shortEntry(k, t)).join(' ')}（${team.pattern.length}）` : t('schedule.kindShort.manual'))
function openTeam(team) {
  teamEditing.value = team || null
  Object.assign(tf, team
    ? { name_zh: team.name_zh, name_sr: team.name_sr, name_en: team.name_en, kind: team.kind, is_main: team.is_main,
        cyc: { pattern: [...(team.pattern || ['day', 'day', 'middle', 'middle', 'off', 'night', 'night', 'off'])],
          cycle_start: team.cycle_start || todayStr, holiday_off: team.holiday_off },
        temporary: !!(team.active_from || team.active_to), active_from: team.active_from, active_to: team.active_to }
    : { name_zh: '', name_sr: '', name_en: '', kind: 'cycle', is_main: false,
        cyc: { pattern: ['day', 'day', 'middle', 'middle', 'off', 'night', 'night', 'off'], cycle_start: todayStr, holiday_off: false },
        temporary: false, active_from: todayStr, active_to: null })
  teamDlg.value = true
}
async function saveTeam() {
  const body = { name_zh: tf.name_zh, name_sr: tf.name_sr, name_en: tf.name_en, kind: tf.kind, is_main: tf.is_main,
    ...(tf.kind === 'cycle' ? { pattern: tf.cyc.pattern, cycle_start: tf.cyc.cycle_start, holiday_off: tf.cyc.holiday_off } : {}),
    active_from: tf.temporary ? tf.active_from : null, active_to: tf.temporary ? tf.active_to : null }
  if (teamEditing.value) await api.put(`/teams/${teamEditing.value.id}`, body, SLOW)
  else await api.post('/teams', body, SLOW)
  teamDlg.value = false
  await auth.loadTeams()
  ElMessage.success(t('common.saved'))
}
async function deleteTeam(team) {
  await confirmBox(t('schedule.teamUsedHint'), t('schedule.teamDelConfirm', { n: localName(team) }), { type: 'warning' })
  await api.delete(`/teams/${team.id}`)
  await auth.loadTeams()
  ElMessage.success(t('common.saved'))
}
const periodText = (team) => (team.active_from || team.active_to
  ? `${team.active_from || '…'} ~ ${team.active_to || '…'}` : t('schedule.longTerm'))

// 从「为什么？」进来：?team=班组 id，打开这个班组的修改弹窗；然后去掉参数，刷新时不再自动弹出
function applyQuery() {
  if (route.name !== 'schedule-teams' || !route.query.team) return
  const team = auth.teams.find((x) => x.id === Number(route.query.team))
  if (team) openTeam(team)
  router.replace({ query: {} })
}
onMounted(applyQuery)
watch(() => route.query, applyQuery)
</script>

<template>
  <div class="page">
    <ScheduleBack :title="t('schedule.teams')" />
    <div class="toolbar"><el-button type="primary" @click="openTeam(null)">{{ t('schedule.addTeam') }}</el-button></div>
    <!-- 列宽都固定：切到这个标签时表格不用再算一次列宽（否则会左右跳一下） -->
    <el-table :data="auth.teams" size="small" border class="teams-table">
      <el-table-column :label="t('schedule.teamName')" width="250">
        <template #default="{ row }"><b>{{ localName(row) }}</b> <small class="muted">{{ [row.name_zh, row.name_sr, row.name_en].filter((x) => x !== localName(row)).join(' / ') }}</small></template>
      </el-table-column>
      <el-table-column :label="t('schedule.isMain')" width="110">
        <template #default="{ row }"><el-tag v-if="row.is_main" size="small">{{ t('schedule.isMain') }}</el-tag><span v-else class="muted">{{ t('schedule.merged') }}</span></template>
      </el-table-column>
      <el-table-column :label="t('schedule.cycleCol')" width="300">
        <template #default="{ row }">
          <span class="cyctext">{{ cycleText(row) }}</span>
          <div v-if="row.kind === 'cycle'" class="muted small">{{ t('cyc.start') }} {{ row.cycle_start }}<template v-if="row.holiday_off"> · {{ t('schedule.holidayOffShort') }}</template></div>
        </template>
      </el-table-column>
      <el-table-column :label="t('schedule.period')" width="230">
        <template #default="{ row }"><el-tag v-if="row.active_from || row.active_to" type="warning" size="small">{{ t('schedule.temporary') }}</el-tag> {{ periodText(row) }}</template>
      </el-table-column>
      <el-table-column :label="t('common.actions')" :width="actW2" fixed="right">
        <template #default="{ row }">
          <RowActions :items="[{ label: t('common.edit'), type: 'primary', onClick: () => openTeam(row) },
                               { label: t('common.delete'), type: 'danger', onClick: () => deleteTeam(row) }]" />
        </template>
      </el-table-column>
    </el-table>
    <p class="muted">{{ t('schedule.teamUsedHint') }}</p>

    <el-dialog v-model="teamDlg" data-enter="ctrl" :title="teamEditing ? t('schedule.editTeam') : t('schedule.addTeam')" width="min(720px, 96vw)" :fullscreen="isNarrow()" append-to-body>
      <el-form label-width="auto">
        <el-form-item :label="t('schedule.teamName')">
          <TriNames v-model="tf" />
        </el-form-item>
        <el-form-item :label="t('schedule.isMain')">
          <div class="names">
            <el-switch v-model="tf.is_main" />
            <small class="muted">{{ t('schedule.isMainHint') }}</small>
          </div>
        </el-form-item>
        <el-form-item :label="t('schedule.kind')">
          <el-radio-group v-model="tf.kind" class="kinds">
            <el-radio v-for="k in ['cycle', 'manual']" :key="k" :value="k">{{ t('schedule.kinds.' + k) }}</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="tf.kind === 'cycle'" :label="t('schedule.cycleCol')">
          <CycleEditor v-model="tf.cyc" />
        </el-form-item>
        <p v-if="tf.kind === 'manual'" class="muted">{{ t('schedule.manualHint') }}</p>
        <el-form-item :label="t('schedule.temporary')"><el-switch v-model="tf.temporary" /></el-form-item>
        <el-form-item v-if="tf.temporary" :label="t('schedule.period')">
          <div class="names">
            <div class="row2">
              <el-date-picker v-model="tf.active_from" value-format="YYYY-MM-DD" style="width: 150px" />
              <span>~</span>
              <el-date-picker v-model="tf.active_to" value-format="YYYY-MM-DD" style="width: 150px" />
            </div>
            <small class="muted">{{ t('schedule.openEnd') }}</small>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="teamDlg = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!(tf.name_zh || tf.name_sr || tf.name_en)?.trim()" @click="saveTeam">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.muted { color: var(--el-text-color-secondary); font-size: 13px; }
.small { font-size: 12px; }
.names { display: flex; flex-direction: column; gap: 6px; width: 100%; }
.row2 { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.kinds { display: flex; flex-direction: column; align-items: flex-start; }
.teams-table { width: max-content; max-width: 100%; }
.cyctext { font-family: ui-monospace, Menlo, Consolas, monospace; letter-spacing: 1px; }
</style>
