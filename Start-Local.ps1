$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Check-Exit([string]$Message) {
    if ($LASTEXITCODE -ne 0) { throw $Message }
}
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) {
    Write-Host 'Creating Python environment...'
    if (Get-Command py -ErrorAction SilentlyContinue) { & py -3 -m venv .venv }
    elseif (Get-Command python -ErrorAction SilentlyContinue) { & python -m venv .venv }
    else { throw 'Install Python 3.11 or newer, then run this file again.' }
    Check-Exit 'Could not create the Python environment.'
}
Write-Host 'Checking application dependencies...'
& $Python -m pip install -e .
Check-Exit 'Dependency installation failed. Check your internet connection.'
if (-not (Test-Path '.env')) {
    Copy-Item '.env.example' '.env'
    $Secret = (& $Python -c 'import secrets; print(secrets.token_urlsafe(48))').Trim()
    $Contents = (Get-Content '.env' -Raw).Replace('replace-with-a-long-random-secret-before-deployment', $Secret)
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot '.env'), $Contents, (New-Object Text.UTF8Encoding($false)))
}
# Reuse a reachable database, including the database from a previous installation.
$Probe = @'
import sys
try:
    from app.db.session import engine
    with engine.connect():
        pass
except Exception:
    sys.exit(1)
'@
& $Python -c $Probe
if ($LASTEXITCODE -ne 0) {
    $DockerCommand = Get-Command docker -ErrorAction SilentlyContinue
    $Docker = if ($DockerCommand) { $DockerCommand.Source } else { Join-Path $env:ProgramFiles 'Docker\Docker\resources\bin\docker.exe' }
    if (-not (Test-Path $Docker)) { throw 'Open Docker Desktop. If it is not installed, install it first.' }
    & $Docker info *> $null
    Check-Exit 'Docker engine is not ready. Open Docker Desktop and wait for Engine running.'
    # This name matches the earlier project and preserves its named database volume.
    & $Docker compose -p hesabyarai-update up -d --wait db
    Check-Exit 'Database startup failed. Check Docker Desktop and port 5432.'
}
Write-Host 'Checking whether a backup is needed before migration...'
& $Python -m app.maintenance preflight
Check-Exit 'Automatic backup failed. The database was not migrated. Check the message above.'
Write-Host 'Applying database migrations (existing records are retained)...' 
& $Python -m alembic upgrade head
Check-Exit 'Database migration failed. Review the error above.'
Write-Host ''
Write-Host 'Keep Ollama open with the model qwen2.5:3b installed.'
Write-Host 'Open: http://127.0.0.1:8000/login'
Write-Host 'AI check: http://127.0.0.1:8000/api/v1/ai/health'
Write-Host 'Leave this window open. Press Ctrl+C to stop the website.'
& $Python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
