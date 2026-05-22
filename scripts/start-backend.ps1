$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\backend"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error @"
未检测到 uv。请先安装：
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
文档: https://docs.astral.sh/uv/getting-started/installation/
"@
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "已创建 backend\.env，请填写 OPENAI_API_KEY 后重新运行。"
}

Write-Host "正在使用 uv 同步依赖并创建虚拟环境..."
uv sync

Write-Host "启动后端服务..."
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
