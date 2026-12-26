# Creates .env with random secrets. Never overwrites an existing .env.
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
$target = Join-Path $root '.env'
if (Test-Path $target) { Write-Output '.env already exists. Nothing changed.'; exit 0 }
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
function New-RandomHex {
    $bytes = New-Object byte[] 32
    $rng.GetBytes($bytes)
    -join ($bytes | ForEach-Object { $_.ToString('x2') })
}
$secrets = 'POSTGRES_PASSWORD=', 'DB_OWNER_PASSWORD=', 'DB_APP_PASSWORD=', 'REDIS_PASSWORD=', 'SECRET_KEY=', 'FIELD_ENCRYPTION_KEY='
$lines = Get-Content (Join-Path $root '.env.example') | ForEach-Object {
    if ($secrets -contains $_) { $_ + (New-RandomHex) } else { $_ }
}
[System.IO.File]::WriteAllText($target, (($lines -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding $false))
Write-Output 'Created .env with random secrets. Next: docker compose up --build -d --wait'
