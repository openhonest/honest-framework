# scenario: run_base refuses a parent that another user could substitute
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_base -> feature=specs/features/honest-mutation.feature::run_base refuses a parent that another user could substitute
"""run_base refuses a parent that another user could substitute."""

import os
import tempfile

import honest_mutation.run as unit
from _support import canonical, check


def probe_run_base_refuses_a_replaceable_folder_above():
    bad = canonical()
    uid = os.geteuid()

    def built(path):
        return unit.run_base(path, unit.read_parent(path), uid)

    # Real folders: the changed one is two levels above the parent, so a check of the nearest folder alone is not enough.
    with tempfile.TemporaryDirectory() as tmp:
        case = os.path.realpath(tmp)
        above, parent = f"{case}/above", f"{case}/above/between/parent"
        os.makedirs(parent, 0o700)
        os.chmod(f"{case}/above/between", 0o755)
        for mode, accepted in ((0o700, True), (0o755, True), (0o1777, True), (0o1775, True), (0o777, False), (0o775, False), (0o770, False), (0o702, False), (0o720, False)):
            os.chmod(above, mode)
            check(bad, f"real folder above with mode {mode:o}", built(parent), f"{parent}/honest-mutation-{uid}" if accepted else None)
        os.chmod(above, 0o700)
    # Facts no unprivileged test can create on disk.
    facts = lambda directory, owner, mode: {"is_directory": directory, "owner": owner, "mode": mode}
    own, root = facts(True, 501, 0o700), facts(True, 0, 0o755)
    seen = lambda ancestors: {"resolved": "/a/b/c", "entry": own, "target": own, "target_identity": "1:2", "resolved_identity": "1:2", "ancestors": ancestors}
    for label, ancestors, accepted in [
        ("root and user folders", [own, root, root], True),
        ("root sticky group writable", [facts(True, 0, 0o1775), root], True),
        ("another user, unwritable, far above", [own, root, facts(True, 502, 0o755), root], False),
        ("another user's sticky folder", [own, facts(True, 502, 0o1777), root], False),
        ("root group writable far above", [own, own, facts(True, 0, 0o775), root], False),
        ("not a directory", [own, facts(False, 0, 0o755), root], False),
    ]:
        check(bad, label, unit.run_base("/a/b/c", seen(ancestors), 501), "/a/b/c/honest-mutation-501" if accepted else None)
    return bad
