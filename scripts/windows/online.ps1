# Windows PowerShell 5.1. Use the installed image for Python, never mount the Docker socket.
$ErrorActionPreference = 'Stop'
$work = $null
try {
    $projects = docker.exe compose ls --all --format json
    if ($LASTEXITCODE -ne 0) { throw 'Docker 不可用。' }
    $sites = @((($projects -join "`n") | ConvertFrom-Json) | Where-Object { $_.Name -eq 'zhixu-academy' })
    if ($sites.Count -ne 1 -or !$sites[0].ConfigFiles) { throw '未找到唯一的知序学堂站点。' }
    $root = Split-Path -Parent $sites[0].ConfigFiles
    if (!(Test-Path -LiteralPath (Join-Path $root 'deploy.ps1') -PathType Leaf)) {
        throw '此工具仅用于 Windows 离线包部署。Git 版请运行升级容器脚本。'
    }
    $version = [IO.File]::ReadAllText((Join-Path $root 'VERSION')).Trim()
    if ($version -notmatch '^v0\.5\.\d+$') { throw '仅支持 v0.5.x 正式版。' }
    $ids = @(docker.exe ps -q --filter 'label=com.docker.compose.project=zhixu-academy' --filter 'label=com.docker.compose.service=academy')
    if ($LASTEXITCODE -ne 0 -or $ids.Count -ne 1) { throw '请确认原站点正在运行。' }
    $image = docker.exe inspect --format '{{.Image}}' $ids[0]
    if ($LASTEXITCODE -ne 0 -or $image -notmatch '^sha256:[0-9a-f]{64}$') { throw '无法确认当前镜像。' }
    $tool = Join-Path $PSScriptRoot 'online_update.py'
    $work = Join-Path ([IO.Path]::GetTempPath()) ('zhixu-update-' + [Guid]::NewGuid().ToString('N'))
    if (($work + $root + $tool).Contains(',')) { throw '路径不能含逗号。' }
    New-Item -ItemType Directory -Path $work | Out-Null
    Write-Host "站点 $root，正在检查 GitHub 正式版…"
    docker.exe run --rm -it --pull never --read-only --user 0:0 --cap-drop ALL --security-opt no-new-privileges:true --mount "type=bind,source=$tool,target=/online_update.py,readonly" --mount "type=bind,source=$work,target=/updates" --entrypoint python $image -I -B /online_update.py $version
    if ($LASTEXITCODE -ne 0) { throw '更新包未就绪，原站点未停止。' }
    if (Test-Path -LiteralPath (Join-Path $work 'incremental')) {
        $installer = Join-Path $work 'incremental\incremental.ps1'
    } elseif (Test-Path -LiteralPath (Join-Path $work 'offline')) {
        $installer = Join-Path $work 'offline\deploy.ps1'
    } else { exit 0 }
    if ([IO.File]::ReadAllText((Join-Path $root 'VERSION')).Trim() -ne $version) { throw '下载期间站点版本已变化，请重新检查。' }
    $target = [IO.File]::ReadAllText((Join-Path (Split-Path -Parent $installer) 'VERSION')).Trim()
    if ([version]($target.Substring(1)) -lt [version]'0.5.21') {
        Write-Host "旧版升级程序会要求再次指定运行目录 $root"
        & powershell.exe -NoProfile -File $installer -Action upgrade
    } else {
        & powershell.exe -NoProfile -File $installer -Action upgrade -SiteRoot $root
    }
    if ($LASTEXITCODE -ne 0) { throw '升级未完成，请检查上方提示。增量不兼容时可重新运行并选择完整包。' }
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
} finally {
    if ($work -and (Test-Path -LiteralPath $work)) { Remove-Item -LiteralPath $work -Recurse -Force }
}
