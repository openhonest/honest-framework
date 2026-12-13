# scenario: run_suite drives the whole CLI run from source directory to report
# scenario: run_suite applies exact mutation spans in source with non-ASCII characters
# scenario: run_suite returns a parse Fault before importing any module
# inherits: hd=python/honest-test/honest-test.hd::run_suite -> feature=specs/features/honest-test.feature::run_suite drives the whole CLI run from source directory to report
# inherits: hd=python/honest-test/honest-test.hd::run_suite -> feature=specs/features/honest-test.feature::run_suite applies exact mutation spans in source with non-ASCII characters
# inherits: hd=python/honest-test/honest-test.hd::run_suite -> feature=specs/features/honest-test.feature::run_suite returns a parse Fault before importing any module
"""honest-test conformance: run_suite, the CLI orchestrator.

run_suite drives the whole run over a source directory and returns a RunReport,
or passes a Fault outward when the module source does not parse for mutation
(.hd run_suite note; feature "run_suite drives the whole CLI run"). This probe
drives it over two tiny real temp source directories it creates — one trivial and
parseable, one that does not parse — and checks the shape of what comes back.

No classes, no mocks. The subject modules are real files written to a temp dir;
the function called is the real honest_test.run_suite. honest-test's own Fault is
a dict carrying "problem" and "remedy" (.hd type Fault), recognized by that shape.
"""

import json
from contextlib import nullcontext
import os
import sys
import tempfile
from pathlib import Path

from honest_test import adversarial_neighbors
from _cleanup_control import run_suite

_FIXTURES = Path(__file__).parent / "fixtures"


def _is_fault(value):
    return isinstance(value, dict) and "problem" in value and "remedy" in value


_RUNREPORT_FIELDS = (
    "chains",
    "links",
    "vocabularies",
    "permutations",
    "failures",
    "adversarial_rejected",
    "warnings",
    "coverage",
    "mutation_caught",
    "mutation_total",
)

_COUNT_FIELDS = (
    "chains",
    "links",
    "vocabularies",
    "permutations",
    "failures",
    "adversarial_rejected",
    "warnings",
    "mutation_caught",
    "mutation_total",
)


def _run_in(src_dir, work_dir=None):
    """Call run_suite from a throwaway working directory so any coverage.json or
    scaffolding the run writes lands in temp space, not the project tree."""
    with (tempfile.TemporaryDirectory() if work_dir is None else nullcontext(work_dir)) as work:
        start = os.getcwd()
        os.chdir(work)
        try:
            result = run_suite(src_dir)
            if "coverage" in result:
                recorded = json.loads(Path("coverage.json").read_text(encoding="utf-8"))
                if recorded != result["coverage"]:
                    raise AssertionError(f"stored coverage differs from the run report: {recorded!r}")
            return result
        finally:
            os.chdir(start)


def _run_value_fixture(source, work_dir=None):
    # These probes exercise loaded declarations. Keep their fixture source out of
    # nested mutation so the tests that assert mutation outcomes stay in control of it.
    root = Path(source)
    module, = root.glob("*.py")
    with tempfile.TemporaryDirectory() as work:
        scan = Path(work, "scan")
        scan.mkdir()
        imported = f"_fixture_{module.stem}"
        Path(work, f"{imported}.py").write_bytes(module.read_bytes())
        (scan / module.name).write_text(f"from {imported} import *\n", encoding="utf-8")
        for name in ("honest-test.toml", f"{module.stem}.hd"):
            sidecar = root / name
            if sidecar.is_file():
                (scan / name).write_bytes(sidecar.read_bytes())
        sys.path.insert(0, work)
        try:
            return _run_in(str(scan), work_dir)
        finally:
            sys.path.remove(work)
            sys.modules.pop(imported, None)


