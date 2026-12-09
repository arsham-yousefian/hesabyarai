$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'Install Node.js 20.9 or newer first.' }
Write-Host 'Leave Start-Local running on port 8000.'
& npm.cmd ci
if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
Write-Host 'Open http://127.0.0.1:3000 after Ready appears.'
& npm.cmd run dev -- --hostname 127.0.0.1
