from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class JournalLineIn(BaseModel):
    account_id: UUID
    contact_id: UUID | None = None
    project_id: UUID | None = None
    cost_center_id: UUID | None = None
    contract_id: UUID | None = None
    description: str | None = None
    debit: int = Field(strict=True, ge=0, le=9_000_000_000_000_000)
    credit: int = Field(strict=True, ge=0, le=9_000_000_000_000_000)


class JournalIn(BaseModel):
    entry_date: date
    description: str = Field(min_length=1, max_length=2000)
    lines: list[JournalLineIn] = Field(min_length=2, max_length=200)

    @model_validator(mode="after")
    def validate_balance(self):
        if any((line.debit > 0) == (line.credit > 0) for line in self.lines):
            raise ValueError("در هر ردیف دقیقاً یکی از بدهکار یا بستانکار باید مثبت باشد.")
        debit = sum(line.debit for line in self.lines)
        credit = sum(line.credit for line in self.lines)
        if debit <= 0 or debit != credit:
            raise ValueError("جمع بدهکار و بستانکار سند باید برابر و بزرگ‌تر از صفر باشد.")
        return self
