# scenario: run_base builds a path only under a verified parent
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_base -> feature=specs/features/honest-mutation.feature::run_base builds a path only under a verified parent
"""run_base builds a path only under a verified parent."""

import honest_mutation.run as unit
from _support import canonical, check, missing


def probe_run_base_builds_only_under_a_verified_parent():
    bad = canonical() + missing("run_base", ["run_parent", "parent", "uid"])
    if bad:
        return bad
    facts = lambda directory, owner, mode: {"is_directory": directory, "owner": owner, "mode": mode}
    own, system = facts(True, 501, 0o700), facts(True, 0, 0o1777)
    above = [facts(True, 501, 0o755), facts(True, 0, 0o755)]

    def parent(path, target, **changed):
        return {"resolved": path, "entry": target, "target": target, "target_identity": "1:2", "resolved_identity": "1:2", "ancestors": above, **changed}

    link = facts(False, 501, 0o755)
    alias = parent("/private/tmp", system, entry=facts(False, 0, 0o755))
    for label, path, seen, accepted in [
        ("system tmp alias", "/tmp", alias, True),
        ("system tmp directory", "/tmp", parent("/tmp", system), True),
        ("private parent", "/a/b", parent("/a/b", own), True),
        ("readable by others", "/a/b", parent("/a/b", facts(True, 501, 0o755)), True),
        ("sticky folder above", "/a/b", parent("/a/b", own, ancestors=[system, *above]), True),
        ("group writable", "/a/b", parent("/a/b", facts(True, 501, 0o770)), False),
        ("world writable", "/a/b", parent("/a/b", facts(True, 501, 0o707)), False),
        ("sticky but user owned and world writable", "/a/b", parent("/a/b", facts(True, 501, 0o1777)), False),
        ("root without sticky", "/a/b", parent("/a/b", facts(True, 0, 0o777)), False),
        ("root private", "/a/b", parent("/a/b", facts(True, 0, 0o755)), False),
        ("another owner", "/a/b", parent("/a/b", facts(True, 502, 0o700)), False),
        ("not a directory", "/a/b", parent("/a/b", facts(False, 501, 0o700)), False),
        ("absent", "/a/b", None, False),
        ("relative", "a/b", parent("a/b", own), False),
        ("dot dot", "/a/b/../c", parent("/a/b/../c", own), False),
        ("trailing slash", "/a/b/", parent("/a/b/", own), False),
        ("a link to a good directory", "/a/link", parent("/a/b", own, entry=link), False),
        ("a linked folder on the way", "/a/link/b", parent("/a/real/b", own), False),
        ("a /tmp link the user owns", "/tmp", {**alias, "entry": link}, False),
        ("/tmp aliased elsewhere", "/tmp", {**alias, "resolved": "/Users/x/tmp"}, False),
        ("alias to a private directory", "/tmp", {**alias, "target": own}, False),
        ("another alias", "/var", {**alias, "resolved": "/private/var"}, False),
        ("identity changed", "/a/b", parent("/a/b", own, resolved_identity="1:3"), False),
        ("replaceable folder above", "/a/b", parent("/a/b", own, ancestors=[facts(True, 501, 0o777), *above]), False),
        ("foreign folder above", "/a/b", parent("/a/b", own, ancestors=[facts(True, 502, 0o755), *above]), False),
    ]:
        check(bad, label, unit.run_base(path, seen, 501), f"{path}/honest-mutation-501" if accepted else None)
    return bad
