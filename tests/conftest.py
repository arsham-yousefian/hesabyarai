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
    session = sessionmaker(bind=conn, expire_on_commit=False)()
    yield session
    session.close()
    tx.rollback()
    conn.close()

@pytest.fixture
def seed_company(db):
    import uuid
    company = Company(name="Test Company")
    user = User(email=f"{uuid.uuid4()}@example.test", full_name="Test User", password_hash="test-hash")
    db.add_all([company, user]); db.flush()
    period = FiscalPeriod(company_id=company.id, name="FY Test", start_date=date(2026,1,1), end_date=date(2026,12,29))
    cash = Account(company_id=company.id, code="1101", name="Cash", account_type="asset", normal_balance="debit")
    sales = Account(company_id=company.id, code="4101", name="Sales", account_type="revenue", normal_balance="credit")
    db.add_all([period, cash, sales]); db.flush()
    return company, user, period, cash, sales
