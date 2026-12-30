from datetime import date, datetime, time, timezone
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


def _utc(d: datetime) -> datetime:
    # SQLite 读回来的是 naive 时间，库里统一存 UTC
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d


UTCDateTime = Annotated[datetime, AfterValidator(_utc)]

Lang = Literal["zh", "sr", "en"]
TaskKind = Literal["fault", "maintenance", "inspection", "other"]  # 故障维修 / 计划检修 / 巡查 / 其他
FaultCategory = Literal["electrical", "mechanical", "hydraulic", "lubrication", "instrument", "other"]
Role = Literal["admin", "staff"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TeamOut(ORM):
    id: int
    code: str
    name_zh: str
    name_sr: str
    name_en: str
    kind: str  # cycle / manual
    pattern: list[str] | None = None
    cycle_start: date | None = None
    holiday_off: bool = False
    is_main: bool = False
    sort_order: int = 0
    active_from: date | None = None
    active_to: date | None = None
    department_id: int | None = None


class DepartmentOut(ORM):
    id: int
    code: str
    name_zh: str
    name_sr: str
    name_en: str
    sort_order: int = 0
    is_active: bool = True
    default_fault_category: str | None = None  # 填设备检查结果时预先选上的故障类别
    workshop_id: int | None = None


class UserOut(ORM):
    id: int
    username: str
    full_name: str
    role: str
    team_id: int | None
    lang: str
    is_active: bool
    created_at: UTCDateTime
    worker_id: int | None = None
    must_change_password: bool = False
    last_login_at: UTCDateTime | None = None
    locked_until: UTCDateTime | None = None


class RoleBrief(BaseModel):
    id: int
    code: str
    name_zh: str
    name_sr: str
    name_en: str
    login_mode: str
    show_on_top: bool


class MeOut(UserOut):
    """当前用户：账号 + 角色 + 权限表（{权限: 范围}；管理员为全部 all）+ 本班组和合并显示的班组。"""
    role_info: RoleBrief | None = None
    perms: dict[str, str] = {}
    group_team_ids: list[int] = []
    department_id: int | None = None  # 自己的车间（系统管理员为空）
    can_switch_dept: bool = False  # 能不能在各车间之间切换（系统管理员、看任务范围为「全厂」的角色）
    manage_plants: list[str] = []  # 是哪些厂部的管理员（系统管理员为空：本来就都能管）
    manage_workshops: list[int] = []  # 能管哪些车间（含所管厂部下面的）
    home_department: int | None = None  # 自己名册所在的班组单位（department_id 是这次请求里当作「自己的」那个）
    area_departments: list[int] = []  # 以厂部 / 车间管理员身份能进的班组单位


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: MeOut


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=6, max_length=100)
    full_name: str = Field(min_length=1, max_length=100)
    role: Literal["admin"] = "admin"  # 这里只建系统管理员账号；名册里的人的账号在「员工名册」里开
    lang: Lang = "zh"


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    lang: Lang | None = None
    is_active: bool | None = None


class PasswordReset(BaseModel):
    password: str = Field(min_length=4, max_length=100)  # 管理账号至少 6 位、个人账号（点头像）至少 4 位，接口里按账号再查


class PasswordChange(BaseModel):
    old_password: str
    new_password: str = Field(min_length=4, max_length=100)  # 个人账号至少 6 位（接口里再查）；班组账号的个人密码至少 4 位


class MeUpdate(BaseModel):
    lang: Lang | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=100)


class ShiftConfigOut(ORM):
    """班次时间（各班组的循环在「班组管理」里各自设置）。"""
    day_start: time
    middle_start: time
    night_start: time


class ShiftConfigIn(BaseModel):
    day_start: time
    middle_start: time
    night_start: time


class HolidayIO(ORM):
    day: date
    name: str = ""
    kind: Literal["holiday", "workday"] = "holiday"


class ShiftSlot(BaseModel):
    shift_date: date
    kind: str
    start: datetime
    end: datetime
    team_ids: list[int]


class ShiftNow(BaseModel):
    now: datetime
    current: ShiftSlot
    next: ShiftSlot


class CalendarDay(BaseModel):
    day: date
    workday: bool
    shifts: dict[int, str]  # team_id -> day/middle/night/off
    changed: dict[int, str] = {}  # 整体调班的班组：team_id -> 原本的班次
    hours: dict[int, str] = {}  # 自定义上班时间的班组：team_id -> "07:00-12:00,14:00-17:00"（shifts 里是它算作的班）
    by_members: list[int] = []  # 班组本身休息、因为有成员被单独安排上班才算在班的班组


