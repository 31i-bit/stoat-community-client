import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools/login/patch-login.py"
HTML = '<html><head><title>Stoat</title><script src="/assets/app.js"></script></head><body></body></html>'

class LoginPatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "scripts").mkdir()
        self.script = self.root / "scripts/patch-login.py"
        shutil.copyfile(SCRIPT, self.script)
        self.target = self.root / "web-custom"
        self.custom = self.target / "assets/custom"
        self.custom.mkdir(parents=True)
        for name in ("custom.css", "custom.js", "logo.jpg"):
            (self.custom / name).touch()
        (self.target / "assets/app.js").touch()
        self.index = self.target / "index.html"
        self.index.write_text(HTML)
        self.source = self.root / "upstream.html"
        self.source.write_text(HTML)
        docker = self.root / "docker"
        docker.write_text('#!/bin/sh\ncat "$LOGIN_TEST_SOURCE"\n')
        docker.chmod(0o755)
        self.env = dict(os.environ, PATH=str(self.root)+os.pathsep+os.environ['PATH'],
                        LOGIN_TEST_SOURCE=str(self.source))

    def apply(self, *args):
        return subprocess.run(["python3", str(self.script), *args], env=self.env,
                              capture_output=True, text=True)

    def test_check_is_read_only(self):
        self.assertEqual(self.apply("--check").returncode, 0)
        self.assertEqual(self.index.read_text(), HTML)
        self.assertFalse((self.target / "index.html.before-login-patch").exists())

    def test_apply_backup_title_and_repeat(self):
        self.assertEqual(self.apply("--title", "A & B <C>").returncode, 0)
        patched = self.index.read_text()
        self.assertIn("<title>A &amp; B &lt;C&gt;</title>", patched)
        self.assertEqual(patched.count("/assets/custom/custom.css"), 1)
        self.assertEqual(patched.count("/assets/custom/custom.js"), 1)
        self.assertEqual(self.apply("--title", "A & B <C>").returncode, 0)
        self.assertEqual(self.index.read_text(), patched)
        self.assertEqual((self.target / "index.html.before-login-patch").read_text(), HTML)

    def test_missing_asset_aborts(self):
        (self.custom / "logo.jpg").unlink()
        self.assertNotEqual(self.apply().returncode, 0)
        self.assertEqual(self.index.read_text(), HTML)

    def test_unexpected_structure_aborts(self):
        self.source.write_text(HTML.replace("</head>", ""))
        self.assertNotEqual(self.apply().returncode, 0)
        self.assertEqual(self.index.read_text(), HTML)
