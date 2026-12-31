"""数据模型（第 1 步：账号、班组、排班配置、节假日、留痕）。

任务、参与人员、移交、出勤、术语表等在后续步骤加入。
"""

from datetime import date, datetime, time, timezone
from decimal import Decimal

from sqlalchemy import (
    JSON,
    BigInteger,
    Float,
    Numeric,
    CheckConstraint,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Index,
    LargeBinary,
    String,
    Text,
    Time,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Plant(Base):
    """厂部（迁移 0087）：顶栏上的采矿厂、选矿厂、市场处……。code 不改（车间按它归属），concentrator 不能删。"""

    __tablename__ = "plants"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name_zh: Mapped[str] = mapped_column(String(100))
    name_sr: Mapped[str] = mapped_column(String(100))
    name_en: Mapped[str] = mapped_column(String(100))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Workshop(Base):
    """车间（迁移 0086）：厂和单位之间的一层，只用于导航分组，不影响权限、排班和数据范围。
    下面挂若干「单位」（departments 表：电工班组、机械班组……）。界面上别处说的「车间」仍指 departments。"""

    __tablename__ = "workshops"

    id: Mapped[int] = mapped_column(primary_key=True)
    name_zh: Mapped[str] = mapped_column(String(100))
    name_sr: Mapped[str] = mapped_column(String(100))
    name_en: Mapped[str] = mapped_column(String(100))
    plant: Mapped[str] = mapped_column(String(20), ForeignKey("plants.code"), default="concentrator")  # 厂部 code
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AreaAdmin(Base):
    """厂部管理员、车间管理员（迁移 0088）：plant_id / workshop_id 只填一个。见 app/areas.py。"""

    __tablename__ = "area_admins"
    __table_args__ = (UniqueConstraint("user_id", "plant_id", name="uq_area_admins_user_plant"),
                      UniqueConstraint("user_id", "workshop_id", name="uq_area_admins_user_workshop"))

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id", ondelete="CASCADE"), nullable=True)
    workshop_id: Mapped[int | None] = mapped_column(ForeignKey("workshops.id", ondelete="CASCADE"), nullable=True)


class Department(Base):
    """车间（部门）：班组之上的一层。排班的主班组、合并显示、交接顺序、排班检查都只在同一个车间里算；
    「本车间」权限范围（dept）也按它。跨车间可以移交任务、借调人员。只有一个车间时，界面上不显示车间。"""

    __tablename__ = "departments"
    plant_id: Mapped[int] = mapped_column(ForeignKey("plants.id"))

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)  # D1, D2 ……
    name_zh: Mapped[str] = mapped_column(String(100))
    name_sr: Mapped[str] = mapped_column(String(100))
    name_en: Mapped[str] = mapped_column(String(100))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    # 导航上归哪个车间（迁移 0086）；空 = 直接列在选矿厂下面
    workshop_id: Mapped[int | None] = mapped_column(ForeignKey("workshops.id"), nullable=True)
    workshop: Mapped[Workshop | None] = relationship()
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())  # 停用后不在导航页显示
    # 默认故障类别（迁移 0046）：这个车间的人填设备检查结果时预先选上，人能改；空 = 不预选
    default_fault_category: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # 顶部菜单的改动（迁移 0062）：{菜单键: {zh, sr, en, hidden}}，只存改过的；空 = 全部默认
    menu: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True)  # 属于哪个车间
    department: Mapped[Department] = relationship()
    code: Mapped[str] = mapped_column(String(20), unique=True)  # T1..T4, DAY
    name_zh: Mapped[str] = mapped_column(String(50))
    name_sr: Mapped[str] = mapped_column(String(50))
    name_en: Mapped[str] = mapped_column(String(50))
    kind: Mapped[str] = mapped_column(String(10))  # cycle（按循环排班）/ manual（不固定，只按调班）
    # 循环：每天上什么（day / middle / night / off），循环第 1 天，节假日是否休息（见 shifts.Cycle）
    pattern: Mapped[list | None] = mapped_column(JSON, nullable=True)
    cycle_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    holiday_off: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # 主班组：首页卡片、交接班单独显示；其他班组合并到同一班次的主班组里
    is_main: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    # 临时班组的有效期（含首尾）；空 = 长期。范围以外这个班组一律休息
    active_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    active_to: Mapped[date | None] = mapped_column(Date, nullable=True)


class Role(Base):
    """角色（班长、副班长、成员……）：能做什么（权限表）、怎么登录、首页是否单独显示。管理员在「角色权限」页维护。"""

    __tablename__ = "roles"
    revision: Mapped[int] = mapped_column(server_default="1")

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)  # leader / deputy / member / r<n>
    name_zh: Mapped[str] = mapped_column(String(50))
    name_sr: Mapped[str] = mapped_column(String(50))
    name_en: Mapped[str] = mapped_column(String(50))
    # {权限: 范围}，范围 none / self / team / all，见 permissions.PERMS
    permissions: Mapped[dict] = mapped_column(JSON, default=dict)
    login_mode: Mapped[str] = mapped_column(String(10), default="pin")  # password（个人账号）/ pin（班组公共账号 + 个人密码）
    show_on_top: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # 首页人员状态里单独列在上面
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # 标准角色，不能删除
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True)  # 空 = 全厂共用


class User(Base):
    """登录账号。管理员是系统账号（不在名册里）；其他账号都关联名册里的一个人（worker_id），
    姓名、班组、角色以名册为准（full_name、team_id 跟着名册同步，方便查询）。"""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(100))  # 个人账号的密码，或班组公共账号里这个人的个人密码
    full_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(10))  # admin（系统管理员）/ staff（名册里的人，权限看角色）
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), nullable=True)
    worker_id: Mapped[int | None] = mapped_column(ForeignKey("workers.id"), nullable=True, unique=True)
    lang: Mapped[str] = mapped_column(String(5), default="zh")  # zh / sr / en
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hours_templates: Mapped[list | None] = mapped_column(JSON, nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # 用的是默认密码或别人重设的密码：登录后必须先改密码才能用系统
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    team: Mapped[Team | None] = relationship()


class ShiftConfig(Base):
    """排班配置，只有一行（id=1）。"""

    __tablename__ = "shift_config"

    id: Mapped[int] = mapped_column(primary_key=True)
    day_start: Mapped[time] = mapped_column(Time)
    middle_start: Mapped[time] = mapped_column(Time)
    night_start: Mapped[time] = mapped_column(Time)


class Holiday(Base):
    __tablename__ = "holidays"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), default="")
    # holiday：节假日（常白班休息）；workday：调休上班（周末常白班也上班）
    kind: Mapped[str] = mapped_column(String(10), default="holiday")


