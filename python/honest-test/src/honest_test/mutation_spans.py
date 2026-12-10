import hashlib

from honest_parse import walk


# inherits: hd=python/honest-test/honest-test-pure.hd::build_mutation_span_index -> feature=specs/features/honest-test.feature::build_mutation_span_index records byte spans keyed by location text for repeated tokens and multibyte source -> test=python/honest-test/conformance/probe_build_mutation_span_index.py::probe_build_mutation_span_index
# hd: build_mutation_span_index
def build_mutation_span_index(root, source: str) -> dict:
    data = source.encode("utf-8")
    return {
        "source_digest": hashlib.sha256(data).hexdigest(),
        "source_byte_length": len(data),
        "spans": {
            f"{node.start_point}-{node.end_point}": {
                "start_byte": node.start_byte,
                "end_byte": node.end_byte,
            }
            for node in walk(root)
        },
    }


# inherits: hd=python/honest-test/honest-test-pure.hd::apply_verified_mutation -> feature=specs/features/honest-test.feature::apply_verified_mutation returns one edit or one first-failure refusal for each case below -> test=python/honest-test/conformance/probe_apply_verified_mutation.py::probe_apply_verified_mutation
# hd: apply_verified_mutation
def apply_verified_mutation(source: str, span_index: dict, mutant: dict) -> dict:
    data = source.encode("utf-8")
    location = mutant["location"]
    original = mutant["original"].encode("utf-8")
    replacement = mutant["replacement"].encode("utf-8")
    spans = span_index["spans"]
    start = lambda: spans[location]["start_byte"]
    end = lambda: spans[location]["end_byte"]
    continuation = lambda position: any(
        map(lambda byte: byte & 0xC0 == 0x80, data[position:position + 1])
    )
    checks = (
        (
            "stale_index",
            lambda: hashlib.sha256(data).hexdigest() != span_index["source_digest"]
            or len(data) != span_index["source_byte_length"],
        ),
        ("unknown_location", lambda: location not in spans),
        ("invalid_span", lambda: not (0 <= start() <= end() <= len(data))),
        ("not_char_boundary", lambda: continuation(start()) or continuation(end())),
        ("original_mismatch", lambda: data[start():end()] != original),
    )
    failed = next(filter(lambda check: check[1](), checks), None)
    apply = lambda: {
        "edits": [
            {
                "source": (data[:start()] + replacement + data[end():]).decode("utf-8"),
                "span": {"start_byte": start(), "end_byte": end()},
                "original": mutant["original"],
                "replacement": mutant["replacement"],
            }
        ],
        "refusals": [],
    }
    refuse = lambda: {
        "edits": [],
        "refusals": [{"reason": failed[0], "location": location}],
    }
    outcomes = {True: apply, False: refuse}
    return outcomes[failed is None]()


# inherits: hd=python/honest-test/honest-test-pure.hd::plan_mutation_run -> feature=specs/features/honest-test.feature::plan_mutation_run returns an empty plan when no files are given -> test=python/honest-test/conformance/probe_plan_mutation_run.py::_check_empty
# inherits: hd=python/honest-test/honest-test-pure.hd::plan_mutation_run -> feature=specs/features/honest-test.feature::plan_mutation_run keeps empty files between files that have edits -> test=python/honest-test/conformance/probe_plan_mutation_run.py::_check_empty_file_preserved
# inherits: hd=python/honest-test/honest-test-pure.hd::plan_mutation_run -> feature=specs/features/honest-test.feature::plan_mutation_run keeps applied edits in candidate order -> test=python/honest-test/conformance/probe_plan_mutation_run.py::_check_edit_order
# inherits: hd=python/honest-test/honest-test-pure.hd::plan_mutation_run -> feature=specs/features/honest-test.feature::plan_mutation_run refuses with the first refusal in file order and candidate order -> test=python/honest-test/conformance/probe_plan_mutation_run.py::_check_first_refusal
# hd: plan_mutation_run
def plan_mutation_run(files):
    refusals = (
        refusal
        for file in files
        for application in file["applications"]
        for refusal in application["refusals"]
    )
    refusal = next(refusals, None)
    return {
        True: lambda: {
            "runnable": [
                {
                    "source": file["source"],
                    "edits": [
                        edit for application in file["applications"] for edit in application["edits"]
                    ],
                }
                for file in files
            ]
        },
        False: lambda: {
            "problem": f"mutation refused: {refusal['reason']} at {refusal['location']}",
            "remedy": "regenerate the mutants from the current source and rerun",
        },
    }[refusal is None]()
