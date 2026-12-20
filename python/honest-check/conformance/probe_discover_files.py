"""Honest probe for honest-check's discover_files (Scenario: discover_files filters requested paths and glob matches).

discover_files walks the requested paths, keeps every file whose extension honest-parse
recognizes and that no exclude glob matches, recursively walks a directory, and filters
out a directory, a nonexistent path and a file of an unrecognized extension; it returns
the flat list of concrete source files. Its one side effect is reading the filesystem, so
this probe builds a real temporary directory tree — never a mock — and asserts over the
basenames discover_files returns (the returned paths may be absolute or relative, and the
walk order is unspecified, so the probe compares the set of basenames).

Recognition is fail-closed: honest-parse's language_of recognizes only the extensions in
its grammar table (.py .js .mjs .cjs .rb .php .go .ex .exs .html .htm .jinja .j2 .css .hd),
so an unrecognized extension such as .ts or .tsx is NOT a source file and drops out of
discovery exactly as a .txt file does. The recursive-walk case pins a concrete non-empty
set: recognized .py/.js/.go files across nested directories are kept, an unrecognized .txt
file is dropped, a recognized file matching the exclude glob is dropped, and .ts/.tsx files
present on disk are dropped as unrecognized. The direct-file case pins a single recognized
file kept. The nonexistent-path case is the boundary empty result. Two explicit negative
controls assert that the .ts and .tsx basenames, though written to disk, are absent from
the recursive discovery. A `return []` stub passes only the nonexistent case and fails the
others.
"""
import os
import shutil
import tempfile


def _build_tree():
    root = tempfile.mkdtemp(prefix="discover_files_")
    files = {
        "keep_a.py": b"x = 1\n",
        "drop_b.txt": b"not source\n",
        "excluded_mod.py": b"x = 2\n",
        os.path.join("sub", "keep_c.js"): b"const x = 1;\n",
        os.path.join("sub", "keep_d.go"): b"package main\n",
        # Fail-closed negative controls: .ts/.tsx are NOT in honest-parse's grammar
        # table, so they are written to disk but must drop out of discovery.
        os.path.join("sub", "deep", "drop_e.ts"): b"const y = 2;\n",
        os.path.join("sub", "deep", "drop_f.tsx"): b"const z = 3;\n",
    }
    for rel, content in files.items():
        full = os.path.join(root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(content)
    return root


def probe_discover_files():
    """discover_files keeps recognized, non-excluded source files and drops the rest, fail-closed."""
    try:
        from honest_check import discover_files
    except ImportError as exc:
        return [f"cannot import discover_files: {exc}"]

    root = _build_tree()
    try:
        cases = [
            # Recursive walk: recognized .py/.js/.go kept across nested dirs; .txt dropped
            # as unrecognized, excluded_mod.py dropped by the exclude glob, and .ts/.tsx
            # dropped because fail-closed recognition does not place those extensions.
            {
                "paths": [root],
                "exclude": ["*excluded*"],
                "expect": {"keep_a.py", "keep_c.js", "keep_d.go"},
            },
            # A directly named recognized file is kept.
            {
                "paths": [os.path.join(root, "keep_a.py")],
                "exclude": [],
                "expect": {"keep_a.py"},
            },
            # Boundary: a nonexistent path is filtered out, not an error.
            {
                "paths": [os.path.join(root, "no_such_path_xyz")],
                "exclude": [],
                "expect": set(),
            },
        ]
        bad = []
        for case in cases:
            got = discover_files(paths=case["paths"], exclude=case["exclude"])
            got_names = {os.path.basename(p) for p in got}
            if got_names != case["expect"]:
                bad.append(
                    f"discover_files(paths={case['paths']}, exclude={case['exclude']}) "
                    f"-> basenames {sorted(got_names)}, expected {sorted(case['expect'])}"
                )

        # Explicit negative controls: the .ts and .tsx files exist on disk under the
        # recursively walked root, but fail-closed recognition must keep them out of the
        # discovered set. Assert their presence on disk and their absence from discovery.
        recursive_got = discover_files(paths=[root], exclude=[])
        recursive_names = {os.path.basename(p) for p in recursive_got}
        for unrecognized in ("drop_e.ts", "drop_f.tsx"):
            on_disk = os.path.exists(
                os.path.join(root, "sub", "deep", unrecognized)
            )
            if not on_disk:
                bad.append(
                    f"negative control {unrecognized} was not written to disk"
                )
            if unrecognized in recursive_names:
                bad.append(
                    f"fail-closed violation: {unrecognized} is present on disk but was "
                    f"discovered; expected it excluded as an unrecognized extension"
                )
        return bad
    finally:
        shutil.rmtree(root, ignore_errors=True)
