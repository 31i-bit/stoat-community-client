import hashlib
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "tools/screenshare"
BUNDLE = "index-test123.js"
HTML = f'<script type="module" src="/assets/{BUNDLE}"></script>'
JS = ('const version="0.19.1";class kr{};const Uc={'
      'h720fps30:new kr(1280,720,3e6,30,"medium"),'
      'h1080fps30:new kr(1920,1080,5e6,30,"medium"),'
      'original:new kr(0,0,0,0,"medium")};class Test{'
      'getEnabledScreenShareQualities(){const o={low:{name:"low",'
      'resolution:Uc.h720fps30.resolution,fullName:"720p 30FPS",'
      'contentHint:"motion",encoding:Uc.h720fps30.encoding}},'
      'l=this.limits().video_resolution;'
      'if((l[0]===0||l[0]>=1920)&&(l[1]===0||l[1]>=1080)){'
      'o.high={name:"high",resolution:Uc.h1080fps30.resolution,'
      'fullName:"1080p 30FPS",contentHint:"motion",'
      'encoding:Uc.h1080fps30.encoding};}return o;}}')
SW = 'const precache=[{"revision":null,"url":"assets/'+BUNDLE+'"}];'

FAKE_DOCKER = """#!/usr/bin/env python3
import os, shutil, subprocess, sys
from pathlib import Path
src = Path(os.environ["SCREEN_TEST_SOURCE"])
args = sys.argv[1:]
if args[:4] == ["compose", "exec", "-T", "web"]:
    cmd = args[4:]
    if cmd[:1] == ["cat"]:
        sys.stdout.buffer.write((src / cmd[1].removeprefix("/app/dist/")).read_bytes())
    elif cmd[:2] == ["node", "-e"]:
        sys.stdout.buffer.write((src / "assets" / Path(cmd[-1]).name).read_bytes())
    elif cmd[:1] == ["node"]:
        sys.exit(subprocess.run(cmd, input=sys.stdin.buffer.read()).returncode)
    else:
        sys.exit(1)
elif args[:2] == ["compose", "cp"]:
    shutil.copytree(src, args[-1], dirs_exist_ok=True)
else:
    sys.exit(1)
"""

@unittest.skipUnless(shutil.which("node"), "JavaScript syntax checker requires Node.js")
class ScreenPatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.scripts = self.root / "scripts"
        shutil.copytree(SOURCE, self.scripts)
        self.source = self.root / "dist"
        (self.source / "assets").mkdir(parents=True)
        (self.source / "index.html").write_text(HTML)
        (self.source / "assets" / BUNDLE).write_text(JS)
        (self.source / "serviceWorker.js").write_text(SW)
        (self.source / "assets" / "other.js").write_text("const other = true;")
        self.target = self.root / "web-custom"
        shutil.copytree(self.source, self.target)
        fake = self.root / "docker"
        fake.write_text(FAKE_DOCKER)
        fake.chmod(0o755)
        self.env = dict(os.environ, PATH=str(self.root)+os.pathsep+os.environ["PATH"],
                        SCREEN_TEST_SOURCE=str(self.source))

    def apply(self, *args):
        return subprocess.run(["python3", str(self.scripts / "patch-screenshare.py"),
                               "v0.19.1", *args], env=self.env, capture_output=True, text=True)

    def test_check_is_read_only(self):
        result = self.apply("--check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.target / "assets" / BUNDLE).read_text(), JS)
        self.assertEqual((self.target / "serviceWorker.js").read_text(), SW)

    def test_apply_profiles_and_service_worker_revision(self):
        result = self.apply()
        self.assertEqual(result.returncode, 0, result.stderr)
        bundle = (self.target / "assets" / BUNDLE).read_bytes()
        for value in (b"1920,1080,8000000,45", b"1920,1080,12000000,60",
                      b"2560,1440,10000000,30", b"1080p 45FPS", b"1080p 60FPS", b"1440p 30FPS"):
            self.assertIn(value, bundle)
        self.assertIn(hashlib.sha256(bundle).hexdigest(),
                      (self.target / "serviceWorker.js").read_text())
        self.assertEqual((self.target / "index.html").read_text(), HTML)

    def test_incompatible_source_is_not_published(self):
        (self.source / "assets" / BUNDLE).write_text(JS.replace("h1080fps30:new", "unexpected:new"))
        self.assertNotEqual(self.apply().returncode, 0)
        self.assertEqual((self.target / "assets" / BUNDLE).read_text(), JS)

    def test_stale_index_aborts(self):
        (self.target / "index.html").write_text("old frontend")
        self.assertNotEqual(self.apply().returncode, 0)

if __name__ == "__main__":
    unittest.main()
