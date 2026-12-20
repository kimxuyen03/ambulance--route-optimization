
"""Frozen experiment schedule for A03 and D05."""

import random


SCENARIOS = (
    "normal",
    "congestion",
    "closure"
)

CONFIGS = (
    {
        "name": "Dijkstra",
        "algorithm": "dijkstra",
        "weight": 1.0
    },
    {
        "name": "A*",
        "algorithm": "astar",
        "weight": 1.0
    },
    {
        "name": "WA*-1.5",
        "algorithm": "weighted_astar",
        "weight": 1.5
    },
    {
        "name": "WA*-2.0",
        "algorithm": "weighted_astar",
        "weight": 2.0
    },
    {
        "name": "A*-ML",
        "algorithm": "astar_ml",
        "weight": 1.0
    }
)

PILOT_SEED = 20261218
MAIN_SEED = 20261215


def build_schedule(
    pairs,
    mode,
    decision
):

    pairs = [
        (str(case_id), str(scenario))
        for case_id, scenario in pairs
    ]

    # Reject unsupported modes and decisions

    if mode == "pilot":

        if decision != "PILOT":

            raise ValueError(
                "Pilot mode requires decision PILOT"
            )

        configs = CONFIGS
        expected_cases = 3
        repeats = 1
        seed = PILOT_SEED

    elif mode == "main":

        expected_cases = 30
        repeats = 3
        seed = MAIN_SEED

        if decision == "GO":

            configs = CONFIGS

        elif decision == "NO-GO":

            configs = CONFIGS[:4]

        elif decision == "EXACT-ONLY":

            configs = CONFIGS[:2]

        else:

            raise ValueError(
                "Main mode requires GO, NO-GO "
                "or EXACT-ONLY"
            )

    else:

        raise ValueError(
            f"Unsupported execution mode: {mode}"
        )

    # Verify OD/scenario coverage

    if len(pairs) != len(set(pairs)):

        raise ValueError(
            "Duplicate OD/scenario input"
        )

    case_ids = {
        case for case, scenario in pairs
    }

    if len(case_ids) != expected_cases:

        raise ValueError(
            f"Expected {expected_cases} OD pairs, "
            f"received {len(case_ids)}"
        )

    expected_pairs = {
        (case, scenario)
        for case in case_ids
        for scenario in SCENARIOS
    }

    if set(pairs) != expected_pairs:

        raise ValueError(
            "Each OD must contain exactly "
            "normal, congestion and closure"
        )

    # Canonical order before seeded randomization

    pairs.sort(
        key=lambda item: (
            item[0],
            SCENARIOS.index(item[1])
        )
    )

    rng = random.Random(seed)

    jobs = []

    # Randomize algorithm order within each
    # OD/scenario/repeat block

    for case_id, scenario in pairs:

        for repeat in range(1, repeats + 1):

            shuffled = list(configs)

            rng.shuffle(shuffled)

            for config in shuffled:

                jobs.append({
                    "run_id": len(jobs) + 1,
                    "case_id": case_id,
                    "scenario": scenario,
                    "algorithm": config["algorithm"],
                    "config_name": config["name"],
                    "weight": config["weight"],
                    "repeat": repeat
                })

    expected_count = (
        expected_cases
        * len(SCENARIOS)
        * len(configs)
        * repeats
    )

    if len(jobs) != expected_count:

        raise RuntimeError(
            "Unexpected experiment run count"
        )

    # Ensure every planned run is unique

    identities = {

        (
            job["case_id"],
            job["scenario"],
            job["config_name"],
            job["repeat"]
        )

        for job in jobs
    }

    if len(identities) != expected_count:

        raise RuntimeError(
            "Duplicate experiment run"
        )

    return jobs
