# scenario: check_type_references resolves each reference against only its own declaration's scope and sorts results into three lists
# inherits: hd=python/honest-design/honest-design.hd::check_type_references -> feature=python/honest-design/features/honest-design.feature::check_type_references resolves each reference against only its own declaration's scope and sorts results into three lists
# hd: python/honest-design/honest-design.hd::check_type_references
#
# Scenario: check_type_references resolves each reference against only its own declaration's scope and sorts results into three lists
#   Given these scopes, where d-001 and d-002 both name their module app and carry different declaration IDs
#     | declaration_id | module | workspace_complete | local_names | builtin_names | foreign_declared_names | sibling_owners    |
#     | d-001          | app    | true               | [Invoice]   | [str]         | []                     | []                |
#     | d-002          | app    | false              | [Ledger]    | [str]         | []                     | []                |
#     | d-003          | app    | true               | []          | [str]         | []                     | [d-001: [Invoice]]|
#   And these references
#     | name    | referrer | referrer_id | site            |
#     | Invoice | app      | d-001       | fn pay, return  |
#     | Invoice | app      | d-002       | fn pay, return  |
#     | Invoice | app      | d-003       | fn pay, return  |
#     | Ghost   | app      | d-001       | fn pay, param   |
#     | NOTHING | app      | d-001       | fn pay, param   |
#     | Optional| app      | d-001       | fn pay, param   |
#     | Money   | app      | d-099       | fn pay, param   |
#   When check_type_references is called with the references and the scopes
#   Then the resolved list holds exactly these entries
#     | name    | referrer_id | sources   |
#     | Invoice | d-001       | not asserted |
#     | Invoice | d-003       | [d-001]   |
#     | NOTHING | d-001       | [absence] |
#   And the unresolved list holds exactly these entries
#     | name    | referrer_id | candidate_owners | reason                |
#     | Invoice | d-002       | none             | partial_workspace     |
#     | Money   | d-099       | none             | no_scope_for_referrer |
#   And the unknown list holds exactly these entries
#     | name     | referrer_id | site           |
#     | Ghost    | d-001       | fn pay, param  |
#     | Optional | d-001       | fn pay, param  |
#   And the Money reference to d-099 does not stop the other six references from being resolved
#   And Invoice resolves for d-001 and d-003 and stays unresolved for d-002, although all three declarations name their module app
#   And the completeness of d-002 does not change the result for d-001 or d-003
#
# type TypeReference = {
#   name: str
#   referrer: str
#   referrer_id: str
#   site: str
# }
#
# type SiblingOwner = {
#   declaration_id: str
#   module: str
#   names: list<str>
# }
#
# type TypeScope = {
#   declaration_id: str
#   module: str
#   workspace_complete: bool
#   local_names: list<str>
#   builtin_names: list<str>
#   foreign_declared_names: list<str>
#   sibling_owners: list<SiblingOwner>
#   missing_dependencies: list<str>
# }
#
# type Resolved = {
#   name: str
#   referrer: str
#   referrer_id: str
#   sources: list<str>
# }
#
# type UnresolvedEvidence = {
#   name: str
#   referrer: str
#   referrer_id: str
#   site: str
#   candidate_owners: list<str>
#   reason: str
# }
#
# type UnknownType = {
#   name: str
#   referrer: str
#   referrer_id: str
#   site: str
# }
#
# type TypeNameResult = {
#   resolved: list<Resolved>
#   unresolved: list<UnresolvedEvidence>
#   unknown: list<UnknownType>
# }
#
# fn extract_type_names : (type_value: Type) -> list<str> note "Returns the name of every Atom in one already-parsed Type, including the names of Atoms nested inside Atom args. The input is the existing Atom shape (name and args, each arg a Type), so this function does not parse type text. Names are returned exactly as stored, in the order the walk meets them. The two absence atoms NOTHING and Absent are returned like any other name."
#
# fn resolve_name : (reference: TypeReference, scope: TypeScope) -> Resolved | UnresolvedEvidence | UnknownType note "Resolves one name against the scope of the declaration that made the reference. The caller passes the scope whose declaration_id equals reference.referrer_id. The two absence atoms are NOTHING and Absent, and each resolves with source absence. Any other name resolves when it appears in local_names, foreign_declared_names or builtin_names. builtin_names is the vocabulary the caller supplies, and this function holds no primitive types of its own. sibling_owners lists only the declarations that the referrer is authorized to depend on, so this function never widens it. A name found in exactly one sibling_owners entry and not in local_names resolves with that owner's declaration_id as its source. Two owners are two entries when their declaration_ids differ, even when their module names are equal. The sources list records every match, and no source outranks another, so declaration order never changes the result. A name not in local_names and found in two or more sibling_owners entries returns UnresolvedEvidence listing every owner's declaration_id in candidate_owners, with reason ambiguous_owner, and no owner is chosen. A name found nowhere returns UnknownType carrying name, referrer, referrer_id and site when scope.workspace_complete is true. The same name returns UnresolvedEvidence with reason partial_workspace when scope.workspace_complete is false."
#
# fn check_type_references : (references: list<TypeReference>, scopes: list<TypeScope>) -> TypeNameResult invokes resolve_name note "Resolves each reference against the one scope whose declaration_id equals that reference's referrer_id, so every declaration keeps its own scope and no scope is shared. A reference whose referrer_id has no scope in scopes produces UnresolvedEvidence with empty candidate_owners and reason no_scope_for_referrer, and the remaining references are still resolved. Each scope carries its own workspace_complete value, and this function never infers it. The result keeps resolved, unresolved and unknown in three separate lists. This function decides and holds no state."
#
# fn collect_type_references : (declaration_id: str, module: Module) -> list<TypeReference> invokes extract_type_names note "Walks every function signature and every type field in one parsed Module and returns one TypeReference for each name that extract_type_names yields. Each reference carries the module's declaration_id as referrer_id, the module's name as referrer, and a site that names the function and the parameter, return or field where the name appears. Names the module declares itself are still returned, because resolve_name decides what is local."
#
# boundary_in fn validate : (module: Module) -> list<Fault> invokes check_module note "the door for checking: hands one module's IR to one orchestrator"