class TeamShiftOverride(Base):
    """班组整体调班：某个班组某一天改上别的班（或休息），覆盖排班推算。"""

    __tablename__ = "team_shift_overrides"
    __table_args__ = (UniqueConstraint("team_id", "day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True)
    day: Mapped[date] = mapped_column(Date, index=True)  # 班次日（夜班归属下班的那天）
    shift_kind: Mapped[str] = mapped_column(String(10))  # day / middle / night / off（有 hours 时 = 它算作的班）
    hours: Mapped[str | None] = mapped_column(String(60), nullable=True)  # 自定义时间段，例 07:00-12:00,14:00-17:00
    note: Mapped[str] = mapped_column(String(200), default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Overtime(Base):
    """加班：某人（worker_id）或整个班组（team_id，当天在这个班上班的人都算）某个班次加班到 until。"""

    __tablename__ = "overtime"

    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(Date, index=True)  # 班次日
    shift_kind: Mapped[str] = mapped_column(String(10))  # 在哪个班次后面加班
    worker_id: Mapped[int | None] = mapped_column(ForeignKey("workers.id"), nullable=True, index=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), nullable=True)
    until: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # 加班到几点
    note: Mapped[str] = mapped_column(String(200), default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    """只能追加的操作留痕。数据库层用触发器禁止 UPDATE / DELETE（见 audit.py）。"""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(30))  # create / update / delete / login / ...
    entity: Mapped[str] = mapped_column(String(30), index=True)
    entity_id: Mapped[str] = mapped_column(String(50), index=True)
    field: Mapped[str | None] = mapped_column(String(50), nullable=True)
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    extra: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Worker(Base):
    """员工名册（不开账号）。"""

    __tablename__ = "workers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    employee_no: Mapped[str | None] = mapped_column(String(50), nullable=True, unique=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    avatar_path: Mapped[str | None] = mapped_column(String(255), nullable=True)  # 头像（上传目录下的相对路径）
    extra: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")  # 自定义列的值 {列 id: 文字}
    role_id: Mapped[int | None] = mapped_column(ForeignKey("roles.id"), nullable=True)  # 空 = 成员
    # 属于哪个车间。有班组时自动等于班组的车间（departments.py 里 before_flush 同步）；
    # 没有班组的人（例如车间管理员）单独设
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True, index=True)
    # 厂部 / 车间直属人员（迁移 0090）：不属于任何班组时填其中一个；三个都空 = 公司直属
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"), nullable=True)
    workshop_id: Mapped[int | None] = mapped_column(ForeignKey("workshops.id"), nullable=True)


class MaintenanceWindow(Base):
    """车间月度检修的精确起止时间；日期列保留给旧客户端。"""

    __tablename__ = "maintenance_windows"
    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="1970-01-01 00:00:00+00:00")
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default="1970-01-01 00:00:00+00:00")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WorkPlan(Base):
    """整条移交链 / 项目共用工期。普通计划复原后保留同一记录，使历史段也同步。"""

    __tablename__ = "work_plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True)
    mode: Mapped[str] = mapped_column(String(10))
    days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    maintenance_window_id: Mapped[int | None] = mapped_column(ForeignKey("maintenance_windows.id"), nullable=True, index=True)


class Project(Base):
    """项目：下面有多个子项目（子项目就是普通任务，tasks.project_id 指向这里）。
    所有子项目都完成（或废弃）才算完成。可移交的项目，子项目本班没做完会在下班后自动移交给下一个班组。"""

    __tablename__ = "projects"
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    equipment_id: Mapped[int | None] = mapped_column(ForeignKey("equipment.id"), nullable=True, index=True)

    id: Mapped[int] = mapped_column(primary_key=True)
    work_plan_id: Mapped[int | None] = mapped_column(ForeignKey("work_plans.id"), nullable=True, index=True)
    work_plan: Mapped[WorkPlan | None] = relationship(lazy="selectin")
    name_zh: Mapped[str | None] = mapped_column(Text, nullable=True)
    name_sr: Mapped[str | None] = mapped_column(Text, nullable=True)
    name_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_lang: Mapped[str] = mapped_column(String(5))
    translation_status: Mapped[str] = mapped_column(String(10), default="pending")
    transferable: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True, active_history=True)  # 建项目的班组（班长按它判断能不能管）
    team: Mapped[Team] = relationship()
    deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # 全部子项目结束的时间
    inspection_id: Mapped[int | None] = mapped_column(ForeignKey("inspection_templates.id"), nullable=True, index=True)
    # 计划开始时间：子项目到 start_at - lead_minutes 才出现在待办里（之前不显示），归属开始时间那个班
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lead_minutes: Mapped[int] = mapped_column(Integer, default=30, server_default="30")
    # 「小项目由当班自己添加」的定期巡查生成的：每个班一个，属于 shift_date / shift_kind 那个班；
    # 下班时一个小项目都没有 → 自动关闭，closed_empty = 本班无
    open_items: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    shift_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    shift_kind: Mapped[str | None] = mapped_column(String(10), nullable=True)
    closed_empty: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class Equipment(Base):
    """设备台账：设备编号、名称、区域、型号、备注。名称 / 区域 / 备注三语，只填一种时后台自动翻译补齐。
    任务可以关联到设备（tasks.equipment_id），设备页能看到它的所有任务。"""

    __tablename__ = "equipment"
    plant_id: Mapped[int] = mapped_column(ForeignKey("plants.id"))

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(60), unique=True)  # 设备编号（唯一）
    name_zh: Mapped[str | None] = mapped_column(String(200), nullable=True)
    name_sr: Mapped[str | None] = mapped_column(String(200), nullable=True)
    name_en: Mapped[str | None] = mapped_column(String(200), nullable=True)
    area_zh: Mapped[str | None] = mapped_column(String(200), nullable=True)
    area_sr: Mapped[str | None] = mapped_column(String(200), nullable=True)
    area_en: Mapped[str | None] = mapped_column(String(200), nullable=True)
    note_zh: Mapped[str | None] = mapped_column(Text, nullable=True)
    note_sr: Mapped[str | None] = mapped_column(Text, nullable=True)
    note_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    model: Mapped[str] = mapped_column(String(200), default="", server_default="")  # 型号规格（不翻译）
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True, index=True)  # 空 = 全厂共用
    department: Mapped[Department | None] = relationship()
    source_lang: Mapped[str] = mapped_column(String(5))  # 录入时的语言（翻译从这个语言出发）
    translation_status: Mapped[str] = mapped_column(String(10), default="pending")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EquipmentPart(Base):
    __tablename__ = "equipment_parts"

    quantity: Mapped[int] = mapped_column(Integer, default=1, server_default="1")

    id: Mapped[int] = mapped_column(primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id", ondelete="CASCADE"), index=True)
    name_zh: Mapped[str | None] = mapped_column(String(200))
    name_sr: Mapped[str | None] = mapped_column(String(200))
    name_en: Mapped[str | None] = mapped_column(String(200))
    model: Mapped[str | None] = mapped_column(String(200))  # 型号规格（原样，不翻译）
    manufacturer: Mapped[str | None] = mapped_column(String(200))  # 厂家；和型号一起找对应的备件（app/part_match.py）
    no_spare: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # 不需要备件：自检不报「没有对应备件」
    photo_path: Mapped[str | None] = mapped_column(String(300))  # 上传目录下的图片，例如 parts/xxx.jpg
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())


class WorkerSchedule(Base):
    """员工的班组 / 排班变更记录：从 effective_from 这天起，属于哪个班组、跟班组排班还是按个人循环。
    出勤、工时按当天有效的那条算，所以换班组后以前的出勤不变。"""

    __tablename__ = "worker_schedules"
    __table_args__ = (UniqueConstraint("worker_id", "effective_from"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id"), index=True)
    effective_from: Mapped[date] = mapped_column(Date)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), nullable=True)
    pattern: Mapped[list | None] = mapped_column(JSON, nullable=True)  # 空 = 跟班组排班
    cycle_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    holiday_off: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    note: Mapped[str] = mapped_column(String(200), default="", server_default="")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WorkerField(Base):
    """员工名册的自定义列（管理员在网页上加，或导入 Excel 时自动加）。"""

    __tablename__ = "worker_fields"

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(50), unique=True)  # 列名（按录入的原样显示）
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


TASK_STATUSES = ("not_started", "in_progress", "done", "handed_over", "discarded")


