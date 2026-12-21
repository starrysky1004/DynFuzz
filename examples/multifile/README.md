# Multi-file CMake integration

After building DynFuzz and activating its Python environment, run from the
repository root:

```sh
./examples/multifile/run.sh
```

This example contains two ordinary, non-crashing C translation units. It
configures the compiler wrapper, applies preprocessing flags to the subject
target, builds with two parallel jobs, retains LTO bitcode, generates graph
distances, and configures a separate distance-instrumented build. A coverage
check runs the instrumented program with a small input. Temporary results are
removed on exit.

Use the CMake target options as the integration pattern for your own build.
Configure and instrument from the same sources and retain the same target file
order. Avoid reusing metadata from other sources or compiler configurations.
Inspect CFG function identities when LTO renames or merges functions; the
graph pipeline uses LLVM function names, and subject-specific symbol collisions
require validation.
