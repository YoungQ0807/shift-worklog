<script setup>
import { appTitle, loadMenus, menuHidden, menuName } from '../branding'
// 布局：电脑 = 顶部导航（管理类页面收进「管理」下拉）；手机 = 精简顶栏 + 底部标签栏 + 抽屉菜单
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import {
  ElButton, ElDialog, ElDrawer, ElDropdown, ElDropdownItem,
  ElDropdownMenu, ElForm, ElFormItem, ElIcon, ElInput,
  ElMessage, ElRadioButton, ElRadioGroup,
} from 'element-plus'
import { ArrowDown, Box, Calendar, ChatDotRound, ChatLineSquare, Connection, Document, Folder, House, Menu, Monitor, Moon, Reading, Setting, Sunny, User, VideoCamera } from '@element-plus/icons-vue'
import dayjs from 'dayjs'
import api from '../api'
import { LANGS, localName } from '../i18n'
import { inApp, openAppSetup } from '../nativeApp'
import AppUpdate from '../components/AppUpdate.vue'
import FeedbackDialog from '../components/FeedbackDialog.vue'
import UndoBar from '../components/UndoBar.vue'
import { canSeeRoster, peopleTabs } from '../people'
import { useAuth } from '../stores/auth'
import { enterDept } from '../plants'
import { useLogout } from '../logout'
import { net } from '../net'
import LangSwitch from '../components/LangSwitch.vue'
import ThemeSwitch from '../components/ThemeSwitch.vue'
import { isDark, toggleTheme } from '../theme'
import OutboxButton from '../components/OutboxButton.vue'
import KeyboardHelp from '../components/KeyboardHelp.vue'
import { desktop } from '../keyboard'

const { t, locale } = useI18n()
const auth = useAuth()
const router = useRouter()
const route = useRoute()

// 窄屏判断（随窗口大小 / 横竖屏变化）
const narrow = ref(window.innerWidth < 768)
const onResize = () => { narrow.value = window.innerWidth < 768 }
onMounted(() => window.addEventListener('resize', onResize))
onUnmounted(() => window.removeEventListener('resize', onResize))