class AuditOut(ORM):
    id: int
    at: UTCDateTime
    user_id: int | None
    action: str
    entity: str
    entity_id: str
    field: str | None
    old_value: str | None
    new_value: str | None


# ---------------- 员工名册 ----------------
class WorkerOut(ORM):
    id: int
    name: str
    team_id: int | None
    is_active: bool
    avatar_url: str | None = None  # 没有头像时为空，前端显示名字
    role_id: int | None = None  # 空 = 成员
    department_id: int | None = None
    plant_id: int | None = None  # 厂部直属
    workshop_id: int | None = None  # 车间直属

    @model_validator(mode="before")
    @classmethod
    def _from_orm_with_avatar(cls, v):
        if hasattr(v, "avatar_path"):  # 数据库对象：头像路径 → 带签名的地址
            from .security import avatar_url

            return {"id": v.id, "name": v.name, "team_id": v.team_id, "is_active": v.is_active,
                    "role_id": v.role_id, "department_id": v.department_id,
                    "plant_id": v.plant_id, "workshop_id": v.workshop_id,
                    "avatar_url": avatar_url(v.id, v.avatar_path) if v.avatar_path else None}
        return v


class RosterWorkerOut(WorkerOut):
    employee_no: str | None = None
    extra: dict[str, str] = {}  # 自定义列 {列 id: 值}

    @model_validator(mode="before")
    @classmethod
    def _from_orm_with_avatar(cls, v):
        row = super()._from_orm_with_avatar(v)
        if hasattr(v, "avatar_path"):
            row.update(employee_no=v.employee_no, extra={str(k): str(x) for k, x in (v.extra or {}).items()})
        return row


class WorkerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    employee_no: str | None = Field(default=None, max_length=50)
    team_id: int | None = None
    department_id: int | None = None  # 没有班组时属于哪个车间（空 = 当前车间）
    direct: bool = False  # 公司 / 厂部 / 车间直属：workshop_id、plant_id 最多填一个
    plant_id: int | None = None
    workshop_id: int | None = None
    role_id: int | None = None
    extra: dict[str, str] = {}


class WorkerBulkCreate(BaseModel):
    names: list[str] = Field(min_length=1, max_length=500)
    team_id: int | None = None


class WorkerUpdate(BaseModel):
    role_id: int | None = None  # 角色（只有管理员能改）
    name: str | None = Field(default=None, min_length=1, max_length=100)
    employee_no: str | None = Field(default=None, max_length=50)
    team_id: int | None = None
    department_id: int | None = None  # 只对没有班组的人有用（有班组时跟着班组）
    direct: bool = False  # 调去公司 / 厂部 / 车间直属
    plant_id: int | None = None
    workshop_id: int | None = None
    is_active: bool | None = None
    extra: dict[str, str] | None = None  # 只改给出的列；值为空字符串 = 清空


# ---------------- 任务 ----------------
TaskStatus = Literal["not_started", "in_progress", "done", "handed_over", "discarded"]
UUIDStr = Annotated[str, Field(pattern=r"^[0-9a-fA-F-]{36}$")]


class Trilingual(BaseModel):
    zh: str | None = None
    sr: str | None = None
    en: str | None = None


class WorkPlanIn(BaseModel):
    mode: Literal["normal", "duration", "monthly"] = "normal"
    days: int | None = Field(default=None, ge=1, le=3650, strict=True)

    @model_validator(mode="before")
    @classmethod
    def legacy_annual(cls, value):
        # 旧手机发件箱里已经保存的年度检修统一归入月度检修。
        if isinstance(value, dict) and value.get("mode") == "annual":
            return {**value, "mode": "monthly"}
        return value


class WorkPlanOut(BaseModel):
    mode: Literal["duration", "monthly"]
    days: int | None = None
    starts_at: UTCDateTime | None = None
    due_at: UTCDateTime | None = None
    starts_on: date | None = None
    due_on: date | None = None
    starts_local: str | None = None
    due_local: str | None = None
    maintenance_window_id: int | None = None
    waiting: bool = False


DeviceResult = Literal["normal", "fixed", "pending"]


class TaskDeviceIn(BaseModel):
    """任务里的一台设备。result / part_id / fault_category 只改传了的（null = 清空）。"""
    equipment_id: int
    result: DeviceResult | None = None  # normal 正常 / fixed 有问题已处理 / pending 有问题待处理
    part_id: int | None = None
    fault_category: FaultCategory | None = None


class TaskDevicesIn(BaseModel):
    devices: list[TaskDeviceIn] = Field(max_length=1000)


