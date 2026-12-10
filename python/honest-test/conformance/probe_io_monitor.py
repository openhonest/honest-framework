# scenario: io_monitor records the link's I/O calls while leaving its result unchanged
# inherits: hd=python/honest-test/honest-test.hd::io_monitor -> feature=specs/features/honest-test.feature::io_monitor records the link's I/O calls while leaving its result unchanged
"""honest-test conformance: io_monitor records a link's I/O, then restores (§4.4).

io_monitor is the boundary-isolation plug injected into verify_under_monitor. It runs the
link while patching known I/O functions to record each call, then restores the originals
(changing no result). A link that opens a file yields a non-empty record; a link that does
no I/O yields an empty one. The second call proving empty also proves the restore worked —
the patch from the first call did not leak into it.

No classes, no mocks: the links are real functions, and io_monitor is the real record-and-
restore instrumentation, not a test double.
"""

from contextlib import redirect_stderr, redirect_stdout
import builtins
import io
import sys

from honest_test import io_monitor


def _io_link(manifest):
    """Does I/O: opens a file and closes it."""
    with open(__file__):
        pass
    return manifest


def _stream_link(manifest):
    """Does I/O by writing straight to the stdout stream, bypassing print()."""
    sys.stdout.write("")
    return manifest


def _pure_link(manifest):
    """Does no I/O."""
    return {**manifest, "seen": True}


def _stream_calls(manifest):
    manifest["line"] = input()
    manifest["remaining"] = sys.stdin.read()
    print("stdout through print")
    sys.stdout.write("stdout direct\n")
    sys.stderr.write("stderr direct\n")


def probe_io_monitor():
    bad = []

    bindings = (builtins.open, builtins.print, builtins.input)
    recorded = io_monitor(_io_link, {"a": 1})
    if not any(name.split(".")[-1] == "open" for name in recorded):
        bad.append(f"io_monitor should record the open() call a link makes, got {recorded!r}")

    # The .hd names sys.stdout/stderr/stdin among io_monitor's patched targets, so a link that
    # writes straight to the stream — not through print() — must be detected too. This pins the
    # stream path that the open() case alone never exercises.
    streamed = io_monitor(_stream_link, {"a": 1})
    if not any(name.split(".")[-1] == "write" for name in streamed):
        bad.append(f"io_monitor should record a direct sys.stdout.write call, got {streamed!r}")

    manifest = {}
    stdout, stderr = io.StringIO(), io.StringIO()
    original_stdin = sys.stdin
    sys.stdin = io.StringIO("one\ntwo\n")
    try:
        with redirect_stdout(stdout), redirect_stderr(stderr):
            names = set(io_monitor(_stream_calls, manifest))
    finally:
        sys.stdin = original_stdin

    expected = {"builtins.print", "builtins.input", "sys.stdout.write", "sys.stderr.write", "sys.stdin.read"}
    if names != expected:
        bad.append(f"io_monitor stream call names: expected {sorted(expected)!r}, got {sorted(names)!r}")
    if manifest != {"line": "one", "remaining": "two\n"}:
        bad.append(f"io_monitor changed the real stdin results: {manifest!r}")
    if stdout.getvalue().splitlines() != ["stdout through print", "stdout direct"]:
        bad.append(f"io_monitor changed stdout: {stdout.getvalue()!r}")
    if stderr.getvalue() != "stderr direct\n":
        bad.append(f"io_monitor changed stderr: {stderr.getvalue()!r}")

    if (builtins.open, builtins.print, builtins.input) != bindings:
        bad.append("io_monitor did not restore the original builtin bindings")

    clean = io_monitor(_pure_link, {"a": 1})
    if clean != []:
        bad.append(f"io_monitor should record nothing for a link that does no I/O (and must have restored the patched functions), got {clean!r}")

    return bad


def run():
    messages = probe_io_monitor()
    for message in messages:
        print(f"FAIL probe_io_monitor: {message}")
    print(f"io_monitor: {'passed' if not messages else f'{len(messages)} failed'}")
    return 0 if not messages else 1


if __name__ == "__main__":
    raise SystemExit(run())