def probe_run_suite():
    """A trivial parseable source directory runs to a RunReport carrying the nine
    declared fields with integer counts and a CoverageReport; a source directory
    whose module does not parse comes back as a Fault passed outward, never raised."""
    bad = []

    with tempfile.TemporaryDirectory() as src_dir:
        with open(os.path.join(src_dir, "trivial.py"), "w") as handle:
            handle.write('GREETING = "hi"\n')
        report = _run_in(src_dir)

        if _is_fault(report):
            bad.append(f"a trivial parseable source dir should run, got fault {report}")
        elif not isinstance(report, dict):
            bad.append(f"run_suite should return a RunReport dict, got {report!r}")
        else:
            for field in _RUNREPORT_FIELDS:
                if field not in report:
                    bad.append(f"RunReport is missing field {field!r}: {report}")
            for field in _COUNT_FIELDS:
                if field in report and not isinstance(report[field], int):
                    bad.append(f"RunReport.{field} should be an int, got {report.get(field)!r}")
            expected_counts = {
                "chains": 0, "links": 0, "vocabularies": 0, "permutations": 0,
                "failures": 0, "adversarial_rejected": 0, "warnings": 0,
                "mutation_caught": 0, "mutation_total": 1,
            }
            actual_counts = {key: report.get(key) for key in expected_counts}
            if actual_counts != expected_counts:
                bad.append(f"trivial source counts: got {actual_counts!r}, expected {expected_counts!r}")
            coverage = report.get("coverage")
            if not isinstance(coverage, dict) or "version" not in coverage:
                bad.append(f"RunReport.coverage should be a CoverageReport dict with a version: {coverage!r}")

    with tempfile.TemporaryDirectory() as src_dir:
        source = Path(src_dir) / "single_case.py"
        source.write_text(
            'from honest_type import vocabulary\nchoice = vocabulary({"choice": {"a"}})\n'
            'empty = vocabulary({"empty_slot": set()})\n'
        )
        single = _run_in(src_dir)
        observed = single.get("coverage", {}).get("vocabularies")
        if observed != {
            "0": {"total": 1, "exercised": 1, "pct": 100},
            "1": {"total": 0, "exercised": 0, "pct": 0},
        }:
            bad.append(f"Expected one fully covered case and one empty Set product: {observed!r}")

    with tempfile.TemporaryDirectory() as src_dir:
        source = Path(src_dir) / "repeated_literal.py"
        source.write_text('print("value" == "value")\n')
        repeated = _run_in(src_dir)
        if repeated.get("mutation_caught") != 3 or repeated.get("mutation_total") != 3:
            bad.append(f"each of the three mutations must alter one site and change output: {repeated!r}")

    with tempfile.TemporaryDirectory() as src_dir:
        with open(os.path.join(src_dir, "broken.py"), "w") as handle:
            handle.write("def (:=!! @#$%\n")
        result = _run_in(src_dir)

        if not _is_fault(result):
            bad.append(f"a source that does not parse should come back as a Fault passed outward, got {result!r}")
        else:
            if not result.get("problem"):
                bad.append(f"the Fault should state the problem in a sentence: {result}")
            if not result.get("remedy"):
                bad.append(f"the Fault should state the remedy: {result}")

    # run_suite must actually run the honesty checks over the links it discovers, not
    # report a blanket 0. Two example adopter surfaces prove it: the honest one has no
    # dishonest link and must report 0 failures; the dishonest one mutates its manifest
    # and must report at least one.
    honest = _run_value_fixture(_FIXTURES / "adopter_honest")
    if _is_fault(honest):
        bad.append(f"the honest adopter should run to a report, got fault {honest}")
    elif not isinstance(honest, dict):
        bad.append(f"the honest adopter should run to a RunReport, got {honest!r}")
    else:
        if honest.get("links", 0) < 1:
            bad.append(f"run_suite should discover the honest adopter's links, found {honest.get('links')!r}")
        if honest.get("permutations") != 6:
            bad.append(f"the honest adopter's three actions and two roles yield six permutations: {honest!r}")
        coverage = honest["coverage"]["vocabularies"]
        if coverage != {"0": {"total": 6, "exercised": 6, "pct": 100}}:
            bad.append(f"honest adopter coverage must record all six vocabulary products, got {coverage!r}")
        if honest.get("failures") != 0:
            bad.append(f"the honest adopter has no dishonest link, so failures should be 0, got {honest.get('failures')!r}")

    dishonest = _run_value_fixture(_FIXTURES / "adopter_dishonest")
    if _is_fault(dishonest):
        bad.append(f"the dishonest adopter should run to a report, got fault {dishonest}")
    elif not isinstance(dishonest, dict):
        bad.append(f"the dishonest adopter should run to a RunReport, got {dishonest!r}")
    elif dishonest.get("failures", 0) < 1:
        bad.append(
            "run_suite must run the honesty checks: the dishonest adopter mutates its "
            f"manifest, so failures should be >= 1, got {dishonest.get('failures')!r}"
        )

    # A boundary link and a link with no vocabulary are both skipped, so this adopter runs
    # to a report with zero failures and does not crash. Its boundary link even mutates its
    # manifest: running honesty over it would wrongly fault it, and enumerate_sets(None)
    # would raise — the skip guard is what this pins.
    boundary = _run_value_fixture(_FIXTURES / "adopter_boundary")
    if _is_fault(boundary):
        bad.append(f"the boundary adopter should run to a report, got fault {boundary}")
    elif not isinstance(boundary, dict):
        bad.append(f"the boundary adopter should run to a RunReport, got {boundary!r}")
    else:
        if boundary.get("links", 0) < 2:
            bad.append(f"run_suite should discover both of the boundary adopter's links, found {boundary.get('links')!r}")
        if boundary.get("failures") != 0:
            bad.append(
                "a boundary link and a vocabulary-less link are both skipped, so failures "
                f"should be 0, got {boundary.get('failures')!r}"
            )

    # run_suite must discover chains and drive the chain-contract check (§4.6) over them.
    # The honest chain's join holds, so it reports 0 failures; the dishonest chain's
    # downstream link rejects a valid upstream output with a server fault, so it reports
    # at least one.
    chain_ok = _run_value_fixture(_FIXTURES / "adopter_chain_honest")
    if _is_fault(chain_ok):
        bad.append(f"the honest-chain adopter should run to a report, got fault {chain_ok}")
    elif not isinstance(chain_ok, dict):
        bad.append(f"the honest-chain adopter should run to a RunReport, got {chain_ok!r}")
    else:
        if chain_ok.get("chains", 0) < 1:
            bad.append(f"run_suite should discover the honest adopter's chain, found {chain_ok.get('chains')!r}")
        if chain_ok.get("failures") != 0:
            bad.append(f"the honest chain's join holds, so failures should be 0, got {chain_ok.get('failures')!r}")

    chain_broken = _run_value_fixture(_FIXTURES / "adopter_chain_dishonest")
    if _is_fault(chain_broken):
        bad.append(f"the dishonest-chain adopter should run to a report, got fault {chain_broken}")
    elif not isinstance(chain_broken, dict):
        bad.append(f"the dishonest-chain adopter should run to a RunReport, got {chain_broken!r}")
    else:
        if chain_broken.get("chains", 0) < 1:
            bad.append(f"run_suite should discover the dishonest adopter's chain, found {chain_broken.get('chains')!r}")
        if chain_broken.get("failures", 0) < 1:
            bad.append(
                "run_suite must drive the chain-contract check: the dishonest chain's "
                f"downstream link rejects a valid output with a server fault, so failures should be >= 1, got {chain_broken.get('failures')!r}"
            )

    # A chain whose upstream link declares no vocabulary cannot be contract-checked: it is
    # discovered but skipped, so run_suite runs to a report with zero failures and does not
    # crash on enumerate_test_cases(None).
    chain_untyped = _run_value_fixture(_FIXTURES / "adopter_chain_untyped")
    if _is_fault(chain_untyped):
        bad.append(f"the untyped-chain adopter should run to a report, got fault {chain_untyped}")
    elif not isinstance(chain_untyped, dict):
        bad.append(f"the untyped-chain adopter should run to a RunReport, got {chain_untyped!r}")
    else:
        if chain_untyped.get("chains", 0) < 1:
            bad.append(f"run_suite should discover the untyped adopter's chain, found {chain_untyped.get('chains')!r}")
        if chain_untyped.get("failures") != 0:
            bad.append(f"a chain with no upstream vocabulary is skipped, so failures should be 0, got {chain_untyped.get('failures')!r}")

    with tempfile.TemporaryDirectory() as src_dir:
        source = Path(src_dir) / "upstream_fault.py"
        source.write_text(
            "from honest_type import binding, chain, fault, link, vocabulary\n"
            "access = vocabulary({'action': {'read'}})\n"
            "bind = binding({'action': 'action'})\n"
            "@link(accepts=access, binds=bind)\n"
            "def reject(manifest):\n"
            "    return fault('invalid_input', 'input is invalid', 'client', [], {})\n"
            "@link(accepts=access, binds=bind)\n"
            "def downstream(manifest):\n"
            "    return dict(manifest)\n"
            "pipeline = chain(reject, downstream)\n",
            encoding="utf-8",
        )
        upstream_fault = _run_value_fixture(src_dir)
    actual_upstream = (upstream_fault.get("chains"), upstream_fault.get("failures"))
    if actual_upstream != (1, 0):
        bad.append(f"an upstream fault does not constitute a failed chain join, got {actual_upstream!r}")

    with tempfile.TemporaryDirectory() as src_dir:
        source = Path(src_dir) / "observed_change.py"
        source.write_text("print(0)\n", encoding="utf-8")
        observed_change = _run_in(src_dir)
    actual_mutation = (observed_change.get("mutation_caught"), observed_change.get("mutation_total"))
    if actual_mutation != (2, 2):
        bad.append(f"both generated changes alter the observed output, got caught and total {actual_mutation!r}")

    # run_suite must discover state machines and drive the §5 checks over them. A valid
    # machine driven with honest-type's correct transition cannot fail, so the observable
    # is the adversarial-rejection count: every adversarial neighbor of a state or event
    # is correctly rejected, so adversarial_rejected is non-zero and failures stays 0.
    machine = _run_value_fixture(_FIXTURES / "adopter_machine")
    if _is_fault(machine):
        bad.append(f"the machine adopter should run to a report, got fault {machine}")
    elif not isinstance(machine, dict):
        bad.append(f"the machine adopter should run to a RunReport, got {machine!r}")
    else:
        if machine.get("failures") != 0:
            bad.append(f"a valid machine cannot fail the state-machine checks, so failures should be 0, got {machine.get('failures')!r}")
        if machine.get("adversarial_rejected", 0) < 1:
            bad.append(
                "run_suite must drive the state-machine checks: a valid machine's adversarial "
                f"neighbors are all rejected, so adversarial_rejected should be > 0, got {machine.get('adversarial_rejected')!r}"
            )

    # Both state names are legal, but each is an adversarial neighbor of the other.
    # The real transition boundary therefore cannot reject those two inputs as invalid.
    with tempfile.TemporaryDirectory() as src_dir:
        module = Path(src_dir) / "overlap_machine.py"
        module.write_text(
            "from honest_type import state_machine\n"
            "order_machine = state_machine({'bat', 'cat'}, {'go', 'no'}, "
            "{('bat', 'go'): 'cat'}, 'bat')\n",
            encoding="utf-8",
        )
        overlap = _run_value_fixture(src_dir)
    total_neighbors = sum(len(adversarial_neighbors(name)) for name in ("bat", "cat", "go", "no"))
    expected_overlap = (0, total_neighbors - 4)
    actual_overlap = (overlap.get("failures"), overlap.get("adversarial_rejected"))
    if actual_overlap != expected_overlap:
        bad.append(f"overlapping states and events: got {actual_overlap!r}, expected {expected_overlap!r}")

    # run_suite must drive the boundary-isolation check (§4.4): a non-boundary link that
    # performs I/O raises an io_detected warning. The dishonest adopter opens a file, so it
    # reports at least one warning; the honest adopter does no I/O, so it reports zero.
    io_bad = _run_value_fixture(_FIXTURES / "adopter_io_dishonest")
    if _is_fault(io_bad):
        bad.append(f"the io-dishonest adopter should run to a report, got fault {io_bad}")
    elif not isinstance(io_bad, dict):
        bad.append(f"the io-dishonest adopter should run to a RunReport, got {io_bad!r}")
    elif io_bad.get("warnings", 0) < 1:
        bad.append(
            "run_suite must drive boundary isolation: a non-boundary link that opens a file "
            f"should raise an io_detected warning, so warnings should be >= 1, got {io_bad.get('warnings')!r}"
        )

    with tempfile.TemporaryDirectory() as src_dir:
        source = Path(src_dir) / "one_case.py"
        source.write_text(
            "from honest_type import link, vocabulary\n"
            "access = vocabulary({'action': {'read'}})\n"
            "@link(accepts=access)\n"
            "def load(manifest):\n"
            "    with open(__file__):\n"
            "        pass\n"
            "    return dict(manifest)\n",
            encoding="utf-8",
        )
        single = _run_value_fixture(src_dir)
        if single.get("permutations") != 1 or single.get("warnings") != 1:
            bad.append(f"run_suite must monitor the only case of a link: {single!r}")

    io_ok = _run_value_fixture(_FIXTURES / "adopter_honest")
    if isinstance(io_ok, dict) and io_ok.get("warnings") != 0:
        bad.append(f"the honest adopter does no I/O or nondeterminism, so warnings should be 0, got {io_ok.get('warnings')!r}")

    # run_suite must drive the non-determinism check (§4.5): a non-boundary link that calls
    # a non-deterministic source (the clock) raises a nondeterminism_detected warning. The
    # link ignores the value, so its result stays stable and the purity check passes — only
    # call_monitor catches it, which is the point of §4.5.
    nd_bad = _run_value_fixture(_FIXTURES / "adopter_nd_dishonest")
    if _is_fault(nd_bad):
        bad.append(f"the nondeterminism-dishonest adopter should run to a report, got fault {nd_bad}")
    elif not isinstance(nd_bad, dict):
        bad.append(f"the nondeterminism-dishonest adopter should run to a RunReport, got {nd_bad!r}")
    elif nd_bad.get("warnings", 0) < 1:
        bad.append(
            "run_suite must drive non-determinism detection: a non-boundary link that reads "
            f"the clock should raise a nondeterminism_detected warning, so warnings should be >= 1, got {nd_bad.get('warnings')!r}"
        )

    with tempfile.TemporaryDirectory() as src_dir:
        source = Path(src_dir) / "process_link.py"
        template = (
            "import os\n"
            "from honest_type import link, vocabulary\n"
            "space = vocabulary({{'action': {{'read'}}}})\n"
            "@link(accepts=space{boundary})\n"
            "def inspect_process(manifest):\n"
            "    os.{call}\n"
            "    return dict(manifest)\n"
        )
        for call, boundary, expected in (
            ("getpid()", "", 1),
            ("getpid()", ", boundary=True", 0),
            ("fspath('inert')", "", 0),
        ):
            source.write_text(template.format(call=call, boundary=boundary), encoding="utf-8")
            report = _run_value_fixture(src_dir)
            if report.get("warnings") != expected:
                bad.append(f"expected {expected} warnings for {call}{boundary}, got {report!r}")

    return bad


