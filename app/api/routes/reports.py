from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.api.routes.financial import access
from app.models.accounting import Account, Contact, JournalEntry, JournalLine
from app.models.identity import Company, User
from app.services import finance

router = APIRouter(
    prefix="/api/v1/companies/{company_id}/reports", tags=["Financial reports"]
)


def _money(value):
    return int(value or 0)


def _balance_rows(db: Session, company_id: UUID, start: date | None, end: date | None):
    return finance.report_balances(db, company_id, start, end)


def _account_rows(rows):
    return [
        {
            "account_id": str(row.id),
            "code": row.code,
            "name": row.name,
            "account_type": row.account_type,
            "debit": _money(row.debit),
            "credit": _money(row.credit),
            "net_debit": max(0, _money(row.debit) - _money(row.credit)),
            "net_credit": max(0, _money(row.credit) - _money(row.debit)),
        }
        for row in rows
    ]


@router.get("/{report_type}")
def get_report(
    company_id: UUID,
    report_type: str,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    account_id: UUID | None = Query(default=None),
    contact_id: UUID | None = Query(default=None),
    project_id: UUID | None = Query(default=None),
    cost_center_id: UUID | None = Query(default=None),
    contract_id: UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    access(db, company_id, user)
    allowed = {
        "dashboard",
        "trial-balance",
        "general-ledger",
        "profit-loss",
        "balance-sheet",
        "cash-flow",
        "party-ledger",
    }
    if report_type not in allowed:
        raise HTTPException(404, "نوع گزارش پیدا نشد.")
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "تاریخ شروع باید قبل از تاریخ پایان باشد.")

    # Balance sheet is point-in-time: include all posted history through end_date.
    if report_type == "balance-sheet":
        balances = _balance_rows(db, company_id, None, end_date)
    else:
        balances = _balance_rows(db, company_id, start_date, end_date)
    rows = _account_rows(balances)
    total_debit = sum(r["debit"] for r in rows)
    total_credit = sum(r["credit"] for r in rows)
    performance_rows = _account_rows(
        finance.report_balances(db, company_id, start_date, end_date, performance=True)
    )
    revenue = sum(
        r["credit"] - r["debit"]
        for r in performance_rows
        if r["account_type"] == "revenue"
    )
    expense = sum(
        r["debit"] - r["credit"]
        for r in performance_rows
        if r["account_type"] == "expense"
    )

    result = {
        "report": report_type,
        "company_id": str(company_id),
        "start_date": start_date,
        "end_date": end_date,
        "basis": "posted_only",
        "currency_unit": "rial"
        if db.get(Company, company_id).currency_code == "IRR"
        else db.get(Company, company_id).currency_code,
        "rows": [],
        "totals": {},
    }

    if report_type == "dashboard":
        defaults = finance.defaults_for(db, company_id)
        treasury_ids = finance.treasury_ids(db, company_id)
        cash_balance = sum(
            r["debit"] - r["credit"]
            for r in _account_rows(
                finance.report_balances(db, company_id, end=end_date)
            )
            if UUID(r["account_id"]) in treasury_ids
        )
        open_sales = sum(
            max(0, int(inv.amount) - int(paid))
            for inv, _name, paid in finance.open_invoices(
                db, company_id, "sale", as_of=end_date
            )
            if inv.journal_id
        )
        open_purchases = sum(
            max(0, int(inv.amount) - int(paid))
            for inv, _name, paid in finance.open_invoices(
                db, company_id, "purchase", as_of=end_date
            )
            if inv.journal_id
        )
        posted_count = (
            db.scalar(
                select(func.count(JournalEntry.id)).where(
                    JournalEntry.company_id == company_id,
                    JournalEntry.status == "posted",
                    *([JournalEntry.entry_date >= start_date] if start_date else []),
                    *([JournalEntry.entry_date <= end_date] if end_date else []),
                )
            )
            or 0
        )
        result["totals"] = {
            "revenue": revenue,
            "expense": expense,
            "net_profit": revenue - expense,
            "cash_and_bank": cash_balance,
            "receivables": open_sales,
            "payables": open_purchases,
            "posted_entries": int(posted_count),
            "trial_debit": total_debit,
            "trial_credit": total_credit,
        }
        from app.services.ai_workspace import monthly_trend

        result["monthly_trend"] = monthly_trend(db, company_id)
        result["company_name"] = db.get(Company, company_id).name
        statuses = db.execute(
            select(JournalEntry.status, func.count(JournalEntry.id))
            .where(JournalEntry.company_id == company_id)
            .group_by(JournalEntry.status)
        ).all()
        result["document_statuses"] = {status: int(count) for status, count in statuses}
        result["rows"] = rows

    elif report_type == "trial-balance":
        result["rows"] = rows
        result["totals"] = {
            "debit": total_debit,
            "credit": total_credit,
            "balanced": total_debit == total_credit,
        }

    elif report_type == "profit-loss":
        selected = [
            r for r in performance_rows if r["account_type"] in {"revenue", "expense"}
        ]
        result["rows"] = selected
        result["totals"] = {
            "revenue": revenue,
            "expense": expense,
            "net_profit": revenue - expense,
        }

    elif report_type == "balance-sheet":
        selected = [
            r for r in rows if r["account_type"] in {"asset", "liability", "equity"}
        ]
        assets = sum(
            r["debit"] - r["credit"] for r in selected if r["account_type"] == "asset"
        )
        liabilities = sum(
            r["credit"] - r["debit"]
            for r in selected
            if r["account_type"] == "liability"
        )
        equity = sum(
            r["credit"] - r["debit"] for r in selected if r["account_type"] == "equity"
        )
        retained = sum(
            r["credit"] - r["debit"]
            for r in rows
            if r["account_type"] in {"revenue", "expense"}
        )
        result["rows"] = selected
        result["totals"] = {
            "assets": assets,
            "liabilities": liabilities,
            "equity": equity + retained,
            "retained_earnings_current": retained,
            "liabilities_and_equity": liabilities + equity + retained,
            "balanced": assets == liabilities + equity + retained,
        }

    elif report_type == "general-ledger":
        query = (
            select(JournalEntry, JournalLine, Account)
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
                JournalEntry.company_id == company_id, JournalEntry.status == "posted"
            )
        )
        if start_date:
            query = query.where(JournalEntry.entry_date >= start_date)
        if end_date:
            query = query.where(JournalEntry.entry_date <= end_date)
        if account_id:
            query = query.where(Account.id == account_id)
        for ident, field in [
            (contact_id, JournalLine.contact_id),
            (project_id, JournalLine.project_id),
            (cost_center_id, JournalLine.cost_center_id),
            (contract_id, JournalLine.contract_id),
        ]:
            if ident:
                query = query.where(field == ident)
        items = db.execute(
            query.order_by(
                JournalEntry.entry_date,
                JournalEntry.entry_number,
                JournalLine.line_number,
            ).limit(2001)
        ).all()
        result["rows"] = [
            {
                "date": entry.entry_date,
                "entry_number": entry.entry_number,
                "entry_id": str(entry.id),
                "line_id": str(line.id),
                "project_id": str(line.project_id) if line.project_id else None,
                "cost_center_id": str(line.cost_center_id)
                if line.cost_center_id
                else None,
                "contract_id": str(line.contract_id) if line.contract_id else None,
                "account_id": str(account.id),
                "account_code": account.code,
                "account_name": account.name,
                "description": line.description or entry.description,
                "debit": int(line.debit),
                "credit": int(line.credit),
            }
            for entry, line, account in items[:2000]
        ]
        result["totals"] = {
            "debit": sum(x["debit"] for x in result["rows"]),
            "credit": sum(x["credit"] for x in result["rows"]),
            "row_count": len(result["rows"]),
            "truncated": len(items) > 2000,
        }

    elif report_type == "cash-flow":
        defaults = finance.defaults_for(db, company_id)
        treasury_ids = finance.treasury_ids(db, company_id)
        treasury_rows = [r for r in rows if UUID(r["account_id"]) in treasury_ids]
        result["rows"] = treasury_rows
        result["totals"] = {
            **finance.cash_movements(db, company_id, start_date, end_date),
            "method": "net_per_journal_internal_offsets_excluded",
        }

    elif report_type == "party-ledger":
        query = (
            select(JournalEntry, JournalLine, Account, Contact)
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
            .join(
                Contact,
                (Contact.company_id == JournalLine.company_id)
                & (Contact.id == JournalLine.contact_id),
            )
            .where(
                JournalEntry.company_id == company_id, JournalEntry.status == "posted"
            )
        )
        if start_date:
            query = query.where(JournalEntry.entry_date >= start_date)
        if end_date:
            query = query.where(JournalEntry.entry_date <= end_date)
        if contact_id:
            query = query.where(Contact.id == contact_id)
        for ident, field in [
            (account_id, JournalLine.account_id),
            (project_id, JournalLine.project_id),
            (cost_center_id, JournalLine.cost_center_id),
            (contract_id, JournalLine.contract_id),
        ]:
            if ident:
                query = query.where(field == ident)
        items = db.execute(
            query.order_by(
                JournalEntry.entry_date,
                JournalEntry.entry_number,
                JournalLine.line_number,
            ).limit(2001)
        ).all()
        result["rows"] = [
            {
                "date": entry.entry_date,
                "entry_number": entry.entry_number,
                "entry_id": str(entry.id),
                "line_id": str(line.id),
                "project_id": str(line.project_id) if line.project_id else None,
                "cost_center_id": str(line.cost_center_id)
                if line.cost_center_id
                else None,
                "contract_id": str(line.contract_id) if line.contract_id else None,
                "contact_id": str(contact.id),
                "contact_name": contact.name,
                "account_code": account.code,
                "account_name": account.name,
                "description": line.description or entry.description,
                "debit": int(line.debit),
                "credit": int(line.credit),
                "balance": int(line.debit) - int(line.credit),
            }
            for entry, line, account, contact in items[:2000]
        ]
        result["totals"] = {
            "debit": sum(x["debit"] for x in result["rows"]),
            "credit": sum(x["credit"] for x in result["rows"]),
            "net": sum(x["balance"] for x in result["rows"]),
            "row_count": len(result["rows"]),
            "truncated": len(items) > 2000,
        }
    return result
