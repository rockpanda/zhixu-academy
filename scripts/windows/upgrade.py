"""Small helper run inside the verified release image, without Docker socket access."""
import hashlib
import json
import shutil
import ntpath
import os
from pathlib import Path
import re
import secrets
import sys
import tempfile
from datetime import datetime, timezone


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(path):
    # Compose and Docker Desktop may show the same NTFS bind in different forms.
    path = str(path).replace('\\', '/')
    m = re.match(r'^/(?:run/desktop/mnt/host/|host_mnt/|mnt/)?([A-Za-z])/(.*)$', path, re.I)
    if m:
        path = m[1] + ':/' + m[2]
    return ntpath.normcase(ntpath.normpath(path))


def same_mount(mounts, target, source):
    matches = [m for m in mounts if m.get('target', m.get('Destination')) == target]
    require(len(matches) == 1, '无法确定挂载目录 ' + target)
    mount = matches[0]
    actual = mount.get('source', mount.get('Source'))
    require(mount.get('type', mount.get('Type')) == 'bind' and
            canonical(actual) == canonical(source),
            f'挂载不符，已中止。实际 {actual}，预期 {source}')


def check_database(site):
    data = site / 'data'
    pg = data / 'postgres'
    require((site / 'compose.yaml').is_file() and (site / 'VERSION').is_file(),
            '请选择旧版安装目录，不要选择 data 子目录。')
    require((pg / 'PG_VERSION').is_file() and (pg / 'PG_VERSION').read_text().strip() == '16'
            and (pg / 'global/pg_control').is_file() and (pg / 'global/pg_control').stat().st_size
            and (pg / 'base').is_dir(), '未找到完整的 PostgreSQL 16 数据库，升级不会新建空库。')
    require((data / 'media').is_dir() and (data / 'rendered').is_dir(),
            '原课件或预览目录缺失，请核对数据路径。')
    secret = data / '.secrets/postgres'
    if secret.exists():
        require(re.fullmatch('[a-fA-F0-9]{64}', secret.read_text().strip()),
                '数据库密钥不完整，请先检查原备份。')
    else:
        old = (site / 'VERSION').read_text(encoding='utf-8-sig').strip()
        require(re.fullmatch(r'v?0\.4\.(?:[0-9]|1[0-4])(?:-.*)?', old),
                '当前版本应已有数据库密钥，请从备份恢复，不自动重置。')


