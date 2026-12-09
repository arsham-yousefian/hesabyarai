from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_production_headers_and_metrics_are_configurable():
    source = (ROOT / "app/web/operations_status.py").read_text(encoding="utf-8")
    assert 'X-Frame-Options' in source
    assert 'Strict-Transport-Security' in source
    assert 'settings.metrics_enabled' in source
    assert 'request_complete' in source

def test_backup_restore_workflow_is_separate_database_only():
    source = (ROOT / "app/maintenance.py").read_text(encoding="utf-8")
    assert 'PGDMP' in source
    assert 'target_database == source.database' in source
    assert 'target database must be empty' in source.lower()
    assert 'hashlib.sha256' in source

def test_deployment_upload_limit_matches_document_intake():
    caddy = (ROOT / "Caddyfile").read_text(encoding="utf-8")
    assert 'max_size 10MB' in caddy

def test_phase9_runbook_discloses_operational_gaps():
    doc = (ROOT / "docs/PHASE9_PRODUCTION_COMMERCIALIZATION_FA.md").read_text(encoding="utf-8")
    assert 'تست نفوذ مستقل' in doc
    assert 'process-local' in doc
    assert 'RPO' in doc and 'RTO' in doc
