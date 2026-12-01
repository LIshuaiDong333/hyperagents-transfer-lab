"""Compare the local inputs with pinned Git blobs and run the authors' bootstrap routine.

Usage: python paper_replay/check_release.py /path/to/HyperAgents
Only the optional original-statistic check needs NumPy and SciPy.
"""
import argparse
import ast
import csv
from fractions import Fraction
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import tempfile

from replay import ARMS, COMMIT, RUNS, SCORES, SOURCE_PATH, SPLITS, TABLE4, read_scores


ARTIFACTS = {
    SOURCE_PATH: "cda10758f126c6d7aff1d8965a4f6ae2b4a052de",
    "analysis/plot_testevals.py": "379f007adced988f1b2724b275a28a426a9c0efe",
    "analysis/analysis_utils.py": "1e35b3746ebf76c32b27484d6e5a036d1285e1ad",
}


def get_blob(checkout, name):
    raw = subprocess.check_output(["git", "-C", str(checkout), "show", f"{COMMIT}:{name}"])
    signature = b"blob " + str(len(raw)).encode() + b"\0" + raw
    if hashlib.sha1(signature).hexdigest() != ARTIFACTS[name]:
        raise ValueError(f"Source object mismatch at {name}")
    return raw


def read_markdown(source):
    sections = {"**TRAIN set": "train", "**VALIDATION set": "validation", "**TEST set": "test"}
    labels = {"NEITHER": "neither", "TASK-ONLY": "task", "META-ONLY": "meta", "BOTH": "both"}
    split = None
    result = {s: {} for s in SPLITS}
    for line in source.splitlines():
        for header, name in sections.items():
            if line.startswith(header):
                split = name
        if not line.startswith("|"):
            continue
        fields = [field.strip() for field in line.strip("|").split("|")]
        first = fields[0].split(maxsplit=1)[0]
        if first not in labels:
            continue
        arm = labels[first]
        if not split or arm in result[split]:
            raise ValueError("Ambiguous ablation table or duplicate row")
        values = [Fraction(num.strip()) for num in fields[1].split(",")]
        if len(values) != len(RUNS):
            raise ValueError("Incorrect number of source runs")
        result[split][arm] = values
    if any(set(group) != set(ARMS) for group in result.values()):
        raise ValueError("Incomplete official split")
    return result


def as_plot_data(source):
    # The plotting module includes multiple unrelated domains. Read its literal data
    # without importing the plotting pipeline or running its main function.
    for stmt in ast.walk(ast.parse(source)):
        if isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.List):
            if any(isinstance(target, ast.Name) and target.id == "data" for target in stmt.targets):
                for row in stmt.value.elts:
                    label, domains, methods = row.elts
                    if ast.literal_eval(label) == "transfer_hyp" and ast.literal_eval(domains) == ["imo_grading"]:
                        return ast.literal_eval(methods)
    raise ValueError("Pinned plotting module does not include the IMO transfer series")


def write_inputs(scores):
    with SCORES.open("w", encoding="ascii", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["split", "arm", *(f"source_run_{i}" for i in RUNS)])
        for split in SPLITS:
            for arm in ARMS:
                writer.writerow([split, arm, *(f"{float(x):.2f}" for x in scores[split][arm])])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("checkout", type=Path)
    cli.add_argument("--extract", action="store_true", help="regenerate the local CSV from the pinned Git blob")
    args = cli.parse_args()
    scores = read_markdown(get_blob(args.checkout, SOURCE_PATH).decode("utf-8"))
    if args.extract:
        write_inputs(scores)
    if scores != read_scores():
        raise ValueError("Local CSV differs from the authors' run-level table")
    chart = as_plot_data(get_blob(args.checkout, "analysis/plot_testevals.py").decode("utf-8"))
    for key, arm in [("DGM-H w/o self-improve", "neither"), ("DGM-H w/o self-improve + transfer", "both")]:
        observed = [Fraction(str(x[0])) for x in chart[key]]
        if observed != scores["test"][arm]:
            raise ValueError(f"Independent author plot disagrees for {arm}")
    if chart["Initial agent"] != [[0.0]] or any(x != [0.0] for x in chart["Transfer agents from prev DGM-H"]):
        raise ValueError("Unexpected published initial-agent test scores")
    print("60 split/run inputs match the pinned Markdown. 10 held-out results also match the authors' plot data.")
    # Load only the reviewed plotting-statistics module, from the pinned Git object.
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "analysis_utils.py"
        script.write_bytes(get_blob(args.checkout, "analysis/analysis_utils.py"))
        spec = importlib.util.spec_from_file_location("upstream_stats", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for arm in ARMS:
            values = [float(v) for v in scores["test"][arm]]
            checked = tuple(map(float, module.compute_bootstrap_ci(values)))
            if checked != TABLE4[arm]:
                raise ValueError(f"Upstream bootstrap mismatch for {arm}: {checked}")
            print(f"upstream test {arm}: median={checked[0]:.3f} CI=({checked[1]:.3f}, {checked[2]:.3f})")


if __name__ == "__main__":
    main()
