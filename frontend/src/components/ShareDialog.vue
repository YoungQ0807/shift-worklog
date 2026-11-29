<script setup>
// 「分享到微信」：预览这条任务画成的图（照片 + 文字），选卡片上写哪几种语言，然后用手机的分享菜单发到微信群（见 shareCard.js）
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { appTitle } from '../branding'
import { localName } from '../i18n'
import { useAuth } from '../stores/auth'
import { buildTaskCard, canShareNatively, isOldApp, shareImage } from '../shareCard'

const props = defineProps({ task: { type: Object, default: null } })
const visible = defineModel({ type: Boolean })
const { t } = useI18n()
const auth = useAuth()

// 卡片上的语言：群里中方、塞方都有，默认中文 + 塞语；记住上次选的（只存在这台手机上）
const OPTIONS = { 'zh,sr': ['zh', 'sr'], zh: ['zh'], sr: ['sr'], en: ['en'] }
const saved = (() => { try { return localStorage.getItem('shareLangs') } catch { return null } })()
const langKey = ref(OPTIONS[saved] ? saved : 'zh,sr')
const preview = ref('') // 预览图地址
const blob = ref(null)
const building = ref(false)
const sending = ref(false)
const native = canShareNatively()
const oldApp = isOldApp() // 旧版 App：不能分享，提示先更新

const teamName = (id, lang) => {
  const tm = auth.teamById(id)
  return tm ? (tm[`name_${lang}`] || localName(tm)) : ''
}

async function build() {
  if (!props.task) return
  building.value = true
  try {
    const langs = OPTIONS[langKey.value]
    blob.value = await buildTaskCard(props.task, langs, { teamName, appName: appTitle(langs[0]) })
    if (preview.value) URL.revokeObjectURL(preview.value)
    preview.value = URL.createObjectURL(blob.value)
  } catch {
    ElMessage.error(t('share.buildFailed'))
  } finally {
    building.value = false
  }
}
watch(() => [visible.value, props.task?.id, props.task?.updated_at], ([v]) => { if (v) build() })
watch(langKey, (k) => {
  try { localStorage.setItem('shareLangs', k) } catch { /* 存不上就算了 */ }
  if (visible.value) build()
})

async function send() {
  if (!blob.value) return
  sending.value = true
  try {
    const r = await shareImage(blob.value, `task-${props.task.id}.jpg`, t('share.title'))
    if (r === 'old_app') ElMessage.warning({ message: t('share.oldApp'), duration: 6000 })
    else if (r === 'downloaded') ElMessage.success(t('share.downloaded'))
    else if (r === 'failed') ElMessage.error(t('share.failed'))
    if (r === 'shared' || r === 'downloaded') visible.value = false
  } catch {
    ElMessage.error(t('share.failed'))
  } finally {
    sending.value = false
  }
}
const sendLabel = computed(() => (native || oldApp ? t('share.send') : t('share.download')))
</script>

<template>
  <el-dialog v-model="visible" :title="t('share.title')" width="min(520px, 94vw)" append-to-body class="share-dlg">
    <el-radio-group v-model="langKey" size="small" class="share-langs">
      <el-radio-button value="zh,sr">中文 + Srpski</el-radio-button>
      <el-radio-button value="zh">中文</el-radio-button>
      <el-radio-button value="sr">Srpski</el-radio-button>
      <el-radio-button value="en">English</el-radio-button>
    </el-radio-group>
    <!-- 预览：固定最大高度，生成中 / 换语言时不跳 -->
    <div v-loading="building" class="share-preview">
      <img v-if="preview" :src="preview" alt="" />
    </div>
    <p :class="['share-hint', { warn: oldApp }]">{{ oldApp ? t('share.oldApp') : native ? t('share.hint') : t('share.hintDesktop') }}</p>
    <template #footer>
      <el-button @click="visible = false">{{ t('common.cancel') }}</el-button>
      <el-button type="success" :loading="sending" :disabled="building || !blob || oldApp" @click="send">{{ sendLabel }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.share-langs { margin-bottom: 10px; }
.share-preview { height: min(58vh, 560px); overflow: auto; background: #f4f5f7; border-radius: 6px; text-align: center; }
.share-preview img { width: 100%; display: block; }
.share-hint { color: #909399; font-size: 13px; line-height: 1.5; margin: 8px 0 0; min-height: 3em; }
.share-hint.warn { color: #e6a23c; }
</style>
