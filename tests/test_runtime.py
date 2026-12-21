"""Runtime state, CLI duration, file-descriptor, and compiler metadata regressions."""
import shutil
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(sys.platform == 'linux' and shutil.which('cc'), 'requires Linux C compiler')
class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.work.cleanup)
        cls.binary = Path(cls.work.name) / 'runtime-unit'
        result = subprocess.run(['cc', '-O1', '-DDYNFUZZ_IMPL=1', str(ROOT / 'tests/runtime_unit.c'),
                                 '-o', str(cls.binary), '-lm', '-ldl'], capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)

    def run_case(self, *arguments):
        result = subprocess.run([str(self.binary), *arguments], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout.strip()

    def test_cooling_seconds_preserve_subminute_values(self):
        for value, seconds in [('30s', 30), ('1s', 1), ('2', 120), ('2m', 120), ('1h', 3600), ('1d', 86400)]:
            with self.subTest(value=value):
                self.assertEqual(self.run_case('cooling', value), str(seconds))
        for value in ['0m', '-1', '30ss', '1.5s', '18446744073709551615d']:
            result = subprocess.run([str(self.binary), 'cooling', value], capture_output=True)
            self.assertNotEqual(result.returncode, 0, value)

    def test_factors_stagnation_decoy_and_synthetic_hit_attribution(self):
        self.run_case('weights')

    def test_thousand_target_logs_with_sixty_four_descriptors(self):
        with tempfile.TemporaryDirectory() as directory:
            self.run_case('logs', directory)
            self.assertEqual(len(list((Path(directory) / 'weight_plot').glob('*.csv'))), 1000)


@unittest.skipUnless(sys.platform == 'linux' and (ROOT / 'instrument/dynfuzz-clang').exists(),
                     'requires built LLVM instrumentation')
class InstrumentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        llvm_config = os.environ.get('LLVM_CONFIG', 'llvm-config-11')
        bindir = subprocess.check_output([llvm_config, '--bindir'], text=True).strip()
        cls.environment = os.environ.copy()
        cls.environment['PATH'] = bindir + os.pathsep + cls.environment.get('PATH', '')

    def test_version_probe_does_not_link_runtime_object(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            compiler = work / 'compiler'
            captured = work / 'arguments.json'
            compiler.write_text('#!/usr/bin/env python3\nimport json, os, sys\nwith open(os.environ["CAPTURE_ARGUMENTS"], "w") as stream: json.dump(sys.argv[1:], stream)\n')
            compiler.chmod(0o755)
            environment = self.environment.copy()
            environment.update(AFL_CC=str(compiler), CAPTURE_ARGUMENTS=str(captured))
            result = subprocess.run([str(ROOT / 'instrument/dynfuzz-clang'), '-v'],
                                    env=environment, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            arguments = json.loads(captured.read_text())
            self.assertIn('-v', arguments)
            self.assertFalse(any(value.endswith('dynfuzz-runtime.o') for value in arguments))

    def test_missing_and_invalid_target_inputs_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            source = work / 'subject.c'
            source.write_text('int main(void) { return 0; }\n')
            target = work / 'targets'
            command = [str(ROOT / 'instrument/dynfuzz-clang'), '-g', '-O0', '-c', str(source),
                       '-targets=' + str(target), '-outdir=' + str(work), '-o', str(work / 'subject.o')]
            result = subprocess.run(command, env=self.environment, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Cannot open target file', result.stdout + result.stderr)
            for text in ['', 'subject.c:1 0', 'subject.c:1 bad', 'subject.c:1 100\nsubject.c:1 20']:
                target.write_text(text)
                result = subprocess.run(command, env=self.environment, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0, text)
            target.write_text('# comment\nsubject.c:1\t 100 # priority\n')
            result = subprocess.run(command, env=self.environment, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('main 100', (work / 'Ftargets.txt').read_text())


if __name__ == '__main__':
    unittest.main()
