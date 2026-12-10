# scenario: honest-observe package export surface
"""honest-observe package-surface law: the public import surface honest-observe publishes through
honest_observe.__all__ (python/honest-observe/src/honest_observe/__init__.py). The module's doors and
read-path a caller reaches by import are emit, append_in_transaction, apply_projection, and the schema
manifest event_log_schema; the internal emit-path and pure helpers (run_emit, the readers, the write
boundary, the partition extractors, build_event, matches) are importable module attributes but are not
part of the public surface, so they are deliberately absent from __all__.

This fragment pins that surface the way honest-check's probe_exports_surface does, so a mutant that
blanks an __all__ entry to "" is caught two ways:
  - set(honest_observe.__all__) must equal the expected published set exactly, so dropping a real name
    and adding "" breaks set-equality (the empty string is not a published name and the dropped name is
    no longer present);
  - every name in __all__ must resolve to a real module attribute via getattr, so an entry that binds
    nothing (e.g. "") is caught when getattr finds no attribute of that name.

The expected set is the four names read verbatim from __init__.py, not invented here.
"""

import honest_observe


# The full published surface, read verbatim from honest_observe.__init__'s __all__ (the four doors /
# read-path entries the declaration gives an import or call entry). A literal, non-trivial set: a stub
# __all__ of [] or any other set fails set-equality here.
_EXPECTED_SURFACE = {
    "emit",
    "append_in_transaction",
    "apply_projection",
    "event_log_schema",
    "load_config",
    "read_config",
    "framework_event_enabled",
    "include_manifests",
    "include_tracebacks",
    "auto_tail",
}


def probe_exports_surface():
    """The published surface matches its declared names and each name resolves."""
    bad = []

    declared = list(getattr(honest_observe, "__all__", []))
    declared_set = set(declared)

    if declared_set != _EXPECTED_SURFACE:
        missing = _EXPECTED_SURFACE - declared_set
        extra = declared_set - _EXPECTED_SURFACE
        bad.append(
            f"honest_observe.__all__ must publish exactly {sorted(_EXPECTED_SURFACE)}; "
            f"got {sorted(declared_set)} (missing {sorted(missing)}, extra {sorted(extra)})"
        )

    for name in declared:
        if not hasattr(honest_observe, name):
            bad.append(
                f"honest_observe.__all__ names {name!r} but it resolves to no module attribute "
                f"(getattr(honest_observe, {name!r}) fails)"
            )

    return bad
