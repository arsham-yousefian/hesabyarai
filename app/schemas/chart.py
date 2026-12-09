from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

AccountType = Literal["asset", "liability", "equity", "revenue", "expense"]
NormalBalance = Literal["debit", "credit"]

LOCAL_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


class AccountCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    code: str = Field(pattern=r"^[A-Z0-9][A-Z0-9._-]{0,39}$")
    name: str = Field(min_length=1, max_length=200)
    parent_id: UUID | None = None
    account_type: AccountType | None = None
    normal_balance: NormalBalance | None = None
    is_group: bool | None = None

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value):
        if isinstance(value, str):
            return value.translate(LOCAL_DIGITS).strip().upper()
        return value


class AccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=200)
    is_active: bool | None = None


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    parent_id: UUID | None
    code: str
    name: str
    account_type: AccountType
    normal_balance: NormalBalance
    level: int
    is_group: bool
    is_active: bool
    is_cash_equivalent: bool = False
    requires_contact: bool = False
    requires_project: bool = False
    requires_cost_center: bool = False


class DefaultAccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: UUID


class DefaultAccountRead(BaseModel):
    purpose: str
    label: str
    account_type: AccountType
    normal_balance: NormalBalance
    account_id: UUID | None


class ChartRead(BaseModel):
    role: str | None
    can_manage: bool
    accounts: list[AccountRead]
    defaults: list[DefaultAccountRead]
