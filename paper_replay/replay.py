"""Recalculate Hyperagents' transfer-ablation statistics from released run-level outputs."""

import argparse
import csv
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
from statistics import mean, median


HERE = Path(__file__).resolve().parent
SCORES = HERE / "imp50.csv"
REPORT = HERE.parent / "docs" / "paper-replay" / "data.json"
COMMIT = "1fc0eca630418512d47e6d25fda6e3fa63166354"
SOURCE_PATH = "outputs/exps_transfer_isolation/RESULTS_transfer_isolation.md"
SOURCE = f"https://github.com/facebookresearch/HyperAgents/blob/{COMMIT}/{SOURCE_PATH}"
SPLITS = ("train", "validation", "test")
ARMS = ("neither", "task", "meta", "both")
RUNS = tuple(range(1, 6))
TABLE4 = {
    "neither": (0.000, 0.000, 0.130), "task": (0.100, 0.000, 0.560),
    "meta": (0.620, 0.550, 0.660), "both": (0.630, 0.540, 0.630),
}


def read_scores():
    output = {split: {arm: [] for arm in ARMS} for split in SPLITS}
    with SCORES.open(encoding="ascii", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            values = [Fraction(row[f"source_run_{i}"]) for i in RUNS]
            if not all(0 <= x <= 1 for x in values):
                raise ValueError("Expected imp@50 gains on the published 0–1 scale")
            group = output[row["split"]][row["arm"]]
            if group:
                raise ValueError("Duplicate split and arm")
            group.extend(values)
    if not all(len(values) == len(RUNS) for arms in output.values() for values in arms.values()):
        raise ValueError("Missing split or arm")
    return output


def percentile(values, level):
    # Linear interpolation between neighboring ordered outcomes (type 7).
    index = (len(values) - 1) * level
    left = int(index)
    return values[left] + (index - left) * (values[min(left + 1, len(values) - 1)] - values[left])


def bounds(distribution):
    values = sorted(distribution)
    return [float(percentile(values, level)) for level in (Fraction(1, 40), Fraction(39, 40))]


def summarize(values):
    # Sample ordered source-run indices with replacement. Ties keep their multiplicity.
    resamples = list(product(values, repeat=len(values)))
    return dict(values=list(map(float, values)), mean=float(mean(values)), median=float(median(values)),
                mean_ci95=bounds(mean(row) for row in resamples),
                median_ci95=bounds(median(row) for row in resamples))


def compute():
    scores = read_scores()
    splits = {s: {a: summarize(scores[s][a]) for a in ARMS} for s in SPLITS}
    for arm, expected in TABLE4.items():
        record = splits["test"][arm]
        if (record["median"], *record["median_ci95"]) != expected:
            raise ValueError(f"Test result disagrees with the published Table 4 for {arm}")
    return dict(schema_version=1, source_url=SOURCE, source_commit=COMMIT,
                paper_url="https://arxiv.org/pdf/2603.19461v2#page=39", attempts_per_run=50,
                test_items_per_selected_agent=100, source_runs=list(RUNS),
                test_initial_accuracy=0.0, bootstrap_resamples=5**5, splits=splits)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare the report byte-for-byte without writing")
    args = parser.parse_args()
    payload = (json.dumps(compute(), indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if args.check:
        if REPORT.read_bytes() != payload:
            raise SystemExit("Checked-in data.json differs from the recomputed report")
        print("Verified all 60 inputs and recomputed report bytes against the local CSV.")
    else:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_bytes(payload)
    for arm in ARMS:
        print(f"{arm:8s}  test median {TABLE4[arm][0]:.3f}  CI [{TABLE4[arm][1]:.3f}, {TABLE4[arm][2]:.3f}]")


if __name__ == "__main__":
    main()
