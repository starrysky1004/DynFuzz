# DynFuzz LLVM instrumentation

This directory provides the compiler wrappers, LLVM pass, and instrumented
program runtime. The supported configuration is Linux x86-64 with LLVM/Clang
11. Follow the [root README](../README.md) to install dependencies and build
all components with `./build.sh`.

## Build and use

For an instrumentation-only rebuild, first build `afl-2.57b/` and select the
same LLVM 11 toolchain used for the subject program:

```sh
export LLVM_CONFIG="${LLVM_CONFIG:-llvm-config-11}"
export PATH="$("$LLVM_CONFIG" --bindir):$PATH"
make -C instrument LLVM_CONFIG="$LLVM_CONFIG" CC=clang CXX=clang++
```

The main outputs are `dynfuzz-clang`, `dynfuzz-clang++`, `dynfuzz-pass.so`, and
`dynfuzz-runtime.o`. Compatibility links `afl-clang-fast` and
`afl-clang-fast++` invoke the same wrappers. The optional 32-bit runtime may
fail to build when multilib headers are unavailable; 32-bit operation is not
part of the supported release configuration.

Use an absolute wrapper path when configuring a subject:

```sh
export DYNFUZZ=/absolute/path/to/DynFuzz
export CC="$DYNFUZZ/instrument/dynfuzz-clang"
export CXX="$DYNFUZZ/instrument/dynfuzz-clang++"
```

The wrapper forwards `-targets=...`, `-outdir=...`, and `-distance=...` to the
LLVM pass. The preprocessing and distance-instrumented builds are separate
steps; see the complete benign example in [tests/smoke.sh](../tests/smoke.sh).
Native LLVM `trace-pc-guard` instrumentation is not supported by this pass.

AFL options such as `AFL_INST_RATIO`, `AFL_USE_ASAN`, `AFL_HARDEN`, and
`AFL_DONT_OPTIMIZE` are retained. `AFL_CC` and `AFL_CXX` override the underlying
compiler; they must still select the matching LLVM major version.

## Deferred initialization and persistent mode

The AFL-compatible `__AFL_INIT()` and `__AFL_LOOP(iteration_count)` interfaces
remain available. Initialization must happen before input consumption and
before creating threads, timers, sockets, or other state that cannot safely be
cloned by the forkserver. Persistent targets must reset their application
state between inputs. These modes need subject-specific validation; the core
smoke test exercises the ordinary forkserver path.

## Experimental tracing and explicit graph edits

`make -C instrument clean all DYNFUZZ_TRACING=1` enables the optional profiler.
Recompile the subject after changing this build option. Set
`DYNFUZZ_PROFILER_FILE` to a writable output path to record observations.
The profiler uses process-global state and is intended for single-threaded
diagnostics. The ordinary fuzzing build leaves it disabled.

Trace records have the form `[BB]: location` and are emitted for newly observed
consecutive block-hash pairs. They are not an edge file for `add_edges.py`.
Graph edits require an explicitly prepared file in this format:

```text
source -> destination
source -> destination_one destination_two
```

Pass function names for a call graph, or `basename.c:line` names for a CFG:

```sh
python3 distance/add_edges.py -d /path/to/graph.dot -e /path/to/edges.txt
```

The helper preserves edge direction and ignores names absent from the graph.
Validate manually added edges against the subject before recomputing distances.
