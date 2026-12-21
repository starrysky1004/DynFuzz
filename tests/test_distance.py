"""Regression tests for target ordering and the four-column distance contract."""
import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CALCULATOR = ROOT / "distance/distance_calculator/distance.py"


class DistanceTests(unittest.TestCase):
    def calculate(self, cfg=False, native=False):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            graph = work / ("cfg.entry.dot" if cfg else "callgraph.dot")
            if cfg:
                graph.write_text('digraph "CFG for entry" { label="CFG for entry"; a [label="{subject.c:1:}"]; b [label="{subject.c:5:}"]; a -> b; }')
                (work / "targets").write_text("# preserve missing target slot\nmissing.c:9 10\nsubject.c:5 100\n")
                (work / "names").write_text("subject.c:1\nsubject.c:5\n")
                (work / "cg").write_text("goal,1,0,0\n")
                (work / "calls").write_text("")
            else:
                graph.write_text('digraph "Call graph" { label="Call graph"; a [label="{entry}"]; b [label="{goal}"]; a -> b; }')
                (work / "targets").write_text("goal 100\n")
                (work / "names").write_text("entry\ngoal\nmissing\n")
            command = [str(ROOT / "distance/distance_calculator/distance.bin")] if native else [sys.executable, str(CALCULATOR)]
            command += ["-d", str(graph), "-t", str(work / "targets"), "-n", str(work / "names"), "-o", str(work / "out")]
            if cfg:
                command += ["-c", str(work / "cg"), "-s", str(work / "calls")]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            with (work / "out").open(encoding="utf-8") as source:
                rows = list(csv.reader(source))
            self.assertTrue(rows)
            self.assertTrue(all(len(row) == 4 for row in rows))
            return {row[0]: (float(row[1]), int(row[2]), float(row[3])) for row in rows}

    def test_callgraph_distance_and_unreachable_name(self):
        rows = self.calculate()
        self.assertEqual(rows, {"entry": (2.0, 0, 1.0), "goal": (1.0, 0, 0.0)})

    def test_cfg_retains_target_indices(self):
        rows = self.calculate(cfg=True)
        self.assertEqual(rows, {"subject.c:1": (2.0, 1, 1.0), "subject.c:5": (0.0, 1, 0.0)})

    @unittest.skipUnless((ROOT / "distance/distance_calculator/distance.bin").exists(), "native calculator is not built")
    def test_native_roundtrip_and_target_order(self):
        self.assertEqual(self.calculate(native=True), self.calculate())
        self.assertEqual(self.calculate(cfg=True, native=True), self.calculate(cfg=True))


if __name__ == "__main__":
    unittest.main()