class Task(Base):
    __tablename__ = "tasks"
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    # 服务端收到完成的时刻（离线补传时区别于实际点按时间），迁移前任务留空。
    experience_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    id: Mapped[int] = mapped_column(primary_key=True)
    work_plan_id: Mapped[int | None] = mapped_column(ForeignKey("work_plans.id"), nullable=True, index=True)
    work_plan: Mapped[WorkPlan | None] = relationship(lazy="selectin")
    # 客户端生成的 UUID，离线草稿重复提交时用来去重
    client_id: Mapped[str] = mapped_column(String(36), unique=True, index=True)

    # 三语内容。录入时只填原文语言那一列，其余由第 4 步的翻译补齐
    content_zh: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_sr: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_lang: Mapped[str] = mapped_column(String(5))
    # 遗留问题（同样三语）
    leftover_zh: Mapped[str | None] = mapped_column(Text, nullable=True)
    leftover_sr: Mapped[str | None] = mapped_column(Text, nullable=True)
    leftover_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    leftover_source_lang: Mapped[str | None] = mapped_column(String(5), nullable=True)
    # pending（待翻译）/ done / failed（后台多次重试仍失败，等管理员手动重试）
    translation_status: Mapped[str] = mapped_column(String(10), default="pending", index=True)
    translation_attempts: Mapped[int] = mapped_column(Integer, default=0)
    translation_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 人工校对过的译文列，如 ["content_sr", "leftover_en"]
    manual_fields: Mapped[list] = mapped_column(JSON, default=list)

    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True, active_history=True)  # 当前所属班组
    team: Mapped[Team] = relationship(foreign_keys=[team_id])
    origin_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))  # 创建班组
    source_task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"), nullable=True, index=True)
    inspection_id: Mapped[int | None] = mapped_column(ForeignKey("inspection_templates.id"), nullable=True, index=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)  # 属于哪个项目（子项目）
    # 第一台关联设备（= task_equipment 里 position 0 那台，由 app/task_equipment.py 维护）；部件、检查结果在 task_equipment
    equipment_id: Mapped[int | None] = mapped_column(ForeignKey("equipment.id"), nullable=True, index=True)
    # 可移交：False = 这条任务一直留在本班组（不能手动移交、不参加自动移交）。项目子项目还要看项目的设置
    transferable: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    # 带队人员（一个，可不填）。带队人同时也在 workers（task_workers）里，所以按「参与」统计时自动算上他
    lead_worker_id: Mapped[int | None] = mapped_column(ForeignKey("workers.id"), nullable=True, index=True)

    status: Mapped[str] = mapped_column(String(15), default="not_started", index=True)
    # 录入所在的班次（按 recorded_at 推算；夜班归属下班那天）
    shift_date: Mapped[date] = mapped_column(Date, index=True)
    shift_kind: Mapped[str] = mapped_column(String(10))
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # 任务类型（设备统计用）：fault 故障维修 / maintenance 计划检修 / inspection 巡查 / other 其他
    kind: Mapped[str] = mapped_column(String(12), default="other", server_default="other")

    # 移交链：第一次录入的时间、已经移交过几次（用于未闭环警示）
    chain_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # 预订和计划子项目：这个时间之前不在待办 / 人员状态里出现（空 = 一直显示）
    visible_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    plan_auto: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    handover_count: Mapped[int] = mapped_column(Integer, default=0)

    # 废弃原因（三语）
    discard_reason_zh: Mapped[str | None] = mapped_column(Text, nullable=True)
    discard_reason_sr: Mapped[str | None] = mapped_column(Text, nullable=True)
    discard_reason_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    discard_reason_lang: Mapped[str | None] = mapped_column(String(5), nullable=True)
    discarded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    discarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)  # 录入时间（离线草稿为本地保存时间）
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    # 全部参与人（含带队人）；带队人另见 lead
    workers: Mapped[list[Worker]] = relationship(secondary="task_workers", order_by="Worker.id")
    lead: Mapped[Worker | None] = relationship(foreign_keys=[lead_worker_id], viewonly=True)
    project: Mapped["Project | None"] = relationship(foreign_keys=[project_id], viewonly=True)
    attachments: Mapped[list["Attachment"]] = relationship(
        primaryjoin="and_(Attachment.task_id == Task.id, Attachment.deleted_at.is_(None))",
        order_by="Attachment.taken_at", viewonly=True)


class TaskEquipment(Base):
    """任务关联的设备，一台一行（迁移 0045）。每台各自记检查结果、部件、故障类别；
    读写只经 app/task_equipment.py。移交时整份复制到新的一段，设备统计看链上最后一段。"""

    __tablename__ = "task_equipment"

    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id"), primary_key=True, index=True)
    position: Mapped[int] = mapped_column(Integer, server_default="0")
    # 检查结果：None 未填 / normal 正常 / fixed 有问题已处理 / pending 有问题待处理
    result: Mapped[str | None] = mapped_column(String(10))
    equipment_part_id: Mapped[int | None] = mapped_column(ForeignKey("equipment_parts.id"), index=True)
    fault_category: Mapped[str | None] = mapped_column(String(20))
    # 部件 / 故障类别是谁填的：None 还没判断 / ai 模型判断过 / manual 人工填的（机器不再覆盖）
    classify_source: Mapped[str | None] = mapped_column(String(6))


class TaskWorker(Base):
    __tablename__ = "task_workers"

    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id"), primary_key=True)


class TaskWorkPeriod(Base):
    """某个人在这一段里单独设的上班时间（中午回去吃饭、上午下午分开干……）。没有记录 = 按这一段的起止时间算。
    end_at 为空 = 到这一段结束（进行中的段还没有结束时间时用，只能是最后一段）。见 app/work_periods.py。"""

    __tablename__ = "task_work_periods"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id"), index=True)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TaskLog(Base):
    """任务的班次日志：任何时候都可以加一条自由填写的记录，自动翻译成另外两种语言。
    属于哪个班次按录入时间算（离线写的按写的时间，不按同步时间）。任务移交后，下一班能看到整条移交链上的日志。"""

    __tablename__ = "task_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), index=True)
    client_id: Mapped[str | None] = mapped_column(String(36), unique=True, nullable=True)  # 离线发件箱去重
    content_zh: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_sr: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_lang: Mapped[str] = mapped_column(String(5))
    translation_status: Mapped[str] = mapped_column(String(10), default="pending")  # pending / done
    shift_date: Mapped[date] = mapped_column(Date)  # 写的时候是哪个班次（夜班归属下班那天）
    shift_kind: Mapped[str] = mapped_column(String(10))
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), nullable=True)  # 写的时候任务属于哪个班组
    worker_id: Mapped[int | None] = mapped_column(ForeignKey("workers.id"), nullable=True)  # 写的人（名册）
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # 写的时间
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # 软删除
    deleted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)


class Attachment(Base):
    """任务图片。原图 + 浏览图 + 缩略图，软删除。"""

    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(50))
    size: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    path_original: Mapped[str] = mapped_column(String(255))
    path_view: Mapped[str] = mapped_column(String(255))
    path_thumb: Mapped[str] = mapped_column(String(255))
    taken_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    taken_at_source: Mapped[str] = mapped_column(String(10))  # exif / file / upload
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # 原图搬到归档盘的时间


class TaskHandover(Base):
    """移交记录：原任务标记为已移交，在接收班组生成一条新任务（source_task_id 指回原任务）。"""

    __tablename__ = "task_handovers"

    kind: Mapped[str] = mapped_column(String(10), server_default="handover")

    id: Mapped[int] = mapped_column(primary_key=True)
    from_task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), unique=True)
    to_task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), unique=True)
    from_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    to_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True)
    default_team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), nullable=True)  # 系统建议的接班班组
    note: Mapped[str | None] = mapped_column(Text, nullable=True)  # 交接说明（原文，会作为新任务的遗留问题）
    note_lang: Mapped[str | None] = mapped_column(String(5), nullable=True)
    by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AppSetting(Base):
    """可在后台修改的配置（key → JSON 值）。"""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[dict | list | int | str | None] = mapped_column(JSON)


