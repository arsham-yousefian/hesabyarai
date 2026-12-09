"""Regression scenarios from the audit plus the professional ledger acceptance flow."""

from datetime import date
from decimal import Decimal
from uuid import uuid4
import pytest
from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError
from app.models.accounting import (
    Account,
    AccountDefault,
    Contact,
    FiscalPeriod,
    JournalEntry,
)
from app.models.identity import Company, Role
from app.models.ledger_control import Dimension, AuditEvent, PeriodSnapshot
from app.services import finance, ledger
from app.services.finance import Posting, InvoiceItem
from app.web.common import COMPANY_COOKIE, CSRF_COOKIE


@pytest.fixture
def book(db, seed_company):
    c, u, p, cash, sales = seed_company
    cash.is_cash_equivalent = True
    accounts = {}
    for code, name, kind in [
        ("5201", "Expense", "expense"),
        ("3101", "Capital", "equity"),
        ("3201", "Retained", "equity"),
        ("1201", "Receivable", "asset"),
        ("1102", "Second bank", "asset"),
    ]:
        a = Account(
            company_id=c.id,
            code=code,
            name=name,
            account_type=kind,
            normal_balance="debit" if kind in {"asset", "expense"} else "credit",
            is_cash_equivalent=code == "1102",
        )
        db.add(a)
        db.flush()
        accounts[name] = a
    for purpose, aid in [
        ("bank", cash.id),
        ("cash", accounts["Second bank"].id),
        ("receivables", accounts["Receivable"].id),
        ("operating_expenses", accounts["Expense"].id),
        ("capital", accounts["Capital"].id),
        ("retained_earnings", accounts["Retained"].id),
        ("service_revenue", sales.id),
    ]:
        db.add(AccountDefault(company_id=c.id, purpose=purpose, account_id=aid))
    db.flush()
    return c, u, p, cash, sales, accounts


def payload(cash, sales, **more):
    return dict(
        entry_date="2026-02-01",
        description="Service",
        lines=[
            dict(account_id=str(cash.id), debit=1000, credit=0, **more),
            dict(account_id=str(sales.id), debit=0, credit=1000, **more),
        ],
    )


def test_r07_retry_is_atomic_and_reusing_key_for_other_content_conflicts(
    client, db, book
):
    c, *_ = book
    url = f"/api/v1/companies/{c.id}/finance/expenses"
    body = dict(booked_on="2026-02-01", description="Rent", amount=200, method="bank")
    headers = {"Idempotency-Key": "rent-payment-0001"}
    first = client.post(url, json=body, headers=headers)
    second = client.post(url, json=body, headers=headers)
    assert first.status_code == second.status_code == 200, (first.text, second.text)
    assert first.json() == second.json()
    assert (
        db.scalar(
            select(func.count())
            .select_from(JournalEntry)
            .where(JournalEntry.company_id == c.id)
        )
        == 1
    )
    assert (
        client.post(url, json=body | {"amount": 300}, headers=headers).status_code
        == 409
    )


def test_r07_key_is_required_for_external_clients(client, book):
    c, *_ = book
    # Explicit invalid value prevents the fixture from supplying a convenience key.
    response = client.post(
        f"/api/v1/companies/{c.id}/finance/expenses",
        json=dict(
            booked_on="2026-02-01", description="Rent", amount=200, method="bank"
        ),
        headers={"Idempotency-Key": ""},
    )
    assert response.status_code == 422


def test_r03_accountant_cannot_post_through_any_api(client, db, seed_company):
    c, u, p, cash, sales = seed_company
    draft = finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Service",
        [Posting(cash.id, debit=1000), Posting(sales.id, credit=1000)],
    )
    role = db.scalar(select(Role).where(Role.company_id == c.id))
    role.name = "accountant"
    db.flush()
    base = f"/api/v1/companies/{c.id}"
    assert (
        client.post(
            base + f"/finance/documents/{draft.id}/post",
            json={"version": draft.version},
        ).status_code
        == 403
    )
    assert (
        client.post(
            base + f"/ledger/documents/{draft.id}/post", json={"version": draft.version}
        ).status_code
        == 403
    )
    with pytest.raises(ledger.LedgerError):
        finance.finalize_journal(db, c.id, u.id, draft)