watch(() => auth.dept, (d) => loadMenus(d), { immediate: true })
// 一个菜单项；没权限或者本车间隐藏了（菜单设置）就没有
const item = (key, icon, ok = true, name = key) => (ok && !menuHidden(key) ? [{ name, label: menuName(key), icon }] : [])
// 「拓扑图」下拉里的页面
const topology = computed(() => (menuHidden('topo_menu') ? [] : [
  ...item('topology', Connection, auth.can('topology.view') || auth.can('topology.edit')),
  ...item('camera_topology', VideoCamera, auth.can('camera.view') || auth.can('camera.edit'), 'camera-topology'),
]))
const examAdmin = computed(() => ['exam.manage', 'exam.assign', 'exam.grade'].some((p) => auth.can(p)))
const examTotal = ref(0)
onMounted(async () => { if (!auth.isAdmin) try { examTotal.value = (await api.get('/exams/mine/summary', { silent: true })).data.total } catch { /* 离线时不显示 */ } })
const main = computed(() => [
  ...item('home', House),
  ...item('tasks', Document),
  // 出勤、排班不常用，放在后面（用户 2026-12-15）；手机底部标签栏取前 4 个
  ...item('projects', Folder),
  ...item('equipment', Setting),
  ...item('spares', Box, auth.can('spare.view')),
  ...item('assistant', ChatDotRound, auth.can('ai.ask')),
  ...(topology.value.length ? [{ name: 'topo_menu', label: menuName('topo_menu'), children: topology.value }] : []), // 下拉（用户 2026-12-22：放在出勤前面）
  ...item('wincc', Monitor, auth.can('wincc.view') || auth.can('wincc.edit'), 'unit-mes'), // MPP MES（用户 2026-12-30 加回班组，手机在「更多」里）
  ...item('people', Calendar, peopleTabs(auth).length > 0), // 出勤 / 排班 / 员工名册
  ...(examTotal.value && !examAdmin.value ? [{ name: 'exams', label: t('exam.title'), icon: Reading }] : []), // 被安排过考试的人；管理的人在「管理」下拉里
  ...(menuHidden('people') && !auth.isAdmin && !auth.canRoster && canSeeRoster(auth) ? [{ name: 'workers', label: t('nav2.workers'), icon: User }] : []), // 班长：给成员重设个人密码、看成绩
])
// 员工名册平时在「人员与排班」里；本车间把那个菜单隐藏了，能管名册的人从「管理」进
const roster = computed(() => (menuHidden('people') && canSeeRoster(auth) && (auth.isAdmin || auth.canRoster) ? [{ name: 'workers', label: t('nav2.workers') }] : []))
const admin = computed(() => auth.isAdmin ? [
  ...roster.value, { name: 'unit-roles', label: t('plant.unitRoles') }, { name: 'exams', label: t('exam.title') }, { name: 'analysis', label: t('ai.title') }, { name: 'menus', label: t('mm.title') },
] : [ // 车间管理员：本车间的名册、AI 分析
  ...roster.value,
  ...(examAdmin.value ? [{ name: 'exams', label: t('exam.title') }] : []),
  ...(auth.can('analysis') ? [{ name: 'analysis', label: t('ai.title') }] : []),
  ...(auth.deptOk('role.manage') ? [{ name: 'unit-roles', label: t('plant.unitRoles') }] : []),
  ...(auth.deptOk('menu.manage') ? [{ name: 'menus', label: t('mm.title') }] : []),
])
// 公司级的几页在「系统管理」里（用户 2026-12-30），这里只放入口：点了到那边，那边有「← 返回班组」。只给系统管理员
const company = computed(() => (auth.isAdmin ? [
  { name: 'settings', label: t('sys.title') }, { name: 'users', label: t('people.accounts') }, { name: 'glossary', label: t('nav2.glossary') },
  { name: 'audit', label: t('nav.audit') }, { name: 'feedback', label: t('fb.title') },
] : []))
const flat = computed(() => main.value.flatMap((m) => m.children || [m])) // 手机没有悬停：下拉里的直接列出来
const tabs = computed(() => flat.value.filter((m) => m.name !== 'unit-mes').slice(0, 4)) // 手机底部标签栏；MPP MES 只在「更多」里
// 正开着这个菜单（或者它里面的标签）
const isOn = (name) => route.matched.some((r) => r.name === name)
const adminActive = computed(() => admin.value.some((m) => isOn(m.name)))

const drawerLinks = computed(() => [...flat.value, ...admin.value])

const drawer = ref(false)
watch(() => route.fullPath, () => { drawer.value = false })
function go(name) { router.push({ name }) }

const logout = useLogout()
const teamLogin = computed(() => auth.user?.role_info?.login_mode === 'pin') // 共用手机：菜单里叫「切换用户」
// 安卓 App：有新版本时弹窗「更新 / 以后再说」，菜单「检查更新」（components/AppUpdate.vue）
const appUpdate = ref(null)
const checkUpdate = () => { drawer.value = false; appUpdate.value?.check(true) }
const roleName = computed(() => auth.roleName(locale.value))

// 车间：多个车间时顶栏显示当前车间；能切换的人（系统管理员、全厂范围的角色）可以切换
// 下拉只列同一个车间里的单位；别的车间从「全厂导航」进
const activeDepts = computed(() => auth.departments.filter((d) => (d.is_active || d.id === auth.dept)
  && d.workshop_id === auth.currentDept?.workshop_id))
async function switchDept(id) {
  if (id === 'portal') return router.push({ name: 'portal' })
  if (id !== auth.dept) await enterDept(auth, router, id)
}

// 意见反馈：每个页面顶栏都有（用户 2026-12-24）
const feedback = ref(null)
const openFeedback = () => { drawer.value = false; feedback.value?.open() }

