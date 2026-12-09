from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_banking_hub_routes_and_tenant_scope():
    source = (ROOT / "app/api/routes/banking.py").read_text(encoding="utf-8")
    assert 'prefix="/api/v1/companies/{company_id}/banking"' in source
    assert '@router.post("/accounts/{bank_account_id}/import"' in source
    assert "BankTransaction.company_id==company_id" in source
    assert "account_number_fingerprint" in source


def test_banking_models_and_migration_chain():
    models = (ROOT / "app/models/banking.py").read_text(encoding="utf-8")
    migration = (ROOT / "migrations/versions/0012_banking_hub.py").read_text(encoding="utf-8")
    assert '"bank_accounts"' in models and '"bank_transactions"' in models
    assert 'revision = "0012_banking_hub"' in migration
    assert 'down_revision = "0011_ocr_document_intelligence"' in migration


def test_banking_ui_exposes_multi_account_import_and_reconciliation():
    ui = (ROOT / "app/banking/page.tsx").read_text(encoding="utf-8")
    assert "افزودن حساب بانکی" in ui
    assert "وارد کردن گردش حساب" in ui
    assert "بررسی و تطبیق" in ui