def test_r04_future_receipt_does_not_change_historical_receivable(client, db, book):
    c, u, p, cash, sales, accounts = book
    contact = Contact(company_id=c.id, name="Customer", contact_type="customer")
    db.add(contact)
    db.flush()
    inv = finance.new_invoice(
        db,
        c.id,
        u.id,
        "sale",
        uuid4(),
        "S1",
        contact.id,
        date(2026, 1, 1),
        date(2026, 1, 20),
        "Consulting",
        [InvoiceItem("Service", Decimal(1), 1000, 0, sales.id)],
        0,
        Decimal(0),
    )
    finance.issue_invoice(db, c.id, u.id, inv)
    finance.settle_invoice(
        db, c.id, u.id, inv, uuid4(), "bank", 400, date(2026, 3, 1), "RCPT1"
    )
    db.flush()
    result = client.get(
        f"/api/v1/companies/{c.id}/reports/dashboard?end_date=2026-02-28"
    ).json()
    assert result["totals"]["receivables"] == 1000
    assert finance.open_invoices(db, c.id, "sale", as_of=date(2025, 12, 31)) == []


def test_r05_all_classified_cash_accounts_are_included(client, db, book):
    c, u, p, cash, sales, a = book
    finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 1, 1),
        "Opening",
        [
            Posting(cash.id, debit=1000),
            Posting(a["Second bank"].id, debit=3000),
            Posting(a["Capital"].id, credit=4000),
        ],
        post=True,
    )
    response = client.get(f"/api/v1/companies/{c.id}/reports/dashboard").json()
    assert response["totals"]["cash_and_bank"] == 4000


def test_r06_internal_transfer_is_not_an_external_inflow_or_outflow(db, book):
    c, u, p, cash, sales, a = book
    finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 1, 1),
        "Opening",
        [Posting(cash.id, debit=1000), Posting(a["Capital"].id, credit=1000)],
        post=True,
    )
    finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Transfer",
        [Posting(a["Second bank"].id, debit=200), Posting(cash.id, credit=200)],
        post=True,
    )
    assert finance.cash_movements(db, c.id) == dict(
        cash_in=1000, cash_out=0, net_change=1000, internal_transfers=200
    )


def test_r01_old_company_form_is_rejected_after_switch(client, db, seed_company):
    c, *_ = seed_company
    client.cookies.set(COMPANY_COOKIE, str(c.id))
    client.cookies.set(CSRF_COOKIE, "csrf-test")
    response = client.post(
        "/expenses",
        data={
            "csrf": "csrf-test",
            "workspace_company": str(uuid4()),
            "key": str(uuid4()),
            "amount": "20",
            "date": "2026-02-01",
            "method": "bank",
            "description": "Wrong company",
        },
        follow_redirects=False,
    )
    assert response.status_code == 409
    assert db.scalar(select(func.count()).select_from(JournalEntry)) == 0


def test_r02_python_edit_preserves_party_project_cost_and_contract(
    client, db, seed_company
):
    c, u, p, cash, sales = seed_company
    contact = Contact(company_id=c.id, name="Person", contact_type="other")
    db.add(contact)
    dims = [
        Dimension(company_id=c.id, kind=kind, code=kind, name=kind)
        for kind in ["project", "cost_center", "contract"]
    ]
    db.add_all(dims)
    db.flush()
    rows = [
        Posting(
            cash.id,
            debit=1000,
            contact=contact.id,
            project=dims[0].id,
            cost_center=dims[1].id,
            contract=dims[2].id,
        ),
        Posting(
            sales.id,
            credit=1000,
            contact=contact.id,
            project=dims[0].id,
            cost_center=dims[1].id,
            contract=dims[2].id,
        ),
    ]
    entry = finance.create_journal(db, c.id, u.id, date(2026, 2, 1), "Old", rows)
    db.commit()
    client.cookies.set(COMPANY_COOKIE, str(c.id))
    client.cookies.set(CSRF_COOKIE, "csrf-test")
    form = {
        "csrf": "csrf-test",
        "workspace_company": str(c.id),
        "key": str(entry.id),
        "version": str(entry.version),
        "action": "save",
        "date": "2026-02-01",
        "description": "Edited",
        "line_account": [str(cash.id), str(sales.id)],
        "line_description": ["First", "Second"],
        "line_debit": ["1000", "0"],
        "line_credit": ["0", "1000"],
        "line_contact": [str(contact.id)] * 2,
        "line_project": [str(dims[0].id)] * 2,
        "line_cost_center": [str(dims[1].id)] * 2,
        "line_contract": [str(dims[2].id)] * 2,
    }
    response = client.post(f"/accounting/{entry.id}", data=form, follow_redirects=False)
    assert response.status_code == 303, response.text
    db.expire_all()
    loaded = db.get(JournalEntry, entry.id)
    assert loaded.description == "Edited"
    assert all(
        (l.contact_id, l.project_id, l.cost_center_id, l.contract_id)
        == (contact.id, *(d.id for d in dims))
        for l in loaded.lines
    )
    # Reusing the old editor version must not overwrite the new document.
    stale = client.post(f"/accounting/{entry.id}", data=form, follow_redirects=False)
    assert stale.status_code == 422
    assert db.get(JournalEntry, entry.id).version == 2


