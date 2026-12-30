"""Offline Docker archive delta. Omit shared content blobs, preserve every other byte."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tarfile
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
BLOB = re.compile(r'blobs/sha256/([0-9a-f]{64})')
MIN_LAYER = 64 * 1024


def sha(path):
    with path.open('rb') as stream:
        return hash_stream(stream)


def hash_stream(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(block)
    return digest.hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def index(path):
    # Never extract paths from a Docker archive to the filesystem.
    with tarfile.open(path, 'r:') as archive:
        return {m.name: (m.offset_data, m.size) for m in archive
                if m.isfile() and BLOB.fullmatch(m.name) and m.size >= MIN_LAYER}


def copy_range(source, dest, count):
    while count:
        block = source.read(min(count, 1024 * 1024))
        check(block, 'Truncated archive')
        dest.write(block)
        count -= len(block)


def runtime_layers(path):
    # Include both application layers even when one is unchanged from the baseline.
    layers = set()
    seen = set()
    with tarfile.open(path, 'r:') as archive:
        for entry in json.load(archive.extractfile('manifest.json')):
            for tag in entry['RepoTags'] or []:
                name = tag.removeprefix('docker.io/library/').split(':')[0]
                suffix = {'zhixu-academy-academy': 2, 'zhixu-academy-media-worker': 1, 'postgres': 0}
                check(name in suffix and name not in seen, 'Unexpected image')
                seen.add(name)
                parts = entry['Layers']
                check(len(parts) > suffix[name], 'Missing runtime layers')
                layers.update(parts[:len(parts)-suffix[name]])
    check(len(seen) == 3, 'Missing required images')
    return layers


def split(target, base, payload):
    available = index(base)
    runtime = runtime_layers(target)
    chunks = []
    with target.open('rb') as src, payload.open('xb') as out:
        for name, (offset, size) in index(target).items():
            if name not in runtime or name not in available:
                continue
            check(available[name][1] == size,
                  'Runtime layer changed. Use the full package.')
            length = offset - src.tell()
            copy_range(src, out, length)
            chunks.append([length, name, size])
            src.seek(size, 1)
        shutil.copyfileobj(src, out)
    check(chunks, 'No compatible runtime layers. Use the full package.')
    return dict(format=1, size=target.stat().st_size, sha256=sha(target), chunks=chunks)


def restore(base, payload, recipe, output):
    check(recipe.get('format') == 1 and recipe.get('chunks'), 'Unsupported delta format')
    check(not output.exists(), 'Output already exists')
    available = index(base)
    plan = []
    for length, name, size in recipe['chunks']:
        check(type(length) is int and length >= 0 and name in available and available[name][1] == size,
              'Missing runtime layer. Use the full offline package.')
        plan.append((length, *available[name]))
    check(payload.stat().st_size + sum(n for _, _, n in plan) == recipe['size'], 'Incorrect delta size')
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        stage = Path(folder) / 'images.tar'
        with base.open('rb') as src, payload.open('rb') as delta, stage.open('xb') as dest:
            for length, offset, size in plan:
                copy_range(delta, dest, length)
                src.seek(offset)
                copy_range(src, dest, size)
            shutil.copyfileobj(delta, dest)
        check(sha(stage) == recipe['sha256'], 'Reconstructed image checksum mismatch')
        stage.rename(output)


def read_package(source, target):
    with zipfile.ZipFile(source) as archive:
        entries = [n for n in archive.namelist() if n.endswith('/runtime/images.tar')]
        check(len(entries) == 1, 'Expected one Windows offline images.tar')
        prefix = entries[0][:-len('runtime/images.tar')]
        version = archive.read(prefix+'runtime/VERSION').decode().strip()
        check(re.fullmatch(r'v0\.5\.\d+', version), 'Expected stable v0.5.x')
        files = {n[len(prefix):]: archive.read(n) for n in archive.namelist()
                 if n.startswith(prefix) and n != entries[0]}
        with archive.open(entries[0]) as stream, target.open('xb') as out:
            shutil.copyfileobj(stream, out)
        sums = json.loads(files['runtime/checksums.json'])
        check(sha(target) == sums['images.tar'], 'Offline image archive checksum mismatch')
        for name in ('VERSION','COMMIT','compose.yaml','rotate.sh','upgrade.py','deploy.ps1','env.example','04-start.bat'):
            check(hashlib.sha256(files['runtime/'+name]).hexdigest() == sums[name], 'Checksum mismatch: '+name)
        return version, files


def build(source, baseline, output):
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        target, base, delta = (work/name for name in ('target.tar','base.tar','images.delta'))
        version, files = read_package(source, target)
        prior, _ = read_package(baseline, base)
        check(int(prior.split('.')[-1]) < int(version.split('.')[-1]), 'Baseline must be older')
        recipe = split(target, base, delta)
        # Test the exact same reconstruction path used on the offline host.
        restore(base, delta, recipe, work/'verified.tar')
        stem = 'zhixu-academy-'+version+'-windows-incremental'
        dest = output/(stem+'.zip')
        parts = {n:data for n,data in files.items() if n.startswith('runtime/') and '/' not in n[8:]}
        parts['recovery.txt'] = (HERE/'recovery.txt').read_text(encoding='utf-8').replace('\n','\r\n').encode('utf-8-sig')
        for name in ('02-check-upgrade.bat','03-upgrade.bat'):
            original = files[name]
            marker = b'.\\deploy.ps1'
            check(original.count(marker) == 1, 'Unsupported Windows launcher')
            parts[name] = original.replace(marker, b'.\\incremental.ps1')
        parts['runtime/incremental.py'] = Path(__file__).read_bytes()
        for name, dest_name in [('incremental.ps1','runtime/incremental.ps1'),('incremental.txt','README.txt')]:
            text = (HERE/name).read_text(encoding='utf-8').replace('__VERSION__',version).replace('__BASE__',prior)
            parts[dest_name] = text.replace('\n','\r\n').encode('utf-8-sig')
        parts['runtime/delta.json'] = json.dumps(recipe).encode()
        checks = {n[8:]:hashlib.sha256(data).hexdigest() for n,data in parts.items() if n.startswith('runtime/')}
        checks['images.delta'] = sha(delta)
        parts['runtime/delta-checksums.json'] = json.dumps(checks).encode()
        with zipfile.ZipFile(work/'patch.zip','w',compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in parts.items():
                archive.writestr(stem+'/'+name, data)
            archive.write(delta,stem+'/runtime/images.delta')
        with zipfile.ZipFile(work/'patch.zip') as archive:
            check(archive.testzip() is None, 'Invalid ZIP')
        with (work/'patch.zip').open('rb') as src, dest.open('xb') as out:
            shutil.copyfileobj(src, out)
        dest.with_suffix('.SHA256.txt').write_text(sha(dest)+'  '+dest.name+'\n')
        print(dest, dest.stat().st_size, 'bytes, verified against', prior)
        return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(dest='action', required=True)
    create = actions.add_parser('build')
    create.add_argument('full',type=Path)
    create.add_argument('--base',type=Path,required=True)
    create.add_argument('--output',type=Path)
    apply = actions.add_parser('restore')
    apply.add_argument('base',type=Path)
    apply.add_argument('output',type=Path)
    args = parser.parse_args()
    if args.action == 'build':
        build(args.full, args.base, args.output or args.full.parent)
    else:
        restore(args.base, HERE/'images.delta', json.loads((HERE/'delta.json').read_bytes()), args.output)
