# scenario: schedule_report starts no server under an unverified parent or a wrong base
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report starts no server under an unverified parent or a wrong base
"""schedule_report starts no server under an unverified parent or a wrong base."""

import os

from _support import SCHEDULE, canonical, check, missing, scheduled


def probe_schedule_report_refuses_parent_and_base():
    bad = canonical() + missing("schedule_report", SCHEDULE)
    if bad:
        return bad
    writable = scheduled(bad, "writable parent", lambda parent: os.chmod(parent, 0o777))
    if writable:
        check(bad, "writable parent: no program", writable["commands"], [])
        check(bad, "writable parent: nothing created", writable["tree"], [])
        check(bad, "writable parent: no door reached", writable["handed"], [])

    def redirect(parent):
        os.rename(parent, parent + "-real")
        os.symlink(parent + "-real", parent)

    linked = scheduled(bad, "linked parent", redirect)
    if linked:
        check(bad, "linked parent: no program", linked["commands"], [])
        check(bad, "linked parent: nothing created behind the link", linked["tree"], [])

    def open_base(parent):
        base = f"{parent}/honest-mutation-{os.geteuid()}"
        os.mkdir(base)
        os.chmod(base, 0o755)

    loose = scheduled(bad, "0755 base", open_base)
    if loose:
        check(bad, "0755 base: no program", loose["commands"], [])
        check(bad, "0755 base: left as it was", loose["base_state"], (0o755, []))
    return bad
