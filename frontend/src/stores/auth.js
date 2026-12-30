import { defineStore } from 'pinia'
import api from '../api'
import { i18n, localName, setLang } from '../i18n'
import { clearOfflineData } from '../net'
import { getDept, setDeptId } from '../dept'

// 厂部名称记在本机，下次打开顶栏不会先空着再跳出来
function cachedPlants() {
  try { return JSON.parse(localStorage.getItem('plants')) || [] } catch { return [] }
}

export const useAuth = defineStore('auth', {
  // lastSecret：刚登录时输入的密码，强制改密码页预先填好「原密码」（只在内存里）
  // allTeams：所有车间的班组；teams（getter）：当前车间的班组；dept：当前车间 id；departments：所有车间
  state: () => ({ user: null, allTeams: [], departments: [], workshops: [], plants: cachedPlants(), fixed: {}, dept: getDept(), lastSecret: null }),
  getters: {
    // 「为什么？」（排班是怎么来的）：角色权限 schedule.why「看排班原因」（成员默认不能）。和后端 routers/explain.py 一致
    canWhy: (s) => s.user?.role === 'admin' || (s.user?.perms?.['schedule.why'] || 'none') !== 'none',
    // 能不能看这个班组（的人）的「为什么？」；没有班组的人（例如管理人员）按车间：范围要是本车间或全厂
    whyOk() {
      return (teamId) => (teamId != null ? this.teamOk('schedule.why', teamId)
        : this.canWhy && ['dept', 'all'].includes(this.scope('schedule.why')))
    },
    // 车间列表没读到（断网）时也按记住的车间筛，不当成只有一个车间
    teams: (s) => (s.departments.length === 1 || !s.dept ? s.allTeams : s.allTeams.filter((t) => t.department_id === s.dept)),
    // 有多个车间才显示车间（只有一个时界面和以前一样）
    multiDept: (s) => s.departments.filter((d) => d.is_active).length > 1,
    deptById: (s) => (id) => s.departments.find((d) => d.id === id),
    // 干活的班组所属车间的默认故障类别（车间管理里设；空 = 不预选）。没有班组就用当前车间
    defaultFaultCategory: (s) => (teamId) => {
      const dept = s.allTeams.find((t) => t.id === teamId)?.department_id ?? s.dept ?? s.departments[0]?.id
      return s.departments.find((d) => d.id === dept)?.default_fault_category || null
    },
    // 这个人是不是当前车间的（选人下拉、名册用）
    isHere: (s) => (w) => !(w.department_id === null && 'plant_id' in w) && (s.departments.length === 1 || !s.dept || w.department_id === s.dept),
    deptName: (s) => (id) => localName(s.departments.find((d) => d.id === id)),
    currentDept: (s) => s.departments.find((d) => d.id === s.dept) || null,
    // 有地方可回 MICA 首页的人：能看全厂的，或者能看 MPP MES 的（它在选矿厂页面上）
    hasHome() { return this.isWide || this.isDirect || (!!this.user && (this.can('wincc.view') || this.can('wincc.edit') || this.isAreaAdmin)) },
    // 厂部管理员、车间管理员（系统管理员指定的）：管得了哪些厂部、车间
    allowedDept: (s) => (id) => !!s.user && (s.user.can_switch_dept || s.user.home_department === id || !!s.user.area_departments?.includes(id)),
    canPickDept: (s) => !!s.user && (s.user.can_switch_dept || !!s.user.area_departments?.length),
    isDirect() { return !!this.user && this.user.role !== 'admin' && !this.canSwitchDept && this.user.home_department == null },
    isAreaAdmin: (s) => !!(s.user?.manage_plants?.length || s.user?.manage_workshops?.length),
    canPlant: (s) => (code) => s.user?.role === 'admin' || !!s.user?.manage_plants?.includes(code),
    canShop: (s) => (id) => s.user?.role === 'admin' || !!s.user?.manage_workshops?.includes(id),
    // 能看全厂的人（能看运营总览或能切换车间）：首页是 MICA 首页；其他人登录后直接进自己的页面
    isWide() { return !!this.user && (this.can('overview.view') || this.canSwitchDept) },
    // 能不能导出当前车间的（范围不是「全厂」的人看别的车间时不能导）
    canExportHere() { return this.can('export') && (this.scope('export') === 'all' || (this.scope('export') === 'team' ? this.hasOwnTeamHere : this.isHere(this.user))) },
    // 能不能在当前车间建任务
    canCreateHere() { return this.can('task.create') && (this.isHere(this.user) || this.teams.some((tm) => this.teamOk('task.create', tm.id))) },
    canSwitchDept: (s) => !!s.user?.can_switch_dept,
    isAdmin: (s) => s.user?.role === 'admin',
    // 角色权限：scope('task.edit') → none / self / team / all；can('export') → 有没有（不是 none）
    scope: (s) => (perm) => (s.user?.role === 'admin' ? 'all' : s.user?.perms?.[perm] || 'none'),
    can: (s) => (perm) => s.user?.role === 'admin' || (s.user?.perms?.[perm] || 'none') !== 'none',
    // 本班组 + 当天合并显示的班组
    inGroup: (s) => (teamId) => s.user?.role === 'admin' || (s.user?.group_team_ids || []).includes(teamId),
    // 能不能对这个班组做某事（不涉及「自己」的权限）
    teamOk: (s) => (perm, teamId) => {
      if (s.user?.role === 'admin') return true
      const sc = s.user?.perms?.[perm] || 'none'
      if (sc === 'dept') return s.allTeams.find((t) => t.id === teamId)?.department_id === s.user?.department_id
        || (s.user?.group_team_ids || []).includes(teamId)
      return sc === 'all' || (sc === 'team' && (s.user?.group_team_ids || []).includes(teamId))
    },
    // 范围是「本车间」或「全厂」（相当于管理员，可以选班组）
    wide: (s) => (perm) => s.user?.role === 'admin' || ['dept', 'all'].includes(s.user?.perms?.[perm] || 'none'),
    // 自己的班组在当前车间里（车间管理员没有班组；能切换车间的人看别的车间时也不是）
    hasOwnTeamHere: (s) => !!s.user?.team_id && s.user?.role !== 'admin'
      && (s.departments.length === 1 || !s.dept || s.allTeams.find((t) => t.id === s.user.team_id)?.department_id === s.dept),
    // 默认选哪个班组：自己的；看别的车间时用那个车间的第一个
    defaultTeam() { return this.hasOwnTeamHere ? this.user.team_id : this.teams[0]?.id },
    // 按车间的权限（员工名册、班组管理、AI 分析……）能不能管当前车间
    deptOk: (s) => (perm) => {
      if (s.user?.role === 'admin') return true
      const sc = s.user?.perms?.[perm] || 'none'
      return sc === 'all' || (sc === 'dept' && s.user?.department_id === s.dept)
    },
    // 员工名册页：能改资料 / 分配角色 / 管账号 / 排个人班，有一项就能看本车间全部的人
    canRoster() { return ['worker.manage', 'worker.assign_role', 'worker.account', 'worker.schedule'].some((p) => this.can(p)) },
    roleName: (s) => (lang) => (s.user?.role === 'admin' ? null : s.user?.role_info?.[`name_${lang}`]),
    myTeam: (s) => s.teams.find((t) => t.id === s.user?.team_id) || null,
    teamById: (s) => (id) => s.allTeams.find((t) => t.id === id),
    // 班组名；别的车间的班组前面加上车间名（跨车间移交时看得出来）
    teamLabel: (s) => (id) => {
      const tm = s.allTeams.find((t) => t.id === id)
      if (!tm) return ''
      const d = s.departments.length > 1 && tm.department_id !== s.dept ? s.departments.find((x) => x.id === tm.department_id) : null
      return d ? `${localName(d)} · ${localName(tm)}` : localName(tm)
    },
  },
  actions: {
    async login(username, password) {
      const form = new URLSearchParams({ username, password })
      const { data } = await api.post('/auth/login', form)
      localStorage.setItem('token', data.access_token)
      this.user = data.user
      this.lastSecret = data.user.must_change_password ? password : null
      await this.applyLoginLang()
      await this.loadTeams()
    },
    // 班组公共账号：点自己的头像 + 个人密码
    async pinLogin(userId, pin) {
      const { data } = await api.post('/auth/pin', { user_id: userId, pin })
      localStorage.setItem('token', data.access_token)
      this.user = data.user
      this.lastSecret = data.user.must_change_password ? pin : null
      await this.applyLoginLang()
      await this.loadTeams()
    },
    // 登录后的界面语言：平时用账号里存的；第一次登录（默认密码 / 被重设的密码，必须改密码）时账号里还是默认的中文，
    // 保持登录页正在用的语言并存进账号（以前塞语同事一登录、改密码页面就变成中文）
    async applyLoginLang() {
      const current = i18n.global.locale.value
      if (this.user.must_change_password && this.user.lang !== current) {
        try {
          this.user = (await api.patch('/auth/me', { lang: current }, { silent: true })).data
        } catch { /* 存不上也照样用登录页的语言 */ }
        setLang(current)
      } else {
        setLang(this.user.lang)
      }
    },
    async refreshMe() {
      this.user = (await api.get('/auth/me')).data
    },
    async restore() {
      if (this.user || !localStorage.getItem('token')) return !!this.user
      try {
        const { data } = await api.get('/auth/me')
        this.user = data
        setLang(data.lang)
        await this.loadTeams()
        return true
      } catch {
        return false
      }
    },
    async loadTeams() {
      const [teams, deps] = await Promise.all([api.get('/teams'), api.get('/departments', { silent: true }).catch(() => null)])
      this.allTeams = teams.data
      if (deps) {
        this.departments = deps.data.departments
        this.workshops = deps.data.workshops
        this.fixed = deps.data.fixed || {}
        this.setPlants(deps.data.plants)
      }
      this.fixDept()
    },
    setPlants(plants) {
      this.plants = plants
      try { localStorage.setItem('plants', JSON.stringify(plants)) } catch { /* 存不了就下次再读 */ }
    },
    /** 顶栏和车间栏要的厂部、车间（不登录也能读） */
    async loadNav() {
      try {
        const { data } = await api.get('/departments', { silent: true })
        this.departments = data.departments
        this.workshops = data.workshops
        this.fixed = data.fixed || {}
        this.setPlants(data.plants)
      } catch { /* 断网时用记住的厂部 */ }
    },
    /** 当前车间：不能切换的人永远是自己的车间；能切换的人用上次选的（没有或已停用就用自己的 / 第一个在用的） */
    fixDept() {
      if (!this.departments.length) { // 车间列表没读到：保留记住的，不清掉
        if (this.user && !this.user.can_switch_dept && this.user.department_id) this.setDept(this.user.department_id)
        return
      }
      const ok = (id) => this.departments.some((d) => d.id === id)
      let d = this.dept
      const active = (id) => this.departments.some((x) => x.id === id && x.is_active)
      if (this.user && !this.user.can_switch_dept) {
        // 厂部 / 车间管理员：记住的班组在自己能进的范围里就留着，否则回自己的
        if (!this.allowedDept(d)) d = this.user.home_department ?? this.user.area_departments?.[0] ?? null
      }
      else if (this.user && !active(d)) d = active(this.user.department_id) ? this.user.department_id : null
      if (!ok(d)) d = this.departments.find((x) => x.is_active)?.id ?? this.departments[0]?.id ?? null
      if (d !== this.dept) this.setDept(d)
    },
    setDept(id) {
      this.dept = id
      setDeptId(id)
      // 厂部 / 车间管理员在不同班组权限不同：换班组后重新读自己的权限
      if (this.user?.area_departments?.length) this.refreshMe().catch(() => {})
    },
    async changeLang(code) {
      setLang(code)
      if (this.user) this.user = (await api.patch('/auth/me', { lang: code })).data
    },
    logout() {
      // 离线草稿按用户保存在本机，退出登录不会删除，下次同一账号登录后继续同步
      localStorage.removeItem('token')
      for (const key of Object.keys(localStorage)) {
        if (key === 'workers_cache' || key.startsWith('workers_cache:')) localStorage.removeItem(key)
      }
      this.lastSecret = null
      clearOfflineData()
      this.user = null
    },
  },
})
