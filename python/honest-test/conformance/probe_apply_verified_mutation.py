# scenario: apply_verified_mutation returns one edit or one first-failure refusal for each case below
# inherits: hd=python/honest-test/honest-test-pure.hd::apply_verified_mutation -> feature=specs/features/honest-test.feature::apply_verified_mutation returns one edit or one first-failure refusal for each case below
# hd: python/honest-test/honest-test-pure.hd::apply_verified_mutation
#   Scenario: apply_verified_mutation returns one edit or one first-failure refusal for each case below
#     Given S is "before = 1\nshown = 1\nprint(shown)\n" with 34 bytes
#     And IS is the SpanIndex built for S with spans "Point(row=0, column=9)-Point(row=0, column=10)" as 9 to 10 and "Point(row=1, column=8)-Point(row=1, column=9)" as 19 to 20
#     And M is "é = 1; shown = 1; print(shown)\n" with 32 bytes
#     And IM is the SpanIndex built for M with span "Point(row=0, column=16)-Point(row=0, column=17)" as 16 to 17
#     When apply_verified_mutation is called with the source, index, and Mutant of each row
#       | case                         | source          | index                                       | location                                            | original | replacement | result                                                                                           |
#       | repeated token, second one   | S               | IS                                          | Point(row=1, column=8)-Point(row=1, column=9)       | 1        | 0           | edit: source "before = 1\nshown = 0\nprint(shown)\n", span 19 to 20, first "1" untouched         |
#       | multibyte text before span   | M               | IM                                          | Point(row=0, column=16)-Point(row=0, column=17)     | 1        | 0           | edit: source "é = 1; shown = 0; print(shown)\n", span 16 to 17                                     |
#       | stale snapshot, same length  | "before = 2\nshown = 1\nprint(shown)\n" | IS            | Point(row=1, column=8)-Point(row=1, column=9)       | 1        | 0           | refusal stale_index, location copied unchanged                                                   |
#       | stale snapshot, other length | "before = 1\nshown = 1\nprint(shown)\n\n" | IS          | Point(row=1, column=8)-Point(row=1, column=9)       | 1        | 0           | refusal stale_index                                                                              |
#       | stale and bogus location     | "before = 2\nshown = 1\nprint(shown)\n" | IS            | Point(row=9, column=0)-Point(row=9, column=1)       | 1        | 0           | refusal stale_index, the first failed check                                                      |
#       | bogus location               | S               | IS                                          | Point(row=9, column=0)-Point(row=9, column=1)       | 1        | 0           | refusal unknown_location                                                                         |
#       | negative span                | S               | IS with that location mapped to -1 to 3     | Point(row=1, column=8)-Point(row=1, column=9)       | 1        | 0           | refusal invalid_span                                                                             |
#       | start greater than end       | S               | IS with that location mapped to 20 to 19    | Point(row=1, column=8)-Point(row=1, column=9)       | 1        | 0           | refusal invalid_span                                                                             |
#       | span past end of source      | S               | IS with that location mapped to 33 to 35    | Point(row=1, column=8)-Point(row=1, column=9)       | 1        | 0           | refusal invalid_span, because 35 exceeds 34                                                      |
#       | start inside é               | M               | IM with that location mapped to 1 to 3      | Point(row=0, column=16)-Point(row=0, column=17)     | 1        | 0           | refusal not_char_boundary, because byte 1 is a continuation byte                                 |
#       | end inside é                 | M               | IM with that location mapped to 0 to 1      | Point(row=0, column=16)-Point(row=0, column=17)     | 1        | 0           | refusal not_char_boundary, because byte 1 is a continuation byte                                 |
#       | original mismatch            | S               | IS                                          | Point(row=1, column=8)-Point(row=1, column=9)       | 2        | 0           | refusal original_mismatch, because the bytes in 19 to 20 are "1"                                  |
#       | zero-length span             | S               | IS with that location mapped to 19 to 19    | Point(row=1, column=8)-Point(row=1, column=9)       | (empty)  | X           | edit: source "before = 1\nshown = X1\nprint(shown)\n", span 19 to 19, original ""                  |
#       | span at end of file          | S               | IS with that location mapped to 34 to 34    | Point(row=1, column=8)-Point(row=1, column=9)       | (empty)  | # end\n     | edit: source "before = 1\nshown = 1\nprint(shown)\n# end\n", span 34 to 34                         |
#       | empty replacement            | S               | IS                                          | Point(row=1, column=8)-Point(row=1, column=9)       | 1        | (empty)     | edit: source "before = 1\nshown = \nprint(shown)\n", span 19 to 20, replacement ""                   |
#     Then every edit row returns edits with one AppliedEdit and refusals empty
#     And every refusal row returns refusals with one MutationRefusal and edits empty
#     And every edit leaves all bytes outside its span unchanged
#     And every refusal leaves the caller's source untouched
#
#   type ByteSpan = {
#     start_byte: int
#     end_byte: int
#   } note "a half-open range of UTF-8 byte offsets into one source, start_byte inclusive and end_byte exclusive. Offsets count bytes of the encoded source, never characters, so a multibyte character before the span shifts the offsets by its encoded width."
#
#   type SpanIndex = {
#     source_digest: str
#     source_byte_length: int
#     spans: dict<str, ByteSpan>
#   } note "the lookup table build_mutation_span_index produces for one exact source (section 9.6). source_digest is the lowercase hexadecimal SHA-256 digest of the source encoded as UTF-8, and source_byte_length is the count of those bytes; both are evidence of which source the index was built from. spans maps each tree-sitter node's location text, exactly as a Mutant carries it in location, to that node's ByteSpan. The runner never parses a location text. It uses the text only as a key into spans."
#
#   type AppliedEdit = {
#     source: str
#     span: ByteSpan
#     original: str
#     replacement: str
#   } note "the result of one mutation that was applied (section 9.6). source is the full mutated source. span is the byte range of the original source that was replaced. original is the exact text removed and replacement is the exact text inserted, both copied from the verified Mutant. Every byte of the input source outside span is unchanged in source."
#
#   type MutationRefusal = {
#     reason: str
#     location: str
#   } note "the plain record apply_verified_mutation returns in place of an edit when it declines a Mutant. reason is one key of the refusal_reasons set. location is the location text of the refused Mutant, copied unchanged. A refusal leaves the caller's source untouched."
#
#   type MutationApplication = {
#     edits: list<AppliedEdit>
#     refusals: list<MutationRefusal>
#   } note "the by-value outcome of apply_verified_mutation. Exactly one of the two lists holds exactly one member and the other is empty: edits holds the AppliedEdit when the Mutant was applied, refusals holds the MutationRefusal when it was declined."
#
#   set refusal_reasons = {
#     "stale_index"         : "the digest or byte length of the source passed in differs from the source_digest or source_byte_length the SpanIndex records, so the index was built from a different source",
#     "unknown_location"    : "the Mutant's location text is not a key in the SpanIndex spans",
#     "invalid_span"        : "the indexed span does not lie within the source byte length, or its start_byte is greater than its end_byte",
#     "not_char_boundary"   : "the span's start_byte or end_byte falls inside a multibyte UTF-8 character, so slicing there would not yield valid UTF-8",
#     "original_mismatch"   : "the bytes of the source inside the span do not equal the Mutant's original text encoded as UTF-8"
#   }
#
#   fn apply_verified_mutation : (source: str, span_index: SpanIndex, mutant: Mutant) -> MutationApplication note "applies one Mutant to source only when every check passes (section 9.6). source is the text to mutate. span_index is the SpanIndex built for the source the Mutant was generated against. mutant is a Mutant exactly as mutate_source produced it. It checks in this order: the digest and byte length of source match span_index, the mutant's location is a key in spans, the span lies within the source bytes, both span ends fall on UTF-8 character boundaries, and the source bytes inside the span equal the mutant's original encoded as UTF-8. When all five hold it returns an application whose edits list holds an AppliedEdit with the bytes outside the span preserved and replacement written in place of original. When any check fails it returns an application whose refusals list holds a MutationRefusal naming the first failed check from refusal_reasons. It reads no world and returns pure data."
#
#   entry "export honest_test" -> apply_verified_mutation

