import csv
import json
import math
import hashlib
import statistics

from pathlib import Path


DOCS = Path.home() / "Documents"
ROOT = DOCS / "ambulance-d06"
D05 = DOCS / "ambulance-d05"

MAIN = D05 / "main_go"
RQ2 = D05 / "rq2"

A04 = ROOT / "a04_evidence" / "extracted"


def sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def read_json(path):

    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def read_csv(path):

    with path.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        return list(csv.DictReader(file))


def close(a, b):

    return math.isclose(
        float(a),
        float(b),
        rel_tol=1e-8,
        abs_tol=1e-4
    )


def save_csv(path, rows):

    with path.open(
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0].keys())
        )

        writer.writeheader()
        writer.writerows(rows)


def prediction_summary(rows, field, name, tolerance):

    errors = [
        float(row[field])
        - float(row["oracle_eta_s"])
        for row in rows
    ]

    assert all(
        math.isfinite(value)
        for value in errors
    )

    overestimations = [
        value for value in errors
        if value > tolerance
    ]

    return {
        "heuristic": name,
        "sample_count": len(errors),

        "mae_s": statistics.mean(
            abs(value)
            for value in errors
        ),

        "rmse_s": math.sqrt(
            statistics.mean(
                value ** 2
                for value in errors
            )
        ),

        "overestimation_count": len(
            overestimations
        ),

        "overestimation_rate_pct": (
            100 * len(overestimations)
            / len(errors)
        ),

        "max_overestimation_s": max(
            [0.0] + errors
        ),

        "overestimation_tolerance_s": tolerance
    }


def overhead_summary(rows, scenario):

    def total(field):

        return sum(
            float(row[field])
            for row in rows
        )

    requests = int(total("ml_requests"))

    predictions = int(total(
        "ml_model_predictions"
    ))

    hits = int(total("ml_cache_hits"))

    feature_calls = int(total(
        "ml_feature_extraction_calls"
    ))

    inference_ms = total(
        "ml_inference_time_ms"
    )

    feature_ms = total(
        "ml_feature_extraction_ms"
    )

    query_ms = total("query_ms")

    search_ms = total("search_wall_ms")

    assert requests == predictions + hits
    assert feature_calls == predictions

    return {
        "algorithm": "A*-ML",
        "scenario": scenario,
        "total_runs": len(rows),

        "reachable_runs": sum(
            row["status"] == "ok"
            for row in rows
        ),

        "no_route_runs": sum(
            row["status"] == "no_route"
            for row in rows
        ),

        "heuristic_requests": requests,
        "model_predictions": predictions,

        "predictor_requests": int(
            total("ml_predictor_requests")
        ),

        "cache_hits": hits,

        "cache_entries_sum_per_query": int(
            total("ml_cache_entries")
        ),

        "cache_hit_ratio_pct": (
            100 * hits / requests
            if requests else None
        ),

        "feature_extraction_calls": feature_calls,

        "inference_time_ms": inference_ms,

        "mean_inference_ms_per_prediction": (
            inference_ms / predictions
            if predictions else None
        ),

        "feature_extraction_ms": feature_ms,

        "mean_feature_ms_per_call": (
            feature_ms / feature_calls
            if feature_calls else None
        ),

        "event_prepare_ms": total(
            "ml_event_prepare_ms"
        ),

        "total_query_ms": query_ms,
        "total_search_wall_ms": search_ms,

        "inference_share_of_query_pct": (
            100 * inference_ms / query_ms
        ),

        "inference_share_of_search_pct": (
            100 * inference_ms / search_ms
        ),

        "feature_share_of_query_pct": (
            100 * feature_ms / query_ms
        ),

        "nonfinite_fallbacks": int(
            total("ml_nonfinite_fallbacks")
        ),

        "negative_clamps": int(
            total("ml_negative_clamps")
        ),

        "goal_shortcuts": int(
            total("ml_goal_shortcuts")
        )
    }


