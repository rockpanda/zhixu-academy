# Called from deploy.ps1 with the verified runtime directory selected.
function Test-RecoverySource {
    $inputPath = (Read-Host '拖入从备份软件还原的文件夹（含 backup 和 data）').Trim().Trim('"')
    $point = (Read-Host '输入恢复点编号（manifest 下 JSON 文件名，不含扩展名）').Trim()
    if (!$inputPath -or $point -cnotmatch '^[0-9]{10}-[0-9a-f]{12}$') { throw '恢复点编号或路径无效。' }
    $source = (Get-Item -LiteralPath $inputPath).FullName
    if (($source + $root).Contains(',')) { throw '目录路径不能包含逗号。' }
    if (!(Test-Path -LiteralPath (Join-Path $source "backup\manifest\$point.json") -PathType Leaf)) { throw '没有找到指定清单。' }
    $mounts = @('--mount',"type=bind,source=$source,target=/source,readonly")
    if (Test-Path -LiteralPath (Join-Path $source "backup\database\$point.dump.enc") -PathType Leaf) {
        if ($Action -eq 'restore') { throw '旧版加密备份请用 v0.5.22 完整包及原 recovery.key 恢复。' }
        $filePath = (Read-Host '这是旧版加密备份。请拖入原 recovery.key 文件').Trim().Trim('"')
        if (!$filePath -or !(Test-Path -LiteralPath $filePath -PathType Leaf)) { throw '未找到旧版恢复密钥。' }
        $key = (Get-Item -LiteralPath $filePath).FullName
        if ($key.Contains(',')) { throw '密钥路径不能包含逗号。' }
        $mounts += @('--mount',"type=bind,source=$key,target=/key,readonly")
    }
    if ($Action -eq 'restore' -and !(Test-Path -LiteralPath (Join-Path $source "backup\database\$point.dump") -PathType Leaf)) {
        throw '缺少指定恢复点的数据库文件。'
    }
    $run = @('run','--rm','--network','none','--read-only','--user','0:0','--cap-drop','ALL','--pull','never')
    if ($Action -eq 'verify') {
        Assert-ImageRevision $root
        Invoke-Docker @run @mounts $app python -B service/recovery.py verify $point
        return
    }
    if ((Test-Path -LiteralPath 'data') -or (Test-Path -LiteralPath '.env') -or @(Get-ProjectContainers).Count) {
        throw '仅支持在新主机的全新解压目录恢复。禁止覆盖原站、已有数据或 .env。'
    }
    $null = Read-Config
    Write-Host "将恢复 $point 至 $root。请确认备份来源可信，已限制目录访问。启动后仅本机访问，通知和 Windows 同步暂时冻结。"
    if ((Read-Host '确认旧站已隔离，输入 RESTORE 继续') -cne 'RESTORE') { return }
    Import-Images
    $name = 'academy-restore-' + [guid]::NewGuid().ToString('N')
    $stage = Join-Path $root $name
    New-Item -ItemType Directory -Path $stage | Out-Null
    try {
        Invoke-Docker @run @mounts --mount "type=bind,source=$stage,target=/stage" $app python -B service/recovery.py prepare $point $version
        $folder = Join-Path $stage 'data'
        $pg = Join-Path $folder 'postgres'
        New-Item -ItemType Directory -Path $pg | Out-Null
        $password = Join-Path $folder '.secrets\postgres'
        $dump = Join-Path $stage 'database.dump'
        Invoke-Docker run -d --name $name --network none --pull never -e POSTGRES_USER=zhixu -e POSTGRES_DB=zhixu -e POSTGRES_PASSWORD_FILE=/run/secrets/postgres --mount "type=bind,source=$pg,target=/var/lib/postgresql/data" --mount "type=bind,source=$password,target=/run/secrets/postgres,readonly" --mount "type=bind,source=$dump,target=/database.dump,readonly" postgres:16-alpine
        try {
            for ($n=0; $n -lt 90; $n++) {
                docker.exe exec $name pg_isready -q -h 127.0.0.1 -U zhixu -d zhixu
                if ($LASTEXITCODE -eq 0) { break }
                Start-Sleep -Seconds 1
            }
            if ($n -eq 90) { throw '临时数据库启动超时。' }
            Invoke-Docker exec $name pg_restore --exit-on-error --single-transaction --no-owner --no-privileges -U zhixu -d zhixu /database.dump
            $sql = "UPDATE wechat_outbox SET state=CASE WHEN state='sending' THEN 'unknown' ELSE 'cancelled' END WHERE state IN ('sending','pending'); UPDATE ding_outbox SET state=CASE WHEN state='sending' THEN 'unknown' ELSE 'cancelled' END WHERE state IN ('sending','pending'); SELECT count(*) FROM users;"
            $count = Invoke-Docker exec $name psql -X -qAt -v ON_ERROR_STOP=1 -U zhixu -d zhixu -c $sql
            if ([int]$count -lt 1) { throw '未恢复到有效账号。' }
            Invoke-Docker stop --time 60 $name
            if ((Invoke-Docker inspect --format '{{.State.ExitCode}}' $name) -ne '0') { throw '数据库未正常停止。' }
        } finally { Invoke-Docker rm -f $name }
        if (@(Get-ProjectContainers).Count -or (Test-Path -LiteralPath 'data')) { throw '检测到并发启动，取消发布。' }
        [IO.File]::Move((Join-Path $stage 'environment.json'), (Join-Path $folder '.secrets\recovered-environment.json'))
        [IO.File]::Copy((Join-Path $root 'env.example'), (Join-Path $root '.env'))
        [IO.Directory]::Move($folder, (Join-Path $root 'data'))
        Write-Host '数据已恢复。请限制 data\.secrets\recovered-environment.json 访问权限，核对原配置后再切换生产。'
        Start-Site
        Write-Host '请本机登录验收。确认旧机已下线、回调及 .env 已配好后，再运行 09-resume.bat。'
    } finally {
        if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
    }
}
