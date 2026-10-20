$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$envPath = Join-Path $root '.env'
if (Test-Path -LiteralPath $envPath) {
    Write-Host '.env already exists; preserving it.'
    exit 0
}
$template = Get-Content -Raw -LiteralPath (Join-Path $root '.env.example')
$password = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$contents = $template.Replace('replace-with-a-local-password', $password)
[IO.File]::WriteAllText($envPath, $contents, [Text.UTF8Encoding]::new($false))
Write-Host 'Created ignored .env with a random local database password.'