def test_complete_approval_cycle_reject_edit_resubmit_post(client, db, seed_company):
    c, u, p, cash, sales = seed_company
    base = f"/api/v1/companies/{c.id}/ledger"
    made = client.post(base + "/documents", json=payload(cash, sales))
    assert made.status_code == 201, made.text
    e = made.json()
    path = base + "/documents/" + e["id"]
    res = client.post(path + "/submit", json={"version": e["version"]})
    assert res.status_code == 200, res.text
    e = res.json()
    assert e["status"] == "pending_approval"
    res = client.post(
        path + "/review",
        json={"version": e["version"], "decision": "reject", "reason": "شرح اصلاح شود"},
    )
    assert res.status_code == 200, res.text
    e = res.json()
    assert e["status"] == "rejected"
    res = client.put(
        path,
        json=payload(cash, sales)
        | {"description": "Corrected", "version": e["version"]},
    )
    assert res.status_code == 200, res.text
    e = res.json()
    e = client.post(path + "/submit", json={"version": e["version"]}).json()
    e = client.post(
        path + "/review",
        json={
            "version": e["version"],
            "decision": "approve",
            "reason": "تطبیق با مدارک",
        },
    ).json()
    res = client.post(path + "/post", json={"version": e["version"]})
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "posted"
    assert (
        client.put(
            path, json=payload(cash, sales) | {"version": res.json()["version"]}
        ).status_code
        == 422
    )


def test_manager_cannot_approve_own_manual_document(client, db, seed_company):
    c, u, p, cash, sales = seed_company
    entry = finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Test",
        [Posting(cash.id, debit=50), Posting(sales.id, credit=50)],
    )
    ledger.submit(db, c.id, u.id, entry)
    db.flush()
    role = db.scalar(select(Role).where(Role.company_id == c.id))
    role.name = "admin"
    db.flush()
    with pytest.raises(ledger.LedgerError, match="نمی‌تواند"):
        ledger.review(db, c.id, u.id, entry, "approve", "Reviewed")


def test_reversal_retains_original_and_prevents_duplicate(client, db, seed_company):
    c, u, p, cash, sales = seed_company
    entry = finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Original",
        [Posting(cash.id, debit=1000), Posting(sales.id, credit=1000)],
        post=True,
    )
    original_id = entry.id
    version = entry.version
    db.commit()
    rev = ledger.reverse(db, c.id, u.id, entry, date(2026, 2, 2), "Correction")
    db.commit()
    assert (
        entry.status == "posted"
        and entry.version == version
        and rev.reversal_of_id == original_id
    )
    assert all(r.debit == r.credit for r in finance.report_balances(db, c.id))
    with pytest.raises(ledger.LedgerError, match="قبلاً"):
        ledger.reverse(db, c.id, u.id, entry, date(2026, 2, 2), "Again")


def test_voided_draft_never_posts(db, seed_company):
    c, u, p, cash, sales = seed_company
    entry = finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Void",
        [Posting(cash.id, debit=10), Posting(sales.id, credit=10)],
    )
    entry.is_void = True
    db.flush()
    with pytest.raises(finance.FinanceError, match="لغوشده"):
        finance.finalize_journal(db, c.id, u.id, entry)


