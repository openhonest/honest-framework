# scenario: resolve_name resolves one reference against its own scope and reports ambiguity, absence and unknown names
# inherits: hd=python/honest-design/honest-design.hd::resolve_name -> feature=python/honest-design/features/honest-design.feature::resolve_name resolves one reference against its own scope and reports ambiguity, absence and unknown names
# hd: python/honest-design/honest-design.hd::resolve_name
#
# Target module: honest_design.type_resolution
# Initial red: honest_design.type_resolution does not exist, so the import below raises ModuleNotFoundError.
# The import sits inside probe_resolve_name and nothing catches it.
#
# Inherited declarations, verbatim from the .hd:
#
#   type TypeReference = {
#     name: str
#     referrer: str
#     referrer_id: str
#     site: str
#   }
#
#   type SiblingOwner = {
#     declaration_id: str
#     module: str
#     names: list<str>
#   }
#
#   type TypeScope = {
#     declaration_id: str
#     module: str
#     workspace_complete: bool
#     local_names: list<str>
#     builtin_names: list<str>
#     foreign_declared_names: list<str>
#     sibling_owners: list<SiblingOwner>
#     missing_dependencies: list<str>
#   }
#
#   type Resolved = {
#     name: str
#     referrer: str
#     referrer_id: str
#     sources: list<str>
#   }
#
#   type UnresolvedEvidence = {
#     name: str
#     referrer: str
#     referrer_id: str
#     site: str
#     candidate_owners: list<str>
#     reason: str
#   }
#
#   type UnknownType = {
#     name: str
#     referrer: str
#     referrer_id: str
#     site: str
#   }
#
#   fn resolve_name : (reference: TypeReference, scope: TypeScope) -> Resolved | UnresolvedEvidence | UnknownType note "Resolves one name against the scope of the declaration that made the reference. The caller passes the scope whose declaration_id equals reference.referrer_id. The two absence atoms are NOTHING and Absent, and each resolves with source absence. Any other name resolves when it appears in local_names, foreign_declared_names or builtin_names. builtin_names is the vocabulary the caller supplies, and this function holds no primitive types of its own. sibling_owners lists only the declarations that the referrer is authorized to depend on, so this function never widens it. A name found in exactly one sibling_owners entry and not in local_names resolves with that owner's declaration_id as its source. Two owners are two entries when their declaration_ids differ, even when their module names are equal. The sources list records every match, and no source outranks another, so declaration order never changes the result. A name not in local_names and found in two or more sibling_owners entries returns UnresolvedEvidence listing every owner's declaration_id in candidate_owners, with reason ambiguous_owner, and no owner is chosen. A name found nowhere returns UnknownType carrying name, referrer, referrer_id and site when scope.workspace_complete is true. The same name returns UnresolvedEvidence with reason partial_workspace when scope.workspace_complete is false."
#
# Scenario, verbatim:
#
#   Scenario: resolve_name resolves one reference against its own scope and reports ambiguity, absence and unknown names
#     Given these scopes, where every list is written in brackets
#       | declaration_id | module  | workspace_complete | local_names | builtin_names | foreign_declared_names | sibling_owners                       |
#       | d-001          | billing | true               | [Invoice]   | [str, int]    | [Money]                | [d-002: [Ledger]]                    |
#       | d-010          | app     | true               | []          | [str]         | []                     | [d-004: [Tag], d-005: [Tag]]         |
#       | d-011          | app     | true               | []          | [str]         | []                     | [d-004: [Tag]]                       |
#       | d-020          | billing | true               | [Invoice]   | [str]         | []                     | [d-002: [Invoice], d-003: [Invoice]] |
#       | d-030          | billing | true               | []          | [str]         | []                     | [d-002: [Ledger], d-003: [Ledger]]   |
#       | d-040          | billing | false              | []          | [str]         | []                     | []                                   |
#     And d-004 and d-005 both declare a module named shared and carry different declaration IDs
#     And these references, each made by the declaration whose scope is named in referrer_id
#       | case              | name     | referrer | referrer_id | site            |
#       | local             | Invoice  | billing  | d-001       | fn pay, return  |
#       | foreign           | Money    | billing  | d-001       | fn pay, param   |
#       | builtin           | str      | billing  | d-001       | fn pay, param   |
#       | absence NOTHING   | NOTHING  | billing  | d-001       | fn pay, param   |
#       | absence Absent    | Absent   | billing  | d-001       | fn pay, return  |
#       | one sibling owner | Ledger   | billing  | d-001       | fn post, param  |
#       | same module name  | Tag      | app      | d-010       | fn tag, param   |
#       | one of two owners | Tag      | app      | d-011       | fn tag, param   |
#       | local beats owners| Invoice  | billing  | d-020       | fn pay, return  |
#       | two owners        | Ledger   | billing  | d-030       | fn post, param  |
#       | unknown None      | None     | billing  | d-001       | fn a, param     |
#       | unknown nothing   | nothing  | billing  | d-001       | fn b, param     |
#       | unknown Nothing   | Nothing  | billing  | d-001       | fn c, param     |
#       | unknown NONE      | NONE     | billing  | d-001       | fn d, param     |
#       | unknown absent    | absent   | billing  | d-001       | fn e, param     |
#       | unknown Optional  | Optional | billing  | d-001       | fn f, param     |
#       | partial unknown   | Ghost    | billing  | d-040       | fn g, param     |
#       | partial absence   | NOTHING  | billing  | d-040       | fn g, return    |
#     When resolve_name is called once for each case with the scope whose declaration_id equals that case's referrer_id
#     Then each case returns this result
#       | case              | result_kind        | sources     | candidate_owners | reason           |
#       | local             | Resolved           | not asserted| none             | none             |
#       | foreign           | Resolved           | not asserted| none             | none             |
#       | builtin           | Resolved           | not asserted| none             | none             |
#       | absence NOTHING   | Resolved           | [absence]   | none             | none             |
#       | absence Absent    | Resolved           | [absence]   | none             | none             |
#       | one sibling owner | Resolved           | [d-002]     | none             | none             |
#       | same module name  | UnresolvedEvidence | none        | [d-004, d-005]   | ambiguous_owner  |
#       | one of two owners | Resolved           | [d-004]     | none             | none             |
#       | local beats owners| Resolved           | not asserted| none             | none             |
#       | two owners        | UnresolvedEvidence | none        | [d-002, d-003]   | ambiguous_owner  |
#       | unknown None      | UnknownType        | none        | none             | none             |
#       | unknown nothing   | UnknownType        | none        | none             | none             |
#       | unknown Nothing   | UnknownType        | none        | none             | none             |
#       | unknown NONE      | UnknownType        | none        | none             | none             |
#       | unknown absent    | UnknownType        | none        | none             | none             |
#       | unknown Optional  | UnknownType        | none        | none             | none             |
#       | partial unknown   | UnresolvedEvidence | none        | none             | partial_workspace|
#       | partial absence   | Resolved           | [absence]   | none             | none             |
#     And every UnknownType carries the name, referrer, referrer_id and site of its reference
#     And no owner is chosen for the two ambiguous cases, whatever order the owners are listed in
#     And the result for each case is the same when the sibling_owners entries are reordered
#
# Choices the scenario leaves open, made here:
#   - Every scope carries missing_dependencies: [] because the table has no such column.
#   - Modules of d-002 and d-003 are "ledger" and "journal"; the scenario names only the shared module of d-004 and d-005.
#   - Resolved.sources and candidate_owners are compared as sorted lists, because the scenario fixes membership and not order.
#   - "not asserted" sources are compared on neither side; the other Resolved fields are still compared.
#   - The added cases assert the exact source labels "local", "foreign" and "builtin", and the full sources list when a name is both local and owned.
#   - The added scopes d-050 to d-062 are built by the same scope() helper, so each carries missing_dependencies: [].
#   - d-060 and d-061 are workspace_complete false with one and two owners. d-062 is workspace_complete true with three owners.
#   - The existing reordering check covers the added cases, so reversing sibling_owners must give the same sources and the same result.


