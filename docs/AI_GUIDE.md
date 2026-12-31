# 工作记录系统 · 给 AI 的开发说明

> 读者：在这个仓库里改代码的 AI 助手（以及想快速了解代码结构的开发者）。
> 给使用者看的说明书在 [USER_MANUAL.md](USER_MANUAL.md)。
> 现在的业务规则在根目录 [CLAUDE.md](../CLAUDE.md)（按领域整理）；需求原文、每一轮修改的经过和当时的决定在 [CHANGELOG.md](CHANGELOG.md)（2026-12-29 起在 [changelog/](changelog/README.md)）；排班的具体例子在 [SCHEDULE_SCENARIOS.md](SCHEDULE_SCENARIOS.md)（同时是测试）。本文是**按代码结构整理的速查**，冲突时以代码为准，并顺手修正文档。

---

## 1. 系统是什么

选矿厂车间内网用的**交接班 / 工作安排系统**，中文 / 塞尔维亚语（拉丁字母）/ 英语三语。

- 倒班班组按循环排班自动推算谁在班；任务按班次归属，下班可移交给下一班
- 任何语言录入，DeepSeek 自动翻译成另外两种，三种都存库
- 手机 PWA，Wi-Fi 死角能离线录入 / 开始 / 完成任务
- 所有修改留痕（只能追加）
- 正式部署在 **Windows 10/11 + PostgreSQL + Caddy**（WinSW 注册服务），单进程

## 2. 技术栈与目录

| 部分 | 技术 |
|---|---|
| 后端 | Python 3.11+、FastAPI、SQLAlchemy 2（`Mapped`）、Alembic、APScheduler、openpyxl、Pillow（+ HEIC） |
| 数据库 | 正式 PostgreSQL；开发 / 测试 SQLite（也能用 PG 跑全部测试） |
| 前端 | Vue 3 `<script setup>`、Vite、Element Plus、Pinia、vue-i18n、vite-plugin-pwa（injectManifest）、idb、exifr、dayjs |
| 翻译 / AI | DeepSeek（OpenAI 兼容），可在页面上换成其他兼容接口 |
| 部署 | `deploy/windows/*.ps1`（PowerShell 5.1）、Caddy 内部 CA 签 HTTPS |
| 安卓 App | `mobile/`：Capacitor 外壳，打包服务器根证书，GitHub Actions `android.yml` 打包到 Release `android-latest`（见 `mobile/README.md`） |

```
backend/
  app/
    main.py               FastAPI 入口：注册路由、启动时迁移 + 种子数据 + 后台线程 + 调度器、静态文件
    config.py             .env 配置（get_settings()），时区 APP_TIMEZONE
    db.py                 引擎、Session、约束命名规则 NAMING（不要改）
    models.py             全部表
    schemas.py            Pydantic 模型（UTCDateTime、Trilingual、TaskOut……）
    migrate.py            启动时 alembic upgrade head；旧库认领
    seed.py               首次启动：班组、管理员、示例班长、术语表
    security.py           密码哈希、JWT、get_current_user（含「必须先改密码」拦截）、图片签名
    permissions.py        ★ 角色权限：PERMS、Who、who(db, user)
    departments.py        ★ 车间：当前车间（get_dept 依赖，X-Department 头）、员工车间跟班组同步（before_flush）；`sees(who, 车间, 班组)` = 能不能看某车间，`require_active` = 停用的车间不收新工作
    plant_owner.py        ★ 数据属于哪个厂（plant_id，before_flush 统一填；创建处不用管）。用 insert() / update() 绕过 ORM 写这些表时要自己填；新表要按厂分的加到这里
    audit.py              ★ 留痕：log() / log_changes()
    shifts.py             ★ 排班引擎（纯函数）：Cycle、TeamInfo、Schedule
    schedule_service.py   从库里构造 Schedule（含「成员带出来的班次」）、local_now()、循环校验
    task_service.py       任务查询、权限、可分配人员、可见性和响应数据
    task_equipment.py     任务的设备（task_equipment 一台一行，各记检查结果 / 部件 / 类别）：save / copy / apply / matches / links / grouped
    worker_history.py     员工班组 / 个人排班变更记录（Timelines）、账号同步
    attendance_service.py 出勤：默认按排班推算 + 例外记录（effective()）
    work_hours.py         自定义上班时间的「实际时间」：午休 / 跨班次分界 / 落在别的班次里
    work_periods.py       任务每一段里按人记的上班时间（表 task_work_periods）：校验、按人算工时、个人跨任务合计（person_total_hours：重叠只算一次）、起止时间 / 人员变了跟着剪（fit）
    roster.py             某个班次谁算在岗（统一规则）：presence / on_duty / current / entry_slot；首页在岗、能分配任务、录任务和预订归属、班组权限共用
    overtime_service.py   加班展开
    translator.py         ★ 只负责调翻译接口、校验 JSON（换模型只改这里）
    translation_service.py 翻译队列（2 个线程）、写回、定时重试、名称翻译；调度器也在这里启动
    translations.py       全系统一张译文表：lookup（先术语表）/ remember（只补空）/ register_wincc / sync_terms
    llm_config.py / secretbox.py  AI 接口设置（库里加密存 Key；每项功能的模型、思考）
    analysis.py           AI 工作量分析：程序算统计（含每日趋势、任务类型），模型只写 JSON 内容（app_settings `ai_mask_names` 打开时发出去前 mask_stats 把人名换成代号，默认用真名）
    report_schedule.py    AI 定期报表（日报 / 周报 / 月报）：设置、到期哪一期、定时任务 run_due（每 5 分钟）、飞书消息内容
    feishu.py             飞书群自定义机器人：Webhook 地址校验（只认 open.feishu.cn / open.larksuite.com）、加密存库、签名、发富文本
    audit_read.py         操作记录只读查询：对象名称、详情（隐去密码 / 地址）、能打开的对象
    ai_terms.py           AI 正文术语：提示词规则、把漏出的变量名换成文字
    analysis_html.py      三语 HTML 模板、独立报表区块、内联 SVG 图表、打印样式
    pseudonym.py          姓名假名化：人名 ↔ PERSON_01 代号、中文名本地转拼音（pypinyin）
    spare_service.py      ★ 备件：余额、预留 / 确认出库（只扣一次）、流水、资料缺项
    spare_excel.py / spare_matching.py  备件 Excel 预检和确认；无编码行先在本车间匹配再建档
    spare_issue_service.py 备件异常提醒和手动自检
    spare_issue_explain.py 异常的「问题出在哪里」：现在的资料、相近型号、逐字差别（只读）
    spare_duplicates.py / spare_merge.py  找重复备件；人工核对后合并（事务内，旧编码进 spare_merges）
    topology.py           网络拓扑台账的查询（纯函数）：两版差别、找设备、端口追线；规则和 topology-app 的 core.js / viz.js 一致，改一边要改另一边
    topology_naming.py    线缆重新编号预览、按区域和类型取号。与网页共用 backend/tests/data/cable_naming_cases.json 用例
    topology_edit.py      AI 提出的拓扑改动：检查、算出改好的台账和给人看的清单（纯函数）
    topology_store.py     台账保存（版本、历史、留痕），网页保存和 AI 改动共用
    routers/feedback.py   意见反馈：提交（multipart 一次带图，client_id 去重）、我的、管理员处理；翻译队列项 ("feedback", id)，内容和回复各自记原文语言
    camera_topology.py    监控视频拓扑图的检查、两版差别、字段对应（页面 ↔ *_zh/_en/_sr）、找缺的译文（纯函数）
    ai_changes.py         ★ AI 提出、人确认后才执行的改动（HANDLERS：每种数据一个）
    exam_bank.py / exam_excel.py  ★ 培训考核题库：版本、核对规则；两种 Excel 的检查和确认导入（用同一套规范化）
    exam_papers.py  ★ 考试状态、谁不能考、到时自动交卷（按时间推算，不等定时任务）；接口 routers/exam_papers.py（组卷发卷，永远不返回答案）、routers/exam_mine.py（考生答题，选项字母、题目顺序按考试设置给每人随机排列，存库用原字母和 `question_order`；给管理人员看的一律是试卷顺序）
    exam_grading.py / exam_comments.py  ★ 判分（现算不存库）、复核裁定；考后 AI 评语队列；接口 routers/exam_results.py，名册旁的成绩列 routers/exam_scores.py。exam_suggest.py = 填空复核的 AI 建议（不参与判分）
    part_match.py         设备部件 ↔ 备件按「型号 + 厂家」匹配（只读，不建关联表）
    inspection_schedule.py 定期巡查周期计算（纯函数）
    inspection_service.py  巡查到点派发
    project_service.py    项目进度、子项目创建、下班后自动移交
    storage_service.py    备份目录、备份状态、原图归档
    update_service.py     在线更新：问 GitHub 最新版本、写 update-request.json 启动计划任务 WorkRecordUpdate、结果补进操作记录；更新记录 system_updates（sync_history）；私有仓库的只读令牌（update_token.py 打印给 update.ps1 用）
    restore_service.py    从备份恢复：列备份、写 restore-request.json 启动计划任务 WorkRecordRestore、结果补进操作记录
    images.py             图片处理（EXIF 时间、转正、浏览图 / 缩略图、头像）
    app_settings.py       app_settings 表里的配置（警示阈值、默认密码……）
    routers/              每个页面 / 资源一个文件，前缀 /api
  migrations/versions/    0001…0017（表结构以这里为准）
  tests/                  pytest，conftest 用临时 SQLite
  static/                 前端构建产物（npm run build 输出，git 忽略）
frontend/src/
  main.js router.js App.vue style.css
  api.js                  axios：令牌、错误提示、403「必须改密码」跳转、download()
  apiErrors.js            ★ 服务器英文错误 → 三语提示
  i18n.js                 ★ 界面三语文案（zh / sr / en 三块，结构一致）
  offline.js + stores/outbox.js  ★ 离线发件箱（IndexedDB）
  sw.js                   Service Worker（预缓存 + API 网络优先）
  photo.js                手机端压缩、读 EXIF
  src/theme.css / theme.js          日间 / 黑夜两套颜色和切换（规则见 RULES.md）
  scripts/check-theme.mjs           检查写死的颜色（npm run check:theme，CI 会跑）
  scripts/check-element-imports.mjs  检查每个 .vue 用到的 <el-*> 都 import 了（Element Plus 按需引入，CI 在构建前跑）
  components/DateTimeField.vue  选「日期 + 时间」：手机用系统自带选择器 + 「现在」，电脑用 el-date-picker + 数字快速输入（新加的时间框都用它）；min / max 两边都管，max 可写 'now'
  components/TimeField.vue      只选「几点几分」：手机用系统自带选择器，电脑打字（0715）或点半点列表；认不出 = 框变红、值为空
  components/HoursRanges.vue    自定义上班时间的几段 + 时间模板（出勤、循环排班、班组调班共用；数组和字符串互转用 cycle.js 的 toRanges / joinRanges）
  components/SegmentDialog.vue  任务详情「各段」里修改一段：起止时间、人员、每人单独的时间（PUT /tasks/{id}/segment）
  dtParse.js              数字快速输入的识别（11300810 → 11-30 08:10，年份、月日 / 日月规则见文件开头）
  cycle.js                排班写法显示（「7-12 14-17」、休息时间）
  branding.js             系统名称；顶部菜单的名称和显示（menuName / menuHidden，每车间一份）
  stores/auth.js          当前用户、权限、班组列表（allTeams = 全厂，teams = 当前车间）、车间（dept / departments）
  peopleByTeam.js         选人下拉按班组分组，别的车间的在后面并标车间名
  dept.js                 这个标签页的当前车间（api.js 每个请求带 X-Department）
  views/                  页面
  components/             组件
frontend/public/topology-app/  网络拓扑图（ips.js = IP 地址表和它的 Excel 导入，cable.js = 线缆编号规则和重新编号窗口）：原生 JS 静态程序，由 views/Topology.vue 用 iframe 嵌入（地址 /topology，目录不能同名）
  wire.js                 机柜面板上拖动改连线、线缆类型自动分类（autoCable 和 topology_edit._auto_cable 一致）
  fiber.js                总图上连接、改接、拆除光缆（links 每芯一条，端口未知时写 routes）
  host.js                 和系统的连接（/api/topology、语言、草稿）；没有 topo-host 标记时 HOST = null = 离线 HTML
  core / table / viz / io / cad / app.js  数据和撤销 / 表格 / 总图和区域图 / xlsx / CAD / 页面和保存
  i18n.js、i18n-sr.js     界面文字（中文原文 → 英 / 塞）、术语；带数字的句子用 L3(zh, en, sr)
  template.txt、cad/、empty.json、shell.json  空的 xlsx / CAD 模板、空台账、「下载 HTML」的外壳（都不含真实数据）
collector/                    WinCC 采集程序（C# .NET 10，win-x64）：Core（协议、重发、存档、OPC UA、转发 Relay）、App（OPC DA、界面、服务）、Tests（Linux 能跑）、WindowsTests（只在 CI 的 Windows 上跑）
backend/app/equipment_point_match.py  按设备编号找测点（只给建议；分词 + KMP，不用正则拼编号，免得回溯卡死）
backend/app/routers/equipment_points.py  设备关联 WinCC 测点（equipment_points，GET / PUT /api/equipment/{id}/wincc-points，整份替换、带 rev 防覆盖；加锁顺序 设备 → WinCC 设置版本 → 点 → 来源 → 部件，别改）
backend/app/fault_snapshots.py  故障快照：每分钟 run_due（分页找故障、推测时刻、截取、合并、补全），单工作线程；读历史、写文件时不持有业务库写锁，提交时核对 rev + fault_at，过期结果丢弃；文件 = zip，每点每精度一块定长记录，写新文件再改指向，旧文件不删
backend/app/routers/fault_snapshots.py  GET /api/fault-snapshots（task_id 或 equipment_id，可带 roots）、GET /{id}/data（抽稀，时间是服务器时钟的 UTC 毫秒，gap = 采样周期，两格相差超过它才算断开）、PUT /{id}（改时刻）、POST /{id}/recapture；rev 只有人操作才加
backend/app/experience.py  维修经验卡：每分钟 schedule（单工作线程，不占调度线程）→ 找刚完成的故障任务（按 `tasks.experience_at` = 服务器收到完成的时间）→ materials（脱敏、限长）→ 模型 → validate（依据、数字编号校验，对不上清空那一栏）；写回前核对 rev；任务重开走 `reopen()`，移交走 `move_cards()`
backend/app/routers/experience.py  /api/experience-cards：?task_id=（items 本链、related 同设备确认过的、can_draft）、/pending、POST 起草、PUT /{id}（save / confirm / dismiss / restore）、/{id}/redraft、/settings；rev 只有人操作和重开、移交才加，后台起草和翻译不加
frontend/src/snapshotPlot.js  快照曲线的坐标、分段、刻度（纯计算；夏令时那天的刻度也在这里处理）
backend/app/wincc/            WinCC 接收和存储：protocol（V4 加密编解码）、receiver（独立进程 run_wincc.py）、store（wincc 结构，不走 Alembic）、faults（WinCC 故障消息：当前和历史，0089）、reports；tools/wincc_sim.py 模拟采集机
  reports.preview 按历史周期计算两率和 analysis_allowed。ai.payload 在分配代号前过滤本期并独立检查上期。试写和飞书的跳过数由程序给出，不发给模型。三语定义见 WINCC_DESIGN.md。
backend/app/wincc/parts.py    部件定义白名单、Pillow 图片校验、版本和回收（0081，用户 2026-12-28）。wincc_parts、wincc_part_versions、wincc_part_images 随主库备份。写先锁部件集合，删除再锁画面集合查引用，提交前不释放。历史含当前共 20 版，回收图片必须同时查两张表。名称本地补齐，不调翻译。
backend/app/wincc/screens.py  画面导入、等待接点、核对摘要。wincc_screen_checks（0080）随主库备份，账号引用由 usage.user_refs 自动统计。图形和管线共用信号规则，自动接点只改返回副本；普通保存和导入覆盖都要清理已删图形的核对记录
frontend/public/wincc-app/    WinCC 监控页面：原生 JS，由 views/Wincc.vue 用 iframe 嵌入。app（框架、取数）、draw（设备图形）、screen（流程图和编辑）、backdrop（导入的 HTML / 图片底图：清洗、隔离、绑定）、chart（曲线）、vars（变量导入导出）、pages（列表、报表、设置）、i18n
                              trendview（曲线 A.plot 和曲线窗 A.twin，曲线页共用）、keys（键盘操作 A.kb）、display（按车间的显示设置 A.disp，设置项登记在 ITEMS）、out（数据输出管理）；这三个的文案写在各自文件里。下载的离线 HTML 要用到的脚本登记在 screen.js 的 saveHtml
backend/app/wincc/views.py    按车间的显示设置和画面过滤；output.py 输出接口的点范围和 1 秒实时缓存；push.py 主动推送（每个启用的目标一个定时任务）
frontend/public/camera-app/  监控视频拓扑图：原生 JS 静态程序，由 views/CameraTopology.vue 用 iframe 嵌入（地址 /camera-topology）
  host.js                 和系统的连接（/api/camera-topology、照片、语言、冲突提示、历史、导入 JSON 或单机版 HTML）
  app.js、app.css         图、编辑、移动、搜索、Excel、CAD（由单机版拆出，之后直接改这里）
  不进 PWA 预缓存；main.py 给 no-cache，更新后马上用新版
deploy/windows/           install / update / backup / uninstall / set-address / common .ps1 + 三语部署指南
deploy/Caddyfile, deploy/install/install.html
```

