"""Exercise the original authors' pinned diff filter on a four-file example."""
import argparse
import difflib
import json
from pathlib import Path
import subprocess
import tempfile
from pinned import extract


REVISION = "1fc0eca630418512d47e6d25fda6e3fa63166354"
SOURCE = f"https://raw.githubusercontent.com/facebookresearch/HyperAgents/{REVISION}/utils/gl_utils.py"
SHA256 = "4dca429a1d70b14460a03852c0da4de160dd92b0a05f855126d4ea4990ea1364"
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "docs/paper-replay/components.json"

# One synthetic lineage patch. All paths and all diff input bytes are owned
# by this fixture. The seeded versions stand in for task, meta and shared files.
FILES = {
    "task_agent.py": ('RUBRIC = "brief"', 'RUBRIC = "worked examples"'),
    "meta_agent.py": ('PRIORITY = "random"', 'PRIORITY = "inspect failures"'),
    "IMPROVEMENTS_LOG.md": ("Empty notebook", "Reviewed an incomplete justification"),
    "utils/response_parser.py": ('MODE = "plain"', 'MODE = "structured"'),
}
# The neither arm starts from pristine files. Resetting both named modules in
# a supplied lineage would retain the shared files and would be a fifth arm.
ARMS = {"neither": None, "task": ["meta_agent.py"], "meta": ["task_agent.py"], "both": []}


def load_filter(source_file):
    name = "filter_patch_by_files"
    return extract(source_file, SOURCE, SHA256, [name], {"__builtins__": {"any": any}})[name]


def fixture_patch():
    parts = []
    for name, (before, after) in FILES.items():
        parts.append(f"diff --git a/{name} b/{name}\n")
        parts.extend(difflib.unified_diff([before + "\n"], [after + "\n"],
                                          fromfile="a/" + name, tofile="b/" + name))
    return "".join(parts)


def probe(source_file=None):
    original_filter = load_filter(source_file)
    full_patch = fixture_patch()
    rows = []
    for arm, excluded in ARMS.items():
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for name, (before, _) in FILES.items():
                path = folder / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes((before + "\n").encode())
            patch = original_filter(full_patch, excluded) if excluded is not None else ""
            if patch.strip():
                subprocess.run(["git", "apply", "--no-index", "--whitespace=error", "-"],
                               input=patch.encode(), cwd=folder, check=True)
            changed = [name for name, (_, after) in FILES.items()
                       if (folder / name).read_text(encoding="utf-8") == after + "\n"]
            expected = [] if excluded is None else [name for name in FILES if name not in excluded]
            if changed != expected:
                raise AssertionError(f"{arm}: expected {expected}, observed {changed}")
            rows.append({"arm": arm, "changed_files": changed})
    return {"revision": REVISION, "upstream_sha256": SHA256, "files": list(FILES), "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream-file", type=Path, help="Optional exact upstream file for offline use")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = probe(args.upstream_file)
    result = (json.dumps(report, indent=2) + "\n").encode()
    if args.check:
        if args.output.read_bytes() != result:
            raise SystemExit("Published filter results differ")
    else:
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_bytes(result)
    for row in report["rows"]:
        print(row["arm"], ", ".join(row["changed_files"]) or "(pristine)")
