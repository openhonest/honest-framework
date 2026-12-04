"""The distribution-root reader for HC-REF012's same-distribution sibling test.

The gate reads the filesystem at the boundary and hands the pure seam rules
already-read data; this module holds the one declared owner of the
pyproject-presence read. read_pyproject_dirs answers which of the asked-about
directories are real distribution roots — a distribution root being a directory
that holds a file named pyproject.toml — so pure_target_is_callable and
distribution_pure_dependencies can take dist_roots as data and touch no world
(§HC-REF012, P03)."""

from pathlib import Path

from ._util import pick


# inherits: hd=python/honest-check/honest-check.hd::read_pyproject_dirs -> feature=specs/features/honest-check.feature::read_pyproject_dirs -> test=python/honest-check/conformance/probe_read_pyproject_dirs.py::probe_read_pyproject_dirs
# hd: read_pyproject_dirs
def read_pyproject_dirs(dirs):
    """The subset of the given directory paths that hold a pyproject.toml — the
    distribution roots (§HC-REF012). For each directory it performs one filesystem
    existence check for a file named pyproject.toml and keeps the directory when the
    file is present. An unreadable or absent directory holds no pyproject.toml, so
    the rule stands down, names no fault, and omits that directory — the same
    stand-down posture read_format_manifest takes for an unreadable manifest (P24).
    The empty set means none of the asked-about directories is a distribution root.
    This is the one owner of the pyproject-presence read; the catch for an
    unreadable directory lives here at the reader door, the one place an exception
    from the outside world is caught (P08). Its one side effect is reading the
    filesystem."""
    roots = set()
    for directory in dirs:
        try:
            present = Path(directory, "pyproject.toml").is_file()
        except OSError:
            present = False
        roots = pick(present, lambda: roots | {directory}, lambda: roots)
    return roots
