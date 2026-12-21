#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LLVM_BINDIR="$("${LLVM_CONFIG:-llvm-config-11}" --bindir)"
export PATH="$LLVM_BINDIR:$PATH"
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
mkdir "$WORK/metadata"
awk '/EXAMPLE_TARGET/ {print "worker.c:" NR " 100"}' "$ROOT/examples/multifile/worker.c" > "$WORK/metadata/BBtargets.txt"
cmake -S "$ROOT/examples/multifile" -B "$WORK/extract" \
  -DCMAKE_C_COMPILER="$ROOT/instrument/dynfuzz-clang" \
  -DDYNFUZZ_TARGETS="$WORK/metadata/BBtargets.txt" -DDYNFUZZ_METADATA="$WORK/metadata"
cmake --build "$WORK/extract" -j2
python3 "$ROOT/distance/gen_distance_fast.py" "$WORK/extract" "$WORK/metadata" toy --python-only
cmake -S "$ROOT/examples/multifile" -B "$WORK/instrumented" \
  -DCMAKE_C_COMPILER="$ROOT/instrument/dynfuzz-clang" -DDYNFUZZ_DISTANCE="$WORK/metadata/distance.cfg.txt"
cmake --build "$WORK/instrumented" -j2
printf A > "$WORK/input"
"$ROOT/afl-2.57b/afl-showmap" -m none -q -o "$WORK/map" -- "$WORK/instrumented/toy" "$WORK/input"
test -s "$WORK/map"
test -s "$WORK/metadata/distance.cfg.txt"
echo "Parallel multi-file CMake extraction, distance build, and coverage passed."
