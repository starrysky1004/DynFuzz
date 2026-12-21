"""Assert functional properties of the benign smoke-test run."""
import csv
import sys
from pathlib import Path

work = Path(sys.argv[1])
rows = list(csv.reader((work / "metadata/distance.cfg.txt").open()))
assert rows and all(len(row) == 4 for row in rows)
assert {0, 1}.issubset({int(row[2]) for row in rows})
assert any(float(row[3]) == 0 for row in rows)
stats = {key.strip(): value.strip() for key, value in
         (line.split(":", 1) for line in (work / "out/fuzzer_stats").read_text().splitlines() if ":" in line)}
assert int(stats["execs_done"].strip()) > 0
assert int(stats["unique_crashes"].strip()) == 0
