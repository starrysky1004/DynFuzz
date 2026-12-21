#!/usr/bin/env bash
# Install the already-built core while retaining the wrapper/runtime layout.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PREFIX="${1:-/usr/local}"
DESTDIR="${2:-}"
[[ "$PREFIX" == /* && ( -z "$DESTDIR" || "$DESTDIR" == /* ) ]] || {
  echo "PREFIX and nonempty DESTDIR must be absolute paths." >&2; exit 1;
}
LIB="$DESTDIR$PREFIX/libexec/dynfuzz"
BIN="$DESTDIR$PREFIX/bin"
for FILE in afl-2.57b/dynfuzz afl-2.57b/afl-showmap afl-2.57b/afl-tmin afl-2.57b/afl-analyze \
            instrument/dynfuzz-clang instrument/dynfuzz-clang++ instrument/dynfuzz-pass.so \
            instrument/dynfuzz-runtime.o distance/distance_calculator/distance.bin; do
  [[ -f "$ROOT/$FILE" ]] || { echo "Missing $FILE; run ./build.sh first." >&2; exit 1; }
done
mkdir -p "$BIN" "$LIB/afl-2.57b/docs" "$LIB/instrument" "$LIB/distance/distance_calculator"
install -m 644 "$ROOT/LICENSE" "$ROOT/NOTICE" "$ROOT/README.md" "$ROOT/requirements.txt" "$LIB/"
install -m 644 "$ROOT/afl-2.57b/docs/README" "$LIB/afl-2.57b/docs/README"
for FILE in dynfuzz afl-showmap afl-tmin afl-analyze; do
  install -m 755 "$ROOT/afl-2.57b/$FILE" "$LIB/afl-2.57b/$FILE"
  ln -sfn "../libexec/dynfuzz/afl-2.57b/$FILE" "$BIN/$FILE"
done
for FILE in dynfuzz-clang dynfuzz-clang++ dynfuzz-pass.so dynfuzz-runtime.o; do
  install -m 755 "$ROOT/instrument/$FILE" "$LIB/instrument/$FILE"
done
for FILE in dynfuzz-runtime-32.o dynfuzz-runtime-64.o; do
  if [[ -f "$ROOT/instrument/$FILE" ]]; then
    install -m 644 "$ROOT/instrument/$FILE" "$LIB/instrument/$FILE"
  fi
done
for FILE in dynfuzz-clang dynfuzz-clang++; do
  ln -sfn "../libexec/dynfuzz/instrument/$FILE" "$BIN/$FILE"
done
install -m 644 "$ROOT/distance/gen_distance_fast.py" "$LIB/distance/"
install -m 644 "$ROOT/distance/distance_calculator/distance.py" "$LIB/distance/distance_calculator/"
install -m 755 "$ROOT/distance/distance_calculator/distance.bin" "$LIB/distance/distance_calculator/"
install -m 755 "$ROOT/distance/gen_distance_orig.sh" "$LIB/distance/"
install -m 755 "$ROOT/scripts/dynfuzz-distance" "$BIN/dynfuzz-distance"
echo "Installed DynFuzz under $DESTDIR$PREFIX. Add $PREFIX/bin to PATH and install requirements.txt in your Python environment."
