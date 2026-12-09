import os
from datetime import date
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import models  # noqa
from app.models.identity import Company, User
from app.models.accounting import Account, FiscalPeriod


@pytest.fixture(scope="session")
def engine():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a disposable PostgreSQL database.")
    eng = create_engine(url, pool_pre_ping=True)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    conn = engine.connect()
    tx = conn.begin()
    session = sessionmaker(
        bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )()
    yield session
    session.close()
    if tx.is_active:
        tx.rollback()
    conn.close()


@pytest.fixture
def seed_company(db):
    import uuid

    company = Company(name="Test Company")
    user = User(
        email=f"{uuid.uuid4()}@example.test",
        full_name="Test User",
        password_hash="test-hash",
    )
    db.add_all([company, user])
    db.flush()
    period = FiscalPeriod(
        company_id=company.id,
        name="FY Test",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 29),
    )
    cash = Account(
        company_id=company.id,
        code="1101",
        name="Cash",
        account_type="asset",
        normal_balance="debit",
    )
    sales = Account(
        company_id=company.id,
        code="4101",
        name="Sales",
        account_type="revenue",
        normal_balance="credit",
    )
    db.add_all([period, cash, sales])
    db.flush()
    from app.models.identity import Role, CompanyMember

    role = Role(company_id=company.id, name="owner")
    db.add(role)
    db.flush()
    db.add(
        CompanyMember(
            company_id=company.id, user_id=user.id, role_id=role.id, status="active"
        )
    )
    db.flush()
    return company, user, period, cash, sales


@pytest.fixture
def client(db, seed_company):
    from fastapi.testclient import TestClient
    from app.api.deps import get_db, get_current_user
    from app.main import app
    from app.models.identity import Role, CompanyMember

    company, user, *_ = seed_company
    db.commit()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: user
    try:
        import uuid

        def request_key(request):
            if request.method == "POST" and "Idempotency-Key" not in request.headers:
                request.headers["Idempotency-Key"] = str(uuid.uuid4())

        from app.api.routes.auth import _issue_session
        from app.core.config import settings

        token = _issue_session(user, db, None)
        with TestClient(app) as browser:
            browser.cookies.set(settings.auth_cookie_name, token)
            browser.cookies.set("hesabyar_active_company", str(company.id))
            browser.event_hooks["request"].append(request_key)
            yield browser
    finally:
        app.dependency_overrides.clear()
