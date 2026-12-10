"""Verify splicing without a second tree or the human location stamp."""

from honest_mutation.run import build_inventory


def probe_build_inventory_direct_ranges():
    text = "é = 0\nother = 0\n"
    sources = [{"unit": "src.py", "path": "/inert/src.py", "fqmn": "src", "text": text}]
    first = text.encode().index(b"0")
    candidate = {
        "location": "diagnostic only",
        "span": {"start_byte": first, "end_byte": first + 1},
        "original": "0",
        "replacement": "1",
        "change_kind": "number_shift",
    }
    cases = [
        candidate, {**candidate, "span": None},
        {**candidate, "span": {"start_byte": 1, "end_byte": 1}, "original": ""},
        {**candidate, "span": {"start_byte": -1, "end_byte": 0}},
        {**candidate, "original": "8"},
        {**candidate, "span": {"start_byte": False, "end_byte": 2}, "original": "é"},
    ]
    try:
        inventory = build_inventory(sources, {"changes": {"src.py": cases}, "unparsed": []})
    except KeyError as error:
        return [f"Inventory still requires a lookup input: {error}"]
    if [(job["position"], job["source"]) for job in inventory["jobs"]] != [(0, "é = 1\nother = 0\n")]:
        return [f"Wrong verified numeric splice: {inventory}"]
    expected = ["unknown_site", "unknown_site", "unknown_site", "original_mismatch", "unknown_site"]
    if [row["splice"]["cause"] for row in inventory["candidates"][1:]] != expected:
        return [f"Wrong refusal evidence: {inventory}"]
    if inventory["candidates"][0]["location"] != "diagnostic only":
        return ["Diagnostic location changed while splicing"]
    return []
