# Experimental records

This directory publishes a curated, numeric export of the two supplied research
archives. Start with the figures below, the [endpoint table](RESULTS.md), or the
machine-readable [summary](summary.csv). The curated export is about 2 MB and
requires neither Git LFS nor an external download to inspect.

These are historical observations, not a benchmark of the current development
commit. The archives do not establish the exact source revisions, hardware,
target definitions, seed corpora, or complete controlled repetition protocol.
They are not asserted to be a complete reproduction package for a paper.

## Recorded trends

The overview selects the four `*-study` directories, each with one trace per tool:
**12 of the 18 byte-distinct traces**. Selection follows source directory labels,
not the observed outcomes. The additional three `overnight.../run02` traces are
unflagged but outside this compact overview; the other three distinct traces have
clock discontinuities. All traces and six export aliases remain in the endpoint
table, whose `In overview` column makes this selection explicit. Both plots
preserve recorded elapsed times and use step
curves without smoothing, resampling, extrapolation, or averaging. Panel y-scales
differ. Steps show the last sampled counter between observations; they do not
locate exact discovery times. Endpoint markers show the last observation for
each trace, including the small differences in recorded end times. Each panel
identifies its source series; [figure provenance](figures/provenance.json) records
their hashes, the plotting inputs, and the generated PNG/SVG checksums.

![Recorded queue paths for all four named studies, with DynFuzz, AFLGo, and AFL traces](figures/queue-paths.png)

`paths_total` counts queue paths reported by the fuzzer. It is not source-line
coverage or a portable count of distinct program edges across instrumentation
configurations. See the [SVG version](figures/queue-paths.svg) for vector output.

![Recorded AFL crash counters for all four named studies; these counters do not count confirmed distinct vulnerabilities](figures/crash-counters.png)

`unique_crashes` is the fuzzer's trace-based crash counter. It is **not a count of
confirmed, root-cause-distinct defects** and does not establish which tool finds
more distinct vulnerabilities. No vulnerability count, speedup, significance
test, confidence interval, or overall winner is inferred from these traces.
The [SVG version](figures/crash-counters.svg) is also available.

## What is included

<!-- BEGIN GENERATED DATA INVENTORY -->
| Records | Published form | Count and scope |
| --- | --- | --- |
| Time-series exports | [manifest.json](manifest.json), `data/timeseries/*.csv` | 24 catalog entries, 18 byte-distinct CSV files; aliases identify 6 duplicate exports. |
| Fuzzer snapshots | [run-snapshots.csv](data/run-snapshots.csv) | 65 numeric snapshots, not necessarily independent runs. |
| Weight observations | `data/weights/*.csv.gz`, mapped in the manifest | 31 files, 460,564 rows; 11 files contain a header and no observations. |
| Recorded first-hit summaries | [recorded-first-hits.csv](data/recorded-first-hits.csv) | 63 measurements expanded from source summaries, not independently confirmed detections. |
| Recorded run summaries | [recorded-run-summaries.csv](data/recorded-run-summaries.csv) | 5 rows; reproduction counters remain unverified source claims. |
<!-- END GENERATED DATA INVENTORY -->

Counts above describe records or files, not independent trials. Decompressed
time-series and weight-file bytes retain their recorded source hashes. The
endpoint table links every export entry to its actual published CSV.

Console logs, command lines, host paths, process metadata, per-input diagnostic
reports, target-hit event logs, and original collection manifests are not included.
The public files contain numeric measurements and the relative source references
needed to trace their origin. The original archives are left unchanged.

## Interpretation and quality notes

- **Duplicates:** `overnight.../run03` repeats the three
  `cxxfilt-multitarget-mechanism-study` files byte for byte. The three
  `paper_like_export...` files repeat `overnight.../run01`. The manifest records
  `duplicate_of` links; aliases must not be counted as new trials.
- **Clock discontinuities:** the three `overnight.../run01` traces have decreasing
  and repeated `time_sec` values; the DynFuzz file starts at 407 seconds. These
  records and their aliases are retained in original order and flagged. They are
  excluded from the overview plots and must not be interpreted as a single
  uninterrupted time curve or silently repaired by sorting timestamps.
- **Unequal observation windows:** the four plotted groups end between 1,791 and
  1,808 seconds. Endpoint tables report each file's actual last row, rather than
  pretending all observations occurred at an identical horizon. First/last row
  times and the minimum/maximum timestamp are separate columns: a reset clock
  makes these different concepts. Sampling cadence and counter refresh intervals
  can also differ, so these curves do not establish exact first-discovery times.
  A folder name
  containing `6h` is a source label, not evidence of six hours of observed data.
