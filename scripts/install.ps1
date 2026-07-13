$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = if ($env:PYTHON) { $env:PYTHON } else { "python" }

& $Python -m pip install --user $Root
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& lexiang-mcp configure
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& lexiang-mcp doctor
