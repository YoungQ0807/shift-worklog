<script setup>
// 角色权限（管理员）：一次设置一个角色，权限按组折叠；每组有快捷档，可以从别的角色复制。
// 所有改动先放在草稿里，底部「查看并保存」列出改了什么，确认后只提交改过的项。
// 分组、可选范围、快捷档、依赖都由后端返回（/roles/perms、/roles/presets），名称在 roleMessages.js。
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { onBeforeRouteLeave } from 'vue-router'
import {
  ElButton, ElCheckbox, ElDialog, ElForm, ElFormItem, ElInput, ElMessage, ElOption, ElRadioButton, ElRadioGroup, ElSelect, ElTag,
} from 'element-plus'
import api, { SLOW } from '../api'
import { translateError } from '../apiErrors'
import TriNames from '../components/TriNames.vue'
import { useNarrow } from '../rowActions'
import { useAuth } from '../stores/auth'
import { localName } from '../i18n'
import { confirmBox } from '../confirm'

const { t, locale } = useI18n()
const auth = useAuth()
const narrow = useNarrow()
const roles = ref([])
const defs = ref([])
const presets = ref({})
const view = ref('edit')
const draft = ref(null) // 正在改的角色（副本）
const base = computed(() => roles.value.find((r) => r.id === draft.value?.id))
const NAMES = ['name_zh', 'name_sr', 'name_en']
const FIELDS = [...NAMES, 'login_mode', 'show_on_top', 'department_id']

const name = (r) => r?.[`name_${locale.value}`] || ''
// 使用范围：department_id 空 = 内置（全厂共用），否则只属于那个车间。只有一个车间时不显示（停用的也算，免得看不出角色归了停用的车间）。
const manyDept = computed(() => auth.departments.length > 1)
const ofLabel = (r) => (r.department_id ? localName(auth.deptById(r.department_id)) : t('rp.shared'))
const lists = computed(() => {
  if (!manyDept.value) return [{ key: 'all', rows: roles.value }]
  const own = roles.value.filter((r) => r.department_id)
  return [{ key: 'shared', title: t('rp.shared'), rows: roles.value.filter((r) => !r.department_id) },
    { key: 'own', title: localName(auth.currentDept), rows: own }]
})
// 班组管理员（role.manage）：只能改本班组专用的自定义角色（不含自己的），给出的权限不超过自己的。和后端 routers/roles.py 一致
const RANK = ['none', 'self', 'team', 'dept', 'all']
const within = (key, s) => auth.isAdmin || RANK.indexOf(s) <= RANK.indexOf(auth.scope(key))
const withinAll = (perms) => Object.entries(perms).every(([k, s]) => s === 'none' || (['topology.view', 'camera.view'].includes(k) && s === 'all') || within(k, s)) // 前两项人人都有
const editable = computed(() => auth.isAdmin || (!!base.value && !base.value.is_builtin
  && base.value.department_id === auth.user?.department_id && base.value.id !== auth.user?.role_info?.id && withinAll(base.value.permissions)))
const usable = computed(() => roles.value.filter((r) => withinAll(r.permissions))) // 能拿来复制的
const scopeOptions = computed(() => auth.departments.filter((d) => d.is_active || d.id === draft.value?.department_id))
const draftDept = computed({ get: () => draft.value.department_id || 0, set: (v) => { draft.value.department_id = v || null } })
const permName = (key) => t('rp.perms.' + key.replace('.', '_'))
const isOn = (r, key) => (r.permissions[key] || 'none') !== 'none'
const errText = (e) => translateError(e.response?.data?.detail || '', locale.value, t) || t('common.requestFailed')

async function loadRoles(id) {
  roles.value = (await api.get('/roles')).data
  pick(roles.value.find((r) => r.id === id) || roles.value[0])
}
function pick(r) { draft.value = r ? JSON.parse(JSON.stringify(r)) : null }
onMounted(async () => {
  const [d, p] = await Promise.all([api.get('/roles/perms'), api.get('/roles/presets'), loadRoles()])
  defs.value = d.data
  presets.value = p.data
})

