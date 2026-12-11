# inherits: hd=python/honest-utilities/honest-utilities-law.hd::law -> feature=specs/features/honest-utilities.feature::law -> test=python/honest-utilities/conformance/laws_hu.py::_probe_law
# hd: law
def law(identifier, statement, check):
    """The pure constructor a sibling imports to write its own generative conformance (Appendix A)."""
    return {"identifier": identifier, "statement": statement, "check": check}