def test_required_dimensions_and_foreign_company_dimensions_are_enforced(
    db, seed_company
):
    c, u, p, cash, sales = seed_company
    other = Company(name="Other")
    db.add(other)
    db.flush()
    foreign = Dimension(company_id=other.id, kind="project", code="P", name="Foreign")
    db.add(foreign)
    db.flush()
    with pytest.raises(finance.FinanceError):
        finance.create_journal(
            db,
            c.id,
            u.id,
            date(2026, 2, 1),
            "Foreign",
            [
                Posting(cash.id, debit=10, project=foreign.id),
                Posting(sales.id, credit=10),
            ],
        )
    cash.requires_project = True
    db.flush()
    e = finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Missing project",
        [Posting(cash.id, debit=10), Posting(sales.id, credit=10)],
    )
    with pytest.raises(finance.FinanceError, match="پروژه"):
        finance.finalize_journal(db, c.id, u.id, e)


def test_period_lock_blocks_backdated_posting(db, seed_company):
    c, u, p, cash, sales = seed_company
    ledger.set_period(db, c.id, u.id, p, "lock", "Month reviewed", date(2026, 2, 28))
    db.flush()
    with pytest.raises(finance.FinanceError, match="قفل"):
        finance.create_journal(
            db,
            c.id,
            u.id,
            date(2026, 2, 1),
            "Late",
            [Posting(cash.id, debit=10), Posting(sales.id, credit=10)],
            post=True,
        )


def test_close_reopen_rollover_preserve_balanced_reports_and_dimensions(
    client, db, book
):
    c, u, p, cash, sales, a = book
    dimension = Dimension(company_id=c.id, kind="project", code="P1", name="Project 1")
    db.add(dimension)
    db.flush()
    sales.requires_project = True
    finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Revenue",
        [
            Posting(cash.id, debit=1000),
            Posting(sales.id, credit=1000, project=dimension.id),
        ],
        post=True,
    )
    finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 2),
        "Expense",
        [Posting(a["Expense"].id, debit=200), Posting(cash.id, credit=200)],
        post=True,
    )
    ledger.set_period(db, c.id, u.id, p, "close", "Year approved")
    db.commit()
    assert p.status == "closed"
    closing = db.scalar(
        select(JournalEntry).where(
            JournalEntry.company_id == c.id, JournalEntry.source_type == "closing"
        )
    )
    assert (
        next(l for l in closing.lines if l.account_id == sales.id).project_id
        == dimension.id
    )
    bs = client.get(f"/api/v1/companies/{c.id}/reports/balance-sheet").json()["totals"]
    assert bs["balanced"] and bs["assets"] == 800 and bs["equity"] == 800, bs
    pl = client.get(f"/api/v1/companies/{c.id}/reports/profit-loss").json()["totals"]
    assert pl["net_profit"] == 800
    target = FiscalPeriod(
        company_id=c.id,
        name="Next",
        start_date=date(2027, 1, 1),
        end_date=date(2027, 12, 31),
    )
    db.add(target)
    db.flush()
    count = db.scalar(
        select(func.count())
        .select_from(JournalEntry)
        .where(JournalEntry.company_id == c.id)
    )
    rows = ledger.rollover(db, c.id, u.id, p, target)
    db.commit()
    assert sum(r["debit"] for r in rows) == sum(r["credit"] for r in rows) == 800
    assert (
        db.scalar(
            select(func.count())
            .select_from(JournalEntry)
            .where(JournalEntry.company_id == c.id)
        )
        == count
    )
    with pytest.raises(ledger.LedgerError, match="افتتاحیه"):
        ledger.set_period(db, c.id, u.id, p, "reopen", "Correction")
    snapshot = db.get(PeriodSnapshot, (c.id, target.id))
    db.delete(snapshot)
    db.flush()
    ledger.set_period(db, c.id, u.id, p, "reopen", "Correction")
    db.commit()
    assert p.status == "open" and closing.status == "posted"
    ledger.set_period(db, c.id, u.id, p, "close", "Reclose")
    db.commit()
    assert client.get(f"/api/v1/companies/{c.id}/reports/balance-sheet").json()[
        "totals"
    ]["balanced"]


def test_close_requires_drafts_to_be_resolved(db, book):
    c, u, p, cash, sales, a = book
    finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Draft",
        [Posting(cash.id, debit=10), Posting(sales.id, credit=10)],
    )
    with pytest.raises(ledger.LedgerError, match="غیرقطعی"):
        ledger.set_period(db, c.id, u.id, p, "close", "End year")


