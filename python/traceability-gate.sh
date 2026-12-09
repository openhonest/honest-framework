#!/usr/bin/env bash
# Check declaration ownership and provenance against the Git index.
set -euo pipefail
root=$(git rev-parse --show-toplevel)
cd "$root"
exec uv run --project "$root/python" --package honest-check python "$root/python/traceability_check.py"
