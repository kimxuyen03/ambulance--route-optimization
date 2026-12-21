import csv
import hashlib
import json
import math
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent

OUTPUT_DIR = ROOT / "plots"
MANIFEST_PATH = ROOT / "plot_manifest.json"

ALGORITHMS = [
    "Dijkstra",
    "A*",
    "WA*-1.5",
    "WA*-2.0",
    "A*-ML",
]

SCENARIOS = [
    "normal",
    "congestion",
    "closure",
]

COLORS = [
    "#595959",
    "#0072B2",
    "#009E73",
    "#CC79A7",
    "#D55E00",
]

BLUE = "#0072B2"
ORANGE = "#D55E00"
GREEN = "#009E73"
GRAY = "#999999"

MAIN_FILES = [
    "main_algorithm_summary.csv",
    "main_scenario_summary.csv",
]

SUPPLEMENTARY_FILES = [
    "rq2_summary.csv",
    "ml_prediction_summary.csv",
    "ml_overhead_summary.csv",
    "cache_reference_summary.csv",
]

ALL_FILES = MAIN_FILES + SUPPLEMENTARY_FILES


plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.labelsize": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.axisbelow": True,
    "legend.frameon": False,
    "pdf.fonttype": 42,
    "figure.facecolor": "white",
    "savefig.facecolor": "white",
})


