"""Create the Windows offline ZIP from a clean, identified Git revision."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import os
import sys
import shutil
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
LAUNCHERS = {'01-install.bat':'install', '02-check-upgrade.bat':'check',
             '03-upgrade.bat':'upgrade', '04-start.bat':'start', '06-backup.bat':'backup',
             '07-verify-backup.bat':'verify', '08-restore.bat':'restore','09-resume.bat':'resume'}
PG = 'postgres:16-alpine'


def check(ok, message):
    if not ok:
        raise ValueError(message)


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT).decode().strip()


def digest(source):
    result = hashlib.sha256()
    for block in iter(lambda: source.read(1024**2), b''):
        result.update(block)
    return result.hexdigest()


def images(version):
    return {'zhixu-academy-' + name + ':' + version: name for name in ('academy', 'media-worker')}


def verify_archive(path, version, revision):
    tags = images(version)
    seen = set()
    with tarfile.open(path) as archive:
        for entry in json.load(archive.extractfile('manifest.json')):
            config = json.load(archive.extractfile(entry['Config']))
            check((config['os'], config['architecture']) == ('linux', 'amd64'), 'Expected linux/amd64')
            for tag in entry['RepoTags'] or []:
                tag = tag.removeprefix('docker.io/library/')
                check(tag in {*tags, PG} and tag not in seen, 'Unexpected or duplicate tag: ' + tag)
                seen.add(tag)
                if tag != PG:
                    labels = config['config']['Labels']
                    check(labels['org.opencontainers.image.version'] == version and
                          labels['org.opencontainers.image.revision'] == revision, 'Stale image: ' + tag)
            for layer in entry['Layers']:
                check(archive.getmember(layer).size > 0, 'Empty layer')
    check(seen == {*tags, PG}, 'Missing required image')


def verify_vue(path, version):
    # Dockerfile copies dist last. Compare bytes, not just the presence of an entry.
    built = ROOT / 'dist/next'
    assets = [p for p in built.rglob('*') if p.is_file()]
    check((built/'index.html').is_file() and any(p.suffix == '.js' for p in assets), 'Missing Vue build')
    with tarfile.open(path) as archive:
        entries = json.load(archive.extractfile('manifest.json'))
        layer = next(entry['Layers'][-1] for entry in entries if any(
            tag.removeprefix('docker.io/library/') == 'zhixu-academy-academy:' + version
            for tag in entry['RepoTags'] or []))
        with tarfile.open(fileobj=archive.extractfile(layer)) as files:
            for asset in assets:
                with asset.open('rb') as source:
                    check(digest(files.extractfile('app/' + asset.relative_to(ROOT).as_posix())) == digest(source),
                          'Stale Vue asset: ' + asset.name)


def docker_build(path, version, revision):
    run('docker','pull','--platform','linux/amd64',PG)
    for tag, target in images(version).items():
        run('docker','buildx','build','--platform','linux/amd64','--load','--target',target,
            '--label','org.opencontainers.image.version='+version,
            '--label','org.opencontainers.image.revision='+revision,'-t',tag,'.')
    run('docker','image','save','-o',str(path),*images(version),PG)


def windows_text(text, bom=False):
    return text.replace('\r\n','\n').replace('\n','\r\n').encode('utf-8-sig' if bom else 'utf-8')


def bundle(version, revision, archive_hash):
    template = (HERE/'launcher.bat').read_text(encoding='utf-8')
    files = {name: windows_text(template.replace('__ACTION__',action)) for name,action in LAUNCHERS.items()}
    note = (HERE/'README.txt').read_text(encoding='utf-8')
    files['recovery.txt'] = windows_text((HERE/'recovery.txt').read_text(encoding='utf-8'), True)
    files['README.txt'] = windows_text(note.replace('__VERSION__',version).replace('__COMMIT__',revision), True)
    files['dingtalk-notices.md'] = windows_text((ROOT/'docs/dingtalk-notices.md').read_text(encoding='utf-8'), True)
    files['windows-login/Sync-Academy.ps1'] = windows_text((HERE/'Sync-Academy.ps1').read_text(encoding='utf-8'), True)
    for name in ('Login.ashx', 'Web.config'):
        files['windows-login/iis/'+name] = windows_text((HERE/'iis'/name).read_text(encoding='utf-8'))
    files['windows-login/README.md'] = windows_text((ROOT/'docs/windows-login.md').read_text(encoding='utf-8'), True)
    runtime = {'VERSION':(version+'\n').encode(), 'COMMIT':(revision+'\n').encode(),
               'compose.yaml':(ROOT/'compose.yaml').read_bytes(), '04-start.bat':files['04-start.bat'],
               'images.tar.sha256':(archive_hash+'  images.tar\n').encode()}
    for name in ('rotate.sh','upgrade.py','env.example'):
        runtime[name]=(HERE/name).read_bytes().replace(b'\r\n', b'\n')
    runtime['deploy.ps1']=windows_text((HERE/'deploy.ps1').read_text(encoding='utf-8'),True)
    runtime['05-online-update.bat'] = windows_text(template.replace(r'.\deploy.ps1" -Action __ACTION__', r'.\online.ps1"'))
    for name in LAUNCHERS:
        if name[:2] >= '06':
            runtime[name] = files[name]
    runtime['recovery.ps1'] = windows_text((HERE/'recovery.ps1').read_text(encoding='utf-8'), True)
    runtime['online.ps1'] = windows_text((HERE/'online.ps1').read_text(encoding='utf-8'), True)
    runtime['online_update.py'] = (ROOT/'service/online_update.py').read_bytes()
    files['05-online-update.bat'] = runtime['05-online-update.bat']
    sums={name:hashlib.sha256(data).hexdigest() for name,data in runtime.items()}
    sums['images.tar']=archive_hash
    runtime['checksums.json']=json.dumps(sums,sort_keys=True,indent=2).encode()
    files.update({'runtime/'+name:data for name,data in runtime.items()})
    return files


def select_base(version, output, explicit=None):
    check(re.fullmatch(r'v0\.5\.\d+', version), 'Upgrade support required for this release series')
    if explicit is not None:
        check(explicit.is_file(), 'Missing --incremental-base ZIP')
        return explicit
    candidates = {}
    for directory in (output, ROOT.parent):
        for path in directory.glob('zhixu-academy-v0.5.*-windows-offline.zip'):
            match = re.fullmatch(r'zhixu-academy-v0\.5\.(\d+)-windows-offline\.zip', path.name)
            if match and path.is_file() and int(match[1]) < int(version.split('.')[-1]):
                candidates.setdefault(int(match[1]), path)
    check(candidates, 'Supply an older Windows offline ZIP with --incremental-base')
    return candidates[max(candidates)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=ROOT.parent)
    parser.add_argument('--reuse-rc3','--reuse-runtime',type=Path,help='Verified v0.4.20-rc.3 / rc.6 or v0.5.17 / v0.5.19 / v0.5.20 offline ZIP or its images.tar')
    parser.add_argument('--incremental-base', type=Path, help='Override automatic selection of the latest older Windows offline ZIP')
    args=parser.parse_args()
    check(not git('status','--porcelain','--untracked-files=all'), 'Commit pending changes before packaging')
    revision=git('rev-parse','HEAD')
    version=(ROOT/'VERSION').read_text().strip()
    check(re.fullmatch(r'v\d+\.\d+\.\d+(?:-rc\.\d+)?',version), 'Invalid VERSION')
    check(set(re.findall(r'ACADEMY_VERSION:-([^}]+)', (ROOT/'compose.yaml').read_text())) == {version},
          'Compose default must match VERSION')
    baseline = select_base(version, args.output, args.incremental_base)
    print('Incremental baseline:', baseline)
    args.output.mkdir(parents=True, exist_ok=True)
    stem = 'zhixu-academy-'+version+'-windows-offline'
    names = [stem.replace('offline', kind)+ext for kind in ('offline','incremental')
             for ext in ('.zip','.SHA256.txt')]
    check(not any((args.output/name).exists() for name in names), 'Output exists. Choose a new output directory.')
    run('docker','compose','--env-file',os.devnull,'config','--quiet')
    run('npm', '--prefix', 'frontend', 'ci', '--no-audit', '--no-fund')
    run('npm', '--prefix', 'frontend', 'test')
    run('npm', '--prefix', 'frontend', 'run', 'build')
    run('node','--test','tests/frontend.test.cjs')
    run(sys.executable,'-B','-m','unittest','discover','-s','tests','-p','test_windows*.py','-q')
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        images_tar=folder/'images.tar'
        if args.reuse_rc3:
            from reuse_rc3 import rebuild
            rebuild(args.reuse_rc3,images_tar,version,revision)
        else:
            docker_build(images_tar,version,revision)
        verify_archive(images_tar,version,revision)
        verify_vue(images_tar,version)
        with images_tar.open('rb') as stream:
            files=bundle(version,revision,digest(stream))
        check(git('rev-parse','HEAD')==revision and not git('status','--porcelain','--untracked-files=all'),
              'Repository changed while building')
        path=folder/names[0]
        with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for name,data in files.items():
                z.writestr(stem+'/'+name,data)
            z.write(images_tar,stem+'/runtime/images.tar',compress_type=zipfile.ZIP_STORED)
        with zipfile.ZipFile(path) as z:
            check(z.testzip() is None,'ZIP checksum failure')
        with path.open('rb') as stream:
            result=digest(stream)
        path.with_suffix('.SHA256.txt').write_text(result+'  '+path.name+'\n')
        from incremental import build
        build(path, baseline, folder)
        for name in names:
            with (folder/name).open('rb') as src, (args.output/name).open('xb') as dest:
                shutil.copyfileobj(src, dest, 1024**2)
            print(args.output/name)


if __name__ == '__main__':
    main()
