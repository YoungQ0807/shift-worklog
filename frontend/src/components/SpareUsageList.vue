<script setup>
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElMessage, ElPagination, ElTag } from 'element-plus'
import api from '../api'
import { onNetworkRecovery } from '../net'
import { fmtFull } from '../format'
import { useAuth } from '../stores/auth'
import { qty, requireStockOnline, spareName } from '../spareUi'
import SpareActionDialog from './SpareActionDialog.vue'
import { confirmBox } from '../confirm'
const props=defineProps({task:{type:Object,default:null},spareId:{type:Number,default:null},status:{type:String,default:null}})
const emit=defineEmits(['changed','open-task'])
const {t}=useI18n(),auth=useAuth()
const rows=ref([]),total=ref(0),page=ref(1),loading=ref(false),busy=ref(null),actionOpen=ref(false),actionUsage=ref(null)
let loadVersion=0
async function load(){
 const version=++loadVersion
 if(!auth.user)return
 loading.value=true
 try{const r=(await api.get('/spares/usages',{params:{task_id:props.task?.id||undefined,spare_id:props.spareId||undefined,status:props.status||undefined,page:page.value,page_size:20}})).data;if(version===loadVersion){rows.value=r.items||[];total.value=r.total||0}}
 finally{if(version===loadVersion)loading.value=false}
}
onMounted(load)
watch(()=>[props.task?.id,props.spareId,props.status,auth.dept],()=>{rows.value=[];total.value=0;page.value=1;load()})
onNetworkRecovery(load)
defineExpose({load})
async function act(row,kind){
 if(busy.value||!requireStockOnline(t))return
 try{await confirmBox(t(kind==='confirm'?'spare.confirmQuestion':'spare.cancelQuestion'),t('common.confirm'),{type:kind==='confirm'?'warning':'info',danger:true})}catch{return}
 busy.value=row.id
 try{await api.post(`/spares/usages/${row.id}/${kind}`,{});ElMessage.success(t('common.saved'));await load();emit('changed')}
 finally{busy.value=null}
}
function returned(row){actionUsage.value=row;actionOpen.value=true}
function changed(){load();emit('changed')}
</script>
<template>
 <div v-rove="'.sul-actions button:not(:disabled)'" v-loading="loading" class="spare-usage-list">
  <div v-if="!rows.length&&!loading" class="sul-none">{{t('spare.noRecords')}}</div>
  <article v-for="row in rows" :key="row.id" class="sul-row">
   <div class="sul-head"><b><small v-if="row.original_code">{{t('spare.merge.aliases')}} · {{row.original_code}}<br /></small>{{spareName(row.spare)}} <span class="sul-model">{{row.spare?.model}}</span></b><el-tag :type="row.status==='pending'?'warning':row.status==='confirmed'?'success':'info'" size="small">{{t('spare.'+row.status)}}</el-tag></div>
   <div class="sul-values">{{qty(row.quantity)}} {{t('spare.units.'+(row.spare?.unit||'piece'))}} · {{row.location}} <span v-if="Number(row.returned_qty)"> · {{t('spare.returned',{n:qty(row.returned_qty)})}}</span></div>
   <div class="sul-meta">{{t('spare.requester')}} {{ $pn(row.requested_by_name) }} · {{fmtFull(row.requested_at)}}<template v-if="row.confirmed_by_name"> · {{t('spare.confirm')}} {{ $pn(row.confirmed_by_name) }}</template></div>
   <p v-if="row.note" class="sul-note">{{row.note}}</p>
   <div class="sul-actions">
    <el-button v-if="row.task_id&&!task" size="small" link type="primary" @click="emit('open-task',row.task_id)">#{{row.task_id}}</el-button>
    <el-button v-if="row.can_confirm" size="small" type="primary" :loading="busy===row.id" @click="act(row,'confirm')">{{t('spare.confirm')}}</el-button>
    <el-button v-if="row.can_cancel" size="small" plain :loading="busy===row.id" @click="act(row,'cancel')">{{t('spare.cancel')}}</el-button>
    <el-button v-if="row.can_return" size="small" @click="returned(row)">{{t('spare.return')}}</el-button>
   </div>
  </article>
  <el-pagination v-if="total>20" v-model:current-page="page" :page-size="20" :total="total" layout="prev,pager,next" small @current-change="load" />
  <SpareActionDialog v-model="actionOpen" kind="return" :usage="actionUsage" @saved="changed" />
 </div>
</template>
<style scoped>.sul-row{padding:12px;border:1px solid var(--el-border-color-lighter);background:var(--el-bg-color);border-radius:8px;margin:8px 0}.sul-head{display:flex;align-items:flex-start;justify-content:space-between;gap:8px}.sul-head b{min-width:0;overflow-wrap:anywhere;line-height:1.5}.sul-model{font-weight:normal}.sul-values{margin-top:5px;line-height:1.6}.sul-meta,.sul-none{color:var(--el-text-color-secondary);font-size:13px;line-height:1.6}.sul-note{margin:5px 0;white-space:pre-wrap}.sul-actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}.sul-actions .el-button+.el-button{margin-left:0}</style>
