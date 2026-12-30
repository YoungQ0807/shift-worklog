<script setup>
// 指定厂部管理员 / 车间管理员（系统管理员）。
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCard, ElOption, ElSelect, ElTag } from 'element-plus'
import api, { SLOW } from '../api'
import { confirmBox } from '../confirm'

const props = defineProps({ target: { type: Object, required: true }, title: { type: String, required: true } })
const { t } = useI18n()
const admins = ref([])
const candidates = ref([])
const pick = ref(null)

async function load() {
  const { data } = await api.get('/area-admins', { params: props.target })
  admins.value = data.admins
  candidates.value = data.candidates
}
onMounted(load)
watch(() => JSON.stringify(props.target), load)
async function add() {
  await api.post('/area-admins', { ...props.target, user_id: pick.value }, SLOW)
  pick.value = null
  await load()
}
async function remove(a) {
  await confirmBox(t('plant.adminRemove', { n: a.full_name }), t('common.delete'), { type: 'warning' })
  await api.delete(`/area-admins/${a.id}`)
  await load()
}
</script>

<template>
  <el-card shadow="never" class="area-admins-card">
    <template #header><b>{{ title }}</b></template>
    <div class="list">
      <el-tag v-for="a in admins" :key="a.id" closable size="large" :type="a.effective ? 'primary' : 'info'" @close="remove(a)">
        {{ $pn(a.full_name) }}（{{ a.username }}）
      </el-tag>
      <span v-if="!admins.length" class="muted">{{ t('plant.noAdmin') }}</span>
    </div>
    <div class="add">
      <el-select v-model="pick" filterable :placeholder="t('plant.adminPick')" class="who">
        <el-option v-for="u in candidates" :key="u.id" :value="u.id" :label="`${$pn(u.full_name)}（${u.username}）`" />
      </el-select>
      <el-button type="primary" :disabled="!pick" @click="add">{{ t('common.add') }}</el-button>
    </div>
    <p class="muted small">{{ t('plant.adminHint') }}</p>
  </el-card>
</template>

<style scoped>
.area-admins-card { margin-bottom: 16px; }
.list { display: flex; flex-wrap: wrap; gap: 8px; min-height: 32px; align-items: center; }
.add { display: flex; gap: 8px; margin-top: 10px; max-width: 420px; }
.who { flex: 1; min-width: 0; }
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; }
</style>