## 3. 核心概念（领域模型）

### 3.1 班次与排班（`shifts.py`）
- 三个班次 `day` / `middle` / `night`，开始时间在 `shift_config`（默认 07 / 15 / 23）。**夜班归属下班那一天**（「班次日」D = D-1 23:00 ～ D 23:00，顺序 夜 → 白 → 中，`shifts.ORDER`；2026-11-27 起，迁移 0022）。班次起止一律用 `Schedule.shift_window` / `shift_start`，不要自己拼日期；「现在是哪个班次日」用 `shift_at(now)`，23:00 以后它是第二天，不是 `now.date()`。
- 每个班组一个**循环** `Cycle(pattern, start, holiday_off)`：pattern 每天一项，可以是 `day/middle/night/off` 或**自定义时间段**如 `07:00-12:00,14:00-17:00`（`check_hours` 校验）。自定义时间段按与哪个班重叠最多算作哪个班（`entry_kind`）。
- `kind`：`cycle`（有循环）/ `manual`（不固定，平时休息）。`is_main`：主班组（1～4 班）单独显示；其他班组（常白班、临时组）**合并**到同一班次的第一个主班组（`group_of`）。
- 优先级：`active_from/to` 有效期 → **班组调班**（`team_shift_overrides`，可为时间段）→ 循环 → 若是非主班组且结果为休息，再看**成员带出来的班次**（`member_fn`，有成员被单独安排上班就算在班）——**这一天有班组调班时不看**（明确写下的优先于推算的；trace 记 `member_ignored`）。用户面前的说法是四类：班组长期（循环）/ 班组某天（调班）/ 个人长期（`worker_schedules`，名册「长期排班」）/ 个人某天（出勤例外），见 `components/ScheduleGuide.vue`。
- 区分两类函数：`shift_of`（班组算不算在班，含成员带出来的）和 `team_entry`（班组自己的排班，**成员默认出勤只能用它**，否则一个人上班会把全组都算成上班）。
- **推理过程（「为什么？」）**：`Cycle.planned`、`cycle_entry`、`team_entry`、`shift_of`、`worker_entry`、`entry_kind_traced` 和 `attendance_service.default_for` / `resolve` 都带可选参数 `trace: list`，按判定顺序追加 `{"code": ..., ...}`（`shifts.note()`）。不传时行为完全不变。`app/explain.py` 调同一批函数拿到 trace，再补「谁、什么时候设的」；code 的含义写在 `explain.py` 开头，前端 `components/WhyPanel.vue` 按 code 翻成三语句子。**改排班 / 出勤规则时：在改动的地方加 `note(trace, ...)`，在 `explain.py` 开头和 `WhyPanel.vue` 的 `text()`、`i18n.js` 的 `why` 里补上新 code**；`tests/test_explain.py` 有随机排班下「带 trace 和不带结果一致」的测试。
- 常用：`shift_at(dt)`、`main_team_on(d,k)`、`teams_on`、`group_of`、`recording_slot`（录入的任务归哪个班）、`receiving_slot`（移交过去归哪个班）、`next_shift_of_team`（找不到会抛 ValueError，调用方要兜底）、`coverage_problems`。
- 测试里构造班组用 `rotating(id, offset)` / `day_team(id)`。基准：2026-11-21 应为 1 班白、2 班中、3 班夜、4 班休。

### 3.1a 车间（`departments`，`departments.py`）
- 班组之上的一层：`teams.department_id` 必填；`workers.department_id`（有班组时 = 班组的车间，`before_flush` 自动同步；车间管理员这种没班组的人单独设）；`equipment.department_id`（空 = 全厂共用）；`inspection_templates.department_id`（「派给在班班组」在哪个车间找）；`ai_reports.department_id`。
- **排班按车间分开**：`TeamInfo.dept`；`teams_on(d, k, dept)`、`main_team_on(d, k, dept)`、`coverage_problems(..., dept)` 的 `dept` 不给（`shifts.ALL`）= 不分车间（只给旧测试和单车间用）；`group_of`、`handover_target`、`default_handover_target` 自动用 team 自己的车间。**新代码里凡是「某班次哪个班组在班」都要带车间。**
- **当前车间**：路由加参数 `dept: int | None = Depends(get_dept)`。只有能切换的人（系统管理员、角色的 `task.view` 为 `all`）认请求头 `X-Department`，其他人永远是自己的车间（`departments.current`）。列表类接口（首页、交接班、警示、在岗、日历、排班检查、调班列表、任务列表、项目、巡查、设备、出勤、加班、导出、AI 分析、名册导入导出）按当前车间筛。
- **默认故障类别** `departments.default_fault_category`（迁移 0046）：只给前端预选用（`auth.defaultFaultCategory(teamId)` → 班组的车间；`TaskDevices` 的 `defaultCategory`，`TaskForm.fillDefault`）。后端**不**拿它自动填任务的类别。
- `GET /api/teams` 返回**所有车间**的班组（带 `department_id`），前端 `auth.teams` 再按当前车间筛；跨车间移交时用 `auth.allTeams`。
- 跨车间：移交可以交给任何车间的班组（`perform_handover` 不限车间）；借调 = 出勤里顶别的车间的班组。
- 只有一个车间时前端不显示车间（`auth.multiDept`），行为和加车间以前完全一样。

