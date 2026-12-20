import csv
import json
import hashlib
import statistics
from pathlib import Path


ROOT = Path.home() / "Documents" / "ambulance-d05"
RQ2 = ROOT / "rq2"


def sha256(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def read_json(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def mean(values):
    return statistics.mean(values) if values else None


def median(values):
    return statistics.median(values) if values else None


def maximum(values):
    return max(values) if values else None


def summarize_group(name, rows):

    reachable = [
        row for row in rows
        if row["comparison_status"] == "ok"
    ]

    no_route = [
        row for row in rows
        if row["comparison_status"] == "no_route"
    ]

    assert len(reachable) + len(no_route) == len(rows)

    saved_s = [
        float(row["eta_saved_s"])
        for row in reachable
    ]

    saved_pct = [
        float(row["eta_saved_pct"])
        for row in reachable
    ]

    extra_km = [
        float(row["extra_distance_km"])
        for row in reachable
    ]

    extra_pct = [
        float(row["extra_distance_pct"])
        for row in reachable
    ]

    distance_eta = [
        float(row["distance_opt_eta_s"])
        for row in reachable
    ]

    time_eta = [
        float(row["time_opt_eta_s"])
        for row in reachable
    ]

    distance_km = [
        float(row["distance_opt_km"])
        for row in reachable
    ]

    time_km = [
        float(row["time_opt_km"])
        for row in reachable
    ]

    assert all(value >= 0 for value in saved_s)
    assert all(value >= 0 for value in extra_km)

    improved = sum(
        value > 0 for value in saved_s
    )

    longer = sum(
        value > 0 for value in extra_km
    )

    improved_and_longer = sum(
        saved > 0 and extra > 0
        for saved, extra in zip(saved_s, extra_km)
    )

    without_improvement = len(reachable) - improved

    n = len(reachable)

    result = {
        "scenario": name,
        "total_pairs": len(rows),
        "reachable_pairs": n,
        "no_route_pairs": len(no_route),

        "eta_improved_pairs": improved,
        "eta_unchanged_pairs": without_improvement,
        "eta_improved_rate_pct": (
            100 * improved / n if n else None
        ),

        "longer_route_pairs": longer,
        "faster_and_longer_pairs": improved_and_longer,

        "mean_distance_opt_eta_s": mean(distance_eta),
        "mean_time_opt_eta_s": mean(time_eta),

        "mean_eta_saved_s": mean(saved_s),
        "median_eta_saved_s": median(saved_s),
        "max_eta_saved_s": maximum(saved_s),

        "mean_eta_saved_pct": mean(saved_pct),
        "median_eta_saved_pct": median(saved_pct),
        "max_eta_saved_pct": maximum(saved_pct),

        "mean_distance_opt_km": mean(distance_km),
        "mean_time_opt_km": mean(time_km),

        "mean_extra_distance_km": mean(extra_km),
        "median_extra_distance_km": median(extra_km),
        "max_extra_distance_km": maximum(extra_km),

        "mean_extra_distance_pct": mean(extra_pct),
        "median_extra_distance_pct": median(extra_pct),
        "max_extra_distance_pct": maximum(extra_pct)
    }

    return result


def main():

    print("=" * 75)
    print("D05 RQ2 COMPARISON SUMMARY")
    print("=" * 75)

    # Verify previous RQ2 validation evidence

    validation = read_json(
        ROOT / "rq2_validation.json"
    )

    assert validation["status"] == "PASS"

    assert validation["rq2_manifest_sha256"] == sha256(
        RQ2 / "rq2_manifest.json"
    )

    for filename, expected in (
        validation["verified_output_sha256"].items()
    ):
        assert sha256(
            RQ2 / filename
        ) == expected, filename

    assert validation["main_raw_sha256"] == sha256(
        ROOT / "main_go" / "raw_results.csv"
    )

    print("Verified RQ2 inputs: PASS")
    print("Main benchmark unchanged: PASS")

    with (RQ2 / "rq2_pairs.csv").open(
        encoding="utf-8-sig",
        newline=""
    ) as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 90

    results = []

    for name in (
        "normal",
        "congestion",
        "closure"
    ):

        selected = [
            row for row in rows
            if row["scenario"] == name
        ]

        assert len(selected) == 30

        results.append(
            summarize_group(name, selected)
        )

    results.append(
        summarize_group("overall", rows)
    )

    normal, congestion, closure, overall = results

    assert normal["reachable_pairs"] == 30
    assert congestion["reachable_pairs"] == 30
    assert closure["reachable_pairs"] == 27

    assert overall["reachable_pairs"] == 87
    assert overall["no_route_pairs"] == 3

    assert normal["eta_improved_pairs"] == 0
    assert closure["eta_improved_pairs"] == 0

    assert (
        overall["eta_improved_pairs"]
        == congestion["eta_improved_pairs"]
    )

    # Export CSV summary

    csv_output = ROOT / "rq2_comparison_summary.csv"

    with csv_output.open(
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(results[0].keys())
        )

        writer.writeheader()
        writer.writerows(results)

    # Export JSON summary

    report = {
        "status": "PASS",
        "experiment": "RQ2_distance_vs_eta",
        "algorithm": "Dijkstra",
        "total_searches": 180,
        "ml_used": False,
        "main_results_modified": False,

        "source_pairs_sha256": sha256(
            RQ2 / "rq2_pairs.csv"
        ),

        "rq2_validation_sha256": sha256(
            ROOT / "rq2_validation.json"
        ),

        "summary_csv_sha256": sha256(csv_output),

        "aggregation_policy": {
            "unit": "unique OD/scenario pair",
            "metric_denominator": "reachable pairs only",
            "no_route_policy": "retained in counts",
            "percentage_policy": (
                "mean of per-pair percentages"
            ),
            "eta_unit": "seconds",
            "distance_unit": "kilometers",
            "traffic": "simulated"
        },

        "results": results,

        "independent_a04_review": "pending"
    }

    json_output = ROOT / "rq2_comparison_summary.json"

    json_output.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8"
    )

    # Print readable summary

    print("-" * 90)

    print(
        f"{'Scenario':<12}"
        f"{'Pairs':>7}"
        f"{'Reachable':>11}"
        f"{'No route':>10}"
        f"{'Faster':>9}"
        f"{'ETA saved(s)':>15}"
        f"{'Extra km':>12}"
    )

    print("-" * 90)

    for row in results:

        print(
            f"{row['scenario']:<12}"
            f"{row['total_pairs']:>7}"
            f"{row['reachable_pairs']:>11}"
            f"{row['no_route_pairs']:>10}"
            f"{row['eta_improved_pairs']:>9}"
            f"{row['mean_eta_saved_s']:>15.4f}"
            f"{row['mean_extra_distance_km']:>12.4f}"
        )

    print("-" * 90)

    print("CONGESTION DETAILS")
    print(
        "ETA improved pairs:",
        congestion["eta_improved_pairs"],
        "/",
        congestion["reachable_pairs"]
    )

    print(
        "Mean ETA saved (s):",
        round(congestion["mean_eta_saved_s"], 4)
    )

    print(
        "Median ETA saved (s):",
        round(congestion["median_eta_saved_s"], 4)
    )

    print(
        "Max ETA saved (s):",
        round(congestion["max_eta_saved_s"], 4)
    )

    print(
        "Mean ETA saved (%):",
        round(congestion["mean_eta_saved_pct"], 4)
    )

    print(
        "Longer route pairs:",
        congestion["longer_route_pairs"]
    )

    print(
        "Mean extra distance (km):",
        round(congestion["mean_extra_distance_km"], 4)
    )

    print(
        "Mean extra distance (%):",
        round(congestion["mean_extra_distance_pct"], 4)
    )

    print("=" * 75)
    print("Denominator checks: PASS")
    print("No-route retention: PASS")
    print("Normal/closure equivalence: PASS")
    print("Saved:", csv_output.name)
    print("Saved:", json_output.name)
    print("RQ2 COMPARISON SUMMARY COMPLETED")


if __name__ == "__main__":
    main()