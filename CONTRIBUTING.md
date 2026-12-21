# Contributing

Use a topic branch and include a description of the behavior changed and the
checks run. Preserve upstream copyright and license notices.

The supported build targets Linux x86-64 and LLVM 11. Use the same LLVM version
for the compiler, linker plugin, graph tools, and compiler pass.

```sh
python3 -m unittest discover -s tests -v
./build.sh
./tests/smoke.sh
DYNFUZZ_SMOKE_BACKEND=native ./tests/smoke.sh
```

Changes to shared-memory layout must update the runtime, compiler pass, and
all consumers together. Changes to target parsing must preserve target order
across compilation, distance calculation, and runtime loading. Add a regression
test for changed behavior; do not commit credentials, generated runs, compiled
binaries, or third-party benchmark source trees.

Keep tracked source, documentation, output messages, and commit messages in
English. CI checks tracked text and the fetched commit history. The supported
public branch is `master`.
