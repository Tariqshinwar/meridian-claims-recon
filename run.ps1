$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install -r requirements.txt
$env:PYTHONPATH = "$PSScriptRoot\src"
.\.venv\Scripts\python -m uvicorn meridian.main:app --host 127.0.0.1 --port 8090