def probe_resolve_name():
    try:
        from honest_design.type_resolution import resolve_name
    except ImportError as error:
        return [str(error)]

    def owner(declaration_id, module, names):
        return {"declaration_id": declaration_id, "module": module, "names": names}

    def scope(declaration_id, module, complete, local, builtin, foreign, owners):
        return {
            "declaration_id": declaration_id,
            "module": module,
            "workspace_complete": complete,
            "local_names": local,
            "builtin_names": builtin,
            "foreign_declared_names": foreign,
            "sibling_owners": owners,
            "missing_dependencies": [],
        }

    scopes = {
        "d-001": scope("d-001", "billing", True, ["Invoice"], ["str", "int"], ["Money"],
                       [owner("d-002", "ledger", ["Ledger"])]),
        "d-010": scope("d-010", "app", True, [], ["str"], [],
                       [owner("d-004", "shared", ["Tag"]), owner("d-005", "shared", ["Tag"])]),
        "d-011": scope("d-011", "app", True, [], ["str"], [],
                       [owner("d-004", "shared", ["Tag"])]),
        "d-020": scope("d-020", "billing", True, ["Invoice"], ["str"], [],
                       [owner("d-002", "ledger", ["Invoice"]), owner("d-003", "journal", ["Invoice"])]),
        "d-030": scope("d-030", "billing", True, [], ["str"], [],
                       [owner("d-002", "ledger", ["Ledger"]), owner("d-003", "journal", ["Ledger"])]),
        "d-040": scope("d-040", "billing", False, [], ["str"], [], []),
        "d-050": scope("d-050", "billing", True, ["Invoice"], ["str"], [],
                       [owner("d-002", "ledger", ["Invoice"])]),
        "d-060": scope("d-060", "billing", False, [], ["str"], [],
                       [owner("d-002", "ledger", ["Ledger"])]),
        "d-061": scope("d-061", "billing", False, [], ["str"], [],
                       [owner("d-002", "ledger", ["Ledger"]), owner("d-003", "journal", ["Ledger"])]),
        "d-062": scope("d-062", "billing", True, [], ["str"], [],
                       [owner("d-002", "ledger", ["Ledger"]), owner("d-003", "journal", ["Ledger"]), owner("d-007", "audit", ["Ledger"])]),
    }

    # (case, name, referrer, referrer_id, site, kind, sources or None for not asserted, owners, reason)
    cases = [
        ("local", "Invoice", "billing", "d-001", "fn pay, return", "Resolved", None, [], None),
        ("foreign", "Money", "billing", "d-001", "fn pay, param", "Resolved", None, [], None),
        ("builtin", "str", "billing", "d-001", "fn pay, param", "Resolved", None, [], None),
        ("absence NOTHING", "NOTHING", "billing", "d-001", "fn pay, param", "Resolved", ["absence"], [], None),
        ("absence Absent", "Absent", "billing", "d-001", "fn pay, return", "Resolved", ["absence"], [], None),
        ("one sibling owner", "Ledger", "billing", "d-001", "fn post, param", "Resolved", ["d-002"], [], None),
        ("same module name", "Tag", "app", "d-010", "fn tag, param", "UnresolvedEvidence", None, ["d-004", "d-005"], "ambiguous_owner"),
        ("one of two owners", "Tag", "app", "d-011", "fn tag, param", "Resolved", ["d-004"], [], None),
        ("local beats owners", "Invoice", "billing", "d-020", "fn pay, return", "Resolved", None, [], None),
        ("two owners", "Ledger", "billing", "d-030", "fn post, param", "UnresolvedEvidence", None, ["d-002", "d-003"], "ambiguous_owner"),
        ("unknown None", "None", "billing", "d-001", "fn a, param", "UnknownType", None, [], None),
        ("unknown nothing", "nothing", "billing", "d-001", "fn b, param", "UnknownType", None, [], None),
        ("unknown Nothing", "Nothing", "billing", "d-001", "fn c, param", "UnknownType", None, [], None),
        ("unknown NONE", "NONE", "billing", "d-001", "fn d, param", "UnknownType", None, [], None),
        ("unknown absent", "absent", "billing", "d-001", "fn e, param", "UnknownType", None, [], None),
        ("unknown Optional", "Optional", "billing", "d-001", "fn f, param", "UnknownType", None, [], None),
        ("partial unknown", "Ghost", "billing", "d-040", "fn g, param", "UnresolvedEvidence", None, [], "partial_workspace"),
        ("partial absence", "NOTHING", "billing", "d-040", "fn g, return", "Resolved", ["absence"], [], None),
        ("local label", "Invoice", "billing", "d-001", "fn pay, return", "Resolved", ["local"], [], None),
        ("foreign label", "Money", "billing", "d-001", "fn pay, param", "Resolved", ["foreign"], [], None),
        ("builtin label", "str", "billing", "d-001", "fn pay, param", "Resolved", ["builtin"], [], None),
        ("local and one owner", "Invoice", "billing", "d-050", "fn pay, return", "Resolved", ["local", "d-002"], [], None),
        ("local and two owners", "Invoice", "billing", "d-020", "fn pay, return", "Resolved", ["local", "d-002", "d-003"], [], None),
        ("partial one owner", "Ledger", "billing", "d-060", "fn post, param", "Resolved", ["d-002"], [], None),
        ("partial two owners", "Ledger", "billing", "d-061", "fn post, param", "UnresolvedEvidence", None, ["d-002", "d-003"], "ambiguous_owner"),
        ("three owners", "Ledger", "billing", "d-062", "fn post, param", "UnresolvedEvidence", None, ["d-002", "d-003", "d-007"], "ambiguous_owner"),
    ]

    kind_keys = {
        "Resolved": {"name", "referrer", "referrer_id", "sources"},
        "UnresolvedEvidence": {"name", "referrer", "referrer_id", "site", "candidate_owners", "reason"},
        "UnknownType": {"name", "referrer", "referrer_id", "site"},
    }

    def kind_of(result):
        keys = set(result.keys())
        for kind, expected in kind_keys.items():
            if keys == expected:
                return kind
        return "unrecognised keys " + str(sorted(keys))

    def normalise(result):
        out = dict(result)
        if "sources" in out:
            out["sources"] = sorted(out["sources"])
        if "candidate_owners" in out:
            out["candidate_owners"] = sorted(out["candidate_owners"])
        return out

    mismatches = []

    for case, name, referrer, referrer_id, site, kind, sources, owners, reason in cases:
        reference = {"name": name, "referrer": referrer, "referrer_id": referrer_id, "site": site}
        own_scope = scopes[referrer_id]
        result = resolve_name(reference, own_scope)

        if not isinstance(result, dict):
            mismatches.append(case + ": result is not a dict, got " + repr(result))
            continue

        actual_kind = kind_of(result)
        if actual_kind != kind:
            mismatches.append(case + ": result_kind expected " + kind + ", got " + actual_kind)
            continue

        for field in ("name", "referrer", "referrer_id"):
            if result[field] != reference[field]:
                mismatches.append(case + ": " + field + " expected " + repr(reference[field]) + ", got " + repr(result[field]))

        if kind != "Resolved" and result["site"] != site:
            mismatches.append(case + ": site expected " + repr(site) + ", got " + repr(result["site"]))

        if kind == "Resolved" and sources is not None:
            if sorted(result["sources"]) != sorted(sources):
                mismatches.append(case + ": sources expected " + repr(sorted(sources)) + ", got " + repr(sorted(result["sources"])))

        if kind == "UnresolvedEvidence":
            if sorted(result["candidate_owners"]) != sorted(owners):
                mismatches.append(case + ": candidate_owners expected " + repr(sorted(owners)) + ", got " + repr(sorted(result["candidate_owners"])))
            if result["reason"] != reason:
                mismatches.append(case + ": reason expected " + repr(reason) + ", got " + repr(result["reason"]))

        reordered_scope = dict(own_scope)
        reordered_scope["sibling_owners"] = list(reversed(own_scope["sibling_owners"]))
        reordered_result = resolve_name(reference, reordered_scope)
        if normalise(reordered_result) != normalise(result):
            mismatches.append(case + ": result changed when sibling_owners were reordered: " + repr(normalise(result)) + " vs " + repr(normalise(reordered_result)))

    return mismatches