import copy
import hashlib

# change_kind is not named by the scenario and apply_verified_mutation does not read it.
# OPEN ITEM FOR THE HD AUTHOR: confirm this value is a member of the Mutant change_kind vocabulary.
CHANGE_KIND = "replace"

LOC_S0 = "Point(row=0, column=9)-Point(row=0, column=10)"
LOC_S1 = "Point(row=1, column=8)-Point(row=1, column=9)"
LOC_BOGUS = "Point(row=9, column=0)-Point(row=9, column=1)"
LOC_M = "Point(row=0, column=16)-Point(row=0, column=17)"

S = "before = 1\nshown = 1\nprint(shown)\n"
M = "é = 1; shown = 1; print(shown)\n"
STALE_SAME_LENGTH = "before = 2\nshown = 1\nprint(shown)\n"
STALE_OTHER_LENGTH = "before = 1\nshown = 1\nprint(shown)\n\n"

IS_SPANS = {LOC_S0: (9, 10), LOC_S1: (19, 20)}
IM_SPANS = {LOC_M: (16, 17)}


def index_for(source, spans):
    encoded = source.encode("utf-8")
    return {
        "source_digest": hashlib.sha256(encoded).hexdigest(),
        "source_byte_length": len(encoded),
        "spans": {
            location: {"start_byte": start, "end_byte": end}
            for location, (start, end) in spans.items()
        },
    }


