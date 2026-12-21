# D06 — Experimental Summary, Analysis and Research Figures

## 1. Overview

D06 summarizes the official experimental results of the Hanoi
ambulance routing research project.

This delivery combines:

- D05 official main benchmark results.
- D05 separate RQ2 experiments.
- A04 independent route validation evidence.
- ML prediction accuracy and inference overhead.
- A04 independent reverse-Dijkstra cache reference.
- Publication-ready research figures.

D06 is an analysis-only task.

It does not regenerate the road graph, change OD pairs,
modify traffic scenarios, retrain the ML model, or tune
algorithms using the test results.

Delivery status: technically validated.
Team review: pending.

## 2. Dependencies and Provenance

### Upstream tasks

| Task | Contribution |
|---|---|
| D01 | Frozen Hanoi road graph |
| D02 | Three verified hospital representative nodes |
| D03 | Frozen OD/events, ML split and feature data |
| D04 | Protocol-aligned trained model and validation pilot |
| A02 | Baseline routing and ML interface |
| A03 | Protocol-aligned common benchmark runner |
| D05 | Official main benchmark and RQ2 results |
| A04 | Independent main-route validation and cache reference |

### Frozen graph

- Nodes: 37,941
- Road records: 40,901
- Directed edges: 74,866
- Hospital test destinations: 3
- Source: OpenStreetMap
- Traffic conditions: simulated

Graph SHA256:

    7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0

The original candidate snapshot is approved for this
research benchmark. This does not imply real-world
clinical or operational deployment approval.

### A03 release

    ccd23734237a325377b392d6faaa83b24751c070

### D04 model SHA256

    ce8e59b8e19fe5ec309006a05da8778ebc975073a8c896c031244084c60b5db2

### D05 main raw results SHA256

    92dfa1a157ec0b4c40efafc0592621330168d66364404d69dc0537d7923af4dc

### A04 independent evidence

Selected GitHub Actions run:

https://github.com/kimxuyen03/ambulance--route-optimization/actions/runs/50636447927

Source commit:

    aa26869bb80ba631b11c00b5fb162a5b27d265b9

Artifact:

    a04-independent-route-validation.zip

Artifact SHA256:

    81013ca00f29e5f049d7d54671221a850fbd64f3c5b7ffd274caf88197d98317

The exact selected artifact is preserved with the delivery.

Cache reference results from other A04 runs must not
be mixed with the selected artifact.

## 3. Experimental Design

Gate decision: GO.

The official main benchmark contains:

- 30 frozen hospital OD pairs.
- 3 traffic scenarios.
- 3 repeats.
- 5 algorithm configurations.

Total:

    30 x 3 x 3 x 5 = 1,350 runs

Algorithm configurations:

1. Dijkstra
2. A\*
3. Weighted A\*, weight 1.5
4. Weighted A\*, weight 2.0
5. A\*-ML

Traffic scenarios:

- Normal
- Congestion
- Closure

All algorithms use the frozen graph and matching
directed traffic events.

The main routing objective is travel time.

Dijkstra serves as the optimal-cost oracle for the
same graph, event and time objective.

### Coverage

| Category | Count |
|---|---:|
| Planned main runs | 1,350 |
| Completed main runs | 1,350 |
| Reachable runs | 1,305 |
| No-route runs | 45 |
| Failed runs | 0 |
| Runs per configuration | 270 |
| Reachable runs per configuration | 261 |
| No-route runs per configuration | 9 |

No-route results are retained.

They are not treated as successful routes and are not
assigned artificial ETA or optimality-gap values.

## 4. Statistical Definitions and Denominators

### Query runtime

The primary runtime field is query_ms.

It represents end-to-end query timing under the common
runner and includes query preparation and search work.

It is distinct from:

- runtime_ms: internal search runtime.
- search_wall_ms: wall-clock search timing.
- eta_s: modeled route travel time.

Runtime statistics include all 270 completed runs per
configuration, including no-route runs.

### Median and P95

Median is the conventional sample median.

P95 uses the nearest-rank method:

    rank = ceil(0.95 \* n)

P95 is the value at that rank in the sorted sample.

P95 is not a confidence interval.

### Node expansions

Expansion statistics use all completed runs,
including no-route cases.

A lower expansion count does not necessarily
imply lower wall-clock runtime.