const menuTrigger = desktop ? 'hover' : 'click' // 顶部下拉菜单：鼠标移上去就展开；触屏平板没有悬停，照旧点
const kbOpen = ref(false)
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
      <router-link v-if="auth.hasHome" :to="{ name: 'mica' }" class="brand">{{ appTitle(locale) }}</router-link>
      <div v-else class="brand">{{ appTitle(locale) }}</div>
      <el-dropdown v-if="auth.multiDept" trigger="click" :disabled="!auth.canPickDept" @command="switchDept">
        <span :class="['dept', { fixed: !auth.canPickDept }]">
          {{ localName(auth.currentDept) }}<el-icon v-if="auth.canPickDept"><ArrowDown /></el-icon>
        </span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item v-for="d in activeDepts.filter((x) => auth.allowedDept(x.id))" :key="d.id" :command="d.id" :class="{ on: d.id === auth.dept }">{{ localName(d) }}</el-dropdown-item>
            <el-dropdown-item divided command="portal">{{ t('dept.portal') }}</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <nav v-if="!narrow" class="nav">
        <template v-for="m in main" :key="m.name">
          <el-dropdown v-if="m.children" :trigger="menuTrigger" @command="go">
            <span :class="['nav-link', 'dd', { active: m.children.some((c) => c.name === route.name) }]">{{ m.label }} <el-icon><ArrowDown /></el-icon></span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item v-for="c in m.children" :key="c.name" :command="c.name" :class="{ on: c.name === route.name }">{{ c.label }}</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <router-link v-else :to="{ name: m.name }" :class="['nav-link', { active: isOn(m.name) }]">{{ m.label }}</router-link>
        </template>
        <el-dropdown v-if="admin.length" :trigger="menuTrigger" @command="go">
          <span :class="['nav-link', 'dd', { active: adminActive }]">{{ menuName('admin') }} <el-icon><ArrowDown /></el-icon></span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item v-for="m in admin" :key="m.name" :command="m.name">{{ m.label }}</el-dropdown-item>
              <template v-if="company.length">
                <el-dropdown-item divided disabled class="co-title">{{ t('plant.adminAll') }}</el-dropdown-item>
                <el-dropdown-item v-for="m in company" :key="m.name" :command="m.name">{{ m.label }}</el-dropdown-item>
              </template>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </nav>
      <div class="right">
        <OutboxButton />
        <button class="menu-btn" :title="t('fb.title')" :aria-label="t('fb.title')" @click="openFeedback"><el-icon :size="22"><ChatLineSquare /></el-icon></button>
        <button v-if="desktop && !narrow" class="menu-btn" :title="t('kb.title')" :aria-label="t('kb.title')" @click="kbOpen = true">
          <el-icon :size="22"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
            <rect x="2" y="5" width="20" height="14" rx="2" /><path d="M6 9h.01M10 9h.01M14 9h.01M18 9h.01M6 12h.01M10 12h.01M14 12h.01M18 12h.01M8 15.5h8" />
          </svg></el-icon>
        </button>
        <template v-if="!narrow">
          <ThemeSwitch />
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
      <router-link v-for="m in tabs" :key="m.name" :to="{ name: m.name }" :class="['tab', { on: isOn(m.name) }]">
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
        <div v-rove="'.dlink'" class="links">
          <router-link v-for="m in drawerLinks" :key="m.name" :to="{ name: m.name }" :class="['dlink', { on: isOn(m.name) }]">{{ m.label }}</router-link>
        </div>
        <div v-if="company.length">
          <div class="muted co-head">{{ t('plant.adminAll') }}</div>
          <div v-rove="'.dlink'" class="links">
            <router-link v-for="m in company" :key="m.name" :to="{ name: m.name }" class="dlink">{{ m.label }}</router-link>
          </div>
        </div>
        <div v-rove="'.dlink'" class="links">
          <button type="button" class="dlink theme" @click="toggleTheme"><el-icon><Sunny v-if="isDark" /><Moon v-else /></el-icon>{{ t(isDark ? 'theme.toDay' : 'theme.toDark') }}</button>
          <a v-if="!auth.isAdmin" class="dlink" @click="openFeedback">{{ t('fb.title') }}</a>
          <a class="dlink" @click="pwDialog = true; drawer = false">{{ t('nav.password') }}</a>
          <a v-if="inApp" class="dlink" @click="openAppSetup">{{ t('mapp.server') }}</a>
          <a v-if="inApp" class="dlink" @click="checkUpdate">{{ t('mapp.checkUpdate') }}</a>
          <a v-if="teamLogin" class="dlink" @click="logout">{{ t('users.switchUser') }}</a>
          <a class="dlink danger" @click="logout">{{ t('nav.logout') }}</a>
        </div>
      </div>
    </el-drawer>

    <el-dialog v-model="pwDialog" data-enter="save" :title="t('nav.password')" width="min(400px, 92vw)" append-to-body>
      <el-form label-position="top">
        <el-form-item :label="t('users.oldPassword')"><el-input v-model="pw.old_password" type="password" show-password /></el-form-item>
        <el-form-item :label="t('users.newPassword')"><el-input v-model="pw.new_password" type="password" show-password /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :disabled="pw.new_password.length < (teamLogin ? 4 : 6)" @click="changePassword">{{ t('common.save') }}</el-button>
      </template>
    </el-dialog>
    <KeyboardHelp v-if="desktop" v-model="kbOpen" />
    <FeedbackDialog ref="feedback" />
    <AppUpdate v-if="inApp" ref="appUpdate" />
    <UndoBar />
  </div>
