from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.api.routes.ai import ProposalIn
from app.core.config import settings
from app.models.accounting import JournalEntry
from app.models.ai_workspace import AIMessage, AIOperationProposal
from app.models.ledger_control import AuditEvent
from app.models.identity import Company, Role
from app.services import ai_workspace, finance
from app.services.finance import Posting


def test_chat_uses_posted_facts_and_preserves_history(
    client, db, seed_company, monkeypatch
):
    company, user, _, cash, sales = seed_company
    for amount, posted in ((1000, True), (99999, False)):
        finance.create_journal(
            db,
            company.id,
            user.id,
            date(2026, 3, 1),
            "فروش آزمایشی",
            [Posting(cash.id, debit=amount), Posting(sales.id, credit=amount)],
            post=posted,
        )
    seen = []

    def answer(prompt, context, history=None, fallback=None):
        seen.append((prompt, context, history))
        return "سود 1000 ریال است.", "local-llm"

    monkeypatch.setattr(ai_workspace, "generate_financial_answer", answer)
    base = f"/api/v1/companies/{company.id}/ai"
    response = client.post(base + "/conversations", json={})
    assert response.status_code == 201
    path = base + "/conversations/" + response.json()["id"]
    for text in ("سود چقدر است؟", "همان را توضیح بده"):
        response = client.post(path + "/messages", json={"message": text})
        assert response.status_code == 201, response.text
        assert response.json()["context_summary"]["revenue"] == 1000
        assert response.json()["mode"] == "local-llm"
        assert (
            "1,000"
            in response.json()["assistant_message"]["metadata"]["verified_context"]
        )
    assert len(seen[1][2]) == 2
    assert seen[1][2][0]["content"] == "سود چقدر است؟"
    messages = client.get(path).json()["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant", "user", "assistant"]
    assert client.post(path + "/messages", json={"message": "   "}).status_code == 422
    facts = client.post(base + "/tools", json={"tool": "financial_summary"}).json()[
        "result"
    ]
    assert facts["posted_entries"] == 1
    assert len(facts["recent_entries"]) == 1


def test_cross_company_chat_tools_and_proposals_are_blocked(client, db, seed_company):
    company, *_ = seed_company
    other = Company(name="Private company")
    db.add(other)
    db.flush()
    base = f"/api/v1/companies/{other.id}/ai"
    assert client.get(base + "/workspace").status_code == 404
    assert (
        client.post(base + "/tools", json={"tool": "trial_balance"}).status_code == 404
    )
    chat = client.post(
        f"/api/v1/companies/{company.id}/ai/conversations", json={}
    ).json()
    assert client.get(base + "/conversations/" + chat["id"]).status_code == 404


def proposal_payload(cash, sales):
    return {
        "operation_type": "journal_draft",
        "title": "پیشنهاد",
        "payload": {
            "entry_date": "2026-03-01",
            "description": "تست",
            "lines": [
                {"account_id": str(cash.id), "debit": 100},
                {"account_id": str(sales.id), "credit": 100},
            ],
        },
    }


@pytest.mark.parametrize(
    "bad", [None, "bad", [], {}, {"lines": [None]}, {"lines": [{"debit": "bad"}]}]
)
def test_malformed_proposal_is_validation_error(bad):
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ProposalIn.model_validate(
            {"operation_type": "journal_draft", "title": "test", "payload": bad}
        )


@pytest.mark.parametrize("amount", [True, 1.5, "100", -100])
def test_proposal_never_truncates_or_coerces_financial_amounts(amount, seed_company):
    from pydantic import ValidationError

    *_, cash, sales = seed_company
    payload = proposal_payload(cash, sales)
    payload["payload"]["lines"][0]["debit"] = amount
    with pytest.raises(ValidationError):
        ProposalIn.model_validate(payload)


def test_proposal_review_hash_and_permissions(client, db, seed_company):
    company, _user, _, cash, sales = seed_company
    base = f"/api/v1/companies/{company.id}/ai"
    chat = client.post(base + "/conversations", json={}).json()
    response = client.post(
        base + f"/conversations/{chat['id']}/proposals",
        json=proposal_payload(cash, sales),
    )
    assert response.status_code == 201, response.text
    proposal = response.json()
    path = base + f"/proposals/{proposal['id']}/review"
    assert (
        client.post(
            path, json={"decision": "approve", "payload_hash": "0" * 64}
        ).status_code
        == 409
    )
    approved = client.post(
        path, json={"decision": "approve", "payload_hash": proposal["payload_hash"]}
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["execution"] == "draft_created"
    assert approved.json()["execution_result"]["status"] == "draft"
    assert (
        db.scalar(select(func.count(JournalEntry.id)).where(
            JournalEntry.company_id == company.id,
            JournalEntry.source_type == "ai_agent",
        )) == 1
    )
    retry = client.post(
        path, json={"decision": "approve", "payload_hash": proposal["payload_hash"]}
    )
    assert retry.status_code == 200, retry.text
    assert retry.json()["execution"] == "already_executed"
    assert (
        db.scalar(select(func.count(JournalEntry.id)).where(
            JournalEntry.company_id == company.id,
            JournalEntry.source_type == "ai_agent",
        )) == 1
    )
    assert (
        db.scalar(select(func.count(AuditEvent.id)).where(
            AuditEvent.company_id == company.id,
            AuditEvent.action == "ai_proposal_executed",
        )) == 1
    )
    assert client.post(
        path, json={"decision": "reject", "payload_hash": proposal["payload_hash"]}
    ).status_code == 409
    role = db.scalar(
        select(Role).where(Role.company_id == company.id, Role.name == "owner")
    )
    role.name = "viewer"
    db.flush()
    assert (
        client.post(
            base + f"/conversations/{chat['id']}/proposals",
            json=proposal_payload(cash, sales),
        ).status_code
        == 403
    )


def test_foreign_account_and_invalid_date_proposals_fail(client, db, seed_company):
    company, _, _, cash, sales = seed_company
    base = f"/api/v1/companies/{company.id}/ai"
    chat = client.post(base + "/conversations", json={}).json()
    path = base + f"/conversations/{chat['id']}/proposals"
    payload = proposal_payload(cash, sales)
    payload["payload"]["lines"][0]["account_id"] = str(uuid4())
    assert client.post(path, json=payload).status_code == 422
    payload = proposal_payload(cash, sales)
    payload["payload"]["entry_date"] = "not-a-date"
    assert client.post(path, json=payload).status_code == 422


def test_offline_answer_is_persisted_and_human_readable(
    client, db, seed_company, monkeypatch
):
    monkeypatch.setattr(settings, "ai_enabled", False)
    company, *_ = seed_company
    base = f"/api/v1/companies/{company.id}/ai"
    chat = client.post(base + "/conversations", json={}).json()
    response = client.post(
        base + f"/conversations/{chat['id']}/messages", json={"message": "سود؟"}
    )
    assert response.json()["mode"] == "deterministic"
    assert "ریال" in response.json()["assistant_message"]["content"]
    assert (
        db.scalar(
            select(func.count(AIMessage.id)).where(AIMessage.company_id == company.id)
        )
        == 2
    )
    assert client.get("/api/v1/ai/health").json()["available"] is False
