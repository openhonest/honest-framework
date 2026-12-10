# scenario: collect_type_references returns one reference per name in every signature and type field of one module
# inherits: hd=python/honest-design/honest-design.hd::collect_type_references -> feature=python/honest-design/features/honest-design.feature::collect_type_references returns one reference per name in every signature and type field of one module
# hd: python/honest-design/honest-design.hd::collect_type_references
#
# Scenario: collect_type_references returns one reference per name in every signature and type field of one module
#   Given the declaration_id d-001
#   And a parsed Module named app with this type
#     | type_name | field  | field_type     |
#     | Invoice   | amount | Money          |
#     | Invoice   | tags   | list<Optional> |
#   And the same Module has this function
#     | fn_name | param | param_type | return_type |
#     | load    | id    | str        | Invoice     |
#     | load    | hint  | NOTHING    | Invoice     |
#   When collect_type_references is called with d-001 and the Module
#   Then the returned references are exactly these
#     | name     | referrer | referrer_id | site names                |
#     | str      | app      | d-001       | load, param id            |
#     | NOTHING  | app      | d-001       | load, param hint          |
#     | Invoice  | app      | d-001       | load, return              |
#     | Money    | app      | d-001       | Invoice, field amount     |
#     | list     | app      | d-001       | Invoice, field tags       |
#     | Optional | app      | d-001       | Invoice, field tags       |
#   And Invoice is returned although the Module declares it, because resolve_name decides what is local
#   And each name that extract_type_names yields for a signature or field produces its own reference
#   When collect_type_references is called with d-002 and the same Module
#   Then every returned reference has referrer app and referrer_id d-002
#   And the module name app does not decide the referrer_id
#
# Inheritance (full text of the .hd declarations this probe inherits from):
#   type TypeReference = {
#     name: str
#     referrer: str
#     referrer_id: str
#     site: str
#   }
#
#   fn extract_type_names : (type_value: Type) -> list<str> note "Returns the name of every Atom in one already-parsed Type, including the names of Atoms nested inside Atom args. The input is the existing Atom shape (name and args, each arg a Type), so this function does not parse type text. Names are returned exactly as stored, in the order the walk meets them. The two absence atoms NOTHING and Absent are returned like any other name."
#
#   fn collect_type_references : (declaration_id: str, module: Module) -> list<TypeReference> invokes extract_type_names note "Walks every function signature and every type field in one parsed Module and returns one TypeReference for each name that extract_type_names yields. Each reference carries the module's declaration_id as referrer_id, the module's name as referrer, and a site that names the function and the parameter, return or field where the name appears. Names the module declares itself are still returned, because resolve_name decides what is local."
#
# Assumed Module dict keys (the supplied HD does not declare the Module record):
#   Module   = {"name": str, "types": [TypeDecl], "functions": [FnDecl]}
#   TypeDecl = {"name": str, "fields": [{"name": str, "type": Type}]}
#   FnDecl   = {"name": str, "params": [{"name": str, "type": Type}], "return_type": Type}
#   Type     = [{"name": str, "args": [Type]}]
# Initial red: honest_design.type_resolution does not exist, so the import raises ModuleNotFoundError.


