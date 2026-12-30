# Windows PowerShell 5.1. Reconstruct the verified full archive before normal upgrade.
param([Parameter(Mandatory=$true)][ValidateSet('check','upgrade')][string]$Action, [string]$SiteRoot)
$ErrorActionPreference = 'Stop'
$release = $PSScriptRoot

function Get-OnlyContainer([string]$service) {
    $ids = @(docker.exe ps -aq --filter 'label=com.docker.compose.project=zhixu-academy' --filter "label=com.docker.compose.service=$service")
    if ($LASTEXITCODE -ne 0 -or $ids.Count -ne 1) { throw "无法确认原容器 $service，请保留原站点容器。" }
    return $ids[0]
}

function Restore-Archive {
    $checks = Get-Content -LiteralPath (Join-Path $release 'delta-checksums.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($name in @('incremental.py','incremental.ps1','deploy.ps1','checksums.json','delta.json','images.delta','VERSION','COMMIT','compose.yaml','upgrade.py','04-start.bat','05-online-update.bat','online.ps1','online_update.py','06-backup.bat','07-verify-backup.bat','08-restore.bat','09-resume.bat','recovery.ps1','rotate.sh','env.example')) {
        if ((Get-FileHash -LiteralPath (Join-Path $release $name) -Algorithm SHA256).Hash -ne $checks.$name) {
            throw "增量包文件损坏 $name"
        }
    }
    $sums = Get-Content -LiteralPath (Join-Path $release 'checksums.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $archive = Join-Path $release 'images.tar'
    if (Test-Path -LiteralPath $archive) {
        if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $sums.'images.tar') {
            throw '已有镜像文件不匹配，请解压到新的独立目录。'
        }
        return
    }
    $container = Get-OnlyContainer 'academy'
    $image = docker.exe inspect --format '{{.Image}}' $container
    if ($LASTEXITCODE -ne 0 -or $image -notmatch '^sha256:[0-9a-f]{64}$') { throw '无法确认原应用镜像。' }
    $projects = docker.exe compose ls --all --format json
    if ($LASTEXITCODE -ne 0) { throw '无法读取 Compose 项目。' }
    $site = @((($projects -join "`n") | ConvertFrom-Json) | Where-Object { $_.Name -eq 'zhixu-academy' })
    if ($site.Count -ne 1 -or !$site[0].ConfigFiles) { throw '找不到原运行目录。' }
    $root = Split-Path -Parent $site[0].ConfigFiles
    if ($root -eq $release -or $root.Contains(',') -or $release.Contains(',')) { throw '请解压到独立目录，路径不能含逗号。' }
    $old = Join-Path $root 'images.tar'
    $work = Join-Path $release ('restore-' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $work | Out-Null
    try {
        if (!(Test-Path -LiteralPath $old -PathType Leaf)) {
            Write-Host '原目录没有 images.tar，正在从本机 Docker 导出运行层。'
            $old = Join-Path $work 'previous.tar'
            $worker = Get-OnlyContainer 'media-worker'
            $pg = Get-OnlyContainer 'postgres'
            $images = @(docker.exe inspect --format '{{.Image}}' $container $worker $pg)
            if ($LASTEXITCODE -ne 0 -or $images.Count -ne 3) { throw '读取本地镜像失败。' }
            docker.exe image save --output $old @images
            if ($LASTEXITCODE -ne 0) { throw '导出本地镜像失败。' }
        }
        Write-Host '正在复用旧版运行层并校验目标镜像。'
        docker.exe run --rm --pull never --network none --read-only --user 0:0 --cap-drop ALL --security-opt no-new-privileges:true --mount "type=bind,source=$old,target=/base.tar,readonly" --mount "type=bind,source=$release,target=/patch,readonly" --mount "type=bind,source=$work,target=/result" --entrypoint python $image -I -B /patch/incremental.py restore /base.tar /result/images.tar
        if ($LASTEXITCODE -ne 0) { throw '运行层不兼容或空间不足。请使用完整离线包，原站点未停止。' }
        $built = Join-Path $work 'images.tar'
        if ((Get-FileHash -LiteralPath $built -Algorithm SHA256).Hash -ne $sums.'images.tar') { throw '目标镜像校验失败。' }
        [IO.File]::Move($built, $archive)
    } finally {
        if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
    }
}

try {
    Restore-Archive
    & (Join-Path $release 'deploy.ps1') -Action $Action -SiteRoot $SiteRoot
    exit $LASTEXITCODE
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
