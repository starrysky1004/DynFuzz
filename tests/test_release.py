"""Check the public naming contract and archived frontend configuration."""
import ast
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def test_tracked_text_and_commit_messages_are_english(self):
        if not (ROOT / '.git').exists():
            self.skipTest('Git history checks require a checkout; source archives omit .git')
        chinese = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]')
        tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT)
        for name in tracked.decode('utf-8').split('\0'):
            if not name:
                continue
            try:
                text = (ROOT / name).read_text(encoding='utf-8')
            except UnicodeError:
                continue  # Upstream binary fixtures are not source text.
            self.assertIsNone(chinese.search(text), name)
        messages = subprocess.check_output(['git', 'log', '--all', '--format=%B'], cwd=ROOT).decode('utf-8')
        self.assertIsNone(chinese.search(messages), 'commit messages')

    def test_smoke_checker_accepts_afl_padded_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / "metadata").mkdir()
            (work / "out").mkdir()
            (work / "metadata/distance.cfg.txt").write_text("a,0,0,0\nb,0,1,0\n")
            (work / "out/fuzzer_stats").write_text("execs_done        : 5\nunique_crashes    : 0\n")
            subprocess.run([sys.executable, str(ROOT / "tests/check_smoke.py"), str(work)], check=True)

    def test_core_names(self):
        files = [ROOT / "build.sh", ROOT / "afl-2.57b/afl-fuzz.c", ROOT / "afl-2.57b/config.h"]
        files += [path for path in (ROOT / "instrument").iterdir() if path.suffix in {".c", ".cc"} or path.name == "Makefile"]
        for path in files:
            self.assertNotIn("aflgo", path.read_text(encoding="utf-8").lower(), str(path))

    def test_frontend_uses_environment_credentials(self):
        tree = ast.parse((ROOT / "extras/seed-generation/main.py").read_text(encoding="utf-8"))
        clients = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Anthropic"]
        self.assertEqual(len(clients), 3)
        self.assertTrue(all(not node.args and not node.keywords for node in clients))

    def test_python_sources_parse(self):
        for folder in ["distance", "extras/seed-generation"]:
            for path in (ROOT / folder).rglob("*.py"):
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


if __name__ == "__main__":
    unittest.main()
