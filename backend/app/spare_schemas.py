"""Request models for workshop spare stock."""
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field
from .schemas import Trilingual, Lang, UUIDStr

Unit = Literal["piece", "set", "device", "m", "kg", "l"]

class SpareIn(BaseModel):
    code: str | None = Field(default=None, max_length=80)
    name: Trilingual
    lang: Lang = "zh"
    model: str = Field(default="", max_length=200)
    technical_parameters: str = Field(default="", max_length=10000)
    manufacturer: str = Field(default="", max_length=200)
    order_number: str = Field(default="", max_length=200)
    unit: Unit = "piece"
    minimum_qty: Decimal = Field(default=Decimal(0), ge=0, max_digits=18, decimal_places=3)
    equipment_ids: list[int] = Field(default_factory=list, max_length=200)
    note: Trilingual = Field(default_factory=Trilingual)
    is_active: bool = True

class SpareExpected(BaseModel):
    """编辑窗口打开时的原值，只带要改的栏目。"""
    code: str | None = None
    name: Trilingual | None = None
    model: str | None = None
    technical_parameters: str | None = None
    manufacturer: str | None = None
    order_number: str | None = None
    unit: str | None = None
    minimum_qty: Decimal | None = None
    equipment_ids: list[int] | None = None
    note: Trilingual | None = None
    is_active: bool | None = None
    no_part_note: str | None = None


class SpareUpdate(BaseModel):
    expected: SpareExpected | None = None
    code: str | None = Field(default=None, max_length=80)
    name: Trilingual | None = None
    lang: Lang | None = None
    model: str | None = Field(default=None, max_length=200)
    technical_parameters: str | None = Field(default=None, max_length=10000)
    manufacturer: str | None = Field(default=None, max_length=200)
    order_number: str | None = Field(default=None, max_length=200)
    unit: Unit | None = None
    minimum_qty: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=3)
    equipment_ids: list[int] | None = Field(default=None, max_length=200)
    note: Trilingual | None = None
    is_active: bool | None = None
    drop_missing_equipment: bool = False  # 人工点了「去掉这些无效设备」：连同已不存在的设备的关联一起清掉
    no_part_note: str | None = Field(default=None, max_length=500)  # 不对应设备部件的原因；"" 清空

class UnlinkIn(BaseModel):
    note: str = Field(min_length=1, max_length=500)  # 为什么不对应设备部件，例如「该设备已取消」

class UsageIn(BaseModel):
    client_id: UUIDStr
    spare_id: int
    balance_id: int | None = None
    quantity: Decimal = Field(gt=0, max_digits=18, decimal_places=3)
    task_id: int | None = None
    equipment_id: int | None = None
    worker_id: int | None = None
    note: str = Field(default="", max_length=1000)
    additional: bool = False

class ReceiveIn(BaseModel):
    client_id: UUIDStr
    location: str = Field(default="未分配", min_length=1, max_length=120)
    quantity: Decimal = Field(gt=0, max_digits=18, decimal_places=3)
    note: str = Field(default="", max_length=1000)

class CountIn(BaseModel):
    client_id: UUIDStr
    balance_id: int
    quantity: Decimal = Field(ge=0, max_digits=18, decimal_places=3)
    expected_version: int = Field(ge=0)
    note: str = Field(min_length=1, max_length=1000)

class TransferIn(BaseModel):
    client_id: UUIDStr
    from_balance_id: int
    location: str = Field(min_length=1, max_length=120)
    quantity: Decimal = Field(gt=0, max_digits=18, decimal_places=3)
    note: str = Field(default="", max_length=1000)

class ReturnIn(BaseModel):
    client_id: UUIDStr
    quantity: Decimal = Field(gt=0, max_digits=18, decimal_places=3)
    location: str | None = Field(default=None, max_length=120)
    note: str = Field(default="", max_length=1000)

class ReverseIn(BaseModel):
    client_id: UUIDStr
    note: str = Field(min_length=1, max_length=1000)
