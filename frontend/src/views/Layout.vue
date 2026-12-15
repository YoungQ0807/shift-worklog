<script setup>
import { appTitle } from '../branding'
// 布局：电脑 = 顶部导航（管理类页面收进「管理」下拉）；手机 = 精简顶栏 + 底部标签栏 + 抽屉菜单
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElDialog, ElDrawer, ElDropdown, ElDropdownItem,
  ElDropdownMenu, ElForm, ElFormItem, ElIcon, ElInput,
  ElLoading, ElMessage, ElMessageBox, ElRadioButton, ElRadioGroup,
} from 'element-plus'
import { ArrowDown, Calendar, ChatDotRound, Clock, Document, Folder, House, Menu, Setting } from '@element-plus/icons-vue'
import dayjs from 'dayjs'
import api from '../api'
import { LANGS, localName } from '../i18n'
import { net } from '../net'
import { inApp, openAppSetup } from '../nativeApp'
import AppUpdate from '../components/AppUpdate.vue'
import { useAuth } from '../stores/auth'
import { useOutbox, waitForSync } from '../stores/outbox'
import LangSwitch from '../components/LangSwitch.vue'
import OutboxButton from '../components/OutboxButton.vue'

const { t, locale } = useI18n()
const auth = useAuth()
const outbox = useOutbox()
const router = useRouter()
const route = useRoute()

// 窄屏判断（随窗口大小 / 横竖屏变化）
const narrow = ref(window.innerWidth < 768)
const onResize = () => { narrow.value = window.innerWidth < 768 }
onMounted(() => window.addEventListener('resize', onResize))
onUnmounted(() => window.removeEventListener('resize', onResize))

const main = computed(() => [
  { name: 'home', label: t('nav.home'), icon: House },
  { name: 'tasks', label: t('nav2.tasks'), icon: Document },
  // 出勤、排班不常用，放在后面（用户 2026-12-15）；手机底部标签栏取前 4 个
  { name: 'projects', label: t('proj.title'), icon: Folder },
  { name: 'equipment', label: t('eq.title'), icon: Setting },
  ...(auth.can('spare.view') ? [{ name: 'spares', label: t('spare.title'), icon: Setting }] : []),
  ...(auth.can('ai.ask') ? [{ name: 'assistant', label: t('asst.title'), icon: ChatDotRound }] : []),
  { name: 'attendance', label: t('att.title'), icon: Calendar },
  { name: 'schedule', label: t('nav.schedule'), icon: Clock },
  ...(!auth.isAdmin && !auth.can('worker.manage') && auth.can('worker.pin') ? [{ name: 'workers', label: t('nav2.workers') }] : []), // 班长：给成员重设个人密码
])
const admin = computed(() => auth.isAdmin ? [
  { name: 'workers', label: t('nav2.workers') }, { name: 'glossary', label: t('nav2.glossary') },
  { name: 'analysis', label: t('ai.title') }, { name: 'roles', label: t('rp.title') }, { name: 'users', label: t('nav.users') }, { name: 'audit', label: t('nav.audit') }, { name: 'settings', label: t('sys.title') },
] : [ // 车间管理员：本车间的名册、AI 分析
  ...(auth.can('worker.manage') ? [{ name: 'workers', label: t('nav2.workers') }] : []),
  ...(auth.can('analysis') ? [{ name: 'analysis', label: t('ai.title') }] : []),
])
const tabs = computed(() => main.value.slice(0, 4)) // 手机底部标签栏
const adminActive = computed(() => admin.value.some((m) => m.name === route.name))

const drawer = ref(false)
watch(() => route.fullPath, () => { drawer.value = false })
function go(name) { router.push({ name }) }

let loggingOut = false
const logout = () => finishLogout()
async function finishLogout(idle = false) {
  if (loggingOut || !auth.user) return
  loggingOut = true
  const session = localStorage.getItem('token')
  try {
    if (outbox.count) {
      const loading = ElLoading.service({ fullscreen: true, text: t('outbox.logoutSending') })
      try {
        await waitForSync(outbox.syncAll(), 8000)
      } catch {
        // 发送失败时保留待发送记录，并继续退出流程。
      } finally {
        loading.close()
      }

      const n = outbox.count
      if (n && !idle && localStorage.getItem('token') === session) {
        try {
          const title = t(outbox.online && net.online ? 'outbox.title' : 'outbox.offline')
          await ElMessageBox.confirm(t('outbox.logoutPending', { n }), title, {
            type: 'warning',
            confirmButtonText: t('outbox.logoutAnyway'),
            cancelButtonText: t('common.cancel'),
            lockScroll: false,
          })
        } catch {
          return
        }
      }
    }
    if (localStorage.getItem('token') !== session) return
    auth.logout()
    await router.push({ name: 'login' }) // 先离开当前页面，免得它在没有登录用户时又去加载数据
    await outbox.refresh()
  } finally {
    loggingOut = false
  }
}
// 班组账号（共用手机）：30 分钟没操作自动退出，下一个人点自己的头像登录
const teamLogin = computed(() => auth.user?.role_info?.login_mode === 'pin')
let lastActive = Date.now()
const touch = () => { lastActive = Date.now() }
let idleTimer
onMounted(() => {
  ;['pointerdown', 'keydown'].forEach((ev) => window.addEventListener(ev, touch, { passive: true }))
  idleTimer = setInterval(() => { if (teamLogin.value && Date.now() - lastActive > 30 * 60 * 1000) finishLogout(true) }, 60 * 1000)
})
// 安卓 App：有新版本时弹窗「更新 / 以后再说」，菜单「检查更新」（components/AppUpdate.vue）
const appUpdate = ref(null)
const checkUpdate = () => { drawer.value = false; appUpdate.value?.check(true) }
onUnmounted(() => {
  ;['pointerdown', 'keydown'].forEach((ev) => window.removeEventListener(ev, touch))
  clearInterval(idleTimer)
})
const roleName = computed(() => auth.roleName(locale.value))

