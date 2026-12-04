# scenario: read_pyproject_dirs
# inherits: hd=python/honest-check/honest-check.hd::read_pyproject_dirs -> feature=specs/features/honest-check.feature::read_pyproject_dirs
"""Honest probe for honest-check's read_pyproject_dirs (Scenario: read_pyproject_dirs).

read_pyproject_dirs is the distribution-root reader: given a list of directory
paths, it performs one filesystem existence check per directory for a file named
pyproject.toml and returns the set of the given directory paths that hold one. A
directory with no pyproject.toml is absent from the set; an unreadable or absent
directory is treated as holding no pyproject.toml and omitted, naming no fault;
the empty set means none of the asked-about directories is a distribution root.

This is a REAL filesystem probe, not a unit over mocks. Each case builds a real
tempfile.TemporaryDirectory tree: one subdirectory that really contains a
pyproject.toml, one subdirectory that really has no pyproject.toml, and one path
that really does not exist. The probe calls the real read_pyproject_dirs and
asserts the returned set contains EXACTLY the directory that holds the
pyproject.toml and omits the one without and the absent one.

A stub returning an empty set (set()) passes the all-absent case but FAILS the
mixed case (the present directory is missing from the result), so the probe is
not vacuous: at least one case pins a literal, non-trivial expected output — the
singleton set {<the dir holding pyproject.toml>}.
"""
import os
import tempfile
from pathlib import Path


def probe_read_pyproject_dirs():
    """Given a list of directory paths, read_pyproject_dirs returns exactly the
    subset that hold a pyproject.toml; a directory lacking one, and an absent or
    unreadable path, is omitted, and the empty set means none qualifies."""
    from honest_check.integration_rules import read_pyproject_dirs

    bad = []

    # Case 1: the mixed tree — one dir WITH a pyproject.toml, one WITHOUT, and
    # one path that does not exist. Expect EXACTLY the WITH dir in the set.
    with tempfile.TemporaryDirectory() as root:
        with_dir = os.path.join(root, "has_root")
        without_dir = os.path.join(root, "no_root")
        absent_dir = os.path.join(root, "does_not_exist")
        os.mkdir(with_dir)
        os.mkdir(without_dir)
        # absent_dir is deliberately never created.
        Path(with_dir, "pyproject.toml").write_text(
            "[project]\nname = \"has_root\"\n"
        )

        dirs = [with_dir, without_dir, absent_dir]
        expect = {with_dir}
        got = read_pyproject_dirs(dirs)
        if got != expect:
            bad.append(
                f"read_pyproject_dirs({dirs!r}) -> {got!r}, expected {expect!r} "
                f"(only the directory holding a pyproject.toml, omitting the one "
                f"without and the absent one)"
            )

    # Case 2: the absence case — a single directory with no pyproject.toml.
    # Expect the empty set: none of the asked-about directories is a dist root.
    with tempfile.TemporaryDirectory() as root:
        plain_dir = os.path.join(root, "plain")
        os.mkdir(plain_dir)

        dirs = [plain_dir]
        expect = set()
        got = read_pyproject_dirs(dirs)
        if got != expect:
            bad.append(
                f"read_pyproject_dirs({dirs!r}) -> {got!r}, expected {expect!r} "
                f"(no directory holds a pyproject.toml, so the set is empty)"
            )

    # Case 3: the UNREADABLE case — a real directory stripped of search/read
    # permission (chmod 0o000). The existence check for its pyproject.toml child
    # then RAISES OSError (PermissionError), so the reader's `except OSError`
    # stand-down must run: an unreadable directory holds no pyproject.toml and is
    # OMITTED, naming no fault. Expect the empty set. This case exercises the
    # stand-down branch the present/absent cases never reach: an absent file makes
    # .is_file() return False WITHOUT raising, whereas an unreadable directory
    # makes .is_file() RAISE. Root ignores permission bits, so under root the
    # chmod would not force the raise; the gate runs as a normal user.
    with tempfile.TemporaryDirectory() as root:
        unreadable_dir = os.path.join(root, "unreadable")
        os.mkdir(unreadable_dir)
        os.chmod(unreadable_dir, 0o000)
        try:
            dirs = [unreadable_dir]
            expect = set()
            got = read_pyproject_dirs(dirs)
            if got != expect:
                note = ""
                if hasattr(os, "geteuid") and os.geteuid() == 0:
                    note = (
                        " (NOTE: running as root, which ignores permission bits, "
                        "so the chmod did not force an OSError; run as a normal user)"
                    )
                bad.append(
                    f"read_pyproject_dirs({dirs!r}) -> {got!r}, expected {expect!r} "
                    f"(an unreadable directory raises OSError on the existence "
                    f"check, so the reader stands down and OMITS it){note}"
                )
        finally:
            # Restore permission so TemporaryDirectory can remove the tree.
            os.chmod(unreadable_dir, 0o700)

    return bad
