"""The Vue build stays inside dist/ and the server only serves those assets."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "service"))
from server import BOOT_MARKER, PUBLIC, built_frontend_asset


class FrontendShell(unittest.TestCase):
    def test_index_keeps_boot_marker_and_legacy_scripts(self):
        html = (PUBLIC / "index.html").read_text(encoding="utf-8")
        self.assertIn(BOOT_MARKER, html)
        self.assertIn('src="vue-bridge.js"', html)
        self.assertIn('src="art.js"', html)
        self.assertIn("/assets/index-", html)
        self.assertIn('href="/style.css"', html)

    def test_built_javascript_is_served_and_traversal_is_not(self):
        bundles = list((PUBLIC / "assets").glob("index-*.js"))
        self.assertTrue(bundles, "frontend build did not emit a script bundle")
        asset = built_frontend_asset("/assets/" + bundles[0].name)
        self.assertIsNotNone(asset)
        self.assertEqual(asset[1], "text/javascript; charset=utf-8")
        self.assertTrue(asset[0].is_relative_to(PUBLIC.resolve()))
        self.assertIsNone(built_frontend_asset("/assets/../service/server.py"))
        self.assertIsNone(built_frontend_asset("/style.css"))
        self.assertIsNone(built_frontend_asset("/assets/cloud.webm"))
