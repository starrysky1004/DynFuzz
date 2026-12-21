#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[[ "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]] || {
  echo "DynFuzz's supported build requires Linux x86-64." >&2; exit 1;
}
export LLVM_CONFIG="${LLVM_CONFIG:-llvm-config-11}"
command -v "$LLVM_CONFIG" >/dev/null || { echo "Install LLVM 11 development tools or set LLVM_CONFIG." >&2; exit 1; }
VERSION="$("$LLVM_CONFIG" --version)"
[[ "$VERSION" == 11.* ]] || { echo "DynFuzz requires LLVM 11; found $VERSION." >&2; exit 1; }
LLVM_BINDIR="$("$LLVM_CONFIG" --bindir)"
export PATH="$LLVM_BINDIR:$PATH"
JOBS="${JOBS:-2}"
[[ "$JOBS" =~ ^[1-9][0-9]*$ ]] || { echo "JOBS must be a positive integer." >&2; exit 1; }
for TOOL in make cmake clang clang++ opt python3; do
  command -v "$TOOL" >/dev/null || { echo "Missing required tool: $TOOL" >&2; exit 1; }
done
for TOOL in clang clang++; do
  "$TOOL" --version | grep -q 'clang version 11\.' || {
    echo "Use LLVM 11 clang and clang++ from the LLVM_CONFIG toolchain." >&2; exit 1;
  }
done
python3 - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("Use Python 3.10 or newer.")
try:
    import networkx
    import pydot
except ImportError as error:
    raise SystemExit("Install the Python dependencies with: python3 -m pip install -r requirements.txt") from error
PY
make -C "$ROOT/afl-2.57b" -j"$JOBS" CC=clang
make -C "$ROOT/instrument" -j"$JOBS" CC=clang CXX=clang++ LLVM_CONFIG="$LLVM_CONFIG"
cmake -S "$ROOT/distance/distance_calculator" -B "$ROOT/build/distance" -DCMAKE_BUILD_TYPE=Release
cmake --build "$ROOT/build/distance" -j"$JOBS"
cp "$ROOT/build/distance/distance.bin" "$ROOT/distance/distance_calculator/distance.bin"
echo "DynFuzz build complete. Run ./tests/smoke.sh to verify the pipeline."
