<script setup>
// 账号（管理员）：列出所有登录账号；这里只新建系统管理员账号。
// 名册里的人（班长、成员……）的账号在「员工名册 → 账号」里开，姓名、班组、角色以名册为准。
import AccountDialog from '../components/AccountDialog.vue'
import RowActions from '../components/RowActions.vue'
import { colWidth, tagsWidth, useActionsWidth, useNarrow } from '../rowActions'
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElCheckbox, ElDialog, ElForm, ElFormItem, ElInput,
  ElMessage, ElMessageBox, ElOption, ElSelect, ElTable,
  ElTableColumn, ElTag,
} from 'element-plus'
import dayjs from 'dayjs'
import api from '../api'
import { LANGS, localName } from '../i18n'
import { useAuth } from '../stores/auth'
import { confirmBox } from '../confirm'

const { t } = useI18n()
const auth = useAuth()
const narrow = useNarrow()
const users = ref([])
const workers = ref([])

async function load() {
  const [u, w] = await Promise.all([api.get('/users'), api.get('/workers', { params: { include_inactive: true } })])
  users.value = u.data
  workers.value = w.data
}
onMounted(load)
const workerName = (id) => workers.value.find((w) => w.id === id)?.name || ''
const isLocked = (u) => u.locked_until && dayjs(u.locked_until).isAfter(dayjs())
// 多个车间时按车间看，默认当前车间；0 = 全部。查不到车间的账号总是列出来，免得漏掉
const deptFilter = ref(auth.dept || 0)
const manyDept = computed(() => auth.departments.length > 1)
const deptOf = (u) => workers.value.find((w) => w.id === u.worker_id)?.department_id ?? auth.teamById(u.team_id)?.department_id
const inDept = (u) => !manyDept.value || !deptFilter.value || !deptOf(u) || deptOf(u) === deptFilter.value
const teamText = (u) => auth.teamLabel(u.team_id) || (manyDept.value && deptOf(u) && deptOf(u) !== auth.dept ? auth.deptName(deptOf(u)) : '')
const admins = computed(() => users.value.filter((u) => u.role === 'admin'))
// 名册里已经离职、账号却还能登录的（以前用 Excel 导入改离职留下的）：列出来由人核对后停用
const isLeaver = (u) => u.role !== 'admin' && u.is_active && workers.value.find((w) => w.id === u.worker_id)?.is_active === false
const leavers = computed(() => users.value.filter(isLeaver))
const onlyLeavers = ref(false)
const staff = computed(() => (onlyLeavers.value ? leavers.value : users.value.filter((u) => u.role !== 'admin' && inDept(u))))

// ---- 列宽：按当前语言的实际文字算（表头和内容取宽的），三种语言都不折行、不截断 ----
const pageEl = ref(null)
const pageW = ref(1100)
let ro
onMounted(() => {
  ro = new ResizeObserver(([e]) => { pageW.value = e.contentRect.width })
  if (pageEl.value) ro.observe(pageEl.value)
})
onUnmounted(() => ro?.disconnect())
const longer = (a, b) => (a.length >= b.length ? a : b)
const toggleLabel = (u) => (u.is_active ? t('acc.disable') : t('acc.enable'))
const statusLabel = (u) => (isLocked(u) ? t('acc.locked') : !u.is_active ? t('acc.disabled') : t('acc.active'))
const loginText = (u) => (u.last_login_at ? dayjs(u.last_login_at).format('MM-DD HH:mm') : '—')
const W = computed(() => ({
  lastLogin: colWidth(t('users.lastLogin'), ['11-25 07:17']),
  team: colWidth(t('users.team'), staff.value.map(teamText)),
  status: Math.max(colWidth(t('users.status')),
    ...staff.value.map((u) => Math.ceil(tagsWidth([statusLabel(u), u.must_change_password && t('dp.mustChange')]) + 26))),
  worker: colWidth(t('users.worker'), staff.value.map((u) => workerName(u.worker_id) || u.full_name), 8),
  username: colWidth(t('users.username'), [...staff.value.map((u) => u.username), t('acc.teamLogin')]),
}))
// 两张表（电脑）和卡片（手机）用同一份操作
const adminActions = (row) => [{ label: t('users.resetPassword'), type: 'primary', onClick: () => resetPassword(row) },
  ...(row.id !== auth.user?.id ? [{ label: toggleLabel(row), type: row.is_active ? 'danger' : 'success', onClick: () => toggleActive(row) },
    { label: t('common.delete'), type: 'danger', onClick: () => removeUser(row) }] : [])]
