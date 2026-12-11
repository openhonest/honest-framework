"""The pure, published field metadata adapter."""

# inherits: hd=python/honest-persist/honest-persist-pure.hd::field -> feature=specs/features/honest-persist.feature::field says about one column what its annotation cannot -> test=python/honest-persist/conformance/laws_hp.py::_probe_schema_declarations
# hd: field
def field(renamed_from, references):
    """Build the two-fact record a host says about one column beside its annotation (declaration
    `type Field`, `fn field`): what the column was renamed from, and where it points. Neither argument
    has a default, because a column that forgot to say where it points and one that points nowhere are
    different facts and only the host knows which; both are the named absence (None) when the host
    leaves them unsaid. Both facts carry through exactly as handed in, so nothing a second naming could
    drift from is invented here."""
    return {"renamed_from": renamed_from, "references": references}