def preflight(site, root, version, config, containers):
    check_database(site)
    require(canonical(ntpath.dirname(root)) != canonical(root), '请不要使用磁盘根目录。')
    require(config['name'] == 'zhixu-academy', '仅支持默认 Compose 项目。')
    data = ntpath.join(root, 'data')
    pg = ntpath.join(data, 'postgres')
    services = config['services']
    for name in ('academy', 'media-worker', 'notification-worker'):
        svc = services[name]
        same_mount(svc['volumes'], '/data', data)
        require(not svc.get('environment', {}).get('DATABASE_URL'), '发现外置或手填的数据库连接，请核对配置。')
        require(svc['image'].endswith(':' + version), '镜像版本不匹配。')
    same_mount(services['postgres']['volumes'], '/var/lib/postgresql/data', pg)
    same_mount(services['postgres']['volumes'], '/run/secrets/postgres', ntpath.join(data, '.secrets', 'postgres'))
    port = next(p for p in services['academy']['ports'] if int(p['target']) == 8765)
    host, number = port.get('host_ip') or '0.0.0.0', str(port['published'])
    source_version = (site / 'VERSION').read_text(encoding='utf-8-sig').strip().lstrip('v')
    target = version.lstrip('v')
    supported = {'0.4.14', *(f'0.4.20-rc.{i}' for i in range(3, 7))}
    def stable_patch(value):
        match = re.fullmatch(r'0\.5\.(0|[1-9][0-9]*)', value)
        return int(match[1]) if match else None

    old, new = stable_patch(source_version), stable_patch(target)
    require(source_version == target or
            (source_version in supported and (new is not None or target == '0.4.20-rc.6')) or
            (old is not None and new is not None and old < new),
            f'不支持从 {source_version} 升级至 {target}，请检查版本，禁止降级。')
    actual = [c['Config']['Labels'].get('com.docker.compose.service') for c in containers]
    require(actual.count('academy') == actual.count('postgres') == 1 and len(actual) == len(set(actual)),
            '无法唯一识别原应用和数据库容器。请保留容器，勿先执行 down。')
    recovered = None
    for c in containers:
        labels = c['Config']['Labels']
        svc = labels.get('com.docker.compose.service')
        require(labels.get('com.docker.compose.project') == config['name'], '容器所属项目异常。')
        require(svc in services, '同项目存在未知容器，请先核对。')
        require(not c['Config'].get('ExternalDb'), '原容器连接非默认数据库，请单独迁移。')
        if c['Config'].get('LegacyDb'):
            require(source_version == '0.4.14' or (site / 'data/.secrets/rotate-postgres').exists()
                    or (site / 'upgrade-history').is_dir(), '无法确认旧版数据库配置。')
        if svc == 'backup-export':
            same_mount(c['Mounts'], '/spool', ntpath.join(root, '.backup-work'))
            same_mount(c['Mounts'], '/run/secrets/postgres', ntpath.join(data, '.secrets/postgres'))
        elif svc == 'postgres':
            same_mount(c['Mounts'], '/var/lib/postgresql/data', pg)
        else:
            same_mount(c['Mounts'], '/data', data)
        if svc == 'academy':
            bindings = c['HostConfig'].get('PortBindings') or {}
            published = bindings.get('8765/tcp') or []
            require(len(published) == 1, '未能识别唯一的原服务端口，请检查容器端口设置。')
            for binding in published:
                old = (binding['HostIp'] or '0.0.0.0', binding['HostPort'])
                # v0.4.14 exposed port 8765 in its batch file when no .env existed.
                if not (site / '.env').exists() and old == ('0.0.0.0', '8765') and (host, number) == ('127.0.0.1', '8765'):
                    recovered = old
                    host, number = old
                require(old == (host, number),
                        f'原端口为 {old[0]}:{old[1]}，请在旧目录 .env 中设 ACADEMY_HOST={old[0]} 和 ACADEMY_PORT={old[1]} 后重试。')
    print(f'使用原数据 {data}，监听 {host}:{number}，目标版本 {version}。')
    if recovered:
        print('发现旧安装脚本的局域网绑定。确认后会在原目录新建 .env 保留 0.0.0.0:8765。')
        print('PRESERVE_LEGACY_BIND')