// ---- 改动 ----
const permChanges = computed(() => (base.value ? defs.value.filter((d) => draft.value.permissions[d.key] !== base.value.permissions[d.key]) : []))
const fieldChanges = computed(() => (base.value ? FIELDS.filter((f) => draft.value[f] !== base.value[f]) : []))
const count = computed(() => permChanges.value.length + (fieldChanges.value.length ? 1 : 0))
const changedKeys = computed(() => new Set(permChanges.value.map((d) => d.key)))
async function mayLeave() {
  if (!count.value) return true
  try {
    await confirmBox(t('rp.leave', { n: name(base.value) }), { type: 'warning', confirmButtonText: t('rp.discard'), cancelButtonText: t('rp.stay') })
    return true
  } catch { return false }
}
async function select(id) {
  if (id !== draft.value?.id && await mayLeave()) pick(roles.value.find((r) => r.id === id))
}
async function editFromCompare(id) {
  if (id !== draft.value?.id && !(await mayLeave())) return
  if (id !== draft.value?.id) pick(roles.value.find((r) => r.id === id))
  view.value = 'edit'
}
onBeforeRouteLeave(() => !auth.user || mayLeave()) // 切标签、切车间、去别的页面都先问；已经退出登录就不拦
const beforeUnload = (e) => { if (count.value) e.preventDefault() }
window.addEventListener('beforeunload', beforeUnload)
onBeforeUnmount(() => window.removeEventListener('beforeunload', beforeUnload))

// ---- 分组、搜索 ----
const opened = ref(new Set(['task']))
const search = ref('')
const onlyOn = ref(false)
const filtering = computed(() => onlyOn.value || !!search.value.trim())
const groups = computed(() => [...new Set(defs.value.map((d) => d.group))].map((key) => {
  const all = defs.value.filter((d) => d.group === key)
  const q = search.value.trim().toLowerCase()
  // 「只看已开的」把改动前开着的也留下，关掉一项时这一行不会突然消失
  const rows = all.filter((d) => (!q || permName(d.key).toLowerCase().includes(q))
    && (!onlyOn.value || isOn(draft.value, d.key) || isOn(base.value, d.key)))
  return { key, rows, total: all.length, on: all.filter((d) => isOn(draft.value, d.key)).length,
    presets: editable.value ? (presets.value[key] || []).filter((p) => withinAll(p.permissions)) : [] }
}).filter((g) => g.rows.length))
function toggle(key) {
  const s = new Set(opened.value)
  if (!s.delete(key)) s.add(key)
  opened.value = s
}
const presetOn = (p) => Object.entries(p.permissions).every(([k, v]) => draft.value.permissions[k] === v)
const applyPreset = (p) => Object.assign(draft.value.permissions, p.permissions)
// 固定显示的提示：查看类的不写（一看就明白），真的缺了在保存前提醒
const needsText = (d) => (d.needs || []).filter((k) => !k.endsWith('.view')).map(permName).join('、')
const warnings = computed(() => defs.value.filter((d) => draft.value && isOn(draft.value, d.key))
  .flatMap((d) => (d.needs || []).filter((k) => !isOn(draft.value, k) && !(k === 'wincc.view' && isOn(draft.value, 'wincc.edit'))).map((k) => t('rp.warn', { a: permName(d.key), b: permName(k) }))))

// ---- 保存 ----
const reviewOpen = ref(false)
const saving = ref(false)
async function save() {
  const r = draft.value
  const body = { revision: base.value.revision }
  if (permChanges.value.length) body.permissions = Object.fromEntries(permChanges.value.map((d) => [d.key, r.permissions[d.key]]))
  for (const f of fieldChanges.value) body[f] = r[f]
  saving.value = true
  try {
    const { data } = await api.patch(`/roles/${r.id}`, body, { ...SLOW, silent: true })
    reviewOpen.value = false
    if (data.department_id && data.department_id !== auth.dept) { // 改成别的车间专用：这里看不到了
      roles.value = roles.value.filter((x) => x.id !== data.id)
      pick(roles.value[0])
      ElMessage.success(t('rp.moved', { n: name(data), d: ofLabel(data) }))
    } else {
      roles.value = roles.value.map((x) => (x.id === data.id ? data : x))
      pick(data)
      ElMessage.success(t('common.saved'))
    }
    await auth.refreshMe() // 自己的权限可能也变了
  } catch (e) {
    if (/^(role changed by|page outdated)/.test(e.response?.data?.detail || '')) {
      reviewOpen.value = false
      await loadRoles(r.id)
      // 别人把它删了或改成别的车间专用：这里已经没有了，别让人以为还在改原来那个
      ElMessage.warning(t(base.value?.id === r.id ? 'rp.reload' : 'rp.gone', { n: name(r) }))
    } else ElMessage.error(errText(e))
  } finally {
    saving.value = false
  }
}