# Scenario table rows. The scenario gives no module for a sibling owner, so each owner carries
# the module "app", which is the module of the only owner d-001. The scenario gives no
# missing_dependencies, so every scope carries [].
# Row: (declaration_id, module, workspace_complete, local_names, builtin_names,
#       foreign_declared_names, [(owner_declaration_id, owner_names)])
SCOPE_ROWS = [
    ("d-001", "app", True, ["Invoice"], ["str"], [], []),
    ("d-002", "app", False, ["Ledger"], ["str"], [], []),
    ("d-003", "app", True, [], ["str"], [], [("d-001", ["Invoice"])]),
]

# Row: (name, referrer, referrer_id, site)
REFERENCE_ROWS = [
    ("Invoice", "app", "d-001", "fn pay, return"),
    ("Invoice", "app", "d-002", "fn pay, return"),
    ("Invoice", "app", "d-003", "fn pay, return"),
    ("Ghost", "app", "d-001", "fn pay, param"),
    ("NOTHING", "app", "d-001", "fn pay, param"),
    ("Optional", "app", "d-001", "fn pay, param"),
    ("Money", "app", "d-099", "fn pay, param"),
]

# Row: (name, referrer_id, sources). None means the scenario does not assert sources.
EXPECTED_RESOLVED = [
    ("Invoice", "d-001", None),
    ("Invoice", "d-003", ["d-001"]),
    ("NOTHING", "d-001", ["absence"]),
]

# Row: (name, referrer_id, candidate_owners, reason)
EXPECTED_UNRESOLVED = [
    ("Invoice", "d-002", [], "partial_workspace"),
    ("Money", "d-099", [], "no_scope_for_referrer"),
]

# Row: (name, referrer_id, site)
EXPECTED_UNKNOWN = [
    ("Ghost", "d-001", "fn pay, param"),
    ("Optional", "d-001", "fn pay, param"),
]

ISOLATED_DECLARATIONS = ["d-001", "d-003"]


def _scope(row, complete_override):
    declaration_id, module, complete, local, builtin, foreign, owners = row
    return {
        "declaration_id": declaration_id,
        "module": module,
        "workspace_complete": complete if complete_override is None else complete_override,
        "local_names": list(local),
        "builtin_names": list(builtin),
        "foreign_declared_names": list(foreign),
        "sibling_owners": [
            {"declaration_id": owner_id, "module": "app", "names": list(names)}
            for owner_id, names in owners
        ],
        "missing_dependencies": [],
    }


def _reference(row):
    name, referrer, referrer_id, site = row
    return {"name": name, "referrer": referrer, "referrer_id": referrer_id, "site": site}


def _compare(label, actual_rows, expected_rows):
    actual_sorted = sorted(actual_rows, key=repr)
    expected_sorted = sorted(expected_rows, key=repr)
    if actual_sorted == expected_sorted:
        return []
    missing = [row for row in expected_sorted if row not in actual_sorted]
    extra = [row for row in actual_sorted if row not in expected_sorted]
    return [
        f"{label}: expected {len(expected_sorted)} entries, got {len(actual_sorted)}; "
        f"missing {missing}; unexpected {extra}"
    ]


def _isolated_entries(result):
    entries = []
    for list_name in ("resolved", "unresolved", "unknown"):
        for entry in result[list_name]:
            if entry["referrer_id"] in ISOLATED_DECLARATIONS:
                entries.append((list_name, repr(sorted(entry.items()))))
    return sorted(entries)


