"""Paired sensitivity of downstream transfer to the choice of a source archive node."""
import argparse
import json
from pathlib import Path

from .experiment import ARMS, BUDGET, SEEDS, Meta, grow, growth, split, target_search
from .tasks import measure


OUTPUT = Path(__file__).resolve().parents[1] / "docs/data/source-selection.json"
DISCOUNTS = {"near": 0.2, "reference": 0.6, "deep": 1.0}


def choices(archive):
    selected = {name: growth(archive, gamma)[0] for name, gamma in DISCOUNTS.items()}
    selected["validation"] = max(archive, key=lambda node: node["validation"])["id"]
    selected["root"] = 0
    return selected


def replay(seed):
    source = grow("source", seed, (), Meta(), BUDGET["source_proposals"], True,
                  split("source", seed, "train"), split("source", seed, "validation"))
    selected = choices(source)
    train, valid = split("target", seed, "train"), split("target", seed, "validation")
    # Same node and same paired RNG streams imply identical downstream experiments.
    # Reuse those trajectories while preserving each strategy's nominal budget.
    frozen = {}
    for node in sorted(set(selected.values())):
        winners = {}
        for arm in ARMS:
            archive, champion = target_search(source[node], arm, seed, train, valid)
            winners[arm] = (archive[0]["task"], archive[champion]["task"], champion)
        frozen[node] = winners
    test = split("target", seed, "test")
    by_node = {}
    for node, winners in frozen.items():
        arm_results = {}
        for arm, (root, winner, champion) in winners.items():
            initial = sum(measure(tuple(root), test))
            final = sum(measure(tuple(winner), test))
            arm_results[arm] = dict(initial=initial, final=final, gain=final-initial, champion=champion)
        by_node[str(node)] = dict(source_validation=source[node]["validation"], task=source[node]["task"],
                                  meta=source[node]["meta"], arms=arm_results)
    return dict(seed=seed, selected=selected, nodes=by_node, test_count=len(test))


def make_report():
    return dict(budget=BUDGET.copy(), discounts=DISCOUNTS, runs=[replay(seed) for seed in SEEDS])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    report = make_report()
    payload = (json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":"))+"\n").encode()
    if args.check:
        if OUTPUT.read_bytes() != payload:
            raise SystemExit("Published selector replay differs from recomputation")
    else:
        OUTPUT.write_bytes(payload)
    for name in report["runs"][0]["selected"]:
        final = [r["nodes"][str(r["selected"][name])]["arms"]["both"]["final"] for r in report["runs"]]
        print(f"{name:10s} transfer both: {sum(final)}/{sum(r['test_count'] for r in report['runs'])}")


if __name__ == "__main__":
    main()