class TaskCreate(BaseModel):
    work_plan: WorkPlanIn | None = None
    planned_at: datetime | None = None
    lead_minutes: int = Field(default=30, ge=0, le=720)
    plan_auto: bool = False
    client_id: UUIDStr
    content: str = Field(min_length=1, max_length=5000)
    lang: Lang
    team_id: int | None = None  # 班长忽略此字段，固定为本班组；管理员必填
    team_chosen: bool = False  # True = 录的人特意选了班组：就归它；False = 表单默认的，按录的人此刻的班算
    shift_date: date | None = None
    shift_kind: Literal["day", "middle", "night"] | None = None
    worker_ids: list[int] = Field(default_factory=list, max_length=200)
    lead_worker_id: int | None = None  # 带队人员（可不填）
    equipment_ids: list[int] = Field(default_factory=list, max_length=1000)
    devices: list[TaskDeviceIn] | None = Field(default=None, max_length=1000)  # 设备和各自的检查结果（按顺序）
    equipment_id: int | None = None  # 旧客户端：只关联一台
    kind: TaskKind = "other"  # 任务类型
    transferable: bool = True  # False = 不可移交，一直留在本班组
    status: Literal["not_started", "in_progress", "done"] = "not_started"
    start_at: datetime | None = None
    end_at: datetime | None = None
    leftover: str | None = Field(default=None, max_length=5000)
    recorded_at: datetime | None = None  # 离线草稿的本地保存时间

    @model_validator(mode="after")
    def check_shift(self):
        if (self.shift_date is None) != (self.shift_kind is None):
            raise ValueError("shift_date and shift_kind must be provided together")
        return self


class TaskUpdate(BaseModel):
    work_plan: WorkPlanIn | None = None
    planned_at: datetime | None = None
    lead_minutes: int = Field(default=30, ge=0, le=720)
    plan_auto: bool = False
    content: str | None = Field(default=None, min_length=1, max_length=5000)
    leftover: str | None = Field(default=None, max_length=5000)
    lang: Lang | None = None  # 修改后的内容文字是哪种语言（默认用户界面语言）
    leftover_lang: Lang | None = None  # 遗留问题文字的语言（默认同 lang）
    worker_ids: list[int] | None = Field(default=None, max_length=200)
    lead_worker_id: int | None = None  # 传了就改（null = 去掉带队人），不传不改
    equipment_part_id: int | None = None  # 旧客户端：第一台设备的部件
    fault_category: FaultCategory | None = None  # 旧客户端：第一台设备的故障类别
    equipment_ids: list[int] = Field(default_factory=list, max_length=1000)
    devices: list[TaskDeviceIn] | None = Field(default=None, max_length=1000)  # 传了就按它改设备和各自的结果
    equipment_id: int | None = None  # 传了就改（null = 不关联设备），不传不改
    kind: TaskKind | None = None
    transferable: bool | None = None  # 传了就改
    start_at: datetime | None = None
    end_at: datetime | None = None
    # 原文改了以后：True 重新翻译（覆盖人工校对的译文）；False 保留现有译文
    retranslate: bool = True


class HandoverRequest(BaseModel):
    task_ids: list[int] = Field(min_length=1, max_length=200)
    end_at: datetime | None = None
    to_team_id: int | None = None  # 不填则用系统建议的接班班组
    note: str | None = Field(default=None, max_length=5000)
    lang: Lang | None = None


class DiscardRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=5000)
    lang: Lang | None = None


class HandoverDefault(BaseModel):
    team_id: int
    to_team_id: int | None
    segment_end_default: datetime | None = None


class WorkPeriodIO(BaseModel):
    start_at: datetime
    end_at: datetime | None = None  # 空 = 到这一段结束（只能是最后一段）


class SegmentWorker(BaseModel):
    id: int
    name: str
    lead: bool
    periods: list[WorkPeriodIO] | None  # None = 按这一段的起止时间（默认）
    hours: float | None


HandoverKind = Literal["handover", "continue"]


class TaskSegment(BaseModel):
    kind: HandoverKind | None = None
    round_no: int | None = None
    paused: bool = False
    continued: bool = False
    id: int
    shift_date: date
    shift_kind: str
    team_id: int
    lead: str | None
    participants: list[str]
    start_at: datetime | None
    end_at: datetime | None
    hours: float | None  # 这一段的时长（结束 − 开始）
    person_hours: float | None  # 这一段所有人的工时之和
    workers: list[SegmentWorker]
    can_edit: bool  # 能不能用「修改这一段」（已移交 / 已完成要「修改已完成任务」权限）
    status: TaskStatus


