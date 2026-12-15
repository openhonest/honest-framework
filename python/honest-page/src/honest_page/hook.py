# The SSE extension hook (honest-page-architecture.md §4.5): a custom module registers its own source
# against one declared surface.
#
# The three notification surfaces are honest-alerts targets by default, but the page does not reserve the
# stream for honest-alerts alone. A module names a surface, the event type it emits, and the source.
# attach_stream is the door; attach resolves the surface through surface_slot and prepares the
# registration. append_registration commits it onto the stream's source table. honest-page names
# no custom module: the registering module names this door in its
# own declaration, so the page contract stays fixed as modules are added.
#


# The surface registry (§2.1): each required surface and the slot its registered source's markup lands
# in. The order and membership mirror the PageSurfaces block in honest-page.hd.
_SURFACE_SLOTS = {
    "honest-alerts-banners": "div",
    "honest-header": "header",
    "honest-alerts-toasts": "div",
    "honest-main": "main",
    "honest-footer": "footer",
    "honest-alerts-modal": "div",
}

# The stream's source table: the custom sources registered against a slot. append_registration is its one
# mutator, so a registration is a single, auditable write to what the HTTP alert stream serves.
_REGISTERED_SOURCES = []
# inherits: hd=python/honest-page/honest-page.hd::surface_slot -> feature=python/honest-page/features/honest-page.feature::surface_slot resolves a surface id against the declared surfaces -> test=python/honest-page/conformance/laws_hp.py::_law_surface_slot_resolution
# hd: surface_slot
def surface_slot(surface_id):
    """Resolve a surface id against the surface registry (§2.1): the slot that surface's markup lands
    in, or nothing when the id is not a declared surface. Pure."""
    return {surface_id: None, **_SURFACE_SLOTS}[surface_id]
# inherits: hd=python/honest-page/honest-page.hd::register_source -> feature=python/honest-page/features/honest-page.feature::register_source registers a source on the stream -> test=python/honest-page/conformance/laws_hp.py::_law_sse_hook_registers_a_source
# hd: register_source
def register_source(surface_id, slot, event_type, source):
    # Build a registration and record it against its surface and slot on the stream (§4.5).
    return record_source(surface_id, slot, event_type, source)


# inherits: hd=python/honest-page/honest-page.hd::record_source -> feature=python/honest-page/features/honest-page.feature::record_source prepares and commits a caller-supplied registration -> test=python/honest-page/conformance/laws_hp.py::_law_sse_hook_registers_a_source
# hd: record_source
def record_source(surface_id, slot, event_type, source):
    return append_registration(prepare_registration(surface_id, slot, event_type, source))


# inherits: hd=python/honest-page/honest-page.hd::prepare_registration -> feature=python/honest-page/features/honest-page.feature::prepare_registration pairs a source with its surface and slot -> test=python/honest-page/conformance/laws_hp.py::_law_sse_hook_registers_a_source
# hd: prepare_registration
def prepare_registration(surface_id, slot, event_type, source):
    return {"surface_id": surface_id, "slot": slot, "event_type": event_type, "source": source}


# inherits: hd=python/honest-page/honest-page.hd::append_registration -> feature=python/honest-page/features/honest-page.feature::append_registration records the prepared registration on the stream -> test=python/honest-page/conformance/laws_hp.py::_law_sse_hook_registers_a_source
# hd: append_registration
def append_registration(registration):
    _REGISTERED_SOURCES.append(registration)
    return registration
# inherits: hd=python/honest-page/honest-page.hd::attach -> feature=python/honest-page/features/honest-page.feature::attach resolves the surface and registers the source -> test=python/honest-page/conformance/laws_hp.py::_law_sse_hook_registers_a_source
# hd: attach
def attach(surface_id, event_type, source):
    """Resolve the surface and register the source (§4.5): hand the surface id to surface_slot, then the
    resolved slot, event type, and source to register_source."""
    slot = surface_slot(surface_id)
    match slot:
        case None:
            raise ValueError(f"Undeclared Page surface: {surface_id}")
        case _:
            return append_registration(prepare_registration(surface_id, slot, event_type, source))
# inherits: hd=python/honest-page/honest-page.hd::attach_stream -> feature=python/honest-page/features/honest-page.feature::attach_stream lets a custom module hook into the page SSE -> test=python/honest-page/conformance/laws_hp.py::_law_sse_hook_registers_a_source
# hd: attach_stream
def attach_stream(surface_id, event_type, source):
    """The hook door (§4.5): a module registers its own SSE source against one declared surface. Hands
    off to attach, which resolves the surface and registers the source without honest-page naming that
    module."""
    return attach(surface_id, event_type, source)
