#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LLVM_BINDIR="$("${LLVM_CONFIG:-llvm-config-11}" --bindir)"
export PATH="$LLVM_BINDIR:$PATH"
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
make -C "$ROOT/instrument" clean all DYNFUZZ_TRACING=1 CC=clang CXX=clang++ LLVM_CONFIG="${LLVM_CONFIG:-llvm-config-11}"
mkdir "$WORK/metadata"
awk '/TARGET_ALPHA/ {print "subject.c:" NR " 100"}' "$ROOT/tests/subject.c" > "$WORK/targets"
"$ROOT/instrument/dynfuzz-clang" -g -O0 -targets="$WORK/targets" -outdir="$WORK/metadata" "$ROOT/tests/subject.c" -o "$WORK/subject"
DYNFUZZ_PROFILER_FILE="$WORK/trace" "$WORK/subject" </dev/null
grep -q '^\[BB\]:' "$WORK/trace"
echo "LLVM 11 tracing pass, runtime, and benign subject passed."
