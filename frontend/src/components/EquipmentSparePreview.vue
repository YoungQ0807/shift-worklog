<script setup>
import { computed,ref,watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton,ElDrawer } from 'element-plus'
import api from '../api'
import { useAuth } from '../stores/auth'
import { qty,spareName } from '../spareUi'
const props=defineProps({equipmentId:{type:Number,default:null}})
const {t}=useI18n(),auth=useAuth()
const open=ref(false),parts=ref([]),total=ref(0),loading=ref(false)
watch(()=>[props.equipmentId,auth.dept],async()=>{parts.value=[];total.value=0;if(!props.equipmentId||!auth.can('spare.view'))return;loading.value=true;try{const r=(await api.get('/spares',{params:{equipment_id:props.equipmentId,page_size:100}})).data;parts.value=r.items;total.value=r.total}finally{loading.value=false}},{immediate:true})
const shown=computed(()=>!!props.equipmentId&&auth.can('spare.view'))
</script>
<template>
 <div v-if="shown" class="equipment-spare-preview"><el-button size="small" link type="primary" :loading="loading" @click="open=true">{{t('spare.seeParts')}} ({{total}})</el-button>
  <el-drawer v-model="open" :title="t('spare.seeParts')" size="min(600px,100%)" append-to-body>
   <p v-if="!parts.length" class="esp-muted">{{t('spare.noMatching')}}</p>
   <article v-for="p in parts" :key="p.id" class="esp-part"><b>{{spareName(p)}}</b><div>{{p.model}} · {{p.code}}</div><div>{{t('spare.available')}} {{qty(p.available_qty)}} {{t('spare.units.'+p.unit)}}</div><small>{{p.balances.map(b=>b.location+' '+qty(b.available_qty)).join(' · ')}}</small></article>
  </el-drawer>
 </div>
</template>
<style scoped>.esp-part{padding:12px;border:1px solid var(--el-border-color-lighter);background:var(--el-bg-color);border-radius:8px;margin-bottom:8px;line-height:1.7;overflow-wrap:anywhere}.esp-muted,.esp-part small{color:var(--el-text-color-secondary)}.equipment-spare-preview{display:inline-flex;max-width:100%}</style>
