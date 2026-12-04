#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

case "${1:-}" in
  experiments)
    python -m unittest discover -s tests -v
    python -m hyperlab --check
    python -m hyperlab.source_selection --check
    python paper_replay/replay.py --check
    ;;
  upstream)
    work=$(mktemp -d)
    trap 'rm -rf -- "$work"' EXIT
    git init --quiet "$work/upstream"
    upstream=(git -C "$work/upstream")
    "${upstream[@]}" remote add origin https://github.com/facebookresearch/HyperAgents.git
    release=1fc0eca630418512d47e6d25fda6e3fa63166354
    selector=59a68f672dfb92c74aeb7e61535d776fb36e172d
    "${upstream[@]}" fetch --quiet --depth=1 --filter=blob:none origin "$release" "$selector"
    "${upstream[@]}" show "$release:utils/gl_utils.py" > "$work/components.py"
    "${upstream[@]}" show "$selector:analysis/transfer_utils.py" > "$work/growth.py"
    python component_probe/check.py --check --upstream-file "$work/components.py"
    python component_probe/growth.py --upstream-file "$work/growth.py"
    python paper_replay/check_release.py "$work/upstream"
    ;;
  *)
    echo "Usage: bash ci/verify.sh {experiments|upstream}" >&2
    exit 2
    ;;
esac