### ETA and optimality gap

ETA and gap statistics use reachable runs only.

For each configuration:

    n = 261

The empirical ETA gap is:

    gap_pct = 100 \* (ETA_algorithm - ETA_oracle) / ETA_oracle

Dijkstra provides the oracle ETA under the same
time objective and traffic event.

### ML prediction accuracy

Prediction evaluation uses one sample per unique
reachable OD/scenario pair from the first repeat:

    n = 87

Repeated runs are not counted as independent
prediction samples.

### RQ2

The RQ2 denominator is 90 OD/scenario pairs.

Of these, 87 pairs are reachable and 3 are no-route.

Paired ETA and distance comparisons are calculated
on reachable pairs only.

## 5. Main Benchmark Results

| Algorithm | Query median (ms) | Query P95 (ms) | Mean expansions | Median ETA (s) | Mean gap (%) | Optimal matches |
|---|---:|---:|---:|---:|---:|---:|
| Dijkstra | 59.31 | 145.61 | 16782.32 | 398.10 | 0.0000 | 261/261 |
| A\* | 140.69 | 249.65 | 4396.52 | 398.10 | 0.0000 | 261/261 |
| WA\*-1.5 | 129.48 | 215.64 | 1387.46 | 405.30 | 2.0323 | 45/261 |
| WA\*-2.0 | 126.21 | 201.43 | 740.50 | 415.25 | 6.5495 | 36/261 |
| A\*-ML | 2227.70 | 7643.36 | 2887.99 | 438.91 | 4.9634 | 57/261 |

The table contains rounded presentation values.

Full-precision statistics are available in the
summary CSV files.

### Interpretation

Dijkstra and A\* match the optimal oracle ETA on all
261 reachable runs per configuration.

A\* reduces mean node expansions by approximately
73.8% relative to Dijkstra.

However, Dijkstra has lower observed median query
runtime in this implementation.

Weighted A\* reduces search effort further but introduces
an empirical travel-time optimality gap.

A\*-ML reduces mean expansions by approximately
34.3% relative to A\*.

Nevertheless, A\*-ML has substantially greater
observed query runtime.

Its median query runtime is approximately 15.8 times
that of A\* in this experiment.

These are descriptive results for the frozen benchmark
and the evaluated implementation.

They do not establish universal algorithm rankings.

## 6. RQ2 — Time-Optimal Versus Distance-Optimal Routing

RQ2 is executed separately from the 1,350-run
main benchmark.

It compares Dijkstra under two objectives:

- Minimum distance.
- Minimum travel time.

The same OD pair and traffic event are used for each
paired comparison.

Total RQ2 searches:

    90 pairs x 2 objectives = 180 searches

### RQ2 results

| Scenario | Total pairs | Reachable | No route | Faster pairs | Mean ETA saved (s) |
|---|---:|---:|---:|---:|---:|
| Normal | 30 | 30 | 0 | 0 | 0.0000 |
| Congestion | 30 | 30 | 0 | 28 | 17.0909 |
| Closure | 30 | 27 | 3 | 0 | 0.0000 |
| Overall | 90 | 87 | 3 | 28 | 5.8934 |

### Congestion-specific results

- ETA improved in 28 of 30 reachable pairs.
- Mean ETA saving: 17.0909 seconds.
- Median ETA saving: 12.5701 seconds.
- Maximum ETA saving: 67.4244 seconds.
- Mean relative ETA saving: 4.8405%.
- Mean additional distance: approximately 0.0415 km.
- Mean relative additional distance: 1.1187%.

These results illustrate that distance-optimal
routing is not necessarily time-optimal when
simulated congestion affects road speeds.

Normal and closure comparisons show equivalent
objective outcomes under the configured cost model.

This evidence is specific to the simulated traffic
conditions and frozen OD pairs.

It does not measure actual ambulance arrival times
or clinical outcomes.

RQ2 is separately verified by the D05 validation
pipeline. The A04 independent main-route validation
must not be described as an independent RQ2 audit.

## 7. ML Prediction Accuracy

| Heuristic | Samples | MAE (s) | RMSE (s) | Overestimation rate (%) |
|---|---:|---:|---:|---:|
| Geographic | 87 | 109.6565 | 132.9233 | 0.0000 |
| ML | 87 | 46.2750 | 60.4644 | 80.4598 |