def test_audit_is_transactional_and_database_append_only(db, seed_company):
    c, u, p, cash, sales = seed_company
    entry = finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Tracked",
        [Posting(cash.id, debit=10), Posting(sales.id, credit=10)],
        post=True,
    )
    db.commit()
    events = db.scalars(select(AuditEvent).where(AuditEvent.company_id == c.id)).all()
    assert any(
        e.entity == "journal_entries" and e.entity_id == str(entry.id) for e in events
    )
    assert any(e.action == "journal.owner_direct_approval" for e in events)
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(
                text("UPDATE ledger_audit_events SET action='tampered' WHERE id=:id"),
                {"id": events[0].id},
            )


def test_posted_extended_fields_are_immutable_at_database_layer(db, seed_company):
    c, u, p, cash, sales = seed_company
    entry = finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Posted",
        [Posting(cash.id, debit=10), Posting(sales.id, credit=10)],
        post=True,
    )
    db.commit()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(
                text("UPDATE journal_entries SET is_void=true WHERE id=:id"),
                {"id": entry.id},
            )


def test_professional_html_pages_render(client, seed_company):
    c, *_ = seed_company
    client.cookies.set(COMPANY_COOKIE, str(c.id))
    for tab in ["queue", "periods", "dimensions", "analysis", "rules", "audit"]:
        response = client.get("/ledger-control?tab=" + tab)
        assert response.status_code == 200, (tab, response.text)
    assert client.get("/accounting/new").status_code == 200


def test_archived_dimensions_do_not_prevent_historical_closing_and_reversal(db, book):
    c, u, p, cash, sales, a = book
    project = Dimension(
        company_id=c.id, kind="project", code="ARCH", name="Historical project"
    )
    db.add(project)
    db.flush()
    sales.requires_project = True
    entry = finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Sale",
        [Posting(cash.id, debit=20), Posting(sales.id, credit=20, project=project.id)],
        post=True,
    )
    project.is_active = False
    sales.is_active = False
    db.flush()
    reverse = ledger.reverse(
        db, c.id, u.id, entry, date(2026, 2, 2), "Correct archived reference"
    )
    db.commit()
    assert reverse.status == "posted"
    ledger.set_period(db, c.id, u.id, p, "close", "Close after correction")
    db.commit()
    assert p.status == "closed"


def test_atomic_create_and_post_rolls_back_when_posting_fails(client, db, seed_company):
    c, u, p, cash, sales = seed_company
    cash.requires_project = True
    db.flush()
    response = client.post(
        f"/api/v1/companies/{c.id}/finance/documents?post=true",
        json=payload(cash, sales),
    )
    assert response.status_code == 422, response.text
    assert (
        db.scalar(
            select(func.count())
            .select_from(JournalEntry)
            .where(JournalEntry.company_id == c.id)
        )
        == 0
    )


def test_atomic_post_replay_and_query_option_binding(client, db, seed_company):
    c, u, p, cash, sales = seed_company
    base = f"/api/v1/companies/{c.id}/finance/documents"
    key = {"Idempotency-Key": "atomic-post-01"}
    first = client.post(base + "?post=true", json=payload(cash, sales), headers=key)
    assert first.status_code == 201, first.text
    second = client.post(base + "?post=true", json=payload(cash, sales), headers=key)
    assert first.json() == second.json() and first.json()["status"] == "posted"
    assert (
        client.post(
            base + "?post=false", json=payload(cash, sales), headers=key
        ).status_code
        == 409
    )


def test_old_post_endpoint_also_requires_the_reviewed_version(client, seed_company):
    c, u, p, cash, sales = seed_company
    base = f"/api/v1/companies/{c.id}/finance/documents"
    draft = client.post(base, json=payload(cash, sales)).json()
    assert (
        client.post(
            base + "/" + draft["id"] + "/post", json={"version": 999}
        ).status_code
        == 409
    )
    assert (
        client.post(
            base + "/" + draft["id"] + "/post", json={"version": draft["version"]}
        ).status_code
        == 200
    )