def probe_run_suite_monitor_samples():
    with tempfile.TemporaryDirectory() as fixture_dir:
        source_dir = Path(fixture_dir, "source")
        source_dir.mkdir()
        fixture_name = "_monitor_sampling_fixture"
        Path(fixture_dir, f"{fixture_name}.py").write_text(
            "import os\n"
            "from honest_type import link, vocabulary\n"
            "space = vocabulary({'action': {'a', 'b'}})\n"
            "empty = vocabulary({'action': set()})\n"
            "@link(accepts=space)\n"
            "def sampled(manifest):\n"
            "    if manifest['action'] == 'a':\n"
            "        os.getpid()\n"
            "        with open(__file__):\n"
            "            pass\n"
            "    return dict(manifest)\n"
            "@link(accepts=empty)\n"
            "def unsampled(manifest):\n"
            "    raise AssertionError('an empty vocabulary supplies no manifest')\n",
            encoding="utf-8",
        )
        Path(source_dir, "sample_links.py").write_text(
            f"from {fixture_name} import empty, sampled, space, unsampled\n",
            encoding="utf-8",
        )
        sys.path.insert(0, fixture_dir)
        try:
            report = _run_in(str(source_dir))
        finally:
            sys.path.remove(fixture_dir)
            sys.modules.pop(fixture_name, None)
        if report.get("links") != 2 or report.get("permutations") != 2 or report.get("warnings") != 2:
            return [f"both monitors must sample the first case and skip the empty vocabulary: {report!r}"]
    return []


