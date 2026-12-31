# 工作记录系统（交接班 / 工作安排）

选矿厂内网使用的工作记录与早班会交接系统，全厂多个车间共用一套。中文 / 塞尔维亚语（拉丁字母）/ 英语三语。

## 先读这里

本文件只放**最要紧的规则和摘要**。细节在：

| 文档 | 内容 |
|---|---|
| [docs/RULES.md](docs/RULES.md) | **各领域现在的完整规则**（排班、出勤、权限、任务、项目巡查设备、备件、AI、部署……）。**改哪个领域之前先读对应一节** |
| [docs/AI_GUIDE.md](docs/AI_GUIDE.md) | 代码结构、领域模型、**不变量（必须遵守）**、加功能步骤、运行与测试、接口一览、常见坑 |
| [docs/KEYBOARD_GUIDE.md](docs/KEYBOARD_GUIDE.md) | **新页面怎么适配键盘操作**：加什么、不要做什么、检查清单 |
| [docs/SCHEDULE_SCENARIOS.md](docs/SCHEDULE_SCENARIOS.md) | 排班场景表，**同时是测试**（`tests/test_scenarios.py`） |
| [docs/USER_MANUAL.md](docs/USER_MANUAL.md) | 使用说明书（按角色），另有 `USER_MANUAL.sr.md` / `.en.md`，章节一一对应 |
| [docs/changelog/](docs/changelog/README.md) | 修改记录，每次修改一个小文件（2026-12-29 起） |
| [docs/CHANGELOG.md](docs/CHANGELOG.md) | 更早的历史：最初需求、每一轮修改的经过和当时的决定、踩过的坑。只读，不再往里加 |
| [docs/SPARE_PARTS_DESIGN.md](docs/SPARE_PARTS_DESIGN.md) | 备件模块设计 |
| [docs/WINCC_DESIGN.md](docs/WINCC_DESIGN.md) | WinCC 监控：组成、UDP 协议、存储、接口（采集端说明在 `collector/README.md`） |
| [docs/LEARNING_DESIGN.md](docs/LEARNING_DESIGN.md) | 从现场数据里学习：四步路线、第一步方案：测点关联设备、故障快照（都已做，等现场试点）；第二步维修经验卡（已做）见 [docs/EXPERIENCE_DESIGN.md](docs/EXPERIENCE_DESIGN.md) |
| [docs/COMPANY_DESIGN.md](docs/COMPANY_DESIGN.md) | 扩展到公司级（多厂）：「本厂」权限、数据归属、各厂设置、跨厂确认、分步顺序（第 1 步「数据归属」已做） |
| `deploy/windows/README*.md` | 三语部署指南（面向初学者） |

**改完东西要同步的地方：**
- 每次修改在 `docs/changelog/` **新建一个小文件**（`YYYY-MM-DD-简短说明.md`：做了什么、关键文件 / 迁移号、坑）。**不要再往 `docs/CHANGELOG.md` 里加**：几个对话同时加在末尾，合并时必冲突（用户 2026-12-29）
- 规则变了 → 改 `docs/RULES.md` 对应段落（写现在是什么，不写经过）；是下面「必须记住」里的，这里也改
- 用户能看到的功能、菜单名变了 → 三份说明书（按钮名照 `i18n.js` 的 sr / en 写；班长 = Šef smene / Team leader，带队人 = Vođa ekipe / Lead）。**说明书里不写 AI 工作量分析、AI 定期报表、AI 问答**（用户 2026-11-30 要求）
- 结构、接口、不变量变了 → `AI_GUIDE.md`
- 排班 / 出勤的判定变了 → `SCHEDULE_SCENARIOS.md` 加 / 改场景，并给新步骤加「为什么？」记录（`RULES.md`「排班 → 其他」）
- 部署脚本的提示文字、步骤或网页菜单名变了 → 三份部署指南
- 文档和代码冲突时以代码为准，顺手改文档

**工作方式**：一个对话做一件事（一个分支、一个 PR）；用户定下的规则写进文档（标「用户 日期」），不要只留在对话里。

