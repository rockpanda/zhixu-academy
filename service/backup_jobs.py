"""Single-site job queue. Only notification-worker can write the backup repository."""
from contextlib import closing, contextmanager
import fcntl
import json
import logging
import os
from pathlib import Path
import re
import secrets
import shutil
from threading import Event, Thread
import time

from model import audit, database, is_super, require
from recovery import (FORMAT, POINT, LegacyKeyError, RecoveryError, archive_files, capture_config,
                      check, encode, inventory, manifest, publish, verify, write)

LOG = logging.getLogger(__name__)
DEFAULT = dict(enabled=True, interval=15, retention='count', keep=96, alert=False)
WEEK_SECONDS = 7 * 24 * 60 * 60
INTERVALS = (15, 30, 60, 1440)


def read(path, default):
    return json.loads(path.read_bytes()) if path.exists() else default


@contextmanager
def control(root):
    home = root/'.recovery'
    home.mkdir(mode=0o700, exist_ok=True)
    with (home/'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = read(home/'state.json', dict(settings=DEFAULT.copy(), history=[]))
        # Existing sites keep their custom count until an administrator opts in.
        state['settings'].setdefault('retention', 'count')
        original = encode(state)
        yield state
        if original != encode(state):
            write(home/'state.json', encode(state))


def status(root):
    with control(root) as state:
        result = dict(state)
    now = time.time()
    period = result['settings']['interval'] * 60
    last = result.get('lastBackup') or result.get('enabledAt', now)
    return dict(result, workerOnline=now-result.get('heartbeat', 0) < 90,
                overdue=result['settings']['enabled'] and now-last > period*2,
                hold=(root/'.recovery-hold').exists())


def command(root, db, user, data):
    require(is_super(user), '仅超级管理员可管理备份。', 403)
    action = data.get('action')
    require(action in ('settings', 'backup', 'verify', 'confirm'), '备份操作无效。')
    now = int(time.time())
    with control(root) as state:
        point = data.get('point')
        if action == 'settings':
            settings = {k: data.get(k) for k in DEFAULT}
            settings['retention'] = data.get('retention', state['settings']['retention'])
            if settings['retention'] == 'week':
                settings['keep'] = state['settings']['keep']
            require(type(settings['enabled']) is bool and type(settings['alert']) is bool
                    and type(settings['interval']) is int and settings['interval'] in INTERVALS
                    and settings['retention'] in ('count', 'week')
                    and type(settings['keep']) is int and 2 <= settings['keep'] <= 365, '备份参数无效。')
            if settings['alert']:
                import ding_notices
                cfg = ding_notices.settings()
                require(cfg and user['id'] in cfg['recipients'] and ding_notices.status(db)['ready'],
                        '请先启用钉钉工作通知并配置当前管理员的收件人映射。')
            state['recipient'] = user['id'] if settings['alert'] else ''
            if settings['enabled'] and not state['settings']['enabled']:
                state.pop('attempt', None)
                state['enabledAt'] = now
            state['settings'] = settings
            retention = '最近 7 天' if settings['retention'] == 'week' else f"{settings['keep']} 份"
            target = f"间隔 {settings['interval']} 分钟，保留 {retention}"
        else:
            if action != 'backup':
                record = next((h for h in state['history'] if h['id'] == point), None)
                require(record, '恢复点不存在。', 404)
                if action == 'confirm':
                    require(not record.get('invalid'), '恢复点异常，不能确认。')
            target = point if action != 'backup' else '手动'
            if action == 'confirm':
                state['offsite'] = dict(point=point, at=now, by=user['name'])
            else:
                require(not state.get('job'), '已有任务正在执行。', 409)
                require(now-state.get('heartbeat', 0) < 90, '备份服务未就绪。', 503)
                state['job'] = dict(action=action, point=point if action == 'verify' else None, queued=now)
        audit(db, user, {'settings':'设置自动备份', 'backup':'请求备份', 'verify':'请求校验',
                         'confirm':'人工确认异机副本'}[action], target)
    return {'ok': True}


def wait_dump(spool, snapshot):
    check(re.fullmatch('[0-9A-F]{8}-[0-9A-F]{8}-[0-9]+', snapshot), '快照编号异常。')
    job = spool/snapshot
    job.mkdir(mode=0o700)
    write(spool/'request', snapshot.encode())
    started = time.monotonic()
    while not (job/'ready').is_file():
        check(not (job/'failed').exists(), '数据库导出失败，请检查导出服务及磁盘空间。')
        elapsed = time.monotonic()-started
        check(elapsed < 30 or (job/'started').exists(), '导出服务未响应，请检查 backup-export。')
        check(elapsed < 1840, '导出超时，请检查 backup-export。')
        time.sleep(1)
    return job/'database.dump'


def cleanup(spool):
    (spool/'request').unlink(missing_ok=True)
    for item in spool.iterdir():
        if re.fullmatch('[0-9A-F]{8}-[0-9A-F]{8}-[0-9]+', item.name) and item.is_dir() and not item.is_symlink():
            shutil.rmtree(item)


def create(root, base, spool, version):
    import psycopg
    import db
    from bootstrap import LOCK_KEY
    check(not os.environ.get('DATABASE_URL'), '仅支持内置 PostgreSQL。')
    check(re.fullmatch(r'v\d+\.\d+\.\d+', version), '仅支持正式版本的站点。')
    point = str(int(time.time())) + '-' + secrets.token_hex(6)
    cleanup(spool)
    try:
        with psycopg.connect(db.connection_url(), connect_timeout=10) as conn:
            # A second bootstrap (media worker) may be waiting for exclusive schema locks.
            conn.execute("SET lock_timeout = '30s'")
            conn.execute("SELECT pg_advisory_lock(%s)", (LOCK_KEY,))
            conn.commit()
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            db_size = conn.execute('SELECT pg_database_size(current_database())').fetchone()[0]
            reserve = 256 * 1024**2
            check(shutil.disk_usage(spool).free > db_size + reserve, '数据库导出临时空间不足。')
            snapshot = conn.execute("SELECT pg_export_snapshot()").fetchone()[0]
            check(conn.execute('SELECT 1 FROM users LIMIT 1').fetchone(), '数据库为空。')
            assets = conn.execute("""SELECT a.id,a.size,d.body::json
                FROM assets a LEFT JOIN asset_details d ON a.id=d.asset ORDER BY a.id""").fetchall()
            config = capture_config(root)
            if conn.execute("SELECT 1 FROM sso_config WHERE app_secret LIKE 'fernet:v1:%%'").fetchone():
                check('.secrets/dingtalk.key' in config, '缺少钉钉解密密钥。')
            if conn.execute('SELECT 1 FROM wechat_bindings LIMIT 1').fetchone():
                check('.secrets/wechat.key' in config, '缺少微信解密密钥。')
            dump = wait_dump(spool, snapshot)
        check(shutil.disk_usage(base).free > dump.stat().st_size + reserve, '备份目录空间不足。')
        cache_file = root/'.recovery/hashes.json'
        cache = read(cache_file, {})
        files = inventory(root, assets, cache)
        check(capture_config(root) == config, '备份期间配置发生变化，请重试。')
        write(cache_file, encode({str(root/k):cache[str(root/k)] for k in files}))
        publish(base, point, version, dump, files, config)
    finally:
        cleanup(spool)
    return point


def history(base, *, key_path=None):
    rows = []
    for path in sorted((base/'manifest').glob('*.json'), reverse=True):
        point = path.stem
        if not POINT.fullmatch(point):
            continue
        try:
            meta, _ = manifest(base, point, key_path=key_path)
            legacy = meta['format'] == 1
            parts = archive_files(base, point, legacy=legacy)
            complete = all(parts[k].is_file() and parts[k].stat().st_size == v[0]
                           for k, v in meta['parts'].items())
        except LegacyKeyError:
            rows.append(dict(id=point, encrypted=True, keyRequired=True, invalid=True))
            continue
        except (RecoveryError, OSError):
            rows.append(dict(id=point, invalid=True))
            continue
        rows.append(dict(id=point, version=meta['version'], completed=meta['completed'], encrypted=legacy,
                         size=sum(v[0] for v in meta['parts'].values()), files=len(meta['files']), invalid=not complete))
    return rows


def prune(base, rows, settings, published):
    """Retire only complete new-format points after a successful publication."""
    current = [row for row in rows if not row.get('encrypted')]
    if any(row['invalid'] for row in current):
        return rows
    completed = next((row['completed'] for row in current if row['id'] == published), None)
    if completed is None:
        return rows
    if settings['retention'] == 'week':
        cutoff = completed - WEEK_SECONDS
        retired = {row['id'] for row in current if row['completed'] < cutoff}
    elif settings['retention'] == 'count':
        retired = {row['id'] for row in current[settings['keep']:] if row['id'] != published}
    else:
        raise RecoveryError('本地保留策略无效，已暂停清理。')
    for point in retired:
        paths = archive_files(base, point)
        paths.pop('manifest').unlink()
        for path in paths.values():
            path.unlink()
    return [row for row in rows if row['id'] not in retired]


def alert(recipient, reason):
    import ding_notices
    from model import notify
    with closing(database()) as db, db:
        user = db.execute("SELECT * FROM users WHERE id=? AND status='active'", (recipient,)).fetchone()
        if user and is_super(user):
            token = 'backup-alert-' + str(int(time.time())//3600)
            notify(db, recipient, '备份异常', reason, token)
            ding_notices.enqueue(db, recipient, 'backup', {'id':'backup','due':''}, reason, token)


def tick(root, base, spool, version, startup=False):
    now = int(time.time())
    with control(root) as state:
        state.setdefault('enabledAt', now)
        state['heartbeat'] = now
        settings = state['settings']
        job = state.get('job')
        if startup and state.get('format') != FORMAT:
            state['format'] = FORMAT
            state.pop('attempt', None)
        if not job and settings['enabled'] and now-state.get('attempt', 0) >= settings['interval']*60:
            job = dict(action='backup', queued=now, point=None)
        if not job and not startup:
            return
        if job:
            job['started'] = now
            state['job'] = job
            if job['action'] == 'backup':
                state['attempt'] = now
    action = job['action'] if job else 'scan'
    try:
        legacy_key = root/'.secrets/recovery.key'
        if action == 'backup':
            point = create(root, base, spool, version)
        elif action == 'verify':
            point = job['point']
            verify(base, root, point, key_path=legacy_key)
        rows = history(base, key_path=legacy_key)
        with control(root) as state:
            # The policy can change during a long export. Use the latest saved setting.
            state['history'] = prune(base, rows, state['settings'], point) if action == 'backup' else rows
            if action != 'scan':
                state.pop('job', None)
                if action == 'backup' or state.get('error', {}).get('action') == 'verify':
                    state.pop('error', None)
                if action == 'backup':
                    state['lastBackup'] = int(point.split('-')[0])
                else:
                    state['verified'] = dict(point=point, at=int(time.time()))
            state['heartbeat'] = int(time.time())
    except Exception as exc:
        msg = str(exc) if isinstance(exc, RecoveryError) else '任务失败，请检查备份目录权限、空间和服务日志。'
        LOG.error('备份任务异常 %s', type(exc).__name__)
        with control(root) as state:
            if job:
                state.pop('job', None)
            if action == 'verify' and state.get('verified', {}).get('point') == job['point']:
                state.pop('verified', None)
            state['error'] = dict(message=msg, at=now, action=action)
            recipient = state.get('recipient')
        if recipient:
            alert(recipient, msg)


def heartbeat(root, stopped):
    # Large videos may take several minutes to check. Keep the web status current.
    while not stopped.wait(30):
        with control(root) as state:
            state['heartbeat'] = int(time.time())


def run(root):
    base = Path(os.environ['ACADEMY_BACKUP'])
    spool = Path('/spool')
    startup = True
    while True:
        try:
            with (root/'.backup-worker.lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                stopped = Event()
                Thread(target=heartbeat, args=(root, stopped), daemon=True).start()
                try:
                    while True:
                        tick(root, base, spool, os.environ['ACADEMY_VERSION'], startup)
                        startup = False
                        time.sleep(10)
                finally:
                    stopped.set()
        except Exception as error:
            LOG.error('备份服务异常 %s', type(error).__name__)
        time.sleep(10)


def request_backup(root):
    """Local operator path for the Windows launcher. Use the same queue as the web UI."""
    with control(root) as state:
        now = int(time.time())
        check(now - state.get('heartbeat', 0) < 90, '备份服务离线，请检查 notification-worker。')
        check(not state.get('job'), '已有备份或校验任务正在执行。')
        state['job'] = dict(action='backup', queued=now, point=None)
    for _ in range(3600):
        time.sleep(2)
        result = status(root)
        if not result.get('job'):
            check(not result.get('error'), result.get('error', {}).get('message', '备份失败。'))
            check(result.get('lastBackup', 0) >= now, '请到全站设置核对任务结果。')
            print('本机恢复点已生成：', result['history'][0]['id'])
            print('新备份未加密，包含对接凭据。请限制访问，确认异机已复制 backup、data/media 和 data/rendered。')
            return
    raise RecoveryError('等待超时，请在全站设置核对任务状态。')


if __name__ == '__main__':
    import sys
    try:
        request_backup(Path(os.environ.get('ACADEMY_DATA', '/data')))
    except RecoveryError as error:
        sys.exit(str(error))