读接口按班组 / 按人取数据时用 `departments.sees`，不要另写。`WorkerOut` 不含工号和自定义列，只有名册接口用 `RosterWorkerOut`。

### 3.2 员工、账号、角色
- **账号以名册为准**：`workers` 是人；`users.worker_id` 一对一关联；`users.role` 只有 `admin` 和 `staff`。
- 员工属于哪个班组、跟班组排班还是个人循环，按**变更记录** `worker_schedules` 的生效日期算（`worker_history.Timelines`），所以换班组不影响历史出勤。
- **角色** `roles`：权限表 `{权限: none/self/team/dept/all}`（dept = 本车间，all = 全厂）+ 登录方式（`password` 管理账号 / `pin` 个人账号点头像）+「首页单独显示」。`department_id` 空 = 全厂共用（页面叫「内置」），否则只属于那个车间；`GET /api/roles` 只给全厂共用的和当前车间的，`?all=true` 给全部（只为显示借调人员的角色名）。
- 新员工自动开账号、默认密码、第一次登录强制改密码（`must_change_password`，后端拦截）。
- 内置角色：班长、副班长、成员、**车间管理员**（`dept_admin`，`DEPT_ADMIN_PERMS` = 每项都是 dept）。按车间的权限 `worker.manage`（名册资料）、`worker.assign_role`（分配角色）、`worker.account`（账号）、`worker.schedule`（个人长期排班）、`team.manage`（班组管理）、`menu.manage`（菜单设置）、`analysis`（AI 分析）用 `who.dept_ok(perm, dept_id)` 判断。范围不是 all 的人不能给别人设含 all 的角色、不能改含 all 角色的人（防止越权）。

### 3.3 出勤（`attendance_service.effective`）
- **默认不存库**，按当天有效的排班推算；`attendance` 表只存例外（请假 / 病假 / 缺勤 / 休息 / 调班 / 顶班）。
- 某人某天的判定只在 `attendance_service.resolve(sched, entry, 例外记录, d, trace=None)` 一处：先 `default_for`（排班），再叠例外。`effective` 逐天调它；不要在别处另写一份。
- 返回 `DayAttendance(status, shift_kind, team_id, source, note, hours)`。在岗、可分配人员、工时、导出、AI 分析都从这里取。
- 加班 `overtime`：某班次后加班到几点（`overtime_service.expand`）。
- 首页人员状态 `routers/duty.py`：`duty()` 按步骤拆开——`_overtime`（谁在加班）→ `_place`（每个人按出勤放进哪个班组、什么状态）→ `_open_tasks`（手上的任务）→ `_row`（一行）→ 计数；**管理人员**（角色 `task.create` 为 dept / all、本车间）从班组里拿出来放 `DutyOut.managers`，`counts.managers` 单独数，其他 counts 不含他们；在不在班照常按 `attendance_service.resolve`（他们靠个人循环）；没有班组也没有个人循环的列在 `managers_unscheduled`

### 3.4 任务
- 三语列 `content_zh/sr/en` + `source_lang`；遗留问题 `leftover_*`、废弃原因 `discard_reason_*` 各自翻译；`translation_status`、`manual_fields`（人工校对过的列，机器不覆盖）。
- 状态：`not_started ⇄ in_progress → done →(重新打开) in_progress`；`handed_over`、`discarded` 为终态。
- 归属班次 `shift_date / shift_kind`：新建时只走 `routers/tasks._entry_slot`（预览 `/assignable` 和创建共用）：没选班组 → `roster.entry_slot`（按本人出勤，含提前到岗、顶班）；选了班组（`team_chosen`）→ `roster.team_slot`；能选哪几个班 → `roster.entry_options`（current / ended / next），提交的 `shift_date / shift_kind` 不在里面 → 409。能分配的人 `task_service.assignable_ids` = `roster.on_duty`（本车间这个班次在岗的人，不分班组）。**新代码要判断「谁在某个班在岗」一律调 `roster`，不要再自己拼 present / shift_kind / overlap。**
- **预订任务**：复用项目计划开工的 `visible_from`（UTC 计划开工时间减提前分钟数）和 `chain_started_at`（UTC 计划开工时间），录入时间仍是创建时刻。固定班组：那时上这个班 → 这个班；那时班组还在上班（时间段跨进来）或预订的人自己在这个班在岗 → 这个班的主班组；否则 `receiving_slot`。自动班组用当前车间在计划班次的主班组（新建范围 dept / all / team 都能用）；`tasks.plan_auto`（迁移 0025）表示待激活时重新选主班组。只有未开始、未移交且没有项目或巡查关联的任务能修改预订；取消后用原录入时间和 `recording_slot` 恢复普通归属。可分配人员按归属班次检查。迟开工进入待办置顶和未闭环警示（`TaskOut.late_start` / `overdue_clause`）。
- **移交** = 原任务标 `handed_over` + 接收班组新建一条（`source_task_id` 指回），带内容、译文、图片（指向同一文件）、`project_id`、`inspection_id`、设备（`task_equipment.copy`，连同每台的结果）；逻辑在 `routers/handover.py:perform_handover`（手动、自动共用）。进行中的旧段写入 `end_at = min(now, shift_end)` 并留痕；手动批量指定的 `end_at` 逐段校验须在开始和当前时间之间，较早时采用。未开始的旧段不写结束时间，新段始终是 `not_started`，起止时间及参与人员为空。同班组从 `receiving_slot` 再找本班组下一班，找不到时用随后的班次。
- 带队人 `lead_worker_id` **同时也在** `task_workers` 里。
- **可移交** `tasks.transferable`（迁移 0018）：能不能移交看 `task_service.can_transfer(task)` = 任务自己可移交且（子项目时）项目也可移交；`TaskOut.transferable` 返回的就是它。巡查项的 `transferable` 在没有小项目时写到生成的任务上。不可移交、留到后面的班的任务现在算哪个班只在 `task_service.effective_shifts` 一处算（派人用 `assignment_slot`，人员状态用 `worker_tasks`，显示用 `TaskOut.current_shift`）；首次开始 / 直接完成时 `start_slot` 改 `shift_date / shift_kind`。
- 离线：`client_id`（UUID）去重；`recorded_at` 决定班次；状态修改带 `expect` / `at`。
- 关联：`project_id`（子项目）、`inspection_id`（巡查生成）、设备（`task_equipment`，见下）。
- **任务的设备**（迁移 0045，`app/task_equipment.py`）：`task_equipment(task_id, equipment_id)` 一台一行，`position` 顺序，每台 `result`（None / normal / fixed / pending）、`equipment_part_id`、`fault_category`、`classify_source`（None 还没判断 / ai / manual）。`tasks.equipment_id` = 第一台，由 `task_equipment.save()` 维护（筛选、项目、备件、旧客户端用）。**新建任务、移交、项目子项目等所有写设备的地方都要走 `save()` / `copy()`**，直接 `Task(equipment_id=…)` 不会有设备行（测试里建任务也一样）。请求：`TaskCreate` / `TaskUpdate.devices = [{equipment_id, result?, part_id?, fault_category?}]`（只改传了的字段；同时定顺序），兼容 `equipment_ids` 和旧的 `equipment_id`、顶层 `equipment_part_id` / `fault_category`（= 第一台），三者矛盾 400。`task_equipment.apply()` 校验部件属于这台设备、类别只在 `category_allowed(kind, result)` 时能填。输出 `TaskOut.devices`（`TaskDeviceOut`），旧字段 `equipment_part*` / `fault_category` / `classify_source` = 第一台的。改动留痕 `field="devices"`，值是每台的快照列表。
- **任务类型** `tasks.kind`（迁移 0020）：fault / maintenance / inspection / other；巡查生成的为 inspection（`inspection_service`、`project_service`），移交时带过去；任务表单里选，导出有「类型」列。
- **设备统计**（`app/equipment_stats.py`、`routers/equipment_stats.py`，前缀 `/api/equipment-stats`，前端 `EquipmentStats.vue` 在设备台账页「统计」）：按**移交链**计数（第一条 `source_task_id` 为空且班次日期在时间段里），类型 / 状态 / 完成时间看链上最新一条，每台设备的结果 / 部件 / 类别看最新一条里这台的那一行（`Chain.device`），故障按 `task_equipment.is_fault` 按设备算（`StatRow.faults` / `pending`；`fault` 等仍是类型次数）；处理用时是链上有起止时间的各段工时之和，平均录入到完成仍按整条链计算；反复 = 30 天内故障 ≥3 次（滑动窗口）。部件和故障类别取链上最后一段，部件也按相同规则标反复，「未归类」汇总无部件的链。统计 Excel 的任务链表含部件和故障类别。能看：管理员、`task.view` 为 dept / all、或有 `equipment.manage`
- **班次日志** `task_logs`（迁移 0019，`routers/task_logs.py`）：一条任务多条自由记录，三语列 + `source_lang`，翻译队列项 `("log", id)`（`translation_service.translate_log`，定时重试也包括）；班次按写的时间 `recorded_at` 算（离线最多往前 3 天）；`GET /tasks/{id}/logs` 列整条移交链（`chain_ids`）；写需要 `task_perms` 的 `log`（= 能开始 / 完成或修改，已完成的要 `task.edit_done`）；删 = 写的人或能修改任务的人，软删除；留痕在任务上（action `log` / `log_delete`）。前端 `TaskLogs.vue`，离线走发件箱（type `log`，`client_id` 去重）。导出多一张「班次日志」表。i18n 用 `tlog`（`log` 已被操作记录页占用）

### 3.5 项目与定期巡查

