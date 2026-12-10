"""Sharing copies evidence, without granting any sibling a set-aside."""

from honest_mutation.schedule_results import build_capture, share_results, tally_gate
from honest_mutation.capture import new_candidate
from honest_mutation.report import build_entries


def probe_share_results():
    span = {"start_byte": 0, "end_byte": 1}
    candidates = [
        {**new_candidate("a.py", operator, "location", "0", "1", operator, span, None), "shared_run": 0}
        for operator in ("number_shift", "constant_replace")
    ]
    inventory = {"candidates": candidates, "jobs": [{}], "unparsed": []}
    survived = {"observation": "survived", "cause": None}
    outcomes = share_results(inventory, {0: survived})
    if outcomes != {0: survived, 1: survived} or share_results(inventory, {}) != {}:
        return ["A run result must reach both labels, and no result must reach neither"]
    if share_results(inventory, {0: "deadline", -1: "baseline"}) != {0: "deadline", 1: "deadline", -1: "baseline"}:
        return ["Bound evidence must reach both labels and preserve independent evidence"]
    tally = tally_gate(inventory, outcomes, survived, {"number_shift": "reviewed"}, None)
    if tally["set_aside"] != 1 or len(tally["undeclared"]) != 1:
        return [f"Sharing a run changed per-label approval: {tally}"]
    caught = {"observation": "caught", "cause": None}
    captured = build_capture(inventory, share_results(inventory, {0: caught}), share_results(inventory, {0: "law"}), survived, 0, None)
    entries = build_entries({"units": []}, captured["changes"])
    if [(entry["shared_run"], entry["observation"], entry["law"]) for entry in entries] != [(0, "caught", "law")] * 2:
        return [f"The two evidence entries did not identify the same run: {entries}"]
    return []
