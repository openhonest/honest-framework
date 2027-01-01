"""Conformance runner for honest-fingerprint."""
from __future__ import annotations

import importlib.util
import pathlib
import sys


def run(_suite_path=None) -> int:
    mod_root = pathlib.Path(__file__).resolve().parents[1]
    tests_dir = mod_root / "tests"
    ran = 0
    for tf in sorted(tests_dir.glob("test_*.py")):
        spec = importlib.util.spec_from_file_location(tf.stem, tf)
        assert spec and spec.loader
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        for name in sorted(dir(m)):
            if name.startswith("test_"):
                fn = getattr(m, name)
                if callable(fn):
                    fn()
                    ran += 1
    assert ran > 0, f"No tests executed for honest-fingerprint"
    print(f"honest-fingerprint: {ran} conformance cases passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
