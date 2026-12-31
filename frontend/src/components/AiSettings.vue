<script setup>
// 系统设置 → AI 接口：地址、Key，以及每项 AI 功能用哪个模型、要不要思考（只有系统管理员）
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElAlert, ElButton, ElCard, ElForm, ElFormItem, ElInput, ElMessage,
  ElOption, ElSelect, ElSwitch,
} from 'element-plus'
import api from '../api'
import { translateError } from '../apiErrors'
import { confirmBox } from '../confirm'

const cur = defineModel({ type: Object, default: null }) // 服务器上当前生效的
const { t, locale } = useI18n()
const form = reactive({ provider: 'deepseek', base_url: '', translate_model: '', analysis_model: '', api_key: '', features: {} })
const models = ref([])
let modelsNo = 0
const busy = reactive({ test: false, save: false, models: false })
const testResult = ref(null)
// 默认跟「常用模型」的功能，其余跟「分析模型」（和后端 llm_config.FEATURES 一致）
const QUICK = ['translate', 'drawing', 'assistant', 'import']

const host = (u) => { try { return new URL(u).hostname } catch { return '' } }
// 协议、主机、端口都一样才算同一家，和后端一致
const origin = (u) => { try { return new URL(u).origin } catch { return '' } }
// 换了接口地址就必须填新 Key（服务器同样会拦）
const needKey = computed(() => cur.value && origin(form.base_url) !== origin(cur.value.base_url) && !form.api_key.trim())
// 按保存后会怎么发来判断：测试和保存都用服务商的预设，不看 .env 里的附加参数
const thinkingOk = computed(() => !!cur.value && cur.value.presets[form.provider].thinking)
const defaultModel = (key) => (!QUICK.includes(key) && form.analysis_model) || form.translate_model
const check = (key) => testResult.value?.checks?.find((c) => c.features.includes(key))
const seconds = (ms) => `${(ms / 1000).toFixed(1)} s`
const errText = (e) => translateError(e || '', locale.value, t)
const failed = computed(() => (testResult.value?.checks || []).filter((c) => !c.ok && !c.features.includes('translate')))

let lastHost = ''
// 换了服务：填给上一家的 Key 不能发给这一家，别家也没有这些模型
function hostChanged() {
  if (origin(form.base_url) === lastHost) return
  lastHost = origin(form.base_url)
  form.api_key = ''
  for (const f of Object.values(form.features)) f.model = ''
  modelsNo++
  models.value = []
}

function fill(data) {
  cur.value = data
  lastHost = origin(data.base_url)
  Object.assign(form, {
    provider: data.provider, base_url: data.base_url, translate_model: data.translate_model,
    analysis_model: data.analysis_model, api_key: '',
    features: Object.fromEntries(data.features.map((f) => [f.key, { model: f.model, thinking: f.thinking }])),
  })
}
async function load() {
  fill((await api.get('/settings/llm')).data)
}

function changeProvider(p) {
  const preset = cur.value.presets[p]
  form.base_url = preset.base_url
  form.translate_model = preset.translate_model
  form.analysis_model = preset.analysis_model
  hostChanged()
}
// 改了设置，之前的测试结果就不算数了；还没回来的也不要
let testNo = 0
watch(form, () => { testNo++; testResult.value = null }, { deep: true })

const payload = () => ({
  ...form,
  translate_model: form.translate_model || '',
  analysis_model: form.analysis_model || '',
  api_key: form.api_key.trim() || null,
  features: Object.fromEntries(Object.entries(form.features).map(([k, f]) => [k, { model: f.model || '', thinking: f.thinking }])),
})

// 问答会带工单、人员、设备、网络资料：发给外部服务默认关，打开要确认
async function setExternal(allowed) {
  if (allowed) await confirmBox(t('sys.extQaConfirm'), t('sys.extQa'), { type: 'warning' })
  cur.value = { ...cur.value, external_qa: (await api.put('/settings/llm/external-qa', { allowed })).data.external_qa }
  ElMessage.success(t('common.saved'))
}
async function fetchModels() {
  busy.models = true
  const no = ++modelsNo
  try {
    const { data } = await api.post('/settings/llm/models', payload())
    if (no !== modelsNo) return // 等的时候换了服务
    models.value = data
    ElMessage.success(t('sys.models', { n: models.value.length }))
  } finally {
    busy.models = false
  }
}
async function test() {
  busy.test = true
  testResult.value = null
  const no = ++testNo
  try {
    const { data } = await api.post('/settings/llm/test', payload(), { timeout: 120000 })
    if (no === testNo) testResult.value = data
  } finally {
    busy.test = false
  }
}
async function save() {
  busy.save = true
  try {
    fill((await api.put('/settings/llm', payload())).data)
    ElMessage.success(t('common.saved'))
  } finally {
    busy.save = false
  }
}
async function reset() {
  await confirmBox(t('sys.confirmReset'), t('sys.reset'), { type: 'warning' })
  fill((await api.delete('/settings/llm')).data)
  models.value = []
  ElMessage.success(t('common.saved'))
}
onMounted(load)
</script>