- **完成安排 / 检修安排（迁移0030、0031）**：`work_plans` 由任务 / 项目引用，整条移交 / 接续链及项目子任务共享同一计划；当前mode为duration/monthly，普通为空或内部normal，旧annual数据与输入归并monthly。duration按工厂自然日；月度检修按 `maintenance_windows.starts_at/ends_at` UTC时刻，到分钟，旧date字段仅兼容。迁移0031保留旧窗口首日零点至末日次日零点的范围及关联。`planning_service` 统一可见性与超时SQL/Python判定，窗口匹配按ends_at>now，结束时刻达到才逾期。`/api/work-planning/windows` 用starts_at/ends_at，可接收无offset的工厂当地时间，输出UTC及starts_local/ends_local；WorkPlanOut的starts_local/due_local供按分钟显示，duration仍用due_on。`/reminders`保留供检修等待清单；首页不加载独立工作计划组件，正常任务只在本班待办。窗口修改需project.manage dept/all并留痕，不能把已开始的工作藏回等待。前端时间输入用DateTimeField，工厂本地墙上时间无需新增时区选择。
- **项目** `projects`：多个子项目（子项目就是任务）；全部完成或废弃才闭合（只看每条移交链的最新一条）；可移交的子项目下班 30 分钟后自动移交给在班主班组；下班前 15 分钟起接班的班组能看到，换班后能「接班并开始」（`TaskOut.takeover`、`perms.takeover`、`BoardOut.incoming`、`POST /api/tasks/{id}/takeover`，判定和自动移交共用 `project_service`）。计划开始（`start_at` / `lead_minutes`）的子项目带 `tasks.visible_from`，到时间前待办和人员忙碌不算（`task_service.visible_now()`）；`open_items` 项目属于一个班（`shift_date / shift_kind`）。
- **定期巡查** `inspection_templates`：周期（每天 / 每 N 天 / 每周几 / 每旬1、11、21日 / 每月几号 / 每年某天 / 每 N 个班）+ 派给谁；每分钟检查，`(巡查项, 触发时间)` 唯一不重复派；有小项目时每次派发生成一个项目。`plan_days`（可空，1～3650）：每次派发用 `planning_service.save_plan(mode=duration, anchor=派发时间)` 新建一条 `WorkPlan`，挂到任务或项目上（子项目经 `create_sub` 继承），见 `inspection_service._work_plan`。 `lead_minutes`（0～720）：`next_run_at` 存派发时间 = 触发时间 − N 分钟，派发时用 `occurrence_of(t)` 换回触发时间，班组 / 班次按触发时间算（`assignment`），`InspectionRun.occurrence_at` 也是触发时间。

### 3.6 其他
- 设备台账 `equipment`（三语名称 / 区域 / 备注，自动翻译）。迁移 0027 添加 `equipment_parts`（设备外键、三语名称、顺序、在用状态、创建时间）及 `tasks.equipment_part_id / fault_category / classify_source`（均可空；0045 挪到 `task_equipment` 每台设备上）。部件只有一级，名称走设备名称的翻译队列；关联任务的部件只能停用。
- 部件 / 故障类别在 `task_equipment` 每台设备上（0045 起；0027 加在 tasks 上的三列已并过去删掉）。人工填的来源 `manual`。`translation_service` 在任务翻译的同一请求附上 `classify = {devices: [{id, name, parts, fault_categories?}]}`（只含 `classify_source` 为空的设备，能填类别的才给类别），模型回 `devices: [{id, part_id, fault_category}]`（只问一台时顶层答案也认，`translator._devices`），非法值归空，写回时来源 `ai`，期间人工填了的跳过。移交复制整份设备行。
- 存储与备份：备份目录写进 `data/*.txt` 给 `backup.ps1` 读；原图超过 N 个月归档到另一块盘（`attachments.archived_at`）。
- 术语表 `glossary` 拼进翻译提示词。
- AI 分析报告 `ai_reports`。
- AI 问答 `ai_questions`（`app/assistant.py`：固定查询 `TOOLS` + DeepSeek function calling，按提问人权限过滤；`routers/assistant.py`）；设备资料 `equipment_docs` / `equipment_doc_chunks`（`app/knowledge.py` 抽文字、切块、关键词检索；`routers/equipment_docs.py`）；推荐人员 `app/dispatch.py`（纯统计）。权限 `ai.ask`（迁移 0039）。加新的问答查询：在 `assistant.py` 写 `tool_xxx(ctx, ...)`，结果只放提问人能看的，加进 `TOOLS` 和 `TOOL_SPECS`，在 `tests/test_assistant.py` 补测试。**让 AI 改数据**：工具只能提出（`ctx.proposal = ai_changes.make(...)`），执行写在 `ai_changes.HANDLERS`，提问的人确认才跑。
- **图纸翻译**（0065：`drawing_translations` 每份资料每种语言一行，`drawing_texts` 全厂共用的短语译文）：`drawing_translate.py` 排队、查重（`twin_pages` / `twin_file` / `twin_by_name`）、核对编号（`same_codes`）；`drawing_pdf.py` 只处理 PDF，**必须在子进程里跑**（`_pdf()`，PyMuPDF 会占住整个进程）；模型调用在 `translator.translate_labels`。自己的两个后台线程（`start` / `kick`），没有线程时（测试）当场做；定时靠 `retry_pending`，没有新的定时任务。CAD：`cad.js` 的 `withTranslation` 在「读完、没画」时调 `cadTranslate.js` 换字，译文由 `docTranslate.js` 轮询 `POST /docs/{id}/texts`。`has_words`、「紧挨着」的判断前后端各一份，要一起改。
- **译文表** `translations`（0082）：单行 ≤200 字的原文一行，`status` pending / done / failed / partial（缺语言但没有画面要用，不排队），`manual` 机器不覆盖，`wincc` 画面用到。名称类调 `translate_text(text, shared=True)` 才查、才存；备注和整段录入不传 `shared`。WinCC 画面的 data 里不写译文，前端 `texts.js` 按原文对照，取原文规则和 `app/wincc/texts.py` 要一起改。图纸 near 为空的短语先查它。
- **资料搜索**：`GET /api/equipment/{eid}/docs/search?q=&doc_id=` → `knowledge.search_docs`（按页拼起来比对；和给 AI 问答用的 `knowledge.search` 分开，后者拆词、打分）。前端标黄在 `src/docSearch.js`，**`fold` 的规则要和后端 `knowledge._fold` 一致**；PDF 页面上的黄块由 `PdfReader.vue` 的 `drawMarks` 按 pdf.js 的文字坐标画。
- **图纸翻译的页数**：`MAX_PAGES` 500（有人点）、`AUTO_PAGES` 60（自动，`info.auto`）；进度在进程内 `_progress`，接口的 `progress` 字段；大文件每翻一轮让小文件插队（`_run_next(small=True)`）。
- **资料的文字**：分段表 `equipment_doc_chunks.lang` 为空是原文、en / sr 是 PDF 译文；`drawing_translations.indexed_path` 等于 `path` 表示这份译文的文字已存过（换文件就重读，`knowledge.index_translation`；清旧文字和换文件在 `_finish` 里一起提交）。AI 问答只查原文分段。CAD 的 `text_status` 先是 `unread`，由浏览器读出 `[[文字, 旁边的外文]]` 交到 `PUT /docs/{id}/cad-text`（前端 `cadSearch.js` 取字和定位、`cadIndex.js` 上交和补读；`knowledge.index_cad` 存原文，并用 `drawing_texts` 里已有的译文拼出译文，不收浏览器给的译文）。原文只存一次，内容不同的忽略；改了 `collectTexts` 的取字方法，要用迁移把 CAD 重新设成 `unread`。`knowledge.extract` 读 PDF 走子进程（`drawing_pdf.read_text`），不要再用 pypdf（标准中文字体会读成乱码）。改了读法要让已有的重新读：迁移里把 `text_status` 改成 `pending`（0070），`index_pending` 每分钟做最多 45 秒；重新读出来少于原来一半的（OCR 过的扫描件）保留原来的。搜索的折叠规则前后端各一份（`knowledge._fold`、`docSearch.js` 的 `fold`），要一起改。
- **资料预览**：`DocumentPreview.vue`（弹窗、全屏）→ `PdfReader.vue`（pdf.js；所有页上下连排，只留看得见的和前后各一页；每页一张底图，放大后只重画看得见的部分，放大 20 倍也清楚）/ `CadReader.vue`（`src/cad.js`，`@mlightcad/cad-simple-viewer` + LibreDWG，动态加载、不进离线缓存）。能预览的扩展名在 `src/docPreview.js`，要和后端 `equipment_docs._previewable` 一致。CAD 的 Worker、wasm、字体在 `/cad/`（`vite.config.js` 的 `cad-local-assets` 生成，每次问服务器有没有新版）；组件里写死的外网字体地址在构建时换成本机的，换不掉构建就报错。`npm run dev` 时没有这一步，会去外网取字体清单。升级这几个 `@mlightcad` 包要一起升（版本互相锁死）。

### 3.7 备件、预留和确认出库（迁移0032、0033）

- `spare_parts` 保存当前车间内唯一编码、三语名称 / 备注、型号、单位、最低库存和照片；`spare_equipment` 是多对多适用设备，和设备结构表 `equipment_parts` 区分。`projects.equipment_id` 为子任务提供默认设备，项目改设备不重写已开始、已移交或已发生用料的段。
- `spare_balances` 按物料 / 库位记现有、预留及版本，约束 `quantity >= reserved_qty >= 0`；三位小数，件 / 套为整数。`SpareUsage` pending只预留，confirm原子改状态并把现有 / 预留同时减少，唯一出库流水键保证重复确认不重扣。普通同任务链同物料复用申请，追加需明确标志和原因；退回累计不得超过已确认数量。`spare_service.change_balance` 的SQL条件和更新都按三位精度计算，不能只在Python检查。
- **无编码导入匹配**（迁移 0042 `spare_parts.order_number`，`app/spare_matching.py`）：编码空的行按「厂家 + 订货号」→「名称 + 型号 + 厂家」在本车间找，唯一在用 → 沿用编码只补空白；歧义的行要前端给 `resolutions`（选已有 / 另建），`fingerprint` 记预览时候选的资料，确认时变了要重新预览。同一备件多行先合并（设备默认追加，`replace` 才去掉）。
- **重复备件合并**（迁移 0043，`app/spare_duplicates.py` 找、`app/spare_merge.py` 合）：`spare_duplicates.basis` 判 order / exact / identity / partial / model，空字段不算相同，`conflicts` 列出挡住合并的差异（单位、订货号、厂家）；自检写 `spare_issues`（source_key 按一对备件）。`POST /api/spares/issues/merge/preview`（spare.manage）→ `confirm`（再要 spare.adjust，带 token，变了 409 `spare merge changed`）。`_check_ledger` 账实不符拒绝合并；合并在一个事务里：余额同库位相加、用料 / 流水改 `spare_id` 并写 `original_code`，旧记录停用并进 `spare_merges(source_id, target_id, source_code)`，搜索旧编码走 `alias_matches`。没有撤销。
- `spare_movements` 追加流水；盘点携带版本且不能覆盖预留，调库同事务处理两处余额，冲销关联原记录并防重复。`spare_import_batches` 保存24小时预检快照和幂等结果；资料 / 期初 / 盘点分离，提交时再校验版本、权限与编码，有错整批回滚。工作簿中编码、型号等按文本保存，导出不执行用户文本公式。
- 路由 `/api/spares` 提供台账、图片、申请、确认 / 取消 / 退回及收盘调库；Excel静态路由先于动态物料路由注册。`spare.view/request/manage/stock/adjust/import_export` 独立授权，全部数据按车间限定；带task_id时先验证当前任务可见再取整链，跨车间只返回历史用料摘要，不返回原库库存 / 库位 / 照片，也不允许借当前车间确认原库记录。
- 三语名称 / 备注只在提交事务里保存，commit后 `enqueue_spare` 交既有翻译队列，重试查询仍缺译列。翻译前后核对原文快照，仅填仍空缺的列，不覆盖人工内容；禁止在Excel事务内对每行同步调用LLM。照片保留完整比例，采用独立签名URL。
- 前端 `SpareParts.vue` 三标签（台账 / 出入库 / 异常提醒），`TaskSpareParts` / `SpareUsageRequest` / `SpareUsageList` 复用同一申请。库存写操作需联网人工确认，对话框的client_id在失败重试时保留；不要接入自动离线扣库队列。现有 / 预留 / 可用三数分别显示，确认后可用不会再次减少。

