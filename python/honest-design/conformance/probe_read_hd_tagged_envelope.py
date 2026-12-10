# scenario: read_hd keeps the err envelope around a tagged fault
# inherits: hd=python/honest-design/honest-design.hd::read_hd -> feature=python/honest-design/features/honest-design.feature::read_hd keeps the err envelope around a tagged fault
from honest_design import read_hd
from honest_design.result import Result


def probe_read_hd_tagged_envelope():
    malformed = read_hd("module m\n  type T =\n")
    not_text = read_hd(42)
    checks = (
        ("either Result arm may be absent", Result.__optional_keys__ == {"ok", "err"}),
        ("malformed envelope", set(malformed) == {"err"}),
        ("malformed tag", malformed["err"].get("is_err") is True),
        ("not-text envelope", set(not_text) == {"err"}),
        ("not-text tag", not_text["err"].get("is_err") is True),
        ("valid envelope", set(read_hd("module m\n  layer foundation\n")) == {"ok"}),
    )
    return [label for label, _ in filter(lambda check: not check[1], checks)]
