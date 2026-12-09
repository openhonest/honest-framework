"""Honest probe for honest-check's read_owner (feature Scenario: read_owner).

read_owner reads the one sibling declaration that owns a source file and answers
{declaration, fault}: the parsed declaration with no fault, or no declaration and a
fault naming why it cannot be used. The oracle for the success case is honest-design's
own read_hd on the same text. The three failure cases are a file that does not parse,
a file that is not UTF-8 text and a path that does not exist; each must answer
declaration NOTHING and a fault string that names the cause. A stub that always
answers a declaration, or always a fault, fails one side.
"""
import os
import tempfile

_VALID_HD = "module demo\n\n  layer domain\n\n  fn greet : (name: str) -> str\n"


def _owner_of(data):
    from honest_check import read_owner

    fd, path = tempfile.mkstemp(suffix=".hd")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        return read_owner(hd_path=path), path
    finally:
        os.unlink(path)


def probe_read_owner():
    """read_owner answers the parsed declaration, or no declaration and the fault."""
    try:
        from honest_check import read_owner
        from honest_design import read_hd
    except ImportError as exc:
        return [f"cannot import read_owner or the read_hd oracle: {exc}"]
    bad = []
    got, _ = _owner_of(_VALID_HD.encode())
    oracle = read_hd(_VALID_HD)["ok"]["modules"][0]
    if got != {"declaration": oracle, "fault": None}:
        bad.append(f"read_owner(valid .hd) -> {got!r}, expected the parsed declaration and no fault")
    for name, data, cause in (
        ("unparsable", b"this is not a module {{{\n", "could not parse"),
        ("not UTF-8", b"module demo\n\xff\xfe\n", "not UTF-8"),
    ):
        got, _ = _owner_of(data)
        fault = got["fault"] if isinstance(got, dict) and "fault" in got else None
        if not (isinstance(got, dict) and set(got) == {"declaration", "fault"} and got.get("declaration") is None and isinstance(fault, str) and cause in fault):
            bad.append(f"read_owner({name} .hd) -> {got!r}, expected declaration NOTHING and a fault naming {cause!r}")
    missing = os.path.join(tempfile.gettempdir(), "no_such_owner_probe_xyz.hd")
    got = read_owner(hd_path=missing)
    if got != {"declaration": None, "fault": f"the owning declaration cannot be used: {missing} cannot be read"}:
        bad.append(f"read_owner(missing .hd) -> {got!r}, expected declaration NOTHING and a fault string")
    return bad