### 3.8 技术资料、异常与手动自检（迁移0033）

- `SparePart.technical_parameters`（Text）和 `manufacturer`（String）为独立原文字段；`SpareIn/Update`、输出、资料导入及库存导出都支持，旧模板没有新列时保持原资料。型号 / 参数 / 厂家不由模型推测；装机配置数量不进入 `SpareBalance`，实际库存仍走入库 / 期初 / 盘点流程。设备提示同时使用area、code和name，department权限不被区域字符串替代。
- `spare_issues` 保存department/source_key唯一键、origin（manual/import/self_check）、category、原problem、source_file/sheet/row/raw、关联备件设备、note/status及处理人时间；来源只记文件名，不存主机绝对路径。`/api/spares/issues` GET / POST，`/{id}` PATCH；静态路由先于物料ID路由注册。`spare.view`读、`spare.manage`写，系统自检的全局结果另按admin可见性限制。源问题和来源只读，不设删除 / 库存操作；重复导入 / 检查按稳定key去重并保留人工备注。
- 库位 `spare_balances.location` 仍是一个字符串；前端入库 / 退回 / 移库把「库房 / 货架 / 号」用 ` / ` 拼起来（`SpareActionDialog.vue` 的 `splitLoc` / `joinLoc`）。`GET /api/spares/locations`（spare.view）返回本车间去重排序的库位。单位 `spare_service.UNITS` 加了 `device`（台），整数单位看 `INTEGER_UNITS`（Excel 导入也用它）；Excel 单位名 `spare_excel.UNITS`（en piece → pcs、device → unit，sr device → uređaj）。
- `/api/spares/self-check` POST只在人工执行时扫描，返回scanned/created/updated/resolved/open_count、counts、modules_checked和checked_at。基础模块为spares/equipment/tasks/projects/workers/stock；系统管理员加roles/accounts/configuration/storage。检查资料空缺、关联合法性及余额 / pending预留 / confirmed出库唯一性 / 流水对账；额外检查角色账号、数据库迁移head（configuration）及现有备份磁盘alerts。不把未执行模块标为正常，不自动修改余额 / 设备归属；已修复的self_check记录可关闭（`ack_signature` 清空），manual/import记录不因自检被清掉。重开规则（0035）：PATCH 把 self_check 记录改成 resolved 时存 `spare_issue_service.signature(category, problem, raw)` 到 `ack_signature`，改回 open 清空；`upsert_issue(reopen=True)` 遇到 resolved 且指纹相同返回 unchanged，指纹不同才重开并清空。资料缺失只查名称（三语都空）和规格型号。可选资料的完整度不进 `spare_issues`：`spare_service.COMPLETENESS_FIELDS`（model / manufacturer / technical_parameters / equipment）、`is_blank`（`BLANK_VALUES` 占位词，自检 `_blank` 也用它）、`missing_fields(part)` 进 `part_out`；`missing_clause` / `incomplete_filter` 给 `GET /api/spares` 和 `GET /api/spares/export` 的 `incomplete` 参数（all / any / 单个字段），两边同一个条件。SQL 判空用 `lower(trim())`，只去空格（Python 的 strip 还去换行，极少见的纯换行值会显示「缺」但筛不出来）。前端 `SpareParts.vue` 的「资料：全部」下拉和 `.sp-missing` 标签。设备部件 ↔ 备件（`app/part_match.py`）：自检另报 `equipment_part.no_spare` / `no_model`（勾了 `no_spare` 的部件不报）和 `part.no_part`（`no_part_note` 有值不报）；异常列表 `GET /api/spares/issues?kind=` 和 `GET /api/spares/issues/kinds`（按 status / q 分组计数，`raw` 的 JSON 字段在 SQL 里 `as_string()` 取，SQLite / PG 都行），`POST /api/spares/issues/batch {ids|filter, action: resolve|reopen|note|unlink, note}`（`routers/spare_issues.py` 的 `_filtered` / `_apply`，单条 PATCH 也走 `_apply`；前端「选中当前筛选的全部」发 filter，勾选发 ids）。`POST /api/spares/{id}/unlink {note}`（spare.manage）去掉停用 / 异车间 / 不存在的适用设备、写 `no_part_note`、把这个备件的 no_part / equipment_mapping 异常写备注并关掉。problem 照旧存中文（指纹也按它算），显示时 `SpareIssues.vue` 的 `problemText` 按 `raw.object_type` + `raw.check_code` 取 `spare.alert.checks.<object_type>.<code>`（`missing_<字段>` 用 `missing_ref`，存储健康未知代码用 `health.other`），人工 / 导入的原样显示；搜索仍按存的中文匹配。
- 0033只解析明确的 `[PLC_CATALOG_META_V1]` 兼容协议及有效来源hash/kind，回填技术资料并迁移异常，保留原备注作追溯。`spareUi.visibleSpareNote` 在展示前逐语言去除内部尾部再作语言fallback；`noteWithMetadata` 在保存当前语言人工说明时保留该语言原suffix，其余语言原字符串不动（支持LF/CRLF、空人工说明）。不得在UI展示metadata JSON或通过普通备注编辑丢失来源。企业原始清单和私有提取文件不得并入公开源代码提交。
- 新UI为 `SpareIssues.vue`，主页面必须显式catalog/records/issues分支，避免第三tab落入流水页。自检完成才显示实际范围 / 时间，异常的“修改备件”操作编辑真实资料，不仅是备注。接口错误、audit的spare_issue与self_check及新字段名称都补三语；异常文案用 `spare.alert.*`，保留原 `spare.issue` 的领用字符串，避免命名冲突。
- **撤销 / 防覆盖**（`app/change_undo.py`、`routers/change_undo.py`）：`PATCH /api/spares/{id}`、`PATCH /api/equipment/{eid}/parts/{pid}` 可带 `expected`（只含要改的栏目的原值，不符 409），真的改了东西时响应头 `X-Change-Id`（同时记在 `audit_log.extra.change`）；`GET /api/undo/{spare|part}/{id}/{change}` 看会恢复成什么，`POST` 执行。前端：`spareChanges.js`（对比文字）、`ChangesDialog.vue`、`undo.js` + `UndoBar.vue`（在 `Layout.vue`）、`unsaved.js`、`changeMessages.js`（`guard.*`）。`GET /api/audit` 的 `q` 按编号 / 名称查备件和设备部件。SQLite 的 `FOR UPDATE` 不加锁，先检查再写的地方用 `change_undo.lock`。
- **异常的「问题出在哪里」**（`routers/spare_issue_explain.py`）：`GET /api/spares/issues/{id}/explain`（spare.view）按 `raw.object_type.check_code` 给出 part.no_part / equipment_mapping / missing_fields / duplicate、equipment_part.no_spare / no_model 的明细，其他类型 `other`；`present` = 按现在的资料问题还在不在。`POST /api/spares/issues/{id}/recheck`（spare.manage）只重查这一条，能单条重查的类型在 `spare_issue_service.SINGLE_CHECKS`，其他返回 400。`self_check` 和 `recheck` 共用 `_check_part` / `_check_equipment_part` / `_check_no_part`，改规则只改这里。`GET /api/spares/{id}/equipment-links` 列适用设备的状态；`PATCH /api/spares/{id}` 带 `drop_missing_equipment` 才删指向不存在设备的关联。前端 `SpareIssueExplain.vue` 展开才请求；`SpareForm` 的 `fixes` / `preset`、`EquipmentParts` 的 `focus` 用来标红和给建议值。

## 4. 必须遵守的规则（不变量）

1. **权限只走 `permissions.who(db, user)`**：`scope(perm)` / `has` / `team_ok` / `task_ok` / `dept_ok` / `teams_in` / `visible_team_ids`。范围有 dept（本车间）时不要再写 `scope == "all"` 这种判断，用 `team_ok` / `dept_ok`；「像管理员一样不受限」用 `scope in ("dept", "all")`。新功能要在 `GROUPS` 的对应组里加权限名和可选范围（`PERMS` 由它展开，页面也按它分组），在 `LEADER_PERMS` / `MEMBER_PERMS` 给默认值，**迁移里给已有角色补默认值**，看要不要进 `routers/roles.py` 的快捷档、依赖提示；前端 `roleMessages.js` 的 `perms` 里加三语名称（key 里的 `.` 换成 `_`；不用了的旧权限名留着，操作记录还要显示）。拆已有的权限时迁移要按旧值展开，映射写死在迁移里（例：0057），`normalize` 会把缺的键当成最小范围。前端用 `auth.can(perm)` / `auth.scope(perm)` / `auth.teamOk(perm, teamId)` / `auth.deptOk(perm)` / `auth.wide(perm)` 控制显示，但后端必须再校验。**只给系统管理员的功能**（系统设置、AI 定期报表、看所有人的 AI 问答记录、系统级异常、车间管理……）不是可分配的角色权限，用 `security.require_admin` 或 `who.is_admin`，不加进 `PERMS`（2026-12-04 以前就是这样，二十多处）。
2. **所有修改写留痕**：`audit.log()` / `audit.log_changes()`。`audit_log` 由数据库触发器禁止 UPDATE / DELETE。系统自动的操作 `user_id=None`。留痕里不记密码、API Key。
3. **改了 `models.py` 必须写迁移**（`backend/migrations/versions/00NN_*.py`，revision 用四位数字串 `"0017"`，down_revision 指上一个）。新增非空列给 `server_default`；布尔用 `sa.true()/sa.false()`；SQLite 改表用 `op.batch_alter_table`。`tests/test_migrations.py` 会比对模型和迁移。
4. **三语**：
   - 用户输入的业务文字（任务、项目名、设备……）存三列 + `source_lang`，走翻译队列补齐；只填一种语言是正常的。
   - 名称类（班组、角色、系统名称）保存时 `translation_service.fill_names` 当场补。
   - 塞语一律拉丁字母。
   - 界面文案在 `i18n.js`，**zh / sr / en 三块都要加**。
   - 用户可能看到的服务器错误，在 `apiErrors.js` 加正则 → 三语提示。
