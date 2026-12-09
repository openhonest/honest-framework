# scenario: schedule_report looks for programs only where search_places names them
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report looks for programs only where search_places names them -> test=python/honest-mutation/conformance/probe_schedule_report_looks_only_where_search_places_says.py::probe_schedule_report_looks_only_where_search_places_says
"""schedule_report looks for programs only where search_places names them."""

from _support import SCHEDULE, canonical, check, missing, scheduled


def probe_schedule_report_looks_only_where_search_places_says():
    bad = canonical() + missing("schedule_report", SCHEDULE)
    if bad:
        return bad
    seen = scheduled(bad, "controlled places", lambda parent: None)
    if seen:
        check(bad, "search_places receives the search path", seen["searched"], [seen["bin"] + ":/bin"])
        check(bad, "read_binaries receives exactly what search_places named", seen["looked"], [[seen["bin"]]])
        check(bad, "the programs found there run", seen["commands"], ["initdb", "pg_ctl", "psql"])
    return bad