// 名册里的人的账号：和「员工名册 → 账号」同一个弹窗（用户名、密码、位数规则都在里面）
const accOpen = ref(false)
const accWorker = ref(null)
function openAccount(u) {
  accWorker.value = workers.value.find((w) => w.id === u.worker_id) || { id: u.worker_id, name: u.full_name }
  accOpen.value = true
}
const staffActions = (row) => [{ label: t('acc.btn'), type: 'primary', onClick: () => openAccount(row) },
  ...(isLocked(row) ? [{ label: t('acc.unlock'), type: 'warning', onClick: () => unlock(row) }] : []),
  { label: t('users.relink'), onClick: () => openRelink(row) },
  { label: toggleLabel(row), type: row.is_active ? 'danger' : 'success', onClick: () => toggleActive(row) }]
// 系统管理员表：重置密码、停用
const adminActW = useActionsWidth(() => [t('users.resetPassword'), longer(t('acc.disable'), t('acc.enable')), t('common.delete')])
// 名册账号表：账号、（解锁）、改关联、停用；放不下就把最后的「停用」收进「⋯」
const staffLabels = () => [t('acc.btn'), ...(staff.value.some(isLocked) ? [t('acc.unlock')] : []),
  t('users.relink'), longer(t('acc.disable'), t('acc.enable'))]
const fullActW = useActionsWidth(staffLabels)
const staffMax = computed(() => {
  const w = W.value
  const others = w.worker + w.username + w.team + w.status + w.lastLogin
  return others + fullActW.value <= pageW.value - 2 ? 99 : staffLabels().length - 1
})
const staffActW = useActionsWidth(staffLabels, 2, true, () => staffMax.value)

// ---- 新建系统管理员 ----
const dialog = ref(false)
const form = reactive({})
function openCreate() {
  Object.assign(form, { username: '', password: '', full_name: '', lang: 'zh' })
  dialog.value = true
}
async function save() {
  await api.post('/users', { ...form })
  dialog.value = false
  ElMessage.success(t('common.saved'))
  load()
}
// 删除管理员账号：只有没用过的（没登录过）能删；用过的服务器会拒绝，提示改成停用
async function removeUser(u) {
  await confirmBox(t('users.deleteConfirm', { n: u.username }), t('common.delete'),
    { type: 'warning', confirmButtonText: t('common.delete'), cancelButtonText: t('common.cancel'), confirmButtonClass: 'el-button--danger' })
  await api.delete(`/users/${u.id}`)
  ElMessage.success(t('common.deleted'))
  load()
}
async function toggleActive(u) {
  await api.patch(`/users/${u.id}`, { is_active: !u.is_active })
  load()
}
async function resetPassword(u) { // 系统管理员账号：至少 6 位，和服务器一致
  const { value } = await ElMessageBox.prompt(t('users.newPassword'), `${t('users.resetPassword')} · ${u.full_name}`, {
    inputType: 'password', inputPattern: /^.{6,}$/, inputErrorMessage: '≥ 6',
  })
  await api.post(`/users/${u.id}/reset-password`, { password: value })
  ElMessage.success(t('common.saved'))
  load()
}
async function unlock(u) {
  await api.post(`/users/${u.id}/unlock`)
  ElMessage.success(t('common.saved'))
  load()
}
// 改关联到名册里的另一个人（升级时自动建的名册记录不对时用）
const relinkOpen = ref(false)
const relink = reactive({ user: null, worker_id: null })
function openRelink(u) {
  Object.assign(relink, { user: u, worker_id: u.worker_id })
  relinkOpen.value = true
}
async function saveRelink() {
  await api.put(`/users/${relink.user.id}/worker`, { worker_id: relink.worker_id })
  relinkOpen.value = false
  ElMessage.success(t('common.saved'))
  load()
}
const freeWorkers = computed(() => workers.value.filter((w) => !users.value.some((u) => u.worker_id === w.id && u.id !== relink.user?.id)))
</script>