The ML heuristic reduces MAE by approximately 57.8%
relative to the geographic heuristic.

However, ML overestimates the oracle ETA in:

    70 / 87 reachable unique samples

Maximum ML overestimation:

    127.6683 seconds

Overestimation is measured using a tolerance
of 1e-6 seconds.

Lower prediction error does not imply heuristic
admissibility or optimal search behavior.

A\*-ML remains an approximate routing configuration.

No theoretical optimality or suboptimality bound
is claimed for A\*-ML.

## 8. ML Inference Overhead

The following statistics cover all 270 A\*-ML
main benchmark runs.

| Metric | Value |
|---|---:|
| Heuristic requests | 859,392 |
| Model predictions | 609,471 |
| Prediction cache hits | 249,921 |
| Prediction cache hit rate | 29.0811% |
| Mean inference per prediction | 1.191381 ms |
| Inference share of total query time | 91.9824% |

The inference share is calculated as:

    total inference time / total query time x 100

It is a workload-level ratio rather than the
arithmetic mean of per-query percentages.

Inference overhead is the primary observed contributor
to A\*-ML query time in this implementation.

The prediction cache avoids repeated model predictions
within its configured query scope.

However, the experiment does not provide a matched
cache-disabled A\*-ML control.

Therefore, the cache hit rate must not be interpreted
as a measured causal runtime improvement.

## 9. Independent Reverse-Dijkstra Cache Reference

This section uses the selected A04 artifact from
GitHub Actions run 50636447927.

The reverse-Dijkstra cache is separate from the
per-query ML prediction cache.

### Workload

| Metric | Value |
|---|---:|
| Reference Dijkstra queries | 270 |
| Unique OD/scenario pairs | 90 |
| Distinct goal/event cache keys | 63 |
| Cache reuse queries | 207 |
| Validated queries | 270 |
| No-route queries | 9 |

### Timing

| Metric | Mean time (ms) |
|---|---:|
| Warm lookup and route reconstruction | 0.4368 |
| Cold amortized query | 50.9806 |
| D05 Dijkstra search reference | 56.5718 |

The warm measurement includes route reconstruction.

The cold amortized measurement accounts for cache
construction under the selected workload.

Static reverse-index construction and event-tree
construction costs are included in the detailed
cache reference summary.

### Memory

| Metric | Memory (MiB) |
|---|---:|
| Retained Python reverse index | 8.09 |
| Largest event-tree incremental peak | 4.78 |
| Tracemalloc peak | 12.8776 |

These measurements use Python tracemalloc.

They do not represent total process RSS and do not
include every native or preloaded graph allocation.

### Interpretation limitations

The A04 cache timing and D05 local benchmark timing
were measured in different execution environments.

The reference comparison is descriptive.

It is not a controlled same-hardware speedup
experiment.

Cache reference results are not inserted into the
official 1,350-row main benchmark.

## 10. Summary CSV Deliverables

| File | Description |
|---|---|
| main_algorithm_summary.csv | Five overall configuration summaries |
| main_scenario_summary.csv | Fifteen configuration/scenario summaries |
| rq2_summary.csv | Paired RQ2 statistics |
| ml_prediction_summary.csv | Geographic and ML prediction accuracy |
| ml_overhead_summary.csv | Overall and scenario-specific ML overhead |
| cache_reference_summary.csv | Independent cache timing, workload and memory |

The CSV files are the authoritative numerical
summaries for the figures.

Use full-precision CSV values for additional analysis.

## 11. Research Figures

All figures are generated programmatically from
the validated summary CSV files.

Each figure is available in:

- PNG at 300 DPI.
- Vector PDF.

| Figure | Content | Suggested paper use |
|---|---|---|
| P01_query_runtime | Median/P95 runtime | Runtime comparison |
| P02_node_expansions | Mean/P95 expansions | Search efficiency |
| P03_eta_and_gap | ETA and empirical gap | Route quality |
| P04_scenario_runtime | Scenario runtime | Scenario-specific analysis |
| P05_rq2_comparison | Time and distance trade-off | RQ2 |
| P06_ml_prediction | MAE, RMSE and overestimation | ML accuracy |
| P07_ml_overhead | Inference and prediction cache | ML limitations |
| P08_reverse_cache_reference | Independent cache timing | Cache reference |