class TaskSegments(BaseModel):
    segments: list[TaskSegment]
    total_hours: float
    total_person_hours: float


class SegmentEdit(BaseModel):
    """修改一段：起止时间、带队人、参与人员、每个人单独设的时间（不在 periods 里的人 = 按整段）。"""
    start_at: datetime
    end_at: datetime | None = None
    lead_worker_id: int | None = None
    worker_ids: list[int] = Field(default_factory=list, max_length=200)
    periods: dict[int, list[WorkPeriodIO]] = Field(default_factory=dict)


class HandoverInfo(BaseModel):
    kind: HandoverKind = "handover"
    team_id: int  # 对方班组（移入：来自哪个班组；移出：交给哪个班组）
    task_id: int  # 对方任务
    default_team_id: int | None
    note: str | None
    note_lang: str | None
    by_name: str
    at: UTCDateTime


class SettingsIO(BaseModel):
    overdue_hours: int = Field(ge=1, le=24 * 60)
    overdue_handovers: int = Field(ge=1, le=100)


class TaskStatusChange(BaseModel):
    end_at: datetime | None = None
    status: Literal["not_started", "in_progress", "done"]
    # 离线时点的：expect = 点的时候看到的状态（服务器上已经变了就拒绝，不覆盖别人的操作）；
    # at = 实际点的时间（开始 / 完成时间按它记，最多往前 3 天）
    expect: Literal["not_started", "in_progress", "done"] | None = None
    at: datetime | None = None
    # 这一段还没有开始时间时（例如移交过来的），点开始 / 完成的人自己选的开始时间
    start_at: datetime | None = None


class AttachmentOut(BaseModel):
    id: int
    client_id: str
    filename: str
    width: int
    height: int
    taken_at: UTCDateTime
    taken_at_source: str
    uploaded_by: int
    uploaded_by_name: str
    uploaded_at: UTCDateTime
    url_thumb: str
    url_view: str
    url_original: str
    can_delete: bool = False


class ProjectBrief(BaseModel):
    id: int
    name: Trilingual
    source_lang: str
    transferable: bool
    done: int
    total: int


class TaskDeviceOut(BaseModel):
    equipment: "EquipmentBrief"
    result: DeviceResult | None = None
    part_id: int | None = None
    part: Trilingual | None = None
    fault_category: FaultCategory | None = None
    classify_source: Literal["ai", "manual"] | None = None


class EquipmentBrief(BaseModel):
    id: int
    code: str
    name: Trilingual
    source_lang: str


class TaskPause(BaseModel):
    action: Literal["pause", "resume"] = "pause"
    end_at: datetime | None = None


class TaskContinue(BaseModel):
    end_at: datetime | None = None
    team_id: int | None = None


class TaskTakeover(BaseModel):
    start_at: datetime | None = None
    lang: Lang | None = None


class TakeoverInfo(BaseModel):
    phase: Literal["preview", "ready"]
    to_team_id: int
    shift_date: date
    shift_kind: str
    auto_at: UTCDateTime


class TaskShift(BaseModel):
    shift_date: date
    shift_kind: str


