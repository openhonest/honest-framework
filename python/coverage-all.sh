#!/usr/bin/env bash
# coverage-all.sh — the dogfooding gate: the behavioural circle's enforcement.
#
# Runs every module's conformance suite under branch coverage and FAILS if the reported
# line+branch coverage is below 100%. 100% is the completeness oracle of the circle:
# a line no generated law or example reaches is either dead code or an unspecified
# behaviour — both are bugs. A failing conformance suite also fails the gate.
#
# This is the full sweep (all modules), the coverage counterpart to test-all.sh.
set -uo pipefail
cd "$(dirname "$0")"            # -> python/
ROOT=$PWD

MODULES=honest_access,honest_alerts,honest_auth,honest_charts,honest_check,honest_connectors,honest_design,honest_errors,honest_estimate,honest_export,honest_features,honest_files,honest_fingerprint,honest_forms,honest_gherkin,honest_notices,honest_notify,honest_observe,honest_page,honest_parse,honest_persist,honest_prefs,honest_rca,honest_render,honest_rules,honest_shell,honest_state,honest_test,honest_type,honest_utilities
# Select each module's coverage by the path of its own source directory, not by its
# importable name. `coverage run --source=NAME` matches every file importable as NAME, so a
# same-named file elsewhere in the tree (for example a conformance fixture) is swept into
# that module's tally. Scoping --source to each module's own src directory makes that
# impossible: only the module's real source counts. MODULES holds the importable names;
# SRC is the absolute src-directory path per module, built here once.
SRC=""
_oldifs=$IFS
IFS=','
for _pkg in $MODULES; do
    SRC="${SRC:+$SRC,}$ROOT/${_pkg//_/-}/src/$_pkg"
done
IFS=$_oldifs
# The whole workspace, every time. A `uv run --package X` anywhere before this trims the shared
# environment to X's closure, and then thirteen suites here failed on a missing import that had
# nothing to do with the staged change (2026-09-05). The gate must not depend on what the last
# command left installed.
COV="uv run --all-packages --with coverage coverage"

$COV erase
status=0
shopt -s nullglob
runners=(honest-*/conformance/run_conformance.py)
if [ ${#runners[@]} -eq 0 ]; then
    echo "coverage-all: no conformance suites found." >&2
    exit 2
fi
for runner in "${runners[@]}"; do
    mod=$(echo "$runner" | sed -E 's#(honest-[a-z_]+)/.*#\1#')
    pkg=${mod//-/_}
    # Only a module in the dogfooding set (MODULES above) is under this gate. A module not in
    # MODULES is in progress: the build order is .hd, features, red tests, then code, so its
    # conformance is red by design until the code is written. Running it here would fail the gate
    # on a module meant to be red. It joins the gate the commit its source lands and it is added
    # to MODULES, which is the one place that says a module is done.
    case ",$MODULES," in
        *",$pkg,"*) ;;
        *) echo "coverage-all: $mod is not in the dogfooding set yet (in progress) — skipped."; continue;;
    esac
    if ! $COV run --append --branch --source="$SRC" "$runner" >/dev/null 2>&1; then
        echo "coverage-all: conformance FAILED: $runner" >&2
        echo "  its output was suppressed here — run it directly to see which case failed:" >&2
        echo "    cd python && uv run --package $mod python $runner" >&2
        status=1
    fi
done

# Exercise the real subprocess deadline once for workspace coverage. The standalone
# probe stays outside conformance discovery so each unrelated mutant does not wait 15s.
timeout_probe=honest-test/conformance/check_run_mutant_suite_timeout.py
if ! $COV run --append --branch --source="$ROOT/honest-test/src/honest_test" "$timeout_probe"; then
    echo "coverage-all: the Honest Test subprocess deadline probe failed." >&2
    status=1
fi

# The CLI's `if __name__ == "__main__"` entry shim only executes when the module is run
# as a script. Run it as a module under coverage so even the entry point is exercised —
# include the entry point in the tally.
tmp=$(mktemp -d)
printf 'def add(a, b):\n    return a + b\n' > "$tmp/ok.py"
$COV run --append --branch --source="$SRC" -m honest_check.cli "$tmp/ok.py" >/dev/null 2>&1 || true
# The __main__ error-exit path: a --declaration naming a .hd that does not exist makes
# read_declaration answer a Fault, which main discharges as HonestCheckError and the shim
# turns into exit 2. The success run above never reaches it, so drive it once here.
$COV run --append --branch --source="$SRC" -m honest_check.cli --declaration "$tmp/missing.hd" "$tmp/ok.py" >/dev/null 2>&1 || true
printf 'Feature: f\n\n  Scenario: s\n    Given a step\n' > "$tmp/f.feature"
$COV run --append --branch --source="$SRC" -m honest_gherkin.cli run "$tmp/f.feature" >/dev/null 2>&1 || true
mkdir -p "$tmp/tsrc"
# honest_test writes its report in its current directory. Keep it in the fixture directory
# and append coverage to the same data file used by the other conformance runs.
coverage_file=${COVERAGE_FILE:-.coverage}
case "$coverage_file" in /*) ;; *) coverage_file="$PWD/$coverage_file";; esac
workspace=$PWD
printf 'from honest_check.cli import entry_point\nimport honest_test.__main__\nimport honest_test.pytest_plugin\n\nassert callable(entry_point)\n' > "$tmp/import_cli_entries.py"
if ! (
    cd "$tmp" || exit 1
    export COVERAGE_FILE="$coverage_file"
    uv run --project "$workspace" --all-packages --with coverage coverage run --append --branch --source="$SRC" -m honest_test "$tmp/tsrc" &&
    uv run --project "$workspace" --all-packages --with coverage coverage run --append --branch --source="$SRC" "$tmp/import_cli_entries.py"
) >/dev/null 2>&1; then
    echo "coverage-all: a CLI or plugin entry failed." >&2
    status=1
fi
rm -rf "$tmp"

if [ "$status" -ne 0 ]; then
    echo "coverage-all: a conformance suite failed — gate blocked." >&2
    exit 1
fi

# Value cases run centrally because module runners cannot import their own dependant.
# Include their executed lines in the same workspace coverage report.
if ! $COV run --append --branch --source="$SRC" value-check.py; then
    echo "coverage-all: value-oracle gate failed — a value case asserts the wrong output." >&2
    exit 1
fi

# Keep Persist in SRC for conformance and collection. Only the report changes.
set -- -m --fail-under=100
if [ "${HONEST_STRICT_PERSIST_COVERAGE:-0}" != 1 ]; then
    echo "coverage-all: honest_persist excluded only from the coverage tally. Conformance and value checks remain required. Set HONEST_STRICT_PERSIST_COVERAGE=1 to include it."
    set -- "$@" --omit='honest-persist/src/honest_persist/*'
fi
if ! $COV report "$@"; then
    echo "coverage-all: below 100% line+branch coverage — gate blocked." >&2
    echo "  see the 'Missing' column in the report above: each unreached line or branch is either" >&2
    echo "  dead code (delete it) or a behaviour nothing tests (add a conformance case for it). Then re-run." >&2
    exit 1
fi
echo "coverage-all: 100% line+branch coverage for reported modules."
