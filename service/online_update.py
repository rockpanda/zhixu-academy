"""Read-only release discovery. Only the isolated CLI stages Windows packages."""
import hashlib
import http.client
import json
import re
import shutil
import sys
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

REPO = 'rockpanda/zhixu-academy'
RELEASES = f'https://github.com/{REPO}/releases'
LATEST = f'https://api.github.com/repos/{REPO}/releases/latest'
LIMIT = 2 * 1024**3
_lock = threading.Lock()
_cached = None


def patch(tag):
    if not isinstance(tag, str) or not re.fullmatch(r'v0\.5\.(0|[1-9][0-9]{0,7})', tag):
        raise ValueError('仅支持 v0.5.x 正式版。')
    return int(tag[5:])


class GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urllib.parse.urlsplit(newurl)
        if url.scheme != 'https' or url.netloc not in {
            'github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com'
        }:
            raise ValueError('下载地址异常。')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, timeout=10):
    request = urllib.request.Request(url, headers={'User-Agent': 'Zhixu-Academy-Updater'})
    return urllib.request.build_opener(GitHubRedirect).open(request, timeout=timeout)


def parse_release(data):
    if not isinstance(data, dict) or data.get('draft') is not False or data.get('prerelease') is not False:
        raise ValueError('未找到稳定版本。')
    tag = data.get('tag_name')
    patch(tag)
    assets = data.get('assets')
    if not isinstance(assets, list):
        raise ValueError('缺少附件。')

    def asset(name, limit):
        matches = [a for a in assets if isinstance(a, dict) and a.get('name') == name]
        if len(matches) != 1:
            raise ValueError('缺少唯一附件。')
        item = matches[0]
        size, digest = item.get('size'), item.get('digest')
        url = f'{RELEASES}/download/{tag}/{name}'
        if (item.get('state') != 'uploaded' or item.get('browser_download_url') != url
                or type(size) is not int or not 0 < size <= limit
                or not isinstance(digest, str) or not re.fullmatch('sha256:[a-f0-9]{64}', digest)):
            raise ValueError('附件尚未就绪或校验信息异常。')
        return dict(name=name, size=size, sha256=digest[7:], url=url)

    packages = {}
    for kind in ('offline', 'incremental'):
        stem = f'zhixu-academy-{tag}-windows-{kind}'
        try:
            packages[kind] = dict(**asset(stem+'.zip', LIMIT), checksum=asset(stem+'.SHA256.txt', 1024))
        except ValueError:
            if kind == 'offline':
                raise
    return dict(latest=tag, url=f'{RELEASES}/tag/{tag}', packages=packages)


def discover(current):
    global _cached
    installed = patch(current)
    with _lock:
        if not _cached or time.monotonic() - _cached[0] >= 60:
            try:
                with fetch(LATEST) as response:
                    raw = response.read(1024*1024+1)
                if len(raw) > 1024*1024:
                    raise ValueError('响应过大。')
                result = parse_release(json.loads(raw))
            except (ValueError, OSError, http.client.HTTPException) as exc:
                raise ValueError('暂时无法核验 GitHub 正式版，请检查网络或稍后重试。') from exc
            _cached = time.monotonic(), result
        release = _cached[1]
    diff = patch(release['latest']) - installed
    return dict(**release, current=current, available=diff > 0,
                recommended='incremental' if diff == 1 and 'incremental' in release['packages'] else 'offline')


def download(asset, path):
    digest = hashlib.sha256()
    remaining = asset['size']
    threshold = 10
    with fetch(asset['url'], 60) as response, path.open('xb') as out:
        while remaining:
            block = response.read(min(1024**2, remaining))
            if not block:
                raise ValueError('文件未下载完整。')
            out.write(block)
            digest.update(block)
            remaining -= len(block)
            if asset['size'] > 10*1024**2 and (asset['size'] - remaining)*100 >= threshold*asset['size']:
                print(f"下载 {threshold}%", flush=True)
                threshold += 10
        if response.read(1) or digest.hexdigest() != asset['sha256']:
            raise ValueError('附件大小或 SHA-256 不一致。')


def stage(info, kind, work):
    if patch(info['latest']) <= patch(info['current']):
        raise ValueError('禁止降级或重复安装。')
    package = info['packages'][kind]
    checksum, archive = work/'checksum.txt', work/'release.zip'
    download(package['checksum'], checksum)
    if checksum.read_text(encoding='utf-8-sig').split() != [package['sha256'], package['name']]:
        raise ValueError('校验文件与发布摘要不一致。')
    download(package, archive)
    # Never extract arbitrary ZIP paths on the Docker host.
    folder = work/'staging'
    folder.mkdir()
    prefix = package['name'][:-4] + '/runtime/'
    required = {'deploy.ps1', 'version', 'checksums.json', 'upgrade.py', 'compose.yaml'}
    required.update({'incremental.ps1', 'images.delta', 'delta.json'} if kind == 'incremental' else {'images.tar'})
    seen, total = set(), 0
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            if not member.filename.startswith(prefix):
                continue
            name = member.filename[len(prefix):]
            if not re.fullmatch(r'[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*', name) or name.lower() in seen:
                raise ValueError('安装包包含异常文件名。')
            seen.add(name.lower())
            total += member.file_size
            if total > LIMIT or len(seen) > 64:
                raise ValueError('解压内容超限。')
            with z.open(member) as src, (folder/name).open('xb') as dst:
                shutil.copyfileobj(src, dst, 1024**2)
    if not required <= seen or (folder/'VERSION').read_text().strip() != info['latest']:
        raise ValueError('安装包内容或版本不匹配。')
    archive.unlink()
    folder.rename(work/kind)


def main(current, work):
    info = discover(current)
    print(f"当前 {current}  ·  GitHub 正式版 {info['latest']}")
    if not info['available']:
        print('无需升级。')
        return
    print(info['url'])
    for key, label in [('incremental', '1 增量包'), ('offline', '2 完整包')]:
        if key in info['packages']:
            size = info['packages'][key]['size'] / 1024**2
            print(f"{label}  {size:.1f} MiB", '（推荐）' if key == info['recommended'] else '')
    choice = input('输入编号下载，直接回车取消：').strip()
    if not choice:
        return
    kind = {'1': 'incremental', '2': 'offline'}.get(choice)
    if kind not in info['packages']:
        raise ValueError('无效的选项。')
    print('正在下载并核对 SHA-256，请稍候…')
    stage(info, kind, work)
    print('校验通过，准备进入原地升级预检。')


if __name__ == '__main__':
    try:
        main(sys.argv[1], Path('/updates'))
    except (OSError, ValueError, EOFError, zipfile.BadZipFile, http.client.HTTPException) as error:
        sys.exit(f'下载或校验失败，未执行升级。{error}')