def edit(source, start, end, original, replacement):
    return {
        "edits": [
            {
                "source": source,
                "span": {"start_byte": start, "end_byte": end},
                "original": original,
                "replacement": replacement,
            }
        ],
        "refusals": [],
    }


def refusal(reason, location):
    return {"edits": [], "refusals": [{"reason": reason, "location": location}]}


def row(case, source, index, location, original, replacement, expected):
    return {
        "case": case,
        "source": source,
        "index": index,
        "location": location,
        "original": original,
        "replacement": replacement,
        "expected": expected,
    }


IS = index_for(S, IS_SPANS)
IM = index_for(M, IM_SPANS)


def is_mapped(start, end):
    return index_for(S, {**IS_SPANS, LOC_S1: (start, end)})


def im_mapped(start, end):
    return index_for(M, {**IM_SPANS, LOC_M: (start, end)})


ROWS = [
    row("complete initial multibyte character", M, im_mapped(0, 2), LOC_M, "é", "e",
        edit("e = 1; shown = 1; print(shown)\n", 0, 2, "é", "e")),
    row("repeated token, second one", S, IS, LOC_S1, "1", "0",
        edit("before = 1\nshown = 0\nprint(shown)\n", 19, 20, "1", "0")),
    row("multibyte text before span", M, IM, LOC_M, "1", "0",
        edit("é = 1; shown = 0; print(shown)\n", 16, 17, "1", "0")),
    row("stale snapshot, same length", STALE_SAME_LENGTH, IS, LOC_S1, "1", "0",
        refusal("stale_index", LOC_S1)),
    row("stale snapshot, other length", STALE_OTHER_LENGTH, IS, LOC_S1, "1", "0",
        refusal("stale_index", LOC_S1)),
    row("stale and bogus location", STALE_SAME_LENGTH, IS, LOC_BOGUS, "1", "0",
        refusal("stale_index", LOC_BOGUS)),
    row("bogus location", S, IS, LOC_BOGUS, "1", "0",
        refusal("unknown_location", LOC_BOGUS)),
    row("negative span", S, is_mapped(-1, 3), LOC_S1, "1", "0",
        refusal("invalid_span", LOC_S1)),
    row("start greater than end", S, is_mapped(20, 19), LOC_S1, "1", "0",
        refusal("invalid_span", LOC_S1)),
    row("span past end of source", S, is_mapped(33, 35), LOC_S1, "1", "0",
        refusal("invalid_span", LOC_S1)),
    row("start inside é", M, im_mapped(1, 3), LOC_M, "1", "0",
        refusal("not_char_boundary", LOC_M)),
    row("end inside é", M, im_mapped(0, 1), LOC_M, "1", "0",
        refusal("not_char_boundary", LOC_M)),
    row("original mismatch", S, IS, LOC_S1, "2", "0",
        refusal("original_mismatch", LOC_S1)),
    row("zero-length span", S, is_mapped(19, 19), LOC_S1, "", "X",
        edit("before = 1\nshown = X1\nprint(shown)\n", 19, 19, "", "X")),
    row("span at end of file", S, is_mapped(34, 34), LOC_S1, "", "# end\n",
        edit("before = 1\nshown = 1\nprint(shown)\n# end\n", 34, 34, "", "# end\n")),
    row("empty replacement", S, IS, LOC_S1, "1", "",
        edit("before = 1\nshown = \nprint(shown)\n", 19, 20, "1", "")),
]