**公司数据资料的保护排在功能前面**（用户 2026-12-31：「以后所有数据都要脱敏，人员信息也不要公开。所有功能都是在保证公司数据资料的前提下开展」）
- 发给系统外部的任何数据（外部 AI / 翻译 / OCR、飞书等推送、其他接口）先脱敏：人名、账号、工号、电话、邮箱、证件号、IP、MAC 一律不带真值。多轮对话**每一轮**都要检查，包括查询工具返回给模型的内容和历史对话。
- AI 功能不停用（用户 2026-12-31）：AI 问答照常用外部服务，发送前把敏感内容换成代号、回来换回。
- 脱不了敏的内容（原始图纸、照片、扫描件、整份文件、网络拓扑和地址表、公司级明细）默认不对外发送；要发须用户明确同意，或只用公司批准的本地模型。
- 新功能默认不对外发送数据；拿不准能不能发的，先问用户。
- 人员信息不公开：仓库、文档、测试、截图、PR 里只用虚构数据。
- 现有功能还没有全部做到这条（2026-12-31）。改动涉及对外发送时按这条补齐，会影响现有用法的先告诉用户。

**任何修改都不能影响现有系统的使用**（用户 2026-12-31：「以后每一步修改，都不要影响现有系统的使用」）
- 现有功能、页面、权限和数据照常可用；改数据结构要兼容旧数据（旧记录、旧画面、旧文件照常打开），迁移不丢数据。
- 会改变现有用法、删改现有数据、部署时要停机或要备份的，动手前先告诉用户。
- 交付时复核一遍有没有影响现有功能，并写明结果、部署注意事项和怎么退回。

**状态同步与任务交接**（用户 2026-12-28）
- 涉及项目进度、PR 或要改代码时，先向 GitHub 核实，只查本任务相关的一项和必要字段。普通问答不查。仅当用户问整体进度时列最近的 PR（最多 10 条，不取正文）。不整份读取 CHANGELOG 等大文档。
- 一个分支同一时间只由一方修改。换人前提交并推送，在 PR 描述中用两三行写明做到哪、下一步做什么。
- 区分已提交、已合并、已部署，查不到就说「未核实」。
- 任务完成后告诉用户和另一方，再开始下一个。

**前后端分工**（用户 2026-12-28）：**默认 Codex 写后端、Claude 写前端，互相审核**。不是死规定：可按各自强项调整；一方 token 不够时，另一方前后端都做。
- **Codex 默认用 GPT-6.3 Astra，中到高强度**（用户 2026-12-28，取代之前的「默认低档」）：一般功能和审核用中度（`medium`）；涉及数据库、权限、通信协议用高强度（`high`）。
  - **例外：仓库主人自己的对话**（用户 2026-12-29）：Codex 用低档模型和低强度，非必要不选高级；确实要临时调高，用完换回并告诉他。上一条是其他协作者的默认。
- 后端 = `backend/`（含迁移、后端测试）；前端 = `frontend/`。两边都要改且分头写时，Claude 先定好接口；其他目录（`collector/`、`mobile/`、`deploy/`、文档）没有指定，由 Claude 写、Codex 审核。
- 交付前 Codex 审核 Claude 写的，Claude 审核 Codex 写的；审出的问题由写的一方改，改完再看一遍。两边意见不一致的告诉用户。
- **很小的界面改动不请 Codex 审核**（用户 2026-12-29）：只改前端、只有几行、不涉及后端 / 数据库 / 权限 / 通信协议的，Claude 自己测试后直接交付，并告诉用户没请 Codex 审核。拿不准算不算小的，照常审核。
- 给 Codex 的任务里写明：先读 `CLAUDE.md` 和 `docs/RULES.md` 对应一节。
- **每次连接 Codex 后列出可用模型，并按任务推荐**（用户 2026-12-29）：登录成功后运行 `codex debug models`，把 `visibility` 为 `list` 的模型列成表（名称、特点、支持的强度），不凭记忆写。已有任务就推荐一个模型和强度，用一句话说明理由；还没有任务就按任务类型给建议，接到任务时再推荐。用户没另选就用推荐的；上面的默认模型和强度是推荐的起点，换成别的要说明理由。
- 云端新会话里 Codex 要重新安装、登录（`/codex:setup`）。Codex 用不了时先告诉用户，再接手它的部分。

**CI**（GitHub Actions）每个 PR 跑后端测试（SQLite + PostgreSQL）、前端构建、Windows 脚本格式（只改文档的 PR 跳过，排班场景表除外）；合并前看一眼**全部检查**是不是绿的。

**会加重服务器负担的改动要先告诉用户**（用户 2026-12-14）：新增定时任务、每条记录都写的大表、存大文件、频繁调用 AI、轮询等，交付时说明大概增加多少（CPU / 内存 / 硬盘 / 每天调用次数）。服务器：Dell OptiPlex 7020，i7-12700、16 GB 内存、477 GB 硬盘（2026-12-14 已用 112 GB）。

