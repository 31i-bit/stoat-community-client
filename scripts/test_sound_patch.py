"""Regression tests for the downloadable sound patch (no external dependencies)."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PATCH = Path(__file__).resolve().parents[1] / "tools" / "patch-sounds.py"
EVENTS = ("mute", "unmute", "deafen", "undeafen", "userJoinVoice",
          "userLeaveVoice", "streamStart", "streamEnd")
NAMES = ("mute", "unmute", "deafen", "undeafen", "joined", "left", "start", "end")


class SoundPatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.script = self.root / PATCH.name
        shutil.copyfile(PATCH, self.script)
        sounds = self.root / "sounds"
        sounds.mkdir()
        for name in NAMES:
            (sounds / (name + ".wav")).touch()
        self.web = self.root / "frontend"
        (self.web / "assets").mkdir(parents=True)
        self.bundle = self.web / "assets/index-Test.js"
        self.worker = self.web / "serviceWorker.js"
        (self.web / "index.html").write_text(
            '<script type="module" src="/assets/index-Test.js"></script>', encoding="utf-8")
        self.bundle.write_text("switch(x){" + "".join(
            f'case"{e}":{{this.node=new Audio(E$e);break}}' for e in EVENTS
        ) + 'case"message":{this.node=new Audio(original);break}}', encoding="utf-8")
        self.worker.write_text(
            '[{"revision":null,"url":"assets/index-Test.js"},'
            '{"revision":null,"url":"assets/other.js"}]', encoding="utf-8")

    def patch(self):
        return subprocess.run([sys.executable, str(self.script), str(self.web)],
                              capture_output=True, text=True)

    def test_patch_and_repeat(self):
        original = self.bundle.read_bytes()
        initial_worker = self.worker.read_bytes()
        result = self.patch()
        self.assertEqual(result.returncode, 0, result.stderr)
        code = self.bundle.read_text()
        for event, name in zip(EVENTS, NAMES):
            self.assertIn(f'case"{event}":{{this.node=new Audio("/sounds/{name}.wav");break}}', code)
        self.assertIn('new Audio(original)', code)
        self.assertIn(hashlib.sha256(self.bundle.read_bytes()).hexdigest(), self.worker.read_text())
        self.assertIn('{"revision":null,"url":"assets/other.js"}', self.worker.read_text())
        self.assertEqual(self.bundle.with_name("index-Test.js.before-sound-patch").read_bytes(), original)
        self.assertEqual(self.worker.with_name("serviceWorker.js.before-sound-patch.index-Test.js").read_bytes(), initial_worker)
        mtimes = (self.bundle.stat().st_mtime_ns, self.worker.stat().st_mtime_ns)
        self.assertEqual(self.patch().returncode, 0)
        self.assertEqual(mtimes, (self.bundle.stat().st_mtime_ns, self.worker.stat().st_mtime_ns))

    def test_changed_bundle_rejected(self):
        self.bundle.write_text('switch(x){}')
        initial = self.bundle.read_bytes(), self.worker.read_bytes()
        self.assertNotEqual(self.patch().returncode, 0)
        self.assertEqual(initial, (self.bundle.read_bytes(), self.worker.read_bytes()))

    def test_missing_revision_rejected(self):
        self.worker.write_text('[]')
        initial = self.bundle.read_bytes(), self.worker.read_bytes()
        self.assertNotEqual(self.patch().returncode, 0)
        self.assertEqual(initial, (self.bundle.read_bytes(), self.worker.read_bytes()))

    def test_missing_sound_rejected(self):
        (self.root / "sounds/start.wav").unlink()
        initial = self.bundle.read_bytes(), self.worker.read_bytes()
        self.assertNotEqual(self.patch().returncode, 0)
        self.assertEqual(initial, (self.bundle.read_bytes(), self.worker.read_bytes()))


if __name__ == "__main__":
    unittest.main()
