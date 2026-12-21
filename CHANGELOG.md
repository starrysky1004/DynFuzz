# Changelog

## 0.1.0-dev (unreleased)

- Establish the DynFuzz core build on Linux x86-64 with LLVM 11.
- Preserve AFL, AFLGo, Couchbase, and distance-calculator attribution.
- Validate target inputs, serialize preprocessing metadata writes, and
  normalize duplicate metadata without reordering runtime target indices.
- Align Python/native callsite anchor weights and whitespace parsing.
- Bound target-log file descriptors and validate second/minute/hour/day cooling durations.
- Test synthetic scheduler state, metadata failures, tracing, multi-file builds,
  prefix installation, and a non-root container workflow.
- Add citation metadata and contribution/reporting templates.

The upstream AFL runtime lineage is 2.57b. DynFuzz's development version is
independent of the AFL version; a development identifier is not a formal release.
