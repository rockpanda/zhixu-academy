"""Portable recovery points. A manifest is the last file published and the first retired."""
import base64
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
import tempfile
import time

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

POINT = re.compile(r'[0-9]{10}-[a-f0-9]{12}')
MEDIA = re.compile(r'media/[a-f0-9-]{36}(?:\.slides\.json)?')
RENDER = re.compile(r'rendered/[a-f0-9-]{36}/[a-zA-Z0-9_.-]+')
KEYS = ('.secrets/dingtalk.key', '.secrets/wechat.key', '.secrets/windows-bridge', '.secrets/windows-sync')
CONFIG = ('windows-login.json', 'dingtalk-notices.json')
ENV = ('ACADEMY_HOST', 'ACADEMY_PORT', 'ACADEMY_PUBLIC_ORIGIN', 'ACADEMY_WECHAT_NOTICES',
       'ACADEMY_COURSE_UPLOAD_MAX_GIB', 'DINGTALK_APP_KEY', 'DINGTALK_APP_SECRET',
       'DINGTALK_CORP_ID', 'DINGTALK_AGENT_ID', 'DINGTALK_REDIRECT_URI')
FORMAT = 2
PARTS = {'database': '.dump', 'config': '.json', 'secrets': '.json', 'manifest': '.json'}
LEGACY_PARTS = {'database': '.dump.enc', 'config': '.enc', 'secrets': '.enc', 'manifest': '.json'}
BLOCK = 1024 * 1024


class RecoveryError(Exception):
    """Safe to display to administrators."""


def check(ok, reason):
    if not ok:
        raise RecoveryError(reason)


def regular(root, name):
    path = root
    for part in Path(name).parts:
        check(part not in ('..', '.', '/') and not Path(name).is_absolute(), '文件路径无效。')
        path = path / part
        check(not path.is_symlink(), '备份目录不支持符号链接。')
    check(not path.exists() or path.is_file(), '备份目录中存在异常文件。')
    return path


