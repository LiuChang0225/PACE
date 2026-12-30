"""Small regression tests: python3 -B test-init-project.py (POSIX/macOS)."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
INIT = HERE / "init-project.py"
CHECK = HERE / "check-project.py"


@unittest.skipUnless(sys.platform != "win32", "POSIX initializer")
class BootstrapTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="pace-init-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.project = self.root / "new"
        self.project.mkdir()

    def run_init(self, path=None, result=0, goal="Review accurate requirements", principle="Preserve original documents"):
        run = subprocess.run(
            [sys.executable, "-B", str(INIT), str(path or self.project),
             "--principle", principle, "--goal", goal],
            capture_output=True, text=True,
        )
        self.assertEqual(result, run.returncode, run.stdout + run.stderr)
        return run.stdout + run.stderr

    def snapshot(self):
        return {p.name: (p.read_bytes(), p.stat().st_ino, p.stat().st_mtime_ns)
                for p in self.project.iterdir() if p.is_file() and not p.is_symlink()}

    def test_new_and_repeat(self):
        self.run_init()
        before = self.snapshot()
        self.assertEqual(set(before), {"AGENTS.md", "PRINCIPLES.md", "GOALS.md", "EVIDENCE.md"})
        self.assertIn(b"not measured", before["GOALS.md"][0])
        self.assertIn(b"inconclusive", before["EVIDENCE.md"][0])
        result = subprocess.run([sys.executable, "-B", str(CHECK), str(self.project)],
                                capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.run_init()
        self.assertEqual(before, self.snapshot())
        self.assertIn("differ", self.run_init(result=1, goal="Another goal"))
        self.assertEqual(before, self.snapshot())

    def test_existing_entry(self):
        (self.project / "AGENTS.md").write_text("existing project rules")
        before = self.snapshot()["AGENTS.md"]
        self.assertIn("was not changed", self.run_init())
        self.assertEqual(before, self.snapshot()["AGENTS.md"])

    def test_partial_matching_and_conflict(self):
        self.run_init()
        before = self.snapshot()
        (self.project / "GOALS.md").unlink()
        self.run_init()
        self.assertEqual(before["GOALS.md"][0], self.snapshot()["GOALS.md"][0])
        self.assertEqual(before["PRINCIPLES.md"], self.snapshot()["PRINCIPLES.md"])
        (self.project / "EVIDENCE.md").unlink()
        (self.project / "PRINCIPLES.md").write_text("existing unrelated facts")
        now = self.snapshot()
        self.assertIn("differ", self.run_init(result=1))
        self.assertEqual(now, self.snapshot())

    def test_unknown_reference_preflight_no_writes(self):
        for i,(principle,goal) in enumerate([
            ("Preserve original P-99 requirements", "Review accurate requirements"),
            ("Preserve original documents", "Accept G-99 only"),
        ]):
            with self.subTest(principle=principle,goal=goal):
                self.project=self.root/f"unknown-{i}"
                self.project.mkdir()
                self.assertIn("unknown reference", self.run_init(
                    result=1, principle=principle, goal=goal))
                self.assertEqual([], list(self.project.iterdir()))
        self.project=self.root/"prior-entry"
        self.project.mkdir()
        entry=self.project/"AGENTS.md"
        entry.write_text("prior project entry")
        before=self.snapshot()
        self.run_init(result=1, principle="Preserve P-99")
        self.assertEqual(before,self.snapshot())

    def test_unicode_line_boundaries_rejected_before_writes(self):
        for i,separator in enumerate(("\u2028","\u2029","\u0085","\x0b","\x0c","\x1c","\x1d","\x1e","\r","\n")):
            with self.subTest(separator=repr(separator)):
                self.project=self.root/f"separator-{i}"
                self.project.mkdir()
                self.run_init(result=2,principle="Original"+separator+"## P-01 · Duplicate")
                self.assertEqual([],list(self.project.iterdir()))
        self.project=self.root/"goal-separator"
        self.project.mkdir()
        self.run_init(result=2,goal="Original\u2028## G-01 · Duplicate")
        self.assertEqual([],list(self.project.iterdir()))

    def test_legitimate_declared_references(self):
        self.run_init(principle="Refer to G-01, preserve original documents",
                      goal="Measure outcome using P-01 and G-01")
        result=subprocess.run([sys.executable,"-B",str(CHECK),str(self.project)],
                              capture_output=True,text=True)
        self.assertEqual(0,result.returncode,result.stdout+result.stderr)

    def test_symlink_and_missing_path(self):
        target = self.root / "target"
        target.write_text("keep")
        (self.project / "GOALS.md").symlink_to(target)
        self.assertIn("not a regular file", self.run_init(result=1))
        self.assertEqual("keep", target.read_text())
        self.assertEqual(["GOALS.md"], [p.name for p in self.project.iterdir()])
        link = self.root / "alias"
        link.symlink_to(self.project, target_is_directory=True)
        self.assertIn("symlink", self.run_init(link, result=1))
        self.assertIn("realpath", self.run_init(link, result=1))
        self.run_init(link / "child", result=1)
        self.run_init(self.root / "absent", result=1)
        self.assertFalse((self.root / "absent").exists())
        self.assertIn("must not contain", self.run_init(self.project / ".." / "new", result=1))
        self.assertEqual("keep", target.read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
