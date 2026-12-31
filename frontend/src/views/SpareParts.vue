<script setup>
import { menuName } from '../branding'
import { computed,onMounted,ref,watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute,useRouter } from 'vue-router'
import { ElButton,ElCheckbox,ElDescriptions,ElDescriptionsItem,ElDrawer,ElInput,ElOption,ElPagination,ElSelect,ElTable,ElTableColumn,ElTabPane,ElTabs,ElTag } from 'element-plus'
import api from '../api'
import { net,onNetworkRecovery } from '../net'
import { localText } from '../i18n'
import { fmtFull } from '../format'
import { useAuth } from '../stores/auth'
import { useActionsWidth,useNarrow } from '../rowActions'
import { qty,spareName,spareEquipmentLabel,visibleSpareNote } from '../spareUi'
import { raiseUndo,undo } from '../undo'
import RowActions from '../components/RowActions.vue'
import SpareForm from '../components/SpareForm.vue'
import SpareActionDialog from '../components/SpareActionDialog.vue'
import SpareUsageRequest from '../components/SpareUsageRequest.vue'
import SpareUsageList from '../components/SpareUsageList.vue'
import SpareExcelDialog from '../components/SpareExcelDialog.vue'
import TaskDetail from '../components/TaskDetail.vue'
import SpareIssues from '../components/SpareIssues.vue'
import { confirmBox } from '../confirm'
const {t,locale}=useI18n(),auth=useAuth(),route=useRoute(),router=useRouter(),narrow=useNarrow()
const stockStatus=ref('all'),incomplete=ref(['any','model','manufacturer','technical_parameters','equipment'].includes(route.query.incomplete)?route.query.incomplete:'all'),issueCount=ref(0)
const MISSING=['model','manufacturer','technical_parameters','equipment']
function missingText(p){return t('spare.missingTag',{fields:p.missing_fields.map(k=>t('spare.missingShort.'+k)).join(locale.value==='zh'?'、':', ')})}
const tab=ref(['catalog','records','issues'].includes(route.query.tab)?route.query.tab:'catalog'),q=ref(''),equipmentId=ref(Number(route.query.equipment_id)||null),includeInactive=ref(false),equipment=ref([]),rows=ref([]),total=ref(0),page=ref(1),loading=ref(false)
const formOpen=ref(false),editing=ref(null),actionOpen=ref(false),actionKind=ref('receive'),actionPart=ref(null),actionMovement=ref(null),requestOpen=ref(false),requestPart=ref(null),excelOpen=ref(false),detailOpen=ref(false),detail=ref(null)
const usageStatus=ref('pending'),usageList=ref(),movements=ref([]),movementTotal=ref(0),movementPage=ref(1),taskOpen=ref(false),taskId=ref(null)
const actW=useActionsWidth(()=>[t('spare.receive'),t('spare.issue'),t('spare.details'),t('common.edit')])
const moveW=useActionsWidth(()=>[t('spare.reverse')])
async function load(){loading.value=true;try{const r=(await api.get('/spares',{params:{q:q.value||undefined,equipment_id:equipmentId.value||undefined,include_inactive:includeInactive.value,stock_status:stockStatus.value,incomplete:incomplete.value,page:page.value,page_size:50}})).data;rows.value=r.items||[];total.value=r.total||0}finally{loading.value=false}}
async function loadMovements(){const r=(await api.get('/spares/movements',{params:{page:movementPage.value,page_size:30}})).data;movements.value=r.items||[];movementTotal.value=r.total||0}
async function loadEquipment(){equipment.value=(await api.get('/equipment')).data}
onMounted(()=>{load();loadEquipment();if(tab.value==='records')loadMovements()})
watch(()=>route.query.equipment_id,v=>{equipmentId.value=Number(v)||null;page.value=1;load()})
watch(equipmentId,v=>{router.replace({query:{...route.query,equipment_id:v||undefined}});page.value=1;load()})
watch(()=>auth.dept,()=>{equipmentId.value=null;issueCount.value=0;rows.value=[];page.value=1;load();loadEquipment();if(tab.value==='records')loadMovements()})
watch(()=>route.query.tab,v=>{if(['catalog','records','issues'].includes(v)&&v!==tab.value)tab.value=v})
watch(tab,v=>{router.replace({query:{...route.query,tab:v==='catalog'?undefined:v}});if(v==='records')loadMovements()})
onNetworkRecovery(()=>{load();usageList.value?.load();if(tab.value==='records')loadMovements()})
let searchTimer
function search(){clearTimeout(searchTimer);searchTimer=setTimeout(()=>{page.value=1;load()},250)}
function edit(part=null){editing.value=part;formOpen.value=true}
function act(part,kind){actionPart.value=part;actionMovement.value=null;actionKind.value=kind;actionOpen.value=true}
function issue(part){requestPart.value=part;requestOpen.value=true}
async function show(part){detail.value=(await api.get(`/spares/${part.id}`)).data;detailOpen.value=true}
async function changed(){await load();usageList.value?.load();if(tab.value==='records')await loadMovements();if(detailOpen.value&&detail.value)detail.value=(await api.get(`/spares/${detail.value.id}`)).data}
watch(()=>undo.done,changed)
function requested(){usageStatus.value='pending';tab.value='records';changed()}
function openTask(id){taskId.value=id;taskOpen.value=true}
async function editIssuePart(id){await show({id});edit(detail.value)}
function actions(p){return [ ...(p.can_receive?[{label:t('spare.receive'),type:'primary',onClick:()=>act(p,'receive')}]:[]),...(p.can_request&&auth.wide('spare.request')?[{label:t('spare.issue'),onClick:()=>issue(p)}]:[]),{label:t('spare.details'),onClick:()=>show(p)},...(p.can_manage?[{label:t('common.edit'),onClick:()=>edit(p)}]:[])]}
async function remove(){try{await confirmBox(t('spare.deleteConfirm'),t('common.confirm'),{type:'warning'})}catch{return}await api.delete(`/spares/${detail.value.id}`);detailOpen.value=false;changed()}
function reverse(row){actionPart.value=null;actionMovement.value=row;actionKind.value='reverse';actionOpen.value=true}
const detailActions=computed(()=>detail.value?[...(detail.value.can_receive?[{label:t('spare.transfer'),onClick:()=>act(detail.value,'transfer')}]:[]),...(detail.value.can_adjust?[{label:t('spare.count'),onClick:()=>act(detail.value,'count')}]:[]),...(detail.value.can_manage?[{label:t('common.edit'),onClick:()=>edit(detail.value)},...(!detail.value.balances.some(b=>b.initialized)?[{label:t('common.delete'),type:'danger',onClick:remove}]:[])]:[])]:[])
</script>
<template>
 <div class="page spare-page">
  <h1 class="page-title">{{ menuName('spares') }}</h1>
  <el-tabs v-model="tab"><el-tab-pane name="catalog" :label="t('spare.catalog')" /><el-tab-pane name="records" :label="t('spare.records')" /><el-tab-pane name="issues" :label="t('spare.issues')+(issueCount?' ('+issueCount+')':'')" /></el-tabs>
  <p v-if="!net.online" class="sp-offline">{{t('spare.online')}}</p>
  <template v-if="tab==='catalog'">
   <div class="toolbar">
    <el-input v-model="q" :placeholder="t('spare.search')" clearable @input="search" />
    <el-select v-model="equipmentId" filterable clearable :placeholder="t('spare.allEquipment')"><el-option v-for="e in equipment" :key="e.id" :value="e.id" :label="spareEquipmentLabel(e)" /></el-select>
    <el-select v-model="stockStatus" @change="page=1;load()"><el-option v-for="s in ['all','in_stock','low']" :key="s" :value="s" :label="t('spare.'+({all:'stockAll',in_stock:'inStock',low:'low'}[s]))" /></el-select>
    <el-select v-model="incomplete" class="sp-incomplete" @change="page=1;load()"><el-option value="all" :label="t('spare.incompleteAll')" /><el-option value="any" :label="t('spare.incompleteAny')" /><el-option v-for="k in MISSING" :key="k" :value="k" :label="t('spare.incompleteOf',{field:t('spare.missingShort.'+k)})" /></el-select>
    <el-checkbox v-model="includeInactive" @change="page=1;load()">{{t('spare.showInactive')}}</el-checkbox>
    <el-button v-if="(auth.can('spare.import')||auth.can('spare.export'))" @click="excelOpen=true">{{t('spare.excel')}}</el-button>
    <el-button v-if="auth.can('spare.manage')" type="primary" @click="edit()">+ {{t('spare.add')}}</el-button>
   </div>
   <div v-if="narrow" v-rove="'.sp-card-title'" v-loading="loading" class="sp-cards">
    <p v-if="!rows.length&&!loading" class="sp-muted">{{t('spare.none')}}</p>
    <article v-for="p in rows" :key="p.id" class="sp-card">
     <div class="sp-card-title" @click="show(p)"><img v-if="p.photo_url" :src="p.photo_url" :alt="spareName(p)" /><div><b>{{spareName(p)}}</b><div>{{p.model}}</div><div v-if="p.manufacturer" class="sp-muted">{{p.manufacturer}}</div><small>{{p.code}}</small><div v-if="p.missing_fields?.length"><el-tag type="info" size="small" class="sp-missing">{{missingText(p)}}</el-tag></div></div><el-tag v-if="p.low_stock" type="warning" size="small">{{t('spare.low')}}</el-tag></div>
     <div class="sp-stock"><span>{{t('spare.onHand')}} <b>{{qty(p.quantity)}}</b></span><span>{{t('spare.reserved')}} <b>{{qty(p.reserved_qty)}}</b></span><span>{{t('spare.available')}} <b>{{qty(p.available_qty)}}</b> {{p.unit?t('spare.units.'+p.unit):''}}</span></div>
     <p class="sp-muted sp-locations">{{p.balances.map(b=>b.location+' '+qty(b.available_qty)).join(' · ')}}</p>
     <RowActions :items="actions(p)" :max="2" />
    </article>
   </div>
   <el-table v-else v-rove v-loading="loading" :data="rows" border size="small" :empty-text="t('spare.none')">
    <el-table-column prop="code" :label="t('spare.code')" width="130" /><el-table-column :label="t('spare.name')" min-width="180"><template #default="{row}"><el-button link type="primary" @click="show(row)">{{spareName(row)}}</el-button><div v-if="row.manufacturer" class="sp-muted">{{row.manufacturer}}</div><el-tag v-if="row.missing_fields?.length" type="info" size="small" class="sp-missing" v-press="!!row.can_manage" :class="{'sp-missing-edit':row.can_manage}" @click="row.can_manage&&edit(row)">{{missingText(row)}}</el-tag> <el-tag v-if="!row.is_active" type="info" size="small">{{t('spare.inactive')}}</el-tag></template></el-table-column>
    <el-table-column prop="model" :label="t('spare.model')" min-width="180" /><el-table-column :label="t('spare.onHand')" min-width="90"><template #default="{row}">{{qty(row.quantity)}}</template></el-table-column><el-table-column :label="t('spare.reserved')" min-width="120"><template #default="{row}">{{qty(row.reserved_qty)}}</template></el-table-column><el-table-column :label="t('spare.available')" min-width="100"><template #default="{row}"><b>{{qty(row.available_qty)}}</b> {{row.unit?t('spare.units.'+row.unit):''}} <el-tag v-if="row.low_stock" type="warning" size="small">{{t('spare.low')}}</el-tag></template></el-table-column>
    <el-table-column :label="t('spare.location')" min-width="150"><template #default="{row}">{{row.balances.map(b=>b.location).join(' · ')}}</template></el-table-column>
    <el-table-column :label="t('common.actions')" :width="actW" fixed="right"><template #default="{row}"><RowActions :items="actions(row)" :max="3" /></template></el-table-column>
   </el-table>
   <el-pagination v-if="total>50" v-model:current-page="page" :page-size="50" :total="total" layout="prev,pager,next" @current-change="load" />
  </template>
  <template v-else-if="tab==='records'">
   <div class="sp-record-head"><h3>{{t('spare.pendingTitle')}}</h3><el-select v-model="usageStatus"><el-option v-for="s in ['pending','confirmed','cancelled','']" :key="s" :value="s" :label="t(s?'spare.'+s:'spare.allStatuses')" /></el-select></div>
   <SpareUsageList ref="usageList" :status="usageStatus" @changed="changed" @open-task="openTask" />
   <div class="sp-record-head"><h3>{{t('spare.records')}}</h3><el-button v-if="(auth.can('spare.import')||auth.can('spare.export'))" @click="excelOpen=true">{{t('spare.excel')}}</el-button></div>
   <div v-if="narrow" class="sp-moves"><article v-for="m in movements" :key="m.id" class="sp-card"><b>{{spareName(m.spare||m)}} {{m.spare?.model||m.model||m.code||''}}</b><div v-if="m.original_code">{{t('spare.merge.aliases')}} · {{m.original_code}}</div><div>{{t('spare.kinds.'+m.kind)}} · {{qty(m.quantity)}} · {{m.location}}</div><div class="sp-muted">{{qty(m.before_qty)}} → {{qty(m.after_qty)}} · {{$pn(m.user_name)}} · {{fmtFull(m.at)}}</div><el-button v-if="m.can_reverse" size="small" @click="reverse(m)">{{t('spare.reverse')}}</el-button></article></div>
   <el-table v-else :data="movements" border size="small" :empty-text="t('spare.noRecords')"><el-table-column :label="t('spare.time')" width="160"><template #default="{row}">{{fmtFull(row.at)}}</template></el-table-column><el-table-column :label="t('spare.name')" min-width="180"><template #default="{row}">{{spareName(row.spare||row)||row.code}}<div v-if="row.original_code">{{t('spare.merge.aliases')}} · {{row.original_code}}</div></template></el-table-column><el-table-column :label="t('spare.kind')" min-width="120"><template #default="{row}">{{t('spare.kinds.'+row.kind)}}</template></el-table-column><el-table-column prop="location" :label="t('spare.location')" min-width="130" /><el-table-column :label="t('spare.change')" min-width="100"><template #default="{row}">{{qty(row.quantity)}}</template></el-table-column><el-table-column :label="t('spare.before')" min-width="100"><template #default="{row}">{{qty(row.before_qty)}}</template></el-table-column><el-table-column :label="t('spare.after')" min-width="100"><template #default="{row}">{{qty(row.after_qty)}}</template></el-table-column><el-table-column prop="user_name" :label="t('spare.operator')" min-width="120" /><el-table-column :label="t('common.actions')" :width="moveW" fixed="right"><template #default="{row}"><RowActions :items="row.can_reverse?[{label:t('spare.reverse'),onClick:()=>reverse(row)}]:[]" /></template></el-table-column></el-table>
   <el-pagination v-if="movementTotal>30" v-model:current-page="movementPage" :page-size="30" :total="movementTotal" layout="prev,pager,next" @current-change="loadMovements" />
  </template>
  <SpareIssues v-else-if="tab==='issues'" @merged="changed" @count="issueCount=$event" @open-spare="id=>show({id})" @edit-spare="editIssuePart" />
  <el-drawer v-model="detailOpen" :title="detail?detail.code+' · '+spareName(detail):''" :size="narrow?'100%':'600px'" append-to-body @open="raiseUndo">
   <template v-if="detail"><img v-if="detail.photo_url" class="sp-detail-photo" :src="detail.photo_url" :alt="spareName(detail)" /><p v-if="detail.photo_from_part" class="sp-muted">{{t('spare.photoFromPart')}}</p><p class="sp-model">{{detail.model}}</p>
    <div class="sp-stock"><span>{{t('spare.onHand')}} <b>{{qty(detail.quantity)}}</b></span><span>{{t('spare.reserved')}} <b>{{qty(detail.reserved_qty)}}</b></span><span>{{t('spare.available')}} <b>{{qty(detail.available_qty)}}</b></span></div>
    <el-descriptions :column="1" border class="sp-detail"><el-descriptions-item v-if="detail.merged_codes?.length" :label="t('spare.merge.aliases')">{{detail.merged_codes.join(', ')}}</el-descriptions-item><el-descriptions-item :label="t('spare.orderNumber')">{{detail.order_number||'—'}}</el-descriptions-item><el-descriptions-item :label="t('spare.manufacturer')">{{detail.manufacturer||'—'}}</el-descriptions-item><el-descriptions-item :label="t('spare.technicalParameters')"><div class="sp-parameters">{{detail.technical_parameters||'—'}}</div></el-descriptions-item><el-descriptions-item :label="t('spare.minimum')">{{qty(detail.minimum_qty)}}</el-descriptions-item><el-descriptions-item :label="t('spare.equipment')">{{(detail.equipment||[]).map(spareEquipmentLabel).join(' · ')||'—'}}</el-descriptions-item><el-descriptions-item :label="t('spare.usedIn')"><div v-for="u in detail.used_in" :key="u.part_id" class="sp-used">{{u.equipment_code}} · {{localText(u.equipment_name).text}} · {{localText(u.part_name).text}}</div><span v-if="!detail.used_in?.length" class="sp-muted">{{detail.no_part_note ? t('spare.noPartNote')+'：'+detail.no_part_note : t('spare.usedInNone')}}</span></el-descriptions-item><el-descriptions-item :label="t('spare.note')">{{visibleSpareNote(detail.note||{},detail.source_lang)||'—'}}</el-descriptions-item></el-descriptions>
    <h4>{{t('spare.location')}}</h4><div v-for="b in detail.balances" :key="b.id" class="sp-balance"><b>{{b.location}}</b><span>{{t('spare.onHand')}} {{qty(b.quantity)}} · {{t('spare.reserved')}} {{qty(b.reserved_qty)}} · {{t('spare.available')}} {{qty(b.available_qty)}}</span></div>
    <div class="sp-main-actions"><el-button v-if="detail.can_receive" type="primary" @click="act(detail,'receive')">{{t('spare.receive')}}</el-button><el-button v-if="detail.can_request && auth.wide('spare.request')" @click="issue(detail)">{{t('spare.issue')}}</el-button><RowActions :items="detailActions" :max="2" /></div>
    <SpareUsageList :spare-id="detail.id" @changed="changed" @open-task="openTask" />
   </template>
  </el-drawer>
  <SpareForm v-model="formOpen" :part="editing" @saved="changed" @conflict="changed" /><SpareActionDialog v-model="actionOpen" :kind="actionKind" :part="actionPart" :movement="actionMovement" @saved="changed" /><SpareUsageRequest v-model="requestOpen" :part="requestPart" @saved="requested" /><SpareExcelDialog v-model="excelOpen" :filters="{q:q||undefined,equipment_id:equipmentId||undefined,include_inactive:includeInactive,stock_status:stockStatus,incomplete}" @saved="changed" /><TaskDetail v-model="taskOpen" :task-id="taskId" @changed="changed" />
 </div>
