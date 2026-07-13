$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$DataDir = Join-Path $env:APPDATA "ZhenhaiLexiang"
$Venv = Join-Path $DataDir "venv"

if ($env:PYTHON) {
    $Python = $env:PYTHON
    $PythonArgs = @()
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $Python = "py"
    $PythonArgs = @("-3")
} else {
    $Python = "python"
    $PythonArgs = @()
}

& $Python @PythonArgs -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
if ($LASTEXITCODE -ne 0) { throw "需要 Python 3.10 或更高版本。" }

Write-Host "正在准备本地运行环境，请稍候…"
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
& $Python @PythonArgs -m venv $Venv
& "$Venv\Scripts\python.exe" -m pip install --upgrade pip | Out-Null
& "$Venv\Scripts\python.exe" -m pip install $Root | Out-Null
& "$Venv\Scripts\lexiang-mcp.exe" setup
