"""Company-scoped accounting facts and persistent conversations shared by both UIs."""

import json
from datetime import UTC, date, datetime

from fastapi import HTTPException
from sqlalchemy import case, func, select, or_

from app.ai.providers import generate_financial_answer
from app.models.accounting import Account, Contact, JournalEntry, JournalLine
from app.models.ai_workspace import AIConversation, AIMessage
from app.models.finance import BankMovement
from app.models.identity import Company
from app.services import finance


def monthly_trend(db, company_id):
    today = date.today()
    current = today.year * 12 + today.month - 1
    first_year, first_month = divmod(current - 11, 12)
    last_year, last_month = divmod(current + 1, 12)
    month = func.date_trunc("month", JournalEntry.entry_date)
    monthly = db.execute(
        select(
            month.label("month"),
            func.sum(
                case(
                    (
                        Account.account_type == "revenue",
                        JournalLine.credit - JournalLine.debit,
                    ),
                    else_=0,
                )
            ).label("revenue"),
            func.sum(
                case(
                    (
                        Account.account_type == "expense",
                        JournalLine.debit - JournalLine.credit,
                    ),
                    else_=0,
                )
            ).label("expense"),
        )
        .select_from(JournalEntry)
        .join(
            JournalLine,
            (JournalLine.company_id == JournalEntry.company_id)
            & (JournalLine.journal_entry_id == JournalEntry.id),
        )
        .join(
            Account,
            (Account.company_id == JournalLine.company_id)
            & (Account.id == JournalLine.account_id),
        )
        .where(
            JournalEntry.company_id == company_id,
            JournalEntry.status == "posted",
            or_(JournalEntry.source_type.is_(None), JournalEntry.source_type.not_in(["closing", "closing_reversal"])),
            JournalEntry.entry_date >= date(first_year, first_month + 1, 1),
            JournalEntry.entry_date < date(last_year, last_month + 1, 1),
        )
        .group_by(month)
        .order_by(month.desc())
        .limit(12)
    ).all()
    amounts = {
        r.month.date().isoformat()[:7]: (int(r.revenue), int(r.expense))
        for r in monthly
    }
    result = []
    for offset in range(12):
        year, month_number = divmod(current - 11 + offset, 12)
        key = date(year, month_number + 1, 1).isoformat()[:7]
        revenue, expense = amounts.get(key, (0, 0))
        result.append(
            {
                "month": key,
                "revenue": revenue,
                "expense": expense,
                "net_profit": revenue - expense,
            }
        )
    return result