class TaskOut(BaseModel):
    takeover: TakeoverInfo | None = None
    current_shift: TaskShift | None = None  # 不可移交、留到后面的班接着做：班组现在的班次（shift_date / shift_kind 仍是原来的）
    work_plan: WorkPlanOut | None = None
    paused: bool = False
    taken_over: bool = False  # 移交过来、前面已经开始干过：显示为进行中
    continued: bool = False
    round_no: int | None = None
    continue_end_default: UTCDateTime | None = None
    shift_over: bool = False  # 进行中、而这一段所属的班已经下班了（昨天留下的）：前端把「接着干」放在最前面
    can_continue: bool = False
    can_assign_round: bool = False
    continuation_teams: list[int] = Field(default_factory=list)
    id: int
    client_id: str
    content: Trilingual
    source_lang: str
    leftover: Trilingual
    leftover_source_lang: str | None
    translation_status: str
    translation_error: str | None
    manual_fields: list[str]
    team_id: int
    origin_team_id: int
    source_task_id: int | None
    inspection_id: int | None = None
    inspection_name: str | None = None
    status: str
    shift_date: date
    shift_kind: str
    start_at: UTCDateTime | None
    end_at: UTCDateTime | None
    confirmed_by: int | None
    confirmed_by_name: str | None
    confirmed_at: UTCDateTime | None
    created_by: int
    created_by_name: str
    updated_by: int
    updated_by_name: str
    recorded_at: UTCDateTime
    created_at: UTCDateTime
    updated_at: UTCDateTime
    lead: WorkerOut | None = None  # 带队人员
    workers: list[WorkerOut]  # 参与人员（不含带队人）
    attachments: list[AttachmentOut]
    can_edit: bool  # = perms.edit
    can_correct: bool = False  # 能否校对译文
    # 当前用户对这条任务能做什么：edit / status（开始、完成）/ handover / discard / photo（传照片）/ correct（校对译文）
    perms: dict[str, bool] = {}
    project: "ProjectBrief | None" = None  # 属于哪个项目（子项目）
    # 第一台设备的部件 / 类别（旧页面用；新页面看 devices）
    equipment_part_id: int | None = None
    equipment_part: Trilingual | None = None
    fault_category: FaultCategory | None = None
    classify_source: Literal["ai", "manual"] | None = None
    devices: list["TaskDeviceOut"] = Field(default_factory=list)  # 每台设备和它的检查结果
    equipment_ids: list[int] = Field(default_factory=list)
    equipments: list[EquipmentBrief] = Field(default_factory=list)
    equipment: EquipmentBrief | None = None  # 关联的设备
    kind: str = "other"  # 任务类型：fault / maintenance / inspection / other
    log_count: int = 0  # 整条移交链上的班次日志条数（不含删掉的）
    transferable: bool = True  # 能不能移交（任务自己的设置，且项目子项目时项目也可移交）
    # 移交 / 废弃 / 警示
    chain_started_at: UTCDateTime
    visible_from: UTCDateTime | None = None  # 预订和计划子项目：这之前不在待办里出现
    handover_count: int
    age_hours: float
    late_start: bool = False
    plan_auto: bool = False
    overdue: bool
    handover_in: HandoverInfo | None
    handover_out: HandoverInfo | None
    discard_reason: Trilingual
    discard_reason_lang: str | None
    discarded_by_name: str | None
    discarded_at: UTCDateTime | None


class TaskPage(BaseModel):
    items: list[TaskOut]
    total: int


class HistoryOut(AuditOut):
    user_name: str | None
    equipment_codes: dict[int, str] = {}
    part_names: dict[int, str] = {}


class BoardProject(BaseModel):
    """交接班里「小项目由当班自己添加」的项目（例如停送电）：本班往里加小项目。"""
    id: int
    name: "Trilingual"
    source_lang: str = "zh"
    team_id: int
    shift_date: date | None = None
    shift_kind: str | None = None
    total: int
    done: int
    open: int = 0
    closed: bool = False  # 小项目全做完了 → 放在「本班完成」里
    can_add: bool


class BoardOut(BaseModel):
    team_id: int  # 主班组（合并时是倒班班组）
    team_ids: list[int]  # 本块包含的班组（常白班合并时有两个）
    shift_date: date  # 本班组当前（或下一个）班次
    shift_kind: str
    on_duty: bool
    prev_team_ids: list[int]  # 上一班（交给本班组的班组）
    next_team_id: int | None  # 默认移交对象
    incoming: list[TaskOut] = Field(default_factory=list)
    received: list[TaskOut]  # 别的班组移交过来、尚未完成
    todo: list[TaskOut]  # 本班组自己的未完成任务
    planned: list[TaskOut] = Field(default_factory=list)
    done_recent: list[TaskOut]  # 本班完成的（不在班时：它上一个班完成的）
    done_shift_date: date  # done_recent 对应的班次
    done_shift_kind: str
    projects: list[BoardProject] = []
    previous_done: list[TaskOut] = Field(default_factory=list)
    previous_projects: list[BoardProject] = Field(default_factory=list)
    previous_shift_date: date | None = None
    previous_shift_kind: str | None = None
    previous_team_ids: list[int] = Field(default_factory=list)


# ---------------- 翻译 / 术语表 ----------------
class ManualTranslation(BaseModel):
    field: Literal["content", "leftover", "discard_reason"]
    lang: Lang
    text: str = Field(min_length=1, max_length=5000)


class TranslationStatus(BaseModel):
    configured: bool
    model: str
    counts: dict[str, int]


class GlossaryIn(BaseModel):
    zh: str = Field(min_length=1, max_length=200)
    sr: str = Field(min_length=1, max_length=200)
    en: str = Field(min_length=1, max_length=200)
    category: str = Field(default="", max_length=50)
    note: str = Field(default="", max_length=200)


class GlossaryOut(GlossaryIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    updated_at: UTCDateTime


class ImportResult(BaseModel):
    added: int
    updated: int
    skipped: int


TaskDeviceOut.model_rebuild()
TaskOut.model_rebuild()
