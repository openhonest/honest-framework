# scenario: start_schedule has no laws yet
# inherits: hd=python/honest-mutation/honest-mutation.hd::start_schedule -> feature=specs/features/honest-mutation.feature::start_schedule has no laws yet -> test=python/honest-mutation/conformance/probe_start_schedule_has_no_laws.py::probe_start_schedule_has_no_laws
"""start_schedule has no laws yet."""

from honest_mutation.run import start_schedule


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


def JOB(position):
    return {"position": position, "fqmn": "honest_x.a", "path": "honest-x/src/honest_x/a.py", "source": f"x = {position}\n"}


def probe_start_schedule_has_no_laws():
    bad = []
    for count, workers in ((0, 3), (1, 1), (2, 4), (5, 2)):
        got = start_schedule([JOB(position) for position in range(count)], workers)
        CHECK(bad, f"{count} jobs, {workers} workers", got["laws"], {})
    first, second = start_schedule([JOB(0)], 1), start_schedule([JOB(0)], 1)
    first["laws"][0] = "law_a"
    CHECK(bad, "each schedule holds its own laws", second["laws"], {})
    return bad
