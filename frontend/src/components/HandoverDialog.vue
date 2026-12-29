<script setup>
// 移交对话框：默认选系统建议的接班班组，可改（也可以交给别的车间的班组）；可填交接说明
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElDialog, ElForm, ElFormItem, ElInput,
  ElMessage, ElOption, ElOptionGroup, ElRadioButton, ElRadioGroup,
  ElSelect,
} from 'element-plus'
import api from '../api'
import { localName } from '../i18n'
import { useAuth } from '../stores/auth'
import DateTimeField from './DateTimeField.vue'

const props = defineProps({ taskIds: { type: Array, required: true }, teamId: { type: Number, default: null } })
const visible = defineModel({ type: Boolean })
const emit = defineEmits(['done'])
const { t, locale } = useI18n()
const auth = useAuth()

// 本车间的班组（按钮）；别的车间的班组放在下面的下拉框里
const ownDept = computed(() => auth.teamById(props.teamId)?.department_id ?? auth.dept)
const ownTeams = computed(() => auth.allTeams.filter((x) => x.department_id === ownDept.value))
const otherGroups = computed(() => auth.departments.filter((d) => d.id !== ownDept.value && d.is_active)
  .map((d) => ({ dept: d, teams: auth.allTeams.filter((x) => x.department_id === d.id) }))
  .filter((g) => g.teams.length))
const toTeam = ref(null)
const suggested = ref(null)
const note = ref('')
const busy = ref(false)

const previewing = ref(false)
const segmentEnd = ref(null)
const endAt = ref(null)

watch(visible, async (v, _, onCleanup) => {
  if (!v) return
  let active = true
  onCleanup(() => { active = false })
  note.value = ''
  toTeam.value = suggested.value = null
  segmentEnd.value = endAt.value = null
  previewing.value = true
  const params = new URLSearchParams({ team_id: props.teamId })
  for (const id of props.taskIds) params.append('task_ids', id)
  try {
    const { data } = await api.get('/handover/default', { params })
    if (!active) return
    suggested.value = data.to_team_id
    toTeam.value ??= suggested.value
    segmentEnd.value = endAt.value = data.segment_end_default ? new Date(data.segment_end_default) : null
  } catch {
    // 请求错误由 api 拦截器提示。
  } finally {
    if (active) previewing.value = false
  }
})

async function submit() {
  const end = endAt.value
  const override = end instanceof Date && end.getTime() !== segmentEnd.value?.getTime()
  busy.value = true
  try {
    const { data } = await api.post('/handover', {
      task_ids: props.taskIds, to_team_id: toTeam.value, note: note.value.trim() || null, lang: locale.value,
      end_at: override ? end.toISOString() : undefined,
    })
    ElMessage.success(t('ho.done', { n: data.length }))
    visible.value = false
    emit('done', data)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <el-dialog v-model="visible" data-enter="cancel" :title="`${t('ho.handover')} (${taskIds.length})`" width="min(480px, 94vw)" append-to-body>
    <el-form label-position="top">
      <el-form-item :label="t('ho.to')">
        <el-radio-group v-model="toTeam" class="teams">
          <el-radio-button v-for="tm in ownTeams" :key="tm.id" :value="tm.id">
            {{ tm.id === teamId ? t('ho.ownNext') : localName(tm) }}<small v-if="tm.id === suggested"> · {{ t('ho.suggested') }}</small>
          </el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item v-if="otherGroups.length" :label="t('dept.other')">
        <el-select :model-value="ownTeams.some((x) => x.id === toTeam) ? null : toTeam" clearable filterable
                   style="width: 100%" @update:model-value="(v) => (toTeam = v ?? suggested)">
          <el-option-group v-for="g in otherGroups" :key="g.dept.id" :label="localName(g.dept)">
            <el-option v-for="tm in g.teams" :key="tm.id" :label="`${localName(g.dept)} · ${localName(tm)}`" :value="tm.id" />
          </el-option-group>
        </el-select>
      </el-form-item>
      <div class="handover-end-slot">
        <el-form-item v-if="segmentEnd" :label="t('ho.segmentEnd')">
          <DateTimeField v-model="endAt" :placeholder="t('ho.segmentEnd')" :max="'now'" :show-now="false" style="width: 100%" />
        </el-form-item>
      </div>
      <el-form-item :label="t('ho.note')">
        <el-input v-model="note" type="textarea" :autosize="{ minRows: 3, maxRows: 8 }" :placeholder="t('ho.notePh')" maxlength="5000" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">{{ t('common.cancel') }}</el-button>
      <el-button type="primary" :loading="busy" :disabled="previewing || !toTeam" @click="submit">{{ t('ho.handover') }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.handover-end-slot { display: flow-root; min-height: 86px; }
.teams { flex-wrap: wrap; }
small { opacity: .75; }
</style>
