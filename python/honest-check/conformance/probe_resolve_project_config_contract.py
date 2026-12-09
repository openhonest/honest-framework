# scenario: resolve_project_config accepts exactly the declared adoption levels
# inherits: hd=python/honest-check/honest-check.hd::resolve_project_config -> feature=specs/features/honest-check.feature::resolve_project_config accepts exactly the declared adoption levels
from honest_check import resolve_project_config


def probe_resolve_project_config_contract():
    cases = (
        ("Structural", "Structural", "Structural"),
        ("Boundary", "Boundary", "Boundary"),
        ("Typed", "Typed", "Typed"),
        ("Declared", "Declared", "Declared"),
        ("", "Declared", "empty adoption"),
    )
    return [
        label for adoption, expected, label in cases
        if resolve_project_config({"adoption": adoption})["adoption"] != expected
    ]