</template>
<style scoped>
.spare-page .toolbar .el-input{width:260px}.spare-page .toolbar .el-select{width:230px}.sp-missing{height:auto;min-height:20px;white-space:normal;line-height:1.5;text-align:left}.sp-missing-edit{cursor:pointer}.sp-cards{display:flex;flex-direction:column;gap:10px}.sp-card{background:var(--el-bg-color);border:1px solid var(--el-border-color-light);border-radius:8px;padding:12px;overflow-wrap:anywhere}.sp-card-title{display:flex;gap:10px;align-items:flex-start;cursor:pointer}.sp-card-title>div{min-width:0;flex:1;line-height:1.6}.sp-card-title img{width:58px;height:58px;object-fit:contain}.sp-card-title small,.sp-muted{color:var(--el-text-color-secondary);font-size:13px;line-height:1.6}.sp-stock{display:flex;flex-wrap:wrap;gap:8px 18px;line-height:1.8;margin:8px 0}.sp-stock b{color:var(--el-text-color-primary)}.sp-locations{margin:4px 0 8px}.sp-record-head{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:12px 0}.sp-record-head h3{margin:0}.sp-record-head .el-select{width:220px}.sp-moves{display:flex;flex-direction:column;gap:8px}.sp-detail-photo{width:100%;max-height:230px;object-fit:contain}.sp-detail{margin-top:14px}.sp-parameters{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.6}.sp-model{overflow-wrap:anywhere}.sp-used{line-height:1.7;overflow-wrap:anywhere}.sp-balance{display:flex;flex-direction:column;line-height:1.7;margin-bottom:8px}.sp-main-actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:14px 0}.sp-offline{color:var(--el-color-warning);line-height:1.6}@media(max-width:767px){.spare-page .toolbar .el-input,.spare-page .toolbar .el-select{width:100%}.sp-stock{gap:4px 12px}.sp-record-head .el-select{width:100%}}
</style>