def company_context(db, company_id):
    company = db.get(Company, company_id)
    balances = finance.report_balances(db, company_id)
    rows = [
        {
            "account_id": str(r.id),
            "code": r.code,
            "account": r.name,
            "type": r.account_type,
            "debit": int(r.debit or 0),
            "credit": int(r.credit or 0),
        }
        for r in balances
    ]
    performance = finance.report_balances(db, company_id, performance=True)
    revenue = sum(int(r.credit-r.debit) for r in performance if r.account_type == "revenue")
    expense = sum(int(r.debit-r.credit) for r in performance if r.account_type == "expense")
    defaults = finance.defaults_for(db, company_id)
    treasury = {str(key) for key in finance.treasury_ids(db, company_id)}
    posted = (
        db.scalar(
            select(func.count(JournalEntry.id)).where(
                JournalEntry.company_id == company_id, JournalEntry.status == "posted"
            )
        )
        or 0
    )
    contacts = (
        db.scalar(
            select(func.count(Contact.id)).where(
                Contact.company_id == company_id, Contact.is_active.is_(True)
            )
        )
        or 0
    )
    entries = db.scalars(
        select(JournalEntry)
        .where(JournalEntry.company_id == company_id, JournalEntry.status == "posted")
        .order_by(JournalEntry.entry_date.desc(), JournalEntry.entry_number.desc())
        .limit(20)
    ).all()
    invoices = []
    receivables = payables = overdue_receivables = 0
    for invoice, name, paid in finance.open_invoices(db, company_id):
        if not invoice.journal_id:
            continue
        # PostgreSQL SUM(bigint) returns Decimal; money is stored in whole base units.
        # Normalize before both JSON serialization and fact aggregation, without floats.
        remaining = max(0, int(invoice.amount) - int(paid))
        receivables += remaining if invoice.direction == "sale" else 0
        payables += remaining if invoice.direction == "purchase" else 0
        overdue = invoice.due_date < date.today()
        overdue_receivables += (
            remaining if overdue and invoice.direction == "sale" else 0
        )
        if remaining:
            invoices.append(
                {
                    "number": invoice.number,
                    "party": name,
                    "direction": invoice.direction,
                    "due_date": invoice.due_date.isoformat(),
                    "remaining": remaining,
                    "overdue": overdue,
                }
            )
    unmatched = (
        db.scalar(
            select(func.count(BankMovement.id)).where(
                BankMovement.company_id == company_id, BankMovement.line_id.is_(None)
            )
        )
        or 0
    )
    expense_accounts = sorted(
        (r for r in rows if r["type"] == "expense"),
        key=lambda r: r["debit"] - r["credit"],
        reverse=True,
    )
    summary = {
        "as_of": date.today().isoformat(),
        "company": company.name,
        "currency": company.currency_code,
        "period": "تمام دوره‌های ثبت‌شده در دفتر",
        "posted_entries": int(posted),
        "active_contacts": int(contacts),
        "revenue": revenue,
        "expense": expense,
        "net_profit": revenue - expense,
        "cash_and_bank": sum(
            r["debit"] - r["credit"] for r in rows if r["account_id"] in treasury
        ),
        "receivables": receivables,
        "payables": payables,
        "overdue_receivables": overdue_receivables,
        "account_balances": rows[:80],
        "accounts_truncated": len(rows) > 80,
        "trial_debit": sum(r["debit"] for r in rows),
        "trial_credit": sum(r["credit"] for r in rows),
        "recent_entries": [
            {
                "id": str(e.id),
                "number": e.entry_number,
                "date": e.entry_date.isoformat(),
                "description": e.description,
            }
            for e in entries
        ],
        "open_invoices": sorted(invoices, key=lambda r: r["due_date"])[:40],
        "invoices_truncated": len(invoices) > 40,
        "unmatched_bank_movements": int(unmatched),
        "largest_expense_accounts": expense_accounts[:10],
        "anomaly_basis": "بیشترین هزینه‌های ثبت‌شده؛ تشخیص آماری ناهنجاری نیازمند سابقه و آستانه است",
        "monthly_trend": monthly_trend(db, company_id),
        "source": "posted_journal_entries_only",
    }
    return json.dumps(summary, ensure_ascii=False), summary


def factual_answer(facts, question):
    """Human-readable facts also remain usable when a model is offline."""
    unit = "ریال" if facts["currency"] == "IRR" else facts["currency"]
    amount = lambda n: f"{n:,} {unit}"
    lines = [
        f"شرکت {facts['company']}؛ منبع محاسبات {facts['posted_entries']} سند قطعی در تمام دوره‌ها است.",
        f"درآمد {amount(facts['revenue'])}، هزینه {amount(facts['expense'])} و سود خالص {amount(facts['net_profit'])} است.",
        f"مانده نقد و بانک {amount(facts['cash_and_bank'])}، مطالبات {amount(facts['receivables'])} و بدهی فاکتورها {amount(facts['payables'])} است.",
    ]
    if any(word in question for word in ("آخرین", "سند", "اسناد")):
        lines += [
            f"سند {e['number']} در {e['date']}: {e['description']}"
            for e in facts["recent_entries"]
        ]
    if any(word in question for word in ("سررسید", "مطالب", "طلب")):
        lines.append(f"مطالبات سررسیدگذشته {amount(facts['overdue_receivables'])} است.")
        lines += [
            f"فاکتور {i['number']}، {i['party']}، سررسید {i['due_date']}، مانده {amount(i['remaining'])}"
            for i in facts["open_invoices"]
            if i["direction"] == "sale" and i["overdue"]
        ]
    if any(word in question for word in ("مغایر", "بانک")):
        lines.append(
            f"تعداد گردش‌های بانکی تطبیق‌نشده {facts['unmatched_bank_movements']} است؛ تطبیق‌نشدن به‌تنهایی اثبات خطای مالی نیست."
        )
    if "تراز" in question:
        lines.append(
            f"جمع گردش بدهکار {amount(facts['trial_debit'])} و بستانکار {amount(facts['trial_credit'])} است."
        )
    if any(word in question for word in ("غیرعادی", "هزینه")):
        lines += [
            f"حساب هزینه {r['account']}: {amount(r['debit'] - r['credit'])}"
            for r in facts["largest_expense_accounts"]
        ]
    if any(word in question for word in ("روند", "مقایسه", "ماه")):
        lines += [
            f"ماه {r['month']}: درآمد {amount(r['revenue'])}، هزینه {amount(r['expense'])}، سود {amount(r['net_profit'])}"
            for r in facts["monthly_trend"]
        ]
    if "غیرعادی" in question:
        lines.append(
            "این فهرست بیشترین هزینه‌ها است؛ برای اثبات غیرعادی‌بودن هزینه به بررسی اسناد و مبنای مقایسه نیاز است."
        )
    return "\n".join(lines)


