<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCheckbox, ElDialog, ElForm, ElFormItem, ElInput, ElInputNumber, ElMessage, ElOption, ElSelect } from 'element-plus'
import api from '../api'
import { localText } from '../i18n'
import { useAuth } from '../stores/auth'
import { uuid } from '../offline'
import { asItems, qty, quantityPrecision, requireStockOnline, spareName } from '../spareUi'
const visible=defineModel({type:Boolean})
const props=defineProps({task:{type:Object,default:null},part:{type:Object,default:null},additional:Boolean})
const emit=defineEmits(['saved'])
const {t}=useI18n(), auth=useAuth()
const form=reactive({}), options=ref([]), selected=ref(null), tasks=ref([]), workers=ref([]), allParts=ref(false), searching=ref(false), saving=ref(false)
const equipmentId=computed(()=>props.task?.equipment?.id || tasks.value.find(x=>x.id===form.task_id)?.equipment?.id || null)
// 领用人只能是本车间在职的（和服务器一致）
const people=computed(()=>workers.value.filter(auth.isHere))
async function searchParts(q='') {
 searching.value=true
 try { const list=asItems((await api.get('/spares',{params:{q:q||undefined,equipment_id:!allParts.value?equipmentId.value:undefined,page_size:100}})).data); options.value=selected.value&&!list.some(x=>x.id===selected.value.id)?[selected.value,...list]:list }
 finally{searching.value=false}
}
async function searchTasks(q='') { tasks.value=asItems((await api.get('/tasks',{params:{q:q||undefined,limit:100}})).data) }
watch(visible,async open=>{
 if(!open)return
 selected.value=null;options.value=[]
 Object.assign(form,{client_id:uuid(),spare_id:props.part?.id||null,balance_id:null,quantity:1,task_id:props.task?.id||null,worker_id:props.task?.lead?.id||auth.user?.worker_id||null,note:'',additional:props.additional||false})
 allParts.value=!props.task?.equipment
 selected.value=props.part?(await api.get(`/spares/${props.part.id}`)).data:null
 if(selected.value)pickBalance()
 await Promise.all([searchParts(),props.task?Promise.resolve():searchTasks(),api.get('/workers',{silent:true}).then(r=>{workers.value=r.data}).catch(()=>{workers.value=[]})])
 // 带队人是别的车间的（移交、借调）：不预选他
 if(workers.value.length&&!people.value.some(w=>w.id===form.worker_id))form.worker_id=people.value.find(w=>w.id===auth.user?.worker_id)?.id||null
})
function pickBalance(){const bs=selected.value?.balances||[];const usable=bs.filter(x=>Number(x.available_qty)>0);form.balance_id=(usable.length===1?usable[0]:bs.length===1?bs[0]:null)?.id||null}
async function pickPart(id){selected.value=id?(await api.get(`/spares/${id}`)).data:null;pickBalance()}
watch(allParts,()=>{if(visible.value)searchParts()})
watch(()=>form.task_id,()=>{if(visible.value&&!props.task)searchParts()})
const valid=computed(()=>form.spare_id&&form.balance_id&&Number.isFinite(form.quantity)&&form.quantity>0&&(!form.additional||form.note.trim()))
async function save(){
 if(!valid.value||saving.value||!requireStockOnline(t))return
 saving.value=true
 try{
  const result=(await api.post('/spares/usages',{client_id:form.client_id,spare_id:form.spare_id,balance_id:form.balance_id,quantity:form.quantity,task_id:form.task_id||null,equipment_id:equipmentId.value||null,worker_id:form.worker_id||null,note:form.note.trim(),additional:form.additional})).data
  visible.value=false
  ElMessage.success(result.client_id!==form.client_id?t('spare.reused'):t('spare.savedRequest'));emit('saved',result)
 }finally{saving.value=false}
}
</script>
<template>
 <el-dialog v-model="visible" data-enter="ctrl" :title="t(additional?'spare.additional':'spare.request')" width="min(560px,96vw)" append-to-body :close-on-click-modal="false">
  <p class="sur-hint">{{t('spare.requestHint')}}</p>
  <el-form label-position="top" @submit.prevent>
   <el-form-item v-if="!task" :label="t('spare.task')"><el-select v-model="form.task_id" clearable filterable remote :remote-method="searchTasks" :placeholder="t('spare.noTask')" style="width:100%"><el-option v-for="x in tasks" :key="x.id" :value="x.id" :label="'#'+x.id+' · '+localText(x.content,x.source_lang).text" /></el-select></el-form-item>
   <p v-else class="sur-task">{{t('spare.task')}} #{{task.id}} <span v-if="task.equipment">· {{localText(task.equipment.name,task.equipment.source_lang).text}}</span></p>
   <el-checkbox v-if="equipmentId" v-model="allParts">{{t('spare.otherParts')}}</el-checkbox>
   <el-form-item :label="t('spare.pickPart')" required><el-select v-model="form.spare_id" filterable remote :remote-method="searchParts" :loading="searching" :placeholder="t('spare.search')" style="width:100%" @change="pickPart"><el-option v-for="p in options" :key="p.id" :value="p.id" :label="spareName(p)+' · '+p.model+' · '+t('spare.available')+' '+qty(p.available_qty)" /></el-select></el-form-item>
   <p v-if="!options.length&&!searching" class="sur-hint">{{t('spare.noMatching')}}</p>
   <el-form-item v-if="selected" :label="t('spare.location')" required><el-select v-model="form.balance_id" style="width:100%"><el-option v-for="b in selected.balances" :key="b.id" :value="b.id" :disabled="Number(b.available_qty)<=0" :label="b.location+' · '+t('spare.available')+' '+qty(b.available_qty)" /></el-select></el-form-item>
   <el-form-item :label="t('spare.quantity')" required><el-input-number v-model="form.quantity" :min="quantityPrecision(selected?.unit)===0?1:0.001" :precision="quantityPrecision(selected?.unit)" :max="1000000000" /><span class="sur-unit" v-if="selected">{{t('spare.units.'+selected.unit)}}</span></el-form-item>
   <el-form-item :label="t('spare.recipient')"><el-select v-model="form.worker_id" clearable filterable style="width:100%"><el-option v-for="w in people" :key="w.id" :value="w.id" :label="w.name" /></el-select></el-form-item>
   <el-checkbox v-if="task||form.task_id" v-model="form.additional">{{t('spare.additional')}}</el-checkbox>
   <small v-if="task||form.task_id" class="sur-hint">{{t('spare.additionalHint')}}</small>
   <el-form-item :label="t('spare.note')" :required="form.additional"><el-input v-model="form.note" type="textarea" :rows="2" maxlength="1000" /></el-form-item>
  </el-form>
  <template #footer><el-button @click="visible=false">{{t('common.cancel')}}</el-button><el-button type="primary" :loading="saving" :disabled="!valid" @click="save">{{t('spare.request')}}</el-button></template>
 </el-dialog>
</template>
<style scoped>.sur-hint{display:block;color:var(--el-text-color-secondary);line-height:1.6;margin:8px 0}.sur-task{line-height:1.6;overflow-wrap:anywhere}.sur-unit{margin-left:8px}</style>
