import argparse
import json
from pathlib import Path

from .experiment import SEEDS, run


def main():
    parser = argparse.ArgumentParser(description="Run the Hyperagents transfer ablation")
    parser.add_argument("--seeds", type=int, nargs="+", default=SEEDS)
    parser.add_argument("--output", type=Path, default=Path("docs/data/report.json"))
    parser.add_argument("--check", action="store_true", help="Verify an existing report byte for byte")
    args = parser.parse_args()
    report = run(args.seeds)
    payload = (json.dumps(report, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    if args.check:
        if not args.output.exists() or args.output.read_bytes() != payload:
            parser.exit(1, "Saved report differs from the recomputed experiment.\n")
        print("Verified report byte for byte.")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(payload)
    for row in report["summary"]:
        print(f"{row['arm']:7s} median test imp@16 {row['median_imp']:+.4f}  mean final {row['mean_final']:.4f}")


if __name__ == "__main__":
    main()