def conversation(db, company_id, conversation_id, *, lock=False):
    query = select(AIConversation).where(
        AIConversation.company_id == company_id, AIConversation.id == conversation_id
    )
    if lock:
        query = query.with_for_update()
    row = db.scalar(query)
    if row is None:
        raise HTTPException(404, "گفت‌وگو پیدا نشد.")
    return row


def message_rows(db, company_id, conversation_id):
    return db.scalars(
        select(AIMessage)
        .where(
            AIMessage.company_id == company_id,
            AIMessage.conversation_id == conversation_id,
        )
        .order_by(AIMessage.created_at, AIMessage.id)
    ).all()


def respond(db, company_id, conv, text):
    history = db.scalars(
        select(AIMessage)
        .where(AIMessage.company_id == company_id, AIMessage.conversation_id == conv.id)
        .order_by(AIMessage.created_at.desc(), AIMessage.id.desc())
        .limit(12)
    ).all()
    _context, facts = company_context(db, company_id)
    # Send compact facts to a small local model; all totals are computed over the full ledger.
    compact = dict(facts)
    compact["account_balances"] = [
        {k: v for k, v in row.items() if k != "account_id"}
        for row in facts["account_balances"][:25]
    ]
    compact["accounts_truncated"] = (
        len(facts["account_balances"]) > 25 or facts["accounts_truncated"]
    )
    compact["recent_entries"] = [
        {**r, "description": r["description"][:240]}
        for r in facts["recent_entries"][:10]
    ]
    compact["open_invoices"] = facts["open_invoices"][:15]
    compact["invoices_truncated"] = (
        len(facts["open_invoices"]) > 15 or facts["invoices_truncated"]
    )
    answer, mode = generate_financial_answer(
        text,
        json.dumps(compact, ensure_ascii=False),
        history=[{"role": m.role, "content": m.content} for m in reversed(history)],
        fallback=factual_answer(facts, text),
    )
    now = datetime.now(UTC)
    user_message = AIMessage(
        company_id=company_id,
        conversation_id=conv.id,
        role="user",
        content=text,
        created_at=now,
    )
    assistant = AIMessage(
        company_id=company_id,
        conversation_id=conv.id,
        role="assistant",
        content=answer,
        created_at=datetime.now(UTC),
        metadata_json={
            "mode": mode,
            "source": "posted_journal_entries_only",
            "currency": facts["currency"],
            "verified_context": factual_answer(facts, text),
            "sources": [
                {"label": "گزارش سود و زیان", "url": "/reports?report=income"},
                {"label": "تراز آزمایشی", "url": "/reports?report=trial"},
            ],
        },
    )
    db.add_all([user_message, assistant])
    if conv.title == "گفت‌وگوی جدید":
        conv.title = text[:70]
    conv.updated_at = now
    db.flush()
    return user_message, assistant, facts


def validate_proposal_accounts(db, company_id, entry):
    finance.fiscal_period(db, company_id, entry.entry_date)
    ids = {line.account_id for line in entry.lines}
    accounts = set(
        db.scalars(
            select(Account.id).where(
                Account.company_id == company_id,
                Account.id.in_(ids),
                Account.is_active.is_(True),
                Account.is_group.is_(False),
            )
        )
    )
    if accounts != ids:
        raise finance.FinanceError(
            "ردیف‌ها باید به حساب فعال و قابل ثبت همین شرکت متصل باشند."
        )
    contacts = {line.contact_id for line in entry.lines if line.contact_id}
    if (
        contacts
        and set(
            db.scalars(
                select(Contact.id).where(
                    Contact.company_id == company_id,
                    Contact.id.in_(contacts),
                    Contact.is_active.is_(True),
                )
            )
        )
        != contacts
    ):
        raise finance.FinanceError("طرف حساب معتبر نیست.")
