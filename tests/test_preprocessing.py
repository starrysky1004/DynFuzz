"""Regression checks for preprocessing paths, failures, and directed graph edits."""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

import networkx as nx

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('preprocessing', ROOT / 'distance/gen_distance_fast.py')
PREPROCESSING = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PREPROCESSING)


class PreprocessingTests(unittest.TestCase):
    def test_metadata_normalization_preserves_bbtarget_order(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            original = 'b.c:2 70\na.c:1 100\n'
            (folder / 'BBtargets.txt').write_text(original)
            for name in ['BBnames.txt', 'BBcalls.txt', 'Fnames.txt']:
                (folder / name).write_text('b\na\nb\n')
            (folder / 'Ftargets.txt').write_text('entry 20\nentry 100\nother 70\n')
            PREPROCESSING.normalize_metadata(folder)
            self.assertEqual((folder / 'Ftargets.txt').read_text(), 'entry 100\nother 70\n')
            self.assertEqual((folder / 'BBnames.txt').read_text(), 'a\nb\n')
            self.assertEqual((folder / 'BBtargets.txt').read_text(), original)

    def test_cfg_membership_uses_complete_function_name(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            cfg = folder / 'cfg.foo.dot'
            cfg.write_text('digraph "CFG for foo" { a; }')
            args = SimpleNamespace(temporary_directory=folder, python_only=True)
            with patch.object(PREPROCESSING, 'exec_distance_prog') as calculate:
                self.assertIsNone(PREPROCESSING.calculate_cfg_distance(args, cfg, {'foobar'}))
                calculate.assert_not_called()

    def test_completed_resume_does_not_recalculate_or_require_old_graphs(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / 'dot-files').mkdir()
            (folder / 'subject.0.0.preopt.bc').write_bytes(b'')
            for name in ['BBtargets.txt', 'BBnames.txt', 'BBcalls.txt', 'Ftargets.txt', 'Fnames.txt']:
                (folder / name).write_text('')
            state = folder / 'state-fast'
            state.write_text('3\n')
            output = folder / 'distance.cfg.txt'
            output.write_text('input.c:1,1,0,0\n')
            result = subprocess.run([sys.executable, str(ROOT / 'distance/gen_distance_fast.py'),
                                     str(folder), str(folder), '--python-only'],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse(state.exists())
            self.assertEqual(output.read_text(), 'input.c:1,1,0,0\n')

    def test_directory_arguments_are_absolute(self):
        self.assertEqual(PREPROCESSING.is_path_to_dir('.'), Path.cwd().resolve())

    def test_cleanup_handles_spaces_and_preserves_directed_dot(self):
        with tempfile.TemporaryDirectory(prefix='dynfuzz graph ') as directory:
            graph = Path(directory) / 'cfg.entry.dot'
            graph.write_text('digraph "CFG for entry" {\na [label="{input.c:1:}"];\nb;\na:p -> b;\na:p -> b;\n}\n', encoding='utf-8')
            PREPROCESSING.dd_cleanup(graph)
            text = graph.read_text(encoding='utf-8')
            self.assertEqual(text.count('a -> b;'), 1)
            parsed = nx.drawing.nx_pydot.read_dot(graph)
            self.assertTrue(parsed.has_edge('a', 'b'))
            self.assertFalse(parsed.has_edge('b', 'a'))

    def test_python_backend_uses_running_interpreter_and_logs_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / 'step.log'
            result = subprocess.CompletedProcess(['calculator'], 2, b'progress\n', b'bad graph\n')
            with patch.object(PREPROCESSING.subprocess, 'run', return_value=result) as run:
                with self.assertRaises(subprocess.CalledProcessError):
                    PREPROCESSING.exec_distance_prog('graph', 'targets', 'out', 'names',
                                                     py_version=True, log_p=log)
            self.assertEqual(run.call_args.args[0][:2], [sys.executable, PREPROCESSING.DIST_PY])
            self.assertIn('progress', log.read_text())
            self.assertIn('bad graph', log.read_text())

    def test_merge_excludes_stale_results_and_rejects_empty_output(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            fresh = folder / 'entry.distances.txt'
            fresh.write_text('input.c:1,1,0,0\n', encoding='utf-8')
            (folder / 'stale.distances.txt').write_text('stale.c:1,1,9,0\n')
            output = folder / 'distance.cfg.txt'
            PREPROCESSING.merge_distance_files([fresh], output)
            self.assertEqual(output.read_text(), fresh.read_text())
            with self.assertRaisesRegex(ValueError, 'No reachable target'):
                PREPROCESSING.merge_distance_files([], output)
            self.assertEqual(output.read_text(), fresh.read_text())

    def test_callgraph_no_targets_cannot_reuse_old_output(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            old = folder / 'callgraph.distance.txt'
            old.write_text('old_target,1,0,0\n')
            args = SimpleNamespace(temporary_directory=folder, python_only=True)
            with patch.object(PREPROCESSING, 'STEP', 1), patch.object(PREPROCESSING, 'exec_distance_prog'):
                with self.assertRaises(SystemExit):
                    PREPROCESSING.calculate_callgraph_distance(args)
            self.assertFalse(old.exists())
            self.assertIn('No call-graph distances', (folder / 'step1.log').read_text())

    def test_dotted_function_names_are_not_truncated(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            cfg = folder / 'cfg.function.part.dot'
            cfg.write_text('digraph "CFG for function.part" { a; }')
            args = SimpleNamespace(temporary_directory=folder, python_only=True)
            def calculator(_dot, _targets, output, *_args, **_kwargs):
                output.write_text('input.c:1,1,0,0\n')
            with patch.object(PREPROCESSING, 'exec_distance_prog', side_effect=calculator):
                output = PREPROCESSING.calculate_cfg_distance(args, cfg, {'function.part'})
            self.assertEqual(output.name, 'function.part.distances.txt')

    def test_add_edges_applies_every_line_without_losing_direction(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            graph = folder / 'callgraph.dot'
            graph.write_text('digraph "Call graph" { a [label="{one}"]; b [label="{two}"]; c [label="{three}"]; a -> b; }')
            edges = folder / 'edges.txt'
            edges.write_text('# additions\n\none -> three\ntwo -> three\n')
            subprocess.run([sys.executable, str(ROOT / 'distance/add_edges.py'),
                            '-d', str(graph), '-e', str(edges)], check=True, capture_output=True)
            parsed = nx.drawing.nx_pydot.read_dot(graph)
            self.assertTrue(parsed.has_edge('a', 'b'))
            self.assertTrue(parsed.has_edge('a', 'c'))
            self.assertTrue(parsed.has_edge('b', 'c'))
            self.assertFalse(parsed.has_edge('c', 'a'))


if __name__ == '__main__':
    unittest.main()
