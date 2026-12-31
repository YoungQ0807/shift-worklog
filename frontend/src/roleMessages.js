// 角色权限页的三语文案：分组、快捷档、各项权限的名称。合并进 i18n.js 的 rp。
// perms 里保留已经不用的旧权限名（equipment_docs、spare_stock、spare_import_export）：操作记录里的历史还要显示。
const perms = {
  zh: {
    planning_manage: '检修安排（设置检修时间）', equipment_manage: '新增、修改设备和部件', equipment_import: 'Excel 导入设备', equipment_export: '导出设备台账和设备统计 Excel', equipment_docs_download: '下载设备资料原件（不影响在线预览）', wincc_export: 'MPP MES：导出（历史数据、变量表、画面、离线网页）', wincc_import: 'MPP MES：导入（变量备注、画面、底图、部件文件）', topology_export: '两张拓扑图：导出（台账、图纸、离线网页、IP 清单）', topology_import: '两张拓扑图：导入文件',
    equipment_retire: '停用、删除设备', equipment_docs_upload: '上传设备资料（图纸 / 说明书）', equipment_docs_delete: '删除设备资料',
    ai_import: 'AI 智能导入设备资料', project_manage: '建项目、加子项目、改派', export: '导出任务 Excel',
    spare_receive: '入库、调拨', spare_issue: '确认发料、退回', spare_import: '备件 Excel 导入', spare_export: '备件 Excel 导出',
    role_manage: '本班组角色与权限（给出的权限不超过自己的）', menu_manage: '菜单设置（本车间顶部菜单改名、隐藏）', worker_manage: '员工名册（加人、改资料和班组、导入导出）', worker_assign_role: '给员工分配角色', worker_account: '员工登录账号（开账号、重设密码、停用）',
    worker_schedule: '个人长期排班',
  },
  sr: {
    planning_manage: 'Plan remonta (termini)', equipment_manage: 'Dodavanje i izmena opreme i delova', equipment_import: 'Excel uvoz opreme', equipment_export: 'Izvoz opreme i statistike u Excel', equipment_docs_download: 'Preuzimanje originalne dokumentacije (pregled je uvek dostupan)', wincc_export: 'MPP MES: izvoz (istorija, promenljive, šeme, HTML)', wincc_import: 'MPP MES: uvoz (opisi, šeme, podloge, delovi)', topology_export: 'Obe topologije: izvoz (evidencija, crteži, HTML, IP adrese)', topology_import: 'Obe topologije: uvoz datoteka',
    equipment_retire: 'Isključivanje i brisanje opreme', equipment_docs_upload: 'Otpremanje dokumentacije opreme', equipment_docs_delete: 'Brisanje dokumentacije opreme',
    ai_import: 'AI uvoz dokumentacije opreme', project_manage: 'Projekti (novi, podprojekti, preraspodela)', export: 'Izvoz zadataka u Excel',
    spare_receive: 'Prijem i premeštanje delova', spare_issue: 'Potvrda izdavanja i povraćaj', spare_import: 'Excel uvoz delova', spare_export: 'Excel izvoz delova',
    role_manage: 'Uloge i prava svoje grupe (najviše koliko sami imate)', menu_manage: 'Podešavanje menija (nazivi i sakrivanje stavki)', worker_manage: 'Spisak radnika (dodavanje, podaci, ekipa, uvoz / izvoz)', worker_assign_role: 'Dodela uloga radnicima', worker_account: 'Nalozi radnika (otvaranje, lozinka, isključivanje)',
    worker_schedule: 'Lični stalni raspored',
  },
  en: {
    planning_manage: 'Shutdown planning (set shutdown times)', equipment_manage: 'Add and edit equipment and parts', equipment_import: 'Import equipment from Excel', equipment_export: 'Export equipment list and statistics to Excel', equipment_docs_download: 'Download original documents (online preview is not affected)', wincc_export: 'MPP MES: export (history, tags, diagrams, offline page)', wincc_import: 'MPP MES: import (tag comments, diagrams, backgrounds, part files)', topology_export: 'Both topologies: export (register, drawings, offline page, IP list)', topology_import: 'Both topologies: import files',
    equipment_retire: 'Deactivate and delete equipment', equipment_docs_upload: 'Upload equipment documents', equipment_docs_delete: 'Delete equipment documents',
    ai_import: 'AI equipment document import', project_manage: 'Projects (create, add sub-projects, reassign)', export: 'Export tasks to Excel',
    spare_receive: 'Receive and transfer stock', spare_issue: 'Confirm issue and returns', spare_import: 'Spare parts Excel import', spare_export: 'Spare parts Excel export',
    role_manage: 'Roles and permissions of own team group (no more than your own)', menu_manage: 'Menu settings (rename / hide top menu items)', worker_manage: 'Worker roster (add, edit details and team, import / export)', worker_assign_role: 'Assign roles to workers', worker_account: 'Worker accounts (open, reset password, disable)',
    worker_schedule: 'Personal long-term schedule',
  },
}