def probe_run_suite_purity_and_config():
    bad = []
    with tempfile.TemporaryDirectory() as src_dir:
        Path(src_dir, "changing.py").write_text(
            "from itertools import count\n"
            "from honest_type import binding, link, vocabulary\n"
            "accepts = vocabulary({'item': {'one'}})\n"
            "binds = binding({'item': 'seen'})\n"
            "answers = count()\n"
            "@link(accepts=accepts, binds=binds)\n"
            "def changing(manifest): return next(answers)\n",
            encoding="utf-8",
        )
        report = _run_value_fixture(src_dir)
        if report.get("failures") != 1:
            bad.append(f"a non-boundary link returning distinct answers must produce a failure: {report!r}")

    with tempfile.TemporaryDirectory() as src_dir:
        Path(src_dir, "honest-test.toml").write_text("predicates = false\n", encoding="utf-8")
        try:
            _run_in(src_dir)
        except AttributeError:
            pass
        else:
            bad.append("a non-table predicate configuration must not be treated as an empty table")

    return bad


def probe_run_suite_non_ascii_mutation_spans():
    """Scenario: Mutation spans stay correct when the source contains a non-ASCII
    character. accent.py holds the 2-byte character é ahead of three mutable sites, so
    a span index that mixes byte offsets with character offsets misplaces every site
    after it. With correct spans the run reports four mutations, two of them caught."""
    bad = []

    with tempfile.TemporaryDirectory() as src_dir:
        source = Path(src_dir) / "accent.py"
        source.write_bytes("é = 1; shown = 1; print(shown)\n".encode("utf-8"))
        report = _run_in(src_dir)

    if _is_fault(report):
        bad.append(f"a source with a non-ASCII character should run to a RunReport, got fault {report}")
    elif not isinstance(report, dict):
        bad.append(f"run_suite should return a RunReport dict, got {report!r}")
    else:
        if report.get("mutation_total") != 4:
            bad.append(f"accent.py should yield mutation_total 4, got {report.get('mutation_total')!r}")
        if report.get("mutation_caught") != 2:
            bad.append(f"accent.py should yield mutation_caught 2, got {report.get('mutation_caught')!r}")

    with tempfile.TemporaryDirectory() as src_dir:
        source = Path(src_dir) / "single.py"
        source.write_text("shown = 1\nprint(shown)\n", encoding="utf-8")
        report = _run_in(src_dir)
        result = report.get("mutation_total"), report.get("mutation_caught")
        if result != (2, 2):
            bad.append(f"the one-site source must retain both catches, got {result!r}")

    return bad


