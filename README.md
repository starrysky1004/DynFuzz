# DynFuzz

[![Core build and smoke test](https://github.com/starrysky1004/DynFuzz/actions/workflows/ci.yml/badge.svg)](https://github.com/starrysky1004/DynFuzz/actions/workflows/ci.yml)

DynFuzz is a multi-target directed greybox fuzzer built on [American Fuzzy Lop (AFL)](https://lcamtuf.coredump.cx/afl/) and the directed-fuzzing infrastructure of [AFLGo](https://github.com/aflgo/aflgo). It combines weighted compile-time distances with target-specific execution feedback and adaptive seed-energy scheduling.

The project preserves upstream copyright and license notices. See [NOTICE](NOTICE) and [LICENSE](LICENSE).

Current development version: **0.1.0-dev**. See [CHANGELOG.md](CHANGELOG.md).

## What it provides

- Source-location targets with optional positive integer priorities.
- LLVM instrumentation for edge coverage, aggregate distance, per-target distance observations, and target-location hit flags.
- Weighted call-graph and CFG-anchor distance calculation.
- Runtime success, efficiency, and distance-progress feedback, with reduced energy for triggered, low-priority, or stalled targets.
- AFL-compatible input/output conventions and a `dynfuzz` executable.

This is a research prototype. A target-location hit or nearest-target crash association is not proof of a particular vulnerability. Report confirmed faults separately from fuzzer crash counters. This repository does not claim statistically established superiority over other fuzzers.

## Supported environment

The build targets Linux x86-64 with LLVM/Clang 11 and Python 3.10 or newer. All LLVM components must use the same major version. Native Windows, macOS, newer LLVM pass managers, and ARM builds are not acceptance-tested.

On Ubuntu 22.04:

```sh
sudo apt-get update
sudo apt-get install -y git build-essential clang-11 llvm-11-dev llvm-11-tools binutils-gold cmake libboost-graph-dev libboost-program-options-dev libboost-regex-dev python3-venv
git clone https://github.com/starrysky1004/DynFuzz.git
cd DynFuzz
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
./build.sh
```

The build script uses installed dependencies; it does not install packages, invoke sudo, or change system settings. It checks the platform, LLVM/Clang versions, Python dependencies, and required tools before compiling. Set `LLVM_CONFIG` to an LLVM 11 `llvm-config` path if it is not named `llvm-config-11`. Set `JOBS` to a positive integer to control build parallelism. Keep the virtual environment active for preprocessing and tests.

## Verify the build

```sh
python3 -m unittest discover -s tests -v
./tests/smoke.sh
DYNFUZZ_SMOKE_BACKEND=native ./tests/smoke.sh
```

The smoke test uses a small, non-crashing program. It checks target extraction, graph-distance generation, recompilation, edge coverage, and dynamic target loading during a bounded fuzzing run. It uses an isolated temporary directory, including a path with spaces, and does not change kernel settings. The default backend is Python; the second command checks the native calculator through the compatibility shell entry point. CI runs both on Ubuntu 22.04 with LLVM 11, along with the regression tests. Native calculator and sanitizer tests require a Linux build/compiler and are skipped when unavailable.

## Directed-fuzzing workflow

Set the project root and toolchain:

```sh
export DYNFUZZ="$PWD"
export LLVM_CONFIG="${LLVM_CONFIG:-llvm-config-11}"
export PATH="$("$LLVM_CONFIG" --bindir):$PATH"
export CC="$DYNFUZZ/instrument/dynfuzz-clang"
export CXX="$DYNFUZZ/instrument/dynfuzz-clang++"
```

1. Create a fresh `metadata/` directory and `metadata/BBtargets.txt` containing `basename.c:line [weight]` entries. Missing weights default to 100. Use positive weights, unique locations, and consistent source/debug paths. A file can contain comments beginning with `#`. Preserve its order between compilation and execution; target indices refer to this order.
2. Compile with debug information and the target-extraction options `-targets=/absolute/path/BBtargets.txt -outdir=/absolute/path/metadata`. Retain LTO bitcode using `-flto -fuse-ld=gold -Wl,-plugin-opt=save-temps`.
3. Compute distances with `python3 distance/gen_distance_fast.py /absolute/path/binaries /absolute/path/metadata executable-name --python-only`. Omit `--python-only` to use the compiled calculator. Both backends use weight 1 for ordinary CFG callsite anchors and preserve explicit target weights. Recompute metadata when changing versions; older native builds used a different callsite default.
4. Rebuild the same sources with `-distance=/absolute/path/metadata/distance.cfg.txt`. The included smoke script is a complete example for a single-source program. Adapt the two compilation stages to the subject's own build system for larger projects.
5. Run with the exact target file used to generate the metadata:

```sh
export DYNFUZZ_BBTARGETS=/absolute/path/metadata/BBtargets.txt
"$DYNFUZZ/afl-2.57b/dynfuzz" -m none -i /absolute/path/seeds -o /absolute/path/output -- /absolute/path/instrumented-program @@
```

`@@` is replaced with the generated input filename. Omit it for a program that reads standard input. Use a fresh output directory for a new campaign. The original `afl-fuzz` executable remains available with the same implementation.

The current shared-memory layout has capacity for 1,000 targets. Use the same target file and matching instrumentation; do not mix distance metadata or binaries from other builds. Inspect `dynamic_weight_debug.log` to verify target loading. Missing target files disable adaptive target weighting rather than silently supplying useful target feedback.

### Scheduling options and target priorities

- `-z exp|log|lin|quad` selects the cooling schedule (default: `exp`).
- `-c <integer>[s|m|h|d]` sets a positive cooling horizon. Bare integers mean
  minutes; the default is 10 minutes. `-c 30s` is supported. Zero, fractional,
  malformed, and overflowing values are rejected.
- Target weights must be positive integers up to 2147483647. The default is
  100. **Weights 1 through 25 are treated as decoys**, receive a 0.1 queue
  multiplier, and do not receive the ordinary adaptive updates. Use weights
  above 25 for regular guided targets. Triggered and stagnant targets have
  additional policies defined in `afl-2.57b/config.h`.

Preprocessing rejects unreadable, empty, malformed, or duplicate target lists.
Metadata writes from parallel translation units are serialized and normalized;
the original BBtargets order remains the runtime index contract.

For a two-translation-unit CMake workflow, run
[`./examples/multifile/run.sh`](examples/multifile/run.sh); see the
[integration guide](examples/multifile/README.md). It uses a benign
program and tests parallel extraction, graph distances, and reinstrumentation.

## Container and prefix installation

The container pins an Ubuntu 22.04 base image digest and builds the LLVM 11
toolchain configuration. Package repositories still supply their current
packages; the image is not a claim of byte-for-byte reproducible compilation.

```sh
docker build --platform linux/amd64 -t dynfuzz:local .
docker run --rm --cap-drop=ALL --security-opt no-new-privileges dynfuzz:local ./tests/smoke.sh
```

The image runs as an unprivileged user. Mount a directory you own for retained
results; `/opt/dynfuzz` contains the built tools. No registry image is published
by these commands.

To install an already-built core under a user-owned prefix:

```sh
make install PREFIX="$HOME/.local"
export PATH="$HOME/.local/bin:$PATH"
dynfuzz-distance --help
```

The installer preserves the wrapper/pass/runtime layout under
`PREFIX/libexec/dynfuzz`, installs coverage utilities, and provides
`dynfuzz`, `dynfuzz-clang`, `dynfuzz-clang++`, and `dynfuzz-distance` entry
points. Keep the LLVM 11 and Python dependencies available. `DESTDIR` supports
staging a package. The bundled `afl-2.57b/Makefile` is the upstream component
installer; use the root `make install` for the complete DynFuzz core.

## Troubleshooting

- **LLVM version or plugin errors:** use LLVM 11 for `clang`, `clang++`, `opt`, and `llvm-config`; keep its `bin/` directory first in `PATH` when compiling subjects and generating graphs. A successful `build.sh` does not change the calling shell's `PATH`.
- **Python imports fail:** activate `.venv` and run `python3 -m pip install -r requirements.txt`. Python distance calculations use the interpreter running the preprocessing script.
- **Metadata is missing or no distances are generated:** check that the extraction build used debug information and produced the `BB*.txt`, `F*.txt`, and `dot-files/` metadata. Confirm that target lines exist in the generated CFGs. Failed preprocessing exits with an error and writes step logs; an empty distance configuration is not a successful result.
- **Retrying preprocessing:** `state-fast` records completed steps for retrying the same metadata. Use a new metadata directory after changing source, targets, or compilation flags. Completed runs remove this state file. `distance/gen_distance_orig.sh` is a compatibility wrapper around the same implementation and falls back to Python if the native calculator has not been built.

## Runtime behavior and output

Compile-time distances are fixed during a campaign. Runtime state combines a smoothed coverage-success statistic, periodically halved recent-efficiency counters, and a 100-observation distance history. The scheduler also uses target priorities when associating feedback, target-hit information when attributing crashes, and explicit triggered/low-priority/stagnation policies. Implementation constants are in `afl-2.57b/config.h`.

Outputs use the AFL directory conventions: `queue/`, `crashes/`, `hangs/`, `fuzzer_stats`, and `plot_data`. Additional target-weight diagnostics are implementation-specific; consult their headers. AFL's `unique_crashes` is a trace-based counter, not a root-cause-distinct defect count. No model service or external inference is required by the core.

Per-target CSV files in `weight_plot/` retain the `S`, `E`, `D`, and `W` fields
and are updated at approximately ten-second intervals. Their streams are opened
and closed per row, keeping descriptor usage bounded as target counts grow.

## Repository layout

```text
afl-2.57b/   AFL-derived runtime and coverage utilities
instrument/ DynFuzz compiler wrapper, LLVM pass, and runtime object
distance/   graph processing and distance calculators
tests/      regression tests and a benign pipeline smoke test
examples/   multi-file integration example
experiments/ curated historical measurements, figures, and data provenance
extras/     archived optional experiments with local documentation
scripts/    prefix installation helpers
build.sh    build using an installed LLVM 11 toolchain
```

## Experimental records

The [experimental-data directory](experiments/README.md) contains supplied
historical measurements, comparison figures, downloadable CSV files, source
checksums, and regeneration scripts. Duplicate exports, missing observations,
and clock discontinuities are documented. The records do not establish a
controlled benchmark of the current commit; AFL crash counters are not counts
of confirmed distinct vulnerabilities.

The overview below selects 12 archived traces from four source groups. Other
records, exact source mappings, and the selection flags are available in the
[complete endpoint table](experiments/RESULTS.md). Queue-path counts are not
source-code coverage, and sampling times are not exact discovery times.

![Historical queue-path observations in four groups; one trace per tool, differing panel scales, and no controlled comparison of current code](experiments/figures/queue-paths.png)

## Development and attribution

See [CONTRIBUTING.md](CONTRIBUTING.md) for checks and shared-memory compatibility requirements, and [SECURITY.md](SECURITY.md) for reporting issues. The project is distributed under Apache-2.0, subject to preserved notices in bundled components. AFL and AFLGo are upstream projects; DynFuzz is not presented as their original implementation.

See [CITATION.cff](CITATION.cff) for software citation metadata; record the exact
commit used in experiments. Contributor conduct and output accessibility are
described in [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) and
[docs/ACCESSIBILITY.md](docs/ACCESSIBILITY.md). Bundled upstream documentation
and `afl-2.57b/llvm_mode/` describe historical AFL components; the supported
DynFuzz pass is `instrument/dynfuzz-pass.so.cc`.
