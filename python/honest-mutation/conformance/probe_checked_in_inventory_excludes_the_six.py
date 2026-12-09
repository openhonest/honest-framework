# scenario: read_inventory of the checked-in folder lists no live probe
# inherits: hd=python/honest-mutation/honest-mutation-conformance.hd::read_inventory -> feature=specs/features/honest-mutation-conformance.feature::read_inventory of the checked-in folder lists no live probe
"""read_inventory of the checked-in folder lists no live probe."""

from _support import LIVE, RUNNER_DIR, canonical, check


def probe_checked_in_inventory_excludes_the_six():
    bad = canonical()
    listing = RUNNER_DIR / "synthetic.txt"
    if not listing.is_file():
        return bad + ["synthetic.txt is absent"]
    listed = listing.read_text().split()
    files = sorted(p.stem for p in RUNNER_DIR.glob("probe_*.py"))
    check(bad, "live probes listed", sorted(set(listed) & set(LIVE)), [])
    check(bad, "live probe files in the synthetic folder", sorted(set(files) & set(LIVE)), [])
    check(bad, "list equals the folder", sorted(listed), files)
    check(bad, "something is listed", bool(listed), True)
    return bad