**交付前**：`backend` 下跑全部测试；`frontend` 下 `npm run build`、`npm run check:element`、`npm run check:theme` 和 `npm run check:keyboard`；用 Playwright 在浏览器里点一遍改到的页面（控制台无报错、点击后布局不跳；塞语看一遍）。

## 已确定的方向

- **B/S 架构**：内网网页系统，电脑和手机共用一套代码；手机 = 响应式 + PWA + 安卓 App 外壳（`mobile/`，Capacitor，只显示服务器网页、打包了服务器根证书）。改了 `mobile/` 要把 `mobile/package.json` 的 version 加一。iPhone 没有 App。不做单机版。细节（返回键、App 内更新、自动找服务器、图标和名称）见 `RULES.md`「手机端」。
- **全厂一套系统 + 车间层**。每个车间像独立系统一样用，车间之间可以移交任务、借调人员。只有一个车间时界面不显示车间。
- **翻译和 AI 统一用 DeepSeek**（OpenAI 兼容，页面上可换）；不接其他翻译服务。
- **塞尔维亚语一律拉丁字母**（sr-Latn），模型输出和人工输入都转写。
- **部署：Windows 10/11 原生安装**（PostgreSQL + Python + Caddy，WinSW 服务，脚本在 `deploy/windows/`）。Docker Compose 只是备选。
- **只支持单进程运行**（翻译防重复、调度器都在进程内）。
- 工厂时区 `APP_TIMEZONE`，默认 `Europe/Belgrade`。
- 技术栈：FastAPI + SQLAlchemy 2 + Alembic + APScheduler；Vue 3 + Vite + Element Plus + vue-i18n；正式 PostgreSQL，开发 / 测试 SQLite。

## 必须记住（各领域摘要，完整规则见 RULES.md）

### 排班
- 引擎是纯函数 `backend/app/shifts.py`，从库里构造在 `schedule_service.py`。
- **排班概念冻结（2026-11-25 起）**：新需求先用现有规则表达，不加新概念层；确实要加先问用户。对用户只讲四类：班组长期（循环）/ 班组某天（调班）/ 个人长期（名册长期排班）/ 个人某天（出勤）；优先级 个人某天 > 个人长期 > 班组某天 > 班组长期。
- **夜班归属下班的那一天**（11-21 23:00～11-22 07:00 = 11-22 夜班）；班次日顺序 夜 → 白 → 中。导出、统计、出勤、加班、任务归属都按这个口径。
- 判定顺序：名册 → 循环 → 临时班组有效期 → 班组调班 → 出勤例外 → 「按人员」推算班组在不在班。**成员的默认出勤只能用班组自己的排班**（`team_entry`），不能用 `shift_of`。
- 改判定规则要同时改 `trace`（「为什么？」）：`note(trace, ...)`、`app/explain.py`、`WhyPanel.vue`、`i18n.js` 的 `why`。

### 出勤、在岗、权限
- **出勤只存例外**，某人某天的判定只在 `attendance_service.resolve` 一处。
- **某个班次谁算在岗只在 `app/roster.py` 一处算**（首页、能选的人、任务归属、班组权限都用它，不要另写一套）。
- **后端所有「谁能做什么」都走 `permissions.who(db, user)`**，新权限加到 `PERMS`（AI_GUIDE 不变量 1）；只给系统管理员的功能用 `require_admin` / `who.is_admin`，不进 `PERMS`。
- **导入导出是单独的权限，默认只给系统管理员**（用户 2026-12-31；设备、资料原件、拓扑图、WinCC）：浏览器里生成的文件也要先调 `POST /api/transfers` 核对权限并留痕。
- 只能删完全没用过的员工 / 账号（`app/usage.py`），用过的只能停用。

### 任务、项目、备件
- 已完成的任务只有 `task.edit_done` 能改；完成时间不能晚于现在。
- 移交 = 移交链，每班一段；「今天先到这 / 接着干」也是一段（不加 `handover_count`）。
- 备件**只扣一次**：申请预留、确认时才减库存并生成一笔出库流水；库存操作要联网人工确认。
- 设备部件 ↔ 备件按「型号 + 厂家」匹配（`app/part_match.py`），不建关联表。
- 一条任务可关联多台设备，**每台各记检查结果、部件、故障类别**（`task_equipment`，读写只走 `app/task_equipment.py`；`tasks.equipment_id` = 第一台，由 `save()` 维护）。设备统计的故障按设备算。
- 重复备件只能人工核对后合并（`spare_merge.py`，要 `spare.manage` + `spare.adjust`，没有撤销）；自检只记异常。