<template>
  <el-card v-if="cur" shadow="never" class="mb ai-settings">
    <template #header>
      <div class="hdr">
        <b>{{ t('sys.ai') }}</b>
        <span class="muted">{{ t('sys.source') }}：{{ cur.source === 'db' ? t('sys.srcDb') : t('sys.srcEnv') }} · {{ host(cur.base_url) }}</span>
      </div>
    </template>
    <el-alert :title="t('sys.fixedNote')" type="info" :closable="false" show-icon class="mb" />
    <div class="ext-qa">
      <el-switch :model-value="cur.local || cur.external_qa" :disabled="cur.local" :aria-label="t('sys.extQa')"
                 :before-change="() => setExternal(!cur.external_qa).then(() => false, () => false)" />
      <div><b>{{ t('sys.extQa') }}</b><div class="muted">{{ cur.local ? t('sys.extQaLocal') : t('sys.extQaNote') }}</div></div>
    </div>
    <el-form label-width="auto" label-position="left" class="ai-form" style="max-width: 640px">
      <el-form-item :label="t('sys.provider')">
        <el-select v-model="form.provider" style="width: 100%" @change="changeProvider">
          <el-option value="deepseek" :label="t('sys.deepseek')" />
          <el-option value="openai_compatible" :label="t('sys.other')" />
        </el-select>
      </el-form-item>
      <el-form-item :label="t('sys.baseUrl')">
        <el-input v-model="form.base_url" placeholder="https://api.example.com/v1" @change="hostChanged" />
      </el-form-item>
      <el-form-item :label="t('sys.apiKey')" :error="needKey ? t('sys.keyRequired') : ''">
        <el-input v-model="form.api_key" type="password" show-password autocomplete="new-password"
                  :placeholder="!cur.api_key_set ? t('sys.keyNone') : cur.source === 'env' ? t('sys.keyEnv', { hint: cur.api_key_hint }) : t('sys.keySet', { hint: cur.api_key_hint })" />
      </el-form-item>
      <el-form-item :label="t('sys.translateModel')">
        <div class="row">
          <el-select v-model="form.translate_model" filterable allow-create default-first-option style="flex: 1">
            <el-option v-for="m in models" :key="m" :label="m" :value="m" />
          </el-select>
          <el-button :loading="busy.models" :disabled="needKey" @click="fetchModels">{{ t('sys.fetchModels') }}</el-button>
        </div>
      </el-form-item>
      <el-form-item :label="t('sys.analysisModel')">
        <el-select v-model="form.analysis_model" filterable allow-create default-first-option style="width: 100%">
          <el-option v-for="m in models" :key="m" :label="m" :value="m" />
        </el-select>
      </el-form-item>
    </el-form>

    <h4 class="feat-title">{{ t('sys.featTitle') }}</h4>
    <p class="muted feat-hint">{{ thinkingOk ? t('sys.featHint') : t('sys.noThinking') }}</p>
    <div class="feats">
      <div class="feat feat-head muted">
        <span>{{ t('sys.featName') }}</span><span>{{ t('sys.featModel') }}</span><span>{{ t('sys.thinking') }}</span><span>{{ t('sys.testCol') }}</span>
      </div>
      <div v-for="f in cur.features" :key="f.key" class="feat">
        <div class="feat-name">{{ t(`sys.feat.${f.key}`) }}<div class="muted">{{ t(`sys.featNote.${f.key}`) }}</div></div>
        <el-select v-model="form.features[f.key].model" class="feat-model" filterable allow-create default-first-option clearable
                   :empty-values="[null, undefined, '']" :value-on-clear="''" :aria-label="`${t(`sys.feat.${f.key}`)} · ${t('sys.featModel')}`"
                   :placeholder="t('sys.useDefault', { m: defaultModel(f.key) })">
          <el-option v-for="m in models" :key="m" :label="m" :value="m" />
        </el-select>
        <label class="feat-think">
          <el-switch v-model="form.features[f.key].thinking" :disabled="!thinkingOk" :aria-label="`${t(`sys.feat.${f.key}`)} · ${t('sys.thinking')}`" />
          <span class="feat-think-label">{{ t('sys.thinking') }}</span>
        </label>
        <span class="feat-check" :class="{ bad: check(f.key) && !check(f.key).ok }">
          <template v-if="check(f.key)">{{ check(f.key).ok ? `✓ ${seconds(check(f.key).latency_ms)}` : `✗ ${t('sys.testBad')}` }}</template>
        </span>
      </div>
    </div>

    <div class="btns">
      <el-button :loading="busy.test" :disabled="needKey || !form.translate_model" @click="test">{{ t('sys.test') }}</el-button>
      <el-button type="primary" :loading="busy.save" :disabled="needKey || !form.translate_model" @click="save">{{ t('sys.save') }}</el-button>
      <el-button :disabled="cur.source !== 'db'" type="danger" plain @click="reset">{{ t('sys.reset') }}</el-button>
      <span class="muted">{{ busy.test ? t('sys.testing') : t('sys.saveHint') }}</span>
    </div>

    <!-- 高度固定，测试前后下面的卡片不动 -->
    <div class="res-area"><template v-if="testResult">
      <el-alert v-if="testResult.zh" :type="testResult.ok ? 'success' : 'warning'" :closable="false" show-icon class="res"
                :title="`${t('sys.testOk', { ms: testResult.latency_ms })} · ${testResult.model}`">
        <div class="sample">
          <div>zh：{{ testResult.zh }}</div>
          <div>sr：{{ testResult.sr }}</div>
          <div>en：{{ testResult.en }}</div>
        </div>
      </el-alert>
      <el-alert v-else type="error" :closable="false" show-icon class="res" :title="`${t('sys.testFail')} · ${testResult.model}`" :description="errText(testResult.error)" />
      <el-alert v-for="c in failed" :key="c.model + c.thinking" type="error" :closable="false" show-icon class="res"
                :title="`${t('sys.testFail')} · ${c.model}${c.thinking ? ` · ${t('sys.thinking')}` : ''}`" :description="errText(c.error)" />
    </template></div>
  </el-card>