- **Missing is not zero:** header-only weight files contain no measured rows.
  Source `NOT_FOUND` first-hit entries become an empty `time_sec` with
  `observed_in_summary=false`; no zero time or campaign timeout is imputed.
  Observation horizons and the source hit detector are not established by these
  summary tables, so no survival-analysis or detection-rate comparison is made.
- **Historical format:** archived weight files have only `exec_count`,
  `static_weight`, and `dynamic_weight`. They have no per-target ID, elapsed time,
  or S/E/D columns. They cannot substantiate per-target factor plots and should
  not be relabeled as the current runtime's `weight_plot/target_*.csv` format.
- **Unverified controls:** study names describe the supplied directories. They
  do not independently establish identical builds, instrumentation, resource
  allocation, seeds, trial assignment, or independent random seeds across tools.
  AFL and AFLGo baseline labels are preserved, rather than renamed to DynFuzz.
- **Version boundary:** these historical runs predate the current repository
  maintenance. In particular, the current native callsite default was aligned
  with the Python backend. No current-code reproduction claim is made.

## Data dictionary

| Field | Meaning in this release |
| --- | --- |
| `time_sec` | Elapsed seconds as recorded in the source CSV, without shifting or repairing the clock. |
| `first_row_time_sec`, `last_row_time_sec` | Timestamps of the first and last stored rows in `summary.csv`, even when the clock resets. All endpoint counters come from the last stored row. |
| `min_time_sec`, `max_time_sec` | Minimum and maximum recorded timestamps; their difference is not an uninterrupted run duration when the clock resets. |
| `included_in_overview` | Whether this catalog entry is selected for the overview plots. Export aliases are always excluded. |
| `paths_total`, `pending_total` | Reported queue-path and pending-path counters. |
| `unique_crashes`, `unique_hangs` | Reported AFL trace-based crash/hang counters. |
| `bitmap_cvg` | Reported percentage of occupied coverage-map entries, retained with `%`. It is not source-code coverage. |
| `execs_done`, `execs_per_sec` | Reported cumulative executions and the snapshot's execution-rate estimate. |
| `recorded_elapsed_sec` | Snapshot `last_update - start_time`, not a measured allocated campaign budget. |
| `exec_count` | Execution counter in a legacy weight log; repeated counters are retained. |
| `static_weight`, `dynamic_weight` | Recorded legacy weight values, with no inferred target identity. |
| `measurement` | `first_hit_sec` or an opaque target label such as `t4487` copied from a source summary. |
| `repro_ok`, `repro_total` | Reproduction counters reported by the original summary, without independent confirmation here. |

`manifest.json` maps every time series, legacy weight file, and source summary
to its archive member and SHA-256. Snapshot source text is not republished: its
hash identifies the original source while the public CSV includes only the
allowlisted numeric fields. `published_files` hashes every file under `data/`;
derived tables and figures are checked separately by the presentation validator.

## Rebuild and validate

The integrity check uses only the Python standard library and runs in CI. It
recomputes both endpoint tables and the generated README inventory, checks the
plot selection and renderer fingerprints, and verifies PNG/SVG hashes and SVG
labels. These checks prevent stale presentation files; they do not independently
validate experimental controls or replace visual review of regenerated figures.

```sh
python3 experiments/scripts/validate.py
```

Regenerate the Markdown/CSV endpoint tables and both figure pairs:

```sh
python3 -m pip install -r experiments/requirements.txt
python3 experiments/scripts/render.py
```

The optional plotting requirement is separate from core dependencies. The
renderer reads the published files directly and requires monotonic, unflagged
time series for its four-study overview. Regeneration updates the README inventory
and `figures/provenance.json` as well as the tables and figures. Run the validator
again after regeneration.

Given the two original archives, reproduce the curated import without extracting
or executing archive contents:

```sh
python3 experiments/scripts/import_archives.py \
  --raw-archive /path/to/dynfuzz_raw_data_20261222_024631.tar.gz \
  --timeseries-archive /path/to/dynfuzz_timeseries_collect.tar.gz
python3 experiments/scripts/render.py
python3 experiments/scripts/validate.py
```

Archive filenames, sizes, and checksums are in `manifest.json`. The collection
timestamp in a filename is not used as the experiment date. Original metadata
and terminal logs are deliberately outside this public dataset. To cite the
dataset snapshot, record the repository commit and the manifest hash alongside the
[software citation](../CITATION.cff).