5. **时间**：库里存 UTC（`DateTime(timezone=True)`），SQLite 读出来没有时区要按 UTC 补；排班计算用工厂本地 naive 时间（`local_now()`、`shift_window`）；给前端的本地时间要带时区。
6. **排班引擎保持纯函数**，数据库读取放 `schedule_service.py`。成员默认出勤用 `team_entry` / `worker_entry`，不要用 `shift_of`。
7. **调模型只在三处**：翻译 `translator.py`、AI 分析 `analysis.call_model`、AI 问答 `assistant._post`（地址 / Key 从 `llm_config.current()`，模型和思考参数从它的 `.use(功能)`，功能清单 `llm_config.FEATURES`，客户端 `translation_service.client_factory()`）；别处要用模型先问用户。**翻译只经过 `translator.py`**；业务代码调 `translation_service.enqueue*`，不要在请求里同步调接口（名称类和 `/api/translate` 除外）。单进程部署（进程内锁）。
8. **API Key / 密钥不进代码和仓库**：.env 的 `DEEPSEEK_API_KEY`，或页面设置里加密存库（`secretbox`，用 SECRET_KEY 派生）。
9. **Windows 脚本**：`.ps1` 必须 **UTF-8 带 BOM + CRLF**，只用 PowerShell 5.1 语法；传给外部程序的参数里不要带双引号；调外部程序时局部 `$ErrorActionPreference='Continue'` 只看 `$LASTEXITCODE`（用 `Invoke-Native`）；icacls 用 SID；`alembic.ini` 必须纯 ASCII。改了脚本提示、步骤或网页菜单名，**同步改三份部署指南**。
10. **页面不能跳**：用户很在意点击后布局跳动。
    - 弹窗 / 抽屉 / 确认框的 body 宽度补偿已在 `style.css` 处理，加了 `scrollbar-gutter: stable`。
    - 会出现 / 消失的提示文字要**预留位置**（min-height），不要用 v-if 让下面的按钮移动。
    - 组件根元素 class 名要独特，避免被父组件 scoped 样式命中。
11. **表格和工具栏的写法**（2026-11-25 统一）：
    - 表格「操作」列一律用 `components/RowActions.vue`（items = [{label, type, onClick}]，删除放最后），列宽用 `rowActions.useActionsWidth(() => [所有可能的按钮文字])` 算（按当前语言量文字宽度，塞语最长也不换行；手机上只算直接显示的那几个）。标题都是「操作」、`fixed="right"`。
    - 普通列宽度用 `rowActions.colWidth(表头, 可能的内容)`（表头、内容取宽的，按当前语言量），标签一排用 `tagsWidth`；操作按钮多、页面放不下时给 `RowActions` 传 `max`，后面的收进「⋯」（账号管理页的做法）。
    - 手机上 `.toolbar` 的直接子元素由 `style.css` 统一排：输入框 / 下拉框整行，按钮两个一排等宽。新页面的工具栏按钮直接放在 `.toolbar` 下面就行。
    - 能点开的列表 / 格子加 `v-rove`，弹窗加 `data-enter`，确认框用 `confirm.js` 的 `confirmBox`（`keyboard.js`，规则见 RULES.md「键盘操作」，做法见 [KEYBOARD_GUIDE.md](KEYBOARD_GUIDE.md)）。
    - 列表里一部分行有勾选框时，其他行也要留同样宽的位置（首页交接班的 `.pick`）。
    - 手机上表格单元格里的班次用 `<ShiftTag short>`。
    - 检查脚本思路：Playwright 逐页打开，找单元格里按钮 `top` 不同（换行）、`scrollWidth > clientWidth`（溢出）、同一列表卡片 `left` 不同；中文和塞语、电脑和手机各跑一遍。
12. **离线**：新的「手机上常用的写操作」要考虑走发件箱（`stores/outbox.js`，带 `client_id` 或 `expect` 防重复 / 防覆盖）。发件箱先写 IndexedDB，最多等 4 秒；超时返回 `null`，同一个 `entry.key` 共用一次后台同步，服务器拒绝留在条目的 `error` 中。可缓存的 `GET /api/*` 平时最多等网络 5 秒再查缓存；网络失败后的 60 秒内，有缓存就先返回（`X-From-Cache`），同时后台更新。网络恢复时 SW 发 `API_ONLINE`，页面原地刷新数据并同步发件箱。

**AI 报告存储（迁移 0026）**：`ai_reports.report_json` 保存校验并还原人名后的结构化内容，同时生成 `report_md`。旧记录的 JSON 列为空，前端继续显示 Markdown。HTML 由 `app/analysis_html.py` 根据统计快照生成，全部文本转义，无外部资源或脚本。每日总任务工时每条任务计一次，人员明细为每位参与者计入完整时长。

**HTML 报告区块**：`app/analysis_html.py` 的 `SECTIONS` 将区块 ID 映射到独立渲染函数。默认按注册顺序渲染全部区块：`kpi`、`daily_chart`、`people_chart`、`team_chart`、`kind_chart`、`ai_points`（含摘要）、`attention`、`recommendations`、`limitations`、`people_table`、`team_table`。接口可用 `?sections=kpi,ai_points,team_table` 按指定顺序选取区块，忽略未知 ID；空值只显示标题和页脚。该参数也适用于下载。

## 5. 加一个功能的标准步骤

1. `models.py` 加表 / 列 → 写迁移 → `schemas.py` 加入出模型。
2. 业务逻辑放 `app/xxx_service.py`，路由放 `app/routers/xxx.py`，在 `main.py` 注册（`app.include_router`）。
3. 权限：`PERMS` + 默认值 + 迁移补默认值 + 前端权限名称。
4. 留痕：每个写操作 `audit.log` / `log_changes`；新的 entity / action / field 在 `frontend/src/auditMessages.js` 补三语（`tests/test_audit_translations.py` 会查），并加到 `Audit.vue` 的 `ENTITIES`；能打开的对象在 `audit_read.labels` / `target` 里加名称和去处。
5. 有用户输入的文字 → 三语列 + 翻译队列（参考 `translate_equipment` / `translate_project`，队列项是元组 `("kind", id)`，在 `_work()` 里分发，`retry_pending` 里补定时重试）。
6. 前端：`views/Xxx.vue`、`router.js` 加路由（`meta.admin` / `meta.perm`）、`Layout.vue` 加菜单（几个页面合成一组标签：子路由 + `PageTabs.vue`，照 `People.vue`、`Accounts.vue`，`meta.tab` = 所在标签，`meta.back` = 没权限时退回哪里）、`i18n.js` 三语、`apiErrors.js` 错误提示。
7. 测试：`backend/tests/test_xxx.py`。
8. 跑测试、`npm run build`、用 Playwright 在浏览器里点一遍（检查有没有跳动、控制台有没有报错）。
9. 在 [changelog/](changelog/README.md) 新建一个小文件记下这次修改（做了什么、关键文件 / 接口、迁移号、坑）；规则变了改 CLAUDE.md 对应段落（只写现在的规则）。用户可见的变化同步到 [USER_MANUAL.md](USER_MANUAL.md)。改了排班 / 出勤判定，在 [SCHEDULE_SCENARIOS.md](SCHEDULE_SCENARIOS.md) 加场景。

## 6. 运行与测试

**CI**（`.github/workflows/ci.yml`）：每个 PR 和推到 master 时跑，最后的「CI 通过」汇总本工作流的结果（采集端、安卓、Windows 安装是另外的工作流，改到时才跑，合并前另看）；PR 只改文档时跳过测试（`SCHEDULE_SCENARIOS.md` 除外）——后端测试（SQLite、PostgreSQL 16 各一遍，都是 4 个进程并行）、前端构建、Windows 脚本格式（`scripts/check_ps1.py`：.ps1 要 UTF-8 BOM + CRLF，alembic.ini 纯 ASCII）。PowerShell 5.1 语法在 windows-latest 上查；改了部署脚本、`requirements.txt` 或服务启动入口还会跑「Windows 安装和更新」实测（`windows-update.yml`，约 20 分钟）。`audit.yml` 每周一查依赖漏洞，只提醒。

**测试可以并行跑**：`conftest.py` 在每个测试文件开始前把库还原成初始状态（示例班组、admin 和班长已登录），文件之间互不影响，同一个文件里的用例仍共用一个库、按顺序跑。程序里新加「照着数据库内容」的进程内缓存时，要在 `conftest.py` 的 `reset()` 里一起清。PostgreSQL 上每个进程另建自己的库（`wrtest_随机名`，跑完删掉；中途被强行结束会留下，可以手工删），账号要有建库权限，给的库本身不动。

```bash
# 后端
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
.venv/bin/uvicorn app.main:app --reload --port 8000
.venv/bin/python -m pytest -q                      # SQLite，全部测试
.venv/bin/python -m pytest -q -n 4 --dist loadfile  # 同上，4 个进程并行，快得多（CI 用这个）

# 在 PostgreSQL 上跑全部测试（账号要有建库权限，会自动另建库）
TEST_DATABASE_URL=postgresql+psycopg://user:pw@127.0.0.1:5432/wrtest \
TEST_PG_URL=postgresql+psycopg://user:pw@127.0.0.1:5432/wrmig \
.venv/bin/python -m pytest -q

# 新迁移
.venv/bin/python -m alembic revision --autogenerate -m "说明"   # 生成后人工检查

# 前端
cd frontend
npm install
npm run dev      # http://localhost:5173，/api 代理到 8000
npm run build    # 输出到 backend/static
```

- 测试环境变量在 `tests/conftest.py`：临时 SQLite、`ADMIN_PASSWORD=admin123`、不启动调度器、默认不翻译。
- **排班场景测试** `tests/test_scenarios.py`：读 `docs/SCHEDULE_SCENARIOS.md` 的设置和表格，不用数据库，直接调 `Schedule` / `attendance_service.resolve` / `schedule_service.vote_member_shifts`。失败信息写明哪一行、表里写的、系统算出的和「为什么？」的依据。
- 翻译测试用 `tests/test_translation.py` 的 `fake` fixture（假 DeepSeek，给每种语言加前缀）。
- 时间相关的测试：monkeypatch 路由模块里的 `local_now`（例如 `app.routers.duty.local_now`）。
- 示例账号：`admin` / `.env` 的 `ADMIN_PASSWORD`；`t1_leader1`…`t4_leader1`、`day_leader1`…`day_leader3`，密码同用户名——**只在 `SEED_DEMO=true` 时建**（`seed.seed_demo`；测试的 conftest 打开）。正式安装只有管理员、默认车间、班次时间、内置角色，没有班组；没有班组时首页交接班显示「先添加班组」，不调 `/api/board`。
- 测试真实翻译：用占位 Key 启动（`DEEPSEEK_API_KEY=sk-placeholder`）时，开发环境的出站代理会替换成真 Key（只限这个开发环境）。

## 7. 主要接口一览（前缀 `/api`）

发件箱重发使用 X-Department 和 X-Pinned-Department=1，get_dept 在不可用或回退到其他车间时拒绝。按会话及车间区分 API 缓存。frontend 下运行 node scripts/test-draft-scope.cjs。

