<script setup>
// 登录：个人账号（用户名 + 密码）/ 班组账号（选班组 → 点自己的头像 → 输入自己的密码）
import { appTitle } from '../branding'
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElButton, ElCard, ElForm, ElFormItem, ElIcon, ElInput, ElMessage, ElSegmented } from 'element-plus'
import { Lock } from '@element-plus/icons-vue'
import api from '../api'
import { localName } from '../i18n'
import { countByUser } from '../offline'
import { useAuth } from '../stores/auth'
import { useOutbox } from '../stores/outbox'
import { getDept } from '../dept'
import LangSwitch from '../components/LangSwitch.vue'
import WorkerAvatar from '../components/WorkerAvatar.vue'

const { t, locale } = useI18n()
const auth = useAuth()
const outbox = useOutbox()
const router = useRouter()
const route = useRoute()

const read = (k) => { try { return localStorage.getItem(k) } catch { return null } }
const save = (k, v) => { try { localStorage.setItem(k, v) } catch { /* 存不了就算了 */ } }

const mode = ref(read('login_mode') || 'personal') // personal / team
watch(mode, (v) => save('login_mode', v))
const loading = ref(false)

function fail(e) {
  ElMessage.closeAll()
  const st = e?.response?.status
  const m = /(\d+) min/.exec(e?.response?.data?.detail || '')
  ElMessage.error(st === 423 ? t('login.locked', { n: m ? m[1] : 10 }) : t('login.failed'))
}
const done = () => router.replace(route.query.next || '/')

// ---- 个人账号 ----
const form = reactive({ username: '', password: '' })
async function submit() {
  if (!form.username || !form.password) return
  loading.value = true
  try {
    await auth.login(form.username.trim(), form.password)
    done()
  } catch (e) {
    if (e?.response?.data?.detail === 'use team login') { ElMessage.closeAll(); ElMessage.warning(t('login.useTeam')); mode.value = 'team'; return }
    fail(e)
  } finally {
    loading.value = false
  }
}

// ---- 班组账号 ----
const teams = ref([])
const teamId = ref(Number(read('login_team')) || null) // 记住上次选的班组（共用手机时方便）
const people = ref([])
const unsentCounts = ref(new Map())
const unsentLabel = (id) => t('outbox.unsentCount', { n: unsentCounts.value.get(id) })
const person = ref(null)
const pin = ref('')
const pinInput = ref()
// 多个车间时：显示从导航页选的车间，班组账号只列这个车间的班组
const dept = ref(getDept())
// 退出超时后，已发出的请求仍可能完成。
watch(() => outbox.lastSyncedTaskIds.length, async () => {
  try {
    unsentCounts.value = await countByUser()
  } catch { /* 本地存储不可用时仍可登录 */ }
}, { immediate: true })
onMounted(async () => {
  try {
    auth.departments = (await api.get('/departments', { silent: true })).data.departments
  } catch { /* 断网 */ }
  // 记住的车间已经停用或删除：重新选，不然班组列表是空的
  if (dept.value && auth.departments.length && !auth.departments.some((d) => d.id === dept.value && d.is_active)) {
    auth.setDept(dept.value = null)
    if (auth.multiDept) return router.replace({ name: 'portal' })
  }
  if (mode.value === 'team') loadTeams()
})
const deptObj = computed(() => (auth.multiDept ? auth.departments.find((d) => d.id === dept.value) : null))
// 读不到（网络不通、手机没装证书……）时说「连不上」并给「重试」，不要说成「还没有班组」（用户 2026-12-10：苹果手机上看不到班组）
const loadFailed = ref(false)
const teamsLoading = ref(false)
async function loadTeams() {
  const params = auth.multiDept && dept.value ? { department_id: dept.value } : {}
  teamsLoading.value = true
  try {
    const data = (await api.get('/auth/teams', { params, silent: true })).data
    if (!Array.isArray(data)) throw new Error('bad teams response')
    teams.value = data
    loadFailed.value = false
  } catch {
    loadFailed.value = true
    return
  } finally {
    teamsLoading.value = false
  }
  if (teamId.value && !teams.value.some((x) => x.id === teamId.value)) teamId.value = null
  if (teamId.value) loadPeople()
}
async function loadPeople() {
  person.value = null
  try {
    const data = teamId.value ? (await api.get(`/auth/teams/${teamId.value}/people`, { silent: true })).data : []
    if (!Array.isArray(data)) throw new Error('bad people response')
    people.value = data
  } catch {
    people.value = []
    loadFailed.value = true
  }
}
function retry() {
  loadFailed.value = false
  loadTeams()
}
watch(teamId, (v) => { if (v) save('login_team', String(v)); loadPeople() })
watch(mode, (v) => { if (v === 'team' && !teams.value.length) loadTeams() })
async function pick(p) {
  if (p.locked) return ElMessage.warning(t('login.locked', { n: 10 }))
  person.value = p
  pin.value = ''
  await nextTick()
  pinInput.value?.focus()
}
async function submitPin() {
  if (!person.value || !pin.value) return
  loading.value = true
  try {
    await auth.pinLogin(person.value.user_id, pin.value)
    done()
  } catch (e) {
    pin.value = ''
    fail(e)
    if (e?.response?.status === 423) loadPeople()
  } finally {
    loading.value = false
  }
}
const teamName = (tm) => localName(tm)
// 「新账号的初始密码是 …」：管理员在「系统设置 → 新员工默认密码」里能关掉（关了接口返回 null，不显示）
const defaultPw = ref(null)
api.get('/auth/login-hint', { silent: true }).then((r) => { defaultPw.value = r.data.default_password }).catch(() => {})
const teamLabel = computed(() => teams.value.find((x) => x.id === teamId.value))
</script>

