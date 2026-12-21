#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export LLVM_CONFIG="${LLVM_CONFIG:-llvm-config-11}"
command -v "$LLVM_CONFIG" >/dev/null || { echo "Install LLVM 11 development tools or set LLVM_CONFIG." >&2; exit 1; }
VERSION="$($LLVM_CONFIG --version)"
[[ "$VERSION" == 11.* ]] || { echo "DynFuzz requires LLVM 11; found $VERSION." >&2; exit 1; }
export PATH="$($LLVM_CONFIG --bindir):$PATH"
JOBS="${JOBS:-2}"
make -C "$ROOT/afl-2.57b" -j"$JOBS" CC=clang
make -C "$ROOT/instrument" -j"$JOBS" CC=clang CXX=clang++ LLVM_CONFIG="$LLVM_CONFIG"
cmake -S "$ROOT/distance/distance_calculator" -B "$ROOT/build/distance" -DCMAKE_BUILD_TYPE=Release
cmake --build "$ROOT/build/distance" -j"$JOBS"
cp "$ROOT/build/distance/distance.bin" "$ROOT/distance/distance_calculator/distance.bin"
echo "DynFuzz build complete. Run ./tests/smoke.sh to verify the pipeline."
