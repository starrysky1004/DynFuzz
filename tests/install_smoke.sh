#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LLVM_BINDIR="$("${LLVM_CONFIG:-llvm-config-11}" --bindir)"
export PATH="$LLVM_BINDIR:$PATH"
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
make -C "$ROOT" install PREFIX="$WORK/prefix"
"$WORK/prefix/bin/dynfuzz-distance" --help >/dev/null
env -u DYNFUZZ "$WORK/prefix/bin/dynfuzz-clang" -g -O0 "$ROOT/tests/subject.c" -o "$WORK/subject"
printf A > "$WORK/input"
"$WORK/prefix/bin/afl-showmap" -m none -q -o "$WORK/map" -- "$WORK/subject" "$WORK/input"
test -s "$WORK/map"
echo "Installed wrapper, runtime, distance entry point, and coverage utility passed."
