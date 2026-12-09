# scenario: _hc_p003 accepts BaseException as the only direct Python base
# inherits: hd=python/honest-check/honest-check.hd::_hc_p003 -> feature=specs/features/honest-check.feature::_hc_p003 accepts BaseException as the only direct Python base


def probe_p003_base_exception_only():
    from honest_check import build_context
    from honest_check.rules import _hc_p003

    actual = _hc_p003(build_context(b"class Alarm(BaseException): pass\n", "case.py", {}))
    return [] if not actual else [f"BaseException base -> {actual!r}, expected no errors"]
