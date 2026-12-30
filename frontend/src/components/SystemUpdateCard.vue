<script setup>
// 系统设置 → 系统更新（管理员）：检查 GitHub 上的新版本，在网页上更新，不用到服务器上操作。
// 后端写请求文件、启动计划任务，服务器上的 update.ps1 做完把结果写回来；中间服务会停几分钟，请求失败就接着等。
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElAlert, ElButton, ElCard, ElDialog, ElForm, ElFormItem, ElInput, ElMessage,
} from 'element-plus'
import api from '../api'
import { translateError } from '../apiErrors'
import SystemUpdateHistory from './SystemUpdateHistory.vue'

const { t, locale } = useI18n()
const st = ref(null) // { current, status, pending, stuck, windows }
const found = ref(null) // 检查结果 { latest, newer, commits }
const checking = ref(false)
const open = ref(false)
const histOpen = ref(false)
const form = reactive({ password: '' })
const busy = ref(false)
const waiting = ref(null) // { id（刷新页面后接着等时没有）, since }
const elapsed = ref(0)
const offline = ref(false)
let timer = null

const err = (e) => ElMessage.error(translateError(e.response?.data?.detail || '', locale.value, t) || t('common.requestFailed'))
const ver = (v) => `${new Date(v.date).toLocaleString('sv-SE').slice(0, 16)} (${v.sha.slice(0, 7)})`
const fmtSec = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
const message = (s) => s.message === 'interrupted' ? t('upd.interrupted') : s.message
const step = computed(() => {
  if (offline.value) return t('upd.offline')
  const s = st.value?.status
  return t(`upd.updSteps.${!st.value?.pending && s?.state === 'running' && s.step ? s.step : 'queued'}`)
})

async function load() {
  try {
    st.value = (await api.get('/system-update', { silent: true })).data
    offline.value = false
    return true
  } catch {
    offline.value = true // 更新时服务暂停，接着等
    return false
  }
}
onMounted(async () => {
  await load()
  // 刷新了页面、或者别的管理员正在更新：接着显示进度
  if (st.value?.status?.state === 'running' || (st.value?.pending && !st.value.stuck)) wait(st.value.pending ? null : st.value.status.id)
})
onUnmounted(() => clearInterval(timer))

function wait(id) {
  waiting.value = { id, since: Date.now() }
  elapsed.value = 0
  clearInterval(timer)
  timer = setInterval(poll, 5000)
}
function stop() {
  clearInterval(timer)
  waiting.value = null
}

async function check() {
  checking.value = true
  try {
    found.value = (await api.post('/system-update/check', null, { silent: true, timeout: 45000 })).data
  } catch (e) { err(e) } finally { checking.value = false }
}
function openConfirm() {
  form.password = ''
  open.value = true
}
async function start() {
  busy.value = true
  try {
    const { id } = (await api.post('/system-update', { sha: found.value.latest.sha, password: form.password }, { silent: true, timeout: 45000 })).data
    open.value = false
    wait(id)
    await load()
  } catch (e) { err(e) } finally { busy.value = false }
}
async function poll() {
  elapsed.value = Math.round((Date.now() - waiting.value.since) / 1000)
  if (!(await load()) || !waiting.value) return
  if (st.value.stuck) {
    stop()
    return
  }
  const s = st.value.status
  if (st.value.pending || !s || s.state === 'running') return
  if (waiting.value.id && s.id !== waiting.value.id) return
  stop()
  if (s.state === 'done') {
    ElMessage.success(t('upd.done'))
    setTimeout(() => location.reload(), 1500) // 网页也换成新版本
  } else {
    ElMessage.error({ message: t('upd.fail', { m: message(s) }), duration: 0, showClose: true })
  }
}
</script>