// ---- 名称和登录方式 ----
const settingsOpen = ref(false)
async function remove() {
  const r = base.value
  try {
    await confirmBox(t('rp.delConfirm', { n: name(r) }), t('common.delete'), { type: 'warning' })
  } catch { return }
  await api.delete(`/roles/${r.id}`)
  settingsOpen.value = false
  loadRoles()
}

// ---- 复制、新建 ----
const copyOpen = ref(false)
const copyId = ref(null)
function openCopy() { copyId.value = null; copyOpen.value = true }
function copy() {
  draft.value.permissions = { ...roles.value.find((r) => r.id === copyId.value).permissions }
  copyOpen.value = false
}
const addOpen = ref(false)
const fresh = ref({ name: '', from: 0, dept: 0 })
async function openAdd() {
  if (!(await mayLeave())) return
  pick(base.value)
  fresh.value = { name: '', from: 0, dept: (auth.isAdmin ? auth.dept : auth.user.department_id) || 0 }
  addOpen.value = true
}
async function add() {
  const n = fresh.value.name.trim()
  const body = { name_zh: '', name_sr: '', name_en: '', [`name_${locale.value}`]: n, login_mode: 'pin', permissions: {} }
  if (manyDept.value) body.department_id = fresh.value.dept || null // 不传 = 服务器按当前车间
  if (fresh.value.from) body.copy_from_role_id = fresh.value.from
  else body.permissions = { 'task.view': 'team' }
  if (!auth.isAdmin) body.department_id = auth.user.department_id
  saving.value = true
  try {
    const { data } = await api.post('/roles', body, SLOW)
    addOpen.value = false
    view.value = 'edit'
    await loadRoles(data.id)
  } finally {
    saving.value = false
  }
}

// ---- 对比（只看） ----
const onlyDiff = ref(false)
const compareRows = computed(() => defs.value.filter((d) => !onlyDiff.value || new Set(roles.value.map((r) => r.permissions[d.key])).size > 1))
const scopeType = { none: 'info', self: 'warning', team: 'primary', dept: 'success', all: 'danger' }
</script>

