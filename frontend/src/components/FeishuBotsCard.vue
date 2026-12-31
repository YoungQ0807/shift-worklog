<script setup>
// 系统设置 → 飞书机器人（系统管理员）：所有飞书群机器人在一处管理，每种消息可选发到哪几个群。
// id 0 = 原来的共用机器人（AI 分析页和 WinCC 设置里也能改），其余是普通机器人。
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import {
  ElButton, ElCard, ElCheckbox, ElCheckboxGroup, ElDialog, ElForm, ElFormItem, ElInput, ElMessage,
  ElOption, ElSelect, ElSwitch, ElTag,
} from 'element-plus'
import api, { SLOW } from '../api'
import { confirmBox } from '../confirm'
import { fmtFull } from '../format'
import { LANGS } from '../i18n'
import RowActions from './RowActions.vue'
import SharedNote from './SharedNote.vue'

const { t, locale } = useI18n()
const route = useRoute()
const TOPICS = ['daily', 'weekly', 'monthly', 'wincc_report']
const KINDS = ['limit', 'offline', 'disk']

const data = ref(null)
const box = ref(null)
const busy = ref(false)
const testing = ref(null)
const open = ref(false)
const editing = ref(null)
let editRev = 0 // 打开编辑框时的版本号：框开着时列表可能重读过，用新的会盖掉别人的修改
const form = reactive({ name: '', enabled: true, lang: 'zh', topics: [], kinds: [], sources: [], url: '', secret: '', clearSecret: false })

const nameOf = (b) => b.name || t('fsb.shared')
const full = computed(() => data.value.items.filter((b) => !b.shared).length >= data.value.max)
const sourceName = (code) => data.value.sources.find((s) => s.code === code)?.name || code
// 已停用的来源也要显示，不然取消不掉
const sourceCodes = computed(() => [...new Set([...data.value.sources.map((s) => s.code), ...(editing.value?.sources || [])])])
const sourceText = (b) => (b.sources.length ? b.sources.map(sourceName).join(' / ') : t('fsb.allSources'))
const inactive = (b) => b.topics.filter((k) => !data.value.active[k]).map((k) => t(`fsb.topic.${k}`)).join(' / ')
const ready = computed(() => (editing.value?.shared || form.name.trim()) && (editing.value?.url_hint || form.url.trim()) && (form.topics.length || form.kinds.length))

async function load() {
  data.value = (await api.get('/feishu/bots')).data
}
onMounted(async () => {
  await load()
  if (route.hash === '#feishu') {
    await nextTick()
    box.value?.scrollIntoView({ block: 'start' })
  }
})

/** 增删改都返回整个列表；别人先改过（409）就重新读一遍，并关掉编辑框：里面是旧内容，再保存会盖掉别人的修改 */
async function run(call) {
  busy.value = true
  try {
    data.value = (await call()).data
    ElMessage.success(t('common.saved'))
    return true
  } catch (e) {
    if ([404, 409].includes(e.response?.status)) {
      if (editing.value) open.value = false // 新建的没有旧内容，留着直接再点保存
      await load()
    }
    return false
  } finally {
    busy.value = false
  }
}
const bodyOf = (b) => ({
  rev: data.value.rev, name: b.name || null, enabled: b.enabled, lang: b.lang, topics: b.topics, kinds: b.kinds, sources: b.sources,
})