| 领域 | 接口 |
|---|---|
| WinCC 部件库 | `/wincc/parts` 列表、新建、按 uid 改删，`/images/{sha256}`、`/{uid}/versions`、`/{uid}/restore`、`/import`。权限同画面，写操作只留定义大小和图片数等摘要。画面 type = `part_` + 12 位小写字母数字，缺失保留占位。格式见 [WINCC_DESIGN.md §4.1](WINCC_DESIGN.md)。 |
| WinCC 画面 | `/wincc/screens` 下批量导入 `POST /import`（预览不写库）、排序 `PUT /order`、现场核对 `GET /checks` 和 `PUT /{id}/checks`。读和整页一样（`wincc.view` 或 `wincc.edit`），写和预览要 `wincc.edit`。见 [接口表](WINCC_DESIGN.md#4-网页接口-apiwincc) |
| 车间 | `GET /departments`（导航页，不需要登录，含此刻在班班组、`default_fault_category`）、`POST/PUT/DELETE /departments/{id}`（系统管理员；`default_fault_category` 不传 = 不改，null = 清空） |
| 登录 | `POST /auth/login`（表单）、`GET /auth/teams?department_id=`、`GET /auth/teams/{id}/people`、`POST /auth/pin`、`GET/PATCH /auth/me`（还没改默认密码时也能 PATCH，第一次登录存登录页的语言）、`POST /auth/change-password`、`GET /auth/login-hint`（不用登录：`{default_password}`，关了是 null） |
| 任务 | `GET/POST /tasks`、`GET/PATCH /tasks/{id}`、`PUT /tasks/{id}/devices`（`{devices: [{equipment_id, result?, part_id?, fault_category?}]}`，只填已关联设备的结果，权限 = 能开始 / 完成或修改）、`POST /tasks/{id}/status`（可带 `end_at`：完成时的结束时间）、`POST /tasks/{id}/pause`（`{action: pause|resume, end_at?}`，今天先到这 / 取消暂停）、`POST /tasks/{id}/continue`（`{end_at?, team_id?}`，接着干：kind=continue 的移交，返回新段）、`POST /tasks/{id}/attachments`、`DELETE /attachments/{id}`、`GET /files/{id}/{thumb\|view\|original}?t=`、`GET /tasks/{id}/history`、`GET /tasks/{id}/segments`（与任务详情共用可见性规则；返回按顺序排列的 `segments`，含班次、班组、带队人、参与人、起止时间、时长 `hours`、`person_hours`、`workers`（每人 `periods` / `hours`，`periods` 为空 = 整段）、`can_edit` 和状态，以及 `total_hours` / `total_person_hours`）、`PUT /tasks/{id}/segment`（`SegmentEdit`：起止时间、带队人、参与人员、`periods` {员工 id: [{start_at, end_at|null}]}；已移交 / 已完成要 `task.edit_done`；返回同 GET）、`GET /assignable`（预订可传 `at` / `team_id`；返回 `team_id` = 任务会放进的班组）；`GET /tasks/plan-preview?at=&team_id=`（省略班组则预览当时在班的主班组）；`TaskCreate` / `TaskUpdate` 增 `planned_at`、`lead_minutes`、`plan_auto`，PATCH 显式传 `planned_at: null` 取消预订 |
| 安卓 App | `GET /api/app-info`（不用登录：服务器上 App 的版本）、`GET /api/discover`（不用登录：局域网发现，返回系统标识、三语名称和协议版本；只对 `https://localhost` 和 `http://localhost` 允许跨域）、`GET /app.apk`（安装包，Caddy 80 端口也转到这里） |
| 交接班 | `GET /board`（含 `projects` = 本班「当班自己加小项目」的项目卡片；`BoardOut.planned` 为还没到显示时间的预订和计划子项目，最多 50 条）、`GET /handover/default?team_id=&task_ids=`（重复传 `task_ids`；`segment_end_default` 为选中进行中各段默认结束时间中最晚的一个，无进行中任务时为 null）、`POST /handover`（可选批量 `end_at`）、`POST /tasks/{id}/discard`、`GET /overdue`、`GET /duty?which=current\|next`（`DutyOut.planned_count` 为下一班未到显示时间的预订和计划子项目数） |
| 翻译 | `PUT /tasks/{id}/translation`、`POST /tasks/{id}/retranslate`、`POST /translate`、`GET /translation/status`、`POST /translation/retry-failed`、术语表 `/glossary*` |
| 译文表 | 管理员 `GET /translations?q=&state=&page=&size=`、`PUT /translations/{id}`、`POST /translations/retry`；画面用到的那部分 `GET /wincc/texts`（能看的人）、`PUT /wincc/texts/{id}`、`POST /wincc/texts/retry`（能改画面的人） |
| 排班 | `GET /shifts/now`、`GET /shifts/calendar`、`GET /shifts/coverage`、`GET/PUT /shifts/config`（班次时间）、`/teams`（增删改）、`/team-shifts`（调班、`/swap` 互换、`/unaffected` 不受调班影响的人、`POST /team-shifts/preview` 传调班或互换原请求、`POST /team-shifts/confirm` 传 `{change, revision}`，过期返回 409。`routers/team_preview.py` 重建候选成员推算，在确认事务内重新计算并调用原写入路径）、`/holidays/{day}` |
| 为什么？ | `GET /explain/worker/{id}?day=`、`GET /explain/team/{id}?day=`：`{day, result, steps[]}`（权限 `schedule.why`，迁移 0021 给已有角色按以前的规则补默认值；按目标的班组判断范围，没有班组的人按车间；成员默认 403）。前端每一步的「去修改」链接（`WhyPanel.vue` 的 `link()`）靠页面 query 打开弹窗：`/attendance?worker=&day=`、`/attendance?team=&month=`、`/schedule?tab=teams&team=`、`/schedule?tab=calendar&shift=班组&day=`、`/schedule?tab=holidays`、`/workers?schedule=员工`；打开后 `router.replace` 去掉 query |
| 删除员工 / 账号 | `DELETE /workers/{id}`（连同账号、排班记录）、`DELETE /users/{id}`（只限管理员账号）：`app/usage.py` 按所有指向 workers.id / users.id 的外键 + 巡查 JSON 里的人数引用，用过（或登录过）→ 409 `worker in use: 表名,…`，前端 `apiErrors.js` 的 `REFS` 翻成「出勤记录、任务」这种说法 |
| 系统更新 | `GET /system-update`（系统管理员）：`{current, status, pending, stuck, windows, token}`；`PUT /system-update/token` `{token}`（空 = 清除；验证不过 400、连不上 502）→ `{set, source, hint, expires}`；`POST /system-update/check` → `{latest, newer, commits}`（连不上 GitHub 502）；`POST /system-update` `{sha, password}` → 202 `{id}`，密码不对 400，不是 master 最新 / 正在更新或恢复 / 不是 Windows / 任务不存在 409；`GET /system-update/history` 更新记录（新的在前，`commits` 为 null = 还没取到）、`POST /system-update/history/{id}/commits` 重新获取。步骤名（`Set-UpdateStep`）和 `i18n.js` 的 `updSteps` 要一致，`tests/test_system_update.py` 会查 |
| 访问地址 | `GET/PUT /server-address`（管理员）：`{hosts, pending, stuck, candidates, status, windows}`（`stuck` = 提交 30 秒后计划任务还没启动）；PUT 校验格式（同 set-address.ps1）→ 写 `data\site-hosts-request.txt` → `schtasks /Run /TN WorkRecordSetAddress`（`common.ps1` 的 `Register-AddressTask`，install / update 注册）；不是 Windows / 任务不存在 409 |
| 出勤 | `GET/PUT /attendance`、`PUT /attendance/batch`、`POST /attendance/swap`、`GET /attendance/template?month=&team_id=`（出勤月表，`app/attendance_sheet.py` 的 `write_month`，导出 Excel 的出勤也用它）、`POST /attendance/import`（multipart `file` + `month=YYYY-MM`；有「Sap No.」列的是工厂月表，走 `_import_sheet`（日期优先取日期行 → Year / Month → `month`，`_sheet_dates`），否则按老模板；`ImportOut` 多 `month / people / days / cleared`）、`GET /workers/{id}/day`、`/overtime` |
| 员工 / 账号 | `/workers`（增改、Excel 导入导出、自定义列、头像、`/{id}/schedule`、`/{id}/account`、`/accounts/open-all`）、`/users`、`/roles`（`PATCH` 只提交改动 + `revision`；`PUT` 已停用；`/perms` 权限定义，`/presets` 快捷档） |
| 项目 / 巡查 | `/projects`（`/subs`、`/subs/{id}/assign`、`/people`）、`/inspections`（`/preview`、`/{id}/run-now`、`/{id}/runs`） |
| 设备 | `/equipment`、`/equipment/export/xlsx`、`/equipment/import/xlsx`（部件按录入语言合并，只新增）；`GET/POST /equipment/{id}/parts`、`PATCH/DELETE /equipment/{id}/parts/{part_id}`、`POST/DELETE/GET /equipment/{id}/parts/{part_id}/photo`（一张图片，压到长边 1600，GET 用签名 `part_photo_token`）、`PUT /equipment/{id}/parts/order`（完整部件 ID 顺序）、`POST /equipment/{id}/parts/copy`（`{equipment_id}` 为来源，复制在用部件，连同 `model`、`manufacturer`、`no_spare` 和图片路径）。部件 `PartOut.spares` = 型号 + 厂家一样的备件（`app/part_match.py`，只给能看备件的人），没图片时 `photo_url` 用备件的（`photo_from_spare`）。写权限同设备管理。 |
| 飞书机器人 | `/feishu/bots`（系统管理员）：GET 列表、POST 新建、`PUT/DELETE /{id}`（id 0 = 共用机器人）、`POST /{id}/test`；带 `rev` 防止互相覆盖，与 `/wincc/bots` 共用一个。每种消息发给谁只在 `app/feishu.py` 一处算 |
| 导出 / 分析 | `GET /export/tasks`、`/analysis`（报告带 `kind` = manual / daily / weekly / monthly 和 `feishu_status`；`GET/PUT /schedule` 定期报表开关和「隐去人名」、`PUT /feishu` 机器人地址 / 密钥、`POST /feishu/test`、`POST /{id}/feishu` 重发，都只给系统管理员；`/{id}` 返回 `has_html`，`/{id}/retry`，`GET /{id}/html` 按原报告权限返回 HTML，可传逗号分隔的 `sections`，`?download=1` 下载并写导出日志；未完成或历史 Markdown 报告返回 409） |
| AI 问答 | `POST /assistant/ask`（`{question, lang, history}`）、`GET /assistant/history?all_users&only_bad`、`POST /assistant/{id}/proposal`（`{accept}`：确认 / 取消 AI 提出的改动，只有提问的人能点）、`POST /assistant/{id}/rating` |
| 网络拓扑 | `GET/PUT /topology`（PUT `{base_version, data, template?}`，不是最新版 409）、`POST /topology/cable-numbers/preview`（topology.edit，传 `{data, naming}`，naming 为 null 时沿用台账规则并补默认词。只算草稿，按 _id 返回 links / checks，can_apply 为真才可应用，保存仍走 PUT）、`GET /topology/template`、`GET /topology/versions[/{v}]` |
| 导入导出授权 | `POST /transfers` `{kind}` → 204：在浏览器里生成或读取文件之前先调，核对权限并写操作记录；种类和所需权限在 `routers/transfers.py`。新的导入导出入口都要接上 |
| 监控视频拓扑 | `GET/PUT /camera-topology`（带版本号，不是最新版 409；`separate` = 导入 / 恢复单独留一条历史）、`GET /camera-topology/versions[/{v}]`、`POST /camera-topology/translate`、`PUT/GET /camera-topology/photos/{id}`（GET 用签名地址） |
| 设备资料 | `GET/POST /equipment/{id}/docs`（multipart：file、title、kind）、`GET /equipment/docs/{doc_id}/file`、`DELETE /equipment/docs/{doc_id}`；译文 `GET/POST /equipment/docs/{doc_id}/translation`（PDF）、`POST /equipment/docs/{doc_id}/texts`（CAD），`preview` / `file` 加 `?lang=en|sr` 取译文文件 |
| 推荐人员 | `GET /dispatch/recommend?task_id|team_id&team_chosen&shift_date&shift_kind&equipment_id&part_id&kind&text` |
| 班次日志 | `GET/POST /tasks/{id}/logs`、`DELETE /task-logs/{id}` |
| 设备统计 | `GET /equipment-stats?start&end`、`GET /equipment-stats/{id}/timeline`、`GET /equipment-stats/{id}/breakdown`（按部件统计和故障类别次数）、`GET /equipment-stats/xlsx` |
| 报警 | `GET /alerts`（管理员：备份失败 / 太久没备份 / 磁盘快满，`app/alerts.py`）；服务停了由 `deploy/windows/watchdog.ps1` 检查 |
| 设置 | `GET/PUT /settings`（警示阈值）、`/branding`、`GET /branding/menu`、`PUT /branding/menu/{key}`（当前车间的顶部菜单，`menu.manage`）、`/settings/llm`（AI 接口；`PUT /settings/llm/external-qa`；所有聊天请求先过 `app/outbound.py` 脱敏，新加调模型的地方也要过，含 `/test`、`/models`）、`/users/default-password`（`{password, show_on_login}`）、`/storage`（`/check`、`/backup-now`、`/archive-now`、`GET/POST /restore`：列备份 + 上次恢复结果；POST 要 `{file, password}`，重新校验管理员密码，只认备份位置 `db` 里的 `workrecord-YYYYMMDD-HHMM.dump` → 写 `data\restore-request.json` → `schtasks /Run /TN WorkRecordRestore`（`common.ps1` 的 `Register-RestoreTask`，install / update 注册）；`restore.ps1` 把进度和结果写进 `data\restore-status.json`，程序启动时和查状态时 `restore_service.audit_finished` 补一条 `restore` 操作记录（恢复会把 audit_log 也换成备份里的））、`/audit` |

人员状态接口 `GET /duty`：`DutyWorker.tasks` 为人员在本卡片班次及适用的加班／跨班出勤班次中的可见未完成任务（最多 5 条）。有进行中的任务为 `busy`，只有未开始的任务为 `assigned`，没有为 `idle`。`off_hours` 等出勤状态优先。`leftover_count` 是早于最早在上班次的可见未完成任务总数，`leftover` 返回其中最多 5 条。未来班次及在上班次之间的其他班次忽略。`DutyCounts` 增加 `assigned` 和 `managers_assigned`，员工和管理人员各自的在岗人数均为忙碌、已安排、空闲之和。

准确的参数以 `backend/app/routers/*.py` 为准（FastAPI 自动文档：开发时 `http://localhost:8000/docs`）。

## 8. 后台任务（APScheduler，`translation_service.start_scheduler`）

| 任务 | 频率 |
|---|---|
| 翻译重试（任务、项目、设备、部件） | 每 2 分钟 |
| 定期巡查派发 | 每分钟 |
| 自动预订激活（`task_plan_service.activate_due`）：按最新排班重新归属主班组、清除 `plan_auto`，系统留痕 `auto_update` | 每分钟 |
| 项目子项目下班后自动移交；「当班自己加小项目」的空项目下班 30 分钟后关闭为「本班无」 | 每分钟 |
| 员工班组变更到日子生效（`_sync_workers`） | 每分钟 |
| 原图归档 | 每天 02:50 |
| 数据库备份 | Windows 计划任务每天 03:40（`backup.ps1`，不在程序里） |
| 从备份恢复 | `restore.ps1`（网页触发：计划任务 `WorkRecordRestore` 以 SYSTEM 跑 `-FromFile`）：先跑 backup.ps1 做安全备份（失败就不恢复）→ 暂停看门狗、停服务 → `ALTER SCHEMA public RENAME TO public_before_restore; CREATE SCHEMA public` → `pg_restore --single-transaction --exit-on-error --no-owner` → 成功删旧 schema / 失败改名回来 → robocopy 照片（只补不删）→ 启动服务、`Wait-Health`、开看门狗。`-NewServer` 另外恢复 caddy-pki 和 `.env` 里的 SECRET_KEY（不覆盖 DATABASE_URL）。留下 `public_before_restore`（上次中途断了）时拒绝继续，不能自动删 |
| 更新 | `update.ps1`（网页触发：计划任务 `WorkRecordUpdate` 跑 `-FromFile`）：下载 → 在新目录构建 → 备份 → 停服务 → `backup.ps1 -DbOnly` → 替换 → 迁移 → `Wait-Health`；停服务后出错放回 `app-previous`，迁移号变了再用 `restore.ps1` 恢复。外层是已安装的旧脚本、内层是新下载的脚本，两边只靠环境变量 `WORKRECORD_UPDATE_WEB` 和 `update-status.json` 配合，改这个约定要考虑旧版本。CI 实测：`scripts/test_windows_update.ps1` |
| 看门狗 | Windows 计划任务每 5 分钟（`watchdog.ps1`，`WorkRecordWatchdog`）：PostgreSQL 和两个服务停了先启动再报警（启动不了时 `Get-DbCause` / `Get-AppCause` / `Get-CaddyCause` 查可能原因写进报警，新的常见原因加到这三个函数里；报警文字一律 `T '中' '塞' '英'`，语言来自 `data\watchdog-lang.txt`，网页「存储与备份」里设，`storage_service.alert_lang`）、`/api/health` 不通、备份失败 / 超过 26 小时、磁盘少于 5 GB 或 10%；服务器弹窗（msg.exe）+ 事件日志 + `logs\watchdog.log`，同一问题 60 分钟一次。阈值和 `app/alerts.py` 一致。update.ps1 先 `Disable-Watchdog`、最后 `Register-Watchdog` |

## 9. 常见坑（都踩过）

- 新增返回任务内容的接口时，必须用 `task_service.visible` 按当前用户的权限过滤任务。

- **塞语文字最长，最容易排乱**（2026-11-28 整理过一轮）：新按钮、新弹窗要用塞语在电脑（1400 宽）和手机（iPhone 13）上看一遍。通用的已经在 `style.css`：工具栏用 gap、按钮不要再加 margin-left；按钮式单选会折行（已处理边框）；表单里的说明文字用 `.muted` / `<small>`（正常行高）；手机上弹窗标签自动放在上面。显示人名用 `$pn(name)`（自带管理员跟着语言显示）。截图脚本思路：先 `PATCH /api/auth/me {lang:'sr'}` 改账号语言（光改 localStorage 会被账号语言覆盖）

- **和「现在几点」有关的逻辑，只挑几个时间点测会漏**：自定义时间段 06:00-11:00 的人，夜班 04:00 被首页算成在岗空闲（2026-11-27 用户发现），因为测试只看了白天几个点。现在 `tests/test_member_shifts.py::test_on_duty_iff_in_hours_all_day` 把各种写法（跨午夜、23:00 以后开始、两段、提前开始……）在两天里每半小时查一遍「算在岗 ⇔ 真的在时间段里，最多出现一次」。改首页在岗 / 能分配 / 自定义时间段时，新写法加进 `PATTERNS`；新的「按时间判断」的功能也照这样写一个全天扫描的测试。另外，测试里用 `local_now()` 真实时间的（例如 `test_home.py` 的搭班）要让断言在一天任何时候都成立，晚上跑失败过


- **夏令时（Europe/Belgrade）**：班次时间都是本地 naive datetime，**两个本地时间相减是钟面差**，3-29 那夜少 1 小时、10-25 那夜多 1 小时（Python 里两个带同一个 ZoneInfo 的时间相减也是钟面差）。算时长一律用 UTC 时间相减或 `schedule_service.local_hours`。以前导出工时和加班时长就这样算错过（2026-11-26 修好，`tests/test_dst.py`）

- **Windows 上 venv 的 `Scripts\python.exe` 是转接程序**，会再启动一个基础 Python。WinSW 停服务时只结束了转接程序，真正的进程留下来占着 8000 端口，服务就一直报 10048 启动不了（2026-11-25 用户实际遇到）。现在服务直接用基础 Python 运行 `backend/run_server.py`（它把 `.venv` 的包加进来再启动 uvicorn），配置由 `common.ps1` 的 `Get-AppServiceXml` 生成，install / update 都用它；另外 `Stop-AppServices`、`Start-AppServices`、看门狗会结束占着 8000 端口的残留 Python（`Stop-StaleApp`；看门狗用 `Test-FromService` 看进程往上几层是不是 `WorkRecordApp.exe`）

- 中文 Windows 默认 GBK：`.env` 按 UTF-8 读、服务设 `PYTHONUTF8=1`、`alembic.ini` 纯 ASCII、PowerShell 读 txt 要 `-Encoding UTF8`。
- vue-i18n 消息里的反斜杠会被吃掉一个，路径示例尽量别放在 i18n 文案里。
- Element Plus 弹窗会给 body 减滚动条宽度，和 `scrollbar-gutter` 叠加会跳——已在 `style.css` 统一处理，新类型的浮层要检查。
- 父组件 scoped 样式会命中子组件根元素（头像被压扁事件）。
- exifr lite 的 `pick` 有 bug，要按段（ifd0 / exif）指定。
- `deepseek-flash` 默认开思考，翻译要带 `thinking: disabled`。
- SQLite 读出的 datetime 没有时区（存的是 UTC）。
- PG 测试库必须是空的，否则大量失败（不是代码问题）。
- 非主班组「休息」但成员被单独安排上班的情况，见 3.1 的 `member_fn`。
- 多个车间的班组名可能相同（各车间都有「1班」）：按名字找班组时（Excel 导入）只在当前车间里找。
- Service Worker 的离线缓存按网址存，不看 `X-Department` 头：能切换车间的人离线时看到的是最后一次联网时那个网址的数据。
- `tests/test_inspections.py::test_due_creates_task_and_advances` 在工厂时间 08:00～08:05 之间跑会失败（测试把巡查定在每天 08:00，「5 分钟前到期」跨过了下一次），换个时间再跑就好，不是代码问题。

### 首页折叠与巡检模板补充（2026-12-07）

- 首页栏目折叠仅改变展示，保留内容DOM、勾选及弹窗状态；本机按账号和车间隔离保存。上个班完成按所查看班次的前一时间班次，半开区间筛完成时刻，并逐项应用既有任务/项目可见权限。
- 巡检 ten_day 按工厂本地每月1、11、21日和at_time触发，start_date仍是最早派发日期，不按10天滚动。open_items允许可选sub_items，每次派发复制固定项；空列表保持空文件夹，编辑不回写历史派发项目。
- 迁移0034增加other_electrician内置角色，仅在不存在时复制当前member权限/登录设置。迁移0062把它转成普通自定义角色（`is_builtin=false`），全新安装（没有账号和员工）直接去掉，启动时不再补。