<template>
  <div ref="pageEl" class="page">
    <div class="toolbar">
      <p class="muted small hint" :title="t('users.hint')">{{ t('users.hint') }}</p>
      <el-button type="primary" @click="openCreate">{{ t('users.addAdmin') }}</el-button>
    </div>

    <h3>{{ t('users.admins') }}</h3>
    <template v-if="narrow">
      <article v-for="row in admins" :key="row.id" class="u-card">
        <div class="u-top"><b>{{ $pn(row.full_name) }}</b><RowActions :items="adminActions(row)" :keep="1" /></div>
        <div class="muted small">{{ row.username }} · {{ t('users.lastLogin') }} {{ loginText(row) }}</div>
      </article>
    </template>
    <el-table v-else :data="admins" size="small" border>
      <el-table-column prop="username" :label="t('users.username')" min-width="120" />
      <el-table-column prop="full_name" :label="t('users.fullName')" min-width="120">
        <template #default="{ row }">{{ $pn(row.full_name) }}</template>
      </el-table-column>
      <el-table-column :label="t('users.lastLogin')" :width="W.lastLogin"><template #default="{ row }">{{ loginText(row) }}</template></el-table-column>
      <el-table-column :label="t('common.actions')" :width="adminActW" fixed="right">
        <template #default="{ row }">
          <RowActions :items="adminActions(row)" />
        </template>
      </el-table-column>
    </el-table>

    <div class="staff-head">
      <h3>{{ t('users.staff') }}</h3>
      <el-checkbox v-if="leavers.length || onlyLeavers" v-model="onlyLeavers" class="leavers" :title="t('users.leaversHint')">{{ t('users.leavers', { n: leavers.length }) }}</el-checkbox>
      <el-select v-if="manyDept" v-model="deptFilter" :disabled="onlyLeavers" class="dept-sel" :aria-label="t('dept.title')">
        <el-option v-for="d in auth.departments" :key="d.id" :value="d.id" :label="localName(d)" />
        <el-option :value="0" :label="t('dept.all')" />
      </el-select>
    </div>
    <template v-if="narrow">
      <article v-for="row in staff" :key="row.id" class="u-card">
        <div class="u-top"><b>{{ workerName(row.worker_id) || row.full_name }}</b><RowActions :items="staffActions(row)" :keep="1" /></div>
        <div class="muted small">{{ [/^w\d+$/.test(row.username) ? t('acc.teamLogin') : row.username, teamText(row)].filter(Boolean).join(' · ') }}</div>
        <div class="u-foot">
          <el-tag :type="isLocked(row) ? 'danger' : row.is_active ? 'success' : 'info'" size="small">{{ statusLabel(row) }}</el-tag>
          <el-tag v-if="row.must_change_password" type="warning" size="small" effect="plain">{{ t('dp.mustChange') }}</el-tag>
          <span class="muted small">{{ t('users.lastLogin') }} {{ loginText(row) }}</span>
        </div>
      </article>
    </template>
    <el-table v-else :data="staff" size="small" border>
      <el-table-column :label="t('users.worker')" :min-width="W.worker">
        <template #default="{ row }"><b>{{ workerName(row.worker_id) || row.full_name }}</b></template>
      </el-table-column>
      <el-table-column :label="t('users.username')" :min-width="W.username">
        <template #default="{ row }"><span v-if="!/^w\d+$/.test(row.username)">{{ row.username }}</span><span v-else class="muted">{{ t('acc.teamLogin') }}</span></template>
      </el-table-column>
      <el-table-column :label="t('users.team')" :width="W.team"><template #default="{ row }">{{ teamText(row) }}</template></el-table-column>
      <el-table-column :label="t('users.status')" :width="W.status">
        <template #default="{ row }">
          <div class="tags">
          <el-tag v-if="isLocked(row)" type="danger" size="small">{{ t('acc.locked') }}</el-tag>
          <el-tag v-else-if="!row.is_active" type="info" size="small">{{ t('acc.disabled') }}</el-tag>
          <el-tag v-else type="success" size="small">{{ t('acc.active') }}</el-tag>
          <el-tag v-if="row.must_change_password" type="warning" size="small" effect="plain">{{ t('dp.mustChange') }}</el-tag>
          </div>
        </template>
      </el-table-column>
      <el-table-column :label="t('users.lastLogin')" :width="W.lastLogin"><template #default="{ row }">{{ loginText(row) }}</template></el-table-column>
      <el-table-column :label="t('common.actions')" :width="staffActW" fixed="right">
        <template #default="{ row }">
          <RowActions :max="staffMax" :items="staffActions(row)" />
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialog" data-enter="save" :title="t('users.addAdmin')" width="min(420px, 94vw)" append-to-body>
      <el-form label-position="top">
        <el-form-item :label="t('users.username')"><el-input v-model="form.username" /></el-form-item>
        <el-form-item :label="t('users.password')"><el-input v-model="form.password" type="password" show-password /></el-form-item>
        <el-form-item :label="t('users.fullName')"><el-input v-model="form.full_name" /></el-form-item>
        <el-form-item :label="t('users.lang')">
          <el-select v-model="form.lang"><el-option v-for="l in LANGS" :key="l.code" :label="l.label" :value="l.code" /></el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!form.username || form.password.length < 6 || !form.full_name" @click="save">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>

    <AccountDialog v-model="accOpen" :worker="accWorker" @saved="load" />

    <el-dialog v-model="relinkOpen" data-enter="cancel" :title="t('users.relink')" width="min(420px, 94vw)" append-to-body>
      <p class="muted small">{{ t('users.relinkHint') }}</p>
      <el-select v-model="relink.worker_id" filterable style="width: 100%">
        <el-option v-for="w in freeWorkers" :key="w.id" :label="[w.name, auth.teamLabel(w.team_id) || (auth.isHere(w) ? '' : auth.deptName(w.department_id))].filter(Boolean).join(' · ')" :value="w.id" />
      </el-select>
      <template #footer>
        <el-button @click="relinkOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!relink.worker_id" @click="saveRelink">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.toolbar { display: flex; gap: 8px; align-items: center; margin-bottom: 4px; }
.hint { flex: 1; min-width: 0; margin: 0; line-height: 1.6; }
@media (max-width: 767px) { .hint { flex: 1 1 100%; } }
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; }
h3 { margin: 16px 0 8px; font-size: 15px; }
.staff-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: 16px 0 8px; }
.staff-head h3 { margin: 0; }
/* 出现时不撑高这一行，也不把车间下拉挤走 */
.leavers { flex: 1; min-width: 0; height: 24px; }
.dept-sel { width: 220px; max-width: 55%; }
@media (max-width: 767px) {
  .staff-head { flex-wrap: wrap; }
  .leavers { order: 1; flex: 1 0 100%; }
}
.tags { display: flex; gap: 4px; flex-wrap: nowrap; }
/* 说明文字：电脑上一行，放不下显示省略号（鼠标放上去看全文） */
@media (min-width: 768px) { .hint { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } }
.u-card { background: var(--el-bg-color); border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; line-height: 1.6; }
.u-top { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.u-top b { min-width: 0; overflow-wrap: anywhere; }
.u-foot { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
</style>
