# scenario: normalize_exports separates normalized export-list bytes from binding evidence
# inherits: hd=python/honest-check/honest-check.hd::normalize_exports -> feature=specs/features/honest-check.feature::normalize_exports separates normalized export-list bytes from binding evidence
"""Check the bytes prepared for the literal export-list scan."""

from itertools import compress

from honest_check.crossing import normalize_exports


def probe_normalize_exports() -> list[str]:
    """Normalize CRLF and lone CR to LF while preserving other bytes."""
    cases: list[tuple[bytes, bytes]] = [
        (
            b'# caf\xc3\xa9\r\n__all__ = ["read"]\rfrom .reader import read\n',
            b'# caf\xc3\xa9\n__all__ = ["read"]\nfrom .reader import read\n',
        ),
        (b'__all__ = ["write"]\n', b'__all__ = ["write"]\n'),
        (b"", b""),
    ]
    failures: list[str] = []
    for export_source, expected in cases:
        actual = normalize_exports(export_source=export_source)
        failures.extend(compress(
            [f"normalize_exports({export_source!r}) -> {actual!r}, expected {expected!r}"],
            [actual.__class__ is not bytes or actual != expected],
        ))
    return failures
