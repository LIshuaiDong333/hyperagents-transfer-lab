"""Compare source lineage selection to the pinned implementation on every local archive."""
import argparse
from collections import defaultdict, deque
import json
import math
from pathlib import Path
from pinned import extract


REVISION = "59a68f672dfb92c74aeb7e61535d776fb36e172d"
SOURCE = f"https://raw.githubusercontent.com/facebookresearch/HyperAgents/{REVISION}/analysis/transfer_utils.py"
SHA256 = "8f156a30c632626d56614f5aacdd159600925c384baf363d6b91c31342b2bb6e"
LAB_ROOT = Path(__file__).resolve().parents[1]


def check(file, report):
    names = ("_build_children_index", "_compute_growth_scores", "choose_node_for_transfer")
    kernel = extract(file, SOURCE, SHA256, names, {
        "__builtins__": {"len": len, "set": set, "sum": sum, "sorted": sorted},
        "defaultdict": defaultdict, "deque": deque})
    result = []
    for run in report["runs"]:
        source = run["source"]
        val = {n["id"]: n["validation"] for n in source["archive"]}
        parents = {n["id"]: n["parent"] for n in source["archive"]}
        measured = kernel["_compute_growth_scores"](val, parents, gamma=0.6)
        expected = {n["id"]: n["growth"] for n in source["growth_scores"]}
        if measured.keys() != expected.keys() or not all(
                math.isclose(measured[i], expected[i], abs_tol=1e-12, rel_tol=0) for i in measured):
            raise ValueError(f"Growth scores differ for seed {run['seed']}")
        winner, = kernel["choose_node_for_transfer"](val, parents, method="growth", top_n=1, gamma=0.6)
        if winner != source["selected"]:
            raise ValueError(f"Transfer node differs for seed {run['seed']}")
        result.append({"seed": run["seed"], "nodes": len(val), "eligible": len(measured), "selected": winner})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=LAB_ROOT / "docs/data/report.json")
    parser.add_argument("--upstream-file", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    for row in check(args.upstream_file, report):
        print(f"seed {row['seed']}: matched {row['eligible']}/{row['nodes']} eligible nodes; selected node {row['selected']}")
