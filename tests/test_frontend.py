"""Offline archive checks; no model calls or generated target executions."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'extras/seed-generation'


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ArchiveTests(unittest.TestCase):
    def test_comment_blanking_preserves_lines_and_strings(self):
        scanner = load_module('source_scanner', ARCHIVE / 'scripts/search_funcs.py')
        source = '/* first\nsecond */\nputs("http://example/*text*/"); // comment\n'
        output = scanner.remove_comments(source)
        self.assertEqual(output.count('\n'), source.count('\n'))
        self.assertIn('"http://example/*text*/"', output)
        self.assertEqual(len(output), len(source))

    def test_bundled_configuration_works_outside_archive_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / 'subject.c').write_text('int main(void) { return 0; }\n')
            result = subprocess.run([sys.executable, str(ARCHIVE / 'scripts/search_funcs.py'),
                                     '-d', str(work)], cwd=work, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('input_funcs', json.loads((work / 'json/func.json').read_text()))

    def test_build_commands_are_argument_lists_without_shell(self):
        sdk = types.ModuleType('anthropic')
        sdk.Anthropic = lambda: self.fail('A model client must not be created by offline checks')
        with patch.dict(sys.modules, {'anthropic': sdk}):
            frontend = load_module('archived_frontend', ARCHIVE / 'main.py')
        with tempfile.TemporaryDirectory(prefix='dynfuzz archive ') as directory:
            work = Path(directory)
            (work / 'src').mkdir()
            (work / 'src/subject.c').write_text('int main(void) { return 0; }')
            (work / 'BBtargets.txt').write_text('subject.c:1 100\n')
            def run(command, **options):
                self.assertIsInstance(command, list)
                self.assertFalse(options.get('shell', False))
                (work / 'obj/tmp/distance.cfg.txt').write_text('subject.c:1,0,0,0\n')
                (work / 'obj/program with space-instr').write_bytes(b'')
                return subprocess.CompletedProcess(command, 0, '', '')
            with patch.object(frontend.os, 'environ', {'DYNFUZZ': str(work / 'toolchain with space')}), \
                 patch.object(frontend, 'extract_source_and_target_from_build_sh', return_value=('subject.c', 'program with space')), \
                 patch.object(frontend.subprocess, 'run', side_effect=run) as invoked:
                self.assertIsNotNone(frontend.compile_with_dynfuzz(str(work)))
                self.assertEqual(invoked.call_count, 3)


if __name__ == '__main__':
    unittest.main()
