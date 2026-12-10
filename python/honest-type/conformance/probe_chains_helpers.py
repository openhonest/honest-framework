# scenario: _advance_fault carries the original fault into the stopped state
# inherits: hd=python/honest-type/honest-type.hd::_advance_fault -> feature=specs/features/honest-type.feature::_advance_fault carries the original fault into the stopped state
# scenario: _advance_value carries the manifest into the running state
# inherits: hd=python/honest-type/honest-type.hd::_advance_value -> feature=specs/features/honest-type.feature::_advance_value carries the manifest into the running state
# scenario: _advance_verdict selects the running or stopped state
# inherits: hd=python/honest-type/honest-type.hd::_advance_verdict -> feature=specs/features/honest-type.feature::_advance_verdict selects the running or stopped state
# scenario: _fold_step runs a link only while the fold is running
# inherits: hd=python/honest-type/honest-type.hd::_fold_step -> feature=specs/features/honest-type.feature::_fold_step runs a link only while the fold is running
# scenario: _fold_result returns the bare chain result
# inherits: hd=python/honest-type/honest-type.hd::_fold_result -> feature=specs/features/honest-type.feature::_fold_result returns the bare chain result
# scenario: _await_it awaits the supplied awaitable
# inherits: hd=python/honest-type/honest-type.hd::_await_it -> feature=specs/features/honest-type.feature::_await_it awaits the supplied awaitable
# scenario: _return_it returns ordinary data from an async branch
# inherits: hd=python/honest-type/honest-type.hd::_return_it -> feature=specs/features/honest-type.feature::_return_it returns ordinary data from an async branch
# scenario: _maybe_await normalizes awaitable and direct link returns
# inherits: hd=python/honest-type/honest-type.hd::_maybe_await -> feature=specs/features/honest-type.feature::_maybe_await normalizes awaitable and direct link returns
# scenario: _fold_step_async_running advances a running fold with a sync or async link
# inherits: hd=python/honest-type/honest-type.hd::_fold_step_async_running -> feature=specs/features/honest-type.feature::_fold_step_async_running advances a running fold with a sync or async link
# scenario: _fold_step_async_stopped passes a stopped async fold through without calling the link
# inherits: hd=python/honest-type/honest-type.hd::_fold_step_async_stopped -> feature=specs/features/honest-type.feature::_fold_step_async_stopped passes a stopped async fold through without calling the link
# scenario: _fold_step_async selects the running or stopped async fold arm
# inherits: hd=python/honest-type/honest-type.hd::_fold_step_async -> feature=specs/features/honest-type.feature::_fold_step_async selects the running or stopped async fold arm
# scenario: _async_composed builds a deferred async link over ordered links
# inherits: hd=python/honest-type/honest-type.hd::_async_composed -> feature=specs/features/honest-type.feature::_async_composed builds a deferred async link over ordered links
# scenario: _sync_composed builds a deferred sync link over ordered links
# inherits: hd=python/honest-type/honest-type.hd::_sync_composed -> feature=specs/features/honest-type.feature::_sync_composed builds a deferred sync link over ordered links
# scenario: _combinator selects an async wrapper only when a link is async
# inherits: hd=python/honest-type/honest-type.hd::_combinator -> feature=specs/features/honest-type.feature::_combinator selects an async wrapper only when a link is async
"""Exact state, invocation and await witnesses for the chain helper group."""

import asyncio
import inspect
from importlib import import_module

chains = import_module("honest_type.chains")


def probe_chains_helpers():
    original = {"slot": "initial"}
    updated = {"slot": "next"}
    fault = {"is_err": True, "code": "stopped", "category": "client", "detail": {}, "results": []}
    stopped = {"stopped": fault}
    running = {"running": original}
    link_calls = []

    def link(manifest):
        link_calls.append(manifest)
        return updated

    def unreachable(_):
        raise AssertionError("called a link after a fault")

    assert chains._advance_fault(fault)["stopped"] is fault
    assert chains._advance_value(original)["running"] is original
    assert chains._advance_verdict(fault)["stopped"] is fault
    assert chains._advance_verdict(original)["running"] is original
    assert chains._fold_step(stopped, unreachable) is stopped
    assert chains._fold_step(running, link)["running"] is updated and link_calls == [original]
    assert link_calls[0] is original
    assert chains._fold_result(stopped) is fault and chains._fold_result(running) is original

    runner_calls = []

    def sync_run(links, manifest):
        runner_calls.append(("sync", links, manifest))
        return updated

    async def async_run(links, manifest):
        runner_calls.append(("async", links, manifest))
        return updated

    async def async_link(manifest):
        link_calls.append(manifest)
        return fault

    def expect_runner(mode, links):
        observed_mode, observed_links, manifest = runner_calls.pop()
        assert observed_mode == mode and observed_links == links and manifest is original

    async def resolve():
        return updated

    async def check_async():
        assert await chains._await_it(resolve()) is updated
        assert await chains._return_it(original) is original
        assert await chains._maybe_await(resolve()) is updated
        assert await chains._maybe_await(original) is original
        link_calls.clear()
        assert (await chains._fold_step_async_running(running, async_link))["stopped"] is fault
        assert (await chains._fold_step_async_running(running, link))["running"] is updated
        assert await chains._fold_step_async_stopped(stopped, unreachable) is stopped
        assert await chains._fold_step_async(stopped, unreachable) is stopped
        assert (await chains._fold_step_async(running, async_link))["stopped"] is fault
        assert len(link_calls) == 3 and all(arg is original for arg in link_calls)

        wrapped = chains._async_composed(async_run, (link, async_link))
        assert inspect.iscoroutinefunction(wrapped) and not runner_calls
        assert await wrapped(original) is updated
        expect_runner("async", [link, async_link])
        wrapped = chains._combinator(sync_run, async_run, (link, async_link))
        assert inspect.iscoroutinefunction(wrapped) and not runner_calls
        assert await wrapped(original) is updated
        expect_runner("async", [link, async_link])

    asyncio.run(check_async())
    wrapped = chains._sync_composed(sync_run, (link, unreachable))
    assert not inspect.iscoroutinefunction(wrapped) and not runner_calls
    assert wrapped(original) is updated
    expect_runner("sync", [link, unreachable])
    wrapped = chains._combinator(sync_run, async_run, (link,))
    assert not inspect.iscoroutinefunction(wrapped) and not runner_calls
    assert wrapped(original) is updated
    expect_runner("sync", [link])
    return []