def sha256(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def read_json(name):
    return json.loads(
        (ROOT / name).read_text(
            encoding="utf-8-sig"
        )
    )


def read_csv(name):
    with (ROOT / name).open(
        encoding="utf-8-sig",
        newline=""
    ) as f:
        return list(csv.DictReader(f))


def number(row, key):
    if key not in row:
        raise KeyError(
            f"Missing column: {key}. "
            f"Available columns: {list(row)}"
        )

    value = float(row[key])

    if not math.isfinite(value):
        raise ValueError(
            f"Non-finite value in {key}: {value}"
        )

    return value


def values(rows, key):
    return [number(r, key) for r in rows]


def verify_inputs():

    groups = [
        (
            "main_summary_validation.json",
            MAIN_FILES,
        ),
        (
            "supplementary_summary_validation.json",
            SUPPLEMENTARY_FILES,
        ),
    ]

    checksums = {}

    for report_name, filenames in groups:

        report = read_json(report_name)

        assert report["status"] == "PASS", (
            f"Validation failed: {report_name}"
        )

        serialized = json.dumps(report).lower()

        for name in filenames:

            path = ROOT / name

            assert path.is_file(), (
                f"Missing input: {name}"
            )

            digest = sha256(path)

            assert digest in serialized, (
                f"Input checksum not found "
                f"in validation report: {name}"
            )

            checksums[name] = digest

    print("Validated summary checksums: PASS")

    return checksums


def configure_axis(ax, ylabel):

    ax.set_ylabel(ylabel)

    ax.grid(
        axis="y",
        linestyle="--",
        alpha=0.3,
    )


def grouped_bars(
    ax,
    labels,
    series_a,
    series_b,
    label_a,
    label_b,
    ylabel,
):

    x = np.arange(len(labels))

    width = 0.36

    ax.bar(
        x - width / 2,
        series_a,
        width,
        color=BLUE,
        label=label_a,
    )

    ax.bar(
        x + width / 2,
        series_b,
        width,
        color=ORANGE,
        label=label_b,
    )

    ax.set_xticks(x)
    ax.set_xticklabels(labels)

    ax.set_ylim(bottom=0)

    ax.legend()

    configure_axis(ax, ylabel)


def save_figure(
    fig,
    destination,
    filename,
    caption,
    description,
    source_files,
):

    fig.text(
        0.5,
        0.035,
        caption,
        ha="center",
        va="bottom",
        fontsize=9,
        color="#444444",
        linespacing=1.4,
    )

    fig.tight_layout(
        rect=(0, 0.14, 1, 0.94)
    )

    outputs = []

    for extension in ["png", "pdf"]:

        path = destination / (
            filename + "." + extension
        )

        fig.savefig(
            path,
            dpi=300,
            bbox_inches="tight",
            pad_inches=0.18,
        )

        assert path.stat().st_size > 0

        outputs.append({
            "file": "plots/" + path.name,
            "sha256": sha256(path),
            "size_bytes": path.stat().st_size,
        })

    plt.close(fig)

    print(f"Created: {filename}.png / .pdf")

    return {
        "plot_id": filename.split("_")[0],
        "description": description,
        "source_files": source_files,
        "outputs": outputs,
    }


def plot_runtime(main, destination):

    fig, ax = plt.subplots(
        figsize=(8.5, 5.2)
    )

    x = np.arange(len(ALGORITHMS))

    medians = values(main, "query_ms_median")
    p95 = values(main, "query_ms_p95")

    for i in range(len(x)):

        ax.plot(
            [x[i], x[i]],
            [medians[i], p95[i]],
            color="#BBBBBB",
            linewidth=2,
        )

    ax.scatter(
        x,
        medians,
        s=65,
        color=BLUE,
        marker="o",
        label="Median",
        zorder=3,
    )

    ax.scatter(
        x,
        p95,
        s=65,
        color=ORANGE,
        marker="s",
        label="P95",
        zorder=3,
    )

    ax.set_xticks(x)
    ax.set_xticklabels(ALGORITHMS)

    ax.set_yscale("log")

    ax.set_title(
        "End-to-end query runtime"
    )

    configure_axis(
        ax,
        "Query runtime (ms, logarithmic scale)"
    )

    ax.legend()

    return save_figure(
        fig,
        destination,
        "P01_query_runtime",
        "270 completed runs per configuration, "
        "including 9 no-route runs.\n"
        "P95 calculated using nearest rank.",
        "Median and P95 end-to-end query runtime",
        ["main_algorithm_summary.csv"],
    )


def plot_expansions(main, destination):

    fig, ax = plt.subplots(
        figsize=(8.5, 5.2)
    )

    grouped_bars(
        ax,
        ALGORITHMS,
        values(main, "expansions_mean"),
        values(main, "expansions_p95"),
        "Mean",
        "P95",
        "Node expansions",
    )

    ax.set_title(
        "Search effort by configuration"
    )

    return save_figure(
        fig,
        destination,
        "P02_node_expansions",
        "270 completed runs per configuration, "
        "including no-route runs.\n"
        "Fewer expansions do not necessarily "
        "imply lower runtime.",
        "Mean and P95 node expansions",
        ["main_algorithm_summary.csv"],
    )


def plot_eta_gap(main, destination):

    fig, axes = plt.subplots(
        1, 2,
        figsize=(11, 5.4),
    )

    eta = values(main, "eta_s_median")

    bars = axes[0].bar(
        ALGORITHMS,
        eta,
        color=COLORS,
    )

    axes[0].bar_label(
        bars,
        fmt="%.1f",
        padding=3,
    )

    axes[0].set_ylim(
        0,
        max(eta) * 1.18,
    )

    axes[0].set_title(
        "Median route ETA"
    )

    configure_axis(
        axes[0],
        "ETA (seconds)"
    )

    grouped_bars(
        axes[1],
        ALGORITHMS,
        values(main, "gap_pct_mean"),
        values(main, "gap_pct_p95"),
        "Mean gap",
        "P95 gap",
        "ETA gap to Dijkstra (%)",
    )

    axes[1].set_title(
        "Empirical optimality gap"
    )

    for ax in axes:

        ax.tick_params(
            axis="x",
            labelrotation=15,
        )

    return save_figure(
        fig,
        destination,
        "P03_eta_and_gap",
        "261 reachable runs per configuration. "
        "No-route runs are excluded from ETA "
        "and gap only.\n"
        "A*-ML is approximate; no theoretical "
        "optimality bound is claimed.",
        "Median ETA and empirical optimality gaps",
        ["main_algorithm_summary.csv"],
    )


def plot_scenarios(scenario_rows, destination):

    lookup = {
        (r["algorithm"], r["scenario"]): r
        for r in scenario_rows
    }

    fig, ax = plt.subplots(
        figsize=(9.5, 5.5)
    )

    x = np.arange(3)

    for i, algorithm in enumerate(ALGORITHMS):

        runtime = [
            number(
                lookup[(algorithm, scenario)],
                "query_ms_median",
            )
            for scenario in SCENARIOS
        ]

        ax.scatter(
            x + (i - 2) * 0.12,
            runtime,
            color=COLORS[i],
            s=65,
            label=algorithm,
        )

    ax.set_xticks(x)

    ax.set_xticklabels([
        "Normal",
        "Congestion",
        "Closure",
    ])

    ax.set_yscale("log")

    configure_axis(
        ax,
        "Median query runtime "
        "(ms, logarithmic scale)",
    )

    ax.legend(
        ncol=3,
        loc="upper center",
    )

    ax.set_title(
        "Runtime across traffic scenarios"
    )

    return save_figure(
        fig,
        destination,
        "P04_scenario_runtime",
        "90 runs per configuration per scenario.\n"
        "Closure includes 9 no-route runs "
        "per configuration.",
        "Median query runtime across traffic scenarios",
        ["main_scenario_summary.csv"],
    )


def plot_rq2(rq2_rows, destination):

    lookup = {
        r["scenario"]: r
        for r in rq2_rows
    }

    rows = [
        lookup[s]
        for s in SCENARIOS
    ]

    labels = [
        "Normal",
        "Congestion",
        "Closure",
    ]

    time_saved = values(
        rows,
        "mean_eta_saved_s",
    )

    extra_distance_m = [
        1000 * number(
            r,
            "mean_extra_distance_km",
        )
        for r in rows
    ]

    fig, axes = plt.subplots(
        1, 2,
        figsize=(10.5, 5.2),
    )

    bars = axes[0].bar(
        labels,
        time_saved,
        color=BLUE,
    )

    axes[0].bar_label(
        bars,
        fmt="%.2f",
        padding=4,
    )

    configure_axis(
        axes[0],
        "Mean ETA saved (seconds)"
    )

    axes[0].set_title(
        "Time savings"
    )

    bars = axes[1].bar(
        labels,
        extra_distance_m,
        color=ORANGE,
    )

    axes[1].bar_label(
        bars,
        fmt="%.2f",
        padding=4,
    )

    configure_axis(
        axes[1],
        "Mean extra distance (meters)"
    )

    axes[1].set_title(
        "Additional travel distance"
    )

    for ax in axes:
        ax.margins(y=0.2)

    return save_figure(
        fig,
        destination,
        "P05_rq2_comparison",
        "Time-optimal versus distance-optimal "
        "routing under identical events.\n"
        "Reachable pairs: normal 30/30, "
        "congestion 30/30, closure 27/30. "
        "Three no-route pairs retained.",
        "RQ2 paired time and distance comparison",
        ["rq2_summary.csv"],
    )


def plot_prediction(prediction_rows, destination):

    lookup = {
        r["heuristic"].strip().lower(): r
        for r in prediction_rows
    }

    rows = [
        lookup["geographic"],
        lookup["ml"],
    ]

    labels = [
        "Geographic",
        "ML",
    ]

    fig, axes = plt.subplots(
        1, 2,
        figsize=(9.5, 5.2),
    )

    grouped_bars(
        axes[0],
        labels,
        values(rows, "mae_s"),
        values(rows, "rmse_s"),
        "MAE",
        "RMSE",
        "Prediction error (seconds)",
    )

    axes[0].set_title(
        "Remaining-ETA error"
    )

    bars = axes[1].bar(
        labels,
        values(
            rows,
            "overestimation_rate_pct",
        ),
        color=[BLUE, ORANGE],
    )

    axes[1].bar_label(
        bars,
        fmt="%.2f%%",
        padding=4,
    )

    axes[1].set_ylim(0, 110)

    configure_axis(
        axes[1],
        "Overestimation rate (%)"
    )

    axes[1].set_title(
        "Overestimation frequency"
    )

    return save_figure(
        fig,
        destination,
        "P06_ml_prediction",
        "87 unique reachable origin-scenario "
        "samples; first repeat only.\n"
        "Lower prediction error does not "
        "establish heuristic admissibility.",
        "ML and geographic heuristic prediction metrics",
        ["ml_prediction_summary.csv"],
    )


def plot_overhead(overhead_rows, destination):

    overall = [
        r for r in overhead_rows
        if int(number(r, "total_runs")) == 270
    ]

    assert len(overall) == 1

    row = overall[0]

    query = number(
        row,
        "total_query_ms",
    )

    inference = number(
        row,
        "inference_time_ms",
    )

    feature = number(
        row,
        "feature_extraction_ms",
    )

    remaining = query - inference - feature

    assert remaining >= 0

    shares = [
        100 * inference / query,
        100 * feature / query,
        100 * remaining / query,
    ]

    predictions = int(
        number(row, "model_predictions")
    )

    hits = int(
        number(row, "cache_hits")
    )

    requests = int(
        number(row, "heuristic_requests")
    )

    assert requests == predictions + hits

    fig, axes = plt.subplots(
        1, 2,
        figsize=(10.5, 5.4),
    )

    labels = [
        "Inference",
        "Feature extraction",
        "Other query work",
    ]

    bars = axes[0].barh(
        labels,
        shares,
        color=[ORANGE, BLUE, GRAY],
    )

    axes[0].bar_label(
        bars,
        fmt="%.2f%%",
        padding=3,
    )

    axes[0].set_xlim(0, 115)

    axes[0].invert_yaxis()

    axes[0].set_xlabel(
        "Share of total query time (%)"
    )

    axes[0].set_title(
        "ML query overhead"
    )

    hit_rates = [
        100 * predictions / requests,
        100 * hits / requests,
    ]

    bars = axes[1].bar(
        [
            "Model\npredictions",
            "Cache\nhits",
        ],
        hit_rates,
        color=[ORANGE, GREEN],
    )

    axes[1].bar_label(
        bars,
        fmt="%.2f%%",
        padding=4,
    )

    axes[1].set_ylim(0, 100)

    configure_axis(
        axes[1],
        "Share of heuristic requests (%)"
    )

    axes[1].set_title(
        "Per-query prediction cache"
    )

    return save_figure(
        fig,
        destination,
        "P07_ml_overhead",
        "270 A*-ML runs, including no-route. "
        f"{requests:,} heuristic requests.\n"
        "Other query work is the residual. "
        "No matched cache-disabled control "
        "is available.",
        "ML inference overhead and cache accounting",
        ["ml_overhead_summary.csv"],
    )


def plot_cache(cache_rows, destination):

    cache = {
        r["metric"]: float(r["value"])
        for r in cache_rows
    }

    def metric(key):

        if key not in cache:
            raise KeyError(
                f"Cache metric missing: {key}. "
                f"Available metrics: {list(cache)}"
            )

        return cache[key]

    warm = metric(
        "warm_lookup_and_route_reconstruction_mean"
    )

    cold = metric(
        "cold_amortized_per_query_mean"
    )

    reference = metric(
        "dijkstra_search_reference_mean"
    )

    peak = metric(
        "tracemalloc_peak_mib"
    )

    run_ids = {
        str(r["source_run_id"]).strip()
        for r in cache_rows
    }

    assert run_ids == {"50636447927"}

    labels = [
        "Warm lookup + reconstruction (A04)",
        "Cold amortized query (A04)",
        "Dijkstra search reference (D05)",
    ]

    timings = [
        warm,
        cold,
        reference,
    ]

    fig, ax = plt.subplots(
        figsize=(10.5, 5.4)
    )

    y = np.arange(3)

    for i, timing in enumerate(timings):

        ax.scatter(
            timing,
            y[i],
            s=100,
            color=[GREEN, BLUE, GRAY][i],
            zorder=3,
        )

        ax.annotate(
            f"{timing:.4f} ms",
            (timing, y[i]),
            xytext=(8, 8),
            textcoords="offset points",
        )

    ax.set_yticks(y)
    ax.set_yticklabels(labels)

    ax.invert_yaxis()

    ax.set_xscale("log")

    ax.set_xlim(
        min(timings) / 2,
        max(timings) * 5,
    )

    ax.set_xlabel(
        "Mean time (ms, logarithmic scale)"
    )

    ax.grid(
        axis="x",
        linestyle="--",
        alpha=0.3,
    )

    ax.set_title(
        "Reverse-Dijkstra cache reference"
    )

    return save_figure(
        fig,
        destination,
        "P08_reverse_cache_reference",
        f"A04 run 50636447927; "
        f"270 queries; tracemalloc peak "
        f"{peak:.2f} MiB.\n"
        "Separate CI and local environments. "
        "Reference comparison only, "
        "not a controlled speedup experiment.",
        "Independent reverse-Dijkstra cache reference",
        ["cache_reference_summary.csv"],
    )


def main():

    print("=" * 70)
    print("D06 RESEARCH PLOT GENERATION")
    print("=" * 70)

    if OUTPUT_DIR.exists():
        raise FileExistsError(
            "The plots directory already exists. "
            "Do not overwrite previous results."
        )

    if MANIFEST_PATH.exists():
        raise FileExistsError(
            "plot_manifest.json already exists."
        )

    input_checksums = verify_inputs()

    main_rows = read_csv(
        "main_algorithm_summary.csv"
    )

    main_lookup = {
        r["algorithm"]: r
        for r in main_rows
    }

    assert len(main_rows) == 5

    assert set(main_lookup) == set(ALGORITHMS)

    main_rows = [
        main_lookup[a]
        for a in ALGORITHMS
    ]

    for row in main_rows:

        assert number(
            row, "total_runs"
        ) == 270

        assert number(
            row, "reachable_runs"
        ) == 261

        assert number(
            row, "no_route_runs"
        ) == 9

        assert number(
            row, "error_runs"
        ) == 0

    scenario_rows = read_csv(
        "main_scenario_summary.csv"
    )

    rq2_rows = read_csv(
        "rq2_summary.csv"
    )

    prediction_rows = read_csv(
        "ml_prediction_summary.csv"
    )

    overhead_rows = read_csv(
        "ml_overhead_summary.csv"
    )

    cache_rows = read_csv(
        "cache_reference_summary.csv"
    )

    assert len(scenario_rows) == 15
    assert len(rq2_rows) == 4
    assert len(prediction_rows) == 2
    assert len(overhead_rows) == 4

    print("Summary coverage: PASS")
    print("Algorithm denominators: PASS")

    with tempfile.TemporaryDirectory(
        dir=ROOT
    ) as temporary:

        destination = (
            Path(temporary) / "plots"
        )

        destination.mkdir()

        figures = [
            plot_runtime(
                main_rows,
                destination,
            ),

            plot_expansions(
                main_rows,
                destination,
            ),

            plot_eta_gap(
                main_rows,
                destination,
            ),

            plot_scenarios(
                scenario_rows,
                destination,
            ),

            plot_rq2(
                rq2_rows,
                destination,
            ),

            plot_prediction(
                prediction_rows,
                destination,
            ),

            plot_overhead(
                overhead_rows,
                destination,
            ),

            plot_cache(
                cache_rows,
                destination,
            ),
        ]

        png_files = sorted(
            destination.glob("*.png")
        )

        pdf_files = sorted(
            destination.glob("*.pdf")
        )

        assert len(png_files) == 8
        assert len(pdf_files) == 8

        for path in png_files:

            assert path.read_bytes().startswith(
                b"\x89PNG\r\n\x1a\n"
            )

        for path in pdf_files:

            assert path.read_bytes().startswith(
                b"%PDF"
            )

        for name, digest in input_checksums.items():

            assert sha256(
                ROOT / name
            ) == digest

        destination.rename(
            OUTPUT_DIR
        )

    manifest = {
        "status": "PASS",
        "task": "D06",
        "generated_at_utc": (
            datetime.now(
                timezone.utc
            ).isoformat()
        ),
        "plot_count": 8,
        "png_count": 8,
        "pdf_count": 8,
        "png_dpi": 300,
        "matplotlib_version": (
            matplotlib.__version__
        ),
        "numpy_version": np.__version__,
        "p95_method": "nearest rank",
        "source_checksums": input_checksums,
        "source_validation_checksums": {
            name: sha256(ROOT / name)
            for name in [
                "main_summary_validation.json",
                "supplementary_summary_validation.json",
            ]
        },
        "plot_script_sha256": sha256(
            Path(__file__).resolve()
        ),
        "main_results_modified": False,
        "cache_reference_separate": True,
        "figures": figures,
    }

    with MANIFEST_PATH.open(
        "x",
        encoding="utf-8",
    ) as f:

        json.dump(
            manifest,
            f,
            indent=2,
        )

        f.write("\n")

    print("=" * 70)
    print("Input data unchanged: PASS")
    print("PNG signature checks: PASS")
    print("PDF signature checks: PASS")
    print("Total figures: 8")
    print("PNG files: 8")
    print("PDF files: 8")
    print("Total plot files: 16")
    print("Saved: plot_manifest.json")
    print("D06 PLOT GENERATION COMPLETED")


if __name__ == "__main__":
    main()