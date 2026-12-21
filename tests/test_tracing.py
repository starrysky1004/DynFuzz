"""Exercise the optional profiler with long valid basic-block names."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(sys.platform == 'linux' and shutil.which('cc'), 'requires a Linux C compiler')
class TracingTests(unittest.TestCase):
    def test_long_names_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            source = work / 'subject.c'
            source.write_text('''#include <string.h>
extern void llvm_profiling_call(const char *);
int main(void) {
  char name[8193];
  memset(name, 'a', sizeof(name) - 1);
  name[sizeof(name) - 1] = 0;
  llvm_profiling_call(name);
  llvm_profiling_call(name);
  return 0;
}
''')
            binary = work / 'subject'
            compiled = subprocess.run(['cc', '-O1', '-g', '-DDYNFUZZ_TRACING=1',
                                       '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                                       str(ROOT / 'instrument/dynfuzz-runtime.o.c'), str(source),
                                       '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            environment = os.environ.copy()
            environment['DYNFUZZ_PROFILER_FILE'] = str(work / 'trace.txt')
            result = subprocess.run([str(binary)], env=environment, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('[BB]: ' + 'a' * 8192, (work / 'trace.txt').read_text())


if __name__ == '__main__':
    unittest.main()