</template>

<style scoped>
.topbar {
  display: flex; align-items: center; gap: 16px; background: var(--bar-bg); color: var(--bar-text);
  padding: 8px 16px; padding-top: calc(8px + env(safe-area-inset-top));
  position: sticky; top: 0; z-index: 20;
}
.dept { color: var(--bar-text); background: var(--bar-on); border-radius: 4px; padding: 4px 8px; font-size: 13px; cursor: pointer;
  display: inline-flex; align-items: center; gap: 2px; white-space: nowrap; max-width: 40vw; overflow: hidden; text-overflow: ellipsis; }
.dept.fixed { cursor: default; }
.brand { color: var(--bar-name); text-decoration: none; font-weight: 600; font-size: 16px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; flex-shrink: 1; }
.nav { display: flex; gap: 4px; flex: 1; flex-wrap: wrap; align-items: center; }
.nav-link { color: var(--bar-link); text-decoration: none; padding: 6px 10px; border-radius: 4px; cursor: pointer; display: inline-flex; align-items: center; gap: 2px; font-size: 14px; }
.nav-link.active { background: var(--bar-on); color: var(--bar-on-text); }
/* 塞语菜单最长：小一点的电脑屏幕上收紧，还能排成一行 */
@media (max-width: 1535px) { :lang(sr) .nav { gap: 0; } :lang(sr) .nav-link { padding: 6px; } }
.right { display: flex; align-items: center; gap: 12px; margin-left: auto; }
.user { color: var(--bar-text); cursor: pointer; white-space: nowrap; }
.user small { color: var(--bar-muted); }
.menu-btn { background: none; border: 0; color: var(--bar-text); padding: 4px; display: flex; cursor: pointer; }

.offline-bar { background: var(--el-color-warning-light-9); color: var(--warn-text); font-size: 13px; padding: 6px 16px; border-bottom: 1px solid var(--el-color-warning-light-8); }

.narrow main { padding-bottom: calc(60px + env(safe-area-inset-bottom)); }
.tabbar {
  position: fixed; left: 0; right: 0; bottom: 0; z-index: 20; display: flex; background: var(--el-bg-color);
  border-top: 1px solid var(--el-border-color-light); padding-bottom: env(safe-area-inset-bottom);
}
.tab {
  flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px;
  height: 56px; color: var(--el-text-color-secondary); font-size: 11px; text-decoration: none; background: none; border: 0; cursor: pointer;
  min-width: 0;
}
.tab span { max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding: 0 2px; }
.tab.on, .tab.router-link-exact-active { color: var(--el-color-primary); }

.drawer { display: flex; flex-direction: column; gap: 16px; padding-top: env(safe-area-inset-top); }
.who { display: flex; flex-direction: column; gap: 2px; font-size: 16px; }
.muted { color: var(--el-text-color-secondary); font-size: 13px; }
.co-head { padding-bottom: 6px; }
:global(.el-dropdown-menu__item.co-title) { font-size: 12px; cursor: default; }
.links { display: flex; flex-direction: column; border-top: 1px solid var(--el-border-color-lighter); }
.dlink { padding: 14px 4px; color: var(--el-text-color-primary); text-decoration: none; border-bottom: 1px solid var(--line-soft); font-size: 15px; cursor: pointer; }
.dlink.on { color: var(--el-color-primary); font-weight: 600; }
.dlink.theme { display: flex; align-items: center; gap: 6px; background: none; border: 0; border-bottom: 1px solid var(--line-soft); font-family: inherit; text-align: left; }
.dlink.danger { color: var(--el-color-danger); }
</style>