class Translation(Base):
    """全系统共用的单行短译文。partial 只供复用，画面用到才排队。"""

    __tablename__ = "translations"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)  # sha256(原文)
    text: Mapped[str] = mapped_column(Text)
    zh: Mapped[str] = mapped_column(String(200), default="", server_default="")
    sr: Mapped[str] = mapped_column(String(200), default="", server_default="")
    en: Mapped[str] = mapped_column(String(200), default="", server_default="")
    status: Mapped[str] = mapped_column(String(8), default="pending", server_default="pending", index=True)
    manual: Mapped[bool] = mapped_column(default=False, server_default=false())
    wincc: Mapped[bool] = mapped_column(default=False, server_default=false(), index=True)
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class GlossaryTerm(Base):
    """术语表：翻译时拼进系统提示词。"""

    __tablename__ = "glossary"

    id: Mapped[int] = mapped_column(primary_key=True)
    zh: Mapped[str] = mapped_column(String(200))
    sr: Mapped[str] = mapped_column(String(200))
    en: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(50), default="")
    note: Mapped[str] = mapped_column(String(200), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


ATTENDANCE_STATUSES = ("present", "leave", "sick", "absent", "off")


class Attendance(Base):
    """出勤例外记录。默认出勤按排班推算、不存库；这里只存导入或手工改过的。"""

    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("worker_id", "day", name="uq_attendance_worker_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id"), index=True)
    day: Mapped[date] = mapped_column(Date, index=True)  # 班次日期（夜班归属下班那天）
    # present 出勤 / leave 请假 / sick 病假 / absent 缺勤 / off 休息
    status: Mapped[str] = mapped_column(String(10))
    # 实际上的班次（调班、加班时与本班组排班不同）；为空表示按本班组排班
    hours: Mapped[str | None] = mapped_column(String(64), nullable=True)
    shift_kind: Mapped[str | None] = mapped_column(String(10), nullable=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), nullable=True)  # 顶哪个班组的班
    note: Mapped[str] = mapped_column(String(200), default="")
    # 工厂出勤月表里的原始写法（AL、SL、BT……），出勤页原样显示；手工改的没有
    code: Mapped[str | None] = mapped_column(String(10), nullable=True)
    source: Mapped[str] = mapped_column(String(10))  # import / manual
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AiReport(Base):
    """AI 工作量分析报告。统计数据由程序算好（stats），模型只负责据此写报告内容（report_json）。"""

    __tablename__ = "ai_reports"
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    id: Mapped[int] = mapped_column(primary_key=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)  # 定期报表：系统自动生成，为空
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    # manual = 页面上手动分析；daily / weekly / monthly = 定期报表（app/report_schedule.py）
    kind: Mapped[str] = mapped_column(String(10), default="manual", server_default="manual")
    feishu_status: Mapped[str | None] = mapped_column(String(300), nullable=True)  # 发到飞书的结果：sent / 失败原因
    start: Mapped[date] = mapped_column(Date)
    end: Mapped[date] = mapped_column(Date)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), nullable=True)
    team: Mapped[Team | None] = relationship()
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True)  # 不选班组时：分析哪个车间
    department: Mapped[Department | None] = relationship()
    lang: Mapped[str] = mapped_column(String(5))
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending / running / done / failed
    model: Mapped[str] = mapped_column(String(100), default="")
    stats: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    report_json: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    report_md: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    usage: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # token 用量
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class InspectionTemplate(Base):
    """定期巡查项：按周期自动生成任务。规则说明见 app/inspection_schedule.py。"""

    __tablename__ = "inspection_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))  # 列表里显示的简称
    content: Mapped[str] = mapped_column(Text)  # 生成任务的工作内容（原文）
    lang: Mapped[str] = mapped_column(String(5))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    kind: Mapped[str] = mapped_column(String(10))  # daily / weekly / monthly / yearly / shift
    at_time: Mapped[time] = mapped_column(Time, default=time(8, 0))
    every_n: Mapped[int] = mapped_column(Integer, default=1)
    weekdays: Mapped[list] = mapped_column(JSON, default=list)
    month_days: Mapped[list] = mapped_column(JSON, default=list)
    year_dates: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")  # 每年："MM-DD"
    shift_kinds: Mapped[list] = mapped_column(JSON, default=list)
    start_date: Mapped[date] = mapped_column(Date)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True)  # 「派给在班班组」按这个车间找
    assign: Mapped[str] = mapped_column(String(10), default="on_duty")  # on_duty / fixed
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), nullable=True)
    worker_ids: Mapped[list] = mapped_column(JSON, default=list)  # 只在固定班组时使用
    # 小项目：[{content, team_id?, worker_id?}]。有小项目时，每次派发生成一个「项目」（名称 = 巡查项名称），
    # 每个小项目是一个子项目：分给指定的人 / 班组，没指定就给这次派给的班组
    sub_items: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    # 小项目由当班自己添加（次数不固定，例如停送电）：每次派发生成一个空项目，当班往里加
    open_items: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    transferable: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())  # 生成的项目是否可移交
    # 完成安排：空 = 普通工作；N = 每次派发的任务 / 项目带「预计工期 N 天」（派发当天算第 1 天，用户 2026-12-10）
    plan_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # 提前显示：到「触发时间 − N 分钟」就派发，任务仍归触发时间那个班（例如设 07:00、提前 30 → 06:30 出现在白班待办，
    # 赶得上 06:45 的交接班；用户 2026-12-14）。next_run_at 存的是派发时间（= 触发时间 − N 分钟）
    lead_minutes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class InspectionRun(Base):
    """每次派发的记录。(template_id, occurrence_at) 唯一，保证同一次不会派两遍。"""

    __tablename__ = "inspection_runs"
    __table_args__ = (UniqueConstraint("template_id", "occurrence_at", name="uq_inspection_runs_occurrence"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("inspection_templates.id"), index=True)
    occurrence_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # 应触发的时间
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"), nullable=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"), nullable=True)  # 有小项目时生成的项目
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(10))  # created / skipped（补派时跳过的旧次数）/ manual / failed
    note: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SparePart(Base):
    __tablename__ = "spare_parts"
    __table_args__ = (UniqueConstraint("department_id", "code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True)
    code: Mapped[str] = mapped_column(String(80))
    name_zh: Mapped[str | None] = mapped_column(Text)
    name_sr: Mapped[str | None] = mapped_column(Text)
    name_en: Mapped[str | None] = mapped_column(Text)
    note_zh: Mapped[str | None] = mapped_column(Text)
    note_sr: Mapped[str | None] = mapped_column(Text)
    note_en: Mapped[str | None] = mapped_column(Text)
    source_lang: Mapped[str] = mapped_column(String(5), default="zh", server_default="zh")
    model: Mapped[str] = mapped_column(String(200), default="", server_default="")
    unit: Mapped[str] = mapped_column(String(12), default="piece", server_default="piece")
    technical_parameters: Mapped[str] = mapped_column(Text, default="", server_default="")
    manufacturer: Mapped[str] = mapped_column(String(200), default="", server_default="")
    order_number: Mapped[str] = mapped_column(String(200), default="", server_default="")
    minimum_qty: Mapped[Decimal] = mapped_column(Numeric(18, 3), default=0, server_default="0")
    photo_path: Mapped[str | None] = mapped_column(String(255))
    # 不对应设备部件的原因（例如「该设备已取消」）：「取消关联」时人工写，自检不再报「找不到对应的设备部件」
    no_part_note: Mapped[str | None] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    equipment: Mapped[list[Equipment]] = relationship(secondary="spare_equipment", lazy="selectin")
    merged_codes: Mapped[list["SpareMerge"]] = relationship(foreign_keys="SpareMerge.target_id", viewonly=True, lazy="selectin")
    balances: Mapped[list["SpareBalance"]] = relationship(back_populates="part", lazy="selectin")


class SpareMerge(Base):
    """The original catalog row stays archived. Its code can never be recycled."""
    __tablename__ = "spare_merges"
    __table_args__ = (CheckConstraint("source_id != target_id", name="different_spares"),)
    source_id: Mapped[int] = mapped_column(ForeignKey("spare_parts.id"), primary_key=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("spare_parts.id"), index=True)
    source_code: Mapped[str] = mapped_column(String(80))
    merged_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    merged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SpareEquipment(Base):
    __tablename__ = "spare_equipment"
    spare_id: Mapped[int] = mapped_column(ForeignKey("spare_parts.id"), primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id"), primary_key=True)


class SpareBalance(Base):
    __tablename__ = "spare_balances"
    __table_args__ = (UniqueConstraint("spare_id", "location"),
        CheckConstraint("quantity >= 0 AND reserved_qty >= 0 AND quantity >= reserved_qty", name="valid_stock"))
    id: Mapped[int] = mapped_column(primary_key=True)
    spare_id: Mapped[int] = mapped_column(ForeignKey("spare_parts.id"), index=True)
    location: Mapped[str] = mapped_column(String(120))
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 3), default=0, server_default="0")
    reserved_qty: Mapped[Decimal] = mapped_column(Numeric(18, 3), default=0, server_default="0")
    version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    initialized: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    part: Mapped[SparePart] = relationship(back_populates="balances")


class SpareUsage(Base):
    __tablename__ = "spare_usages"
    original_code: Mapped[str | None] = mapped_column(String(80))
    __table_args__ = (CheckConstraint("quantity > 0 AND returned_qty >= 0 AND returned_qty <= quantity", name="valid_usage"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[str] = mapped_column(String(36), unique=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True)
    spare_id: Mapped[int] = mapped_column(ForeignKey("spare_parts.id"), index=True)
    balance_id: Mapped[int] = mapped_column(ForeignKey("spare_balances.id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 3))
    returned_qty: Mapped[Decimal] = mapped_column(Numeric(18, 3), default=0, server_default="0")
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"), index=True)
    task_root_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"), index=True)
    equipment_id: Mapped[int | None] = mapped_column(ForeignKey("equipment.id"), index=True)
    worker_id: Mapped[int | None] = mapped_column(ForeignKey("workers.id"))
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    status: Mapped[str] = mapped_column(String(12), default="pending", server_default="pending", index=True)
    confirmed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str] = mapped_column(Text, default="", server_default="")
    active_key: Mapped[str | None] = mapped_column(String(120), unique=True)


class SpareMovement(Base):
    __tablename__ = "spare_movements"
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))
    original_code: Mapped[str | None] = mapped_column(String(80))
    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[str] = mapped_column(String(100), unique=True)
    group_id: Mapped[str] = mapped_column(String(100), index=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True)
    department: Mapped[Department] = relationship()
    spare_id: Mapped[int] = mapped_column(ForeignKey("spare_parts.id"), index=True)
    balance_id: Mapped[int] = mapped_column(ForeignKey("spare_balances.id"))
    kind: Mapped[str] = mapped_column(String(20))
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 3))
    before_qty: Mapped[Decimal] = mapped_column(Numeric(18, 3))
    after_qty: Mapped[Decimal] = mapped_column(Numeric(18, 3))
    usage_id: Mapped[int | None] = mapped_column(ForeignKey("spare_usages.id"), index=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"), index=True)
    equipment_id: Mapped[int | None] = mapped_column(ForeignKey("equipment.id"))
    worker_id: Mapped[int | None] = mapped_column(ForeignKey("workers.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    note: Mapped[str] = mapped_column(Text, default="", server_default="")
    source_movement_id: Mapped[int | None] = mapped_column(ForeignKey("spare_movements.id"), unique=True)


class SpareImportBatch(Base):
    __tablename__ = "spare_import_batches"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    mode: Mapped[str] = mapped_column(String(12))
    lang: Mapped[str] = mapped_column(String(5))
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(12), default="draft", server_default="draft")
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SpareIssue(Base):
    """Durable source questions and self-check findings, never stock movements."""
    __tablename__ = "spare_issues"
    __table_args__ = (UniqueConstraint("department_id", "source_key"),
                     CheckConstraint("status IN ('open', 'resolved')", name="valid_issue_status"))
    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True)
    source_key: Mapped[str] = mapped_column(String(180))
    origin: Mapped[str] = mapped_column(String(20), default="manual", server_default="manual", index=True)
    visibility: Mapped[str] = mapped_column(String(12), default="department", server_default="department")
    category: Mapped[str] = mapped_column(String(20), default="other", server_default="other")
    problem: Mapped[str] = mapped_column(Text)
    note: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(String(12), default="open", server_default="open", index=True)
    source_file: Mapped[str | None] = mapped_column(String(255))
    source_sheet: Mapped[str | None] = mapped_column(String(128))
    source_row: Mapped[int | None] = mapped_column(Integer)
    raw: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")
    spare_id: Mapped[int | None] = mapped_column(ForeignKey("spare_parts.id"), index=True)
    equipment_id: Mapped[int | None] = mapped_column(ForeignKey("equipment.id"), index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # 人工标「已处理」时确认的是哪一版自检结果（问题、原始数据的指纹）；自检再查到一模一样的不重新打开
    ack_signature: Mapped[str | None] = mapped_column(String(64))


class DocumentReview(Base):
    """待确认的资料。原件暂存在私有目录，确认后仅保留本次新增关联供撤销。"""
    __tablename__ = "document_reviews"

    token: Mapped[str] = mapped_column(String(32), primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    dept_id: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    data: Mapped[dict] = mapped_column(JSON)


class EquipmentDoc(Base):
    """设备资料：图纸、说明书等文件（用户 2026-12-15）。PDF / Word / 文本抽出文字分段存在 equipment_doc_chunks，
    给 AI 问答查；图片只存文件，CAD 原文由浏览器读出。文件在 upload_dir/docs/ 下。"""

    __tablename__ = "equipment_docs"

    id: Mapped[int] = mapped_column(primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    title_zh: Mapped[str | None] = mapped_column(String(500))
    title_en: Mapped[str | None] = mapped_column(String(500))
    title_sr: Mapped[str | None] = mapped_column(String(500))
    sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    kind: Mapped[str] = mapped_column(String(12), default="manual", server_default="manual")  # manual / drawing / other
    filename: Mapped[str] = mapped_column(String(255))
    path: Mapped[str] = mapped_column(String(300))  # 相对 upload_dir
    content_type: Mapped[str] = mapped_column(String(120))
    size: Mapped[int] = mapped_column(Integer)
    pages: Mapped[int | None] = mapped_column(Integer)
    # ok = 抽到了文字 / unread = CAD 等浏览器读 / pending = 等后台读 / none = 没有文字 / failed = 读文件出错
    text_status: Mapped[str] = mapped_column(String(8), default="none", server_default="none")
    text_chars: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    deleted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EquipmentDocChunk(Base):
    """设备资料抽出来的文字，按页分段（每段最多约 1500 字），AI 问答按关键词查。"""

    __tablename__ = "equipment_doc_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    doc_id: Mapped[int] = mapped_column(ForeignKey("equipment_docs.id"), index=True)
    lang: Mapped[str | None] = mapped_column(String(2))  # NULL 原文，en / sr 译文
    page: Mapped[int | None] = mapped_column(Integer)
    seq: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)


class DrawingTranslation(Base):
    """一份资料的译文（用户 2026-12-24）：PDF 图纸在原位置换成英语 / 塞语，另存一份，原文件不动。逻辑在 drawing_translate.py。
    DXF / DWG 不在这里：由浏览器换字，只用 drawing_texts。"""

    __tablename__ = "drawing_translations"
    __table_args__ = (UniqueConstraint("doc_id", "lang"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    doc_id: Mapped[int] = mapped_column(ForeignKey("equipment_docs.id"), index=True)
    lang: Mapped[str] = mapped_column(String(2))  # en / sr
    # pending 排队 / running 正在做 / done / skipped 已有这种语言的版本 / none 没有中文可译 / failed
    status: Mapped[str] = mapped_column(String(8), default="pending", server_default="pending", index=True)
    reason: Mapped[str | None] = mapped_column(String(20))  # 失败原因的代码，界面翻成三语
    path: Mapped[str | None] = mapped_column(String(300))  # 译文文件，相对 upload_dir
    indexed_path: Mapped[str | None] = mapped_column(String(300))  # 已尝试读文字的译文，换文件后才重读
    anyway: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # 已有外文版也照样翻译
    redo: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # 重新翻译：不用以前存的译文
    info: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")  # 换了几条、保留几条、哪几页已有外文版……
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    not_before: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class DrawingText(Base):
    """图纸上的一条文字和它的译文。全厂共用：同样的文字（旁边的外文也一样）只翻译一次。"""

    __tablename__ = "drawing_texts"
    __table_args__ = (UniqueConstraint("lang", "key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lang: Mapped[str] = mapped_column(String(2))
    key: Mapped[str] = mapped_column(String(64))  # sha256(文字 + 旁边的外文)
    text: Mapped[str] = mapped_column(Text)
    near: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(String(8), default="pending", server_default="pending", index=True)  # pending / ok / skip 已有译文 / failed
    full: Mapped[str] = mapped_column(Text, default="", server_default="")
    short: Mapped[str] = mapped_column(Text, default="", server_default="")
    redo: Mapped[bool] = mapped_column(default=False, server_default=false())  # 重翻时只复用术语和人工译文
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AiQuestion(Base):
    """AI 智能问答的每一次提问和回答（用户 2026-12-15）：用来以后改进回答（👍 / 👎）。"""

    __tablename__ = "ai_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"))
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text, default="", server_default="")
    lang: Mapped[str] = mapped_column(String(5))
    tools: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")  # 查了哪些数据：[{name, args}]
    status: Mapped[str] = mapped_column(String(8), default="ok", server_default="ok")  # ok / failed
    error: Mapped[str | None] = mapped_column(Text)
    tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    rating: Mapped[int | None] = mapped_column(Integer)  # 1 = 有用 / -1 = 没用
    # AI 提出的改动 {kind, status: pending / applied / cancelled, ops, changes, day}，提问的人确认后才执行（ai_changes.py）
    proposal: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class TopologyLedger(Base):
    """网络拓扑台账（用户 2026-12-22）：全厂一份，整份 JSON 存一行（设备、连接、待核对、光缆去向、词库……）。
    读写见 routers/topology.py；查询（AI 问答用）见 topology.py。数据只在数据库里，仓库里没有真实台账。"""

    __tablename__ = "topology_ledger"
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    id: Mapped[int] = mapped_column(primary_key=True)  # 只有 1
    version: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict] = mapped_column(JSON)
    template: Mapped[str | None] = mapped_column(Text)  # 导出 xlsx 用的模板（base64）；空 = 用自带的空模板
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    saved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


class TopologyVersion(Base):
    """网络拓扑台账的历史版本（每次保存一条，只留最近 100 个）。"""

    __tablename__ = "topology_versions"
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    version: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    data: Mapped[dict] = mapped_column(JSON)
    summary: Mapped[dict] = mapped_column(JSON)  # 改动摘要：{sheets: {devices: {added, changed, removed}}, settings: [...]}
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    saved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


class CameraTopology(Base):
    """监控视频拓扑图（用户 2026-12-22）：全厂一份，{nodes, device_max} 存一行。字段名见 camera_topology.py。
    读写见 routers/camera_topology.py。数据只在数据库里，仓库里没有真实的 IP 和照片。"""

    __tablename__ = "camera_topology"
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    id: Mapped[int] = mapped_column(primary_key=True)  # 只有 1
    version: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict] = mapped_column(JSON)
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    saved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


class CameraTopologyVersion(Base):
    """监控视频拓扑图的历史版本。页面每改一处就保存，同一个人 10 分钟内的连续保存合成一条；只留最近 100 条。"""

    __tablename__ = "camera_topology_versions"
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    version: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    data: Mapped[dict] = mapped_column(JSON)
    summary: Mapped[dict] = mapped_column(JSON)  # {added, changed, removed}
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)  # 这一条里第一次保存的时间
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    saved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


class CameraPhoto(Base):
    """监控视频拓扑图的照片：文件在 upload_dir/camera/，存进去就不再改（换照片 = 新编号），历史版本才能恢复。"""

    __tablename__ = "camera_photos"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)  # D01 或 p-<uuid>，和节点里的 photo_refs 对应
    path: Mapped[str] = mapped_column(String(300))  # 相对 upload_dir
    sha256: Mapped[str] = mapped_column(String(64))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


