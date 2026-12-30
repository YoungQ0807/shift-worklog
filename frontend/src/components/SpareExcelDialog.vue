<script setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElAlert, ElButton, ElDialog, ElOption, ElPagination, ElSelect, ElTable, ElTableColumn } from 'element-plus'
import api, { download } from '../api'
import { requireStockOnline } from '../spareUi'
import { useAuth } from '../stores/auth'

const visible = defineModel({type:Boolean})
const emit = defineEmits(['saved'])
const props = defineProps({filters:{type:Object,default:()=>({})}})
const {t,locale} = useI18n()
const auth = useAuth()
const canImport = computed(() => auth.can('spare.import'))
const canExport = computed(() => auth.can('spare.export'))
const mode = ref('catalog'), file = ref(null), fileInput = ref(), preview = ref(null), busy = ref(false), page = ref(1)
const equipmentMode = ref('append'), choices = ref({}), dirty = ref(false)
const catalog = computed(() => mode.value === 'catalog')
const rows = computed(() => preview.value?.rows || [])
const shown = computed(() => rows.value.slice((page.value-1)*50,page.value*50))
const summary = computed(() => {
  const count = action => rows.value.filter(row => row.action === action).length
  return {...preview.value?.summary, same: count('unchanged'), merged: count('merged'), reviews: count('review')}
})
function describe(item) {
  const name = item.name?.[locale.value] || Object.values(item.name || {}).find(Boolean)
  return [item.code, name, item.model, item.manufacturer, item.order_number, item.active === false && t('spare.inactive')].filter(Boolean).join(' · ')
}
function actionLabel(row) {
  if (row.action === 'merged') return t('spare.mergedInto',{row:row.merged_into})
  const keys = {create:'common.add', update:'common.edit', initial:'spare.initialImport', count:'spare.count',
    review:'spare.match_review', unchanged:'spare.skipSame', error:'spare.errors'}
  return t(keys[row.action])
}
function changes(row) {
  const keys = {technical_parameters:'technicalParameters', order_number:'orderNumber', minimum_qty:'minimum'}
  return (row.fields || []).map(field => t('spare.' + (keys[field] || field))).join(' · ')
}
function reset() {
  preview.value = null
  page.value = 1
  choices.value = {}
  dirty.value = false
}
function pick(e) {
  file.value = e.target.files[0] || null
  e.target.value = ''
  reset()
}
async function inspect() {
  if (!file.value || busy.value || !requireStockOnline(t)) return
  busy.value = true
  dirty.value = true
  try {
    const fd = new FormData()
    fd.append('file',file.value)
    if (catalog.value) fd.append('choices',JSON.stringify(choices.value))
    const params = {mode:mode.value, lang:locale.value, equipment_mode:equipmentMode.value}
    preview.value = (await api.post('/spares/import/preview',fd,{params,timeout:120000})).data
    dirty.value = false
    const firstError = rows.value.findIndex(row => row.errors.length)
    page.value = firstError < 0 ? 1 : Math.floor(firstError/50)+1
  } finally { busy.value = false }
}
async function commit() {
  if (!preview.value?.valid || dirty.value || busy.value || !requireStockOnline(t)) return
  busy.value = true
  try {
    await api.post('/spares/import/commit',{token:preview.value.token},{timeout:120000})
    visible.value = false
    reset()
    emit('saved')
  } finally { busy.value = false }
}
function close() {
  reset()
  file.value = null
  equipmentMode.value = 'append'
}
</script>
<template>
 <!-- kb-ok: 要先选文件、检查，再点导入；按钮都能用 Tab 到，不给快捷导入 -->
 <el-dialog v-model="visible" :title="t('spare.excel')" width="min(1060px,96vw)" append-to-body :close-on-click-modal="false" :show-close="!busy" :close-on-press-escape="!busy" @closed="close">
  <p v-if="canImport" class="sex-hint">{{t('spare.excelHint')}} {{catalog ? t('spare.matchHelp') : ''}}</p>
  <div class="sex-tools">
   <el-select v-if="canImport" v-model="mode" :disabled="busy" @change="reset"><el-option v-for="m in ['catalog','initial','count']" :key="m" :value="m" :label="t('spare.'+({catalog:'catalogImport',initial:'initialImport',count:'countImport'}[m]))" /></el-select>
   <el-select v-if="canImport && catalog" v-model="equipmentMode" :disabled="busy" @change="reset">
    <el-option v-for="key in ['append','replace']" :key="key" :value="key" :label="t('spare.'+key+'Equipment')" />
   </el-select>
   <el-button v-if="canImport" @click="download(mode==='count'?'/spares/count-sheet':'/spares/template',{mode,lang:locale},'spares-template.xlsx')">{{t(mode==='count'?'spare.countSheet':'spare.template')}}</el-button>
   <el-button v-else @click="download('/spares/count-sheet',{mode:'count',lang:locale},'spares-template.xlsx')">{{t('spare.countSheet')}}</el-button>
   <el-button v-if="canExport" @click="download('/spares/export',{...props.filters,lang:locale},'spares.xlsx')">{{t('spare.exportStock')}}</el-button>
   <el-button v-if="canExport" @click="download('/spares/movements/export',{lang:locale},'stock-records.xlsx')">{{t('spare.exportRecords')}}</el-button>
  </div>
  <el-alert v-if="catalog && equipmentMode==='replace'" type="warning" :closable="false" :title="t('spare.replaceHint')" />
  <div v-if="canImport" class="sex-tools">
   <el-button :disabled="busy" @click="fileInput.click()">{{t('spare.chooseExcel')}}</el-button>
   <span class="sex-file">{{file?.name||''}}</span>
   <el-button :disabled="!file" :loading="busy" @click="inspect">{{t('spare.preview')}}</el-button>
   <el-button v-if="Object.keys(choices).length" :disabled="busy" @click="reset();inspect()">{{t('spare.resetChoices')}}</el-button>
   <input ref="fileInput" type="file" accept=".xlsx" hidden @change="pick" />
  </div>
  <template v-if="preview">
   <el-alert v-if="summary.reviews || dirty" type="warning" :closable="false" :title="t('spare.reviewChoices')" />
   <el-alert v-else :type="preview.valid?'success':'error'" :closable="false" :title="t(preview.valid?'spare.validImport':'spare.invalidImport')" />
   <p>{{t('spare.rows',{n:preview.total})}} {{catalog ? t('spare.matchSummary',summary) : ''}}</p>
   <el-table :data="shown" size="small" border max-height="400" row-key="row">
    <el-table-column prop="row" :label="t('spare.row')" width="65" />
    <el-table-column :label="t('spare.code')" min-width="165">
     <template #default="{row}"><strong>{{row.code}}</strong><div v-if="catalog">{{describe(row.source)}}</div>
      <div v-if="row.target" class="sex-hint">→ {{describe(row.target)}}</div></template>
    </el-table-column>
    <el-table-column :label="t('spare.action')" min-width="110">
     <template #default="{row}">{{actionLabel(row)}}<div v-if="row.source_rows?.length>1">{{t('spare.sourceRows',{rows:row.source_rows.join(', ')})}}</div></template>
    </el-table-column>
    <el-table-column v-if="catalog" :label="t('spare.matchChanges')" min-width="145">
     <template #default="{row}">{{changes(row)}}
      <div v-if="row.added?.length" class="added">+ {{row.added.join(', ')}}</div>
      <div v-if="row.removed?.length" class="removed">− {{row.removed.join(', ')}}</div>
     </template>
    </el-table-column>
    <el-table-column :label="catalog ? t('spare.matchBasis')+' / '+t('spare.errors') : t('spare.errors')" min-width="240">
     <template #default="{row}">
      <div v-if="row.reason">{{t('spare.match_'+row.reason)}}</div>
      <div class="removed">{{row.errors.join(' · ')}}</div>
      <el-select v-if="row.candidates" v-model="choices[row.row]" :disabled="busy" filterable :placeholder="t('spare.match_review')" @change="dirty=true">
       <el-option v-for="item in row.candidates" :key="item.key" :value="item.key" :label="describe(item)" :disabled="!item.active" />
       <el-option value="new" :label="t('spare.confirmNew')" />
      </el-select>
      <div v-if="row.candidate_count>50">{{t('spare.limitedChoices')}}</div>
     </template>
    </el-table-column>
   </el-table>
   <el-pagination v-if="rows.length>50" v-model:current-page="page" :page-size="50" :total="rows.length" layout="prev,pager,next" small />
  </template>
  <template #footer>
   <el-button :disabled="busy" @click="visible=false">{{t('common.close')}}</el-button>
   <el-button type="primary" :disabled="!preview?.valid || dirty" :loading="busy" @click="commit">{{t('spare.commit')}}</el-button>
  </template>
 </el-dialog>
</template>
<style scoped>
.sex-hint{color:var(--el-text-color-regular);line-height:1.6}
.sex-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:12px 0}
.sex-tools .el-select{width:230px}
.sex-tools .el-button+.el-button{margin-left:0}
.sex-file{overflow-wrap:anywhere;min-width:0;font-size:13px}
.added{color:var(--el-color-success-dark-2)}
.removed{color:var(--el-color-danger-dark-2)}
@media(max-width:480px){.sex-tools .el-select{width:100%}.sex-tools .el-button{flex:1 1 42%;height:auto;min-height:34px;white-space:normal}}
</style>
