# Historical dynamic-weight logging notes

These notes describe logging introduced during early development. File names
listed as design ideas must be checked against the version being executed;
their appearance here does not mean that every file is generated.

## Basic weight log

The early `weight_stats.csv` format contains:

```csv
exec_count,static_weight,dynamic_weight
```

The implementation initializes the file while setting up output files and
writes a row in the dynamic-weight update path at an interval of 100 executions.
The interval reduces logging frequency but is not evidence of negligible
runtime overhead. Measure overhead for the tested workload.

`exec_count` identifies progress in executions. `static_weight` is the fixed
priority associated with the recorded state; `dynamic_weight` is the adjusted
weight. Do not interpret one aggregate series as independent measurements for
every target unless the output records target identifiers.

## Proposed additional logs

The design also discussed these files:

| File | Intended contents |
| --- | --- |
| dynamic_weight_evolution.csv | Detailed weight and factor evolution |
| target_coverage_stats.csv | Target-location coverage observations |
| weight_distribution.csv | Distribution of target priorities |
| distance_trends.csv | Distance observations and changes |
| plot_data | AFL performance statistics |

Confirm the actual schema and writer in source before relying on any of these
files. A proposed CSV is not a collected experimental artifact.

## Reading the basic log

```python
import csv

with open('weight_stats.csv', encoding='utf-8', newline='') as stream:
    rows = list(csv.DictReader(stream))
executions = [int(row['exec_count']) for row in rows]
dynamic_weights = [float(row['dynamic_weight']) for row in rows]
```

For large runs, process rows incrementally rather than loading the whole file.
Plot execution count against weight, document missing rows, and keep raw data
with the configuration used to produce it.

## Evaluation guidance

- Use independent runs and a fixed execution or time budget.
- Keep target-location coverage separate from confirmed faults.
- Compare distributions and time-to-target, including censored runs.
- Measure logging overhead under the same workload and resource limits.
- Report the estimator, sample count, and uncertainty for each conclusion.

Logs can support an analysis of adaptation and resource allocation. They do not
by themselves establish causal improvement, fairness, or reproducibility.
