param(
    [Parameter(Position = 0)]
    [ValidateSet('up', 'down', 'logs', 'migrate', 'backend', 'frontend', 'test', 'lint', 'typecheck', 'check')]
    [string]$Task = 'up'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent

function Invoke-Checked {
    param([string]$Command, [string[]]$Arguments)
    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Command failed with exit code $LASTEXITCODE" }
}

function Invoke-Backend {
    param([string[]]$Arguments)
    $python = Join-Path $root 'backend\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        $python = Join-Path $root 'backend/.venv/bin/python'
    }
    if (-not (Test-Path -LiteralPath $python)) { throw 'Run uv sync in backend first.' }
    Push-Location (Join-Path $root 'backend')
    try { Invoke-Checked $python $Arguments } finally { Pop-Location }
}

function Invoke-Frontend {
    param([string]$Script)
    Push-Location (Join-Path $root 'frontend')
    try { Invoke-Checked 'npm' @('run', $Script) } finally { Pop-Location }
}

Push-Location $root
try {
    switch ($Task) {
        'up' { Invoke-Checked 'docker' @('compose', 'up', '--build', '-d', '--wait') }
        'down' { Invoke-Checked 'docker' @('compose', 'down') }
        'logs' { Invoke-Checked 'docker' @('compose', 'logs', '-f') }
        'migrate' { Invoke-Checked 'docker' @('compose', 'exec', 'backend', 'alembic', 'upgrade', 'head') }
        'backend' { Invoke-Backend @('-m', 'uvicorn', 'app.main:app', '--reload', '--no-access-log') }
        'frontend' { Invoke-Frontend 'dev' }
        'test' { Invoke-Backend @('-m', 'pytest'); Invoke-Frontend 'test' }
        'lint' { Invoke-Backend @('-m', 'ruff', 'check', '.'); Invoke-Backend @('-m', 'ruff', 'format', '--check', '.'); Invoke-Frontend 'lint'; Invoke-Frontend 'format:check' }
        'typecheck' { Invoke-Backend @('-m', 'mypy'); Invoke-Frontend 'typecheck' }
        'check' {
            Invoke-Backend @('-m', 'ruff', 'check', '.')
            Invoke-Backend @('-m', 'ruff', 'format', '--check', '.')
            Invoke-Backend @('-m', 'mypy')
            Invoke-Backend @('-m', 'pytest')
            foreach ($script in @('lint', 'format:check', 'test', 'build')) { Invoke-Frontend $script }
        }
    }
} finally { Pop-Location }