class CameraText(Base):
    """监控视频拓扑图里缺的译文（设备、区域、位置、备注），按原文存，后台翻译。
    只补空着的语言：图里人工填的译名在 camera_topology.data 里，永远优先。"""

    __tablename__ = "camera_texts"

    id: Mapped[int] = mapped_column(primary_key=True)
    shared: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # 只有明确是短标签的才共用
    source: Mapped[str] = mapped_column(String(500), unique=True)
    source_lang: Mapped[str] = mapped_column(String(5))
    text_zh: Mapped[str | None] = mapped_column(Text)
    text_sr: Mapped[str | None] = mapped_column(Text)
    text_en: Mapped[str | None] = mapped_column(Text)
    translation_status: Mapped[str] = mapped_column(String(20), default="pending")
    translation_attempts: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ExamQuestion(Base):
    __tablename__ = "exam_questions"
    __table_args__ = (
        UniqueConstraint("department_id", "code"),
        CheckConstraint("status IN ('draft','approved','disabled')", name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    code: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(12), server_default="draft")
    current_version: Mapped[int] = mapped_column(server_default="1")
    # API 的 version 是行版本，审核和停启用也参与并发控制。
    revision: Mapped[int] = mapped_column(server_default="1")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __mapper_args__ = {"version_id_col": revision}


class ExamImage(Base):
    __tablename__ = "exam_images"

    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)


