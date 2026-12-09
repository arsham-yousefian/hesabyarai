"""Bounded XLSX imports, validated against the existing posting and chart rules."""

import json
import re
from collections import defaultdict
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from uuid import NAMESPACE_URL, uuid5
from zipfile import BadZipFile, ZipFile

from defusedxml.common import DefusedXmlException
from fastapi import HTTPException
from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.routes.chart import build_account
from app.models.accounting import Account, Contact, JournalEntry
from app.models.data_migration import MigrationReceipt
from app.schemas.chart import LOCAL_DIGITS, AccountCreate
from app.services.finance import FinanceError, Posting, create_journal
from app.web.finance_context import day

MAX_UPLOAD = 2 * 1024 * 1024
MAX_ROWS = 1000
SHEETS = {
    "accounts": ("code", "name", "parent_code", "account_type", "is_group"),
    "contacts": ("name", "type", "national_id", "phone", "email"),
    "opening": (
        "date",
        "account_code",
        "debit",
        "credit",
        "contact_national_id",
        "line_description",
    ),
    "journals": (
        "reference",
        "date",
        "description",
        "account_code",
        "debit",
        "credit",
        "contact_national_id",
        "line_description",
    ),
}


def export_template():
    workbook = Workbook()
    workbook.remove(workbook.active)
    for name, headings in SHEETS.items():
        sheet = workbook.create_sheet(name)
        sheet.append(headings)
        sheet.freeze_panes = "A2"
        for column in sheet.columns:
            sheet.column_dimensions[column[0].column_letter].width = 23
    stream = BytesIO()
    workbook.save(stream)
    return stream.getvalue()


def cell_text(cell):
    if cell.data_type in {"f", "e"}:
        raise FinanceError("فرمول یا سلول خطادار را با مقدار ثابت جایگزین کنید.")
    value = cell.value
    if isinstance(value, datetime):
        return value.date().isoformat()
    value = "" if value is None else str(value).strip()
    if len(value) > 400:
        raise FinanceError("طول مقدار سلول بیش از ۴۰۰ نویسه است.")
    return value


def read_workbook(data):
    if not data or len(data) > MAX_UPLOAD:
        raise FinanceError("فایل Excel باید حداکثر ۲ مگابایت باشد.")
    workbook = None
    try:
        with ZipFile(BytesIO(data)) as archive:
            entries = archive.infolist()
            if (
                len(entries) > 100
                or sum(x.file_size for x in entries) > 12 * 1024 * 1024
            ):
                raise FinanceError("ساختار فایل بیش از حد بزرگ است.")
        workbook = load_workbook(BytesIO(data), read_only=True, keep_links=False)
        if set(workbook.sheetnames) - SHEETS.keys():
            raise FinanceError("نام برگه‌ها را مطابق فایل الگو وارد کنید.")
        parsed = {}
        for sheet in workbook:
            columns = SHEETS[sheet.title]
            sheet.reset_dimensions()
            rows = sheet.iter_rows(max_col=len(columns) + 1)
            header = [cell_text(c).lower() for c in next(rows, ())]
            if header[-1:] != [""] or set(header[:-1]) != set(columns):
                raise FinanceError(
                    f"ستون‌های برگهٔ {sheet.title} را با الگو مقایسه کنید."
                )
            header.pop()
            parsed[sheet.title] = []
            for number, row in enumerate(rows, 2):
                try:
                    if number > MAX_ROWS + 1:
                        raise FinanceError("سقف تعداد سطرها رعایت نشده است.")
                    values = [cell_text(c) for c in row]
                    if values[-1]:
                        raise FinanceError("ستون اضافه را از برگه حذف کنید.")
                    if any(values):
                        parsed[sheet.title].append(
                            (number, dict(zip(header, values[:-1], strict=True)))
                        )
                except FinanceError as error:
                    raise FinanceError(
                        f"{sheet.title} · ردیف {number}: {error}"
                    ) from error
        if not any(parsed.values()):
            raise FinanceError("حداقل یک ردیف داده وارد کنید.")
        return parsed
    except (
        BadZipFile,
        DefusedXmlException,
        InvalidFileException,
        OSError,
        KeyError,
        ValueError,
        SyntaxError,
    ) as error:
        if isinstance(error, FinanceError):
            raise
        raise FinanceError("فایل XLSX سالم را از قالب حساب‌یار بسازید.") from error
    finally:
        if workbook:
            workbook.close()


