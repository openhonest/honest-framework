"""Honest probe for honest-check's read_head (feature Scenario: read_head).

read_head reads the first four thousand bytes of one declaration file and decodes
them with replacement, so the Ownership line is readable from any .hd whatever its
encoding. The oracle is written bytes: an ASCII head comes back unchanged, a file
longer than four thousand bytes comes back cut at four thousand, and bytes that are
not UTF-8 come back as text holding the replacement character instead of raising.
A stub that returns the whole file, the empty string or a raising decode fails one
of the three cases.
"""
import os
import tempfile


def _head_of(data):
    from honest_check import read_head

    fd, path = tempfile.mkstemp(suffix=".hd")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        return read_head(hd_path=path)
    finally:
        os.unlink(path)


def probe_read_head():
    """read_head returns the decoded first 4000 bytes and never raises on a bad encoding."""
    try:
        from honest_check import read_head  # noqa: F401
    except ImportError as exc:
        return [f"cannot import read_head: {exc}"]
    bad = []
    line = b"# Ownership: this declaration owns python/demo/src/demo/a.py.\nmodule demo\n"
    got = _head_of(line)
    if got != line.decode("ascii"):
        bad.append(f"read_head(short ASCII file) -> {got!r}, expected the whole text")
    got = _head_of(line + b"x" * 5000)
    if got != (line + b"x" * 5000)[:4000].decode("ascii"):
        bad.append(f"read_head(long file) -> {len(got)} characters, expected the first 4000")
    got = _head_of(b"# Ownership: ok\n\xff\xfe\n")
    if not isinstance(got, str) or "�" not in got or not got.startswith("# Ownership: ok\n"):
        bad.append(f"read_head(non-UTF-8 file) -> {got!r}, expected text with the replacement character")
    return bad
