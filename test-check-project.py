"""Structural checker regressions: python3 -B test-check-project.py."""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
CHECK = HERE / "check-project.py"
checker = runpy.run_path(str(CHECK))


class CheckProjectTest(unittest.TestCase):
    def facts(self, principles, goals, evidence):
        return {"principles": principles, "goals": goals, "evidence": evidence}

    def test_repository_facts_pass(self):
        result = subprocess.run([sys.executable, "-B", str(CHECK), str(HERE)],
                                capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_inline_code_span_with_declared_id_still_counts(self):
        errors = checker["check_texts"](self.facts(
            "## P-01 Integrity\nUse `P-01` in reviews.\n",
            "## G-01 Fast safe update\n",
            "Applies `P-01` and `G-01`.\n",
        ))
        self.assertEqual([], errors)

    def test_inline_code_span_with_unknown_id_is_detected(self):
        errors = checker["check_texts"](self.facts(
            "## P-01 Integrity\n",
            "## G-01 Fast safe update\n",
            "P-01 G-01 `see P-99`\n",
        ))
        self.assertTrue(any("unknown reference P-99" in error for error in errors), errors)

    def test_inline_code_without_ids_is_ignored(self):
        scanned = checker["content_text"]("Keep `print(value)` and mention P-01.\n")
        self.assertNotIn("print", scanned)
        self.assertIn("P-01", scanned)

    def test_fenced_code_ids_are_ignored(self):
        errors = checker["check_texts"](self.facts(
            "## P-01 Integrity\n```\nP-99\n```\n",
            "## G-01 Fast safe update\n",
            "P-01 G-01\n",
        ))
        self.assertEqual([], errors)

    def test_cli_reports_unknown_inline_id(self):
        with tempfile.TemporaryDirectory(prefix="pace-check-") as temp:
            root = Path(temp)
            (root / "PRINCIPLES.md").write_text("## P-01 Integrity\n")
            (root / "GOALS.md").write_text("## G-01 Fast safe update\n")
            (root / "EVIDENCE.md").write_text("P-01 G-01 `see G-99`\n")
            result = subprocess.run([sys.executable, "-B", str(CHECK), str(root)],
                                    capture_output=True, text=True)
            self.assertEqual(1, result.returncode, result.stdout + result.stderr)
            self.assertIn("unknown reference G-99", result.stderr)


if __name__ == "__main__":
    unittest.main()