def replace_small(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(content)
    os.replace(out.name, path)


DESCRIPTORS = ('compose.yaml', 'COMMIT', 'deploy.ps1', '04-start.bat','05-online-update.bat','online.ps1','online_update.py','06-backup.bat','07-verify-backup.bat','08-restore.bat','09-resume.bat','recovery.ps1', 'env.example', 'rotate.sh', 'VERSION')


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def inventory(root):
    """Only regular files and directories. Never follow links outside the site."""
    for name in (*DESCRIPTORS, '.env', 'data'):
        path = root / name
        if path.is_symlink():
            raise ValueError('不支持符号链接 ' + name)
        if name != 'data':
            if path.exists():
                require(path.is_file(), '部署文件异常 ' + name)
                yield path
            continue
        require(path.is_dir(), '缺少 data')
        def fail(error):
            raise error
        for parent, dirs, files in os.walk(path, onerror=fail):
            yield Path(parent)
            for child in dirs + files:
                item = Path(parent) / child
                require(not item.is_symlink(), '不支持符号链接 ' + str(item))
            for child in files:
                item = Path(parent) / child
                require(item.is_file(), '不支持特殊文件 ' + str(item))
                yield item


def manifest(root):
    return {str(p.relative_to(root)): None if p.is_dir() else fingerprint(p)
            for p in inventory(root)}


def cold_copy(src, dest):
    dest.mkdir(mode=0o700)
    for item in inventory(src):
        target = dest / item.relative_to(src)
        if item.is_dir():
            target.mkdir(mode=0o700)
        else:
            shutil.copyfile(item, target)
        # The Linux helper runs as root. Preserve PostgreSQL ownership on native mounts.
        stat = item.stat()
        if hasattr(os, 'chown') and os.geteuid() == 0:
            os.chown(target, stat.st_uid, stat.st_gid)
        shutil.copymode(item, target)


def checkpoint(site, token, action, windows=True):
    require(re.fullmatch('[0-9a-f]{32}', token), '无效备份编号')
    history = site / 'upgrade-history'
    require(not history.is_symlink(), '备份目录不能为链接')
    backup = history / token
    data = site / 'data'
    if action != 'space':
        require(not (data / 'postgres/postmaster.pid').exists(), '数据库未完全停止')
    if action in ('space', 'backup'):
        check_database(site)
        require(not (data / '.install-pending').exists(), '请先完成站点初始化')
        size = sum(p.stat().st_size for p in inventory(site))
        require(shutil.disk_usage(site).free > 2 * size + 64 * 1024**2,
                '备份与回退空间不足，需预留两份数据及 64 MiB 余量')
        if action == 'space':
            print(f'预计需预留 {(2 * size + 64 * 1024**2) / 1024**3:.2f} GiB，磁盘空间检查通过。')
            return
        history.mkdir(mode=0o700, exist_ok=True)
        cold_copy(site, backup)
        files = manifest(backup)
        require(files == manifest(site), '备份校验失败，未切换版本')
        check_database(backup)
        replace_small(backup / 'verified.json', json.dumps(files, sort_keys=True).encode())
        print('备份校验通过 upgrade-history/' + token)
        return
    require(action == 'rollback' and not backup.is_symlink(), '无效回退请求')
    expected = json.loads((backup / 'verified.json').read_text())
    require(manifest(backup) == expected, '备份已变化，禁止自动恢复')
    check_database(backup)
    stage = history / (token + '-restore')
    cold_copy(backup, stage)
    require(manifest(stage) == expected, '恢复副本校验失败')
    failed = history / (token + '-failed')
    failed.mkdir(mode=0o700)
    data.rename(failed / 'data')
    try:
        (stage / 'data').rename(data)
    except OSError:
        (failed / 'data').rename(data)
        raise
    if windows:
        for name in (*DESCRIPTORS, '.env'):
            if (site / name).exists():
                (site / name).rename(failed / name)
            if (stage / name).exists():
                (stage / name).rename(site / name)
    print('已还原升级前数据，失败现场保留于 ' + failed.name)


def activate(site, release, recover_bind=False):
    check_database(site)
    data = site / 'data'
    require(not (data / 'postgres/postmaster.pid').exists(), '数据库尚未完全停止，请检查。')
    files = DESCRIPTORS
    for name in files:
        require((release / name).is_file(), '升级包缺少 ' + name)
    backup = site / 'upgrade-history' / (datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S') + '-' + secrets.token_hex(3))
    backup.mkdir(parents=True)
    # Save only deployment descriptors. The media tree stays in place.
    for name in files:
        if (site / name).is_file():
            (backup / name).write_bytes((site / name).read_bytes())
    if recover_bind:
        with (site / '.env').open('x', encoding='ascii') as f:
            f.write('ACADEMY_HOST=0.0.0.0\nACADEMY_PORT=8765\n')
    keys = data / '.secrets'
    keys.mkdir(mode=0o700, exist_ok=True)
    password = keys / 'postgres'
    if not password.exists():
        (keys / 'rotate-postgres').touch()
        replace_small(password, secrets.token_hex(32).encode('ascii'))
    for name in files:
        replace_small(site / name, (release / name).read_bytes())
    print('已保存旧版部署文件到 upgrade-history/' + backup.name)


if __name__ == '__main__':
    try:
        site, release = Path('/site'), Path('/release')
        if sys.argv[1] == 'check':
            payload = json.load(sys.stdin)
            config, containers = payload['config'], payload['containers']
            preflight(site, os.environ['UPGRADE_ROOT'], (release / 'VERSION').read_text().strip(), config, containers)
        elif sys.argv[1] in ('space', 'backup', 'rollback'):
            checkpoint(site, sys.argv[2], sys.argv[1], windows='--git' not in sys.argv)
        elif sys.argv[1] == 'activate':
            activate(site, release, os.environ.get('UPGRADE_BIND') == 'legacy')
        else:
            raise ValueError('未知操作')
    except (KeyError, TypeError, StopIteration, json.JSONDecodeError):
        sys.exit('无法核对 Compose 配置或容器信息，已停止升级。')
    except (OSError, ValueError) as exc:
        sys.exit('升级中止。' + str(exc))
