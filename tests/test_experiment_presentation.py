"""Catch stale public tables, README counts, and mislabeled figure artifacts."""
import csv
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless((ROOT / 'experiments/manifest.json').is_file(), 'dataset omitted from core-only distribution')
class ExperimentPresentationTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.copy = Path(self.work.name) / 'experiments'
        shutil.copytree(ROOT / 'experiments', self.copy, ignore=shutil.ignore_patterns('__pycache__'))

    def assert_rejected(self, message):
        result = subprocess.run([sys.executable, str(self.copy / 'scripts/validate.py')],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(message, result.stdout + result.stderr)

    def test_wrong_endpoint_cannot_pass_raw_data_checks(self):
        path = self.copy / 'summary.csv'
        with path.open(encoding='utf-8', newline='') as stream:
            reader = csv.DictReader(stream)
            fields = reader.fieldnames
            rows = list(reader)
        rows[0]['paths_total'] = str(int(rows[0]['paths_total']) + 1)
        with path.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        self.assert_rejected('endpoint summary.csv')

    def test_wrong_readme_inventory_is_rejected(self):
        path = self.copy / 'README.md'
        text, changed = re.subn(r'(\d+) files, ([\d,]+) rows;',
                               lambda match: str(int(match[1]) + 1) + ' files, ' + match[2] + ' rows;',
                               path.read_text(encoding='utf-8'))
        self.assertEqual(changed, 1)
        path.write_text(text, encoding='utf-8')
        self.assert_rejected('README data inventory')

    def test_relabeling_crash_counter_is_rejected(self):
        path = self.copy / 'figures/crash-counters.svg'
        text = path.read_text(encoding='utf-8')
        self.assertIn('Recorded AFL crash counter', text)
        path.write_text(text.replace('Recorded AFL crash counter', 'Confirmed vulnerability count'), encoding='utf-8')
        self.assert_rejected('Figure checksum mismatch')


if __name__ == '__main__':
    unittest.main()
