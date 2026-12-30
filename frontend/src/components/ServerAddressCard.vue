<script setup>
// 系统设置 → 访问地址（管理员）：服务器 IP 变了在这里改，和在服务器上运行 set-address.ps1 一样
// （改 HTTPS 服务的地址并重启它；根证书不变，手机不用重装证书）。后端写请求文件、启动计划任务，结果写回来。
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElAlert, ElButton, ElCard, ElForm, ElFormItem,
  ElInput, ElMessage, ElTag,
} from 'element-plus'
import api from '../api'
import { translateError } from '../apiErrors'
import { confirmBox } from '../confirm'

const { t, locale } = useI18n()
const st = ref(null)
const input = ref('')
const busy = ref(false)
const submitted = ref('') // 刚提交的新地址：给出新地址的链接（旧地址可能马上打不开了）
const lost = ref(false) // 提交后一直连不上 / 等不到结果：多半已改好、旧地址失效了
let timer = null
let giveUp = null
let submittedAt = 0

async function load() {
  try {
    st.value = (await api.get('/server-address', { silent: true })).data
    if (!input.value) input.value = st.value.hosts
    lost.value = false
    if (submitted.value && !st.value.pending && st.value.status) stopPoll() // 计划任务处理完了
  } catch {
    // 地址刚改好、旧地址打不开了：重启要十几秒，超过 25 秒还连不上就换成说明，保留新地址链接
    if (submitted.value && Date.now() - submittedAt > 25000) lost.value = true
  }
}
onMounted(load)
onUnmounted(() => stopPoll())
function stopPoll() { clearInterval(timer); clearTimeout(giveUp); timer = giveUp = null }

// 提交后的状态：stuck 计划任务没启动（刷新后也显示）/ lost 等不到结果 / working / done / failed
const phase = computed(() => {
  if (lost.value) return 'lost'
  if (st.value?.stuck) return 'stuck'
  if (!submitted.value) return ''
  if (st.value.pending || !st.value.status) return 'working'
  return st.value.status.ok ? 'done' : 'failed'
})
const alertType = computed(() => ({ working: 'info', done: 'success', lost: 'warning' }[phase.value] || 'error'))

const first = (s) => (s || '').split(',')[0].trim()
const newUrl = computed(() => `https://${first(submitted.value)}`)
// 填的 IP 不是这台服务器自己的：多半填错了，保存后可能谁都打不开
const isIp = (h) => /^\d+\.\d+\.\d+\.\d+$/.test(h)
const changed = computed(() => input.value.trim() && input.value.replace(/\s/g, '') !== (st.value?.hosts || '').replace(/\s/g, ''))
// 只在改了地址、而且查得到这台服务器的 IP 时才提醒（查不到就不乱报）
const unknownIp = computed(() => {
  const ips = (st.value?.candidates || []).filter(isIp)
  if (!changed.value || !ips.length) return []
  return input.value.split(/[,，\s]+/).filter(isIp).filter((h) => !ips.includes(h))
})

function pick(h) { input.value = h }

async function save() {
  const warn = unknownIp.value.length ? `<p style="color:var(--el-color-danger)">${t('addr.unknownIp', { ip: unknownIp.value.join(', ') })}</p>` : ''
  await confirmBox(`${warn}<p>${t('addr.confirm', { url: `https://${first(input.value)}` })}</p>`, t('addr.title'),
    { type: 'warning', dangerouslyUseHTMLString: true, confirmButtonText: t('addr.apply'), cancelButtonText: t('common.cancel') })
  busy.value = true
  try {
    st.value = (await api.put('/server-address', { hosts: input.value }, { silent: true })).data
    submitted.value = st.value.pending || input.value
    stopPoll()
    lost.value = false
    submittedAt = Date.now()
    timer = setInterval(load, 3000)
    giveUp = setTimeout(() => { stopPoll(); if (phase.value === 'working') lost.value = true }, 120000)
  } catch (e) {
    ElMessage.error(translateError(e.response?.data?.detail || '', locale.value, t) || t('common.requestFailed'))
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <el-card v-if="st" shadow="never" class="mb addr-card">
    <template #header>{{ t('addr.title') }}</template>
    <div class="now">
      <span class="muted">{{ t('addr.now') }}</span>
      <b v-if="st.hosts">https://{{ first(st.hosts) }}</b><span v-else class="muted">—</span>
      <span v-if="st.hosts.includes(',')" class="muted small">（{{ st.hosts }}）</span>
    </div>
    <el-form label-position="top" @submit.prevent>
      <el-form-item :label="t('addr.new')">
        <div class="row">
          <el-input v-model="input" placeholder="192.168.1.60" :disabled="!st.windows" />
          <el-button type="primary" :loading="busy" :disabled="!st.windows || !changed" @click="save">{{ t('addr.apply') }}</el-button>
        </div>
        <div class="cands">
          <template v-if="st.candidates.length">
            <span class="muted small">{{ t('addr.thisServer') }}</span>
            <el-tag v-for="c in st.candidates" :key="c" size="small" effect="plain" v-press class="cand" @click="pick(c)">{{ c }}</el-tag>
          </template>
        </div>
        <small :class="['hint', unknownIp.length ? 'err' : 'muted']">
          {{ unknownIp.length ? t('addr.unknownIp', { ip: unknownIp.join(', ') }) : (st.windows ? t('addr.hint') : t('addr.notWindows')) }}
        </small>
      </el-form-item>
    </el-form>
    <!-- 结果区一直占位，提交后不跳 -->
    <div class="result">
      <el-alert v-if="phase" :type="alertType" :closable="false" show-icon>
        <template #title>
          <span v-if="phase === 'failed'">{{ t('addr.failed') }}：{{ st.status.message }}</span>
          <span v-else-if="phase === 'stuck'">{{ t('addr.stuck', { hosts: st.pending }) }}</span>
          <span v-else>{{ t(`addr.${phase}`) }}</span>
          <a v-if="phase !== 'stuck' && phase !== 'failed'" :href="newUrl" class="link">{{ newUrl }}</a>
        </template>
      </el-alert>
      <span v-else-if="st.status" class="muted small">
        {{ t('addr.last', { at: st.status.at, hosts: st.status.hosts }) }}
        <b :class="st.status.ok ? 'ok' : 'err'">{{ st.status.ok ? t('addr.ok') : t('addr.failed') + '：' + st.status.message }}</b>
      </span>
    </div>
  </el-card>
</template>

<style scoped>
.mb { margin-bottom: 16px; }
.now { display: flex; gap: 8px; align-items: baseline; flex-wrap: wrap; margin-bottom: 10px; }
.row { display: flex; gap: 8px; width: 100%; }
.cands { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; min-height: 26px; margin-top: 6px; width: 100%; }
.cand { cursor: pointer; }
.hint { display: block; width: 100%; line-height: 1.5; margin-top: 2px; min-height: 3em; }
.result { min-height: 72px; }
@media (max-width: 768px) { .result { min-height: 170px; } } /* 手机上提示最长的（塞语）也不撑高 */
.link { margin-left: 8px; font-weight: 600; }
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; }
.ok { color: var(--el-color-success); }
.err { color: var(--el-color-danger); }
</style>