def probe_run_suite_parse_fault_before_import():
    """Scenario: run_suite returns a parse Fault before importing any module. a_valid.py
    writes import_sentinel.txt into its own directory when imported; b_malformed.py does
    not parse. The run must return a Fault, and the sentinel must not exist, because
    parsing every module comes before importing any of them."""
    bad = []

    with tempfile.TemporaryDirectory() as src_dir:
        sentinel = Path(src_dir) / "import_sentinel.txt"
        valid = Path(src_dir) / "a_valid.py"
        valid.write_text(
            "from pathlib import Path\n"
            f"Path({str(sentinel)!r}).write_text('imported', encoding='utf-8')\n",
            encoding="utf-8",
        )
        malformed = Path(src_dir) / "b_malformed.py"
        malformed.write_text("def (:=!! @#$%\n", encoding="utf-8")

        result = _run_in(src_dir)

        if not _is_fault(result):
            bad.append(f"a malformed module should come back as a Fault passed outward, got {result!r}")
        if sentinel.exists():
            bad.append(
                "a parse Fault must stop the run before any module is imported, but "
                "a_valid.py was imported and created import_sentinel.txt"
            )

    return bad


def probe_chain_idempotency():
    with tempfile.TemporaryDirectory() as source:
        module = Path(source) / "pipeline.py"
        module.write_text(
            "from honest_type import chain, link\n"
            "from honest_type.vocabulary import vocabulary\n"
            'vocab = vocabulary({"choice": {"a"}})\n'
            "@link(accepts=vocab, binds=dict(choice='choice'), boundary=False)\n"
            "def entry(manifest):\n"
            "    return manifest\n"
            "def changing(manifest):\n"
            "    return dict(value=object())\n"
            "pipeline = chain(chain(entry), changing)\n",
            encoding="utf-8",
        )
        report = _run_value_fixture(source)
        named = [item for item in report.get("findings", ()) if item["code"] == "not_idempotent"]
        if len(named) != 1 or named[0]["location"] != "pipeline" or report["failures"] != 1:
            return [f"expected one idempotency failure identifying pipeline, got {report!r}"]

        text = module.read_text(encoding="utf-8")
        module.write_text(text.replace("boundary=False", "boundary=True"), encoding="utf-8")
        exempt = _run_value_fixture(source)
        if exempt.get("failures") != 0:
            return [f"boundary chain should be exempt, got {exempt!r}"]

        module.write_text(text.replace("object()", "manifest"), encoding="utf-8")
        stable = _run_value_fixture(source)
        if stable.get("failures") != 0:
            return [f"stable chain should pass, got {stable!r}"]
    return []


def probe_registered_auth_honesty():
    with tempfile.TemporaryDirectory() as source:
        module = Path(source) / "app_auth.py"
        fixture = Path(__file__).resolve().parents[2] / "honest-auth/conformance/laws_ha_adjudicated.py"
        base = (
            "from pathlib import Path\n"
            "from runpy import run_path\n"
            "from honest_auth import empty_registry, register_auth_provider\n"
            f"fixture = run_path({str(fixture)!r})\n"
            "provider = fixture['provider'](answers=dict(expired=dict(user_id='u1')))\n"
            "generate = provider['test_token_generator']\n"
            "def with_context(token_class, context):\n"
            "    assert context['tenant'] == 'test'\n"
            "    return generate(token_class, context)\n"
            "provider['test_token_generator'] = with_context\n"
        )
        (Path(source) / "honest-test.toml").write_text(
            "[auth.context]\ntenant = 'test'\n", encoding="utf-8",
        )
        module.write_text(base + "auth_registry = empty_registry()\n", encoding="utf-8")
        absent = _run_value_fixture(source)
        if absent.get("failures") != 0:
            return [f"unregistered provider should be skipped, got {absent!r}"]

        registration = "registry = register_auth_provider(empty_registry(), provider)\nregistry_alias = registry\n"
        module.write_text(base + registration, encoding="utf-8")
        broken = _run_value_fixture(source)
        named = [item for item in broken.get("findings", ()) if item["code"] == "auth_honesty"]
        if len(named) != 1 or " expired " not in named[0]["message"] or named[0]["location"] != "synthetic":
            return [f"expected an auth failure naming the provider and expired class, got {broken!r}"]

        module.write_text(base.replace("answers=dict(expired=dict(user_id='u1'))", "") + registration, encoding="utf-8")
        sound = _run_value_fixture(source)
        if sound.get("failures") != 0:
            return [f"sound registered provider should pass, got {sound!r}"]
    return []


def probe_component_isolation():
    with tempfile.TemporaryDirectory() as source:
        module = Path(source) / "views.py"
        definition = (
            "loaded = []\n"
            "def startup(component):\n"
            "    fail = component['name'] in ('first',) or 'first' in loaded\n"
            "    loaded.append(component['name'])\n"
            "    if fail: raise RuntimeError('startup failed')\n"
            "first = dict(name='first', template='<b class=\"shared\">', routes=[dict(path='/same')], startup=startup)\n"
            "second = dict(name='second', template='<b class=\"shared\">', routes=[dict(path='/same')], startup=startup, __honest_component__='component')\n"
            "alias = second\n"
        )
        module.write_text(definition, encoding="utf-8")
        (Path(source) / "honest-test.toml").write_text(
            "[runner]\nsample_interval_seconds = 2.0\n", encoding="utf-8",
        )
        (Path(source) / "views.hd").write_text(
            "module views\n  expose component first\n  expose gate unrelated\n", encoding="utf-8",
        )
        report = _run_value_fixture(source)
        codes = sorted(item["code"] for item in report.get("findings", ()))
        expected = ["css_namespace_collision", "route_collision", "startup_cascade"]
        if codes != expected or report["failures"] != len(expected):
            return [f"expected CSS, route and startup failures, got {report!r}"]

        isolated = definition.replace(
            "name='second', template='<b class=\"shared\">', routes=[dict(path='/same')]",
            "name='second', template='<b class=\"second\">', routes=[dict(path='/second')]",
        ).replace(" or 'first' in loaded", "")
        module.write_text(isolated, encoding="utf-8")
        sound = _run_value_fixture(source)
        if sound.get("failures") != 0:
            return [f"independent component should survive the other startup failure, got {sound!r}"]
    return []


