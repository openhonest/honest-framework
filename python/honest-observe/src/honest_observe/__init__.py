"""honest-observe - event-sourced observability (core unit): one append-only event log written by one
emit boundary and read back only through pure projections (honest-observe.hd, section 1).

__all__ is the public import surface -- the functions the declaration gives an import or call entry.
The internal emit-path and pure helpers (run_emit, the readers, the write boundary, the partition
extractors, build_event, matches) are importable module attributes the laws and value map reference,
but are not part of the public surface, so they are left out of __all__.
"""

from honest_observe.types import Event, Fault, Projection, WriteOutcome, observe_fault
from honest_observe.events import build_event, extract_auth, extract_meta
from honest_observe.emit import (
    append_event,
    append_in_transaction,
    emit,
    event_timestamp,
    insert_in_transaction,
    is_sequence_read_failed,
    new_event_id,
    next_sequence,
    run_append_in_transaction,
    run_emit,
)
from honest_observe.schema import event_log_schema
from honest_observe.projections import apply_projection, matches

from honest_observe.config import (
    auto_tail, framework_event_enabled, include_manifests, include_tracebacks, load_config,
)

from honest_observe.config_reader import read_config

__all__ = [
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
]
