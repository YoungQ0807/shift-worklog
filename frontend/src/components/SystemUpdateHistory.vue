<script setup>
// 系统更新 → 更新记录：装过的每个版本、什么时候谁更新的、改了什么（永久保留）。
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElButton, ElDialog, ElMessage, ElTag } from 'element-plus'
import api from '../api'
import { translateError } from '../apiErrors'

const open = defineModel({ type: Boolean })
const { t, locale } = useI18n()
const rows = ref([])
const loading = ref(false)
const fetching = ref(null) // 正在重新获取哪一条

const err = (e) => ElMessage.error(translateError(e.response?.data?.detail || '', locale.value, t) || t('common.requestFailed'))
const time = (d) => new Date(d).toLocaleString('sv-SE').slice(0, 16)

watch(open, async (v) => {
  if (!v) return
  loading.value = true
  try {
    rows.value = (await api.get('/system-update/history', { silent: true })).data
  } catch (e) { err(e) } finally { loading.value = false }
})
async function retry(row) {
  fetching.value = row.id
  try {
    Object.assign(row, (await api.post(`/system-update/history/${row.id}/commits`, null, { silent: true, timeout: 45000 })).data)
  } catch (e) { err(e) } finally { fetching.value = null }
}
</script>

<template>
  <el-dialog v-model="open" :title="t('upd.history')" width="min(720px, 94vw)" append-to-body>
    <div v-loading="loading" class="update-history">
      <p v-if="!rows.length && !loading" class="uh-muted">{{ t('upd.histEmpty') }}</p>
      <section v-for="(r, i) in rows" :key="r.id">
        <div class="uh-head">
          <b>{{ time(r.installed_at) }}</b>
          <span>{{ r.by_name || t('upd.histServer') }}</span>
          <span class="uh-muted">{{ r.from_sha ? `${r.from_sha.slice(0, 7)} → ` : '' }}{{ r.sha.slice(0, 7) }}</span>
          <el-tag v-if="i === 0" size="small" type="success">{{ t('upd.histNow') }}</el-tag>
        </div>
        <template v-if="r.commits?.length">
          <p class="uh-muted">{{ t('upd.changes', { n: r.commits.length }) }}</p>
          <ul><li v-for="(c, k) in r.commits" :key="k">{{ c.title }}</li></ul>
        </template>
        <p v-else-if="!r.from_sha" class="uh-muted">{{ t('upd.histFirst') }}</p>
        <p v-else-if="r.commits" class="uh-muted">{{ t('upd.histNone') }}</p>
        <p v-else class="uh-muted">
          {{ t('upd.histMissing') }}
          <el-button size="small" :loading="fetching === r.id" @click="retry(r)">{{ t('upd.histRetry') }}</el-button>
        </p>
      </section>
    </div>
  </el-dialog>
</template>

<style scoped>
.update-history { height: min(60vh, 560px); overflow-y: auto; font-size: 14px; line-height: 1.6; }
.update-history section { padding: 10px 0; border-bottom: 1px solid var(--el-border-color-lighter); }
.uh-head { display: flex; flex-wrap: wrap; gap: 4px 12px; align-items: center; }
.update-history p { margin: 4px 0; }
.update-history ul { margin: 0; padding-left: 20px; overflow-wrap: anywhere; }
.uh-muted { color: var(--el-text-color-secondary); }
</style>
