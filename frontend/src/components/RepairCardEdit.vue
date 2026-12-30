<script setup>
// 改维修经验卡：用当前界面语言写，只把改过的栏目发出去（没改的栏目译文不动）
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElDialog, ElForm, ElFormItem, ElInput } from 'element-plus'
import { confirmBox } from '../confirm'
import { localText } from '../i18n'

const props = defineProps({ card: { type: Object, required: true }, saving: { type: Boolean, default: false } })
const emit = defineEmits(['save'])
const open = defineModel({ type: Boolean })
const { t, locale } = useI18n()
const FIELDS = ['phenomenon', 'cause', 'action', 'result']
const form = reactive({ phenomenon: '', cause: '', action: '', result: '' })
let before = {}
let rev // 打开时的版本：中间列表刷新过、别人改过，保存时服务器会拒绝，不会盖掉
const lang = ref('zh')
watch(open, (v) => {
  if (!v) return
  lang.value = locale.value
  rev = props.card.rev
  before = Object.fromEntries(FIELDS.map((f) => [f, props.card.fields[f] ? localText(props.card.fields[f], props.card.source_lang).text || '' : '']))
  Object.assign(form, before)
})
const changed = () => Object.fromEntries(FIELDS.filter((f) => form[f].trim() !== before[f].trim()).map((f) => [f, form[f].trim()]))
const empty = computed(() => FIELDS.every((f) => !form[f].trim()))
const confirmed = computed(() => props.card.status === 'confirmed')
function save(action) {
  const fields = changed()
  const any = Object.keys(fields).length > 0
  if (!any && action === 'save') { open.value = false; return }
  emit('save', { rev, action, lang: any ? lang.value : null, fields: any ? fields : null })
}
async function close(done) {
  if (props.saving) return
  if (Object.keys(changed()).length) { try { await confirmBox(t('rcard.leave'), { type: 'warning' }) } catch { return } }
  done()
}
</script>

<template>
  <el-dialog v-model="open" class="rcard-edit" data-enter="ctrl" :title="`${t('rcard.title')} · ${card.equipment.code}`" width="min(640px, 96vw)" top="5vh"
             append-to-body :close-on-click-modal="false" :before-close="close">
    <p class="rce-hint">{{ t('rcard.editHint') }}</p>
    <el-form label-position="top" :disabled="saving" @submit.prevent>
      <el-form-item v-for="f in FIELDS" :key="f" :label="t('rcard.' + f)">
        <el-input v-model="form[f]" type="textarea" :rows="3" maxlength="2000" :placeholder="t('rcard.ph.' + f)" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button :disabled="saving" @click="close(() => (open = false))">{{ t('common.cancel') }}</el-button>
      <el-button v-if="!confirmed" class="kb-main" :disabled="saving" @click="save('save')">{{ t('rcard.saveDraft') }}</el-button>
      <el-button type="primary" :loading="saving" :disabled="empty" @click="save(confirmed ? 'save' : 'confirm')">{{ t(confirmed ? 'common.save' : 'rcard.confirm') }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.rce-hint { color: var(--el-text-color-secondary); font-size: 12px; margin: 0 0 8px; }
.rcard-edit .el-form-item { margin-bottom: 12px; }
</style>
