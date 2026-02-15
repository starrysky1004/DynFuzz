# Historical weighted multi-target guidance

This document describes the early weighted-target extension. The root README
documents current build requirements and commands. DynFuzz builds on AFL and
the directed-fuzzing infrastructure of AFLGo; upstream attribution is retained
in the project notices.

## Static priorities

Targets may have positive integer priorities:

```text
parser.c:260 100
parser.c:278 50
parser.c:300 10
parser.c:350
```

The early default priority was 100. Use the parser in the selected revision to
determine accepted syntax and bounds. Treat zero, negative, malformed, and
duplicate entries according to that parser rather than assuming undocumented
behavior.

Instrumentation parses `BBtargets.txt` and associates source locations with
function targets. The implementation extends target data structures to retain
weights and writes weighted function information into `Ftargets.txt`.

Both the Python and C++ distance calculators support weighted target data.
The basic harmonic-distance change is:

```text
unweighted: n / sum(1/(1 + path_i))
weighted:  sum(weight_i) / sum(weight_i/(1 + path_i))
```

Only reachable contributions are meaningful. Graph construction, anchor
selection, duplicate handling, and aggregation also affect the final distance.
A larger target weight does not guarantee that every node has a smaller
aggregate distance or receives a fixed amount of mutation energy.

## Adaptive priorities

The early runtime design combines three feedback factors:

```text
W_dynamic(t) = W_static * S(t) * E(t) * D(t)
```

- `S(t)`: smoothed success observations, reduced after a crash association.
- `E(t)`: efficiency of recent new-coverage events.
- `D(t)`: recent distance progress or regression.

The early simplified efficiency rule is
`0.2 + min(1.3, 10 * coverage_rate)`. The piecewise distance rule uses factors
1.8, 1.3, 1.0, 0.7, and 0.3 as progress becomes less favorable.

The energy multiplier was clipped to [0.5, 2.0] using `W_dynamic/50`.
The exact runtime target association and update events must be read from code.
These heuristics do not establish convergence or a minimum allocation share
for every target.

## Workflow

1. Prepare source-location targets and priorities.
2. Compile the target to collect graph and target metadata.
3. Generate call-graph and control-flow distances.
4. Recompile with the generated distance configuration.
5. Run DynFuzz with an input corpus and an output directory.

Follow the current root README for executable names, environment variables,
and supported toolchain versions. Historical command examples may predate
interface changes.

## Interpreting priorities

High-priority locations can represent important code paths, regression-test
locations, or source locations selected for review. Choose priorities to match
the testing objective and keep the target list under version control.

Weights influence guidance rather than confirming defects. A target-location
hit, a fuzzer crash, and an independently validated fault are separate results.
Avoid reporting them interchangeably.

## Logging and evaluation

The early `weight_stats.csv` records execution count, static weight, and dynamic
weight every 100 executions. See `DYNAMIC_WEIGHT_LOGGING.md` for historical
logging notes. Proposed additional CSV files require verification against the
actual source writers.

Use controlled budgets and independent runs when comparing priorities.
Useful measurements include target-location coverage, censored time-to-target,
execution throughput, and confirmed faults. This repository does not establish
the percentage improvements, negligible overhead, convergence, or fairness
previously proposed in informal design material.

## Related notes

- `DYNAMIC_WEIGHT_README.md`: early runtime structure and configuration.
- `DYNAMIC_WEIGHT_ACADEMIC.md`: formulas and their interpretation limits.
- `DYNAMIC_WEIGHT_LOGGING.md`: logging schema and evaluation guidance.
