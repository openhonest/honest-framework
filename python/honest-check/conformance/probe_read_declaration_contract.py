# scenario: read_declaration explains missing and malformed inputs
# inherits: hd=python/honest-check/honest-check.hd::read_declaration -> feature=specs/features/honest-check.feature::read_declaration explains missing and malformed inputs
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check import read_declaration


def probe_read_declaration_contract():
    failures = []
    with TemporaryDirectory() as directory:
        missing = Path(directory) / "missing.hd"
        malformed = Path(directory) / "malformed.hd"
        malformed.write_text("this is not a declaration {{{", encoding="utf-8")
        missing_reason = read_declaration(str(missing))
        if missing.name not in missing_reason or "no file" not in missing_reason.lower():
            failures.append("missing declaration reason")
        malformed_reason = read_declaration(str(malformed))
        if "Malformed .hd" not in malformed_reason:
            failures.append("malformed declaration reason")
    return failures
