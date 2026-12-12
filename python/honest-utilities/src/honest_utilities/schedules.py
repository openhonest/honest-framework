# Admit a single schedule or a concurrently awaited schedule group.

import asyncio


# inherits: hd=python/honest-utilities/honest-utilities-schedules.hd::schedule -> feature=specs/features/honest-utilities.feature::schedule -> test=python/honest-utilities/conformance/laws_hu.py::_probe_schedule_loop
# hd: schedule
async def schedule(work, cadence, decide, stop):
    return await run_single_schedule(work, cadence, decide, stop)


# inherits: hd=python/honest-utilities/honest-utilities-schedules.hd::run_schedules -> feature=specs/features/honest-utilities.feature::run_schedules -> test=python/honest-utilities/conformance/laws_hu.py::_probe_run_schedules
# hd: run_schedules
async def run_schedules(specs, stop):
    return await run_schedule_group(specs, stop)


# inherits: hd=python/honest-utilities/honest-utilities-schedules.hd::run_single_schedule -> feature=python/honest-utilities/features/honest-utilities.feature::run_single_schedule prepares the unnamed schedule -> test=python/honest-utilities/conformance/laws_hu.py::_probe_schedule_loop
# hd: run_single_schedule
async def run_single_schedule(work, cadence, decide, stop):
    spec = {"key": "", "work": work, "cadence": cadence, "decide": decide}
    return await execute_schedule(spec, stop)


# inherits: hd=python/honest-utilities/honest-utilities-schedules.hd::run_schedule_group -> feature=python/honest-utilities/features/honest-utilities.feature::run_schedule_group starts one loop for each supplied schedule -> test=python/honest-utilities/conformance/laws_hu.py::_probe_run_schedules
# hd: run_schedule_group
async def run_schedule_group(specs, stop):
    running = [execute_schedule(spec, stop) for spec in specs]
    reports = await await_schedule_group(running)
    return list(reports)


# inherits: hd=python/honest-utilities/honest-utilities-schedules.hd::execute_schedule -> feature=python/honest-utilities/features/honest-utilities.feature::execute_schedule forwards one spec and its stop signal -> test=python/honest-utilities/conformance/laws_hu.py::_probe_run_schedules
# hd: execute_schedule
async def execute_schedule(spec, stop):
    from honest_utilities import drive_schedule

    return await drive_schedule(spec, stop)


# inherits: hd=python/honest-utilities/honest-utilities-schedules.hd::await_schedule_group -> feature=python/honest-utilities/features/honest-utilities.feature::await_schedule_group returns the completed loops in input order -> test=python/honest-utilities/conformance/laws_hu.py::_probe_run_schedules
# hd: await_schedule_group
async def await_schedule_group(running):
    return await asyncio.gather(*running)
