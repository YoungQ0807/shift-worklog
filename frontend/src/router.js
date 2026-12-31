import { START_LOCATION, createRouter, createWebHistory } from 'vue-router'
import api from './api'
import { ensureMenus } from './branding'
import { getDept } from './dept'
import { ROSTER_PERMS, peopleTabs } from './people'
import { useAuth } from './stores/auth'
import { trackUnit } from './unitBack'

// 「排班」以前是一个页面带 ?tab=，现在每个标签一个地址；旧链接按标签转过去，其余参数照带
const SCHEDULE_TABS = { teams: 'schedule-teams', config: 'schedule-config', holidays: 'schedule-holidays' }
function oldSchedule({ query: { tab, ...query } }) {
  return { name: Object.hasOwn(SCHEDULE_TABS, tab ?? '') ? SCHEDULE_TABS[tab] : 'schedule', query }
}

// meta.night：还没选过日间 / 黑夜的人，这一页是黑夜（theme.js；index.html 的首绘脚本里也有一份地址）
const routes = [
  { path: '/login', name: 'login', component: () => import('./views/Login.vue'), meta: { public: true } },
  { path: '/portal', name: 'portal', component: () => import('./views/Portal.vue'), meta: { public: true, night: true } }, // 选矿厂的全厂导航：车间 → 单位
  { path: '/plant/:plant([a-z0-9]+)', name: 'plant', component: () => import('./views/Portal.vue'), meta: { public: true, night: true } },
  { path: '/mica', name: 'mica', component: () => import('./views/Overview.vue'), meta: { night: true } }, // MICA 首页：按权限转到总览或选矿厂
  { path: '/wincc', name: 'wincc', component: () => import('./views/Mes.vue'), meta: { perms: ['wincc.view', 'wincc.edit'], night: true } }, // MPP MES（原 WinCC 监控）
  { path: '/overview', name: 'overview', component: () => import('./views/Overview.vue'), meta: { perm: 'overview.view', night: true } }, // 运营总览（全公司）
  { path: '/change-password', name: 'change-password', component: () => import('./views/ChangePassword.vue') },
  { path: '/exams/take/:id', name: 'exam-take', component: () => import('./views/ExamTake.vue') }, // 答题：全屏，不带菜单
  {
    path: '/',
    component: () => import('./views/Layout.vue'),
    meta: { unit: true }, // 班组页面
    children: [
      { path: '', name: 'home', component: () => import('./views/Home.vue') },
      { path: 'board', redirect: '/' }, // 交接班已合并到首页
      { path: 'tasks', name: 'tasks', component: () => import('./views/Tasks.vue') },
      { path: 'projects', name: 'projects', component: () => import('./views/Projects.vue') },
      { path: 'equipment', name: 'equipment', component: () => import('./views/Equipment.vue') },
      { path: 'spares', name: 'spares', component: () => import('./views/SpareParts.vue'), meta: { perm: 'spare.view' } },
      { path: 'topology', name: 'topology', component: () => import('./views/Topology.vue'), meta: { perms: ['topology.view', 'topology.edit'] } },
      { path: 'camera-topology', name: 'camera-topology', component: () => import('./views/CameraTopology.vue'), meta: { perms: ['camera.view', 'camera.edit'] } },
      { path: 'mes', name: 'unit-mes', component: () => import('./views/Wincc.vue'), meta: { perms: ['wincc.view', 'wincc.edit'] } }, // 班组菜单里的 MPP MES，和 /wincc 同一个页面（用户 2026-12-30 加回）
      { path: 'exams', name: 'exams', component: () => import('./views/Exams.vue') },
      { // 人员与排班：meta.tab = 所在的标签；meta.back = 没权限时退回哪里（默认首页）
        path: 'people', name: 'people', component: () => import('./views/People.vue'),
        children: [
          { path: 'attendance', name: 'attendance', component: () => import('./views/Attendance.vue'), meta: { tab: 'attendance' } },
          { path: 'schedule', name: 'schedule', component: () => import('./views/Schedule.vue'), meta: { tab: 'schedule' } },
          { path: 'schedule/teams', name: 'schedule-teams', component: () => import('./views/ScheduleTeams.vue'), meta: { tab: 'schedule', deptPerm: 'team.manage', back: 'schedule' } },
          { path: 'schedule/times', name: 'schedule-config', component: () => import('./views/ScheduleConfig.vue'), meta: { tab: 'schedule', admin: true, back: 'schedule' } },
          { path: 'schedule/holidays', name: 'schedule-holidays', component: () => import('./views/ScheduleHolidays.vue'), meta: { tab: 'schedule', admin: true, back: 'schedule' } },
          { path: 'workers', name: 'workers', component: () => import('./views/Workers.vue'), meta: { tab: 'workers', perms: ROSTER_PERMS } },
        ],
      },
      // 合并前的地址（收藏、发给别人的链接）：转到对应的标签，参数照带
      { path: 'attendance', redirect: (to) => ({ name: 'attendance', query: to.query }) },
      { path: 'schedule', redirect: oldSchedule },
      { path: 'workers', redirect: (to) => ({ name: 'workers', query: to.query }) },
      { path: 'users', redirect: { name: 'users' } },
      { path: 'roles', redirect: { name: 'roles' } },
      { path: 'inspections', redirect: { name: 'projects', query: { tab: 'inspections' } } }, // 定期巡查已并入「项目」页
      { path: 'assistant', name: 'assistant', component: () => import('./views/Assistant.vue'), meta: { perms: ['ai.ask'] } },
      { path: 'analysis', name: 'analysis', component: () => import('./views/Analysis.vue'), meta: { perms: ['analysis'] } },
      { path: 'menus', name: 'menus', component: () => import('./views/Menus.vue'), meta: { perm: 'menu.manage' } },
      { path: 'unit-roles', name: 'unit-roles', component: () => import('./views/Roles.vue'), meta: { deptPerm: 'role.manage' } },
    ],
  },
  { path: '/plant/:plant([a-z0-9]+)/manage', name: 'plant-manage', component: () => import('./views/AreaManage.vue') },
  { path: '/workshop/:id(\\d+)/manage', name: 'shop-manage', component: () => import('./views/AreaManage.vue') },
  { path: '/company-ask', name: 'company-ask', component: () => import('./views/CompanyAsk.vue'), meta: { admin: true } },
  { // 系统管理（公司级）：地址和以前一样，只是换了外框
    path: '/',
    component: () => import('./views/AdminLayout.vue'),
    meta: { system: true },
    children: [
      { path: 'org', name: 'org', component: () => import('./views/Org.vue'), meta: { admin: true } },
      { path: 'org-roster', name: 'org-roster', component: () => import('./views/OrgRoster.vue'), meta: { admin: true } },
      { // 账号与权限
        path: 'accounts', name: 'accounts', component: () => import('./views/Accounts.vue'), meta: { admin: true },
        children: [
          { path: 'users', name: 'users', component: () => import('./views/Users.vue'), meta: { tab: 'users' } },
          { path: 'roles', name: 'roles', component: () => import('./views/Roles.vue'), meta: { tab: 'roles' } },
        ],
      },
      { path: 'glossary', name: 'glossary', component: () => import('./views/Glossary.vue'), meta: { admin: true } },
      { path: 'settings', name: 'settings', component: () => import('./views/Settings.vue'), meta: { admin: true } },
      { path: 'feedback', name: 'feedback', component: () => import('./views/Feedback.vue'), meta: { admin: true } },
      { path: 'audit', name: 'audit', component: () => import('./views/Audit.vue'), meta: { admin: true } },
    ],
  },
  { path: '/:p(.*)*', redirect: '/' },
]

