# Historical dynamic-weight implementation notes

This document records an early implementation of adaptive priorities. Current
usage is documented in the root README. Historical descriptions are not an
acceptance test for later versions.

## Components

- `config.h`: dynamic-weight state, factor bounds, and window sizes.
- `afl-fuzz.c`: feedback updates, factor calculation, and energy scaling.
- `distance/distance_calculator/distance.py`: weighted distance calculation.
- `distance/distance_calculator/distance.bin.cc`: native distance calculation.

The model multiplies a static target weight by success, efficiency, and
distance-progress factors:

```text
W_dynamic = W_static * S(t) * E(t) * D(t)
```

The early success rule decreases priority after an associated crash and uses
smoothed success counts otherwise. The efficiency factor responds to recent
new-coverage events. The distance factor rewards progress toward a target and
reduces priority when distances increase.

## Early factor configuration

| Parameter | Early design value |
| --- | --- |
| Initial success and failure counters | 1 each |
| Triggered-target success factor | 0.1 |
| Efficiency window | 1000 executions |
| Efficiency baseline | 0.01 |
| Efficiency sensitivity | 10 |
| Efficiency range | [0.2, 1.5] |
| Distance history | 100 observations |
| Piecewise distance factor range | [0.3, 1.8] |

Check constants and update rules in the selected revision. Design descriptions
of a continuous distance rule or an exponential moving average do not establish
that those alternatives are active in the executable.

## Resource allocation

The early energy integration clips `W_dynamic/50` into [0.5, 2.0] before
scaling AFL's performance score. A target's observed allocation also depends on
queue selection and target association. Factor bounds alone do not prove a
fairness guarantee for executions.

## Examples

- Fast progress and useful coverage can maintain a higher adjusted weight.
- A crash association reduces the success factor, allowing other targets to
  receive more attention.
- Increasing distance lowers the progress factor.

These examples explain intended behavior; they are not measured performance
results. A crash association is not confirmation of a target vulnerability.

See `DYNAMIC_WEIGHT_ACADEMIC.md` for the historical formulas and
`DYNAMIC_WEIGHT_LOGGING.md` for logging and evaluation guidance.
