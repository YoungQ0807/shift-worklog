<script setup>
// 安卓 App 的更新：服务器上有新版本时弹窗「更新 / 以后再说」；菜单里「检查更新」随时手动查。
// App 1.0.3 起在 App 里直接下载安装（MainActivity 的 WorkRecordNative.installUpdate，进度从 window.__wrUpdate 回来）；
// 更旧的 App 没有这个功能，还是交给手机浏览器下载 http://服务器/app.apk。
// 「以后再说」记住这个版本号（本机），这个版本不再自动弹，手动「检查更新」照样能看到。
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElDialog, ElMessage, ElProgress } from 'element-plus'
import api from '../api'
import { appVersion, inApp } from '../nativeApp'

const { t } = useI18n()
const open = ref(false)
const latest = ref('')
const state = ref('idle') // idle / downloading / installing / need_permission / error
const pct = ref(0)
const errMsg = ref('')
const native = computed(() => typeof window.WorkRecordNative?.installUpdate === 'function')
const SKIP = 'skipAppVersion'

async function fetchLatest() {
  const { data } = await api.get('/app-info', { silent: true })
  return data.version || ''
}

/** manual = 菜单里点的「检查更新」：已是最新也要说一声，跳过的版本也照样提示 */
async function check(manual = false) {
  if (!inApp) return
  let v = ''
  try { v = await fetchLatest() } catch {
    if (manual) ElMessage.error(t('mapp.checkFailed'))
    return
  }
  if (!v || v === appVersion) {
    if (manual) ElMessage.success(t('mapp.upToDate', { v: appVersion }))
    return
  }
  let skipped = ''
  try { skipped = localStorage.getItem(SKIP) || '' } catch { /* 读不到当没跳过 */ }
  if (!manual && skipped === v) return
  latest.value = v
  if (state.value !== 'downloading') { state.value = 'idle'; pct.value = 0; errMsg.value = '' }
  open.value = true
}

function later() {
  try { localStorage.setItem(SKIP, latest.value) } catch { /* 忽略 */ }
  open.value = false
}

function update() {
  if (!native.value) { // 旧版 App：交给手机浏览器下载（App 的下载监听会把 /app.apk 转成 http）
    open.value = false
    location.href = '/app.apk'
    return
  }
  errMsg.value = ''
  const r = window.WorkRecordNative.installUpdate()
  if (r === 'started' || r === 'busy') { state.value = 'downloading'; pct.value = 0 }
  else if (r === 'need_permission') state.value = 'need_permission'
  else { state.value = 'error'; errMsg.value = '' }
}

// App 那边下载时回调：{ state: progress / done / error, pct, msg }
function onNative(e) {
  if (e.state === 'progress') { state.value = 'downloading'; pct.value = e.pct }
  else if (e.state === 'done') { state.value = 'installing'; pct.value = 100 }
  else if (e.state === 'error') { state.value = 'error'; errMsg.value = e.msg || '' }
}
onMounted(() => {
  window.__wrUpdate = onNative
  check(false)
})
onUnmounted(() => { if (window.__wrUpdate === onNative) delete window.__wrUpdate })

const busy = computed(() => state.value === 'downloading')
const tip = computed(() => ({
  idle: native.value ? t('mapp.updateHint') : t('mapp.newVersionHint'),
  downloading: t('mapp.downloading', { p: pct.value }),
  installing: t('mapp.installing'),
  need_permission: t('mapp.needPermission'),
  error: t('mapp.updateFailed', { m: errMsg.value || '—' }),
}[state.value]))

defineExpose({ check })
</script>

<template>
  <el-dialog v-model="open" :title="t('mapp.newVersion', { v: latest })" width="min(440px, 92vw)" append-to-body
             :close-on-click-modal="!busy" :close-on-press-escape="!busy" :show-close="!busy">
    <p class="au-cur">{{ t('mapp.current', { v: appVersion }) }}</p>
    <!-- 进度条和提示先占好位置，下载 / 出错时不跳 -->
    <el-progress :percentage="pct" :status="state === 'error' ? 'exception' : state === 'installing' ? 'success' : undefined"
                 :class="['au-bar', { hidden: state === 'idle' || state === 'need_permission' }]" />
    <p :class="['au-tip', { err: state === 'error', warn: state === 'need_permission' }]">{{ tip }}</p>
    <template #footer>
      <el-button :disabled="busy" @click="later">{{ t('mapp.later') }}</el-button>
      <el-button type="primary" :loading="busy" @click="update">{{ state === 'error' || state === 'need_permission' ? t('mapp.retry') : native ? t('mapp.update') : t('mapp.download') }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.au-cur { margin: 0 0 10px; color: var(--el-text-color-regular); }
.au-bar { margin-bottom: 8px; }
.au-bar.hidden { visibility: hidden; }
.au-tip { margin: 0; min-height: 4.5em; line-height: 1.5; color: var(--el-text-color-secondary); font-size: 13px; }
.au-tip.err { color: var(--el-color-danger); }
.au-tip.warn { color: var(--el-color-warning); }
</style>