<template>
  <div class="login-wrap">
    <el-card class="login-card">
      <div class="login-head">
        <h2>{{ appTitle(locale) }}</h2>
        <LangSwitch />
      </div>
      <div v-if="auth.multiDept" class="dept-line">
        <span>{{ deptObj ? localName(deptObj) : t('dept.choose') }}</span>
        <router-link :to="{ name: 'portal' }">{{ t('dept.switch') }}</router-link>
      </div>
      <el-segmented v-model="mode" :options="[{ value: 'personal', label: t('login.personal') }, { value: 'team', label: t('login.team') }]"
                    block size="large" class="modes" />

      <el-form v-if="mode === 'personal'" label-position="top" @submit.prevent="submit">
        <el-form-item :label="t('login.username')">
          <el-input v-model="form.username" autocomplete="username" size="large" />
        </el-form-item>
        <el-form-item :label="t('login.password')">
          <el-input v-model="form.password" type="password" show-password autocomplete="current-password" size="large" />
        </el-form-item>
        <el-button type="primary" native-type="submit" size="large" :loading="loading" style="width: 100%">
          {{ t('login.submit') }}
        </el-button>
      </el-form>

      <div v-else class="team-login">
        <div v-if="loadFailed" class="load-failed">
          <span>{{ t('login.loadFailed') }}</span>
          <el-button size="small" :loading="teamsLoading" @click="retry">{{ t('login.retry') }}</el-button>
        </div>
        <div v-else-if="!teams.length && !teamsLoading" class="muted">{{ t('login.noTeams') }}</div>
        <div v-rove class="teams">
          <button v-for="tm in teams" :key="tm.id" type="button" :class="['tbtn', { on: tm.id === teamId }]" @click="teamId = tm.id">
            {{ teamName(tm) }}
          </button>
        </div>
        <template v-if="teamId">
          <div class="muted small">{{ t('login.pickYou', { team: teamLabel ? teamName(teamLabel) : '' }) }}</div>
          <div v-rove class="people">
            <button v-for="p in people" :key="p.user_id" type="button" :class="['pbtn', { on: person?.user_id === p.user_id, locked: p.locked }]"
                    :aria-label="unsentCounts.has(p.user_id) ? p.name + ', ' + unsentLabel(p.user_id) : undefined" @click="pick(p)">
              <WorkerAvatar :worker="{ name: p.name, avatar_url: p.avatar_url }" :size="48" />
              <span class="pname">{{ p.name }}</span>
              <el-icon v-if="p.locked" class="lock"><Lock /></el-icon>
              <span v-if="unsentCounts.has(p.user_id)" class="unsent-badge" role="img" :title="unsentLabel(p.user_id)" :aria-label="unsentLabel(p.user_id)">
                {{ unsentCounts.get(p.user_id) }}
              </span>
            </button>
          </div>
        </template>
        <el-form v-if="person" class="pinform" @submit.prevent="submitPin">
          <div class="who"><b>{{ person.name }}</b> · {{ t('login.yourPassword') }}</div>
          <el-input ref="pinInput" v-model="pin" type="password" inputmode="text" autocomplete="off" size="large" show-password />
          <el-button type="primary" native-type="submit" size="large" :loading="loading" :disabled="!pin" style="width: 100%">{{ t('login.submit') }}</el-button>
        </el-form>
      </div>
      <!-- 放在最下面：加载出来时不把输入框、按钮往下推 -->
      <div v-if="defaultPw" class="login-default-pw">{{ t('login.defaultPw', { p: defaultPw }) }}</div>
    </el-card>
  </div>
