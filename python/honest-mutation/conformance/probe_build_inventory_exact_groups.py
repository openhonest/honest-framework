"""Pin one dispatch per verified edit and one inventory row per generated label."""

import honest_parse
from honest_mutation.schedule_results import build_inventory


def probe_build_inventory_exact_groups():
    text = "one = 0\ntwo = 0\n"
    tree = honest_parse.parse(text.encode(), "python")
    first, second = [node for assignment in tree.root_node.named_children for node in assignment.named_children[0].named_children if node.type == "integer"]
    location = lambda node: f"{node.start_point}-{node.end_point}"
    primary = {"span": {"start_byte": first.start_byte, "end_byte": first.end_byte}, "location": location(first), "original": "0", "replacement": "1", "change_kind": "number_shift"}
    sibling = {**primary, "change_kind": "constant_replace"}
    other_range = {**primary, "span": {"start_byte": second.start_byte, "end_byte": second.end_byte}, "location": location(second)}
    other_bytes = {**primary, "replacement": "2"}
    refused = {**primary, "location": "unknown", "span": None}
    first_unit, other_unit = "honest-fx/src/a.py", "honest-fx/src/b.py"
    sources = [
        {"unit": unit, "fqmn": unit, "path": "/" + unit, "text": text}
        for unit in (first_unit, other_unit)
    ]
    parsed = {
        "changes": {first_unit: [primary, sibling, other_range, other_bytes, refused], other_unit: [primary]},
        "unparsed": [],
    }
    result = build_inventory(sources, parsed)
    jobs = [entry["position"] for entry in result["jobs"]]
    leaders = [entry.get("shared_run") for entry in result["candidates"]]
    kinds = [entry["change_kind"] for entry in result["candidates"]]
    if jobs != [0, 2, 3, 5] or leaders != [0, 0, None, None, None, None]:
        return [f"Wrong physical job grouping: {jobs}, leaders: {leaders}"]
    if kinds != ["number_shift", "constant_replace"] + ["number_shift"] * 4:
        return [f"Lost raw candidate provenance: {kinds}"]
    return []