def code(value):
    return value.translate(LOCAL_DIGITS).upper()


def amount(value):
    cleaned = value.translate(LOCAL_DIGITS).replace("٬", "").replace(",", "")
    if cleaned and not re.fullmatch(r"[0-9]{1,18}", cleaned):
        raise FinanceError("مبلغ باید عدد صحیح نامنفی در واحد پول شرکت باشد.")
    return int(cleaned or 0)


def import_accounts(ctx, rows, accounts):
    pending = {}
    for number, row in rows:
        try:
            account_code = code(row["code"])
            if account_code in accounts or account_code in pending:
                raise FinanceError("کد حساب تکراری است.")
            pending[account_code] = (number, row)
        except FinanceError as error:
            raise FinanceError(f"accounts · ردیف {number}: {error}") from error
    while pending:
        added = []
        for account_code, (number, row) in pending.items():
            parent_code = code(row["parent_code"])
            if parent_code in pending and parent_code not in accounts:
                continue
            try:
                parent = accounts.get(parent_code)
                if parent_code and parent is None:
                    raise FinanceError("کد حساب والد پیدا نشد.")
                group = row["is_group"].lower()
                if group not in {"", "true", "false", "0", "1"}:
                    raise FinanceError("برای گروهی بودن ۱ یا ۰ وارد کنید.")
                payload = AccountCreate(
                    code=account_code,
                    name=row["name"],
                    parent_id=parent.id if parent else None,
                    account_type=row["account_type"].lower() or None,
                    is_group=group in {"true", "1"} if group else not parent,
                )
                item = build_account(ctx.id, payload, ctx.db)
                ctx.db.flush()
                accounts[account_code] = item
                added.append(account_code)
            except HTTPException as error:
                raise FinanceError(
                    f"accounts · ردیف {number}: {error.detail}"
                ) from error
            except FinanceError as error:
                raise FinanceError(f"accounts · ردیف {number}: {error}") from error
            except ValueError as error:
                raise FinanceError(
                    f"accounts · ردیف {number}: کد، نوع یا نام حساب معتبر نیست."
                ) from error
        if not added:
            number = next(iter(pending.values()))[0]
            raise FinanceError(f"accounts · ردیف {number}: چرخه در حساب‌های والد.")
        for key in added:
            del pending[key]


def import_contacts(ctx, rows, contacts):
    for number, row in rows:
        identifier = code(row["national_id"])
        email = row["email"]
        kind = row["type"].lower() or "other"
        if (
            not row["name"]
            or len(row["name"]) > 200
            or row["type"]
            and kind not in {"customer", "supplier", "both", "other"}
            or len(identifier) > 20
            or len(row["phone"]) > 30
            or len(email) > 320
            or email
            and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)
        ):
            raise FinanceError(f"contacts · ردیف {number}: مشخصات شخص نامعتبر است.")
        if identifier and identifier in contacts:
            raise FinanceError(f"contacts · ردیف {number}: شناسهٔ ملی تکراری است.")
        item = Contact(
            company_id=ctx.id,
            name=row["name"],
            contact_type=kind,
            national_id=identifier or None,
            phone=row["phone"] or None,
            email=email or None,
        )
        ctx.db.add(item)
        if identifier:
            contacts[identifier] = [item]
    ctx.db.flush()


