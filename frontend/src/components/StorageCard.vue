<script setup>
// 系统设置 → 存储与备份（管理员）：备份放哪、第二份放哪（另一块盘 / 网络共享 / 云盘同步文件夹）、
// 最近一次备份结果、立即备份；原图超过 N 个月自动搬到归档盘
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElCard, ElCheckbox, ElDialog, ElForm,
  ElFormItem, ElInput, ElInputNumber, ElMessage, ElOption,
  ElRadioButton, ElRadioGroup, ElSelect, ElTag,
} from 'element-plus'
import api from '../api'
import { translateError } from '../apiErrors'

const { t, locale } = useI18n()
const st = ref(null)
const form = reactive({ backup_dir: '', backup_copy_dir: '', archive_enabled: false, archive_months: 12, archive_dir: '', alert_lang: 'zh' })
const checks = reactive({})
const busy = reactive({ save: false, backup: false, archive: false })

async function load() {
  st.value = (await api.get('/storage')).data
  for (const k of Object.keys(form)) form[k] = st.value[k]
}
onMounted(load)

async function check(key) {
  const path = form[key]?.trim()
  if (!path) { checks[key] = null; return }
  checks[key] = (await api.post('/storage/check', { path })).data
}
const checkText = (c) => c.ok ? t('stor.okFree', { f: c.free_gb, tot: c.total_gb }) : translateError(c.error, locale.value, t)
const err = (e) => ElMessage.error(translateError(e.response?.data?.detail || '', locale.value, t) || t('common.requestFailed'))

async function save() {
  busy.save = true
  try {
    st.value = (await api.put('/storage', { ...form }, { silent: true })).data
    ElMessage.success(t('common.saved'))
  } catch (e) { err(e) } finally { busy.save = false }
}
async function backupNow() {
  busy.backup = true
  try {
    await api.post('/storage/backup-now', null, { silent: true })
    ElMessage.success(t('stor.backupStarted'))
    setTimeout(load, 60000)
  } catch (e) { err(e) } finally { busy.backup = false }
}
// ---------- 从备份恢复（restore.ps1 在服务器上做；这里选备份、确认、等它做完）----------
const rs = ref(null) // { backups, backup_dir, status, pending, windows }
const pick = ref('')
const rsOpen = ref(false)
const rsForm = reactive({ password: '', word: '' })
const rsBusy = ref(false)
const running = ref(null) // { id, since }：正在等的那次恢复
const elapsed = ref(0)
let rsTimer = null
async function loadRestore() {
  try { rs.value = (await api.get('/storage/restore', { silent: true })).data } catch { /* 恢复时服务暂停，接着等 */ }
  if (!pick.value && rs.value?.backups.length) pick.value = rs.value.backups[0].name
}
onMounted(loadRestore)
onUnmounted(() => clearInterval(rsTimer))
const picked = computed(() => rs.value?.backups.find((b) => b.name === pick.value))
const backupLabel = (b) => `${b.at} · ${b.size_mb} MB`
const wordOk = computed(() => rsForm.word.trim().toUpperCase() === t('stor.restoreWord').toUpperCase())
const fmtSec = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
function openRestore() {
  Object.assign(rsForm, { password: '', word: '' })
  rsOpen.value = true
}
async function startRestore() {
  rsBusy.value = true
  try {
    const { id } = (await api.post('/storage/restore', { file: pick.value, password: rsForm.password }, { silent: true })).data
    rsOpen.value = false
    running.value = { id, since: Date.now() }
    elapsed.value = 0
    rsTimer = setInterval(pollRestore, 5000)
  } catch (e) { err(e) } finally { rsBusy.value = false }
}
// 每 5 秒问一次：服务停着的时候请求会失败，继续等；脚本写出这次的结果（id 对上）就结束
async function pollRestore() {
  elapsed.value = Math.round((Date.now() - running.value.since) / 1000)
  await loadRestore()
  const st = rs.value?.status
  if (!st || st.id !== running.value.id || st.state === 'running') return
  clearInterval(rsTimer)
  running.value = null
  if (st.state === 'done') {
    ElMessage.success(t('stor.restoreDoneMsg'))
    setTimeout(() => location.reload(), 1500) // 数据整个换了，整页重新加载
  } else {
    ElMessage.error({ message: t('stor.restoreFailMsg', { m: st.message }), duration: 0, showClose: true })
  }
}

async function archiveNow() {
  busy.archive = true
  try {
    const r = (await api.post('/storage/archive-now', null, { silent: true, timeout: 600000 })).data
    if (r.errors.length) ElMessage.warning(`${t('stor.archived', { n: r.moved })} · ${r.errors.slice(0, 3).map((x) => translateError(x, locale.value, t)).join('；')}`)
    else ElMessage.success(t('stor.archived', { n: r.moved }))
    await load()
  } catch (e) { err(e) } finally { busy.archive = false }
}
</script>