def probe_collect_type_references():
    try:
        from honest_design.type_resolution import collect_type_references
    except ImportError as error:
        return [str(error)]

    def atom(name, *args):
        return {"name": name, "args": list(args)}

    module = {
        "name": "app",
        "types": [
            {
                "name": "Invoice",
                "alias": [],
                "record": [
                    {"name": "amount", "type": [atom("Money")]},
                    {"name": "tags", "type": [atom("list", [atom("Optional")])]},
                ],
            }
        ],
        "functions": [
            {
                "name": "load",
                "params": [
                    {"name": "id", "type": [atom("str")]},
                    {"name": "hint", "type": [atom("NOTHING")]},
                ],
                "ret": [atom("Invoice")],
            }
        ],
    }

    expected = [
        ("str", ["load", "param id"]),
        ("NOTHING", ["load", "param hint"]),
        ("Invoice", ["load", "return"]),
        ("Money", ["Invoice", "field amount"]),
        ("list", ["Invoice", "field tags"]),
        ("Optional", ["Invoice", "field tags"]),
    ]

    mismatches = []

    for declaration_id in ("d-001", "d-002"):
        result = collect_type_references(declaration_id, module)

        if not isinstance(result, list):
            mismatches.append(f"{declaration_id}: result is {type(result).__name__}, expected list")
            continue

        if len(result) != len(expected):
            mismatches.append(
                f"{declaration_id}: returned {len(result)} references, expected {len(expected)}: "
                f"{[(r.get('name'), r.get('site')) for r in result if isinstance(r, dict)]}"
            )

        for index, reference in enumerate(result):
            if not isinstance(reference, dict):
                mismatches.append(f"{declaration_id}: reference {index} is {type(reference).__name__}, expected dict")
                continue
            if set(reference.keys()) != {"name", "referrer", "referrer_id", "site"}:
                mismatches.append(f"{declaration_id}: reference {index} keys are {sorted(reference.keys())}")
            if reference.get("referrer") != "app":
                mismatches.append(
                    f"{declaration_id}: reference {index} ({reference.get('name')}) referrer is "
                    f"{reference.get('referrer')!r}, expected 'app'"
                )
            if reference.get("referrer_id") != declaration_id:
                mismatches.append(
                    f"{declaration_id}: reference {index} ({reference.get('name')}) referrer_id is "
                    f"{reference.get('referrer_id')!r}, expected {declaration_id!r}"
                )

        unmatched = [r for r in result if isinstance(r, dict)]
        for name, pieces in expected:
            found = None
            for candidate in unmatched:
                site = candidate.get("site")
                if (
                    candidate.get("name") == name
                    and isinstance(site, str)
                    and all(piece in site for piece in pieces)
                ):
                    found = candidate
                    break
            if found is None:
                mismatches.append(
                    f"{declaration_id}: no reference with name {name!r} and site containing {pieces}"
                )
            else:
                unmatched.remove(found)

        for leftover in unmatched:
            mismatches.append(
                f"{declaration_id}: unexpected reference name {leftover.get('name')!r} site {leftover.get('site')!r}"
            )

    alias_module = {
        "name": "app",
        "types": [
            {
                "name": "Cards",
                "alias": [atom("map", [atom("str")], [atom("list", [atom("Card")])])],
                "record": [],
            },
            {"name": "Card", "alias": [], "record": []},
        ],
        "functions": [],
    }

    alias_result = collect_type_references("d-001", alias_module)

    if not isinstance(alias_result, list):
        mismatches.append(f"alias: result is {type(alias_result).__name__}, expected list")
        return mismatches

    alias_expected_names = ["Card", "list", "map", "str"]
    alias_actual_names = sorted(
        str(reference.get("name")) for reference in alias_result if isinstance(reference, dict)
    )
    if alias_actual_names != alias_expected_names:
        mismatches.append(
            f"alias: reference names are {alias_actual_names}, expected {alias_expected_names}, one each"
        )

    for index, reference in enumerate(alias_result):
        if not isinstance(reference, dict):
            mismatches.append(f"alias: reference {index} is {type(reference).__name__}, expected dict")
            continue
        if set(reference.keys()) != {"name", "referrer", "referrer_id", "site"}:
            mismatches.append(f"alias: reference {index} keys are {sorted(reference.keys())}")
        if reference.get("site") != "Cards, alias":
            mismatches.append(
                f"alias: reference {index} ({reference.get('name')}) site is "
                f"{reference.get('site')!r}, expected 'Cards, alias'"
            )
        if reference.get("referrer") != "app":
            mismatches.append(
                f"alias: reference {index} ({reference.get('name')}) referrer is "
                f"{reference.get('referrer')!r}, expected 'app'"
            )
        if reference.get("referrer_id") != "d-001":
            mismatches.append(
                f"alias: reference {index} ({reference.get('name')}) referrer_id is "
                f"{reference.get('referrer_id')!r}, expected 'd-001'"
            )

    card_references = [
        reference
        for reference in alias_result
        if isinstance(reference, dict) and reference.get("name") == "Card"
    ]
    if len(card_references) != 1:
        mismatches.append(
            f"alias: Card appears {len(card_references)} times, expected 1 although the module declares Card"
        )

    return mismatches
