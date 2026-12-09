# scenario: advance_cluster_start accepts only a base the user owns with mode 0700
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_cluster_start -> feature=specs/features/honest-mutation.feature::advance_cluster_start accepts only a base the user owns with mode 0700
"""advance_cluster_start accepts only a base the user owns with mode 0700."""

import honest_mutation.run as unit
from _support import canonical, check, missing


def probe_wrong_base_owner_or_mode_is_refused():
    bad = canonical() + missing("run_facts", ["identity", "base", "binaries", "run_token", "admin_password", "started"])
    if bad:
        return bad
    facts = unit.run_facts({"uid": 501, "pid": 7}, "/a/honest-mutation-501", ["/b"], "0" * 8, "0" * 32, "then")
    reading = unit.advance_cluster_start(unit.begin_cluster_start(facts), unit.effect_answer(True), facts)
    check(bad, "reads the base", reading["step"], "read_base")
    for label, found, accepted in [("owned 0700", (True, 501, 0o700), True), ("mode 0755", (True, 501, 0o755), False),
                                   ("another owner", (True, 502, 0o700), False), ("a link", (False, 501, 0o700), False)]:
        answer = unit.base_answer(dict(zip(("is_directory", "owner", "mode"), found)))
        check(bad, label, unit.advance_cluster_start(reading, answer, facts)["step"] == "write_owner_record", accepted)
    return bad
