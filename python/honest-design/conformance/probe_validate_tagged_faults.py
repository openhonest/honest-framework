# scenario: validate returns tagged bare faults
# inherits: hd=python/honest-design/honest-design.hd::validate -> feature=python/honest-design/features/honest-design.feature::validate returns tagged bare faults
from honest_design import read_hd, validate


def _module(source):
    return read_hd(source)["ok"]["modules"][0]


def probe_validate_tagged_faults():
    found = validate(_module("module m\n  layer middleware\n"))
    refused = validate(read_hd("module m\n  layer foundation\n")["ok"])
    checks = (
        ("a faulty module reports something", bool(found)),
        ("a document is refused", [item["code"] for item in refused] == ["not_a_module"]),
        ("every entry tagged", all(item.get("is_err") is True for item in found + refused)),
        ("no entry wrapped", all("err" not in item and "ok" not in item for item in found + refused)),
        ("a sound module is empty", validate(_module("module m\n  layer foundation\n")) == []),
    )
    return [label for label, _ in filter(lambda check: not check[1], checks)]
