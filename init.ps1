$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    python scripts/check_docs.py
    if ($LASTEXITCODE) { throw 'Documentation check failed' }
    uv run --frozen --inexact ruff check src tests
    if ($LASTEXITCODE) { throw 'Lint failed' }
    uv run --frozen --inexact ruff format --check src tests
    if ($LASTEXITCODE) { throw 'Format check failed' }
    uv run --frozen --inexact pytest -q
    if ($LASTEXITCODE) { throw 'Tests failed' }
    npm --prefix web test
    if ($LASTEXITCODE) { throw 'Web tests failed' }
    npm --prefix web run build
    if ($LASTEXITCODE) { throw 'Web build failed' }
} finally { Pop-Location }
