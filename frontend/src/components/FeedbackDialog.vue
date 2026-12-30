<script setup>
// 顶栏「意见反馈」弹窗：写反馈 + 我的反馈。不离开当前页面；关掉弹窗再打开，写了一半的内容还在。
import { reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { ElButton, ElDialog, ElInput, ElMessage, ElRadioButton, ElRadioGroup, ElTabPane, ElTabs } from 'element-plus'
import api from '../api'
import { inApp } from '../nativeApp'
import { uuid } from '../offline'
import { preparePhotos } from '../photo'
import { useNarrow } from '../rowActions'
import FeedbackItem from './FeedbackItem.vue'
import LocalPhotos from './LocalPhotos.vue'
import PhotoPicker from './PhotoPicker.vue'

const MAX = 5 // 和后端 routers/feedback.py 的 MAX_PHOTOS 一致
const { t, locale } = useI18n()
const route = useRoute()
const narrow = useNarrow()
const visible = ref(false)
const tab = ref('write')
const form = reactive({ client_id: uuid(), kind: 'problem', content: '', photos: [] })
const sending = ref(false)
const preparing = ref(false)

const rows = ref([])
const state = ref('loading') // loading / ok / fail
async function loadMine() {
  state.value = 'loading'
  try {
    rows.value = (await api.get('/feedback/mine', { silent: true })).data
    state.value = 'ok'
  } catch { state.value = 'fail' }
}
function changeTab(name) { if (name === 'mine') loadMine() }
function open() {
  tab.value = 'write'
  visible.value = true
}
defineExpose({ open })

async function pick(files) {
  const room = MAX - form.photos.length
  if (files.length > room) ElMessage.warning(t('fb.tooMany', { n: MAX }))
  if (room <= 0) return
  preparing.value = true
  try { form.photos.push(...await preparePhotos(files.slice(0, room))) } finally { preparing.value = false }
}

async function send() {
  sending.value = true
  const fd = new FormData()
  for (const [k, v] of Object.entries({
    client_id: form.client_id, kind: form.kind, content: form.content, lang: locale.value,
    page: route.fullPath, device: inApp ? 'app' : narrow.value ? 'phone' : 'computer',
  })) fd.append(k, v)
  for (const p of form.photos) fd.append('files', p.blob, p.name)
  try {
    await api.post('/feedback', fd, { timeout: 120000, silent: !navigator.onLine })
  } catch (e) {
    if (!e.response && !navigator.onLine) ElMessage.warning(t('fb.offline'))
    return // 内容留着，client_id 不变：再点一次不会重复
  } finally {
    sending.value = false
  }
  Object.assign(form, { client_id: uuid(), kind: 'problem', content: '', photos: [] })
  ElMessage.success(t('fb.sent'))
  visible.value = false
}
</script>

<template>
  <el-dialog v-model="visible" data-enter="ctrl" :title="t('fb.title')" width="min(560px, 94vw)" top="6vh" append-to-body
             :close-on-click-modal="false" class="feedback-dialog">
    <el-tabs v-model="tab" @tab-change="changeTab">
      <el-tab-pane name="write" :label="t('fb.write')">
        <div class="fb-body">
          <el-radio-group v-model="form.kind">
            <el-radio-button v-for="k in ['problem', 'suggestion']" :key="k" :value="k">{{ t(`fb.kind.${k}`) }}</el-radio-button>
          </el-radio-group>
          <el-input v-model="form.content" type="textarea" :rows="6" maxlength="5000" resize="none" class="fb-text"
                    :placeholder="t(form.kind === 'problem' ? 'fb.phProblem' : 'fb.phSuggestion')" />
          <div class="fb-label">{{ t('fb.photos', { n: MAX }) }}</div>
          <PhotoPicker @pick="pick" />
          <LocalPhotos :photos="form.photos" :badge="t('fb.photoWait')" @remove="(i) => form.photos.splice(i, 1)" />
          <div class="fb-foot">
            <small>{{ t('fb.auto') }}</small>
            <el-button class="kb-main" type="primary" :loading="sending" :disabled="!form.content.trim() || preparing" @click="send">{{ t('fb.send') }}</el-button>
          </div>
        </div>
      </el-tab-pane>
      <el-tab-pane name="mine" :label="t('fb.mine')">
        <div class="fb-body">
          <div v-if="state === 'fail'" class="fb-empty">{{ t('fb.loadFail') }} <el-button link type="primary" @click="loadMine">{{ t('fb.retry') }}</el-button></div>
          <div v-else-if="state === 'ok' && !rows.length" class="fb-empty">{{ t('fb.noneMine') }}</div>
          <template v-else-if="state === 'ok'"><FeedbackItem v-for="x in rows" :key="x.id" :item="x" /></template>
        </div>
      </el-tab-pane>
    </el-tabs>
  </el-dialog>
</template>

<style scoped>
/* 两个标签一样高，切换、加图片时弹窗不跳 */
.fb-body { height: min(410px, 64vh); overflow-y: auto; display: flex; flex-direction: column; }
.fb-text { margin: 12px 0; flex: none; }
.fb-label { font-size: 13px; color: var(--el-text-color-regular); margin-bottom: 6px; }
.fb-foot { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: auto; padding-top: 12px;
  position: sticky; bottom: 0; background: var(--el-bg-color); }
.fb-foot small { color: var(--el-text-color-secondary); line-height: 1.4; }
.fb-empty { color: var(--el-text-color-secondary); padding: 24px 0; text-align: center; }
.fb-body > :deep(.fb-item) { flex: none; }
</style>
