"""Online backup jobs and recovery from an independent file copy."""
import base64
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from cryptography.fernet import Fernet
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'service'))
import backup_jobs as jobs
import ding_notices
import model
import recovery as dr


class Recovery(unittest.TestCase):
    version = 'v0.5.23'
    asset = 'cb2adfb9-91da-428e-82e0-c6160fa0304e'
    point = '1798617889-613f5e4eb375'
    admin = dict(id='ops', role=model.SUPER, name='管理员')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.site = self.home/'copy'
        self.root, self.base = self.site/'data', self.site/'backup'
        self.stage = self.home/'stage'
        self.stage.mkdir()
        self.media = self.root/'media'/self.asset
        dr.write(self.media, b'asset')
        self.dump = self.home/'source.dump'
        self.dump.write_bytes(b'PGDMP-private-data' * 60000)
        dr.write(self.root/'.secrets/windows-sync', b'test-only-sync-secret')
        dr.write(self.root/'windows-login.json', b'{"enabled":false}')
        dr.write(self.root/'.secrets/postgres', b'old-password')

    def publish(self, point=None):
        files = dr.inventory(self.root, [(self.asset, 5, None)], {})
        dr.publish(self.base, point or self.point, self.version, self.dump,
                   files, dr.capture_config(self.root))
        return point or self.point

    def verify(self):
        dr.verify(self.base, self.root, self.point)

    def test_new_host(self):
        for name in dr.KEYS:
            dr.write(self.root/name, ('sample-' + name).encode())
        old_key = Fernet.generate_key()
        dr.write(self.root/'.secrets/recovery.key', old_key)
        with patch.dict(os.environ, {'DINGTALK_APP_SECRET': 'fixture-secret', 'NOT_CONFIG': 'private'}):
            self.publish()
        parts = dr.archive_files(self.base, self.point)
        self.assertEqual(parts['database'].read_bytes(), self.dump.read_bytes())
        credentials = json.loads(parts['secrets'].read_bytes())
        self.assertEqual(set(credentials), {*dr.KEYS, 'environment'})
        for path in parts.values():
            self.assertEqual(path.stat().st_mode & 0o077, 0)
            raw = path.read_bytes()
            for forbidden in (old_key, base64.b64encode(old_key), b'old-password', base64.b64encode(b'old-password')):
                self.assertNotIn(forbidden, raw)
        import shutil
        shutil.rmtree(self.root/'.secrets')
        (self.root/'windows-login.json').unlink()
        self.verify()
        dr.prepare(self.site, self.point, self.stage, self.version)
        self.assertEqual((self.stage/'database.dump').read_bytes(), self.dump.read_bytes())
        restored = self.stage/'data'
        self.assertEqual((restored/'.recovery-hold').read_text(), self.point)
        self.assertEqual((restored/'media'/self.asset).read_bytes(), b'asset')
        self.assertFalse((restored/'.secrets/recovery.key').exists())
        self.assertEqual(json.loads((restored/'windows-login.json').read_bytes()), {'enabled': False})
        for name in dr.KEYS:
            self.assertEqual((restored/name).read_bytes(), ('sample-' + name).encode())
        self.assertEqual(len((restored/'.secrets/postgres').read_text().strip()), 64)
        env = json.loads((self.stage/'environment.json').read_text())
        self.assertNotIn('NOT_CONFIG', env)
        self.assertEqual(env['DINGTALK_APP_SECRET'], 'fixture-secret')
        with self.assertRaisesRegex(dr.RecoveryError, '必须为空'):
            dr.prepare(self.site, self.point, self.stage, self.version)

    def test_corrupt_manifest_and_wrong_version(self):
        self.publish()
        path = dr.archive_files(self.base, self.point)['manifest']
        header = json.loads(path.read_bytes())
        self.assertEqual(header['version'], self.version)
        dr.write(path, dr.encode(dict(header, version='v0.5.21')))
        with self.assertRaises(dr.RecoveryError):
            self.verify()
        dr.write(path, dr.encode(header))
        with self.assertRaisesRegex(dr.RecoveryError, '相同版本'):
            dr.prepare(self.site, self.point, self.stage, 'v0.5.21')

    def test_tampering_and_missing_files(self):
        self.publish()
        for path in [*dr.archive_files(self.base, self.point).values(), self.media]:
            original = path.read_bytes()
            path.write_bytes(bytes([original[0] ^ 1]) + original[1:])
            with self.assertRaises(dr.RecoveryError):
                self.verify()
            path.write_bytes(original)
        self.media.unlink()
        with self.assertRaisesRegex(dr.RecoveryError, '课件'):
            self.verify()
        with self.assertRaises(dr.RecoveryError):
            dr.archive_files(self.base, '../test')

    def test_rendered_and_symlink(self):
        rendered = self.root/'rendered'/self.asset
        dr.write(rendered/'page-1.jpg', b'one')
        entries = [(self.asset, 5, dict(status='ready', kind='slides', pages=2))]
        with self.assertRaisesRegex(dr.RecoveryError, '缺页'):
            dr.inventory(self.root, entries, {})
        dr.write(rendered/'page-2.jpg', b'two')
        self.assertEqual(len(dr.inventory(self.root, entries, {})), 3)
        self.media.unlink()
        self.media.symlink_to(self.dump)
        with self.assertRaisesRegex(dr.RecoveryError, '符号链接'):
            dr.inventory(self.root, entries, {})

    def test_retention_never_prunes_broken_repository(self):
        points = [self.publish(f'179861789{i}-613f5e4eb375') for i in range(3)]
        damaged = dr.archive_files(self.base, points[1])['config']
        old = damaged.read_bytes()
        damaged.unlink()
        self.assertEqual(len(jobs.history(self.base, keep=2)), 3)
        damaged.write_bytes(old)
        rows = jobs.history(self.base, keep=2)
        self.assertEqual([r['id'] for r in rows], points[:0:-1])
        self.assertFalse(any(p.exists() for p in dr.archive_files(self.base, points[0]).values()))
        self.assertTrue(self.media.exists())

    def test_incomplete_write_is_never_visible(self):
        with patch.object(dr, 'write', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.publish()
        self.assertFalse(any(p.is_file() for p in self.base.rglob('*')))
        self.assertEqual(jobs.history(self.base), [])

    def legacy_point(self):
        """Small synthetic v0.5.22 fixture, independent of the new writer."""
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        paths = dr.archive_files(self.base, self.point, legacy=True)
        key_path = self.root/'.secrets/recovery.key'
        key = Fernet.generate_key()
        dr.write(key_path, key)
        seal = Fernet(key)
        nonce, db_key = os.urandom(12), AESGCM.generate_key(bit_length=256)
        encrypted = AESGCM(db_key).encrypt(nonce, self.dump.read_bytes(), self.point.encode())
        dr.write(paths['database'], nonce + encrypted[:-16])
        dr.write(paths['config'], seal.encrypt(b'{}'))
        dr.write(paths['secrets'], seal.encrypt(b'{"environment":{}}'))
        meta = dict(format=1, version='v0.5.22', completed=1798617890, point=self.point,
                    files={}, key=db_key.hex(), tag=encrypted[-16:].hex(),
                    parts={k: dr.fingerprint(v) for k, v in paths.items() if k != 'manifest'})
        dr.write(paths['manifest'], dr.encode(dict(version='v0.5.22', sealed=seal.encrypt(dr.encode(meta)).decode())))
        return key_path, paths

    def test_legacy_read_only_with_original_key(self):
        key_path, paths = self.legacy_point()
        before = dr.fingerprint(paths['database'])
        with self.assertRaises(dr.LegacyKeyError):
            self.verify()
        wrong = self.home/'wrong'
        dr.write(wrong, Fernet.generate_key())
        with self.assertRaises(dr.LegacyKeyError):
            dr.verify(self.base, self.root, self.point, key_path=wrong)
        dr.prepare(self.site, self.point, self.stage, 'v0.5.22', key_path=key_path)
        self.assertEqual((self.stage/'database.dump').read_bytes(), self.dump.read_bytes())
        self.assertEqual(before, dr.fingerprint(paths['database']))

    def test_mixed_history_without_legacy_key(self):
        key_path, old = self.legacy_point()
        key_path.unlink()
        points = [self.publish(f'179861789{i}-613f5e4eb375') for i in range(3)]
        rows = jobs.history(self.base, key_path=key_path, keep=2)
        self.assertEqual([r['id'] for r in rows], [points[2], points[1], self.point])
        self.assertTrue(rows[-1]['keyRequired'])
        self.assertFalse(rows[0]['encrypted'])
        self.assertTrue(all(p.is_file() for p in old.values()))
        dr.verify(self.base, self.root, points[2], key_path=key_path)
        self.assertFalse(key_path.exists())

    def test_first_run_after_upgrade_respects_disabled_schedule(self):
        with jobs.control(self.root) as state:
            state['settings']['enabled'] = False
        with patch.object(jobs, 'create') as process:
            jobs.tick(self.root, self.base, self.home, self.version, startup=True)
            process.assert_not_called()
        self.assertFalse((self.root/'.secrets/recovery.key').exists())

    def run_tick(self):
        jobs.tick(self.root, self.base, self.home, self.version)

    @patch('backup_jobs.audit')
    def test_scheduler_and_separate_confirmation(self, audit):
        with patch.object(jobs, 'create', side_effect=lambda *_: self.publish()) as process:
            self.run_tick()
            self.run_tick()
            process.assert_called_once()
        def request(action):
            jobs.command(self.root, None, self.admin, dict(action=action, point=self.point))
        request('verify')
        with self.assertRaises(model.Problem):
            request('backup')
        self.run_tick()
        status = jobs.status(self.root)
        self.assertEqual(status['verified']['point'], self.point)
        self.assertNotIn('offsite', status)
        request('confirm')
        self.assertEqual(jobs.status(self.root)['offsite']['point'], self.point)
        self.media.unlink()
        request('verify')
        with self.assertLogs(jobs.LOG, level='ERROR'):
            self.run_tick()
        self.assertNotIn('verified', jobs.status(self.root))
        self.assertIn('课件', jobs.status(self.root)['error']['message'])
        self.assertTrue(audit.called)

    def test_access_settings_offline_and_alert(self):
        with self.assertRaises(model.Problem) as error:
            jobs.command(self.root, None, {'role': model.LEARNER}, dict(action='backup'))
        self.assertEqual(error.exception.status, 403)
        with self.assertRaises(model.Problem) as error:
            jobs.command(self.root, None, self.admin, dict(action='backup'))
        self.assertEqual(error.exception.status, 503)
        with self.assertRaises(model.Problem):
            jobs.command(self.root, None, self.admin, dict(jobs.DEFAULT, action='settings', keep=1))
        with patch('backup_jobs.audit'), patch.object(ding_notices, 'settings', return_value=None):
            with self.assertRaisesRegex(model.Problem, '钉钉'):
                jobs.command(self.root, None, self.admin, dict(jobs.DEFAULT, action='settings', alert=True))
            jobs.command(self.root, None, self.admin, dict(jobs.DEFAULT, action='settings', enabled=False))
            with patch.object(jobs, 'create') as process:
                self.run_tick()
                process.assert_not_called()

    def test_failure_status_has_no_secret_and_notification_type_is_supported(self):
        with jobs.control(self.root) as state:
            state['recipient'] = 'ops'
        with patch.object(jobs, 'create', side_effect=OSError('secret')), patch.object(jobs, 'alert') as alert:
            with self.assertLogs(jobs.LOG, level='ERROR'):
                self.run_tick()
            alert.assert_called_once()
        self.assertNotIn('secret', repr(jobs.status(self.root)))
        db = Mock()
        db.execute.return_value = [dict(person='ops', kind='backup', title='备份失败', state='pending', created=time.time())]
        with patch.object(ding_notices, 'settings', return_value=None):
            self.assertEqual(ding_notices.status(db)['rows'][0]['kind'], '备份异常')
