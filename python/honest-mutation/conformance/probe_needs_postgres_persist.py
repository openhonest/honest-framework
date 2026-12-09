# scenario: needs_postgres is true exactly for persist
# inherits: hd=python/honest-mutation/honest-mutation.hd::needs_postgres -> feature=specs/features/honest-mutation.feature::needs_postgres is true exactly for persist
"""needs_postgres is true exactly for persist."""

import honest_mutation.run as unit


def probe_needs_postgres_persist():
    got = [unit.needs_postgres(module) for module in ("persist", "check", "persistum")]
    return [] if got == [True, False, False] else [f"persist, check, persistum: got {got!r}"]