class ExamQuestionVersion(Base):
    """只追加。各语种、选项、答案等在同一份快照中，图片按内容复用。"""
    __tablename__ = "exam_question_versions"
    __table_args__ = (UniqueConstraint("question_id", "version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("exam_questions.id"))
    version: Mapped[int]
    content: Mapped[dict] = mapped_column(JSON)
    image: Mapped[str | None] = mapped_column(ForeignKey("exam_images.digest"))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ExamReview(Base):
    """同一内容版本可多次核对，独立追加，重新启用和再次审核都不覆盖旧记录。"""
    __tablename__ = "exam_reviews"
    __table_args__ = (UniqueConstraint("version_id", "revision"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("exam_question_versions.id"))
    revision: Mapped[int]
    reviewed_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    approved_langs: Mapped[list] = mapped_column(JSON)


class ExamImportBatch(Base):
    __tablename__ = "exam_import_batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    payload: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    result: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


class Exam(Base):
    __tablename__ = "exams"
    __table_args__ = (
        CheckConstraint("status IN ('draft','published','closed')", name="status"),
        CheckConstraint("duration_min BETWEEN 1 AND 600", name="duration"),
        CheckConstraint("pass_percent BETWEEN 0 AND 100", name="pass_percent"),
        Index("ix_exams_close", "status", "closes_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True)
    title: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(12), server_default="draft")
    opens_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closes_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_min: Mapped[int]
    pass_percent: Mapped[int]
    team_ids: Mapped[list] = mapped_column(JSON)
    worker_ids: Mapped[list] = mapped_column(JSON)
    langs: Mapped[list] = mapped_column(JSON, default=list)
    show_answers: Mapped[bool] = mapped_column(default=True, server_default=true())  # 考完给不给考生看答案和解析
    shuffle_options: Mapped[bool] = mapped_column(default=True, server_default=true())
    shuffle_questions: Mapped[bool] = mapped_column(default=False, server_default=false())
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # 只在管理列表里收起，考生照样看得到
    revision: Mapped[int] = mapped_column(server_default="1")
    __mapper_args__ = {"version_id_col": revision}


class ExamItem(Base):
    __tablename__ = "exam_items"
    __table_args__ = (
        UniqueConstraint("exam_id", "position"),
        UniqueConstraint("exam_id", "question_id", name="uq_exam_items_question"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"))
    position: Mapped[int]
    question_id: Mapped[int] = mapped_column(ForeignKey("exam_questions.id"))
    version_id: Mapped[int | None] = mapped_column(ForeignKey("exam_question_versions.id"))
    # 同一版本可多次审核，固定发布当时的已核对语言。
    review_id: Mapped[int | None] = mapped_column(ForeignKey("exam_reviews.id"))
    override: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    override_reason: Mapped[str | None] = mapped_column(Text)
    override_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    override_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ExamAssignment(Base):
    __tablename__ = "exam_assignments"
    __table_args__ = (
        UniqueConstraint("exam_id", "worker_id"),
        CheckConstraint("status IN ('assigned','in_progress','submitted','absent','withdrawn')", name="status"),
        CheckConstraint("submit_kind IN ('manual','auto')", name="submit_kind"),
        Index("ix_exam_assignments_due", "status", "deadline_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"))
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id"), index=True)
    status: Mapped[str] = mapped_column(String(12), server_default="assigned")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submit_kind: Mapped[str | None] = mapped_column(String(6))
    option_order: Mapped[dict | None] = mapped_column(JSON)
    question_order: Mapped[list[int] | None] = mapped_column(JSON(none_as_null=True))  # ExamItem.id，空则按试卷顺序
    session: Mapped[str | None] = mapped_column(String(36))
    withdraw_reason: Mapped[str | None] = mapped_column(Text)


class ExamAnswer(Base):
    __tablename__ = "exam_answers"
    __table_args__ = (UniqueConstraint("assignment_id", "item_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("exam_assignments.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("exam_items.id"))
    value: Mapped[object | None] = mapped_column(JSON(none_as_null=True))
    seq: Mapped[int]
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ExamRuling(Base):
    __tablename__ = "exam_rulings"
    __table_args__ = (UniqueConstraint("item_id", "answer_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("exam_items.id"))
    answer_key: Mapped[str] = mapped_column(String(64))
    value: Mapped[list] = mapped_column(JSON)
    correct: Mapped[bool]
    ruled_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    ruled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ExamSuggestion(Base):
    __tablename__ = "exam_suggestions"
    __table_args__ = (
        UniqueConstraint("item_id", "answer_key"),
        CheckConstraint("verdict IN ('right','wrong','unsure')", name="verdict"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("exam_items.id"))
    answer_key: Mapped[str] = mapped_column(String(64))
    verdict: Mapped[str] = mapped_column(String(6))
    reason: Mapped[dict] = mapped_column(JSON)
    basis: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ExamComment(Base):
    __tablename__ = "exam_comments"
    __table_args__ = (
        CheckConstraint("status IN ('queued','running','done','failed')", name="status"),
        Index("ix_exam_comments_due", "status", "next_at"),
    )

    assignment_id: Mapped[int] = mapped_column(ForeignKey("exam_assignments.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(10), default="queued")
    attempts: Mapped[int] = mapped_column(default=0)
    next_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ai: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    manual: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    basis: Mapped[str | None] = mapped_column(String(64))
    error: Mapped[str | None] = mapped_column(String(100))
    edited_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Feedback(Base):
    """使用中遇到的问题和建议（顶栏「意见反馈」），系统管理员在「管理 → 意见反馈」处理。
    内容和回复各自三语；原文语言以模型判断为准，没翻译完的由定时任务重试。"""

    __tablename__ = "feedback"
    __table_args__ = (
        CheckConstraint("kind IN ('problem','suggestion')", name="kind"),
        CheckConstraint("status IN ('new','doing','done','declined')", name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[str] = mapped_column(String(36), unique=True)  # 网络不好重复提交时去重
    kind: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(10), default="new", index=True)
    content_zh: Mapped[str | None] = mapped_column(Text)
    content_sr: Mapped[str | None] = mapped_column(Text)
    content_en: Mapped[str | None] = mapped_column(Text)
    content_lang: Mapped[str] = mapped_column(String(5))
    reply_zh: Mapped[str | None] = mapped_column(Text)
    reply_sr: Mapped[str | None] = mapped_column(Text)
    reply_en: Mapped[str | None] = mapped_column(Text)
    reply_lang: Mapped[str | None] = mapped_column(String(5))
    translation_status: Mapped[str] = mapped_column(String(10), default="pending")  # pending / done / failed
    translation_attempts: Mapped[int] = mapped_column(Integer, default=0)
    page: Mapped[str] = mapped_column(String(300))  # 在哪个页面点的反馈（网址路径）
    device: Mapped[str] = mapped_column(String(10))  # computer / phone / app
    user_agent: Mapped[str] = mapped_column(String(300), default="")
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    handled_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))  # 最后处理的管理员
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FeedbackPhoto(Base):
    __tablename__ = "feedback_photos"

    id: Mapped[int] = mapped_column(primary_key=True)
    feedback_id: Mapped[int] = mapped_column(ForeignKey("feedback.id"), index=True)
    path: Mapped[str] = mapped_column(String(300))  # 相对 upload_dir


class SystemUpdate(Base):
    """更新记录：装过的每个版本一行，永久保留（系统设置 → 系统更新 → 更新记录）。只由 update_service 写。"""

    __tablename__ = "system_updates"

    id: Mapped[int] = mapped_column(primary_key=True)
    sha: Mapped[str] = mapped_column(String(40))
    version_date: Mapped[str | None] = mapped_column(String(40))  # 版本自己的日期（version.txt）；从旧操作记录补的没有
    from_sha: Mapped[str | None] = mapped_column(String(40))  # 从哪个版本更新来的；第一条没有
    installed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    by_name: Mapped[str | None] = mapped_column(String(100))  # 在网页上更新的管理员；空 = 在服务器上运行脚本更新的
    commits: Mapped[list | None] = mapped_column(JSON(none_as_null=True))  # [{title, date}]，新的在前；空 = 还没从 GitHub 取到


class WinccBot(Base):
    __tablename__ = "wincc_bots"
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    url_enc: Mapped[str] = mapped_column(Text)
    secret_enc: Mapped[str | None] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(default=False, server_default=false())
    lang: Mapped[str] = mapped_column(String(2))
    sources: Mapped[list[str]] = mapped_column(JSON)
    kinds: Mapped[list[str]] = mapped_column(JSON)
    topics: Mapped[list[str]] = mapped_column(JSON, default=list, server_default="[]")
    last_at: Mapped[int | None] = mapped_column(BigInteger)  # UTC 毫秒
    last_ok: Mapped[bool | None]
    last_error: Mapped[str | None] = mapped_column(String(300))


class WinccOutSelection:
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    enabled: Mapped[bool] = mapped_column(default=False, server_default=false())
    all_points: Mapped[bool] = mapped_column(default=False, server_default=false())
    point_ids: Mapped[list[int]] = mapped_column(JSON, default=list, server_default="[]")
    sources: Mapped[list[str]] = mapped_column(JSON, default=list, server_default="[]")


class WinccOutClient(WinccOutSelection, Base):
    __tablename__ = "wincc_out_clients"
    __table_args__ = {"sqlite_autoincrement": True}
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    digest: Mapped[str] = mapped_column(String(64), unique=True)
    hint: Mapped[str] = mapped_column(String(4))
    scopes: Mapped[list[str]] = mapped_column(JSON, server_default="[]")
    allowed_ips: Mapped[list[str]] = mapped_column(JSON, default=list, server_default="[]")
    expires_at: Mapped[int | None] = mapped_column(BigInteger)
    last_used_at: Mapped[int | None] = mapped_column(BigInteger)
    last_ip: Mapped[str | None] = mapped_column(String(45))
    created_at: Mapped[int] = mapped_column(BigInteger)


class WinccOutPush(WinccOutSelection, Base):
    __tablename__ = "wincc_out_pushes"
    __table_args__ = {"sqlite_autoincrement": True}
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    url_enc: Mapped[str] = mapped_column(Text)
    secret_enc: Mapped[str | None] = mapped_column(Text)
    interval_s: Mapped[int] = mapped_column(default=60, server_default="60")
    last_ok_at: Mapped[int | None] = mapped_column(BigInteger)
    last_try_at: Mapped[int | None] = mapped_column(BigInteger)
    last_error: Mapped[str | None] = mapped_column(String(200))


class WinccSource(Base):
    __tablename__ = "wincc_sources"
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    deleted: Mapped[bool] = mapped_column(default=False, server_default=false())

    code: Mapped[str] = mapped_column(String(1), primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    allowed_ip: Mapped[str] = mapped_column(String(45))
    enabled: Mapped[bool] = mapped_column(default=False, server_default=false())
    key_enc: Mapped[str | None] = mapped_column(Text)


class WinccPoint(Base):
    __tablename__ = "wincc_points"

    lo_delay: Mapped[int] = mapped_column(default=5, server_default="5")
    hi_delay: Mapped[int] = mapped_column(default=5, server_default="5")
    __table_args__ = (UniqueConstraint("source", "item_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(1))
    item_id: Mapped[str] = mapped_column(Text)
    alias: Mapped[str] = mapped_column(Text, default="")
    name_zh: Mapped[str] = mapped_column(Text, default="")
    name_sr: Mapped[str] = mapped_column(Text, default="")
    name_en: Mapped[str] = mapped_column(Text, default="")
    unit: Mapped[str] = mapped_column(Text, default="")
    kind: Mapped[str] = mapped_column(String(10))
    decimals: Mapped[int] = mapped_column(default=2, server_default="2")
    lo: Mapped[float | None] = mapped_column(Float)
    hi: Mapped[float | None] = mapped_column(Float)
    alarm: Mapped[bool] = mapped_column(default=False, server_default=false())
    active: Mapped[bool] = mapped_column(default=True, server_default=true())


class EquipmentPoint(Base):
    """设备关联的 WinCC 测点（多对多，迁移 0077）。读写在 routers/equipment_points.py。"""

    __tablename__ = "equipment_points"

    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id"), primary_key=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("wincc_points.id"), primary_key=True, index=True)
    part_id: Mapped[int | None] = mapped_column(ForeignKey("equipment_parts.id"), index=True)
    role: Mapped[str] = mapped_column(String(5), default="other", server_default="other")  # run / fault / other


class WinccPointTable(Base):
    __tablename__ = "wincc_point_tables"

    source: Mapped[str] = mapped_column(String(1), primary_key=True)
    version: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    # 采集端序号 → 永久点编号；即使改点名或重启也能解释旧包
    mapping: Mapped[dict] = mapped_column(JSON)


class WinccPartContent:
    version: Mapped[int] = mapped_column(Integer)
    name_zh: Mapped[str] = mapped_column(Text)
    name_sr: Mapped[str] = mapped_column(Text)
    name_en: Mapped[str] = mapped_column(Text)
    definition: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[int] = mapped_column(BigInteger)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)


class WinccPart(WinccPartContent, Base):
    __tablename__ = "wincc_parts"

    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(String(12), unique=True)
    active: Mapped[bool] = mapped_column(Boolean, server_default=true())


class WinccPartVersion(WinccPartContent, Base):
    __tablename__ = "wincc_part_versions"
    __table_args__ = (UniqueConstraint("part_id", "version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("wincc_parts.id", ondelete="CASCADE"))


class WinccPartImage(Base):
    __tablename__ = "wincc_part_images"

    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    mime: Mapped[str] = mapped_column(String(16))
    content: Mapped[bytes] = mapped_column(LargeBinary)


class WinccScreen(Base):
    __tablename__ = "wincc_screens"
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    html: Mapped[str | None] = mapped_column(Text, deferred=True)

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(default=1, server_default="1")
    name_zh: Mapped[str] = mapped_column(Text, default="")
    name_sr: Mapped[str] = mapped_column(Text, default="")
    name_en: Mapped[str] = mapped_column(Text, default="")
    sort: Mapped[int] = mapped_column(default=0, server_default="0")
    data: Mapped[dict] = mapped_column(JSON)


class WinccScreenCheck(Base):
    __tablename__ = "wincc_screen_checks"
    __table_args__ = (CheckConstraint("result IN ('ok', 'bad')", name="result"),)

    screen_id: Mapped[int] = mapped_column(ForeignKey("wincc_screens.id", ondelete="CASCADE"), primary_key=True)
    item_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    sig: Mapped[str] = mapped_column(String(64))
    result: Mapped[str] = mapped_column(String(3))
    note: Mapped[str] = mapped_column(String(300), server_default="")
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    at: Mapped[int] = mapped_column(BigInteger)  # UTC 毫秒，同 WinccEvent


class WinccTrendGroup(Base):
    __tablename__ = "wincc_trend_groups"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60), server_default="")  # 空名保留给上次查看的曲线
    point_ids: Mapped[list] = mapped_column(JSON, server_default="[]")
    span: Mapped[int] = mapped_column(server_default="3600")


class WinccReport(Base):
    __tablename__ = "wincc_reports"
    plant_id: Mapped[int | None] = mapped_column(ForeignKey("plants.id"))

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(10))
    time: Mapped[str] = mapped_column(String(5))
    lang: Mapped[str] = mapped_column(String(2))
    point_ids: Mapped[list] = mapped_column(JSON)
    feishu: Mapped[bool] = mapped_column(default=False, server_default=false())
    enabled: Mapped[bool] = mapped_column(default=False, server_default=false())
    ai: Mapped[bool] = mapped_column(default=False, server_default=false())  # 末尾附 AI 总结（wincc/ai.py）
    last_period: Mapped[int | None] = mapped_column(BigInteger)


class WinccEvent(Base):
    __tablename__ = "wincc_events"

    duration_s: Mapped[int | None]

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))
    source: Mapped[str] = mapped_column(String(1))
    point_id: Mapped[int | None]
    value: Mapped[float | None] = mapped_column(Float)
    limit: Mapped[float | None] = mapped_column(Float)
    at: Mapped[int] = mapped_column(BigInteger, index=True)


class WinccAlarmContent:
    at: Mapped[int] = mapped_column(BigInteger)
    sev: Mapped[int]
    acked: Mapped[bool]
    text: Mapped[str] = mapped_column(String(300))
    src: Mapped[str] = mapped_column(String(80))
    cond: Mapped[str] = mapped_column(String(80))
    cls: Mapped[str] = mapped_column(String(80))
    typ: Mapped[str] = mapped_column(String(80))
    area: Mapped[str] = mapped_column(String(80))


class WinccAlarm(WinccAlarmContent, Base):
    __tablename__ = "wincc_alarms"

    source: Mapped[str] = mapped_column(String(1), primary_key=True)
    key: Mapped[str] = mapped_column(String(16), primary_key=True)
    version: Mapped[str] = mapped_column(String(64))
    # 两个无符号 64 位整数按大端拼接，按字节比较就是会话、序号顺序。
    packet_order: Mapped[bytes] = mapped_column(LargeBinary(16))
    since: Mapped[int] = mapped_column(BigInteger)
    started: Mapped[int] = mapped_column(BigInteger)  # since 未知时用 at
    closed: Mapped[str | None] = mapped_column(String(4))
    closed_at: Mapped[int | None] = mapped_column(BigInteger, index=True)  # 服务器收到恢复的时间

    __table_args__ = (
        Index("ix_wincc_alarms_open", source, version, started, key,
              sqlite_where=closed_at.is_(None), postgresql_where=closed_at.is_(None)),
    )


class WinccAlarmLog(WinccAlarmContent, Base):
    __tablename__ = "wincc_alarm_log"
    __table_args__ = (
        UniqueConstraint("source", "eid"),
        Index("ix_wincc_alarm_log_time", "at", "id"),
        Index("ix_wincc_alarm_log_source_time", "source", "at", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    source: Mapped[str] = mapped_column(String(1))
    eid: Mapped[str] = mapped_column(String(16))
    kind: Mapped[str] = mapped_column(String(5))


class FaultSnapshot(Base):
    """移交链每台设备一份。曲线文件不可变，库中只指向最后成功写入的版本。"""

    __tablename__ = "fault_snapshots"
    __table_args__ = (
        UniqueConstraint("root_task_id", "equipment_id"),
        Index("ix_fault_snapshots_device_time", "equipment_id", "fault_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    root_task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"))
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id"))
    rev: Mapped[int] = mapped_column(default=1, server_default="1")
    fault_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fault_source: Mapped[str] = mapped_column(String(10))
    fault_set_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(10), default="empty", server_default="empty")
    ignored: Mapped[bool] = mapped_column(default=False, server_default=false())
    next_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    points: Mapped[list] = mapped_column(JSON)
    coverage: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")
    clock_offsets: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")
    path: Mapped[str | None] = mapped_column(Text)
    size: Mapped[int] = mapped_column(default=0, server_default="0")
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ExperienceCard(Base):
    """每条链、每台设备至多一张。部件和类别随末段读取，不另建引用。"""

    __tablename__ = "experience_cards"
    __table_args__ = (
        UniqueConstraint("task_id", "equipment_id"),
        Index("ix_experience_due", "status", "next_at"),
        Index("ix_experience_related", "equipment_id", "status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"))
    last_task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), index=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id"))
    rev: Mapped[int] = mapped_column(server_default="1")
    status: Mapped[str] = mapped_column(String(12), server_default="queued")
    reopened: Mapped[bool] = mapped_column(server_default=false())
    edited: Mapped[bool] = mapped_column(server_default=false())
    # 重开后待自动起草，或已排队仍须等待任务和日志静默。
    needs_draft: Mapped[bool] = mapped_column(server_default=false())
    source_lang: Mapped[str] = mapped_column(String(5), server_default="zh")
    fields: Mapped[dict] = mapped_column(JSON, server_default="{}")
    evidence: Mapped[dict] = mapped_column(JSON, server_default="{}")
    # 翻译完成后仍需按栏目取原文写审计
    field_langs: Mapped[dict] = mapped_column(JSON, server_default="{}")
    # 待译栏目 → 各自的原文语言
    pending: Mapped[dict] = mapped_column(JSON, server_default="{}")
    translation_status: Mapped[str] = mapped_column(String(10), server_default="done", index=True)
    attempts: Mapped[int] = mapped_column(server_default="0")
    next_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


from . import plant_owner  # noqa: E402,F401  注册归属同步，后台脚本也要生效
