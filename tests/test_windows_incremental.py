"""Offline upgrades must reproduce the exact full archive or stop before loading it."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest import mock
import zipfile

from scripts.windows import incremental, package


class Incremental(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = self.root / 'old.tar'
        self.target = self.root / 'new.tar'
        self.payload = self.root / 'images.delta'
        self.output = self.root / 'images.tar'
        self.archive(self.base, 'v0.5.11')
        self.archive(self.target, 'v0.5.17')

    def archive(self, path, version, runtime=b'R'):
        with tarfile.open(path, 'w') as tar:
            def add(data, name=None):
                name = name or 'blobs/sha256/' + hashlib.sha256(data).hexdigest()
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
                return name
            # Unchanged service layer must still ship for upgrades from other builds.
            service = add(b'S' * 70000)
            shared = add(runtime * 400000)
            ui = add(version.encode() * 11000)
            media = add(b'M' * 90000)
            pg = add(b'P' * 128000)
            entries = [dict(RepoTags=[name+':'+tag], Layers=layers) for name,tag,layers in [
                ('zhixu-academy-academy', version, [shared,service,ui]),
                ('zhixu-academy-media-worker', version, [shared,media,service]),
                ('postgres','16-alpine',[pg])]]
            add(json.dumps(entries).encode(), 'manifest.json')

    def test_default_base_is_latest_older_stable(self):
        with mock.patch.object(package, 'ROOT', self.root/'repo'):
            with self.assertRaisesRegex(ValueError, 'older'):
                package.select_base('v0.5.17', self.root)
            paths = [self.root/f'zhixu-academy-v0.5.{v}-windows-offline.zip'
                     for v in ('9','11','16-rc.1','17','18')]
            for path in paths:
                path.touch()
            self.assertEqual(package.select_base('v0.5.17', self.root), paths[1])
            self.assertEqual(package.select_base('v0.5.17', self.root, paths[0]), paths[0])

    def test_default_packaging_outputs_both_verified_archives(self):
        import sys
        old = self.root/'zhixu-academy-v0.5.11-windows-offline.zip'
        with zipfile.ZipFile(old, 'w') as archive:
            for name, data in package.bundle('v0.5.11','a'*40,incremental.sha(self.base)).items():
                archive.writestr('old/'+name, data)
            archive.write(self.base,'old/runtime/images.tar')
        out = self.root/'out'
        repo = self.root/'repo'
        (repo/'service').mkdir(parents=True)
        (repo/'service/online_update.py').write_bytes((package.ROOT/'service/online_update.py').read_bytes())
        (repo/'docs').mkdir(parents=True)
        for name in ('windows-login.md', 'dingtalk-notices.md'):
            (repo/'docs'/name).touch()
        (repo/'VERSION').write_text('v0.5.17')
        (repo/'compose.yaml').write_text('ACADEMY_VERSION:-v0.5.17}')
        def fake_build(path, version, revision):
            path.write_bytes(self.target.read_bytes())
        with mock.patch.object(package, 'ROOT', repo), mock.patch.object(package, 'run'), \
             mock.patch.object(package, 'git', side_effect=lambda cmd,*args: '' if cmd=='status' else 'b'*40), \
             mock.patch.object(package, 'docker_build', fake_build), mock.patch.object(package, 'verify_archive'), \
             mock.patch.object(package, 'verify_vue'), mock.patch.dict(sys.modules, incremental=incremental), \
             mock.patch.object(sys, 'argv', ['package.py','--output',str(out)]):
            package.main()
            with self.assertRaisesRegex(ValueError, 'Output exists'):
                package.main()
        for kind in ('offline','incremental'):
            path = out/f'zhixu-academy-v0.5.17-windows-{kind}.zip'
            with zipfile.ZipFile(path) as archive:
                for file in ['05-online-update.bat', 'online.ps1', 'online_update.py']:
                    self.assertIn(path.stem+'/runtime/'+file, archive.namelist())
            self.assertEqual(path.with_suffix('.SHA256.txt').read_text().strip(),
                             incremental.sha(path)+'  '+path.name)

    def test_round_trip_and_no_overwrite(self):
        recipe = incremental.split(self.target, self.base, self.payload)
        self.assertEqual(len(recipe['chunks']), 3)
        incremental.restore(self.base, self.payload, recipe, self.output)
        self.assertEqual(self.target.read_bytes(), self.output.read_bytes())
        with self.assertRaisesRegex(ValueError, 'already exists'):
            incremental.restore(self.base, self.payload, recipe, self.output)

    def test_missing_and_changed_layers(self):
        recipe = incremental.split(self.target, self.base, self.payload)
        self.archive(self.base, 'v0.5.11', b'X')
        with self.assertRaisesRegex(ValueError, 'Missing runtime'):
            incremental.restore(self.base, self.payload, recipe, self.output)
        self.assertFalse(self.output.exists())
        changed = self.root/'changed'
        recipe = incremental.split(self.target, self.base, changed)
        incremental.restore(self.base, changed, recipe, self.output)
        self.assertEqual(self.target.read_bytes(), self.output.read_bytes())

    def test_corruption_does_not_publish_partial_archive(self):
        recipe = incremental.split(self.target, self.base, self.payload)
        with self.base.open('r+b') as stream:
            stream.seek(incremental.index(self.base)[recipe['chunks'][0][1]][0])
            stream.write(b'X')
        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
            incremental.restore(self.base, self.payload, recipe, self.output)
        self.archive(self.base, 'v0.5.11')
        with self.payload.open('r+b') as stream:
            stream.write(b'X')
        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
            incremental.restore(self.base, self.payload, recipe, self.output)
        self.payload.write_bytes(b'')
        with self.assertRaisesRegex(ValueError, 'Incorrect delta size'):
            incremental.restore(self.base, self.payload, recipe, self.output)
        self.assertFalse(self.output.exists())

    def test_package_preserves_deployment_files_and_only_exposes_upgrade(self):
        def offline(version, image):
            files = package.bundle(version, 'a'*40, incremental.sha(image))
            path = self.root/(version+'.zip')
            with zipfile.ZipFile(path, 'w') as archive:
                for name, data in files.items():
                    archive.writestr('release/'+name, data)
                archive.write(image,'release/runtime/images.tar')
            return path
        old, new = offline('v0.5.11',self.base), offline('v0.5.17',self.target)
        with self.assertRaisesRegex(ValueError, 'older'):
            incremental.build(old, new, self.root)
        patch = incremental.build(new, old, self.root)
        with zipfile.ZipFile(patch) as archive, zipfile.ZipFile(new) as full:
            items = {name.split('/',1)[1]:archive.read(name) for name in archive.namelist()}
            self.assertNotIn('runtime/images.tar', items)
            self.assertNotIn('01-install.bat',items)
            self.assertNotIn('04-start.bat',items)
            for name in ('02-check-upgrade.bat','03-upgrade.bat'):
                self.assertIn(b'incremental.ps1',items[name])
            for name in ('deploy.ps1','upgrade.py','compose.yaml','VERSION','COMMIT','checksums.json'):
                self.assertEqual(items['runtime/'+name],full.read('release/runtime/'+name))
            for name, sha in json.loads(items['runtime/delta-checksums.json']).items():
                self.assertEqual(hashlib.sha256(items['runtime/'+name]).hexdigest(),sha)
