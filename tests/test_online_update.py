import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'service'))
import online_update as updater
import server


class OnlineUpdate(unittest.TestCase):
    def setUp(self):
        self.data = dict(tag_name='v0.5.20', draft=False, prerelease=False, assets=[])
        self.bodies = {}
        self.package('offline')
        self.package('incremental')
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name)
        self.addCleanup(patch.stopall)
        patch.object(updater, '_cached', None).start()
        self.fetch = patch.object(updater, 'fetch', side_effect=self.response).start()

    def response(self, url, *args):
        return io.BytesIO(json.dumps(self.data).encode() if url == updater.LATEST else self.bodies[url])

    def package(self, kind, extra=None):
        stem = 'zhixu-academy-v0.5.20-windows-' + kind
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w') as z:
            files = ['deploy.ps1', 'checksums.json', 'upgrade.py', 'compose.yaml']
            files += ['images.tar'] if kind == 'offline' else ['incremental.ps1', 'images.delta', 'delta.json']
            z.writestr(stem+'/runtime/VERSION', 'v0.5.20\n')
            for name in files + ([extra] if extra else []):
                z.writestr(stem+'/runtime/'+name, b'test')
        body = output.getvalue()
        checksum = hashlib.sha256(body).hexdigest() + '  ' + stem + '.zip\n'
        for suffix, value in [('.zip', body), ('.SHA256.txt', checksum.encode())]:
            url = updater.RELEASES + '/download/v0.5.20/' + stem + suffix
            self.bodies[url] = value
            self.data['assets'].append(dict(name=stem+suffix, state='uploaded', size=len(value),
                digest='sha256:'+hashlib.sha256(value).hexdigest(), browser_download_url=url))

    def test_version_order_cache_and_no_downgrade(self):
        self.assertEqual(updater.discover('v0.5.9')['recommended'], 'offline')
        self.assertEqual(updater.discover('v0.5.19')['recommended'], 'incremental')
        for tag in ['v0.5.20', 'v0.5.21']:
            result = updater.discover(tag)
            self.assertFalse(result['available'])
            with self.assertRaises(ValueError):
                updater.stage(result, 'offline', self.work)
        self.fetch.assert_called_once_with(updater.LATEST)

    def test_missing_incremental_and_untrusted_releases(self):
        self.data['assets'].pop()
        self.assertNotIn('incremental', updater.parse_release(self.data)['packages'])
        for field, value in [('draft', True), ('prerelease', True), ('tag_name', 'v0.5.21-rc.1')]:
            with self.assertRaises(ValueError):
                updater.parse_release(dict(self.data, **{field: value}))
        self.data['assets'][0]['browser_download_url'] = 'http://localhost'
        with self.assertRaises(ValueError):
            updater.parse_release(self.data)
        with self.assertRaises(ValueError):
            updater.GitHubRedirect().redirect_request(None, None, 302, '', {}, 'https://example.org')

    def test_valid_packages(self):
        info = updater.discover('v0.5.19')
        for kind in ('incremental', 'offline'):
            dest = self.work/kind
            dest.mkdir()
            updater.stage(info, kind, dest)
            self.assertTrue((dest/kind/'deploy.ps1').is_file())
            self.assertFalse((dest/'release.zip').exists())

    def test_corrupt_download_not_activated(self):
        info = updater.discover('v0.5.19')
        self.bodies[info['packages']['offline']['url']] += b'x'
        with self.assertRaises(ValueError):
            updater.stage(info, 'offline', self.work)
        self.assertFalse((self.work/'offline').exists())

    def test_metadata_and_checksum_must_agree(self):
        self.data['assets'][0]['digest'] = 'sha256:' + '0'*64
        with self.assertRaisesRegex(ValueError, '校验文件'):
            updater.stage(updater.discover('v0.5.19'), 'offline', self.work)
        self.assertFalse((self.work/'release.zip').exists())

    def test_zip_escape(self):
        self.data['assets'].clear()
        self.package('offline', '../escape')
        with self.assertRaises(ValueError):
            updater.stage(updater.discover('v0.5.19'), 'offline', self.work)
        self.assertFalse((self.work/'escape').exists())

    def test_super_admin_only(self):
        env = {'PATH_INFO': '/api/system-update', 'REQUEST_METHOD': 'GET'}
        with patch.object(server, 'user_for', return_value=None) as user:
            for account, expected in [(None, 401), (dict(role='普通用户', must_change_password=False), 403)]:
                user.return_value = account
                with self.assertRaises(server.Problem) as error:
                    server.routes(None, env)
                self.assertEqual(error.exception.status, expected)
            self.fetch.assert_not_called()
            user.return_value = dict(role='超级管理员', must_change_password=False)
            with patch.object(server, 'SITE_VERSION', 'v0.5.19'):
                self.assertEqual(server.routes(None, env)[0], 200)
                updater._cached = None
                self.fetch.side_effect = TimeoutError()
                self.assertEqual(server.routes(None, env)[0], 503)