function edit(b) {
  editRev = data.value.rev
  editing.value = b
  Object.assign(form, b
    ? { name: b.name || '', enabled: b.enabled, lang: b.lang, topics: [...b.topics], kinds: [...b.kinds], sources: [...b.sources] }
    : { name: '', enabled: true, lang: locale.value, topics: [], kinds: [], sources: [] },
  { url: '', secret: '', clearSecret: false })
  open.value = true
}
async function save() {
  if (!ready.value || busy.value) return
  const b = editing.value
  const body = { ...bodyOf(form), rev: b ? editRev : data.value.rev, name: form.name.trim() || null, url: form.url.trim() || null, secret: form.clearSecret ? '' : form.secret.trim() || null }
  if (await run(() => (b ? api.put(`/feishu/bots/${b.id}`, body) : api.post('/feishu/bots', body)))) open.value = false
}
const toggle = (b) => run(() => api.put(`/feishu/bots/${b.id}`, { ...bodyOf(b), enabled: !b.enabled }))
async function remove(b) {
  await confirmBox(t('fsb.delConfirm', { n: nameOf(b) }), t('common.delete'), { type: 'warning' })
  await run(() => api.delete(`/feishu/bots/${b.id}`, { params: { rev: data.value.rev } }))
}
async function test(b) {
  if (testing.value !== null) return
  testing.value = b.id
  try {
    await api.post(`/feishu/bots/${b.id}/test`, null, SLOW)
    ElMessage.success(t('fsb.testSent'))
  } catch { /* 错误已统一提示 */ } finally {
    testing.value = null
    await load() // 失败也要刷新「最近发送」
  }
}
const actions = (b) => [
  { label: t('fsb.test'), type: 'primary', onClick: () => test(b) },
  { label: t('common.edit'), type: 'primary', onClick: () => edit(b) },
  { label: t(b.enabled ? 'fsb.disable' : 'fsb.enable'), type: '', onClick: () => toggle(b) },
  { label: t('common.delete'), type: 'danger', onClick: () => remove(b) },
]
</script>