<template>
  <div class="page roles-page">
    <div class="rp-head">
      <el-radio-group v-if="!narrow" v-model="view" size="small">
        <el-radio-button value="edit">{{ t('rp.edit') }}</el-radio-button>
        <el-radio-button value="compare">{{ t('rp.compare') }}</el-radio-button>
      </el-radio-group>
      <span class="sp" />
      <el-button type="primary" @click="openAdd">{{ t('rp.add') }}</el-button>
    </div>
    <p class="muted small">{{ view === 'compare' && !narrow ? t('rp.compareHint') : t('rp.hint') }}</p>

    <template v-if="view === 'compare' && !narrow">
      <el-checkbox v-model="onlyDiff">{{ t('rp.onlyDiff') }}</el-checkbox>
      <div class="wrap">
        <table class="matrix">
          <thead><tr><th class="perm" /><th v-for="r in roles" :key="r.id"><el-button link type="primary" @click="editFromCompare(r.id)">{{ name(r) }}</el-button></th></tr></thead>
          <tbody>
            <template v-for="(d, i) in compareRows" :key="d.key">
              <tr v-if="d.group !== compareRows[i - 1]?.group" class="mgroup"><td class="perm">{{ t('rp.groups.' + d.group) }}</td><td :colspan="roles.length" /></tr>
              <tr>
                <td class="perm">{{ permName(d.key) }}</td>
                <td v-for="r in roles" :key="r.id"><el-tag :type="scopeType[r.permissions[d.key]]" size="small" effect="plain">{{ t('rp.scopes.' + r.permissions[d.key]) }}</el-tag></td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
    </template>

    <div v-else-if="draft && base" class="rp-body">
      <nav v-if="!narrow" v-rove class="rp-list">
        <template v-for="l in lists" :key="l.key">
          <div v-if="l.title" class="rp-lt">{{ l.title }}</div>
          <button v-for="r in l.rows" :key="r.id" type="button" :class="{ on: r.id === draft.id }" @click="select(r.id)">
            <span>{{ name(r) }}</span><small>{{ t('rp.people', { n: r.people }) }}</small>
          </button>
          <div v-if="l.key === 'own' && !l.rows.length" class="rp-lt none">{{ t('rp.noOwn') }}</div>
        </template>
      </nav>
      <div class="rp-main">
        <div class="rp-card rp-role">
          <div class="rp-line">
            <el-select v-if="narrow" :model-value="draft.id" class="grow" :aria-label="t('rp.role')" @change="select">
              <el-option v-for="r in roles" :key="r.id" :value="r.id" :label="manyDept && r.department_id ? `${name(r)} · ${ofLabel(r)}` : name(r)" />
            </el-select>
            <b v-else class="grow rp-name">{{ name(draft) }}</b>
            <el-tag v-if="manyDept" size="small" effect="plain" :type="base.department_id ? 'success' : 'primary'">{{ ofLabel(base) }}</el-tag>
            <el-tag v-else-if="draft.is_builtin" size="small" effect="plain">{{ t('rp.builtin') }}</el-tag>
            <span class="muted small">{{ t('rp.people', { n: draft.people }) }}</span>
          </div>
          <div v-if="editable" class="rp-line rp-btns">
            <el-button @click="openCopy">{{ t('rp.copy') }}</el-button>
            <el-button @click="settingsOpen = true">{{ t('rp.settings') }}</el-button>
          </div>
        </div>

        <p v-if="!editable" class="muted small">{{ t('rp.readOnly') }}</p>

        <div class="rp-line rp-find">
          <el-input v-model="search" class="grow" clearable :placeholder="t('rp.search')" />
          <el-checkbox v-model="onlyOn">{{ t('rp.onlyOn') }}</el-checkbox>
        </div>
        <details class="muted small rp-help">
          <summary>{{ t('rp.scopeHelp') }}</summary>
          <div v-for="s in ['self', 'team', 'dept', 'all']" :key="s"><b>{{ t('rp.scopes.' + s) }}</b>：{{ t('rp.scopeText.' + s) }}</div>
        </details>

        <p v-if="!groups.length" class="muted">{{ t('rp.none') }}</p>
        <section v-for="g in groups" :key="g.key" class="rp-card rp-group">
          <button type="button" class="rp-gh" :aria-expanded="filtering || opened.has(g.key)" @click="toggle(g.key)">
            <span class="arrow">{{ filtering || opened.has(g.key) ? '▾' : '▸' }}</span>
            <b class="grow">{{ t('rp.groups.' + g.key) }}</b>
            <span class="muted small">{{ t('rp.enabled', { n: g.on, m: g.total }) }}</span>
          </button>
          <div v-if="filtering || opened.has(g.key)" class="rp-gb">
            <div v-if="!filtering && g.presets.length" class="rp-quick">
              <span class="muted small">{{ t('rp.quick') }}：</span>
              <button v-for="p in g.presets" :key="p.key" type="button" :class="{ on: presetOn(p) }" @click="applyPreset(p)">{{ t(`rp.presets.${g.key}.${p.key}`) }}</button>
            </div>
            <div v-for="d in g.rows" :key="d.key" :class="['rp-row', { changed: changedKeys.has(d.key) }]">
              <div class="grow">
                {{ permName(d.key) }}
                <el-tag v-if="d.sensitive" size="small" type="warning" effect="plain">{{ t('rp.sensitive') }}</el-tag>
                <div v-if="needsText(d)" class="muted small">{{ t('rp.needs', { p: needsText(d) }) }}</div>
              </div>
              <el-select v-model="draft.permissions[d.key]" :class="['rp-scope', 's-' + draft.permissions[d.key]]" :aria-label="permName(d.key)" :disabled="!editable">
                <el-option v-for="s in d.scopes" :key="s" :value="s" :label="t('rp.scopes.' + s)" :disabled="!within(d.key, s)" />
              </el-select>
            </div>
          </div>
        </section>

        <div v-if="editable" class="rp-bar">
          <span class="grow" role="status">{{ count ? t('rp.changed', { n: count }) : t('rp.noChange') }}</span>
          <el-button :disabled="!count" @click="pick(base)">{{ t('rp.undo') }}</el-button>
          <el-button type="primary" :disabled="!count" @click="reviewOpen = true">{{ t('rp.review') }}</el-button>
        </div>
      </div>
    </div>

    <el-dialog v-model="reviewOpen" data-enter="cancel" :title="t('rp.reviewTitle', { n: name(base) })" width="min(560px, 94vw)" append-to-body>
      <template v-if="base">
        <p class="muted">{{ t('rp.affects', { n: base.people }) }}</p>
        <ul class="rp-changes">
          <li v-for="d in permChanges" :key="d.key">
            <span>{{ permName(d.key) }}</span>
            <span class="rp-diff">{{ t('rp.scopes.' + base.permissions[d.key]) }} → <b>{{ t('rp.scopes.' + draft.permissions[d.key]) }}</b></span>
          </li>
          <li v-if="draft.department_id !== base.department_id">
            <span>{{ t('rp.of') }}</span>
            <span class="rp-diff">{{ ofLabel(base) }} → <b>{{ ofLabel(draft) }}</b></span>
          </li>
          <li v-if="fieldChanges.some((f) => f !== 'department_id')">{{ t('rp.settingsChanged') }}</li>
        </ul>
        <p v-for="w in warnings" :key="w" class="rp-warn">⚠ {{ w }}</p>
      </template>
      <template #footer>
        <el-button @click="reviewOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="saving" @click="save">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="settingsOpen" data-enter="ctrl" :title="t('rp.settings')" width="min(480px, 94vw)" append-to-body>
      <el-form v-if="draft" label-position="top" @submit.prevent>
        <el-form-item :label="t('rp.name')"><TriNames v-model="draft" /></el-form-item>
        <el-form-item :label="t('rp.loginMode')">
          <el-select v-model="draft.login_mode">
            <el-option value="password" :label="t('rp.modes.password')" /><el-option value="pin" :label="t('rp.modes.pin')" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="manyDept && auth.isAdmin" :label="t('rp.of')">
          <el-select v-model="draftDept" :disabled="draft.code === 'member'">
            <el-option :value="0" :label="t('rp.shared')" />
            <el-option v-for="d in scopeOptions" :key="d.id" :value="d.id" :label="t('rp.onlyDept', { d: localName(d) })" />
          </el-select>
          <div class="muted small rp-ofhint">{{ draft.code === 'member' ? t('rp.ofMember') : t('rp.ofHint') }}</div>
        </el-form-item>
        <el-checkbox v-model="draft.show_on_top">{{ t('rp.showOnTop') }}</el-checkbox>
      </el-form>
      <template #footer>
        <el-button v-if="draft && !draft.is_builtin" type="danger" plain style="float: left" @click="remove">{{ t('common.delete') }}</el-button>
        <el-button type="primary" @click="settingsOpen = false">{{ t('common.confirm') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="copyOpen" data-enter="ctrl" :title="t('rp.copy')" width="min(420px, 94vw)" append-to-body>
      <p class="muted">{{ t('rp.copyHint', { n: name(draft) }) }}</p>
      <el-select v-model="copyId" :placeholder="t('rp.copyFrom')" style="width: 100%">
        <el-option v-for="r in usable.filter((x) => x.id !== draft?.id)" :key="r.id" :value="r.id" :label="name(r)" />
      </el-select>
      <template #footer>
        <el-button @click="copyOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!copyId" @click="copy">{{ t('common.confirm') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="addOpen" data-enter="save" :title="t('rp.add')" width="min(420px, 94vw)" append-to-body>
      <el-form label-position="top" @submit.prevent>
        <el-form-item :label="t('rp.name')"><el-input v-model="fresh.name" maxlength="50" /></el-form-item>
        <el-form-item :label="t('rp.base')">
          <el-select v-model="fresh.from">
            <el-option :value="0" :label="t('rp.baseMin')" />
            <el-option v-for="r in usable" :key="r.id" :value="r.id" :label="`${t('rp.copyFrom')}：${name(r)}`" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="manyDept && auth.isAdmin" :label="t('rp.of')">
          <el-select v-model="fresh.dept">
            <el-option :value="auth.dept" :label="t('rp.onlyDept', { d: localName(auth.currentDept) })" />
            <el-option :value="0" :label="t('rp.shared')" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addOpen = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="!fresh.name.trim()" :loading="saving" @click="add">{{ t('rp.add') }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.rp-lt { padding: 8px 10px 4px; font-size: 12px; color: var(--el-text-color-secondary); overflow-wrap: anywhere; }
.rp-lt.none { padding-top: 0; }
.rp-ofhint { line-height: 1.5; margin-top: 4px; }
.rp-head { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.sp, .grow { flex: 1; min-width: 0; }
.muted { color: var(--el-text-color-secondary); }
.small { font-size: 12px; }
.rp-body { display: flex; gap: 16px; align-items: flex-start; }
.rp-list { width: 230px; flex: none; background: var(--el-bg-color); border-radius: 8px; padding: 6px; position: sticky; top: 64px; }
.rp-list button { display: flex; justify-content: space-between; gap: 8px; width: 100%; padding: 10px; border: 0; border-radius: 6px; background: none; font: inherit; text-align: left; cursor: pointer; }
.rp-list button:hover { background: var(--el-fill-color-light); }
.rp-list button.on { background: var(--el-color-primary-light-9); color: var(--el-color-primary); }
.rp-list small { color: var(--el-text-color-secondary); white-space: nowrap; }
.rp-main { flex: 1; min-width: 0; }
.rp-card { background: var(--el-bg-color); border-radius: 8px; margin-bottom: 8px; }
.rp-role { padding: 12px; }
.rp-line { display: flex; align-items: center; gap: 8px; }
.rp-name { font-size: 16px; }
.rp-btns { margin-top: 10px; flex-wrap: wrap; }
.rp-btns .el-button + .el-button { margin-left: 0; }
.rp-find { margin: 10px 0 4px; }
.rp-help { margin-bottom: 10px; line-height: 1.7; }
.rp-help summary { cursor: pointer; }
.rp-gh { display: flex; align-items: center; gap: 8px; width: 100%; min-height: 46px; padding: 8px 12px; border: 0; background: none; font: inherit; text-align: left; cursor: pointer; }
.arrow { width: 14px; color: var(--el-text-color-secondary); }
.rp-gb { padding: 0 12px 8px; }
.rp-quick { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; padding: 2px 0 10px; }
.rp-quick button { padding: 6px 12px; border: 1px solid var(--el-border-color); border-radius: 16px; background: var(--el-bg-color); font: inherit; font-size: 13px; cursor: pointer; }
.rp-quick button.on { border-color: var(--el-color-primary); background: var(--el-color-primary-light-9); color: var(--el-color-primary); }
.rp-row { display: flex; align-items: center; gap: 10px; padding: 7px 12px; margin: 0 -12px; border-top: 1px solid var(--el-border-color-lighter); font-size: 14px; line-height: 1.4; }
.rp-row .grow { overflow-wrap: anywhere; }
.rp-row.changed { background: var(--el-color-warning-light-9); }
.rp-scope { width: 132px; flex: none; }
.rp-scope.s-none :deep(.el-select__selected-item) { color: var(--el-text-color-secondary); }
.rp-bar { position: sticky; bottom: 0; z-index: 5; display: flex; align-items: center; gap: 8px; padding: 10px 12px; background: var(--el-bg-color); border-top: 1px solid var(--el-border-color); border-radius: 8px 8px 0 0; box-shadow: 0 -2px 8px rgb(0 0 0 / 6%); }
.rp-bar .el-button + .el-button { margin-left: 0; }
.rp-changes { list-style: none; margin: 0; padding: 0; }
.rp-changes li { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 4px 12px; padding: 8px 0; border-top: 1px solid var(--el-border-color-lighter); }
.rp-warn { color: var(--warn-text); margin: 8px 0 0; }
.wrap { overflow-x: auto; background: var(--el-bg-color); border-radius: 8px; }
.matrix { border-collapse: collapse; font-size: 13px; min-width: 100%; }
.matrix th, .matrix td { border: 1px solid var(--el-border-color-lighter); padding: 6px 8px; text-align: left; }
.matrix th { background: var(--el-fill-color-light); font-weight: normal; }
.matrix .perm { position: sticky; left: 0; z-index: 1; background: var(--el-bg-color); min-width: 220px; max-width: 320px; }
.matrix th.perm, .mgroup td, .mgroup td.perm { background: var(--el-fill-color-light); font-weight: 600; }
@media (max-width: 767px) {
  /* 让开底部标签栏 */
  .rp-bar { bottom: calc(57px + env(safe-area-inset-bottom)); }
  .rp-btns .el-button { flex: 1; height: auto; min-height: 36px; padding: 6px 8px; }
  .rp-btns .el-button :deep(span) { white-space: normal; line-height: 1.3; }
  .rp-scope { width: 136px; } /* 塞语「svoja ekipa」要放得下 */
}
</style>