def probe_predicate_generation():
    from contextlib import redirect_stdout
    from io import StringIO
    from math import isfinite
    from unittest.mock import patch

    from honest_test import io_boundary

    with tempfile.TemporaryDirectory() as source:
        module = Path(source) / "predicates.py"
        module.write_text(
            "from honest_type import is_fault, predicate, vocabulary\n"
            "def numeric(token):\n"
            "    print('numeric', token)\n"
            "    return bool(float(token))\n"
            "def length(token):\n"
            "    print('length', len(token))\n"
            "    return len(token) == 3 and token.startswith('z')\n"
            "def external(token):\n"
            "    return token.startswith('x')\n"
            "def missing(token):\n"
            "    return token.endswith('y')\n"
            "def delegated(token):\n"
            "    is_fault(token)\n"
            "    return characters(token)\n"
            "characters = lambda token: (print('character', repr(token)), token.isalpha())[1]\n"
            "def integer(token): return (print('integer', token), token.startswith('x'))[1]\n"
            "def literal(token): return (print('literal', token), token == str(0.5))[1]\n"
            "def tiny(token): return (print('tiny', token), token == str(0.5))[1]\n"
            "def identity(fn): return fn\n"
            "@identity\n"
            "def whole(token): return (print('whole', token), int(token) == 2)[1]\n"
            "def scaled(token): return (print('scaled', token), int(token) == 2)[1]\n"
            "def unbounded(token): return len(token) > 100\n"
            "def throwing(token): return {}[token]\n"
            "def recursive(token): return recursive(token)\n"
            "def relocated(token): return len(token) == 2\n"
            "def undocumented(token): return token.startswith('undocumented')\n"
            "def empty_range(token): return 5 <= len(token) <= 3\n"
            "relocated.__code__ = relocated.__code__.replace(co_name='relocated_code')\n"
            "vocab = vocabulary(dict(numeric=predicate(numeric), length=predicate(length),"
            " external=predicate(external), missing=predicate(missing), delegated=predicate(delegated),"
            " throwing=predicate(throwing), invalid_limit=predicate(numeric), recursive=predicate(recursive),"
            " infinite_limit=predicate(numeric), negative_limit=predicate(numeric),"
            " imported=predicate(is_fault), builtin=predicate(str.isdigit), relocated=predicate(relocated),"
            " integer=predicate(integer), literal=predicate(literal), unbounded=predicate(unbounded),"
            " whole=predicate(whole), scaled=predicate(scaled), tiny=predicate(tiny),"
            " undocumented=predicate(undocumented), empty_range=predicate(empty_range)))\n"
            "alias = vocab\n",
            encoding="utf-8",
        )
        (Path(source) / "honest-test.toml").write_text(
            "[predicates.numeric]\nstrategy = 'fibonacci'\nlimit = 0.03\nnegative = false\n"
            "[predicates.external]\nvalid = ['xray']\ninvalid = ['xball', 'other']\n"
            "[predicates.integer]\nstrategy = 'fibonacci'\nlimit = 0.03\nfloat = true\nnegative = false\n"
            "[predicates.literal]\nstrategy = 'fibonacci'\nlimit = 0.03\nnegative = false\n"
            "[predicates.tiny]\nstrategy = 'fibonacci'\nlimit = 0.005\nnegative = false\n"
            "[predicates.scaled]\nstrategy = 'numeric'\nlimit = 1.5\n"
            "[predicates.invalid_limit]\nstrategy = 'fibonacci'\nlimit = 0.0\n"
            "[predicates.infinite_limit]\nstrategy = 'fibonacci'\nlimit = inf\n"
            "[predicates.negative_limit]\nstrategy = 'fibonacci'\nlimit = -1.0\n"
            "[predicates.throwing]\nstrategy = 'supplied_only'\nvalid = ['failure']\n"
            "[predicates.imported]\nstrategy = 'supplied_only'\ninvalid = ['value']\n"
            "[predicates.builtin]\nstrategy = 'supplied_only'\nvalid = ['1']\n",
            encoding="utf-8",
        )
        out = StringIO()
        # Keep source parsing and live declarations, and leave nested mutation to its own probes.
        generate = io_boundary.fibonacci_sequence

        def finite_fibonacci(limit, negative):
            if not isfinite(limit):
                raise AssertionError("a nonfinite setting must be rejected before generation")
            return generate(limit, negative)

        with (
            redirect_stdout(out),
            patch.object(io_boundary, "source_mutants", return_value=[]),
            patch.object(io_boundary, "fibonacci_sequence", side_effect=finite_fibonacci),
        ):
            report = _run_in(source)
        failures = sorted(item["location"] for item in report.get("findings", ()) if item["kind"] == "failure")
        warnings = [item["location"] for item in report.get("findings", ()) if item["kind"] == "warning"]
        if failures != ["external", "infinite_limit", "invalid_limit", "length", "negative_limit", "throwing"] or warnings != [
            "missing", "recursive", "relocated", "unbounded", "undocumented",
        ]:
            return [f"expected the predicate case failures and missing-values warnings, got {report!r}"]
        keyed = {item["location"]: item for item in report["findings"]}
        for name, message in (
            ("throwing", "Input 'failure' raised KeyError: 'failure'"),
            ("external", "Input 'xball' expected False, got True."),
        ):
            if (keyed[name]["code"], keyed[name]["message"]) != ("predicate_case_failed", message):
                return [f"incorrect finding for {name}: {keyed[name]!r}"]
        if (report["failures"], report["warnings"]) != (len(failures), len(warnings)):
            return [f"the report must count each predicate finding once: {report!r}"]
        for name in ("invalid_limit", "infinite_limit", "negative_limit"):
            if (keyed[name]["code"], keyed[name]["message"]) != (
                "predicate_case_failed", "Use a positive finite Fibonacci limit.",
            ):
                return [f"invalid configuration must retain its reported code and advice: {keyed[name]!r}"]
        if (keyed["unbounded"]["code"], keyed["unbounded"]["message"]) != (
            "missing_supplied_values", "Supply valid and invalid inputs in honest-test.toml.",
        ):
            return [f"unbounded length must request supplied values: {keyed['unbounded']!r}"]
        lines = out.getvalue().splitlines()
        for item in report["findings"]:
            rendered = f"  {item['code']} ({item['location']}): {item['message']}"
            if rendered not in lines:
                return [f"printed report omitted {rendered!r}"]
        character_cases = ("", "a", "A", "0", "a0", "é", "Ω", "١", "²", "_", " ")
        characters = [line for line in lines if line.startswith("character ")]
        if characters[-len(character_cases):] != [f"character {token!r}" for token in character_cases]:
            return [f"observed wrong character samples: {characters[-len(character_cases):]!r}"]
        integers = [line for line in lines if line.startswith("integer ")]
        expected_integers = ["integer 0.0", "integer 0.01", "integer 0.01", "integer 0.02", "integer 0.03"]
        negative_integers = ["integer -0.01", "integer -0.01", "integer -0.02", "integer -0.03"]
        if integers[-5:] != expected_integers or integers[-9:] == negative_integers + expected_integers:
            return [f"explicit float and nonnegative strategies must reach the predicate: {integers[-8:]!r}"]
        literals = [line for line in lines if line.startswith("literal ")]
        if literals[-5:] != [line.replace("integer", "literal", 1) for line in expected_integers]:
            return [f"floating syntax must select a decimal sequence: {literals[-5:]!r}"]
        tiny = [line for line in lines if line.startswith("tiny ")]
        if tiny[-2:] != ["tiny 0.0", "tiny 0.01"]:
            return [f"positive fractional scaled limit must admit sampling: {tiny[-2:]!r}"]
        whole = [line for line in lines if line.startswith("whole ")]
        if whole[-3:] != ["whole 514229", "whole 832040", "whole 1346269"]:
            return [f"the decorated predicate must infer integer sampling: {whole[-3:]!r}"]
        scaled = [line for line in lines if line.startswith("scaled ")]
        expected_scaled = [f"scaled {value}" for value in (-1, -1, -2, 0, 1, 1, 2)]
        if scaled[-len(expected_scaled):] != expected_scaled:
            return [f"numeric sampling must use integer scale and include negatives: {scaled[-len(expected_scaled):]!r}"]
        expected_numeric = {"numeric 0.0", "numeric 0.01", "numeric 0.02", "numeric 0.03"}
        numeric = [line for line in lines if line.startswith("numeric ")]
        if set(numeric[-5:]) != expected_numeric:
            return [f"configured numeric probes were not run, final observations {numeric[-5:]!r}"]
        lengths = [line for line in lines if line.startswith("length ")]
        if lengths[-3:] != ["length 3", "length 4", "length 2"]:
            return [f"expected exact length and both invalid neighbors, final observations {lengths[-3:]!r}"]
    return []


