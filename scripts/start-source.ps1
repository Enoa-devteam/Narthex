param(
    [switch]$Prepare,
    [switch]$Check,
    [string]$DataDir,
    [int]$Port = 8084,
    [string[]]$Probe = @()
)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$oldEnv = $env:UV_PROJECT_ENVIRONMENT
if ($DataDir) { $DataDir = (Resolve-Path -LiteralPath $DataDir).Path }
else { $DataDir = Join-Path $root "state/source/data" }
Push-Location $root
try {
    $env:UV_PROJECT_ENVIRONMENT = Join-Path $root "state/source-env"
    $python = Join-Path $env:UV_PROJECT_ENVIRONMENT "Scripts/python.exe"
    if ($Prepare) {
        uv sync --python 3.14 --frozen
        if ($LASTEXITCODE) { throw "uv sync failed" }
        npm.cmd --prefix web ci --no-audit --no-fund
        if ($LASTEXITCODE) { throw "npm ci failed" }
        npm.cmd --prefix web run build
        if ($LASTEXITCODE) { throw "web build failed" }
    }
    if (!(Test-Path $python)) { throw "Run with -Prepare first" }
    & $python -I src/zim_pro/library/compat.py
    if ($LASTEXITCODE) { throw "libzim check failed" }
    $options = @("--data", $DataDir, "--port", $Port)
    if ($Check) { $options += "--check" }
    foreach ($pair in $Probe) { $options += @("--probe", $pair) }
    & $python -I -X utf8 scripts/source.py @options
    if ($LASTEXITCODE) { throw "Source launch failed" }
} finally {
    $env:UV_PROJECT_ENVIRONMENT = $oldEnv
    Pop-Location
}
