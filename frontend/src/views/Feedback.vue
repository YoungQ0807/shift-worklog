<script setup>
// 意见反馈（系统管理员）：看大家提的问题和建议，改状态、写回复
import { onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElDialog, ElForm, ElFormItem, ElInput, ElMessage, ElOption, ElRadioButton, ElRadioGroup, ElSelect } from 'element-plus'
import api from '../api'
import FeedbackItem from '../components/FeedbackItem.vue'

const { t, locale } = useI18n()
const PAGE = 30
const STATUSES = ['new', 'doing', 'done', 'declined']
const filters = reactive({ status: 'new', kind: 'all' })
const rows = ref([])
const total = ref(0)
const counts = ref({})
const loading = ref(false)
let run = 0
async function load(append = false) {
  const mine = ++run
  loading.value = true
  try {
    const params = { limit: PAGE, offset: append ? rows.value.length : 0 }
    if (filters.status) params.status = filters.status
    if (filters.kind !== 'all') params.kind = filters.kind
    const { data } = await api.get('/feedback', { params })
    if (mine !== run) return // 期间又换了筛选
    const have = new Set(append ? rows.value.map((x) => x.id) : [])
    rows.value = [...(append ? rows.value : []), ...data.items.filter((x) => !have.has(x.id))]
    total.value = data.total
    counts.value = data.counts
  } finally {
    if (mine === run) loading.value = false
  }
}
watch(filters, () => load())
onMounted(() => load())
const sum = () => STATUSES.reduce((n, s) => n + (counts.value[s] || 0), 0)

const dialog = ref(false)
const saving = ref(false)
const form = reactive({ id: 0, status: 'new', reply: '', was: '' })
function edit(x) {
  const reply = x.reply[locale.value] || x.reply[x.reply_lang] || ''
  Object.assign(form, { id: x.id, status: x.status, reply, was: reply })
  dialog.value = true
}
async function save() {
  saving.value = true
  try {
    const body = { status: form.status, lang: locale.value }
    if (form.reply !== form.was) body.reply = form.reply
    await api.patch(`/feedback/${form.id}`, body)
    dialog.value = false
    ElMessage.success(t('common.saved'))
    await load()
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="page feedback-page">
    <h1 class="page-title">{{ t('fb.title') }}</h1>
    <div class="fb-filters">
      <el-radio-group v-model="filters.status">
        <el-radio-button value="">{{ t('fb.all') }} ({{ sum() }})</el-radio-button>
        <el-radio-button v-for="s in STATUSES" :key="s" :value="s">{{ t(`fb.status.${s}`) }} ({{ counts[s] || 0 }})</el-radio-button>
      </el-radio-group>
      <el-select v-model="filters.kind" class="fb-kind">
        <el-option value="all" :label="t('fb.allKinds')" />
        <el-option v-for="k in ['problem', 'suggestion']" :key="k" :value="k" :label="t(`fb.kind.${k}`)" />
      </el-select>
    </div>
    <div v-rove v-loading="loading" class="fb-list">
      <div v-if="!rows.length && !loading" class="fb-none">{{ t('fb.none') }}</div>
      <FeedbackItem v-for="x in rows" :key="x.id" :item="x" admin>
        <template #action><el-button size="small" type="primary" plain @click="edit(x)">{{ t('fb.handle') }}</el-button></template>
      </FeedbackItem>
      <el-button v-if="rows.length < total" text @click="load(true)">{{ t('fb.more') }} ({{ rows.length }}/{{ total }})</el-button>
    </div>

    <el-dialog v-model="dialog" data-enter="ctrl" :title="`${t('fb.handle')} #${form.id}`" width="min(520px, 94vw)" :close-on-click-modal="false">
      <el-form label-position="top">
        <el-form-item>
          <el-radio-group v-model="form.status">
            <el-radio-button v-for="s in STATUSES" :key="s" :value="s">{{ t(`fb.status.${s}`) }}</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item :label="t('fb.reply')">
          <el-input v-model="form.reply" type="textarea" :rows="4" maxlength="5000" />
          <small class="fb-hint">{{ t('fb.replyHint') }}</small>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="saving" @click="save">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.fb-filters { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 12px; }
.fb-kind { width: 200px; }
.fb-list { min-height: 200px; }
.fb-none { color: var(--el-text-color-secondary); padding: 40px 0; text-align: center; }
.fb-hint { color: var(--el-text-color-secondary); }
</style>