</template>

<style scoped>
.mb { margin-bottom: 12px; }
.ext-qa { display: flex; gap: 10px; align-items: flex-start; margin-bottom: 16px; max-width: 640px; line-height: 1.5; }
.hdr { display: flex; gap: 12px; align-items: baseline; flex-wrap: wrap; }
.muted { color: var(--el-text-color-secondary); font-size: 13px; font-weight: normal; }
.row { display: flex; gap: 8px; width: 100%; }
.btns { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-top: 16px; }
.btns .el-button + .el-button { margin-left: 0; }
.sample { font-size: 13px; line-height: 1.7; margin-top: 4px; }
.res-area { height: 130px; margin-top: 10px; overflow-y: auto; }
.res + .res { margin-top: 8px; }
.feat-title { margin: 8px 0 4px; }
.feat-hint { margin: 0 0 8px; line-height: 1.5; }
.feats { max-width: 860px; }
.feat { display: grid; grid-template-columns: minmax(0, 1fr) 270px 90px 90px; gap: 12px; align-items: center; padding: 8px 0; border-bottom: 1px solid var(--el-border-color-lighter); }
.feat-name .muted { font-size: 12px; line-height: 1.4; }
.feat-think { display: flex; gap: 8px; align-items: center; min-height: 32px; }
.feat-think-label { display: none; }
.feat-check { color: var(--ok-text); font-size: 13px; white-space: nowrap; }
.feat-check.bad { color: var(--bad-text); }
@media (max-width: 760px) {
  .ai-form :deep(.el-form-item) { display: block; }
  .ai-form :deep(.el-form-item__label-wrap) { margin-left: 0 !important; }
  .res-area { height: 220px; }
  .feat { grid-template-columns: minmax(0, 1fr) 80px; gap: 6px 12px; }
  .feat-head { display: none; }
  .feat-name, .feat-model { grid-column: 1 / -1; }
  .feat-think-label { display: inline; font-size: 13px; }
}
</style>
