"""Upgrade an existing Git deployment. Never start an empty installation."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

from academy_ops import ROOT, WRITERS, DB_MOUNT, OpsError, data_lock, check_mount

SERVICES = (*WRITERS, 'postgres')
COMPOSE = ('docker', 'compose', '-f', 'compose.yaml')
UP = ('up', '-d', '--no-build', '--pull', 'never', '--wait', '--wait-timeout', '180', '--force-recreate')


def run(*cmd):
    subprocess.run(cmd, cwd=ROOT, check=True)


def read(*cmd):
    return subprocess.check_output(cmd, cwd=ROOT, text=True).strip()


def version(tag):
    if not re.fullmatch(r'v0\.5\.(0|[1-9][0-9]*)', tag):
        raise OpsError('自动升级只接受 v0.5.x 稳定版本')
    return int(tag.split('.')[-1])


def target_revision(local):
    if read('git', 'status', '--porcelain', '--untracked-files=all'):
        raise OpsError('工作区有未提交文件，未自动覆盖。')
    current = (ROOT / 'VERSION').read_text().strip()
    version(current)
    if local:
        return current, read('git', 'rev-parse', 'HEAD')
    if read('git', 'branch', '--show-current') != 'main':
        raise OpsError('自动拉取仅适用于 main 分支。')
    run('git', 'fetch', 'origin', 'main', '--tags')
    tags = set(read('git', 'tag', '--merged', 'FETCH_HEAD', '--list', 'v0.5.*').splitlines())
    remote = {}
    for line in read('git', 'ls-remote', '--tags', '--refs', 'origin', 'refs/tags/v0.5.*').splitlines():
        oid, ref = line.split()
        tag = ref.split('/')[-1]
        if tag in tags and re.fullmatch(r'v0\.5\.(0|[1-9][0-9]*)', tag):
            remote[tag] = oid
    latest = max(remote, key=version, default=None)
    if not latest or version(latest) < version(current):
        if sys.stdin.isatty() and input(f'远端没有同版或更新标签。改用本地已提交版本 {current}？输入 LOCAL 确认：') == 'LOCAL':
            return target_revision(True)
        raise OpsError('未自动部署未发布的版本。如需部署本地已提交版本，请使用 --local。')
    if read('git', 'rev-parse', 'refs/tags/' + latest) != remote[latest]:
        raise OpsError('远端标签已变化，未更新。')
    commit = read('git', 'rev-parse', 'refs/tags/' + latest + '^{commit}')
    run('git', 'merge-base', '--is-ancestor', 'HEAD', commit)
    if read('git', 'show', commit + ':VERSION') != latest:
        raise OpsError('标签与 VERSION 不一致。')
    return latest, commit


def inspect_site(target):
    cfg = json.loads(read(*COMPOSE, 'config', '--format', 'json'))
    data = ROOT / 'data'
    if data.is_symlink() or not data.is_dir() or ',' in str(ROOT):
        raise OpsError('需要原目录内的 data，路径不可含逗号。')
    old = {}
    for name in SERVICES:
        ids = read(*COMPOSE, 'ps', '--all', '--quiet', name).splitlines()
        if len(ids) != 1:
            raise OpsError('未找到唯一的原容器 ' + name)
        item = json.loads(read('docker', 'inspect', ids[0]))[0]
        if not item['State']['Running']:
            raise OpsError('请先启动原站点，确认服务正常。')
        dest, path = (DB_MOUNT, data/'postgres') if name == 'postgres' else ('/data', data)
        check_mount(item, dest, path)
        svc = cfg['services'][name]
        mounts = [m for m in svc['volumes'] if m['target'] == dest and m['type'] == 'bind']
        if len(mounts) != 1 or Path(mounts[0]['source']).resolve() != path:
            raise OpsError('目标数据挂载发生变化 ' + name)
        if name == 'academy':
            bindings = (item['HostConfig']['PortBindings'] or {}).get('8765/tcp') or []
            ports = [p for p in svc['ports'] if str(p['target']) == '8765']
            if len(bindings) != 1 or len(ports) != 1 or (
                    bindings[0]['HostIp'] or '0.0.0.0', bindings[0]['HostPort']) != (
                    ports[0].get('host_ip') or '0.0.0.0', str(ports[0]['published'])):
                raise OpsError('当前监听地址或端口与目标不一致，请先核对 .env。')
        if name == 'postgres':
            check_mount(item, '/run/secrets/postgres', data/'.secrets/postgres')
        else:
            if svc.get('environment', {}).get('DATABASE_URL') or any(
                    e.startswith('DATABASE_URL=') and e != 'DATABASE_URL=' for e in item['Config']['Env']):
                raise OpsError('外置数据库需单独迁移。')
            if version(item['Config']['Image'].split(':')[-1]) > version(target):
                raise OpsError('禁止自动降级。')
        old[name] = (ids[0], item['Image'], item['Config']['Image'])
    return old


def snapshot(image, action, token):
    run('docker', 'run', '--rm', '--network', 'none', '--pull', 'never', '--user', '0:0',
        '--mount', f'type=bind,source={ROOT},target=/site' + (',readonly' if action == 'space' else ''),
        image, 'python', '-B', '/site/scripts/windows/upgrade.py', action, token, '--git')


def stop():
    run(*COMPOSE, 'stop', '--timeout', '120', *reversed(WRITERS))
    if 'backup-export' in read(*COMPOSE, 'config', '--services').splitlines():
        run(*COMPOSE, 'stop', '--timeout', '120', 'backup-export')
    run(*COMPOSE, 'stop', '--timeout', '120', 'postgres')


def verify_images(old, pinned=None):
    seen = {}
    for name, (_, image_id, original) in old.items():
        if seen.setdefault(original, image_id) != image_id:
            raise OpsError(f'{original} 对应多个运行镜像，无法安全回退，请先统一镜像。')
        ref = pinned[name]['image'] if pinned else image_id
        try:
            actual = read('docker', 'image', 'inspect', '--format', '{{.Id}}', ref)
        except subprocess.CalledProcessError as exc:
            raise OpsError(f'{name} 的原镜像 {ref} 不可用，请先恢复原镜像。') from exc
        if actual != image_id:
            raise OpsError(f'{name} 回退镜像发生变化，已取消升级。')


def build_with_rollback(old, token):
    # Rebuilding an existing version can remove the last reference to its image.
    pinned = {}
    for name, (_, image_id, _) in old.items():
        tag = f'zhixu-rollback-{name}:{token}'
        run('docker', 'image', 'tag', image_id, tag)
        pinned[name] = {'image': tag}
    verify_images(old, pinned)
    run(*COMPOSE, 'build', 'academy', 'media-worker')
    return pinned


def switch(old, image, token, previous, pinned):
    verify_images(old, pinned)
    history = ROOT / 'upgrade-history'
    if history.is_symlink():
        raise OpsError('备份目录不能为符号链接。')
    history.mkdir(mode=0o700, exist_ok=True)
    descriptor = history / (token + '.yaml')
    descriptor.write_bytes(previous)
    overrides = history / (token + '.json')
    overrides.write_text(json.dumps({'services': pinned}))
    try:
        stop()
        snapshot(image, 'backup', token)
    except (Exception, KeyboardInterrupt):
        run('docker', 'start', *(old[n][0] for n in ('postgres', *WRITERS)))
        if 'backup-export' in read(*COMPOSE, 'ps', '--all', '--services').splitlines():
            run(*COMPOSE, 'start', 'backup-export')
        raise
    try:
        for name in ('backup', '.backup-work'):
            (ROOT / name).mkdir(mode=0o700, exist_ok=True)
        run(*COMPOSE, *UP)
        run(*COMPOSE, 'exec', '-T', 'academy', 'python', '-c',
            "import json,urllib.request;assert json.load(urllib.request.urlopen('http://127.0.0.1:8765/healthz',timeout=5))['ready']")
    except (Exception, KeyboardInterrupt) as error:
        print('升级未通过，正在回退。备份编号', token, flush=True)
        stop()
        snapshot(image, 'rollback', token)
        for name, (_, _, original) in old.items():
            run('docker', 'image', 'tag', pinned[name]['image'], original)
        overrides.write_text(json.dumps({'services': {k: {'image': v[2]} for k,v in old.items()}}))
        if b'backup-export:' not in previous and 'backup-export' in read(*COMPOSE, 'config', '--services').splitlines():
            run(*COMPOSE, 'rm', '-f', 'backup-export')
        run('docker', 'compose', '--project-directory', str(ROOT), '-f', str(descriptor), '-f', str(overrides), *UP)
        raise OpsError('已恢复旧数据和容器，Git 源码保留目标版本，请排查后再升级。') from error


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--local', action='store_true', help='使用本地已提交版本，不联网拉取 Git 标签')
    parser.add_argument('--check', action='store_true', help='仅预检，不切换版本')
    args = parser.parse_args()
    settings = read(*COMPOSE, 'config', '--environment').splitlines()
    for key, default in [('ACADEMY_UID', os.getuid()), ('ACADEMY_GID', os.getgid())]:
        configured = next((v.split('=', 1)[1] for v in settings if v.startswith(key + '=')), '')
        os.environ[key] = configured or str(default)
    with data_lock(ROOT/'data'):
        target, commit = target_revision(args.local)
        old = inspect_site(target)
        token = secrets.token_hex(16)
        print('当前镜像', *(v[2] for v in old.values()), '目标', target, commit[:12])
        verify_images(old)
        snapshot(old['academy'][1], 'space', token)
        if args.check:
            print('预检通过，未停止服务。')
            return
        if input('请暂停站点使用，确认有独立备份。输入 Y 允许构建、停机备份、升级和失败回退：').upper() != 'Y':
            return
        if read('git', 'status', '--porcelain') or read('git', 'merge-base', 'HEAD', commit) != read('git', 'rev-parse', 'HEAD'):
            raise OpsError('确认期间工作区或分支变化，已取消。')
        previous = (ROOT/'compose.yaml').read_bytes()
        run('git', 'merge', '--ff-only', commit)
        os.environ['ACADEMY_VERSION'] = target
        run('npm', '--prefix', 'frontend', 'ci', '--no-fund', '--no-audit')
        run('npm', '--prefix', 'frontend', 'test')
        run('npm', '--prefix', 'frontend', 'run', 'build')
        run('node', '--test', 'tests/frontend.test.cjs')
        pinned = build_with_rollback(old, token)
        if inspect_site(target) != old or read('git', 'rev-parse', 'HEAD') != commit or read('git','status','--porcelain'):
            raise OpsError('构建期间站点或源码发生变化，请重新检查。')
        image = 'zhixu-academy-academy:' + target
        run('docker', 'run', '--rm', '--network', 'none', '--pull', 'never', image, 'python', '-c',
            "from pathlib import Path;assert Path('/app/dist/next/index.html').is_file()")
        switch(old, image, token, previous, pinned)
        run(*COMPOSE, 'ps')
        print('升级完成', target, '备份编号', token)


if __name__ == '__main__':
    try:
        main()
    except (OSError, OpsError, subprocess.CalledProcessError, KeyboardInterrupt) as exc:
        sys.exit('升级中止，请检查服务状态并保留 upgrade-history。' + str(exc))
