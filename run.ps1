$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    python -m venv .venv
}
& ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if (-not (Test-Path "instance\seekdb_data")) {
    Write-Host "首次运行，正在初始化 SeekDB 数据库和 BGE 向量..." -ForegroundColor Cyan
    & ".venv\Scripts\python.exe" init_db.py
}
Write-Host "启动 http://127.0.0.1:5000 ..." -ForegroundColor Green
& ".venv\Scripts\python.exe" run.py