<template>
  <div id="feishu" ref="box" class="feishu-bots">
    <el-card shadow="never">
      <template #header>
        <div class="hd">
          <b>{{ t('fsb.title') }}</b>
          <span class="hd-r">
            <span v-if="data && full" class="muted">{{ t('fsb.full', { n: data.max }) }}</span>
            <el-button size="small" type="primary" :disabled="!data || full" @click="edit(null)">{{ t('fsb.add') }}</el-button>
          </span>
        </div>
      </template>
      <SharedNote />
      <p class="muted intro">{{ t('fsb.intro') }}</p>
      <template v-if="data">
        <p v-if="!data.items.length" class="muted">{{ t('fsb.none') }}</p>
        <div v-for="b in data.items" :key="b.id" :class="['bot', { off: !b.enabled }]">
          <div class="bot-main">
            <div class="bot-name">
              <b>{{ nameOf(b) }}</b>
              <el-tag v-if="b.shared && b.name" size="small" type="info">{{ t('fsb.sharedTag') }}</el-tag>
              <el-tag size="small" :type="b.enabled ? 'success' : 'info'">{{ t(b.enabled ? 'fsb.on' : 'fsb.off') }}</el-tag>
              <span v-if="b.url_hint" class="muted">{{ b.url_hint }}</span>
              <span v-else class="bad">{{ t('fsb.urlBad') }}</span>
            </div>
            <div v-if="b.topics.length" class="line"><span class="muted">{{ t('fsb.reports') }}</span>{{ b.topics.map((k) => t(`fsb.topic.${k}`)).join(' / ') }}</div>
            <div v-if="b.kinds.length" class="line"><span class="muted">{{ t('fsb.alarms') }}</span>{{ b.kinds.map((k) => t(`fsb.kind.${k}`)).join(' / ') }} · {{ sourceText(b) }}</div>
            <div v-if="b.enabled && inactive(b)" class="line warn">{{ t('fsb.inactive', { x: inactive(b) }) }}</div>
            <div class="line">
              <span class="muted">{{ t('fsb.last') }}</span>
              <span v-if="!b.last" class="muted">{{ t('fsb.lastNone') }}</span>
              <span v-else :class="b.last.ok ? 'good' : 'bad'">{{ fmtFull(b.last.at) }} {{ b.last.ok ? t('fsb.lastOk') : t('fsb.lastBad', { x: b.last.error || '' }) }}</span>
            </div>
          </div>
          <RowActions :items="actions(b)" />
        </div>
        <p v-if="data.items.some((b) => b.enabled && inactive(b))" class="muted">{{ t('fsb.inactiveHint') }}</p>
      </template>
    </el-card>

    <el-dialog v-model="open" data-enter="ctrl" :title="editing ? nameOf(editing) : t('fsb.add')" width="min(620px, 94vw)" append-to-body>
      <el-form label-position="top" @submit.prevent>
        <p v-if="editing?.shared" class="muted">{{ t('fsb.sharedHint') }}</p>
        <ol v-if="!editing" class="steps muted"><li>{{ t('fsb.step1') }}</li><li>{{ t('fsb.step2') }}</li></ol>
        <el-form-item :label="t('fsb.name')"><el-input v-model="form.name" maxlength="80" :placeholder="t(editing?.shared ? 'fsb.shared' : 'fsb.namePh')" /></el-form-item>
        <el-form-item :label="t('fsb.url')">
          <el-input v-model="form.url" maxlength="500" autocomplete="off"
                    :placeholder="!editing ? 'https://open.feishu.cn/open-apis/bot/v2/hook/…' : editing.url_hint ? t('fsb.urlKeep', { hint: editing.url_hint }) : t('fsb.urlBad')" />
        </el-form-item>
        <el-form-item :label="t('fsb.secret')">
          <el-input v-model="form.secret" type="password" show-password maxlength="200" autocomplete="new-password" :disabled="form.clearSecret"
                    :placeholder="t(editing?.has_secret ? 'fsb.secretKeep' : 'fsb.secretPh')" />
          <el-checkbox v-if="editing?.has_secret" v-model="form.clearSecret">{{ t('fsb.secretClear') }}</el-checkbox>
        </el-form-item>
        <el-form-item :label="t('fsb.reports')">
          <el-checkbox-group v-model="form.topics" v-rove>
            <el-checkbox v-for="k in TOPICS" :key="k" :value="k">{{ t(`fsb.topic.${k}`) }}</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-form-item :label="t('fsb.alarms')">
          <el-checkbox-group v-model="form.kinds" v-rove>
            <el-checkbox v-for="k in KINDS" :key="k" :value="k">{{ t(`fsb.kind.${k}`) }}</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-form-item v-if="sourceCodes.length" :label="t('fsb.sources')">
          <el-checkbox-group v-model="form.sources" v-rove :disabled="!form.kinds.length">
            <el-checkbox v-for="c in sourceCodes" :key="c" :value="c">{{ sourceName(c) }}</el-checkbox>
          </el-checkbox-group>
          <span class="muted hint">{{ t('fsb.sourcesHint') }}</span>
        </el-form-item>
        <el-form-item :label="t('fsb.lang')">
          <el-select v-model="form.lang" style="width: 160px">
            <el-option v-for="l in LANGS" :key="l.code" :label="l.label" :value="l.code" />
          </el-select>
          <span class="muted hint">{{ t('fsb.langHint') }}</span>
        </el-form-item>
        <el-form-item :label="t('fsb.enable')"><el-switch v-model="form.enabled" /></el-form-item>
      </el-form>
      <template #footer>
        <span :class="['bad need', { hide: form.topics.length || form.kinds.length }]">{{ t('fsb.nothing') }}</span>
        <el-button @click="open = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="busy" :disabled="!ready" @click="save">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.feishu-bots { margin-bottom: 12px; scroll-margin-top: 70px; }
.hd { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.hd-r { display: inline-flex; align-items: center; gap: 10px; }
.muted { color: var(--el-text-color-secondary); font-size: 13px; }
.intro { margin: 0 0 8px; }
.bot { display: flex; justify-content: space-between; align-items: center; gap: 16px; padding: 10px 0; border-top: 1px solid var(--line-soft); }
.bot.off .bot-name b { color: var(--el-text-color-secondary); }
.bot-main { min-width: 0; }
.bot-name { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.line > .muted:first-child { margin-right: 4px; }
.line { font-size: 13px; line-height: 1.7; overflow-wrap: anywhere; }
.good { color: var(--el-color-success); }
.bad { color: var(--el-color-danger); font-size: 13px; }
.warn { color: var(--el-color-warning); }
.hint { width: 100%; line-height: 1.5; }
.steps { padding-left: 20px; margin: 0 0 12px; line-height: 1.7; }
.need { margin-right: 12px; }
.need.hide { visibility: hidden; }
@media (max-width: 700px) { .bot { flex-direction: column; align-items: stretch; gap: 6px; } }
</style>
