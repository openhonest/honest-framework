# scenario: is_fault keeps recognizing an untagged record that carries code during migration
# inherits: hd=python/honest-type/honest-type.hd::is_fault -> feature=specs/features/honest-type.feature::is_fault keeps recognizing an untagged record that carries code during migration
import asyncio
from types import MappingProxyType

from honest_type import is_fault
from honest_type.boundary import catch_at_boundary
from honest_type.chains import _run_validate_all, _run_validate_all_async, execute_chain, execute_chain_async

_LEGACY = {"code": "hd_syntax_error", "message": "Malformed", "category": "client", "detail": {}}
_INITIAL = {"a": "1"}


def _reject(manifest):
    return _LEGACY


async def _reject_async(manifest):
    return _LEGACY


def _unreached(manifest):
    return {"reached": "yes"}


def _counted(answer):
    return (is_fault(answer), answer.get("code"), answer.get("results")) == (True, "validation_failed", [_LEGACY])


def _route(table, category):
    record = {**_LEGACY, "category": category}
    wrapped = catch_at_boundary(
        lambda value: record, table, lambda v: "success",
        lambda f: "server-default", lambda f: "client-default",
    )
    return wrapped(None)


def probe_is_fault_legacy_code_record():
    checks = (
        ("dict", is_fault(_LEGACY) is True),
        ("read-only mapping", is_fault(MappingProxyType(_LEGACY)) is True),
        ("execute_chain", execute_chain([_reject, _unreached], _INITIAL) == _LEGACY),
        ("execute_chain_async", asyncio.run(execute_chain_async([_reject_async, _unreached], _INITIAL)) == _LEGACY),
        ("_run_validate_all", _counted(_run_validate_all([_reject], _INITIAL))),
        ("_run_validate_all_async", _counted(asyncio.run(_run_validate_all_async([_reject_async], _INITIAL)))),
        ("boundary by code", _route({"hd_syntax_error": lambda f: "by-code"}, "client") == "by-code"),
        ("boundary client", _route({}, "client") == "client-default"),
        ("boundary server", _route({}, "server") == "server-default"),
    )
    return [f"{label} failed" for label, _ in filter(lambda check: not check[1], checks)]
