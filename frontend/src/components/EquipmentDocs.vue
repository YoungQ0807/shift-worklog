<script setup>
// 设备资料（图纸、说明书）：所有人能看、下载；能管这台设备的人能上传、删除。
// PDF / Word / 文本会抽出文字给 AI 问答查；图片、CAD 图纸只保存文件。
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElAlert, ElButton, ElDrawer, ElInput, ElMessage, ElMessageBox, ElOption, ElSelect, ElTag,
} from 'element-plus'
import api, { download } from '../api'
import { localText } from '../i18n'

const props = defineProps({ equipment: { type: Object, default: null } })
const canManage = ref(false) // 角色权限「设备资料（上传、删除）」，服务器按这台设备的车间判断
const open = defineModel({ type: Boolean })
const { t } = useI18n()
const rows = ref([])
const loading = ref(false)
const uploading = ref(false)
const title = ref('')
const kind = ref('manual')
const fileInput = ref(null)
const ACCEPT = '.pdf,.docx,.doc,.xlsx,.xls,.txt,.png,.jpg,.jpeg,.webp,.dwg,.dxf,.zip'
const label = computed(() => props.equipment ? `${props.equipment.code} · ${localText(props.equipment.name, props.equipment.source_lang).text}` : '')

async function load() {
  if (!props.equipment) return
  loading.value = true
  try {
    const { data } = await api.get(`/equipment/${props.equipment.id}/docs`)
    rows.value = data.items
    canManage.value = data.can_upload
  } finally {
    loading.value = false
  }
}
watch(open, (v) => { if (v) { rows.value = []; title.value = ''; load() } })

function size(n) {
  return n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`
}

async function onFile(e) {
  const f = e.target.files?.[0]
  e.target.value = ''
  if (!f) return
  if (f.size > 200 * 1048576) { ElMessage.error(t('docs.tooLarge')); return }
  const fd = new FormData()
  fd.append('file', f)
  fd.append('title', title.value.trim())
  fd.append('kind', kind.value)
  uploading.value = true
  try {
    const r = await api.post(`/equipment/${props.equipment.id}/docs`, fd, { timeout: 1800000 })
    ElMessage.success(r.data.text_status === 'ok' ? t('docs.uploadedText') : t('docs.uploadedNoText'))
    title.value = ''
    await load()
  } catch { /* api.js 已经提示了错误 */
  } finally {
    uploading.value = false
  }
}

async function remove(row) {
  await ElMessageBox.confirm(t('docs.confirmDelete', { name: row.title }), t('common.delete'), { type: 'warning' })
  await api.delete(`/equipment/docs/${row.id}`)
  await load()
}
</script>

<template>
  <el-drawer v-model="open" :title="`${t('docs.title')} · ${label}`" size="min(660px, 100%)" append-to-body>
    <div class="eqdocs-box" v-loading="loading">
      <el-alert type="info" :closable="false" show-icon :title="t('docs.hint')" class="eqdocs-hint" />
      <div v-if="canManage" class="eqdocs-upload">
        <el-input v-model="title" :placeholder="t('docs.titlePh')" maxlength="200" class="eqdocs-title" />
        <el-select v-model="kind" class="eqdocs-kind">
          <el-option v-for="k in ['manual', 'drawing', 'other']" :key="k" :value="k" :label="t('docs.kind.' + k)" />
        </el-select>
        <el-button type="primary" :loading="uploading" @click="fileInput.click()">{{ t('docs.upload') }}</el-button>
        <input ref="fileInput" type="file" :accept="ACCEPT" hidden @change="onFile">
      </div>
      <div v-if="!rows.length && !loading" class="eqdocs-empty">{{ t('docs.empty') }}</div>
      <div v-for="row in rows" :key="row.id" class="eqdocs-row">
        <div class="eqdocs-main">
          <div class="eqdocs-name">
            <el-tag size="small" :type="row.kind === 'drawing' ? 'warning' : row.kind === 'manual' ? 'primary' : 'info'">{{ t('docs.kind.' + row.kind) }}</el-tag>
            <span>{{ row.title }}</span>
          </div>
          <div class="eqdocs-meta">
            {{ row.filename }} · {{ size(row.size) }}<template v-if="row.pages"> · {{ t('docs.pages', { n: row.pages }) }}</template>
            · <span :class="row.text_status === 'ok' ? 'eqdocs-ok' : 'eqdocs-no'">{{ t('docs.text.' + row.text_status) }}</span>
          </div>
        </div>
        <div class="eqdocs-act">
          <el-button size="small" @click="download(`/equipment/docs/${row.id}/file`, {}, row.filename)">{{ t('docs.download') }}</el-button>
          <el-button v-if="row.can_delete" size="small" type="danger" plain @click="remove(row)">{{ t('common.delete') }}</el-button>
        </div>
      </div>
    </div>
  </el-drawer>
</template>

<style scoped>
.eqdocs-hint { margin-bottom: 12px; }
.eqdocs-upload { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.eqdocs-title { flex: 1 1 200px; }
.eqdocs-kind { width: 150px; }
.eqdocs-empty { color: #909399; padding: 24px 0; text-align: center; }
.eqdocs-row { display: flex; gap: 10px; align-items: center; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid #ebeef5; flex-wrap: wrap; }
.eqdocs-main { min-width: 0; flex: 1 1 260px; }
.eqdocs-name { display: flex; gap: 6px; align-items: center; font-weight: 500; word-break: break-word; }
.eqdocs-meta { color: #909399; font-size: 12px; margin-top: 4px; word-break: break-all; }
.eqdocs-ok { color: #67c23a; }
.eqdocs-no { color: #e6a23c; }
.eqdocs-act { display: flex; gap: 6px; flex-shrink: 0; }
.eqdocs-act .el-button + .el-button { margin-left: 0; }
</style>