Figure directory:

    plots/

The logarithmic runtime axes in P01, P04 and P08
are explicitly labeled.

Use the PDF files for LaTeX whenever possible.

Figures must retain their units, denominators and
experimental qualifications when reused.

## 12. Validation Evidence

The D06 validation pipeline includes:

- Verification of 37 frozen source files.
- Verification of the selected A04 artifact.
- Agreement with A04 independent route validation.
- 240 statistical comparisons against A04.
- 480 additional statistical comparisons against
  the D05 raw results.
- Main benchmark coverage and denominator checks.
- RQ2 paired-summary verification.
- ML prediction recalculation.
- ML inference and cache accounting.
- Independent cache reference checks.
- Verification of all six summary CSV files.
- Verification of all 16 figure files.
- PNG readability and resolution checks.
- PDF signature and end-of-file checks.

### Validation files

- d06_input_manifest.json
- main_summary_validation.json
- supplementary_summary_validation.json
- plot_manifest.json
- d06_final_validation.json

Final technical validation status:

    PASS

Team review status:

    pending_team_review

Technical validation does not replace team review
or visual inspection of figure layouts.

## 13. Reproduction Instructions

The analysis scripts were prepared for a Windows
Documents directory layout.

The expected upstream inputs include:

    Documents/
        ambulance-d05/
        ambulance-d06/
            a04_evidence/
                a04-independent-route-validation.zip
                extracted/

D05 must be the verified protocol-aligned delivery.

The exact selected A04 artifact must be available.

If reproducing on another computer, preserve the
expected directory names or adjust path settings
in a separate reproduction copy.

Create an isolated Python environment:

```cmd
python -m venv .venv
.venv\\Scripts\\activate
python -m pip install -r requirements-d06.txt
```

The original analysis sequence is:

```cmd
python -B freeze_d06_inputs.py
python -B summarize_main.py
python -B summarize_supplementary.py
python -B plot_d06.py
python -B verify_d06_final.py
```

Use a fresh reproduction workspace without previous
generated outputs.

Do not overwrite the archived official delivery.

Some scripts deliberately refuse to overwrite
existing output directories or validation records.

The reproduction process summarizes existing D05
results. It does not rerun the main benchmark.

## 14. Research Integrity and Limitations

The hospital destinations are separated from the
ML training and validation surrogate goals.

Non-normal event signatures are also separated
across train, validation and test splits.

Historical engineering runs had previously exposed
the team to the same hospital benchmark inputs.

Consequently, the evaluation must not be described
as a completely untouched blind test.

The recorded Gate review states that protocol alignment
changes were not tuned against those historical
test results.

No further model tuning is conducted after the
official main benchmark.

All reported negative ML findings are retained.

Additional limitations include:

- Simulated rather than measured traffic conditions.
- A frozen geographic study area.
- A finite set of hospital OD pairs and traffic events.
- Three repeated timing measurements.
- Implementation-dependent runtime performance.
- Non-admissible ML heuristic behavior.
- Significant model inference overhead.
- No matched cache-disabled ML control.
- Different environments for the cache reference
  and the main benchmark.

The three repetitions measure runtime variability;
they do not create three independent geographic
test cases.

No general clinical or real-world ambulance
performance claims are made.

## 15. Conclusions and Handoff

D06 provides the validated experimental summaries,
prediction diagnostics, cache reference and figures
required for the subsequent research reporting tasks.

The principal findings are:

1. Dijkstra and A\* achieve the oracle optimum on all
   reachable main benchmark runs.
2. Weighted A\* provides an empirical trade-off
   between search effort and route optimality.
3. Time-optimal routing improves modeled ETA under
   simulated congestion in the RQ2 experiments.
4. ML improves remaining-ETA prediction accuracy
   relative to the geographic heuristic.
5. A\*-ML reduces mean node expansions relative to A\*
   but exhibits substantially higher query runtime.
6. ML overestimation and inference overhead remain
   important limitations.
7. The independent reverse-Dijkstra cache reference
   is retained as a separate engineering result.

The results should be reported transparently,
including cases where ML does not outperform
classical routing.

D06 is technically complete and ready for
team review and research reporting.
