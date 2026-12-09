import re
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from io import BytesIO

from openpyxl import load_workbook
from sqlalchemy import func, select

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.models.accounting import Account, JournalEntry
from app.models.identity import AuthSession, PasswordReset
from app.services import account_recovery, data_migration
from app.web.auth_pages import destination
from app.web.finance_context import day, jalali_display


def csrf(client, path):
    response = client.get(path)
    assert response.status_code == 200
    return re.search(r'name="csrf" value="([^"]+)', response.text)[1]


def workbook(include_invalid=False):
    book = load_workbook(BytesIO(data_migration.export_template()))
    book["accounts"].append(["A", "Imported root", "", "asset", 1])
    book["accounts"].append(["A1", "Imported leaf", "A", "asset", 0])
    book["contacts"].append(["Imported contact", "both", "00123", "", ""])
    book["journals"].append(
        ["legacy-1", "۱۴۰۵/۰۹/۱۸", "Imported document", "A1", 250, "", "00123", ""]
    )
    book["journals"].append(
        [
            "legacy-1",
            "2026-12-09",
            "Imported document",
            "4101",
            "",
            200 if include_invalid else 250,
            "",
            "",
        ]
    )
    out = BytesIO()
    book.save(out)
    return out.getvalue()


def test_staged_import_is_atomic_bound_to_bytes_and_repeat_safe(
    client, db, seed_company
):
    company, *_ = seed_company
    data = {"csrf": csrf(client, "/data-import"), "workspace_company": str(company.id)}

    def upload(contents, proof=""):
        return client.post(
            "/data-import",
            data={**data, "proof": proof},
            files={
                "file": (
                    "sample.xlsx",
                    contents,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )

    invalid = workbook(include_invalid=True)
    response = upload(invalid)
    assert response.status_code == 422 and "جمع بدهکار و بستانکار" in response.text
    package = workbook()
    preview = upload(package)
    assert preview.status_code == 200, preview.text
    proof = re.search(r'name="proof" value="([^"]+)', preview.text)[1]
    assert (
        db.scalar(
            select(Account).where(
                Account.company_id == company.id, Account.code == "A1"
            )
        )
        is None
    )
    assert upload(invalid, proof).status_code == 422
    assert upload(package, proof).status_code == 200
    assert "پیش‌تر" in upload(package, proof).text
    document = db.scalar(
        select(JournalEntry).where(JournalEntry.company_id == company.id)
    )
    assert document.status == "draft" and all(
        sum(getattr(line, key) for line in document.lines) == 250
        for key in ["debit", "credit"]
    )
    assert document.lines[0].contact.national_id == "00123"


def test_reset_does_not_store_link_revokes_sessions_and_is_single_use(
    client, db, seed_company
):
    _, user, *_ = seed_company
    token = account_recovery.issue_reset(db, user.email)
    stored = db.scalar(select(PasswordReset).where(PasswordReset.user_id == user.id))
    assert (
        stored.digest == sha256(token.encode()).hexdigest() and stored.digest != token
    )
    data = {
        "csrf": csrf(client, "/reset-password?token=" + token),
        "token": token,
        "password": "a replacement passphrase",
        "confirm": "a replacement passphrase",
    }
    response = client.post("/reset-password", data=data, follow_redirects=False)
    assert (
        response.status_code == 303
        and response.headers["location"] == "/login?password_changed=1"
    )
    db.refresh(user)
    assert verify_password(data["password"], user.password_hash)
    assert (
        db.scalar(
            select(func.count())
            .select_from(AuthSession)
            .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        )
        == 0
    )
    assert client.post("/reset-password", data=data).status_code == 422


def test_recovery_request_uses_uniform_user_message(
    client, db, seed_company, monkeypatch
):
    _, user, *_ = seed_company
    monkeypatch.setattr(settings, "smtp_host", "mail.test")
    monkeypatch.setattr(settings, "smtp_from", "service@example.test")
    queued = []
    monkeypatch.setattr(account_recovery, "deliver_reset", queued.append)
    form_token = csrf(client, "/forgot-password")
    one = client.post(
        "/forgot-password", data={"email": user.email, "csrf": form_token}
    )
    two = client.post(
        "/forgot-password", data={"email": "absent@example.test", "csrf": form_token}
    )
    assert one.status_code == two.status_code == 200 and one.text == two.text
    assert queued == [user.email, "absent@example.test"]


def test_expired_password_link_cannot_be_used(db, seed_company):
    _, user, *_ = seed_company
    token = account_recovery.issue_reset(db, user.email)
    stored = db.get(PasswordReset, sha256(token.encode()).hexdigest())
    stored.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    assert not account_recovery.reset_password(db, token, "a replacement passphrase")


def test_login_rate_limit_and_cookie_origin(client, db, seed_company):
    _, user, *_ = seed_company
    user.password_hash = hash_password("a known secure password")
    db.commit()
    assert (
        client.post(
            "/api/v1/auth/logout", headers={"Origin": "https://foreign.example"}
        ).status_code
        == 403
    )
    for _ in range(12):
        assert (
            client.post(
                "/api/v1/auth/login", json={"email": user.email, "password": "wrong"}
            ).status_code
            == 401
        )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": user.email, "password": "a known secure password"},
        ).status_code
        == 429
    )


def test_jalali_dates_and_login_destination():
    assert day("۱۴۰۵/۰۹/۱۸") == date(2026, 12, 9)
    assert day("2026-12-09") == date(2026, 12, 9)
    assert jalali_display(date(2026, 12, 9)) == "1405/09/18"
    assert destination("/accounting/new?opening=1") == "/accounting/new?opening=1"
    assert destination("https://external.example/dashboard") == "/dashboard"
    assert destination("/%2fexternal.example") == "/dashboard"