</template>

<style scoped>
.login-wrap { min-height: 100%; display: flex; align-items: center; justify-content: center; padding: 16px; box-sizing: border-box; }
.login-card { width: 100%; max-width: 420px; }
.login-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.login-head h2 { margin: 0; font-size: 20px; }
.modes { margin-bottom: 14px; }
.dept-line { display: flex; justify-content: space-between; align-items: center; background: var(--row-hint); border-radius: 6px;
  padding: 6px 10px; margin-bottom: 12px; font-weight: 600; color: var(--el-text-color-primary); }
.dept-line a { font-weight: normal; font-size: 13px; color: var(--el-color-primary); text-decoration: none; }
.muted { color: var(--el-text-color-secondary); }
.login-default-pw { margin-top: 14px; padding-top: 10px; border-top: 1px solid var(--el-border-color-lighter); color: var(--el-text-color-regular); font-size: 13px; line-height: 1.5; }
.small { font-size: 12px; margin: 10px 0 6px; }
.load-failed { color: var(--bad-text); line-height: 1.6; display: flex; flex-direction: column; align-items: flex-start; gap: 8px; margin-bottom: 8px; overflow-wrap: anywhere; }
.teams { display: flex; flex-wrap: wrap; gap: 8px; }
.tbtn { border: 1px solid var(--el-border-color); background: var(--el-bg-color); border-radius: 18px; padding: 7px 14px; font-size: 15px; cursor: pointer; font-family: inherit; }
.tbtn.on { background: var(--primary-solid); border-color: var(--el-color-primary); color: #fff; }
.people { display: grid; grid-template-columns: repeat(auto-fill, minmax(84px, 1fr)); gap: 8px; max-height: 46vh; overflow: auto; }
.pbtn { position: relative; display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 8px 4px; border: 2px solid transparent;
  border-radius: 10px; background: var(--el-fill-color-light); cursor: pointer; font-family: inherit; }
.pbtn.on { border-color: var(--el-color-primary); background: var(--el-color-primary-light-9); }
.pbtn.locked { opacity: .5; }
.pname { font-size: 13px; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lock { position: absolute; top: 6px; right: 6px; color: var(--el-color-danger); }
.unsent-badge { position: absolute; top: 3px; left: 3px; min-width: 16px; padding: 0 3px; box-sizing: border-box;
  border-radius: 8px; background: #9a4a00; /* theme-ok：两种模式都用深橙底白字 */ color: #fff; font-size: 11px; line-height: 16px; }
.pinform { display: flex; flex-direction: column; gap: 10px; margin-top: 14px; }
.who { font-size: 14px; }
</style>
