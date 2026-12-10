# scenario: extract_type_names returns every atom name in one parsed Type, including absence atoms and nested atoms
# inherits: hd=python/honest-design/honest-design.hd::extract_type_names -> feature=python/honest-design/features/honest-design.feature::extract_type_names returns every atom name in one parsed Type, including absence atoms and nested atoms
# hd: python/honest-design/honest-design.hd::extract_type_names
#
# Inherited scenario, verbatim:
#
#   Scenario: extract_type_names returns every atom name in one parsed Type, including absence atoms and nested atoms
#     Given each row of this table is one parsed Type, an Atom with a name and args, where each arg is a Type
#       | type_value                  | atom_name | arg_types                 |
#       | None                        | None      | none                      |
#       | nothing                     | nothing   | none                      |
#       | Nothing                     | Nothing   | none                      |
#       | NONE                        | NONE      | none                      |
#       | absent                      | absent    | none                      |
#       | Optional                    | Optional  | none                      |
#       | NOTHING                     | NOTHING   | none                      |
#       | Absent                      | Absent    | none                      |
#       | list<Optional>              | list      | Optional                  |
#       | dict<str, list<Optional>>   | dict      | str, list<Optional>       |
#     When extract_type_names is called on each type_value
#     Then the names returned for each type_value are exactly these, in the order the walk meets them
#       | type_value                  | names_returned              |
#       | None                        | None                        |
#       | nothing                     | nothing                     |
#       | Nothing                     | Nothing                     |
#       | NONE                        | NONE                        |
#       | absent                      | absent                      |
#       | Optional                    | Optional                    |
#       | NOTHING                     | NOTHING                     |
#       | Absent                      | Absent                      |
#       | list<Optional>              | list, Optional              |
#       | dict<str, list<Optional>>   | dict, str, list, Optional   |
#     And the case of every name is returned exactly as stored
#     And NOTHING and Absent are returned like any other name
#
# Inherited declarations, verbatim from the same .hd:
#
#   fn extract_type_names : (type_value: Type) -> list<str> note "Returns the name of every Atom in one already-parsed Type, including the names of Atoms nested inside Atom args. The input is the existing Atom shape (name and args, each arg a Type), so this function does not parse type text. Names are returned exactly as stored, in the order the walk meets them. The two absence atoms NOTHING and Absent are returned like any other name."
#
#   fn resolve_name : (reference: TypeReference, scope: TypeScope) -> Resolved | UnresolvedEvidence | UnknownType
#   fn check_type_references : (references: list<TypeReference>, scopes: list<TypeScope>) -> TypeNameResult invokes resolve_name
#   fn collect_type_references : (declaration_id: str, module: Module) -> list<TypeReference> invokes extract_type_names
#   boundary_in fn validate : (module: Module) -> list<Fault> invokes check_module
#
# Representation: a Type is a list of Atom dicts. An Atom is {"name": str, "args": list of Type}.
# Each args item is another Type, which is again a list of Atom dicts.
# Target module: honest_design.type_resolution.
# Initial red: the import below raises ModuleNotFoundError until that module exists.


def _atom(name, *args):
    return {"name": name, "args": list(args)}


def _type(name, *args):
    return [_atom(name, *args)]


# Each row: (label, type_value, names_returned)
ROWS = [
    ("None", _type("None"), ["None"]),
    ("nothing", _type("nothing"), ["nothing"]),
    ("Nothing", _type("Nothing"), ["Nothing"]),
    ("NONE", _type("NONE"), ["NONE"]),
    ("absent", _type("absent"), ["absent"]),
    ("Optional", _type("Optional"), ["Optional"]),
    ("NOTHING", _type("NOTHING"), ["NOTHING"]),
    ("Absent", _type("Absent"), ["Absent"]),
    (
        "list<Optional>",
        _type("list", _type("Optional")),
        ["list", "Optional"],
    ),
    (
        "dict<str, list<Optional>>",
        _type("dict", _type("str"), _type("list", _type("Optional"))),
        ["dict", "str", "list", "Optional"],
    ),
]


def probe_extract_type_names():
    try:
        from honest_design.type_resolution import extract_type_names
    except ImportError as error:
        return [str(error)]

    mismatches = []
    for label, type_value, expected in ROWS:
        returned = extract_type_names(type_value)
        if not isinstance(returned, list):
            mismatches.append(
                f"{label}: expected a list, got {type(returned).__name__}"
            )
            continue
        if returned != expected:
            mismatches.append(
                f"{label}: expected names {expected!r} in walk order, got {returned!r}"
            )
    return mismatches