def import_documents(ctx, sheet, rows, accounts, contacts):
    groups = defaultdict(list)
    for number, row in rows:
        reference = row.get("reference", "opening")
        if not reference or len(reference) > 100:
            raise FinanceError(
                f"{sheet} · ردیف {number}: شمارهٔ مرجع لازم است (حداکثر ۱۰۰ نویسه)."
            )
        groups[reference].append((number, row))
    debit_total = credit_total = 0
    for reference, lines in groups.items():
        number, first = lines[0]
        try:
            on = day(first["date"])
            description = first.get("description", "افتتاحیهٔ انتقال از نرم‌افزار قبلی")
            postings = []
            for number, row in lines:
                if (
                    day(row["date"]) != on
                    or row.get("description", description) != description
                ):
                    raise FinanceError("تاریخ و شرح ردیف‌های یک سند باید یکسان باشند.")
                account = accounts.get(code(row["account_code"]))
                if account is None:
                    raise FinanceError("کد حساب پیدا نشد.")
                if sheet == "opening" and account.account_type in {
                    "revenue",
                    "expense",
                }:
                    raise FinanceError("افتتاحیه فقط حساب‌های دائمی را می‌پذیرد.")
                person = code(row["contact_national_id"])
                matches = contacts.get(person, []) if person else []
                if person and (len(matches) != 1 or not matches[0].is_active):
                    raise FinanceError("شناسهٔ ملی باید به یک شخص فعال اشاره کند.")
                if len(row["line_description"]) > 200:
                    raise FinanceError("شرح ردیف حداکثر ۲۰۰ نویسه است.")
                postings.append(
                    Posting(
                        account.id,
                        amount(row["debit"]),
                        amount(row["credit"]),
                        row["line_description"],
                        matches[0].id if matches else None,
                    )
                )
            debit = sum(row.debit for row in postings)
            credit = sum(row.credit for row in postings)
            if not debit or debit != credit:
                raise FinanceError("جمع بدهکار و بستانکار سند باید برابر و مثبت باشد.")
            source = "opening" if sheet == "opening" else "manual"
            entry_id = uuid5(
                NAMESPACE_URL, f"hesabyar:migration:{ctx.id}:{sheet}:{reference}"
            )
            if ctx.db.get(JournalEntry, entry_id):
                raise FinanceError("این شمارهٔ مرجع پیش‌تر وارد شده است.")
            if source == "opening" and ctx.db.scalar(
                select(JournalEntry.id)
                .where(
                    JournalEntry.company_id == ctx.id,
                    JournalEntry.source_type == "opening",
                    JournalEntry.is_void.is_(False),
                )
                .limit(1)
            ):
                raise FinanceError("پرونده قبلاً افتتاحیه دارد.")
            create_journal(
                ctx.db,
                ctx.id,
                ctx.user.id,
                on,
                description,
                postings,
                source=source,
                operation_id=entry_id,
            )
            debit_total += debit
            credit_total += credit
        except FinanceError as error:
            raise FinanceError(f"{sheet} · ردیف {number}: {error}") from error
    return len(groups), debit_total, credit_total


def import_workbook(ctx, parsed, *, preview):
    ctx.lock_for_write(post=True)
    canonical = {
        name: [row for _, row in rows] for name, rows in parsed.items() if rows
    }
    digest = sha256(
        json.dumps(canonical, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    prior = ctx.db.get(MigrationReceipt, (ctx.id, digest))
    if prior:
        return prior.summary, True
    ctx.db.info["audit_actor"] = ctx.user.id
    try:
        with ctx.db.begin_nested() as trial:
            accounts = {
                row.code: row
                for row in ctx.db.scalars(
                    select(Account).where(Account.company_id == ctx.id)
                )
            }
            contacts = defaultdict(list)
            for row in ctx.db.scalars(
                select(Contact).where(Contact.company_id == ctx.id)
            ):
                if row.national_id:
                    contacts[code(row.national_id)].append(row)
            import_accounts(ctx, parsed.get("accounts", []), accounts)
            import_contacts(ctx, parsed.get("contacts", []), contacts)
            opening, od, oc = import_documents(
                ctx, "opening", parsed.get("opening", []), accounts, contacts
            )
            journals, jd, jc = import_documents(
                ctx, "journals", parsed.get("journals", []), accounts, contacts
            )
            summary = {
                "accounts": len(parsed.get("accounts", [])),
                "contacts": len(parsed.get("contacts", [])),
                "opening": opening,
                "journals": journals,
                "debit": od + jd,
                "credit": oc + jc,
            }
            if preview:
                trial.rollback()
            else:
                ctx.db.add(
                    MigrationReceipt(
                        company_id=ctx.id,
                        digest=digest,
                        actor_id=ctx.user.id,
                        summary=summary,
                    )
                )
    except IntegrityError as error:
        raise FinanceError(
            "یکی از ردیف‌ها با داده‌های موجود پرونده تعارض دارد."
        ) from error
    if not preview:
        ctx.db.commit()
    return summary, False
