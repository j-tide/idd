"""System appearance at the HTTP boundary and before the first browser paint."""

from functools import partial
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import unittest
from unittest.mock import patch
from urllib.request import urlopen

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import board_ui
import local_http
import preview_ui


class TestAppearance(unittest.TestCase):
    def test_only_a_local_mac_supplies_a_native_appearance(self):
        with patch.object(local_http.subprocess, "run") as read:
            with patch.object(sys, "platform", "linux"):
                self.assertIsNone(local_http.system_appearance("127.0.0.1"))
            with patch.object(sys, "platform", "darwin"):
                self.assertIsNone(local_http.system_appearance("192.0.2.10"))
                read.assert_not_called()
                for code, stdout, stderr, expected in (
                    (0, b"Dark\n", b"", "dark"),
                    (1, b"", b"The domain/default pair ... does not exist", "light"),
                    (1, b"", b"Could not find key 'AppleInterfaceStyle'", "light"),
                    (1, b"", b"Could not access preferences", None),
                ):
                    with self.subTest(code=code, stdout=stdout, stderr=stderr):
                        read.return_value = subprocess.CompletedProcess([], code, stdout, stderr)
                        self.assertEqual(local_http.system_appearance("::1"), expected)
                read.side_effect = subprocess.TimeoutExpired("defaults", 1)
                self.assertIsNone(local_http.system_appearance("127.0.0.1"))

    def check_page(self, handler, key, *, preview=False):
        with local_http.LocalHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{server.server_port}"
            try:
                for native in ("light", "dark", None):
                    reader = patch.object(local_http, "system_appearance", return_value=native)
                    with self.subTest(key=key, native=native), reader as read:
                        with urlopen(url, timeout=3) as response:
                            html = response.read().decode()
                        head = html.split("<style>", 1)[0]
                        self.assertIn(f'data-preference-key="{key}" data-system-theme="{native or ""}"', head)
                        self.assertIn("const iddAppearance", head)
                        if preview:
                            self.assertIn('data-legacy-preview-key="idd_preview_theme"', head)
                            self.assertIn("<title>Preview __IDD_SYSTEM_THEME__</title>", head)
                        self.assertNotRegex(head, r'<html[^>]*data-theme="dark"')
                        with urlopen(url + "/api/appearance", timeout=6) as response:
                            if native is None:
                                self.assertEqual(response.status, 204)
                            else:
                                self.assertEqual(response.headers.get_content_type(), "text/event-stream")
                                self.assertEqual(response.readline(), f"data: {native}\n".encode())
                                self.assertEqual(response.readline(), b"\n")
                                if native == "light":
                                    read.return_value = "dark"
                                    self.assertEqual(response.readline(), b"data: dark\n")
            finally:
                server.shutdown()
                thread.join()

    def test_board_serves_theme_before_css_and_can_refresh_it(self):
        handler = partial(
            board_ui.BoardRequestHandler, cache=None, root=None,
            global_mode=True, local_only=True, version="test",
        )
        self.check_page(handler, "idd_board_theme")

    def test_preview_serves_theme_without_rewriting_the_user_title(self):
        registry = preview_ui.PreviewRegistry(
            [str(SCRIPTS / "web" / "preview.html")], title="Preview __IDD_SYSTEM_THEME__",
        )
        handler = partial(preview_ui.PreviewRequestHandler, registry=registry, version="test")
        self.check_page(handler, "idd_preview_appearance", preview=True)

    @unittest.skipUnless(shutil.which("node"), "requires Node to execute the page bootstrap")
    def test_browser_appearance(self):
        script = re.search(r'<script id="idd-appearance"[^>]*>(.*?)</script>', board_ui.BOARD_HTML, re.S)
        self.assertIsNotNone(script)
        result = subprocess.run(
            ["node", str(Path(__file__).with_name("appearance.cjs"))],
            input=script.group(1), text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
