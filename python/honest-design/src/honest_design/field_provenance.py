"""Check local record field bindings independently in each declared incoming path."""

from honest_design.result import fault


def _named_records(atoms, records):
    return list(filter(lambda name: name in records, (atom["name"] for atom in atoms)))


def _required_fields(fields):
    absence = {"Absent", "NOTHING"}
    entries = filter(lambda entry: absence.isdisjoint(atom["name"] for atom in entry[1]), fields.items())
    return [name for name, _ in entries]


def _requirements(step, function, records):
    requirements = []
    for param in function["params"]:
        for record in _named_records(param["type"], records):
            fields = records[record]
            required = _required_fields(fields)
            match param["name"] == step["parameter"]:
                case True:
                    required = list(filter(lambda name: name == step["field"], required))
            requirements.append((record, required))
    return requirements


def _valid_projection(step, function, records):
    match step["parameter"]:
        case "":
            return True
    params = filter(lambda param: param["name"] == step["parameter"], function["params"])
    names = [name for param in params for name in _named_records(param["type"], records)]
    return bool(names) and all(step["field"] in records[name] for name in names)


def _return_record(function, records):
    arms = filter(lambda atom: atom["name"] != "Fault", function["ret"])
    match [atom["name"] for atom in arms]:
        case [record]:
            match record in records:
                case True:
                    return record
    return ""


def _step_problem(step, function, records):
    match function is None:
        case True:
            return "The step must name a local function."
    match not _valid_projection(step, function, records):
        case True:
            return "The projection must name a field on its record parameter."
    record = _return_record(function, records)
    match step["whole"] and not record:
        case True:
            return "A whole step must return one unambiguous local record."
    match step["bindings"]:
        case [_, *_]:
            match record:
                case "":
                    return "A field-binding step must return one unambiguous local record."
            match not records[record].keys() >= set(step["bindings"]):
                case True:
                    return "Each bound field must be declared on the returned record."
            match function["role"] in {"boundary_in", "reader"}:
                case True:
                    return "An input boundary or reader supplies a full record."
    return ""


def _missing(step, path, function, records, available):
    missing = []
    reported = set()
    for record, names in _requirements(step, function, records):
        for name in names:
            match name not in available[record] and (record, name) not in reported:
                case True:
                    reported.add((record, name))
                    detail = {"consumer": step["function"], "record": record, "field": name, "path": path}
                    missing.append(fault(
                        "missing_path_field",
                        f"'{step['function']}' requires '{record}.{name}' on ordered path '{path}'.",
                        "client",
                        detail,
                    ))
    return missing


def _establish(step, function, records):
    record = _return_record(function, records)
    match record:
        case "":
            return {}
    match step["whole"] or function["role"] in {"boundary_in", "reader"}:
        case True:
            return {record: list(records[record])}
        case _:
            return {record: step["bindings"]}


def ordered_path_faults(module, records):
    match module:
        case {"ordered_paths": paths}:
            pass
        case _:
            return []
    functions = {function["name"]: function for function in module["functions"]}
    findings = []
    seen = set()
    for path in paths:
        name = path["name"]
        match name in seen:
            case True:
                findings.append(fault("duplicate_ordered_path", f"Ordered path '{name}' is declared twice.", "client", {"path": name}))
        seen.add(name)
        available = {record: set() for record in records}
        for step in path["steps"]:
            function = functions.get(step["function"])
            match _step_problem(step, function, records):
                case "":
                    pass
                case problem:
                    findings.append(fault("invalid_ordered_path_step", problem, "client", {"path": name, "function": step["function"]}))
                    continue
            findings.extend(_missing(step, name, function, records, available))
            for record, fields in _establish(step, function, records).items():
                available[record].update(fields)
    return findings