def probe_check_type_references():
    try:
        from honest_design.type_resolution import check_type_references
    except ImportError as error:
        return [str(error)]

    mismatches = []

    references = [_reference(row) for row in REFERENCE_ROWS]
    result = check_type_references(references, [_scope(row, None) for row in SCOPE_ROWS])

    for list_name in ("resolved", "unresolved", "unknown"):
        if list_name not in result:
            mismatches.append(f"result has no {list_name} list")
    if mismatches:
        return mismatches

    # Resolved: sources are compared only where the scenario asserts them.
    unasserted = {(name, rid) for name, rid, sources in EXPECTED_RESOLVED if sources is None}
    actual_resolved = [
        (
            entry["name"],
            entry["referrer_id"],
            None if (entry["name"], entry["referrer_id"]) in unasserted else sorted(entry["sources"]),
        )
        for entry in result["resolved"]
    ]
    mismatches += _compare("resolved", actual_resolved, EXPECTED_RESOLVED)

    actual_unresolved = [
        (entry["name"], entry["referrer_id"], sorted(entry["candidate_owners"]), entry["reason"])
        for entry in result["unresolved"]
    ]
    mismatches += _compare("unresolved", actual_unresolved, EXPECTED_UNRESOLVED)

    actual_unknown = [
        (entry["name"], entry["referrer_id"], entry["site"]) for entry in result["unknown"]
    ]
    mismatches += _compare("unknown", actual_unknown, EXPECTED_UNKNOWN)

    # The d-099 reference sits beside six others, and the three lists must account for all seven.
    total = len(result["resolved"]) + len(result["unresolved"]) + len(result["unknown"])
    if total != len(REFERENCE_ROWS):
        mismatches.append(
            f"expected {len(REFERENCE_ROWS)} references sorted into the three lists, got {total}"
        )

    # A reference with no scope yields one UnresolvedEvidence that echoes the reference exactly.
    scope_ids = {row[0] for row in SCOPE_ROWS}
    for reference in [ref for ref in references if ref["referrer_id"] not in scope_ids]:
        owned = [
            entry for entry in result["unresolved"]
            if entry["referrer_id"] == reference["referrer_id"]
        ]
        if len(owned) != 1:
            mismatches.append(
                f"no-scope reference {reference['referrer_id']}: expected 1 UnresolvedEvidence, got {len(owned)}"
            )
        else:
            entry = owned[0]
            if entry["reason"] != "no_scope_for_referrer":
                mismatches.append(f"no-scope reason was {entry['reason']!r}")
            if entry["candidate_owners"] != []:
                mismatches.append(f"no-scope candidate_owners was {entry['candidate_owners']!r}")
            for key in ("referrer", "site", "name"):
                if entry[key] != reference[key]:
                    mismatches.append(
                        f"no-scope {key} was {entry[key]!r}, expected {reference[key]!r}"
                    )
        for list_name in ("resolved", "unknown"):
            strays = [
                entry for entry in result[list_name]
                if entry["referrer_id"] == reference["referrer_id"]
            ]
            if strays:
                mismatches.append(
                    f"no-scope reference {reference['referrer_id']} also appears in {list_name}: {strays}"
                )

    # A scoped reference placed after a no-scope reference in the same call is still resolved.
    pair = check_type_references(
        [
            _reference(("Money", "app", "d-099", "fn pay, param")),
            _reference(("Invoice", "app", "d-001", "fn pay, return")),
        ],
        [_scope(row, None) for row in SCOPE_ROWS],
    )
    pair_resolved = [(entry["name"], entry["referrer_id"]) for entry in pair["resolved"]]
    if pair_resolved != [("Invoice", "d-001")]:
        mismatches.append(f"pair call resolved {pair_resolved}, expected [('Invoice', 'd-001')]")
    pair_unresolved = [
        (
            entry["name"], entry["referrer"], entry["referrer_id"], entry["site"],
            entry["candidate_owners"], entry["reason"],
        )
        for entry in pair["unresolved"]
    ]
    pair_expected = [("Money", "app", "d-099", "fn pay, param", [], "no_scope_for_referrer")]
    if pair_unresolved != pair_expected:
        mismatches.append(f"pair call unresolved {pair_unresolved}, expected {pair_expected}")
    if pair["unknown"] != []:
        mismatches.append(f"pair call unknown {pair['unknown']}, expected []")

    # Flipping the completeness of d-002 must leave every d-001 and d-003 entry unchanged.
    flipped_scopes = [
        _scope(row, True if row[0] == "d-002" else None) for row in SCOPE_ROWS
    ]
    flipped = check_type_references(references, flipped_scopes)
    if _isolated_entries(flipped) != _isolated_entries(result):
        mismatches.append(
            "completeness of d-002 changed the result for d-001 or d-003: "
            f"before {_isolated_entries(result)}; after {_isolated_entries(flipped)}"
        )

    return mismatches
