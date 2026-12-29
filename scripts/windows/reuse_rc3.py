"""Rebuild application layers and the freshly built Vue entry from the pinned offline amd64 runtime."""
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BASE = '6adeab0ad1c1051540c4c1b004e35c2462c11fc3'
ARCHIVE = '1d5e16c57b83a7f1c090467b43112cf377d31984cd55878f2b00f301dc55e1af'


RC6_ARCHIVE = "a72ebbd5845fec98a0a126135b8229873252ffc7129145923611764e8255c76d"


V0517_ARCHIVE = '9253c72950c5eac320db257c90fac194d7d588ceaaae6be4c2ff6bffd1e298a1'


V0519_ARCHIVE = 'c94059406cf38d4ef0b30fb5af55b677337d1100e2c3ad76b6cb93a0934e593c'


V0520_ARCHIVE = 'c829d4802ef89dd6aabe8b1f015b8efb399486e5b2f787d6d6ffeb6b94247390'


def checked_source(path, folder):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            choices = [n for n in z.namelist() if n.endswith('/runtime/images.tar')]
            if len(choices) != 1 or z.getinfo(choices[0]).file_size > 600 * 1024**2:
                raise ValueError('Expected the rc.3, rc.6, v0.5.17, v0.5.19 or v0.5.20 slim package')
            path = folder/'base.tar'
            with z.open(choices[0]) as src, path.open('xb') as out:
                shutil.copyfileobj(src, out, 1024**2)
    sha = hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda: f.read(1024**2), b''):
            sha.update(data)
    if sha.hexdigest() not in (ARCHIVE, RC6_ARCHIVE, V0517_ARCHIVE, V0519_ARCHIVE, V0520_ARCHIVE):
        raise ValueError('Only the verified rc.3, rc.6, v0.5.17, v0.5.19 or v0.5.20 image archive can be used')
    return path


def encode(data):
    return json.dumps(data, separators=(',',':'), ensure_ascii=False).encode()


def filename(desc):
    return desc['digest'].replace('sha256:', 'blobs/sha256/')


def rebuild(source, target, version, revision):
    def git(*args):
        return subprocess.check_output(['git',*args], cwd=ROOT)

    if git('diff','--name-only',BASE,revision,'--','Dockerfile','requirements-container.txt','.dockerignore'):
        raise ValueError('Runtime inputs changed. Build using Docker.')
    stamp = int(git('show','-s','--format=%ct',revision))
    created = datetime.fromtimestamp(stamp,timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    seen = set()

    def put(name, data):
        if name not in seen:
            info = tarfile.TarInfo(name)
            info.mtime = stamp
            info.size = len(data)
            output.addfile(info, io.BytesIO(data))
            seen.add(name)

    def blob(data, kind):
        sha = hashlib.sha256(data).hexdigest()
        put('blobs/sha256/'+sha, data)
        return dict(mediaType='application/vnd.oci.image.'+kind,digest='sha256:'+sha,size=len(data))

    def layer(part):
        raw = git('archive','--format=tar','--prefix=app/',revision,'--',part)
        with tarfile.open(fileobj=io.BytesIO(raw)) as files:
            if any(not (item.isdir() or item.isfile()) for item in files):
                raise ValueError('Unexpected link in application files')
        if part == 'dist':
            built = ROOT / 'dist/next'
            if not (built / 'index.html').is_file():
                raise ValueError('Missing Vue build')
            contents = io.BytesIO(raw)
            with tarfile.open(fileobj=contents, mode='a') as files:
                for item in sorted(built.rglob('*')):
                    if item.is_symlink():
                        raise ValueError('Unexpected link in frontend build')
                    if item.is_file():
                        info = tarfile.TarInfo('app/' + item.relative_to(ROOT).as_posix())
                        info.size, info.mtime = item.stat().st_size, stamp
                        with item.open('rb') as stream:
                            files.addfile(info, stream)
            raw = contents.getvalue()
        return blob(gzip.compress(raw,mtime=0),'layer.v1.tar+gzip'), 'sha256:'+hashlib.sha256(raw).hexdigest()

    base = checked_source(source, target.parent)
    with tarfile.open(base) as original, tarfile.open(target,'w') as output:
        index = json.load(original.extractfile('index.json'))
        docker = []
        service = layer('service')
        ui = layer('dist')
        for i, ref in enumerate(index['manifests']):
            name = ref['annotations']['io.containerd.image.name'].split('/')[-1].split(':')[0]
            manifest = json.load(original.extractfile(filename(ref)))
            if name == 'postgres':
                tag = '16-alpine'
                keep = [ref,manifest['config'],*manifest['layers']]
            else:
                tag = version
                config = json.load(original.extractfile(filename(manifest['config'])))
                new = [('service',service)]
                if name == 'zhixu-academy-academy':
                    new.append(('dist',ui))
                keep = manifest['layers'][:-len(new)]
                manifest['layers'] = keep + [pair[0] for _,pair in new]
                config['rootfs']['diff_ids'][-len(new):] = [pair[1] for _,pair in new]
                config['history'][-len(new):] = [
                    dict(created=created,created_by=f'COPY {part} /app/{part}') for part,_ in new]
                config['created'] = created
                config['config']['Labels'].update({'org.opencontainers.image.revision':revision,
                                                    'org.opencontainers.image.version':version})
                manifest['config'] = blob(encode(config),'config.v1+json')
                descriptor = blob(encode(manifest),'manifest.v1+json')
                descriptor['platform'] = ref['platform']
                descriptor['annotations'] = {'io.containerd.image.name':'docker.io/library/'+name+':'+tag,
                                              'org.opencontainers.image.ref.name':tag}
                index['manifests'][i] = descriptor
            for item in keep:
                path = filename(item)
                if path not in seen:
                    put(path, original.extractfile(path).read())
            docker.append(dict(Config=filename(manifest['config']),RepoTags=[name+':'+tag],
                               Layers=[filename(x) for x in manifest['layers']]))
        put('oci-layout', encode({'imageLayoutVersion':'1.0.0'}))
        put('index.json',encode(index))
        put('manifest.json',encode(docker))
