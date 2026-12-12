# scenario: prepare_report enforces HC-R006 only for an explicit Declared crossing
# inherits: hd=python/honest-check/honest-check-command.hd::prepare_report -> feature=specs/features/honest-check.feature::prepare_report enforces HC-R006 only for an explicit Declared crossing
from honest_check.report import parse_args, prepare_report

_DIAGNOSTIC = {"rule_id": "HC-R006", "severity": "error"}


def probe_prepare_report_thin_door():
    failures = []
    for flags, level, expected in (
        (["--declaration", "m.hd", "--rule", "HC-R006"], "Declared", (1, 59, 59)),
        (["--declaration", "m.hd"], "Declared", (0, 58, 58)),
        (["--rule", "HC-R006"], "Declared", (0, 58, 58)),
        (["--declaration", "m.hd", "--rule", "HC-R006"], "Typed", (0, 39, 59)),
    ):
        report = prepare_report([_DIAGNOSTIC], parse_args(flags), level)
        found = (report["errors"], report["enforced_count"], report["total_count"])
        if found != expected:
            failures.append(f"{flags!r} at {level}: {found!r} != {expected!r}")
    return failures
