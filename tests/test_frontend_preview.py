"""The migration bundle shares the existing session and serves only its public assets."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'service'))
import server
from model import Problem


class FrontendPreview(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.public = Path(directory.name)
        self.addCleanup(patch.stopall)
        patch.object(server, 'PUBLIC', self.public).start()
        self.current_user = patch.object(server, 'user_for', return_value={'must_change_password': False}).start()
        (self.public / 'next/assets').mkdir(parents=True)
        (self.public / 'next/index.html').write_text('<div id="app"></div>')
        (self.public / 'next/assets/index-abc.js').write_text('export {}')

    def request(self, path):
        return server.routes(None, {'PATH_INFO': path, 'REQUEST_METHOD': 'GET'})

    def test_backup_status_requires_super_admin(self):
        self.current_user.return_value = dict(must_change_password=False, role='培训管理员')
        with self.assertRaises(Problem) as error:
            self.request('/api/backups')
        self.assertEqual(error.exception.status, 403)

    def test_preview_and_asset_use_authenticated_session(self):
        status, headers, body = self.request('/next/')
        self.assertEqual(status, 200)
        self.assertIn(b'id="app"', b''.join(body))
        status, headers, body = self.request('/next/assets/index-abc.js')
        self.assertEqual(status, 200)
        self.assertEqual(dict(headers)['Content-Type'], 'text/javascript; charset=utf-8')
        self.assertEqual(b''.join(body), b'export {}')
        self.current_user.return_value = None
        for path in ('/next/', '/next/assets/index-abc.js'):
            status, headers, _ = self.request(path)
            self.assertEqual(status, 303)
            self.assertEqual(dict(headers)['Location'], '/login')

    def test_preview_respects_password_change(self):
        self.current_user.return_value = {'must_change_password': True}
        status, headers, _ = self.request('/next/')
        self.assertEqual(status, 303)
        self.assertEqual(dict(headers)['Location'], '/change-password')

    def test_unbuilt_preview_and_disallowed_paths(self):
        (self.public / 'next/index.html').unlink()
        for path in ('/next/', '/next/assets/../index.html', '/next/assets/.secret', '/next/assets/missing.js'):
            with self.subTest(path=path), self.assertRaises(Problem) as error:
                self.request(path)
            self.assertEqual(error.exception.status, 404)

    def test_preview_cache_busts_shared_stylesheet_and_art(self):
        (self.public / 'next/index.html').write_text('<link rel="stylesheet" href="/style.css"><script src="/art.js"></script><div id="app"></div>')
        (self.public / 'style.css').write_text('body{}')
        (self.public / 'art.js').write_text('window.paintArt=()=>{}')
        status, _, body = self.request('/next/')
        self.assertEqual(status, 200)
        html = b''.join(body).decode('utf-8')
        self.assertRegex(html, r'href="/style\.css\?v=\d+"')
        self.assertRegex(html, r'src="/art\.js\?v=\d+"')

    def test_root_serves_vue_when_built_and_legacy_rollback(self):
        (self.public / 'index.html').write_text('<link rel="stylesheet" href="style.css"><script src="art.js"></script>')
        (self.public / 'style.css').write_text('body{}')
        with patch.object(server, 'site_snapshot', return_value={'user': {}, 'state': {}}), \
             patch.object(server, 'request_origin', return_value=''):
            status, _, body = self.request('/')
            self.assertEqual(status, 200)
            self.assertIn(b'id="app"', b''.join(body))

            status, headers, _ = self.request('/legacy/')
            self.assertEqual(status, 303)
            self.assertEqual(dict(headers)['Location'], '/legacy')

            status, _, body = self.request('/legacy')
            self.assertEqual(status, 200)
            self.assertIn(b'window.academyServer=', b''.join(body))

            (self.public / 'next/index.html').unlink()
            status, _, body = self.request('/')
            self.assertEqual(status, 200)
            self.assertIn(b'window.academyServer=', b''.join(body))