def main():

    print("=" * 70)
    print("D06 SUPPLEMENTARY SUMMARY")
    print("=" * 70)

    # 1. Verify frozen inputs

    freeze = read_json(
        ROOT / "d06_input_manifest.json"
    )

    assert freeze["status"] == "frozen"

    checksums = freeze["source_checksums"]

    assert len(checksums) == 37

    for filename, expected in checksums.items():

        assert sha256(
            DOCS / filename
        ) == expected, filename

    main_validation = read_json(
        ROOT / "main_summary_validation.json"
    )

    assert main_validation["status"] == "PASS"

    assert main_validation[
        "input_manifest_sha256"
    ] == sha256(
        ROOT / "d06_input_manifest.json"
    )

    for filename, expected in (
        main_validation["output_checksums"].items()
    ):

        assert sha256(
            ROOT / filename
        ) == expected

    print("Frozen inputs and main summary: PASS")

    # 2. Verify and reuse RQ2 summary

    rq2_reference = read_json(
        D05 / "rq2_comparison_summary.json"
    )

    assert rq2_reference["status"] == "PASS"

    rq2_source = (
        D05 / "rq2_comparison_summary.csv"
    )

    assert sha256(rq2_source) == (
        rq2_reference["summary_csv_sha256"]
    )

    pairs = read_csv(
        RQ2 / "rq2_pairs.csv"
    )

    assert len(pairs) == 90

    rq2_groups = rq2_reference["results"]

    assert len(rq2_groups) == 4

    for result in rq2_groups:

        scenario = result["scenario"]

        selected = [
            row for row in pairs
            if scenario == "overall"
            or row["scenario"] == scenario
        ]

        reachable = [
            row for row in selected
            if row["comparison_status"] == "ok"
        ]

        assert len(selected) == (
            result["total_pairs"]
        )

        assert len(reachable) == (
            result["reachable_pairs"]
        )

        assert (
            len(selected) - len(reachable)
            == result["no_route_pairs"]
        )

        assert sum(
            float(row["eta_saved_s"]) > 0
            for row in reachable
        ) == result["eta_improved_pairs"]

        for field, summary_field in [
            ("eta_saved_s", "mean_eta_saved_s"),
            ("eta_saved_pct", "mean_eta_saved_pct"),
            ("extra_distance_km", "mean_extra_distance_km"),
            ("extra_distance_pct", "mean_extra_distance_pct")
        ]:

            values = [
                float(row[field])
                for row in reachable
            ]

            assert close(
                statistics.mean(values),
                result[summary_field]
            )

    rq2_output = ROOT / "rq2_summary.csv"

    rq2_output.write_bytes(
        rq2_source.read_bytes()
    )

    print("RQ2 paired metrics: PASS")
    print("RQ2 reachable pairs: 87")
    print("RQ2 no-route pairs retained: 3")

    # 3. Load ML main benchmark records

    raw = read_csv(
        MAIN / "raw_results.csv"
    )

    ml_rows = [
        row for row in raw
        if row["algorithm"] == "A*-ML"
    ]

    assert len(ml_rows) == 270

    # 4. Recalculate prediction metrics

    prediction_reference = read_json(
        MAIN / "prediction_metrics.json"
    )

    assert (
        prediction_reference[
            "reachable_origin_scenarios"
        ] == 87
    )

    prediction_rows = [
        row for row in ml_rows
        if int(row["repeat"]) == 1
        and row["status"] == "ok"
    ]

    assert len(prediction_rows) == 87

    assert len({
        (
            row["case_id"],
            row["scenario"]
        )
        for row in prediction_rows
    }) == 87

    tolerance = float(
        prediction_reference[
            "overestimation_tolerance_s"
        ]
    )

    predictions = []

    for field, key, name in [
        ("h_ml_start_s", "ml", "ML"),
        ("h_geo_start_s", "geographic", "Geographic")
    ]:

        result = prediction_summary(
            prediction_rows,
            field,
            name,
            tolerance
        )

        for metric in [
            "mae_s",
            "rmse_s",
            "overestimation_rate_pct",
            "max_overestimation_s"
        ]:

            assert close(
                result[metric],
                prediction_reference[key][metric]
            ), (name, metric)

        predictions.append(result)

    prediction_output = (
        ROOT / "ml_prediction_summary.csv"
    )

    save_csv(
        prediction_output,
        predictions
    )

    print("ML prediction metrics: PASS")
    print("Unique prediction samples: 87")

    # 5. Summarize actual ML overhead

    overhead = [
        overhead_summary(
            ml_rows,
            "overall"
        )
    ]

    for scenario in [
        "normal",
        "congestion",
        "closure"
    ]:

        selected = [
            row for row in ml_rows
            if row["scenario"] == scenario
        ]

        assert len(selected) == 90

        overhead.append(
            overhead_summary(
                selected,
                scenario
            )
        )

    overall = overhead[0]

    a04_validation = read_json(
        A04 / "a04_validation_report.json"
    )

    diagnostics = a04_validation[
        "ml_diagnostics"
    ]

    compare_fields = [
        "heuristic_requests",
        "model_predictions",
        "predictor_requests",
        "cache_hits",
        "cache_entries_sum_per_query",
        "cache_hit_ratio_pct",
        "feature_extraction_calls",
        "inference_time_ms",
        "feature_extraction_ms",
        "event_prepare_ms",
        "nonfinite_fallbacks",
        "negative_clamps",
        "goal_shortcuts"
    ]

    for field in compare_fields:

        assert close(
            overall[field],
            diagnostics[field]
        ), field

    overhead_output = (
        ROOT / "ml_overhead_summary.csv"
    )

    save_csv(
        overhead_output,
        overhead
    )

    print("ML overhead and cache accounting: PASS")
    print("A04 ML diagnostics agreement: PASS")

    # 6. Export separate reverse-cache reference

    cache = read_json(
        A04 / "a04_reverse_cache_reference.json"
    )

    assert cache["status"] == "PASS"

    workload = cache["workload"]

    timing = cache["timing_ms"]

    memory = cache["memory"]

    assert workload["queries_validated"] == 270

    cache_rows = []

    def add(category, metric, value, unit):

        cache_rows.append({
            "category": category,
            "metric": metric,
            "value": value,
            "unit": unit,
            "source_run_id": "50636447927"
        })

    for metric, value in workload.items():

        add(
            "workload",
            metric,
            value,
            "count"
        )

    for metric, value in timing.items():

        if isinstance(value, dict):

            for stat, number in value.items():

                add(
                    "timing",
                    metric + "_" + stat,
                    number,
                    "count" if stat == "count" else "ms"
                )

        else:

            add(
                "timing",
                metric,
                value,
                "count" if metric.endswith("_count")
                else "ms"
            )

    for metric, value in memory.items():

        if isinstance(value, (float, int)):

            add(
                "memory",
                metric,
                value,
                "bytes" if metric.endswith("_bytes")
                else "count"
            )

            if metric.endswith("_bytes"):

                add(
                    "memory",
                    metric.replace("_bytes", "_mib"),
                    value / 1024**2,
                    "MiB"
                )

    add(
        "comparison",
        "warm_faster_rate_pct",

        100 * timing[
            "warm_queries_faster_than_dijkstra_count"
        ] / workload["dijkstra_queries"],

        "%"
    )

    add(
        "comparison",
        "cold_faster_rate_pct",

        100 * timing[
            "cold_amortized_queries_faster_than_dijkstra_count"
        ] / workload["dijkstra_queries"],

        "%"
    )

    cache_output = (
        ROOT / "cache_reference_summary.csv"
    )

    save_csv(
        cache_output,
        cache_rows
    )

    print("Separate reverse-cache reference: PASS")

    # 7. Save verification evidence

    outputs = [
        rq2_output,
        prediction_output,
        overhead_output,
        cache_output
    ]

    report = {
        "task": "D06",
        "status": "PASS",

        "input_manifest_sha256": sha256(
            ROOT / "d06_input_manifest.json"
        ),

        "main_summary_validation_sha256": sha256(
            ROOT / "main_summary_validation.json"
        ),

        "rq2_summary_rows": len(rq2_groups),
        "prediction_summary_rows": len(predictions),
        "ml_overhead_summary_rows": len(overhead),
        "cache_reference_summary_rows": len(cache_rows),

        "prediction_samples": 87,
        "ml_overhead_runs": 270,

        "cache_reference_run_id": "50636447927",
        "cache_reference_separate": True,

        "cache_memory_measurement": (
            "tracemalloc Python allocations"
        ),

        "no_cache_disabled_ml_control": True,

        "output_checksums": {
            path.name: sha256(path)
            for path in outputs
        }
    }

    report_path = (
        ROOT / "supplementary_summary_validation.json"
    )

    report_path.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8"
    )

    # 8. Print RQ2, ML and cache findings

    print("=" * 70)
    print("RQ2 RESULTS")

    for result in rq2_groups:

        print(
            result["scenario"],
            "| Faster:", result["eta_improved_pairs"],
            "| Reachable:", result["reachable_pairs"],
            "| Mean saved (s):",
            round(result["mean_eta_saved_s"], 4)
        )

    print("=" * 70)
    print("ML PREDICTION RESULTS")

    for result in predictions:

        print(
            result["heuristic"],
            "| MAE:", round(result["mae_s"], 4),
            "| RMSE:", round(result["rmse_s"], 4),
            "| Overestimate (%):",
            round(
                result["overestimation_rate_pct"],
                4
            )
        )

    print("=" * 70)
    print("ML OVERHEAD")

    print("ML runs:", overall["total_runs"])

    print(
        "Model predictions:",
        overall["model_predictions"]
    )

    print(
        "Cache hits:",
        overall["cache_hits"]
    )

    print(
        "Cache hit rate (%):",
        round(overall["cache_hit_ratio_pct"], 4)
    )

    print(
        "Mean inference per prediction (ms):",

        round(
            overall[
                "mean_inference_ms_per_prediction"
            ],
            6
        )
    )

    print(
        "Inference share of query time (%):",

        round(
            overall[
                "inference_share_of_query_pct"
            ],
            4
        )
    )

    print("=" * 70)
    print("REVERSE-DIJKSTRA CACHE REFERENCE")

    print(
        "Warm mean (ms):",

        round(
            timing[
                "warm_lookup_and_route_reconstruction"
            ]["mean"],
            4
        )
    )

    print(
        "Cold amortized mean (ms):",

        round(
            timing[
                "cold_amortized_per_query"
            ]["mean"],
            4
        )
    )

    print(
        "Tracemalloc peak (MiB):",

        round(
            memory["tracemalloc_peak_bytes"]
            / 1024**2,
            4
        )
    )

    print("=" * 70)

    for path in outputs:

        print("Saved:", path.name)

    print("Saved:", report_path.name)

    print("D06 SUPPLEMENTARY SUMMARY COMPLETED")


if __name__ == "__main__":
    main()