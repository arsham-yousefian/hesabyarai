import json
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from app.models.accounting import Account, AccountDefault, Contact
from app.models.ai_workspace import AIMessage
from app.services import ai_workspace, finance
from app.services.finance import InvoiceItem
from app.web.common import CSRF_COOKIE


@pytest.mark.parametrize("paid", [0, 400])
def test_invoice_context_and_html_chat_keep_integer_money(
    client, db, seed_company, monkeypatch, paid
):
    c, u, period, cash, sales = seed_company
    trade = Account(
        company_id=c.id,
        code="120101",
        name="Receivables",
        account_type="asset",
        normal_balance="debit",
    )
    person = Contact(company_id=c.id, name="Customer", contact_type="customer")
    db.add_all([trade, person])
    db.flush()
    db.add_all(
        [
            AccountDefault(company_id=c.id, purpose="receivables", account_id=trade.id),
            AccountDefault(company_id=c.id, purpose="cash", account_id=cash.id),
        ]
    )
    db.flush()
    amount = 9_000_000_000_000_000
    invoice = finance.new_invoice(
        db,
        c.id,
        u.id,
        "sale",
        uuid4(),
        "AI-INVOICE",
        person.id,
        date(2026, 1, 1),
        date(2026, 1, 20),
        "Services",
        [InvoiceItem("Service", Decimal(1), amount, 0, sales.id)],
        0,
        Decimal(0),
    )
    finance.issue_invoice(db, c.id, u.id, invoice)
    if paid:
        finance.settle_invoice(
            db, c.id, u.id, invoice, uuid4(), "cash", paid, date(2026, 1, 2), "RCPT"
        )
    db.commit()
    text, facts = ai_workspace.company_context(db, c.id)
    assert json.loads(text)["receivables"] == amount - paid
    assert type(facts["receivables"]) is int
    assert type(facts["open_invoices"][0]["remaining"]) is int
    seen = []

    def answer(prompt, context, history=None, fallback=None):
        seen.append(json.loads(context))
        return "پاسخ آزمایشی مدل با اطلاعات واقعی دفتر.", "local-llm"

    monkeypatch.setattr(ai_workspace, "generate_financial_answer", answer)
    from app.api.routes import ai

    monkeypatch.setattr(
        ai,
        "ai_health",
        lambda: {"provider": "ollama", "model": "qwen2.5:3b", "available": True},
    )
    client.cookies.set(CSRF_COOKIE, "ai-csrf")
    response = client.post(
        "/assistant",
        data={
            "csrf": "ai-csrf",
            "workspace_company": str(c.id),
            "prompt": "سود و مانده مطالبات چقدر است؟",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303, response.text
    assert seen[0]["receivables"] == amount - paid
    page = client.get(response.headers["location"])
    assert page.status_code == 200, page.text
    assert "پاسخ آزمایشی مدل" in page.text
    assert (
        db.scalar(
            select(func.count())
            .select_from(AIMessage)
            .where(AIMessage.company_id == c.id)
        )
        == 2
    )
    tool = client.post(
        f"/api/v1/companies/{c.id}/ai/tools", json={"tool": "financial_summary"}
    )
    assert tool.status_code == 200, tool.text
    assert tool.json()["result"]["receivables"] == amount - paid