<template>
  <el-card v-if="st" shadow="never" class="mb sys-update-card">
    <template #header>{{ t('upd.title') }}</template>
    <div class="su-now">
      <span class="muted">{{ t('upd.now') }}</span>
      <b v-if="st.current">{{ ver(st.current) }}</b><span v-else class="muted">{{ t('upd.unknown') }}</span>
      <el-button :loading="checking" @click="check">{{ t('upd.check') }}</el-button>
      <!-- 一直占位，查到新版本时只是变成能点 -->
      <el-button type="primary" :disabled="!found?.newer || !st.windows" @click="openConfirm">{{ t('upd.btn') }}</el-button>
      <el-button @click="histOpen = true">{{ t('upd.history') }}</el-button>
    </div>
    <p class="muted su-hint">{{ st.windows ? t('upd.hint') : t('upd.notWindows') }}</p>
    <!-- 检查结果：高度固定，内容多了在里面滚动，出来时下面不跳 -->
    <div class="su-result">
      <el-alert v-if="st.stuck" type="error" :title="t('upd.stuck')" :closable="false" show-icon />
      <template v-else-if="found">
        <b :class="found.newer ? 'warn' : 'ok'">{{ found.newer ? t('upd.newer', { v: ver(found.latest) }) : t('upd.latest') }}</b>
        <template v-if="found.newer">
          <p class="muted su-sub">{{ found.commits.length ? t('upd.changes', { n: found.commits.length }) : t('upd.noList') }}</p>
          <ul><li v-for="(c, i) in found.commits" :key="i">{{ c.title }}</li></ul>
        </template>
      </template>
    </div>
    <p class="su-last">
      <template v-if="st.status && st.status.state !== 'running'">
        <span class="muted">{{ t('upd.last') }}：{{ st.status.at }} · {{ st.status.by }} · </span>
        <span :class="st.status.state === 'done' ? 'ok' : 'err'">{{ st.status.state === 'done' ? t('upd.ok') : `${t('upd.failed')}：${message(st.status)}` }}</span>
      </template>
    </p>

    <SystemUpdateHistory v-model="histOpen" />

    <el-dialog v-model="open" data-enter="cancel" :title="found ? t('upd.confirm', { v: ver(found.latest) }) : ''" width="min(520px, 94vw)" append-to-body :close-on-click-modal="false">
      <ul class="su-warn">
        <li class="err">{{ t('upd.warn1') }}</li>
        <li>{{ t('upd.warn2') }}</li>
        <li>{{ t('upd.warn3') }}</li>
      </ul>
      <el-form label-position="top" @submit.prevent>
        <el-form-item :label="t('stor.restorePwd')">
          <el-input v-model="form.password" type="password" show-password autocomplete="current-password" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="open = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="busy" :disabled="!form.password" @click="start">{{ t('upd.go') }}</el-button>
      </template>
    </el-dialog>

    <!-- 更新中：挡住这一页，做完自动刷新 -->
    <el-dialog :model-value="!!waiting" :title="t('upd.running')" width="min(480px, 94vw)" append-to-body
               :show-close="false" :close-on-click-modal="false" :close-on-press-escape="false">
      <div v-loading="true" class="su-wait" />
      <p class="su-step">{{ step }}</p>
      <p class="muted">{{ t('upd.wait', { s: fmtSec(elapsed) }) }}</p>
      <p class="err su-slow">{{ elapsed > 2700 ? t('upd.slow', { n: Math.floor(elapsed / 60) }) : '' }}</p>
    </el-dialog>
  </el-card>
</template>

<style scoped>
.mb { margin-bottom: 16px; }
.su-now { display: flex; gap: 8px 12px; align-items: center; flex-wrap: wrap; }
.su-now .el-button + .el-button { margin-left: 0; }
.su-hint { margin: 8px 0; font-size: 13px; line-height: 1.5; }
.su-result { height: 180px; overflow-y: auto; font-size: 13px; line-height: 1.6; }
.su-result ul { margin: 0; padding-left: 20px; }
.su-sub { margin: 4px 0; }
.su-last { min-height: 1.5em; margin: 8px 0 0; font-size: 13px; line-height: 1.5; overflow-wrap: anywhere; }
.su-warn { margin: 0 0 12px; padding-left: 20px; line-height: 1.6; }
.su-wait { height: 60px; }
.su-step { font-weight: 600; min-height: 3em; }
.su-slow { min-height: 1.5em; }
.muted { color: var(--el-text-color-secondary); }
.ok { color: var(--el-color-success); }
.warn { color: var(--el-color-warning); }
.err { color: var(--el-color-danger); }
</style>