def probe_bdd_scaffolding():
    import subprocess

    with tempfile.TemporaryDirectory() as source:
        folder = Path(source)
        (folder / "views.py").write_text(
            "from honest_type import chain, link, vocabulary\n"
            "colors = vocabulary(dict(color={'red'}))\n"
            "@link(accepts=colors, binds=dict(color='chosen'))\n"
            "def select(manifest): return manifest\n"
            "def finish(manifest): return manifest\n"
            "selection = chain(select, finish)\n",
            encoding="utf-8",
        )
        generated = folder / "generated"
        config = folder / "honest-test.toml"
        config.write_text(
            f"[bdd]\nscaffolding_dir = {str(generated)!r}\nauto_generate_scaffolding = true\n",
            encoding="utf-8",
        )
        report = _run_value_fixture(source)
        expected = {"steps_views_selection.py", "honest_protocol_steps.py", "honest_value_steps.py"}
        files = {path.name for path in generated.glob("*.py")}
        if files != expected:
            return [f"expected generated chain and standard steps, got {files!r} from {report!r}"]
        chain_source = (generated / "steps_views_selection.py").read_text(encoding="utf-8")
        if "# Chain views.selection, links in execution order: select, finish\n" not in chain_source:
            return ["generated scaffolding must name the declared link in execution order"]
        feature = folder / "selection.feature"
        feature.write_text(
            "Feature: Color selection\n"
            "  Scenario: The selected color reaches the chain\n"
            "    Given a selection manifest with chosen \"red\"\n"
            "    When the selection pipeline runs\n"
            "    Then the field \"chosen\" of the result is red\n",
            encoding="utf-8",
        )
        engine = Path(__file__).resolve().parents[2] / "honest-gherkin/src"
        env = {**os.environ, "PYTHONPATH": os.pathsep.join((str(engine), source, str(generated), os.environ.get("PYTHONPATH", "")))}
        command = [sys.executable, "-c", "from honest_gherkin.cli import entry_point; raise SystemExit(entry_point())",
                   "run", str(feature), "--steps", "steps_views_selection", "--steps", "honest_value_steps",
                   "--steps", "honest_protocol_steps"]
        good = subprocess.run(command, cwd=source, env=env, capture_output=True, text=True, timeout=10)
        if good.returncode != 0 or "1 passed, 0 failed" not in good.stdout:
            return [f"normal honest-gherkin invocation did not pass: {good.stdout!r} {good.stderr!r}"]
        feature.write_text(feature.read_text(encoding="utf-8").replace("result is red", "result is blue"), encoding="utf-8")
        bad = subprocess.run(command, cwd=source, env=env, capture_output=True, text=True, timeout=10)
        if bad.returncode != 1 or "0 passed, 1 failed" not in bad.stdout:
            return [f"a wrong expected result should fail: {bad.stdout!r} {bad.stderr!r}"]
        (generated / "http_fixture.py").write_text(
            "from honest_gherkin import register_step\n"
            "def page(request):\n"
            "    assert request['method'] == 'GET' and request['path'] == '/colors'\n"
            "    assert request['headers'] == {'Accept': 'text/html'}\n"
            "    return dict(status=200, charset='utf-8', headers={'Content-Type': 'text/html; charset=utf-8'},"
            " cookies={}, location=None, body=b'<main id=palette><p class=color>red</p></main>')\n"
            "def register(registry):\n"
            "    return register_step(registry, 'given', 'the color application',"
            " lambda context: {**context, 'client': page})\n",
            encoding="utf-8",
        )
        feature.write_text(
            "Feature: HTTP color selection\n"
            "  Scenario: The color page is HTML\n"
            "    Given the color application\n"
            "    And a request with header \"Accept\" = \"text/html\"\n"
            "    When a GET request is sent to \"/colors\"\n"
            "    Then the response status is 200\n"
            "    And the response Content-Type is \"text/html\"\n"
            "    And the response charset is \"utf-8\"\n"
            "    And the response body is HTML containing the selector \"#palette .color\"\n",
            encoding="utf-8",
        )
        protocol = subprocess.run(
            command + ["--steps", "http_fixture"], cwd=source, env=env, capture_output=True, text=True, timeout=10,
        )
        if protocol.returncode != 0 or "1 passed, 0 failed" not in protocol.stdout:
            return [f"generated protocol steps did not pass: {protocol.stdout!r} {protocol.stderr!r}"]
        config.write_text(
            f"[bdd]\nscaffolding_dir = {str(folder / 'disabled')!r}\nauto_generate_scaffolding = false\n",
            encoding="utf-8",
        )
        disabled = _run_value_fixture(source)
        if "problem" in disabled or "is_err" in disabled or (folder / "disabled").exists():
            return [f"disabled scaffolding should complete without writing: {disabled!r}"]
        config.write_text("[bdd]\n", encoding="utf-8")
        with tempfile.TemporaryDirectory() as work:
            default = _run_value_fixture(source, work)
            default_paths = {path.name for path in (Path(work) / "test_scaffolding").glob("*.py")}
        if default_paths != expected:
            return [f"BDD without explicit settings must generate the default files: {default_paths!r}, {default!r}"]
    return []


