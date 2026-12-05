<script setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton } from 'element-plus'
import { useAuth } from '../stores/auth'
import SpareUsageList from './SpareUsageList.vue'
import SpareUsageRequest from './SpareUsageRequest.vue'
const props=defineProps({task:{type:Object,required:true}})
const emit=defineEmits(['changed'])
const {t}=useI18n(),auth=useAuth()
const requestOpen=ref(false),list=ref()
const canRequest=computed(()=>auth.can('spare.request')&&(props.task.can_edit||props.task.perms?.status||auth.deptOk('spare.request')))
function changed(){list.value?.load();emit('changed')}
</script>
<template>
 <section v-if="auth.can('spare.view')" class="task-spare-parts">
  <div class="tsp-title"><h4>{{t('spare.usageTitle')}}</h4><el-button v-if="canRequest" size="small" type="primary" @click="requestOpen=true">+ {{t('spare.request')}}</el-button></div>
  <p class="tsp-hint">{{t('spare.usageHint')}}</p>
  <SpareUsageList ref="list" :task="task" @changed="emit('changed')" />
  <SpareUsageRequest v-model="requestOpen" :task="task" @saved="changed" />
 </section>
</template>
<style scoped>.task-spare-parts{margin:18px 0}.tsp-title{display:flex;align-items:center;gap:12px;justify-content:space-between;flex-wrap:wrap}.tsp-title h4{margin:0}.tsp-hint{color:#909399;font-size:13px;line-height:1.6}</style>