### WinCC 监控
- 协议、接口、存储以 `docs/WINCC_DESIGN.md` 为准，采集端（C#）和接收端（Python）用同一份测试向量，改协议要两边一起改。
- 只看不控制，采集端没有写值代码；断线、坏质量不显示旧值，缺的数据不补 0。历史数据不进每日整库备份。
- 报警要持续够设定的秒数才报，由接收端判定；删除来源 = 隐藏，代号不重用；导入的底图 HTML 不可信，iframe 不能开 `allow-scripts`。

### 翻译与 AI
- 图纸翻译：原文件不动、编号数字对不上的译文不用、已有外文版不重复翻（`drawing_translate.py`）；PDF 处理只在子进程里跑。
- 调模型只在三处：翻译 `translator.py`、AI 分析 `analysis.call_model`、AI 问答 `assistant._post`（配置都从 `llm_config`；每项功能的模型和思考开关集中在「系统设置 → AI 接口」，用 `LLMConfig.use(功能)` 取）。翻译业务代码只调 `translation_service.enqueue*`（后台线程，不阻塞录入）。人工校对过的译文机器不覆盖。
- API Key 只在 `.env` 或加密存库，不进代码和仓库。
- AI 工作量分析的数字全部由程序算；AI 问答只能调 `app/assistant.py` 里固定的查询、按提问人权限过滤，不直接碰数据库。
- **AI 要改数据只能提出改动，提问的人确认后才保存**（`ai_changes.py`，用户 2026-12-22）；现在只有网络拓扑，以后的监控图用同一套。

### 留痕
- `audit_log` 只能追加；任何修改都要经 `audit.log()` / `log_changes()` 记下（切换界面语言除外）。

## 开发约定

- **改了 `app/models.py` 必须写迁移**（新增非空列给 `server_default`），`tests/test_migrations.py` 会检查；约束命名 `db.NAMING` 不要改。
- **算时长不要拿本地时间直接相减**（夏令时）：用 UTC 相减或 `schedule_service.local_hours(a, b)`（`tests/test_dst.py`）。
- 界面文案三语（`i18n.js` 的 zh / sr / en）；用户能看到的服务器错误在 `apiErrors.js` 补三语（`tests/test_api_error_translations.py` 会查）。
- **页面不能跳**：点击后布局不能跳动（弹窗、标签、提示、勾选框都预留位置）。组件根元素 class 名要独特。
- 表格「操作」列用 `RowActions.vue`。
- **电脑端能用键盘操作**（`keyboard.js`；新页面照 [KEYBOARD_GUIDE.md](docs/KEYBOARD_GUIDE.md) 做，用户 2026-12-30）：列表加 `v-rove`，能点但不是按钮的加 `v-press`，弹窗加 `data-enter`，跑 `npm run check:keyboard`，**确认框用 `confirmBox`、不直接用 `ElMessageBox.confirm`**（危险的先停在「取消」），所有删除都要确认；方向键不能一按就改值。见 `RULES.md`「键盘操作」。
- **Element Plus 按需引入**：每个 .vue 自己 import 组件，漏了构建不报错、组件不显示 → 跑 `npm run check:element`。样式仍在 `main.js` 整份引入，别改。
- **日间 / 黑夜**：颜色只用 `src/theme.css` 的变量，不写死；两种模式只差颜色。改完两种模式都看一眼。见 `RULES.md`「日间 / 黑夜」。
- **选「日期 + 时间」一律用 `components/DateTimeField.vue`**。
- **塞语最长**：界面改完用塞语在电脑和手机上各看一遍；人名显示用 `$pn(name)`。
- PowerShell 脚本规则（UTF-8 BOM + CRLF、5.1 的坑）见 AI_GUIDE 不变量 9。
- 正式安装没有班组和班长账号；示例数据只在 `SEED_DEMO=true` 时建（测试打开）。
- 细节（Element 样式为什么不能按组件引、DateTimeField 的输入规则、在 PostgreSQL 上跑测试、示例账号）见 `RULES.md`「前端与开发细节」。

## 待确认

1. 术语表塞语译文请塞方同事校对（「术语表」页导出 CSV 给他们，改完再导入）