def probe_machine_failure_total():
    with tempfile.TemporaryDirectory() as source:
        Path(source, "machine.py").write_text(
            "from honest_type import state_machine\n"
            "registered = state_machine({'idle', 'done'}, {'finish'}, {('idle', 'finish'): 'done'}, 'idle')\n"
            "registered = dict(registered, transitions={**registered['transitions'], ('missing', 'finish'): 'done'})\n",
            encoding="utf-8",
        )
        report = _run_value_fixture(source)
        if report.get("failures") != 1:
            return [f"one broken declared transition must produce one machine failure: {report!r}"]
    return []


def probe_adversarial_rejection_total():
    from unittest.mock import patch

    from honest_test import io_boundary
    from honest_type import transition

    source = _FIXTURES / "adopter_machine"
    standard = _run_value_fixture(source)

    def accept_one_adversarial_state(machine, state, event):
        if state == "\0cart" and event == "pay":
            return {"state": "paid"}
        return transition(machine, state, event)

    with patch.object(io_boundary, "transition", side_effect=accept_one_adversarial_state):
        report = _run_value_fixture(source)
    expected = (1, standard["adversarial_rejected"] - 1)
    actual = (report.get("failures"), report.get("adversarial_rejected"))
    if actual != expected:
        return [f"one accepted adversarial state must add a failure and remove a rejection: {actual!r}"]
    return []


def run():
    failed = 0
    for name, probe in (
        ("probe_run_suite", probe_run_suite),
        ("probe_chain_idempotency", probe_chain_idempotency),
        ("probe_registered_auth_honesty", probe_registered_auth_honesty),
        ("probe_component_isolation", probe_component_isolation),
        ("probe_predicate_generation", probe_predicate_generation),
        ("probe_bdd_scaffolding", probe_bdd_scaffolding),
        ("probe_machine_failure_total", probe_machine_failure_total),
        ("probe_adversarial_rejection_total", probe_adversarial_rejection_total),
        ("probe_run_suite_monitor_samples", probe_run_suite_monitor_samples),
        ("probe_run_suite_purity_and_config", probe_run_suite_purity_and_config),
        ("probe_run_suite_non_ascii_mutation_spans", probe_run_suite_non_ascii_mutation_spans),
        ("probe_run_suite_parse_fault_before_import", probe_run_suite_parse_fault_before_import),
    ):
        messages = probe()
        for message in messages:
            print(f"FAIL {name}: {message}")
        print(f"{name}: {'PASS' if not messages else str(len(messages)) + ' failed'}")
        failed += len(messages)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(run())
