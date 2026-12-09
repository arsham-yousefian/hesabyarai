"""Demo entry is independent of a previously selected financial workspace."""

from uuid import UUID

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.models.accounting import JournalEntry
from app.models.identity import Company
from app.web.common import AUTH_COOKIE, COMPANY_COOKIE, CSRF_COOKIE


@pytest.mark.parametrize("old_auth", [None, "expired-or-invalid-session"])
def test_demo_accepts_stale_company_cookie_without_binding_to_it(
    client, db, seed_company, monkeypatch, old_auth
):
    monkeypatch.setattr(settings, "demo_mode", True)
    company, *_ = seed_company
    client.cookies.clear()
    client.cookies.set(COMPANY_COOKIE, str(company.id), domain="testserver.local")
    client.cookies.set(CSRF_COOKIE, "demo-csrf-token", domain="testserver.local")
    if old_auth:
        client.cookies.set(AUTH_COOKIE, old_auth, domain="testserver.local")
    response = client.post(
        "/try-demo", data={"csrf": "demo-csrf-token"}, follow_redirects=False
    )
    assert response.status_code == 303, response.text
    assert response.headers["location"] == "/dashboard"
    selected = UUID(client.cookies.get(COMPANY_COOKIE))
    assert selected != company.id
    assert db.get(Company, selected).name == "شرکت آزمایشی آبان"
    assert (
        db.scalar(
            select(func.count())
            .select_from(JournalEntry)
            .where(JournalEntry.company_id == company.id)
        )
        == 0
    )
    assert (
        db.scalar(
            select(func.count())
            .select_from(JournalEntry)
            .where(JournalEntry.company_id == selected)
        )
        > 0
    )


def test_demo_reentry_reuses_the_same_company_without_duplicate_records(
    client, db, monkeypatch
):
    monkeypatch.setattr(settings, "demo_mode", True)
    old_company = client.cookies.get(COMPANY_COOKIE)
    client.cookies.clear()
    client.cookies.set(COMPANY_COOKIE, old_company, domain="testserver.local")
    client.cookies.set(CSRF_COOKIE, "demo-csrf-token", domain="testserver.local")
    first = client.post(
        "/try-demo", data={"csrf": "demo-csrf-token"}, follow_redirects=False
    )
    assert first.status_code == 303, first.text
    selected = UUID(client.cookies.get(COMPANY_COOKIE))
    count = db.scalar(
        select(func.count())
        .select_from(JournalEntry)
        .where(JournalEntry.company_id == selected)
    )
    second = client.post(
        "/try-demo", data={"csrf": "demo-csrf-token"}, follow_redirects=False
    )
    assert second.status_code == 303, second.text
    assert UUID(client.cookies.get(COMPANY_COOKIE)) == selected
    assert (
        db.scalar(
            select(func.count())
            .select_from(JournalEntry)
            .where(JournalEntry.company_id == selected)
        )
        == count
    )


def test_demo_entry_still_requires_valid_csrf(client, db, monkeypatch):
    monkeypatch.setattr(settings, "demo_mode", True)
    client.cookies.set(CSRF_COOKIE, "correct-token")
    before = db.scalar(select(func.count()).select_from(Company))
    response = client.post(
        "/try-demo", data={"csrf": "wrong-token"}, follow_redirects=False
    )
    assert response.status_code == 403
    assert db.scalar(select(func.count()).select_from(Company)) == before


def test_financial_form_still_requires_company_binding(client):
    client.cookies.set(CSRF_COOKIE, "correct-token")
    response = client.post(
        "/expenses", data={"csrf": "correct-token"}, follow_redirects=False
    )
    assert response.status_code == 409
    assert "شناسهٔ شرکت فرم" in response.json()["detail"]
