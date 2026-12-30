# Cross-platform PowerShell harness. No Docker daemon, live site or external network is used.
$ErrorActionPreference = 'Stop'
$sourceDir = Join-Path $PSScriptRoot '../scripts/windows'
foreach ($script in (Get-ChildItem -LiteralPath $sourceDir -Filter '*.ps1')) {
    $tokens = $null
    $errors = $null
    $null = [System.Management.Automation.Language.Parser]::ParseFile($script.FullName, [ref]$tokens, [ref]$errors)
    if ($errors) { throw "$script $errors" }
}
. (Join-Path $sourceDir 'recovery.ps1')
$root = Join-Path ([IO.Path]::GetTempPath()) ('dr-test-' + [guid]::NewGuid().ToString('N'))
$mockPoint = '1798617889-613f5e4eb375'
$app = 'example:test'
$version = 'v0.5.22'
function Read-Host($message) { return $answers.Dequeue() }
function Get-ProjectContainers {}
function Read-Config {}
function Import-Images {}
function Assert-ImageRevision {}
function Start-Site {
    if (!(Test-Path -LiteralPath 'data/.recovery-hold') -or !(Test-Path -LiteralPath 'data/.secrets/recovered-environment.json')) {
        throw 'Missing recovery hold or configuration'
    }
    $script:started = $true
}
function docker.exe {
    if ($args[2] -ne 'pg_isready') { throw "Unexpected Docker invocation $args" }
    $global:LASTEXITCODE = 0
}
function Invoke-Docker {
    if ($args -contains 'service/recovery.py') {
        if ($args -notcontains '--read-only' -or $args -notcontains 'none') { throw 'Source must be isolated' }
        if ($args -contains 'verify') { $script:verified = $true; return }
        if ($args[-3] -ne 'prepare' -or $args[-2] -ne $mockPoint -or $args[-1] -ne $version) { throw "Unexpected arguments $args" }
        New-Item -ItemType Directory -Path (Join-Path $stage 'data/.secrets') -Force | Out-Null
        Set-Content -LiteralPath (Join-Path $stage 'data/.recovery-hold') -Value $mockPoint
        Set-Content -LiteralPath (Join-Path $stage 'environment.json') -Value '{}'
    } elseif ($args -contains 'pg_restore') {
        if ($args -notcontains '--single-transaction') { throw 'Missing transaction' }
        $script:imported = $true
    } elseif ($args -contains 'psql') { return '4' }
    elseif ($args[0] -eq 'inspect') { return '0' }
}
function Invoke-Test($Action) {
    $answers = New-Object System.Collections.Queue
    foreach ($answer in @($copy, (Join-Path $root 'key'), $mockPoint, 'RESTORE')) { $answers.Enqueue($answer) }
    Test-RecoverySource
}
$copy = Join-Path $root 'copy'
New-Item -ItemType Directory -Path (Join-Path $copy 'backup/manifest') -Force | Out-Null
Push-Location -LiteralPath $root
try {
    Set-Content -LiteralPath (Join-Path $copy "backup/manifest/$mockPoint.json") -Value '{}'
    Set-Content -LiteralPath 'key' -Value 'test'
    Set-Content -LiteralPath 'env.example' -Value 'ACADEMY_HOST=127.0.0.1'
    Invoke-Test verify
    if (!$verified -or $started -or (Test-Path 'data')) { throw 'Verify changed the site' }
    Invoke-Test restore
    if (!$started -or !$imported -or !(Test-Path '.env')) { throw 'Restore was incomplete' }
    $started = $false
    $rejected = $false
    try { Invoke-Test restore } catch { $rejected = $_.Exception.Message -match '禁止覆盖' }
    if (!$rejected -or $started) { throw 'Did not reject nonempty target' }
    Write-Host 'Parse, verify, fresh restore and overwrite protection passed.'
} finally {
    Pop-Location
    Remove-Item -LiteralPath $root -Recurse -Force
}