// 车间：多个车间时顶栏显示当前车间；能切换的人（系统管理员、全厂范围的角色）可以切换
const activeDepts = computed(() => auth.departments.filter((d) => d.is_active || d.id === auth.dept))
function switchDept(id) {
  if (id === 'portal') return router.push({ name: 'portal' })
  if (id === auth.dept) return
  auth.setDept(id)
  router.push({ name: 'home' })
}

const pwDialog = ref(false)
const pw = reactive({ old_password: '', new_password: '' })
async function changePassword() {
  await api.post('/auth/change-password', pw)
  ElMessage.success(t('common.saved'))
  pwDialog.value = false
  pw.old_password = pw.new_password = ''
}
</script>

<template>
  <div :class="['layout', { narrow }]">
    <header class="topbar">
      <div class="brand">{{ appTitle(locale) }}</div>
      <el-dropdown v-if="auth.multiDept" trigger="click" :disabled="!auth.canSwitchDept" @command="switchDept">
        <span :class="['dept', { fixed: !auth.canSwitchDept }]">
          {{ localName(auth.currentDept) }}<el-icon v-if="auth.canSwitchDept"><ArrowDown /></el-icon>
        </span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item v-for="d in activeDepts" :key="d.id" :command="d.id" :class="{ on: d.id === auth.dept }">{{ localName(d) }}</el-dropdown-item>
            <el-dropdown-item divided command="portal">{{ t('dept.portal') }}</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <nav v-if="!narrow" class="nav">
        <router-link v-for="m in main" :key="m.name" :to="{ name: m.name }" class="nav-link">{{ m.label }}</router-link>
        <el-dropdown v-if="admin.length" trigger="click" @command="go">
          <span :class="['nav-link', 'dd', { active: adminActive }]">{{ t('menu.admin') }} <el-icon><ArrowDown /></el-icon></span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item v-for="m in admin" :key="m.name" :command="m.name">{{ m.label }}</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </nav>
      <div class="right">
        <OutboxButton />
        <template v-if="!narrow">
          <LangSwitch />
          <el-dropdown trigger="click">
            <span class="user">
              {{ $pn(auth.user?.full_name) }}
              <small v-if="auth.myTeam">· {{ localName(auth.myTeam) }}<template v-if="roleName"> · {{ roleName }}</template></small>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item @click="pwDialog = true">{{ t('nav.password') }}</el-dropdown-item>
                <el-dropdown-item v-if="inApp" @click="openAppSetup">{{ t('mapp.server') }}</el-dropdown-item>
                <el-dropdown-item v-if="inApp" @click="checkUpdate">{{ t('mapp.checkUpdate') }}</el-dropdown-item>
                <el-dropdown-item v-if="teamLogin" divided @click="logout">{{ t('users.switchUser') }}</el-dropdown-item>
                <el-dropdown-item :divided="!teamLogin" @click="logout">{{ t('nav.logout') }}</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </template>
        <button v-else class="menu-btn" :aria-label="t('menu.more')" @click="drawer = true"><el-icon :size="22"><Menu /></el-icon></button>
      </div>
    </header>

    <div v-if="!net.online" class="offline-bar">
      {{ net.cachedAt ? t('pwa.offlineData', { time: dayjs(net.cachedAt).format('MM-DD HH:mm') }) : t('pwa.offlineNoData') }}
    </div>

    <main><router-view :key="auth.dept || 0" /></main>

    <!-- 手机：底部标签栏 -->
    <nav v-if="narrow" class="tabbar">
      <router-link v-for="m in tabs" :key="m.name" :to="{ name: m.name }" class="tab">
        <el-icon :size="20"><component :is="m.icon" /></el-icon>
        <span>{{ m.label }}</span>
      </router-link>
      <button :class="['tab', { 'router-link-exact-active': drawer }]" @click="drawer = true">
        <el-icon :size="20"><Menu /></el-icon><span>{{ t('menu.more') }}</span>
      </button>
    </nav>

    <!-- 手机：抽屉菜单 -->
    <el-drawer v-model="drawer" direction="rtl" size="78%" :with-header="false" append-to-body>
      <div class="drawer">
        <div class="who">
          <b>{{ $pn(auth.user?.full_name) }}</b>
          <span v-if="auth.myTeam" class="muted">{{ localName(auth.myTeam) }}<template v-if="roleName"> · {{ roleName }}</template></span>
        </div>
        <div class="langs">
          <el-radio-group :model-value="locale" size="small" @change="auth.changeLang">
            <el-radio-button v-for="l in LANGS" :key="l.code" :value="l.code">{{ l.label }}</el-radio-button>
          </el-radio-group>
        </div>
        <div class="links">
          <router-link v-for="m in [...main, ...admin]" :key="m.name" :to="{ name: m.name }" class="dlink">{{ m.label }}</router-link>
        </div>
        <div class="links">
          <a class="dlink" @click="pwDialog = true; drawer = false">{{ t('nav.password') }}</a>
          <a v-if="inApp" class="dlink" @click="openAppSetup">{{ t('mapp.server') }}</a>
          <a v-if="inApp" class="dlink" @click="checkUpdate">{{ t('mapp.checkUpdate') }}</a>
          <a v-if="teamLogin" class="dlink" @click="logout">{{ t('users.switchUser') }}</a>
          <a class="dlink danger" @click="logout">{{ t('nav.logout') }}</a>
        </div>
      </div>
    </el-drawer>

    <el-dialog v-model="pwDialog" :title="t('nav.password')" width="min(400px, 92vw)" append-to-body>
      <el-form label-position="top">
        <el-form-item :label="t('users.oldPassword')"><el-input v-model="pw.old_password" type="password" show-password /></el-form-item>
        <el-form-item :label="t('users.newPassword')"><el-input v-model="pw.new_password" type="password" show-password /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="pw.new_password.length < (teamLogin ? 4 : 6)" @click="changePassword">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
    <AppUpdate v-if="inApp" ref="appUpdate" />
  </div>
