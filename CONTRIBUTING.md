# Contributing

Experimental data and figures live in `experiments/`. Run
`python3 experiments/scripts/render.py` after changing data or presentation code,
then `python3 experiments/scripts/validate.py`. The validator checks derived
tables, README counts, figure fingerprints, and raw numeric files. Retain duplicate,
missing-data, and version-boundary annotations; do not treat archived traces as
independent controlled trials or confirmed distinct vulnerability counts.

Propose changes against `master`, using a branch in your fork, and include a
description of the behavior changed and the checks run. This public repository
retains only `master`. Preserve upstream copyright and license notices.

The supported build targets Linux x86-64 and LLVM 11. Use the same LLVM version
for the compiler, linker plugin, graph tools, and compiler pass.

```sh
python3 -m pip install -r requirements-dev.txt
ruff check .
cffconvert --validate
./build.sh
python3 -m unittest discover -s tests -v
./tests/smoke.sh
DYNFUZZ_SMOKE_BACKEND=native ./tests/smoke.sh
./examples/multifile/run.sh
./tests/install_smoke.sh
./tests/tracing_smoke.sh
```

The tracing check rebuilds instrumentation with `DYNFUZZ_TRACING=1`. Rebuild
without that option before returning to ordinary campaigns. CI also verifies
the non-root Docker workflow. Read CODE_OF_CONDUCT.md before participating.

Changes to shared-memory layout must update the runtime, compiler pass, and
all consumers together. Changes to target parsing must preserve target order
across compilation, distance calculation, and runtime loading. Add a regression
test for changed behavior; do not commit credentials, uncurated run directories, compiled
binaries, or third-party benchmark source trees.

Keep tracked source, documentation, output messages, and commit messages in
English. CI checks tracked text and the fetched commit history. The supported
public branch is `master`.
