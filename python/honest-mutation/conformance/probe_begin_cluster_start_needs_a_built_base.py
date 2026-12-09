# scenario: begin_cluster_start performs nothing without a built base
# inherits: hd=python/honest-mutation/honest-mutation.hd::begin_cluster_start -> feature=specs/features/honest-mutation.feature::begin_cluster_start performs nothing without a built base
"""begin_cluster_start performs nothing without a built base."""

import honest_mutation.run as unit
from _support import canonical, check, missing


def probe_begin_cluster_start_needs_a_built_base():
    bad = canonical() + missing("run_facts", ["identity", "base", "binaries", "run_token", "admin_password", "started"])
    if bad:
        return bad
    identity = {"uid": 501, "pid": 7}
    refused = unit.begin_cluster_start(unit.run_facts(identity, None, ["/b"], "0" * 8, "0" * 32, "then"))
    check(bad, "no base", (refused["step"], refused["phase"], refused["succeeded"], refused["cluster"]), (None, "done", False, None))
    started = unit.begin_cluster_start(unit.run_facts(identity, "/a/honest-mutation-501", ["/b"], "0" * 8, "0" * 32, "then"))
    check(bad, "with base", (started["step"], started["cluster"]["directory"]), ("make_base", "/a/honest-mutation-501/7-00000000"))
    return bad