</template>

<style scoped>
.topbar {
  display: flex; align-items: center; gap: 16px; background: #1f2d3d; color: #fff;
  padding: 8px 16px; padding-top: calc(8px + env(safe-area-inset-top));
  position: sticky; top: 0; z-index: 20;
}
.dept { color: #fff; background: #2f4a66; border-radius: 4px; padding: 4px 8px; font-size: 13px; cursor: pointer;
  display: inline-flex; align-items: center; gap: 2px; white-space: nowrap; max-width: 40vw; overflow: hidden; text-overflow: ellipsis; }
.dept.fixed { cursor: default; }
:global(.el-dropdown-menu__item.on) { color: #409eff; font-weight: 600; }
.brand { font-weight: 600; font-size: 16px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; flex-shrink: 1; }
.nav { display: flex; gap: 4px; flex: 1; flex-wrap: wrap; align-items: center; }
.nav-link { color: #cfd8e3; text-decoration: none; padding: 6px 10px; border-radius: 4px; cursor: pointer; display: inline-flex; align-items: center; gap: 2px; font-size: 14px; }
.nav-link.router-link-exact-active, .nav-link.active { background: #2f4a66; color: #fff; }
.right { display: flex; align-items: center; gap: 12px; margin-left: auto; }
.user { color: #fff; cursor: pointer; white-space: nowrap; }
.user small { color: #9fb0c3; }
.menu-btn { background: none; border: 0; color: #fff; padding: 4px; display: flex; cursor: pointer; }

.offline-bar { background: #fdf6ec; color: #b88230; font-size: 13px; padding: 6px 16px; border-bottom: 1px solid #faecd8; }

.narrow main { padding-bottom: calc(60px + env(safe-area-inset-bottom)); }
.tabbar {
  position: fixed; left: 0; right: 0; bottom: 0; z-index: 20; display: flex; background: #fff;
  border-top: 1px solid #e4e7ed; padding-bottom: env(safe-area-inset-bottom);
}
.tab {
  flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px;
  height: 56px; color: #909399; font-size: 11px; text-decoration: none; background: none; border: 0; cursor: pointer;
  min-width: 0;
}
.tab span { max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding: 0 2px; }
.tab.router-link-exact-active { color: #409eff; }

.drawer { display: flex; flex-direction: column; gap: 16px; padding-top: env(safe-area-inset-top); }
.who { display: flex; flex-direction: column; gap: 2px; font-size: 16px; }
.muted { color: #909399; font-size: 13px; }
.links { display: flex; flex-direction: column; border-top: 1px solid #ebeef5; }
.dlink { padding: 14px 4px; color: #303133; text-decoration: none; border-bottom: 1px solid #f2f3f5; font-size: 15px; cursor: pointer; }
.dlink.router-link-exact-active { color: #409eff; font-weight: 600; }
.dlink.danger { color: #f56c6c; }
</style>
