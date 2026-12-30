# PowerShell 5.1 and Docker Desktop Linux containers. No administrator rights required.
param([Parameter(Mandatory=$true)][ValidateSet('install','check','upgrade','start','backup','verify','restore','resume')][string]$Action, [string]$SiteRoot)
$ErrorActionPreference = 'Stop'
$utf8 = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding = $utf8
$release = $PSScriptRoot
$project = 'zhixu-academy'

function Invoke-Docker {
    & docker.exe @args
    if ($LASTEXITCODE -ne 0) { throw "Docker 执行失败，请检查上方输出。" }
}
function Read-JsonOutput($lines) {
    return (($lines -join "`n") | ConvertFrom-Json)
}
function Read-Version($root) {
    $value = [IO.File]::ReadAllText((Join-Path $root 'VERSION')).Trim()
    if ($value -notmatch '^v[0-9]+\.[0-9]+\.[0-9]+(-rc\.[0-9]+)?$') { throw 'VERSION 文件无效。' }
    return $value
}
function Get-ProjectContainers {
    $ids = @(Invoke-Docker ps -aq --filter "label=com.docker.compose.project=$project")
    if ($ids.Count) {
        $raw = Invoke-Docker inspect @ids
        foreach ($item in (Read-JsonOutput $raw)) {
            # Only pass classification flags, mounts and port mappings to the isolated checker.
            $urls = @($item.Config.Env -cmatch '^DATABASE_URL=.+')
            $legacy = $urls.Count -eq 1 -and $urls[0] -ceq 'DATABASE_URL=postgresql://zhixu:zhixu@postgres:5432/zhixu'
            $labels = $item.Config.Labels
            @{
                Image=$item.Image; Tag=$item.Config.Image; Id=$item.Id; Running=$item.State.Running
                Config = @{Labels=@{
                    'com.docker.compose.project'=$labels.'com.docker.compose.project'
                    'com.docker.compose.service'=$labels.'com.docker.compose.service'
                }; ExternalDb=($urls.Count -gt 0 -and !$legacy); LegacyDb=$legacy}
                HostConfig = @{PortBindings=$item.HostConfig.PortBindings}
                Mounts = $item.Mounts
            }
        }
    }
}
function Assert-ProjectPath($root) {
    $expected = [IO.Path]::GetFullPath((Join-Path $root 'compose.yaml'))
    $projects = Read-JsonOutput (Invoke-Docker compose ls --all --format json)
    foreach ($p in $projects) {
        if ($p.Name -eq $project) {
            $actual = [string]$p.ConfigFiles
            if (!$actual -or [IO.Path]::GetFullPath($actual) -ne $expected) {
                throw "检测到另一套部署，已停止操作。当前项目使用 $actual"
            }
        }
    }
}
function Assert-Package {
    $files = Read-JsonOutput (Get-Content -LiteralPath (Join-Path $release 'checksums.json') -Raw -Encoding UTF8)
    foreach ($name in @('VERSION','COMMIT','compose.yaml','rotate.sh','upgrade.py','deploy.ps1','env.example','04-start.bat','05-online-update.bat','online.ps1','online_update.py','06-backup.bat','07-verify-backup.bat','08-restore.bat','09-resume.bat','recovery.ps1','images.tar')) {
        $actual = (Get-FileHash -LiteralPath (Join-Path $release $name) -Algorithm SHA256).Hash
        if ($actual -ne $files.$name) { throw "安装包文件损坏或版本错误 $name" }
    }
}
function Import-Images {
    Write-Host '正在校验并导入离线镜像。'
    Assert-Package
    Invoke-Docker load -i (Join-Path $release 'images.tar')
    Assert-ImageRevision $release
    Invoke-Docker run --rm --network none --pull never $app python -c "import gunicorn,psycopg,qrcode.image.svg,cryptography,server,wechat;from pathlib import Path;assert Path('/app/dist/next/index.html').is_file() and list(Path('/app/dist/next/assets').glob('*.js'))"
    Invoke-Docker run --rm --network none --pull never $worker sh -ec "python -c 'import worker,psycopg,cryptography'; command -v ffmpeg; command -v pdftoppm; command -v soffice"
    Invoke-Docker run --rm --network none --pull never postgres:16-alpine postgres --version
}
function Assert-ImageRevision($directory) {
    $revision = [IO.File]::ReadAllText((Join-Path $directory 'COMMIT')).Trim()
    foreach ($image in @($app,$worker)) {
        $meta = Read-JsonOutput (Invoke-Docker image inspect $image)
        if ($meta[0].Config.Labels.'org.opencontainers.image.revision' -ne $revision -or
            $meta[0].Config.Labels.'org.opencontainers.image.version' -ne $version) { throw "镜像来源不匹配 $image" }
    }
}
function Read-Config {
    $cfg = Read-JsonOutput (Invoke-Docker @compose config --format json)
    if ($cfg.name -ne $project) { throw '请使用默认项目名 zhixu-academy。' }
    $settings = @(Invoke-Docker @compose config --environment)
    if ($settings -cmatch '^(ACADEMY_DATA_DIR|ACADEMY_BACKUP_DIR|ACADEMY_BACKUP_WORK|DATABASE_URL)=.+') { throw '仅支持本地 data、backup 和内置数据库。检测到自定义路径或数据库地址。' }
    $expected = [IO.Path]::GetFullPath((Join-Path $root 'data'))
    foreach ($key in @('academy','media-worker','notification-worker')) {
        $svc = $cfg.services.$key
        $mount = @($svc.volumes | Where-Object { $_.target -eq '/data' })
        if ($mount.Count -ne 1 -or $mount[0].type -ne 'bind' -or
            [IO.Path]::GetFullPath($mount[0].source) -ne $expected -or $svc.environment.DATABASE_URL) {
            throw "数据目录或数据库不匹配 $key"
        }
        $expectedImage = if ($key -eq 'media-worker') { $worker } else { $app }
        if ($svc.image -ne $expectedImage) { throw "版本和镜像不一致 $key" }
    }
    $pg = @($cfg.services.postgres.volumes | Where-Object { $_.target -eq '/var/lib/postgresql/data' })
    if ($pg.Count -ne 1 -or [IO.Path]::GetFullPath($pg[0].source) -ne (Join-Path $expected 'postgres')) {
        throw '数据库挂载错误。'
    }
    $port = $cfg.services.academy.ports[0]
    Write-Host "运行目录 $root"
    Write-Host "目标版本 $version    监听 $($port.host_ip):$($port.published)    微信提醒 $($cfg.services.academy.environment.ACADEMY_WECHAT_NOTICES)"
    foreach ($entry in $cfg.services.PSObject.Properties) {
        $envBlock=$entry.Value.environment
        if ($envBlock) { $entry.Value.environment = @{DATABASE_URL=[bool]$envBlock.DATABASE_URL} }
    }
    return $cfg
}
function Test-Upgrade {
    $cfg = Read-Config
    $items = @(Get-ProjectContainers)
    $payload = @{config=$cfg;containers=$items} | ConvertTo-Json -Compress -Depth 20
    $env:UPGRADE_ROOT = $root
    $report = $payload | docker.exe run --rm -i --pull never --network none --env UPGRADE_ROOT --mount "$siteMount,readonly" --mount $releaseMount $app python /release/upgrade.py check
    if ($LASTEXITCODE -ne 0) { throw '原地升级预检失败，未停止服务。' }
    $report | Where-Object { $_ -ne 'PRESERVE_LEGACY_BIND' } | ForEach-Object { Write-Host $_ }
    return ($report -contains 'PRESERVE_LEGACY_BIND')
}
function Rotate-PendingPassword {
    if (!(Test-Path -LiteralPath 'data\.secrets\rotate-postgres')) { return }
    Invoke-Docker @compose stop --timeout 120 academy media-worker notification-worker backup-export
    Invoke-Docker @compose up -d --no-build --pull never --wait postgres
    $scriptText = [IO.File]::ReadAllText((Join-Path $root 'rotate.sh')).Replace("`r",'')
    $encoded = [Convert]::ToBase64String($utf8.GetBytes($scriptText))
    Invoke-Docker @compose exec -T postgres sh -ec "echo $encoded | base64 -d | sh -eu"
    Remove-Item -LiteralPath 'data\.secrets\rotate-postgres'
}
function Start-Site {
    Invoke-Docker @compose up -d --no-build --pull never --wait --wait-timeout 180
    Invoke-Docker @compose ps
    Invoke-Docker @compose images
    Write-Host '实际发布地址'
    Invoke-Docker @compose port academy 8765
    Invoke-Docker @compose exec -T academy python -c "import json,urllib.request;assert json.load(urllib.request.urlopen('http://127.0.0.1:8765/healthz',timeout=5))['ready'];print('Health check passed')"
    if (Test-Path -LiteralPath 'data\.install-pending') {
        Remove-Item -LiteralPath 'data\.install-pending'
    }
}
function New-Site {
    if (Test-Path -LiteralPath 'data') { throw '发现已有 data。请使用启动或原地升级。' }
    if (@(Get-ProjectContainers).Count) { throw '同名容器已存在，禁止覆盖。' }
    $null = Read-Config
    if ((Read-Host '创建全新站点？输入 Y 确认') -ne 'Y') { return }
    Import-Images
    if (@(Get-ProjectContainers).Count) { throw '同名容器已存在。' }
    $stage = Join-Path $root ('data.install-' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $stage | Out-Null
    foreach ($dir in @('postgres','media','rendered','.secrets')) {
        New-Item -ItemType Directory -Path (Join-Path $stage $dir) | Out-Null
    }
    New-Item -ItemType File -Path (Join-Path $stage '.academy-volume') | Out-Null
    New-Item -ItemType File -Path (Join-Path $stage '.install-pending') | Out-Null
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $pwdPath = Join-Path $stage '.secrets\postgres'
    [IO.File]::WriteAllText($pwdPath, [BitConverter]::ToString($bytes).Replace('-','').ToLowerInvariant(), [Text.Encoding]::ASCII)
    [IO.Directory]::Move($stage, (Join-Path $root 'data'))
    if (!(Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath 'env.example' -Destination '.env' -ErrorAction Stop }
    Start-Site
    Write-Host '管理员临时密码保存在 data\initial-passwords\admin.txt。'
}
function Invoke-Checkpoint($operation, $token) {
    Invoke-Docker run --rm --network none --pull never --user 0:0 --mount $siteMount --mount $releaseMount $app python /release/upgrade.py $operation $token
}
function Update-Site {
    # docker load can replace an existing tag, including postgres:16-alpine.
    # Use stable references so repeated checks do not accumulate extra tags.
    Assert-ProjectPath $root
    $images = @{}
    foreach ($item in @(Get-ProjectContainers)) {
        if ($item.Image -notmatch '^sha256:[0-9a-f]{64}$') { throw '原镜像 ID 无效。' }
        $pin = 'zhixu-rollback-image:' + $item.Image.Substring(7)
        if ($images.ContainsKey($item.Tag) -and $images[$item.Tag] -ne $pin) {
            throw "同一标签对应多个运行镜像，无法安全回退 $($item.Tag)"
        }
        Invoke-Docker image tag $item.Image $pin
        $images[$item.Tag] = $pin
    }
    Import-Images
    $legacy = Test-Upgrade
    $token = [Guid]::NewGuid().ToString('N')
    Invoke-Docker run --rm --network none --pull never --user 0:0 --mount "$siteMount,readonly" --mount $releaseMount $app python /release/upgrade.py space $token
    if ($Action -eq 'check') { Write-Host '预检通过。未停止服务，未修改站点文件。'; return }
    $previous = Read-Version $root
    Write-Host "升级 $previous → $version。请暂停使用站点，预留两份 data 的空间，保留独立备份。"
    if ((Read-Host '允许停机、校验自动备份、升级及失败时还原快照？输入 Y 确认') -ne 'Y') { return }
    $lock = Join-Path $root 'data.launch-lock'
    New-Item -ItemType Directory -Path $lock | Out-Null
    try {
        Assert-ProjectPath $root
        if ((Test-Upgrade) -ne $legacy -or (Read-Version $root) -ne $previous) { throw '预检后配置变化，已取消。' }
        $old = @(Get-ProjectContainers)
        $running = @($old | Where-Object { $_.Running } | ForEach-Object { $_.Id })
        foreach ($item in $old) {
            $pin = $images[$item.Tag]
            if (!$pin -or (Invoke-Docker image inspect --format '{{.Id}}' $pin) -ne $item.Image) {
                throw "原镜像已变化，取消升级 $($item.Tag)"
            }
        }
        $verified = $false
        try {
            Invoke-Docker @compose stop --timeout 120 academy media-worker notification-worker backup-export
            Invoke-Docker @compose stop --timeout 120 postgres
            Invoke-Checkpoint backup $token
            $verified = $true
            $env:UPGRADE_BIND = if ($legacy) { 'legacy' } else { 'keep' }
            Invoke-Docker run --rm --network none --pull never --env UPGRADE_BIND --mount $siteMount --mount $releaseMount $app python /release/upgrade.py activate
            $compose = @('compose','--project-directory',$root,'-f',(Join-Path $root 'compose.yaml'))
            $null = Read-Config
            Assert-ImageRevision $root
            Rotate-PendingPassword
            Start-Site
        } catch {
            $reason = $_.Exception.Message
            if (!$verified) {
                if ($running.Count) { Invoke-Docker start @running }
                throw "未切换版本，已请求重启原容器。$reason"
            }
            Write-Host "升级未通过，正在还原。备份目录 $root\upgrade-history\$token"
            try {
                # Use the verified release descriptor even if activation was interrupted.
                $compose = @('compose','--project-directory',$root,'-f',(Join-Path $release 'compose.yaml'))
                Invoke-Docker @compose stop --timeout 120 academy media-worker notification-worker backup-export
                Invoke-Docker @compose stop --timeout 120 postgres
                if (@($old | Where-Object { $_.Config.Labels.'com.docker.compose.service' -eq 'backup-export' }).Count -eq 0) {
                    Invoke-Docker @compose rm -f backup-export
                }
                Invoke-Checkpoint rollback $token
                foreach ($tag in $images.Keys) { Invoke-Docker image tag $images[$tag] $tag }
                $env:ACADEMY_VERSION = $previous
                $compose = @('compose','--project-directory',$root,'-f',(Join-Path $root 'compose.yaml'))
                Invoke-Docker @compose up -d --no-build --pull never --wait --wait-timeout 180 --force-recreate
            } catch {
                throw "升级失败 $reason。自动回退未完成，请停止操作，保留 $root\upgrade-history\$token 并检查日志。$($_.Exception.Message)"
            }
            throw "升级失败，已回退至 $previous。$reason"
        }
        Write-Host "升级完成。备份编号 $token。后续请在 $root 运行 04-start.bat。"
    } finally { Remove-Item -LiteralPath $lock }
}

try {
    foreach ($key in @('COMPOSE_FILE','COMPOSE_PROJECT_NAME','COMPOSE_ENV_FILES','COMPOSE_DISABLE_ENV_FILE','COMPOSE_PROFILES',
        'ACADEMY_HOST','ACADEMY_PORT','ACADEMY_WECHAT_NOTICES','ACADEMY_PUBLIC_ORIGIN','ACADEMY_COURSE_UPLOAD_MAX_GIB',
        'DINGTALK_APP_KEY','DINGTALK_APP_SECRET','DINGTALK_CORP_ID','DINGTALK_AGENT_ID','DINGTALK_REDIRECT_URI')) {
        [Environment]::SetEnvironmentVariable($key,$null,'Process')
    }
    $env:ACADEMY_UID='1000'
    $env:ACADEMY_GID='1000'
    $env:ACADEMY_DEMO='0'
    $env:ACADEMY_SSO_MOCK='0'
    $version = Read-Version $release
    $env:ACADEMY_VERSION = $version
    $app = "zhixu-academy-academy:$version"
    $worker = "zhixu-academy-media-worker:$version"
    $root = $release
    if ($Action -in @('check','upgrade')) {
        $path = $SiteRoot
        if (!$path) { $path = (Read-Host '拖入原运行目录（包含 compose.yaml 和 data），然后按回车').Trim().Trim('"') }
        if (!$path) { exit 0 }
        $root = (Get-Item -LiteralPath $path).FullName
        if (Test-Path -LiteralPath (Join-Path $root 'runtime\compose.yaml')) { $root = Join-Path $root 'runtime' }
        if ($root -eq $release -or $root.Contains(',') -or $release.Contains(',')) { throw '请选择不同的原站点，目录名不能含逗号。' }
    }
    Set-Location -LiteralPath $root
    [Environment]::CurrentDirectory = $root
    if (Test-Path -LiteralPath '.env.txt') { throw '检测到 .env.txt，请确认配置文件名为 .env。' }
    $compose = @('compose','--project-directory',$root,'-f',(Join-Path $release 'compose.yaml'))
    if (Test-Path -LiteralPath '.env') { $compose += @('--env-file',(Join-Path $root '.env')) }
    $siteMount = "type=bind,source=$root,target=/site"
    $releaseMount = "type=bind,source=$release,target=/release,readonly"
    if ((Invoke-Docker info --format '{{.OSType}}') -ne 'linux') { throw '请切换到 Docker Desktop Linux 容器。' }
    Assert-ProjectPath $root
    if ($Action -eq 'backup') {
        $null = Read-Config
        Assert-ImageRevision $root
        Invoke-Docker @compose exec -T notification-worker python -B service/backup_jobs.py
        exit 0
    }
    if ($Action -eq 'resume') {
        $null = Read-Config
        Assert-ImageRevision $root
        if (!(Test-Path -LiteralPath 'data\.recovery-hold' -PathType Leaf)) { throw '当前未处于恢复验收状态。' }
        if ((Read-Host '确认原站已隔离且已核对配置，输入 RESUME 恢复外部服务') -ceq 'RESUME') {
            Start-Site
            Remove-Item -LiteralPath 'data\.recovery-hold'
        }
        exit 0
    }
    if ($Action -in @('verify','restore')) {
        $lock = Join-Path $root 'data.launch-lock'
        New-Item -ItemType Directory -Path $lock | Out-Null
        try {
            . (Join-Path $root 'recovery.ps1')
            Test-RecoverySource
        } finally { Remove-Item -LiteralPath $lock }
        exit 0
    }
    if ($Action -eq 'install') {
        $lock = Join-Path $root 'data.launch-lock'
        New-Item -ItemType Directory -Path $lock | Out-Null
        try { New-Site } finally { Remove-Item -LiteralPath $lock }
        exit 0
    }
    $pendingInstall = $Action -eq 'start' -and (Test-Path -LiteralPath 'data\.install-pending')
    $required = @('compose.yaml','VERSION')
    if (!$pendingInstall) { $required += @('data\postgres\PG_VERSION','data\postgres\global\pg_control') }
    foreach ($name in $required) {
        if (!(Test-Path -LiteralPath $name -PathType Leaf)) { throw "旧站点缺少 $name，请核对目录。" }
    }
    if ($Action -eq 'start') {
        $pgVersion = 'data\postgres\PG_VERSION'
        if (Test-Path -LiteralPath $pgVersion) {
            if ((Get-Content -LiteralPath $pgVersion -Raw).Trim() -ne '16' -or
                !(Test-Path -LiteralPath 'data\postgres\global\pg_control' -PathType Leaf)) {
                throw 'PostgreSQL 数据目录不完整，请检查原数据。'
            }
        } elseif (!$pendingInstall -or @(Get-ChildItem -LiteralPath 'data\postgres' -Force).Count) {
            throw '数据库未就绪或初始化中断，请检查日志。'
        }
        $secret = 'data\.secrets\postgres'
        if (!(Test-Path -LiteralPath $secret -PathType Leaf) -or
            (Get-Content -LiteralPath $secret -Raw).Trim() -notmatch '^[a-fA-F0-9]{64}$') {
            throw '数据库密钥缺失或不完整。'
        }
        $lock = Join-Path $root 'data.launch-lock'
        New-Item -ItemType Directory -Path $lock | Out-Null
        try {
            $null = Read-Config
            Assert-ProjectPath $root
            Assert-ImageRevision $root
            Rotate-PendingPassword
            Start-Site
        } finally { Remove-Item -LiteralPath $lock }
    } else { Update-Site }
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