const router = createRouter({ history: createWebHistory(), routes })

/** 打开登录页前：本机没记过车间（或记的车间没了）就直接用第一个车间（原来的那个），不让人先去导航页选。
    登录后大家本来就进自己的车间；别的车间的班组账号在登录页点「切换车间」，选一次就记住。 */
async function ensureDept(auth) {
  try {
    if (!auth.departments.length) auth.departments = (await api.get('/departments', { silent: true })).data.departments
  } catch {
    return
  }
  const active = auth.departments.filter((d) => d.is_active)
  if (auth.multiDept && !active.some((d) => d.id === getDept())) auth.setDept(active[0].id)
}

/** 能看全厂的人刚登录、或新开一页打开首页时先到 MICA 首页；进过某个单位以后，这个标签页刷新不再跳走。 */
const ENTERED = 'mica.entered'
function toMica(auth, to, from) {
  if (to.name !== 'home' || !(auth.isWide || auth.isDirect)) return false
  // 第一次登录先改密码的，改完（带 next）也算刚登录
  if (from.name === 'login' || (from.name === 'change-password' && from.query.next)) return true
  try { return from === START_LOCATION && !sessionStorage.getItem(ENTERED) } catch { return false }
}
router.afterEach((to) => {
  if (to.name !== 'home') return
  try { sessionStorage.setItem(ENTERED, '1') } catch { /* 存不了就每次新打开都到 MICA 首页 */ }
})

router.beforeEach(async (to, from) => {
  // 已经登录的人回到登录页（例如 App 里按返回退到了这里）：直接去首页
  if (to.name === 'login' && localStorage.getItem('token') && (await useAuth().restore())) return { name: 'home' }
  if (to.name === 'login') await ensureDept(useAuth())
  if (to.meta.public) return true
  const auth = useAuth()
  if (!(await auth.restore())) {
    return { name: 'login', query: { next: to.fullPath } }
  }
  // 用默认密码 / 别人重设的密码登录：先改密码
  if (auth.user?.must_change_password && to.name !== 'change-password') return { name: 'change-password', query: { next: to.fullPath } }
  if (to.name === 'change-password' && !auth.user?.must_change_password) return { name: 'home' }
  // 公司 / 厂部 / 车间直属人员没有自己的班组页面
  if (toMica(auth, to, from) || (to.name === 'home' && auth.isDirect && !auth.canPickDept)) return { name: 'mica' }
  if (to.name === 'mica') return auth.can('overview.view') ? { name: 'overview' } : { name: 'plant', params: { plant: 'concentrator' } }
  const back = { name: to.meta.back || 'home' }
  if (to.meta.admin && !auth.isAdmin) return back
  if (to.meta.perm && !auth.can(to.meta.perm)) return back
  if (to.meta.perms && !to.meta.perms.some((p) => auth.can(p))) return back
  if (to.meta.deptPerm && !auth.deptOk(to.meta.deptPerm)) return back
  // 一组标签的总入口：打开第一个能看到的标签
  if (to.name === 'accounts') return { name: 'users' }
  if (to.name === 'people') {
    await ensureMenus(auth.dept) // 刚打开网页时还不知道本车间隐藏了哪个标签
    return { name: peopleTabs(auth)[0]?.name || 'attendance' }
  }
  return true
})

trackUnit(router)

export default router
