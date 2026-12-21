#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export DYNFUZZ="$ROOT"
LLVM_BINDIR="$("${LLVM_CONFIG:-llvm-config-11}" --bindir)"
export PATH="$LLVM_BINDIR:$PATH"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/dynfuzz smoke.XXXXXX")"
cleanup() {
  STATUS=$?
  if [[ $STATUS != 0 ]]; then
    find "$WORK" -maxdepth 3 -name '*.log' -exec tail -n 50 {} \;
  fi
  rm -rf -- "$WORK"
}
trap cleanup EXIT
mkdir -p "$WORK/metadata" "$WORK/in"
printf A > "$WORK/in/a"
printf B > "$WORK/in/b"
cp "$ROOT/tests/subject.c" "$WORK/subject.c"
awk '/TARGET_ALPHA/ {print "subject.c:" NR " 100"} /TARGET_BETA/ {print "subject.c:" NR " 60"} /TARGET_MAIN_LOW/ {print "subject.c:" NR " 20"} /TARGET_MAIN_HIGH/ {print "subject.c:" NR " 100"}' "$WORK/subject.c" > "$WORK/metadata/BBtargets.txt"
cd "$WORK"
"$ROOT/instrument/dynfuzz-clang" -g -O0 -targets="$WORK/metadata/BBtargets.txt" -outdir="$WORK/metadata" -flto -fuse-ld=gold -Wl,-plugin-opt=save-temps subject.c -o subject
case "${DYNFUZZ_SMOKE_BACKEND:-python}" in
  python) python3 "$ROOT/distance/gen_distance_fast.py" . metadata subject --python-only ;;
  native) "$ROOT/distance/gen_distance_orig.sh" . metadata subject ;;
  *) echo "DYNFUZZ_SMOKE_BACKEND must be python or native." >&2; exit 1 ;;
esac
test -s "$WORK/metadata/distance.cfg.txt"
grep -q "^main 100$" "$WORK/metadata/Ftargets.txt"
"$ROOT/instrument/dynfuzz-clang" -g -O0 -distance="$WORK/metadata/distance.cfg.txt" subject.c -o subject-instr
"$ROOT/afl-2.57b/afl-showmap" -m none -o "$WORK/map" -- "$WORK/subject-instr" "$WORK/in/a"
test -s "$WORK/map"
set +e
DYNFUZZ_BBTARGETS="$WORK/metadata/BBtargets.txt" AFL_NO_UI=1 AFL_NO_AFFINITY=1 AFL_SKIP_CPUFREQ=1 AFL_I_DONT_CARE_ABOUT_MISSING_CRASHES=1 timeout -s INT 10s "$ROOT/afl-2.57b/dynfuzz" -m none -d -i "$WORK/in" -o "$WORK/out" -- "$WORK/subject-instr" @@ > "$WORK/run.log" 2>&1
STATUS=$?
set -e
if [[ $STATUS != 0 && $STATUS != 124 ]]; then cat "$WORK/run.log"; exit "$STATUS"; fi
test -s "$WORK/out/fuzzer_stats"
grep -q 'loaded=4 enabled=1' "$WORK/out/dynamic_weight_debug.log"
if grep -qi aflgo "$WORK/run.log"; then echo "Unexpected upstream branding in runtime output" >&2; exit 1; fi
python3 "$ROOT/tests/check_smoke.py" "$WORK"
echo "DynFuzz smoke test passed: preprocessing, distance calculation, instrumentation, coverage, and dynamic target loading."
