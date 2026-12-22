# Windows PowerShell 5.1 (64-bit). Only process SIDs approved in the local list.
param(
    [Parameter(Mandatory=$true)][string]$AcademyOrigin,
    [Parameter(Mandatory=$true)][string]$ApprovedFile,
    [Parameter(Mandatory=$true)][string]$KeyFile
)
$ErrorActionPreference = 'Stop'
if ($AcademyOrigin -notmatch '^https://[a-zA-Z0-9.-]+(:[0-9]{1,5})?$') { throw 'Expected HTTPS origin' }
$key = (Get-Content -LiteralPath $KeyFile -Raw -Encoding ASCII).Trim()
if ($key -notmatch '^[A-Za-z0-9_-]{43,128}$') { throw 'Invalid sync key' }
$ids = @(Get-Content -LiteralPath $ApprovedFile -Encoding UTF8 | Where-Object { $_.Trim() })
if (!$ids.Count) { throw 'Empty approved SID list' }
$timestamp = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$rows = @()
$missing = 0
foreach ($id in $ids) {
    if ($id -notmatch '^S-1-5-21-([0-9]{1,10}-){3}[0-9]{4,10}$') { throw 'Invalid SID' }
    try { $user = Get-LocalUser -SID ([System.Security.Principal.SecurityIdentifier]$id) -ErrorAction Stop }
    catch { $missing++; continue }
    $rows += @{sid=$user.SID.Value; name=[string]$user.FullName; dept=[string]$user.Description; enabled=$user.Enabled}
}
for ($i=0; $i -lt $rows.Count; $i+=200) {
    $last = [Math]::Min($i+199, $rows.Count-1)
    $body = @{timestamp=$timestamp; rows=@($rows[$i..$last])} | ConvertTo-Json -Depth 4 -Compress
    $result = Invoke-RestMethod -Uri "$AcademyOrigin/integrations/windows/sync" -Method Post -MaximumRedirection 0 -TimeoutSec 90 -Headers @{Authorization="Bearer $key"} -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
    Write-Output ("Changed {0}, skipped {1}" -f $result.changed.Count,$result.skipped)
}
if ($missing) { throw "Could not read $missing approved accounts. No action taken for them." }