def test_incorrect_dimension_kind_is_rejected_by_database(db, seed_company):
    c, u, p, cash, sales = seed_company
    wrong = Dimension(company_id=c.id, kind="cost_center", code="WRONG", name="Cost")
    db.add(wrong)
    db.flush()
    entry = finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Draft",
        [Posting(cash.id, debit=10), Posting(sales.id, credit=10)],
    )
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(
                text(
                    "UPDATE journal_lines SET project_id=:project WHERE journal_entry_id=:entry"
                ),
                {"project": wrong.id, "entry": entry.id},
            )


def test_inactive_contact_is_preserved_in_old_document_but_not_available_for_new_posting(
    client, db, seed_company
):
    c, u, p, cash, sales = seed_company
    contact = Contact(company_id=c.id, name="Old customer", contact_type="customer")
    db.add(contact)
    db.flush()
    entry = finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Draft",
        [Posting(cash.id, debit=10, contact=contact.id), Posting(sales.id, credit=10)],
    )
    contact.is_active = False
    db.flush()
    response = client.get("/accounting/" + str(entry.id))
    assert response.status_code == 200 and str(contact.id) in response.text
    with pytest.raises(finance.FinanceError):
        finance.finalize_journal(db, c.id, u.id, entry)


def test_last_editor_also_cannot_approve_their_manual_document(db, seed_company):
    from app.models.identity import User, CompanyMember

    c, u, p, cash, sales = seed_company
    admin = User(
        email=str(uuid4()) + "@test.example", full_name="Reviewer", password_hash="hash"
    )
    db.add(admin)
    db.flush()
    role = Role(company_id=c.id, name="admin")
    db.add(role)
    db.flush()
    db.add(
        CompanyMember(
            company_id=c.id, user_id=admin.id, role_id=role.id, status="active"
        )
    )
    db.flush()
    entry = finance.create_journal(
        db,
        c.id,
        u.id,
        date(2026, 2, 1),
        "Edited",
        [Posting(cash.id, debit=10), Posting(sales.id, credit=10)],
    )
    entry.last_edited_by = admin.id
    ledger.submit(db, c.id, admin.id, entry)
    db.flush()
    with pytest.raises(ledger.LedgerError, match="نمی‌تواند"):
        ledger.review(db, c.id, admin.id, entry, "approve", "Self edited")


def test_python_invoice_and_settlement_replays_bind_the_complete_content(db, book):
    c, u, p, cash, sales, a = book
    contact = Contact(company_id=c.id, name="Client", contact_type="customer")
    db.add(contact)
    db.flush()
    key = uuid4()
    items = [InvoiceItem("Service", Decimal(1), 1000, 0, sales.id)]
    args = (
        db,
        c.id,
        u.id,
        "sale",
        key,
        "S-RETRY",
        contact.id,
        date(2026, 2, 1),
        date(2026, 2, 20),
        "Service",
        items,
        0,
        Decimal(0),
    )
    inv = finance.new_invoice(*args)
    assert finance.new_invoice(*args).id == key
    with pytest.raises(finance.FinanceError):
        finance.new_invoice(*args[:-1], Decimal(10))
    finance.issue_invoice(db, c.id, u.id, inv)
    pk = uuid4()
    payment_args = (db, c.id, u.id, inv, pk, "bank", 400, date(2026, 2, 2), "Reference")
    payment = finance.settle_invoice(*payment_args)
    assert finance.settle_invoice(*payment_args).id == payment.id
    with pytest.raises(finance.FinanceError):
        finance.settle_invoice(*payment_args[:-1], "Different reference")


def test_real_html_login_binds_company_to_the_new_session(client, db, seed_company):
    from app.core.security import hash_password

    c, user, *_ = seed_company
    password = "A-Strong-Test-Password-123!"
    user.password_hash = hash_password(password)
    db.commit()
    client.cookies.clear()
    page = client.get("/login")
    assert page.status_code == 200
    csrf = client.cookies.get(CSRF_COOKIE)
    result = client.post(
        "/login",
        data={
            "csrf": csrf,
            "email": user.email,
            "password": password,
            "next": "/dashboard",
        },
        follow_redirects=False,
    )
    assert result.status_code == 303, result.text
    assert result.headers["location"] == "/dashboard"
    assert client.get("/api/v1/auth/me").json()["active_company_id"] == str(c.id)