def outside_span_mismatches(case, source, result):
    applied = result["edits"][0]
    start = applied["span"]["start_byte"]
    end = applied["span"]["end_byte"]
    before = source.encode("utf-8")
    after = applied["source"].encode("utf-8")
    replacement_length = len(applied["replacement"].encode("utf-8"))
    mismatches = []
    if after[:start] != before[:start]:
        mismatches.append(case + ": bytes before the span changed")
    if after[start + replacement_length:] != before[end:]:
        mismatches.append(case + ": bytes after the span changed")
    return mismatches


def check_row(apply_verified_mutation, case_row):
    case = case_row["case"]
    index_snapshot = copy.deepcopy(case_row["index"])
    mutant = {
        "location": case_row["location"],
        "change_kind": CHANGE_KIND,
        "original": case_row["original"],
        "replacement": case_row["replacement"],
    }
    try:
        result = apply_verified_mutation(case_row["source"], case_row["index"], mutant)
    except Exception as error:
        return [case + ": raised " + type(error).__name__ + ": " + str(error)]
    mismatches = []
    if result != case_row["expected"]:
        mismatches.append(case + ": expected " + repr(case_row["expected"]) + ", got " + repr(result))
    elif result["edits"]:
        mismatches.extend(outside_span_mismatches(case, case_row["source"], result))
    if case_row["index"] != index_snapshot:
        mismatches.append(case + ": the caller's span index was modified")
    return mismatches


def probe_apply_verified_mutation():
    try:
        from honest_test.mutation_spans import apply_verified_mutation
    except ImportError as error:
        return ["red: apply_verified_mutation is not importable from honest_test.mutation_spans: " + str(error)]
    mismatches = []
    for case_row in ROWS:
        mismatches.extend(check_row(apply_verified_mutation, case_row))
    return mismatches


def probe_complete_clause_removal():
    from honest_parse import walk
    from honest_test import parse_source
    from _cleanup_control import run_mutant_suite
    from honest_test.mutation_spans import apply_verified_mutation, build_mutation_span_index, plan_mutation_run

    source = "if False:\n    print('unused')\nelse:\n    print('only')\n"
    root = parse_source(source)
    site, = [node for node in walk(root) if node.type == "else_clause"]
    mutant = {
        "location": f"{site.start_point}-{site.end_point}",
        "change_kind": "line_removal",
        "original": site.text.decode("utf-8"),
        "replacement": "",
    }
    application = apply_verified_mutation(source, build_mutation_span_index(root, source), mutant)
    plan = plan_mutation_run([{"source": source, "applications": [application]}])
    edits = plan.get("runnable", [{}])[0].get("edits", [])
    expected = "if False:\n    print('unused')\n\n"
    if len(edits) != 1 or edits[0]["source"] != expected:
        return [f"the complete clause must be removed within its parser span: {plan!r}"]
    if run_mutant_suite(edits[0]["source"]) != {"output": "", "completed": True}:
        return ["the source with the full clause removed must still run"]
    return []


def run():
    mismatches = probe_apply_verified_mutation() + probe_complete_clause_removal()
    for mismatch in mismatches:
        print(mismatch)
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(run())
