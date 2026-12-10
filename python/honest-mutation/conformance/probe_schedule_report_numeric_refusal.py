"""A numeric generation refusal stops before the unchanged suite."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_mutation.run import schedule_report
from honest_mutation.report import decode_report, read_report


def probe_schedule_report_numeric_refusal():
    limit = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(640)
    try:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "honest-test" / "src" / "honest_test" / "inert.py"
            source.parent.mkdir(parents=True)
            source.write_text("x = " + "0x1" + "0" * 540 + "\n", encoding="utf-8")
            for path, contents in {
                "pyproject.toml": "[tool.uv.workspace]\n",
                "uv.lock": "version = 1\n",
                "honest-test/pyproject.toml": '[project]\nname = "honest-test"\n',
                "honest-test/conformance/mutants_setaside.json": "{}",
                "honest-test/conformance/run_conformance.py": 'raise AssertionError("unexpected suite run")\n',
            }.items():
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(contents, encoding="utf-8")
            report = root / "evidence.json"
            bounds = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}
            status = schedule_report(["test", f"--evidence-report={report}"], directory, bounds, 1, None, None, directory)
            decoded = decode_report(read_report(report))
            evidence = decoded["report"]
            if evidence is None:
                return [f"The evidence reader refused the numeric outcome: {decoded!r}"]
            actual = (status, evidence["complete"], evidence["incomplete_cause"], evidence["baseline"],
                      evidence["gate_verdict"], evidence["entries"], evidence["units_without_inventory"])
            units = evidence["units_without_inventory"]
            if actual[:6] != (1, False, "numeric_render_refused", None, "failed", []) or (
                len(units) != 1 or not units[0]["path"].endswith("inert.py") or units[0]["sha256"] is None
            ):
                return [f"Wrong refusal evidence: {actual!r}"]
    finally:
        sys.set_int_max_str_digits(limit)
    return []