<template>
  <el-card v-if="st" shadow="never" class="mb">
    <template #header>{{ t('stor.title') }}</template>
    <el-form label-position="top" @submit.prevent>
      <h4>{{ t('stor.backup') }}</h4>
      <div class="last">
        <template v-if="st.status">
          <el-tag :type="st.status.ok ? 'success' : 'danger'" size="small">{{ st.status.ok ? t('stor.lastOk') : t('stor.lastFail') }}</el-tag>
          <span>{{ st.status.at }}</span>
          <span v-if="st.status.size_mb != null" class="muted">{{ t('stor.dbSize', { n: st.status.size_mb }) }}</span>
          <span v-if="st.status.free_gb != null" class="muted">{{ t('stor.free', { n: st.status.free_gb }) }}</span>
          <span v-if="st.status.message" class="err">{{ st.status.message }}</span>
          <span v-if="st.status.copy">· {{ t('stor.copy') }}:
            <el-tag :type="st.status.copy_result === 'ok' ? 'success' : 'danger'" size="small" effect="plain">{{ st.status.copy_result === 'ok' ? 'OK' : st.status.copy_result || '—' }}</el-tag>
          </span>
        </template>
        <span v-else class="muted">{{ t('stor.never') }}</span>
        <el-button size="small" :loading="busy.backup" :disabled="!st.windows" @click="backupNow">{{ t('stor.backupNow') }}</el-button>
      </div>
      <el-form-item :label="t('stor.backupDir')">
        <div class="pathrow">
          <el-input v-model="form.backup_dir" :placeholder="st.default_backup_dir" @input="checks.backup_dir = null" />
          <el-button @click="check('backup_dir')">{{ t('stor.check') }}</el-button>
        </div>
        <small :class="['chk', checks.backup_dir?.ok ? 'ok' : 'err']">{{ checks.backup_dir ? checkText(checks.backup_dir) : '' }}</small>
        <small class="muted">{{ t('stor.backupHint') }}</small>
      </el-form-item>
      <el-form-item :label="t('stor.copyDir')">
        <div class="pathrow">
          <el-input v-model="form.backup_copy_dir" :placeholder="t('stor.copyPh')" @input="checks.backup_copy_dir = null" />
          <el-button @click="check('backup_copy_dir')">{{ t('stor.check') }}</el-button>
        </div>
        <small :class="['chk', checks.backup_copy_dir?.ok ? 'ok' : 'err']">{{ checks.backup_copy_dir ? checkText(checks.backup_copy_dir) : '' }}</small>
        <small class="muted">{{ t('stor.copyHint') }}</small>
      </el-form-item>

      <h4>{{ t('stor.restore') }}</h4>
      <div v-if="rs" class="sc-restore">
        <div class="pathrow">
          <el-select v-model="pick" :placeholder="rs.backups.length ? t('stor.restorePick') : t('stor.restoreEmpty')" :disabled="!rs.backups.length">
            <el-option v-for="b in rs.backups" :key="b.name" :label="backupLabel(b)" :value="b.name" />
          </el-select>
          <el-button type="danger" plain :disabled="!rs.windows || !picked || rs.pending || rs.status?.state === 'running' || !!running" @click="openRestore">{{ t('stor.restoreBtn') }}</el-button>
        </div>
        <small class="muted">{{ t('stor.restoreHint') }} ({{ rs.backup_dir }})</small>
        <!-- 上次恢复的结果：先占好一行，有没有都不跳 -->
        <div class="last sc-restore-last">
          <template v-if="rs.status">
            <span>{{ t('stor.restoreLast') }}:</span>
            <el-tag size="small" :type="{ done: 'success', failed: 'danger' }[rs.status.state] || 'warning'">
              {{ { done: t('stor.restoreOk'), failed: t('stor.restoreFail') }[rs.status.state] || t('stor.restoreRun') }}
            </el-tag>
            <span>{{ rs.status.at }}</span>
            <span class="muted">{{ rs.status.file }}</span>
            <span v-if="rs.status.safety_backup" class="muted">· {{ t('stor.restoreSafety', { f: rs.status.safety_backup }) }}</span>
            <span v-if="rs.status.message" class="err">{{ rs.status.message }}</span>
          </template>
        </div>
      </div>

      <h4>{{ t('stor.alertLang') }}</h4>
      <el-form-item>
        <el-radio-group v-model="form.alert_lang">
          <el-radio-button value="zh">中文</el-radio-button>
          <el-radio-button value="sr">Srpski</el-radio-button>
          <el-radio-button value="en">English</el-radio-button>
        </el-radio-group>
        <small class="muted">{{ t('stor.alertLangHint') }}</small>
      </el-form-item>

      <h4>{{ t('stor.archive') }}</h4>
      <el-form-item>
        <el-checkbox v-model="form.archive_enabled">{{ t('stor.archiveOn') }}</el-checkbox>
        <el-input-number v-model="form.archive_months" :min="1" :max="120" size="small" class="months" />
        <span>{{ t('stor.months') }}</span>
      </el-form-item>
      <el-form-item :label="t('stor.archiveDir')">
        <div class="pathrow">
          <el-input v-model="form.archive_dir" placeholder="D:\WorkRecordArchive" @input="checks.archive_dir = null" />
          <el-button @click="check('archive_dir')">{{ t('stor.check') }}</el-button>
        </div>
        <small :class="['chk', checks.archive_dir?.ok ? 'ok' : 'err']">{{ checks.archive_dir ? checkText(checks.archive_dir) : '' }}</small>
        <small class="muted">{{ t('stor.archiveHint') }}</small>
      </el-form-item>
      <div class="last">
        <span>{{ t('stor.archStat', { a: st.archived, d: st.due }) }}</span>
        <el-button size="small" :loading="busy.archive" :disabled="!st.archive_dir || !st.due" @click="archiveNow">{{ t('stor.archiveNow') }}</el-button>
      </div>
      <el-form-item><el-button type="primary" :loading="busy.save" @click="save">{{ t('common.save') }}</el-button></el-form-item>
    </el-form>

    <el-dialog v-model="rsOpen" data-enter="cancel" :title="t('stor.restoreTitle')" width="min(520px, 94vw)" append-to-body :close-on-click-modal="false">
      <div v-if="picked" class="sc-restore-dlg">
        <p class="big">{{ backupLabel(picked) }}</p>
        <ul>
          <li class="err">{{ t('stor.restoreWarn1', { at: picked.at }) }}</li>
          <li>{{ t('stor.restoreWarn2') }}</li>
          <li>{{ t('stor.restoreWarn3') }}</li>
        </ul>
        <el-form label-position="top" @submit.prevent>
          <el-form-item :label="t('stor.restorePwd')">
            <el-input v-model="rsForm.password" type="password" show-password autocomplete="current-password" />
          </el-form-item>
          <el-form-item :label="t('stor.restoreType', { w: t('stor.restoreWord') })">
            <el-input v-model="rsForm.word" :placeholder="t('stor.restoreWord')" autocomplete="off" />
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="rsOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="danger" :loading="rsBusy" :disabled="!rsForm.password || !wordOk" @click="startRestore">{{ t('stor.restoreGo') }}</el-button>
      </template>
    </el-dialog>

    <!-- 恢复进行中：整页挡住（这时系统停着，点别的也没用），完成后自动刷新 -->
    <el-dialog :model-value="!!running" :title="t('stor.restoring')" width="min(480px, 94vw)" append-to-body
               :show-close="false" :close-on-click-modal="false" :close-on-press-escape="false">
      <div v-loading="true" class="sc-restore-wait" />
      <p>{{ t('stor.restoringHint', { s: fmtSec(elapsed) }) }}</p>
      <p class="err sc-restore-slow">{{ elapsed > 1800 ? t('stor.restoreSlow', { n: Math.floor(elapsed / 60) }) : '' }}</p>
    </el-dialog>
  </el-card>
</template>

<style scoped>
.mb { margin-bottom: 16px; }
h4 { margin: 4px 0 10px; font-size: 14px; }
.last { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 14px; font-size: 13px; }
.pathrow { display: flex; gap: 8px; width: 100%; }
small { display: block; width: 100%; line-height: 1.5; margin-top: 2px; }
.muted { color: var(--el-text-color-secondary); }
.ok { color: var(--el-color-success); }
.err { color: var(--el-color-danger); }
.chk { min-height: 1.5em; } /* 先占好位置，检查结果出现 / 消失时下面不跳 */
.months { margin: 0 8px 0 12px; width: 110px; }
.sc-restore { margin-bottom: 14px; }
.sc-restore .el-select { flex: 1; min-width: 0; }
.sc-restore-last { min-height: 24px; margin: 6px 0 0; }
.sc-restore-dlg .big { font-weight: 600; margin: 0 0 8px; }
.sc-restore-dlg ul { margin: 0 0 12px; padding-left: 20px; line-height: 1.6; }
.sc-restore-wait { height: 60px; }
.sc-restore-slow { min-height: 1.5em; }
</style>