const ui = {
  zh: {
    hint: '先选角色，再按组设置。改动点「查看并保存」后才生效。系统管理员不受限制。',
    scopeHelp: '范围是什么意思？',
    scopeText: { self: '自己带队或参与的任务、自己传的照片', team: '自己的班组，含当天合并显示的班组', dept: '自己车间的所有班组', all: '所有车间；「看任务」是全厂的人还能切换车间' },
    edit: '设置', compare: '对比角色', compareHint: '这张表只能看。点角色名去修改。', onlyDiff: '只看各角色不同的',
    role: '角色', copy: '从别的角色复制', copyHint: '把所选角色的权限填到「{n}」，保存前还可以再改。名称和登录方式不变。', copyFrom: '复制哪个角色',
    shared: '内置（全厂共用）', of: '使用范围', onlyDept: '只给{d}用', readOnly: '这个角色您只能查看。', noOwn: '还没有专用角色', ofHint: '内置的所有车间都能选，改一次权限全厂生效；只给某个车间用的，别的车间不能选。', gone: '别人刚把「{n}」删除或改成了别的车间专用，你的改动没有保存。', ofMember: '「成员」是没设角色的人用的，必须全厂共用。', moved: '「{n}」现在只给{d}用，切换到那个车间才能看到',
    settings: '名称和设置', loginMode: '登录方式', search: '搜索权限', onlyOn: '只看已开的', none: '没有符合的权限',
    enabled: '已开 {n} / {m}', quick: '一键', needs: '还要同时开：{p}', sensitive: '重要',
    changed: '改了 {n} 项', noChange: '没有改动', undo: '撤销', review: '查看并保存', reviewTitle: '保存「{n}」的改动', affects: '{n} 人在用这个角色，保存后马上生效。',
    warn: '「{a}」要同时有「{b}」才能用', settingsChanged: '名称、登录方式或首页显示', yes: '是', no: '否',
    leave: '「{n}」还有没保存的改动，要放弃吗？', discard: '放弃改动', stay: '继续编辑', base: '权限从哪里开始', baseMin: '最少权限（只能看本班组任务）', reload: '别人刚改过这个角色，已重新读取，请再改一次。',
    groups: { task: '任务', project: '项目与巡查', equipment: '设备', spare: '备件', attendance: '出勤与排班', people: '人员与班组', ai: 'AI', topology: '拓扑图', overview: '运营总览', wincc: 'MPP MES' },
    presets: {
      task: { member: '普通成员', leader: '班长常用', full: '本车间全部' }, project: { off: '不能', leader: '班长常用', full: '本车间全部' },
      equipment: { off: '只能看', daily: '日常维护', full: '全部管理' }, spare: { view: '只能看', request: '申请用料', stock: '仓库收发', full: '全部管理' },
      attendance: { off: '不能', leader: '班长常用', full: '本车间全部' }, people: { off: '不能', leader: '班长常用', full: '全部管理' },
      ai: { off: '不能', ask: '只用问答', full: '全部' }, topology: { off: '不能', view: '只能看', edit: '可以修改' }, overview: { off: '不能', view: '可以看' }, wincc: { off: '不能', view: '只能看', edit: '可以修改' },
    },
  },
  sr: {
    hint: 'Izaberite ulogu, pa podesite prava po grupama. Izmene važe tek kad kliknete „Pregledaj i sačuvaj”. Administrator sistema nema ograničenja.',
    scopeHelp: 'Šta znače obimi?',
    scopeText: { self: 'zadaci u kojima je osoba vođa ili učesnik, svoje slike', team: 'svoja ekipa, uključujući ekipe spojene tog dana', dept: 'sve ekipe svog pogona', all: 'svi pogoni; ko vidi zadatke cele fabrike može i da menja pogon' },
    edit: 'Podešavanje', compare: 'Poređenje uloga', compareHint: 'Tabela je samo za pregled. Kliknite na ulogu da je izmenite.', onlyDiff: 'Samo razlike',
    role: 'Uloga', copy: 'Kopiraj iz druge uloge', copyHint: 'Prava izabrane uloge upisuju se u „{n}”; pre čuvanja možete još da menjate. Naziv i način prijave ostaju isti.', copyFrom: 'Uloga za kopiranje',
    shared: 'Ugrađena (cela fabrika)', of: 'Ko koristi ulogu', onlyDept: 'Samo {d}', readOnly: 'Ovu ulogu možete samo da pogledate.', noOwn: 'Nema posebnih uloga', ofHint: 'Ugrađenu ulogu mogu da izaberu svi pogoni i izmena prava važi za celu fabriku. Ulogu jednog pogona drugi pogoni ne mogu da izaberu.', gone: 'Neko je upravo obrisao ulogu „{n}” ili je dodelio drugom pogonu. Vaše izmene nisu sačuvane.', ofMember: 'Ovu ulogu imaju svi kojima uloga nije dodeljena, pa mora da važi za celu fabriku.', moved: 'Uloga „{n}” je sada samo za: {d}. Vidi se kad pređete na taj pogon.',
    settings: 'Naziv i podešavanja', loginMode: 'Način prijave', search: 'Pretraga prava', onlyOn: 'Samo dozvoljeno', none: 'Nema takvih prava',
    enabled: 'Dozvoljeno {n} / {m}', quick: 'Brzo', needs: 'Potrebno je i: {p}', sensitive: 'važno',
    changed: 'Izmena: {n}', noChange: 'Nema izmena', undo: 'Poništi', review: 'Pregledaj i sačuvaj', reviewTitle: 'Čuvanje izmena uloge „{n}”', affects: 'Broj ljudi sa ovom ulogom: {n}. Izmene važe odmah.',
    warn: '„{a}” radi samo ako je dozvoljeno i „{b}”', settingsChanged: 'Naziv, način prijave ili prikaz na početnoj', yes: 'da', no: 'ne',
    leave: 'Uloga „{n}” ima nesačuvane izmene. Odbaciti ih?', discard: 'Odbaci', stay: 'Nastavi izmenu', base: 'Početna prava', baseMin: 'Najmanja prava (samo zadaci svoje ekipe)', reload: 'Neko je upravo izmenio ovu ulogu. Podaci su ponovo učitani, unesite izmene ponovo.',
    groups: { task: 'Zadaci', project: 'Projekti i obilasci', equipment: 'Oprema', spare: 'Rezervni delovi', attendance: 'Prisustvo i raspored', people: 'Ljudi i ekipe', ai: 'AI', topology: 'Topologija', overview: 'Pregled poslovanja', wincc: 'MPP MES' },
    presets: {
      task: { member: 'Član ekipe', leader: 'Šef smene', full: 'Sve u pogonu' }, project: { off: 'Ne', leader: 'Šef smene', full: 'Sve u pogonu' },
      equipment: { off: 'Samo pregled', daily: 'Održavanje', full: 'Sve' }, spare: { view: 'Samo pregled', request: 'Zahtevi', stock: 'Magacin', full: 'Sve' },
      attendance: { off: 'Ne', leader: 'Šef smene', full: 'Sve u pogonu' }, people: { off: 'Ne', leader: 'Šef smene', full: 'Sve' },
      ai: { off: 'Ne', ask: 'Samo pitanja', full: 'Sve' }, topology: { off: 'Ne', view: 'Samo pregled', edit: 'Izmena' }, overview: { off: 'Ne', view: 'Pregled' }, wincc: { off: 'Ne', view: 'Samo pregled', edit: 'Izmena' },
    },
  },
  en: {
    hint: 'Choose a role, then set permissions by group. Changes apply only after “Review & save”. System administrators are not restricted.',
    scopeHelp: 'What do the scopes mean?',
    scopeText: { self: 'tasks where the person is lead or worker, own photos', team: 'own team, including teams merged with it that day', dept: 'all teams of own workshop', all: 'all workshops; people who view tasks of the whole plant can also switch workshops' },
    edit: 'Set up', compare: 'Compare roles', compareHint: 'This table is read-only. Click a role to edit it.', onlyDiff: 'Differences only',
    role: 'Role', copy: 'Copy from another role', copyHint: 'Fills “{n}” with the chosen role’s permissions; you can still adjust them before saving. Name and sign-in stay the same.', copyFrom: 'Role to copy',
    shared: 'Built-in (whole plant)', of: 'Who can use it', onlyDept: '{d} only', readOnly: 'You can only view this role.', noOwn: 'No roles of its own yet', ofHint: 'Built-in roles can be chosen in every workshop, and permission changes apply plant-wide. A role for one workshop cannot be chosen in the others.', gone: 'Someone just deleted “{n}” or moved it to another workshop. Your changes were not saved.', ofMember: 'Everyone without a role uses this one, so it must stay plant-wide.', moved: '“{n}” is now for {d} only. Switch to that workshop to see it.',
    settings: 'Name & settings', loginMode: 'Sign-in method', search: 'Search permissions', onlyOn: 'Allowed only', none: 'No matching permissions',
    enabled: '{n} of {m} allowed', quick: 'Quick set', needs: 'Also needs: {p}', sensitive: 'important',
    changed: '{n} changed', noChange: 'No changes', undo: 'Undo', review: 'Review & save', reviewTitle: 'Save changes to “{n}”', affects: '{n} people have this role. Changes apply immediately.',
    warn: '“{a}” only works together with “{b}”', settingsChanged: 'Name, sign-in method or home page display', yes: 'yes', no: 'no',
    leave: '“{n}” has unsaved changes. Discard them?', discard: 'Discard', stay: 'Keep editing', base: 'Starting permissions', baseMin: 'Minimum (view own team’s tasks only)', reload: 'Someone else just changed this role. It has been reloaded; please make your changes again.',
    groups: { task: 'Tasks', project: 'Projects & inspections', equipment: 'Equipment', spare: 'Spare parts', attendance: 'Attendance & schedule', people: 'People & teams', ai: 'AI', topology: 'Topology', overview: 'Operations overview', wincc: 'MPP MES' },
    presets: {
      task: { member: 'Member', leader: 'Team leader', full: 'Whole workshop' }, project: { off: 'No', leader: 'Team leader', full: 'Whole workshop' },
      equipment: { off: 'View only', daily: 'Daily upkeep', full: 'Full control' }, spare: { view: 'View only', request: 'Request', stock: 'Storekeeper', full: 'Full control' },
      attendance: { off: 'No', leader: 'Team leader', full: 'Whole workshop' }, people: { off: 'No', leader: 'Team leader', full: 'Full control' },
      ai: { off: 'No', ask: 'Questions only', full: 'All' }, topology: { off: 'No', view: 'View only', edit: 'Can edit' }, overview: { off: 'No', view: 'Can view' }, wincc: { off: 'No', view: 'View only', edit: 'Can edit' },
    },
  },
}

export default Object.fromEntries(['zh', 'sr', 'en'].map((l) => [l, { perms: perms[l], ...ui[l] }]))
