<script setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElAlert, ElButton, ElDialog, ElOption, ElPagination, ElSelect, ElTable, ElTableColumn } from 'element-plus'
import api,{download} from '../api'
import { requireStockOnline } from '../spareUi'
const visible=defineModel({type:Boolean})
const emit=defineEmits(['saved'])
const props=defineProps({filters:{type:Object,default:()=>({})}})
const {t,locale}=useI18n()
const mode=ref('catalog'),file=ref(null),fileInput=ref(),preview=ref(null),busy=ref(false),page=ref(1)
const rows=computed(()=>preview.value?.rows||[])
const shown=computed(()=>rows.value.slice((page.value-1)*50,page.value*50))
function reset(){preview.value=null;page.value=1}
function pick(e){file.value=e.target.files[0]||null;e.target.value='';reset()}
async function inspect(){if(!file.value||busy.value||!requireStockOnline(t))return;busy.value=true;try{const fd=new FormData();fd.append('file',file.value);preview.value=(await api.post('/spares/import/preview',fd,{params:{mode:mode.value,lang:locale.value},timeout:120000})).data;page.value=1}finally{busy.value=false}}
async function commit(){if(!preview.value?.valid||busy.value||!requireStockOnline(t))return;busy.value=true;try{await api.post('/spares/import/commit',{token:preview.value.token},{timeout:120000});visible.value=false;reset();emit('saved')}finally{busy.value=false}}
</script>
<template>
 <el-dialog v-model="visible" :title="t('spare.excel')" width="min(760px,96vw)" append-to-body :close-on-click-modal="false">
  <p class="sex-hint">{{t('spare.excelHint')}}</p>
  <div class="sex-tools">
   <el-select v-model="mode" @change="reset"><el-option v-for="m in ['catalog','initial','count']" :key="m" :value="m" :label="t('spare.'+({catalog:'catalogImport',initial:'initialImport',count:'countImport'}[m]))" /></el-select>
   <el-button @click="download(mode==='count'?'/spares/count-sheet':'/spares/template',{mode,lang:locale},'spares-template.xlsx')">{{t(mode==='count'?'spare.countSheet':'spare.template')}}</el-button>
   <el-button @click="download('/spares/export',{...props.filters,lang:locale},'spares.xlsx')">{{t('spare.exportStock')}}</el-button>
   <el-button @click="download('/spares/movements/export',{lang:locale},'stock-records.xlsx')">{{t('spare.exportRecords')}}</el-button>
  </div>
  <div class="sex-tools"><el-button @click="fileInput.click()">{{t('spare.chooseExcel')}}</el-button><span class="sex-file">{{file?.name||''}}</span><el-button :disabled="!file" :loading="busy" @click="inspect">{{t('spare.preview')}}</el-button><input ref="fileInput" type="file" accept=".xlsx" hidden @change="pick" /></div>
  <template v-if="preview">
   <el-alert :type="preview.valid?'success':'error'" :closable="false" :title="t(preview.valid?'spare.validImport':'spare.invalidImport')" />
   <p>{{t('spare.rows',{n:preview.total})}}</p>
   <el-table :data="shown" size="small" border max-height="300">
    <el-table-column prop="row" :label="t('spare.row')" width="65" /><el-table-column prop="code" :label="t('spare.code')" min-width="100" />
    <el-table-column :label="t('spare.action')" min-width="100"><template #default="{row}">{{({create:t('common.add'),update:t('common.edit'),initial:t('spare.initialImport'),count:t('spare.count')})[row.action]||row.action}}</template></el-table-column><el-table-column :label="t('spare.errors')" min-width="200"><template #default="{row}">{{(row.errors||[]).join(' · ')}}</template></el-table-column>
   </el-table>
   <el-pagination v-if="rows.length>50" v-model:current-page="page" :page-size="50" :total="rows.length" layout="prev,pager,next" small />
  </template>
  <template #footer><el-button @click="visible=false">{{t('common.close')}}</el-button><el-button type="primary" :disabled="!preview?.valid" :loading="busy" @click="commit">{{t('spare.commit')}}</el-button></template>
 </el-dialog>
</template>
<style scoped>.sex-hint{color:#909399;line-height:1.6}.sex-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:12px 0}.sex-tools .el-select{width:210px}.sex-tools .el-button+.el-button{margin-left:0}.sex-file{overflow-wrap:anywhere;min-width:0;font-size:13px}@media(max-width:480px){.sex-tools .el-select{width:100%}.sex-tools .el-button{flex:1 1 42%;height:auto;min-height:34px;white-space:normal}}</style>
