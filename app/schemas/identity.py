from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


class UserRegister(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if value.count("@") != 1 or "." not in value.rsplit("@", 1)[-1]:
            raise ValueError("ایمیل معتبر نیست.")
        return value

    @field_validator("full_name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("نام باید حداقل دو نویسه داشته باشد.")
        return normalized


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: str
    full_name: str
    is_active: bool
    created_at: datetime


class TokenRead(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class RegisterResponse(BaseModel):
    user: UserRead
    token: TokenRead


class LoginRequest(BaseModel):
    email: str
    password: str


class CompanyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    legal_name: str | None = Field(default=None, max_length=250)
    national_id: str | None = Field(default=None, max_length=20)
    economic_code: str | None = Field(default=None, max_length=30)
    currency_code: str = Field(default="IRR", min_length=3, max_length=3)

    @field_validator("name")
    @classmethod
    def normalize_company_name(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("نام باید حداقل دو نویسه داشته باشد.")
        return normalized

    @field_validator("currency_code")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()


class CompanyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    legal_name: str | None
    national_id: str | None
    economic_code: str | None
    currency_code: str
    is_active: bool
    created_at: datetime


class MembershipCreate(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    role: str = Field(default="accountant", min_length=1, max_length=80)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("role")
    @classmethod
    def normalize_role(cls, value: str) -> str:
        return value.strip().lower()


class MembershipRead(BaseModel):
    id: UUID
    company_id: UUID
    user: UserRead
    role: str | None
    status: str
    created_at: datetime | None = None
