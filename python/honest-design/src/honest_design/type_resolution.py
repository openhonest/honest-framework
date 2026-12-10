# type_resolution.py
#
# Pure type-name resolution for honest-design.
# Records are Python dicts. No conditionals, no exceptions, no Fault returns.
# Routing is done with bounded lookup tables keyed on measured facts.

ABSENCE_NAMES = ("NOTHING", "Absent")


# inherits: python/honest-design/honest-design.hd::extract_type_names
#   Scenario: extract_type_names returns every atom name in one parsed Type, including absence atoms and nested atoms
#   test: python/honest-design/tests/test_type_resolution.py::test_extract_type_names
# inherits: hd=python/honest-design/honest-design.hd::extract_type_names -> feature=python/honest-design/features/honest-design.feature::extract_type_names returns every atom name in one parsed Type, including absence atoms and nested atoms -> test=python/honest-design/conformance/probe_extract_type_names.py::probe_extract_type_names
# hd: extract_type_names
def extract_type_names(type_value: list) -> list:
    return [
        name
        for atom in type_value
        for name in [
            atom["name"],
            *[inner for arg in atom["args"] for inner in extract_type_names(arg)],
        ]
    ]


# inherits: python/honest-design/honest-design.hd::resolve_name
#   Scenario: resolve_name resolves one reference against its own scope and reports ambiguity, absence and unknown names
#   test: python/honest-design/tests/test_type_resolution.py::test_resolve_name
# inherits: hd=python/honest-design/honest-design.hd::resolve_name -> feature=python/honest-design/features/honest-design.feature::resolve_name resolves one reference against its own scope and reports ambiguity, absence and unknown names -> test=python/honest-design/conformance/probe_resolve_name.py::probe_resolve_name
# hd: resolve_name
def resolve_name(reference: dict, scope: dict) -> dict:
    name = reference["name"]
    absence = ["absence"] * (name in ABSENCE_NAMES)
    local = ["local"] * (name in scope["local_names"])
    foreign = ["foreign"] * (name in scope["foreign_declared_names"])
    builtin = ["builtin"] * (name in scope["builtin_names"])
    owners = sorted(
        {
            entry["declaration_id"]
            for entry in filter(lambda entry: name in entry["names"], scope["sibling_owners"])
        }
    )
    direct = absence + local + foreign + builtin

    identity = {
        "name": name,
        "referrer": reference["referrer"],
        "referrer_id": reference["referrer_id"],
    }
    resolved = {**identity, "sources": direct + owners}
    unknown = {**identity, "site": reference["site"]}
    ambiguous = {
        **identity,
        "site": reference["site"],
        "candidate_owners": owners,
        "reason": "ambiguous_owner",
    }
    partial = {
        **identity,
        "site": reference["site"],
        "candidate_owners": [],
        "reason": "partial_workspace",
    }

    # key: (a direct match exists, owner count capped at 2, workspace_complete)
    routes = {
        (True, owner_count, complete): resolved
        for owner_count in (0, 1, 2)
        for complete in (True, False)
    } | {
        (False, 0, True): unknown,
        (False, 0, False): partial,
        (False, 1, True): resolved,
        (False, 1, False): resolved,
        (False, 2, True): ambiguous,
        (False, 2, False): ambiguous,
    }
    return routes[(len(direct) > 0, min(len(owners), 2), scope["workspace_complete"])]


# inherits: python/honest-design/honest-design.hd::check_type_references
#   Scenario: check_type_references resolves each reference against only its own declaration's scope and sorts results into three lists
#   test: python/honest-design/tests/test_type_resolution.py::test_check_type_references
# inherits: hd=python/honest-design/honest-design.hd::check_type_references -> feature=python/honest-design/features/honest-design.feature::check_type_references resolves each reference against only its own declaration's scope and sorts results into three lists -> test=python/honest-design/conformance/probe_check_type_references.py::probe_check_type_references
# hd: check_type_references
def check_type_references(references: list, scopes: list) -> dict:
    scope_by_id = {scope["declaration_id"]: scope for scope in scopes}
    buckets = ([], [], [])
    for reference in references:
        present = reference["referrer_id"] in scope_by_id
        # key: the referrer has a scope. True defers the lookup and resolves
        # against the actual scope; False builds the no_scope_for_referrer record.
        routes = {
            True: lambda: resolve_name(reference, scope_by_id[reference["referrer_id"]]),
            False: lambda: {
                "name": reference["name"],
                "referrer": reference["referrer"],
                "referrer_id": reference["referrer_id"],
                "site": reference["site"],
                "candidate_owners": [],
                "reason": "no_scope_for_referrer",
            },
        }
        result = routes[present]()
        # index 0 resolved (has sources), 1 unresolved (has reason), 2 unknown (neither)
        index = ("reason" in result) + 2 * ("sources" not in result and "reason" not in result)
        buckets[index].append(result)
    return {"resolved": buckets[0], "unresolved": buckets[1], "unknown": buckets[2]}


# inherits: python/honest-design/honest-design.hd::collect_type_references
#   Scenario: collect_type_references returns one reference per name in every signature and type field of one module
#   test: python/honest-design/tests/test_type_resolution.py::test_collect_type_references
# inherits: hd=python/honest-design/honest-design.hd::collect_type_references -> feature=python/honest-design/features/honest-design.feature::collect_type_references returns one reference per name in every signature and type field of one module -> test=python/honest-design/conformance/probe_collect_type_references.py::probe_collect_type_references
# hd: collect_type_references
def collect_type_references(declaration_id: str, module: dict) -> list:
    function_pairs = [
        pair
        for function in module["functions"]
        for pair in [
            *[(f"{function['name']}, param {param['name']}", param["type"]) for param in function["params"]],
            (f"{function['name']}, return", function["ret"]),
        ]
    ]
    type_pairs = [
        (f"{decl['name']}, field {field['name']}", field["type"])
        for decl in module["types"]
        for field in decl["record"]
    ] + [(f"{decl['name']}, alias", decl["alias"]) for decl in module["types"]]
    return [
        {
            "name": name,
            "referrer": module["name"],
            "referrer_id": declaration_id,
            "site": site,
        }
        for site, type_value in function_pairs + type_pairs
        for name in extract_type_names(type_value)
    ]