@contextmanager
def atomic_output(path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    f = tempfile.NamedTemporaryFile(dir=path.parent, prefix='.pending-', delete=False)
    try:
        with f:
            yield f
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def write(path, content):
    with atomic_output(path) as out:
        out.write(content)


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode()


def archive_files(base, point, *, legacy=False):
    check(isinstance(point, str) and POINT.fullmatch(point), '恢复点编号无效。')
    suffixes = LEGACY_PARTS if legacy else PARTS
    return {kind: regular(base, kind + '/' + point + suffix) for kind, suffix in suffixes.items()}


def fingerprint(path, output=None, cache=None):
    before = path.stat()
    stamp = [before.st_size, before.st_mtime_ns, before.st_ctime_ns, before.st_ino]
    if cache is not None and cache.get(str(path), [None])[0] == stamp:
        return cache[str(path)][1]
    digest = hashlib.sha256()
    with path.open('rb') as src:
        for buf in iter(lambda: src.read(BLOCK), b''):
            if output is not None:
                output.write(buf)
            digest.update(buf)
    after = path.stat()
    check(stamp == [after.st_size, after.st_mtime_ns, after.st_ctime_ns, after.st_ino],
          '校验期间文件变化，请重试。')
    value = [after.st_size, digest.hexdigest()]
    if cache is not None:
        cache[str(path)] = [stamp, value]
    return value


def inventory(root, assets, cache):
    files = {}
    for key, size, detail in assets:
        original = 'media/' + key
        check(MEDIA.fullmatch(original), '资源编号异常。')
        path = regular(root, original)
        check(path.is_file() and path.stat().st_size == size, '课件原件缺失或大小异常。')
        files[original] = fingerprint(path, cache=cache)
        slides = original + '.slides.json'
        if regular(root, slides).is_file():
            files[slides] = fingerprint(root/slides, cache=cache)
        if detail and detail.get('status') == 'ready':
            folder = root/'rendered'/key
            check(not folder.parent.is_symlink() and not folder.is_symlink() and folder.is_dir(),
                  '已转换资源目录缺失。')
            items = list(folder.iterdir())
            check(items, '已转换资源为空。')
            names = {item.name for item in items}
            if detail.get('kind') == 'slides':
                pages = int(detail['pages'])
                check(0 < pages <= len(items) and all(f'page-{i}.jpg' in names for i in range(1, pages+1)),
                      '已转换课件缺页。')
            if detail.get('kind') == 'video':
                check({'master.m3u8', 'poster.jpg'} <= names, '视频播放清单或封面缺失。')
                for quality in ('standard', 'high'):
                    index = quality + '.m3u8'
                    check({quality + '.mp4', index} <= names, '视频转码文件缺失。')
                    playlist = regular(folder, index).read_text().splitlines()
                    segments = [line for line in playlist if line and not line.startswith('#')]
                    check(segments and set(segments) <= names, '视频分片缺失。')
            for item in items:
                name = 'rendered/' + key + '/' + item.name
                check(RENDER.fullmatch(name), '转换文件名异常。')
                files[name] = fingerprint(regular(root, name), cache=cache)
    return files


def capture_config(root):
    # Only application configuration. Never carry over the PostgreSQL password or recovery key.
    payload = {}
    for name in CONFIG + KEYS:
        path = regular(root, name)
        if path.is_file():
            payload[name] = base64.b64encode(path.read_bytes()).decode()
    return payload


def publish(base, point, version, dump, files, config):
    """Publish a new PostgreSQL custom archive and its sidecars, then the commit marker."""
    parts = archive_files(base, point)
    check(not any(p.exists() for p in parts.values()), '恢复点已存在。')
    meta = dict(version=version, format=FORMAT, point=point, files=files, parts={})
    try:
        with atomic_output(parts['database']) as out:
            meta['parts']['database'] = fingerprint(dump, out)
        for name, allowed in [('config', CONFIG), ('secrets', KEYS)]:
            data = {k: config[k] for k in allowed if k in config}
            if name == 'secrets':
                data['environment'] = {k: os.environ[k] for k in ENV if k in os.environ}
            write(parts[name], encode(data))
            meta['parts'][name] = fingerprint(parts[name])
        meta['completed'] = int(time.time())
        # An unkeyed checksum detects copying errors. Only restore from trusted storage.
        meta['sha256'] = hashlib.sha256(encode(meta)).hexdigest()
        write(parts['manifest'], encode(meta))
    except BaseException:
        for path in parts.values():
            path.unlink(missing_ok=True)
        raise


class LegacyKeyError(RecoveryError):
    """Only v0.5.22 archives need an external recovery key."""


def _legacy_manifest(header, key_path):
    try:
        if not key_path or key_path.is_symlink() or not key_path.is_file():
            raise LegacyKeyError('此旧版加密备份需要原 recovery.key 文件。')
        key = key_path.read_bytes().strip()
        meta = json.loads(Fernet(key).decrypt(header['sealed'].encode()))
    except (OSError, InvalidToken, ValueError, AttributeError, KeyError, TypeError) as exc:
        raise LegacyKeyError('旧版加密备份无法解密，请核对原恢复密钥和清单。') from exc
    check(meta.get('format') == 1 and header.get('version', meta['version']) == meta['version'],
          '旧版清单格式或版本不匹配。')
    return meta, key


def _valid_digest(value):
    return (isinstance(value, list) and len(value) == 2 and type(value[0]) is int
            and value[0] >= 0 and isinstance(value[1], str) and re.fullmatch('[0-9a-f]{64}', value[1]))


def manifest(base, point, *, key_path=None):
    path = archive_files(base, point)['manifest']
    try:
        header = json.loads(path.read_bytes())
        check(isinstance(header, dict), '备份清单格式无效。')
        if 'sealed' in header:
            meta, key = _legacy_manifest(header, key_path)
        else:
            meta, key = header, None
            checksum = meta.pop('sha256', None)
            check(meta.get('format') == FORMAT and checksum == hashlib.sha256(encode(meta)).hexdigest(),
                  '备份清单不完整或校验失败。')
        check(meta['point'] == point and re.fullmatch(r'v[0-9]+[.][0-9]+[.][0-9]+', meta['version'])
              and type(meta['completed']) is int and set(meta['parts']) == {'database', 'config', 'secrets'}
              and all(_valid_digest(v) for v in meta['parts'].values())
              and all(_valid_digest(v) for v in meta['files'].values()), '备份格式或编号不匹配。')
        return meta, key
    except (OSError, ValueError, AttributeError, KeyError, TypeError, RecursionError) as exc:
        raise RecoveryError('无法校验清单，请检查备份文件。') from exc


def _decrypt_legacy_dump(path, output, meta):
    with path.open('rb') as src:
        cipher = Cipher(algorithms.AES(bytes.fromhex(meta['key'])),
                        modes.GCM(src.read(12), bytes.fromhex(meta['tag'])))
        ctx = cipher.decryptor()
        ctx.authenticate_additional_data(meta['point'].encode())
        for buf in iter(lambda: src.read(BLOCK), b''):
            output.write(ctx.update(buf))
        output.write(ctx.finalize())


def verify(base, root, point, *, key_path=None, stage=None, version=None):
    meta, key = manifest(base, point, key_path=key_path)
    check(not version or version == meta['version'], f"请使用与恢复点相同版本的完整包（{meta['version']}）。")
    paths = archive_files(base, point, legacy=key is not None)
    seal = Fernet(key) if key is not None else None
    for name, allowed in [('config', CONFIG), ('secrets', KEYS)]:
        path = paths[name]
        check(path.is_file(), '备份配置或凭据缺失。')
        raw = path.read_bytes()
        check([len(raw), hashlib.sha256(raw).hexdigest()] == meta['parts'][name], '配置或凭据校验失败。')
        content = json.loads(seal.decrypt(raw) if seal else raw)
        check(isinstance(content, dict), '配置清单异常。')
        if name == 'secrets':
            env = content.pop('environment', None)
            check(isinstance(env, dict) and set(env) <= set(ENV)
                  and all(isinstance(v, str) for v in env.values()), '部署配置异常。')
            if stage:
                write(stage/'environment.json', encode(env))
        check(set(content) <= set(allowed), '配置清单异常。')
        for relative, value in content.items():
            raw = base64.b64decode(value, validate=True)
            if stage:
                write(stage/'data'/relative, raw)
    dump = paths['database']
    check(dump.is_file(), '数据库备份缺失。')
    with (stage/'database.dump').open('xb') if stage else open(os.devnull, 'wb') as out:
        check(fingerprint(dump, None if seal else out) == meta['parts']['database'], '数据库备份校验失败。')
        if seal:
            _decrypt_legacy_dump(dump, out, meta)
        else:
            with dump.open('rb') as stream:
                check(stream.read(5) == b'PGDMP', '数据库备份格式异常。')
    for name, expected in meta['files'].items():
        check((MEDIA.fullmatch(name) or RENDER.fullmatch(name)) and '..' not in name, '课件清单路径异常。')
        path = regular(root, name)
        check(path.is_file(), '缺少配套课件，请恢复同一时点的 media 和 rendered。')
        if stage:
            target = stage/'data'/name
            target.parent.mkdir(exist_ok=True, parents=True)
            with target.open('xb') as out:
                actual = fingerprint(path, out)
        else:
            actual = fingerprint(path)
        check(actual == expected, '课件校验失败，请从异机历史恢复对应版本。')
    return meta


def prepare(source, point, stage, version, *, key_path=None):
    check(not any(stage.iterdir()), '恢复目标必须为空。')
    for name in ('media', 'rendered', '.secrets'):
        (stage/'data'/name).mkdir(mode=0o700, parents=True)
    verify(source/'backup', source/'data', point, key_path=key_path, stage=stage, version=version)
    write(stage/'data/.secrets/postgres', (secrets.token_hex(32)+'\n').encode())
    write(stage/'data/.recovery-hold', point.encode())
    write(stage/'data/.academy-volume', b'')


if __name__ == '__main__':
    try:
        if sys.argv[1] == 'prepare':
            prepare(Path('/source'), sys.argv[2], Path('/stage'), sys.argv[3], key_path=Path('/key'))
        elif sys.argv[1] == 'verify':
            verify(Path('/source/backup'), Path('/source/data'), sys.argv[2], key_path=Path('/key'))
        else:
            raise RecoveryError('未知操作。')
        print('恢复点和课件校验通过。')
    except RecoveryError as error:
        sys.exit(str(error))
    except Exception:
        sys.exit('恢复失败，请核对备份文件、权限和磁盘空间。')
