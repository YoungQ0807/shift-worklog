<script setup>
// 顶栏的「待同步」提示：有离线草稿时显示数量，可手动同步或丢弃
import { byKeyboard } from '../keyboard'
import { onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElBadge, ElButton, ElMessage, ElPopover, ElTag } from 'element-plus'
import { Upload } from '@element-plus/icons-vue'
import dayjs from 'dayjs'
import { onNetworkRecovery } from '../net'
import { useOutbox, waitForSync } from '../stores/outbox'
import { useAuth } from '../stores/auth'
import { localName } from '../i18n'
import { translateError } from '../apiErrors'
import { confirmBox } from '../confirm'

const { t, locale } = useI18n()
const outbox = useOutbox()
const auth = useAuth()

async function bind(e) {
  const dept = auth.dept
  const label = localName(auth.currentDept)
  try {
    await confirmBox(e.task.content + ' → ' + label, t('outbox.syncNow'), { type: 'warning' })
  } catch { return }
  try { await outbox.bindDepartment(e.key, dept) } catch { /* error is shown on the draft */ }
}

async function sync(manual = false) {
  if (!outbox.count) return
  const run = outbox.syncAll()
  const n = manual ? await waitForSync(run) : await run
  if (n === null) ElMessage.warning(t(outbox.queuedMsg()))
  else if (n) ElMessage.success(t('outbox.synced', { n }))
  else if (manual && !outbox.online) ElMessage.warning(t('outbox.offline'))
}
async function discard(e) {
  await confirmBox(t('outbox.confirmDiscard'), t('outbox.discard'), { type: 'warning' })
  await outbox.discard(e.key)
}

onNetworkRecovery(() => {
  outbox.online = true
  return sync()
})
const onOffline = () => { outbox.online = false }
let timer
onMounted(async () => {
  await outbox.refresh()
  sync()
  window.addEventListener('offline', onOffline)
  timer = setInterval(() => outbox.count && sync(), 60_000) // Wi-Fi 恢复时不一定触发 online 事件
})
onUnmounted(() => {
  window.removeEventListener('offline', onOffline)
  clearInterval(timer)
})

/** 键盘点开的：焦点放到第一项 */
const box = ref()
const enter = () => { if (byKeyboard()) box.value?.querySelector('button')?.focus() }
</script>

<template>
  <el-popover v-if="outbox.count || !outbox.online" trigger="click" :width="300" placement="bottom-end" @after-enter="enter">
    <template #reference>
      <el-badge :value="outbox.count || ''" :hidden="!outbox.count" type="warning">
        <el-button size="small" :type="outbox.online ? 'warning' : 'danger'" :icon="Upload" :loading="outbox.syncing" circle />
      </el-badge>
    </template>
    <div ref="box" class="box">
      <div class="title">{{ t('outbox.title') }} <el-tag v-if="!outbox.online" type="danger" size="small">{{ t('outbox.offline') }}</el-tag></div>
      <div v-if="!outbox.count" class="muted">{{ t('outbox.none') }}</div>
      <div v-for="e in outbox.entries" :key="e.key" class="item">
        <div>
          <b v-if="e.type === 'status'">{{ t('outbox.statusTo') }} #{{ e.task_id }} → {{ t(`status.${e.status}`) }}</b>
          <b v-else-if="e.type === 'log'">{{ t('tlog.outbox') }} #{{ e.task_id }}</b>
          <b v-else>{{ e.type === 'task' ? t('outbox.newTask') : t('outbox.addPhotos') + ' #' + e.task_id }}</b>
          <span class="muted"> · {{ dayjs(e.saved_at).format('MM-DD HH:mm') }}</span>
        </div>
        <div v-if="e.department_id" class="muted">{{ auth.deptById(e.department_id) ? localName(auth.deptById(e.department_id)) : '#' + e.department_id }}</div>
        <div v-if="e.task" class="text">{{ e.task.content }}</div>
        <div v-if="e.label" class="text">{{ e.label }}</div>
        <div v-if="e.photos.length" class="muted">{{ t('outbox.photos', { n: e.photos.filter((p) => !p.done).length }) }}</div>
        <div v-if="e.error" class="err">{{ t('outbox.failed') }}: {{ e.error === 'draft department required' ? t('outbox.chooseOrigin') : translateError(e.error, locale, t) }}
          <el-button v-if="e.error === 'draft department required' && auth.currentDept?.is_active" link type="primary" @click="bind(e)">
            {{ t('outbox.syncNow') }} → {{ localName(auth.currentDept) }}
          </el-button>
          <el-button link type="danger" size="small" @click="discard(e)">{{ t('outbox.discard') }}</el-button>
        </div>
      </div>
      <el-button v-if="outbox.count" type="primary" size="small" :loading="outbox.syncing" style="width: 100%" @click="sync(true)">{{ t('outbox.syncNow') }}</el-button>
    </div>
  </el-popover>
</template>

<style scoped>
.title { font-weight: 600; margin-bottom: 8px; display: flex; gap: 6px; align-items: center; }
.item { border-bottom: 1px solid var(--line-soft); padding: 6px 0; font-size: 13px; }
.text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.muted { color: var(--el-text-color-secondary); font-size: 12px; }
.err { color: var(--el-color-danger); font-size: 12px; }
.box > .el-button { margin-top: 8px; }
</style>
