# scenario: read_role_candidate distinguishes admitted and unavailable split evidence
# inherits: hd=python/honest-check/honest-check-command.hd::read_role_candidate -> feature=specs/features/honest-check.feature::read_role_candidate distinguishes admitted and unavailable split evidence
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check.boundary import read_role_candidate


def probe_read_role_candidate():
    with TemporaryDirectory() as scratch:
        root = Path(scratch)
        valid = root / "valid.hd"
        valid.write_text("module valid\n  layer correctness\n", encoding="utf-8")
        invalid = root / "invalid.hd"
        invalid.write_bytes(b"\xff")
        link = root / "link.hd"
        link.symlink_to(valid)
        present = read_role_candidate(valid)
        missing = [read_role_candidate(path) for path in (invalid, link, root / "missing.hd")]
    if present.get("ok", {}).get("modules", [{}])[0].get("name") != "valid" or missing != [{}, {}, {}]:
        return [f"split-role candidate evidence differs: {present!r}, {missing!r}"]
    return []
