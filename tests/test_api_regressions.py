from datetime import date
from uuid import uuid4

from sqlalchemy import select

from app.models.accounting import Account, Contact
from app.models.identity import Role
from app.services import finance
from app.services.finance import Posting


def test_chart_seed_is_idempotent_and_default_accounts_are_protected(
    client, seed_company
):
    created = client.post("/api/v1/companies", json={"name": "Empty chart company"})
    assert created.status_code == 201
    base = f"/api/v1/companies/{created.json()['id']}"
    first = client.post(base + "/chart-of-accounts/seed")
    second = client.post(base + "/chart-of-accounts/seed")
    assert first.status_code == second.status_code == 200
    assert len(first.json()["accounts"]) == len(second.json()["accounts"])
    defaults = first.json()["defaults"]
    account = next(d["account_id"] for d in defaults if d["account_id"])
    assert (
        client.patch(
            base + f"/accounts/{account}", json={"is_active": False}
        ).status_code
        == 409
    )
    assert (
        client.post(
            base + "/accounts",
            json={"code": "999", "name": "invalid", "parent_id": str(uuid4())},
        ).status_code
        == 404
    )


def test_periods_reject_overlap_and_viewer_writes(client, db, seed_company):
    company, *_ = seed_company
    base = f"/api/v1/companies/{company.id}/finance/periods"
    payload = {"name": "overlap", "start_date": "2026-03-01", "end_date": "2026-04-01"}
    assert client.post(base, json=payload).status_code == 422
    payload = {
        "name": "Next year",
        "start_date": "2027-01-01",
        "end_date": "2027-12-31",
    }
    assert client.post(base, json=payload).status_code == 201
    assert len(client.get(base).json()) == 2
    role = db.scalar(select(Role).where(Role.company_id == company.id))
    role.name = "viewer"
    db.flush()
    assert client.post(base, json=payload).status_code == 403
    assert (
        client.patch(
            f"/api/v1/companies/{company.id}", json={"name": "hijack"}
        ).status_code
        == 403
    )


def test_reports_match_ledger_and_use_company_currency(
    client, db, seed_company, monkeypatch
):
    from app.services import ai_workspace

    class TestDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 8)

    monkeypatch.setattr(ai_workspace, "date", TestDate)
    company, user, _, cash, sales = seed_company
    company.currency_code = "USD"
    finance.create_journal(
        db,
        company.id,
        user.id,
        date(2026, 3, 1),
        "posted",
        [Posting(cash.id, debit=1000), Posting(sales.id, credit=1000)],
        post=True,
    )
    finance.create_journal(
        db,
        company.id,
        user.id,
        date(2026, 3, 2),
        "draft",
        [Posting(cash.id, debit=9000), Posting(sales.id, credit=9000)],
        post=False,
    )
    base = f"/api/v1/companies/{company.id}/reports/"
    for report in [
        "dashboard",
        "trial-balance",
        "general-ledger",
        "profit-loss",
        "balance-sheet",
        "cash-flow",
        "party-ledger",
    ]:
        response = client.get(base + report)
        assert response.status_code == 200, response.text
        assert response.json()["currency_unit"] == "USD"
    dashboard = client.get(base + "dashboard").json()
    assert dashboard["totals"]["net_profit"] == 1000
    assert dashboard["document_statuses"] == {"posted": 1, "draft": 1}
    assert sum(r["net_profit"] for r in dashboard["monthly_trend"]) == 1000
    rows = client.get(base + "general-ledger").json()["rows"]
    assert len(rows) == 2
    assert len({r["line_id"] for r in rows}) == 2
    assert (
        client.get(
            base + "trial-balance?start_date=2026-04-01&end_date=2026-03-01"
        ).status_code
        == 422
    )


def test_allowlisted_tools_and_literal_party_search(client, db, seed_company):
    company, *_ = seed_company
    db.add(Contact(company_id=company.id, name="100% real", contact_type="customer"))
    db.flush()
    path = f"/api/v1/companies/{company.id}/ai/tools"
    for tool in [
        "financial_summary",
        "trial_balance",
        "recent_entries",
        "party_lookup",
    ]:
        response = client.post(path, json={"tool": tool, "arguments": {"name": "%"}})
        assert response.status_code == 200
        if tool == "party_lookup":
            assert [r["name"] for r in response.json()["result"]] == ["100% real"]
    assert client.post(path, json={"tool": "execute_sql"}).status_code == 422
    assert (
        client.post(
            path, json={"tool": "party_lookup", "arguments": {"name": None}}
        ).status_code
        == 422
    )


def test_expense_and_income_api_create_real_balanced_documents(
    client, db, seed_company
):
    from app.models.accounting import AccountDefault

    company, _user, _, cash, sales = seed_company
    expense = Account(
        company_id=company.id,
        code="6101",
        name="Expense",
        account_type="expense",
        normal_balance="debit",
    )
    db.add(expense)
    db.flush()
    for purpose, account_id in [
        ("bank", cash.id),
        ("operating_expenses", expense.id),
        ("service_revenue", sales.id),
    ]:
        db.add(
            AccountDefault(
                company_id=company.id, purpose=purpose, account_id=account_id
            )
        )
    db.flush()
    base = f"/api/v1/companies/{company.id}/finance"
    for kind, amount in [("income", 1000), ("expenses", 200)]:
        r = client.post(
            base + "/" + kind,
            json={
                "booked_on": "2026-03-01",
                "description": kind,
                "amount": amount,
                "method": "bank",
            },
        )
        assert r.status_code == 200, r.text
    rows = client.get(base + "/documents").json()
    assert {r["source_type"] for r in rows} == {"income", "expense"}
    assert all(
        sum(l["debit"] for l in r["lines"]) == sum(l["credit"] for l in r["lines"])
        for r in rows
    )
