import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from scripts.windows import package
from scripts.windows import reuse_rc3


class OfflinePackage(unittest.TestCase):
    version = 'v0.4.20-rc.6'
    revision = 'a' * 40

    def test_pin_before_import_and_verify_before_stop(self):
        script = (package.ROOT/'scripts/windows/deploy.ps1').read_text().split('function Update-Site {')[1]
        self.assertLess(script.index('image tag $item.Image'), script.index('Import-Images'))
        self.assertLess(script.index('image inspect'), script.index('stop --timeout'))
        self.assertIn('image tag $images[$tag] $tag', script)

    def test_entries_and_hashes(self):
        files = package.bundle(self.version, self.revision, '0' * 64)
        for name, action in package.LAUNCHERS.items():
            script = files[name].decode('ascii')
            self.assertIn('-Action ' + action + '\r\n', script)
            self.assertNotIn('__ACTION__', script)
        from xml.etree import ElementTree
        config = ElementTree.fromstring(files["windows-login/iis/Web.config"])
        self.assertEqual(config.find("./system.web/authentication").get("mode"), "Windows")
        self.assertIn(b"/integrations/windows/sync", files["windows-login/Sync-Academy.ps1"])
        self.assertIn(b"LogonUserIdentity", files["windows-login/iis/Login.ashx"])
        self.assertIn(b"windows-login.json", files["windows-login/README.md"])
        online = files['runtime/05-online-update.bat']
        self.assertEqual(files['05-online-update.bat'], online)
        self.assertIn(b'.\\online.ps1"', online)
        self.assertNotIn(b'__ACTION__', online)
        self.assertTrue(files['runtime/online.ps1'].startswith(b'\xef\xbb\xbf'))
        self.assertEqual(files['runtime/online_update.py'], (package.ROOT/'service/online_update.py').read_bytes())
        self.assertEqual(files['04-start.bat'], files['runtime/04-start.bat'])
        for name in ('06-backup.bat', '07-verify-backup.bat', '08-restore.bat', '09-resume.bat'):
            self.assertEqual(files[name], files['runtime/' + name])
        recovery = files['runtime/recovery.ps1'].decode('utf-8-sig')
        self.assertIn('--single-transaction', recovery)
        self.assertLess(recovery.index('pg_restore'), recovery.index('[IO.Directory]::Move'))
        self.assertLess(recovery.index("Test-Path -LiteralPath 'data'"), recovery.index('Import-Images'))
        self.assertTrue(files['runtime/deploy.ps1'].startswith(b'\xef\xbb\xbf'))
        self.assertNotIn(b'\r', files['runtime/rotate.sh'])
        self.assertEqual(files['runtime/VERSION'].decode().strip(), self.version)
        self.assertEqual(files['runtime/COMMIT'].decode().strip(), self.revision)
        self.assertFalse(any({'.env','data','.secrets','.git'} & set(Path(k).parts) for k in files))
        sums = json.loads(files['runtime/checksums.json'])
        self.assertEqual(sums.pop('images.tar'), '0'*64)
        for name, checksum in sums.items():
            self.assertEqual(hashlib.sha256(files['runtime/'+name]).hexdigest(),checksum)

    def test_reject_wrong_cached_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'wrong.tar'
            source.write_bytes(b'wrong content')
            with self.assertRaisesRegex(ValueError, 'verified'):
                reuse_rc3.checked_source(source,source.parent)

    def test_archive_must_match_revision_and_platform(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'images.tar'
            for arch in ('amd64','arm64'):
                with tarfile.open(path, 'w') as t:
                    def add(name, data):
                        info = tarfile.TarInfo(name)
                        info.size = len(data)
                        t.addfile(info,io.BytesIO(data))
                    labels = {'org.opencontainers.image.version':self.version,
                              'org.opencontainers.image.revision':self.revision}
                    add('config',json.dumps(dict(os='linux',architecture=arch,
                                                 config=dict(Labels=labels))).encode())
                    add('layer',b'data')
                    add('manifest.json',json.dumps([dict(Config='config',Layers=['layer'],
                        RepoTags=[k]) for k in [*package.images(self.version),package.PG]]).encode())
                if arch == 'amd64':
                    package.verify_archive(path,self.version,self.revision)
                    with self.assertRaisesRegex(ValueError, 'Stale'):
                        package.verify_archive(path,self.version,'b'*40)
                else:
                    with self.assertRaisesRegex(ValueError, 'amd64'):
                        package.verify_archive(path,self.version,self.revision)
