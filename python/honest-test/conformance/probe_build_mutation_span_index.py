# scenario: build_mutation_span_index records byte spans keyed by location text for repeated tokens and multibyte source
# inherits: hd=python/honest-test/honest-test-pure.hd::build_mutation_span_index -> feature=specs/features/honest-test.feature::build_mutation_span_index records byte spans keyed by location text for repeated tokens and multibyte source
# hd: python/honest-test/honest-test-pure.hd::build_mutation_span_index
# Scenario: build_mutation_span_index records byte spans keyed by location text for repeated tokens and multibyte source
#   Given the source "before = 1\nshown = 1\nprint(shown)\n" has been parsed by the caller and root is its tree-sitter root Node
#   When build_mutation_span_index is called with root and that source
#   Then source_byte_length is 34
#   And source_digest is the lowercase hexadecimal SHA-256 digest of those 34 UTF-8 bytes
#   And spans contains the key "Point(row=0, column=9)-Point(row=0, column=10)" with ByteSpan start_byte 9 and end_byte 10
#   And spans contains the key "Point(row=1, column=8)-Point(row=1, column=9)" with ByteSpan start_byte 19 and end_byte 20
#   And the two keys above are distinct although both nodes have the text "1"
#   Given the source "é = 1; shown = 1; print(shown)\n" has been parsed by the caller and root is its tree-sitter root Node
#   When build_mutation_span_index is called with root and that source
#   Then source_byte_length is 32 and not 31, because é encodes as 2 bytes
#   And spans contains the key "Point(row=0, column=16)-Point(row=0, column=17)" with ByteSpan start_byte 16 and end_byte 17
#   And spans contains the key "Point(row=0, column=5)-Point(row=0, column=6)" with ByteSpan start_byte 5 and end_byte 6
#   And each key's column numbers equal its byte offsets on row 0, and no key is parsed to produce a span
# type ByteSpan = {start_byte: int, end_byte: int}
#   a half-open range of UTF-8 byte offsets into one source, start_byte inclusive and end_byte exclusive. Offsets count bytes of the encoded source, never characters, so a multibyte character before the span shifts the offsets by its encoded width.
# type SpanIndex = {source_digest: str, source_byte_length: int, spans: dict<str, ByteSpan>}
#   the lookup table build_mutation_span_index produces for one exact source (section 9.6). source_digest is the lowercase hexadecimal SHA-256 digest of the source encoded as UTF-8, and source_byte_length is the count of those bytes. spans maps each tree-sitter node's location text, exactly as a Mutant carries it in location, to that node's ByteSpan. The runner never parses a location text. It uses the text only as a key into spans.
# fn build_mutation_span_index : (root: Node, source: str) -> SpanIndex pure_call "honest-parse-tree.walk"
#   walks a tree-sitter tree the caller has already parsed and records every node's location and byte span (section 9.6). root is the tree's root Node. source is the exact text the tree was parsed from. It returns a SpanIndex that stores the UTF-8 SHA-256 digest and byte length of source, and maps each node's location text to that node's ByteSpan, using the node's own start and end byte offsets. It does not parse location text and does not parse source. It reads no world and returns pure data.
# entry "export honest_test" -> build_mutation_span_index

import hashlib
import re

# Each row: (label, source, expected byte length, {location key: (start_byte, end_byte)}, keys that must differ)
ROWS = [
    (
        "repeated token, ascii source",
        "before = 1\nshown = 1\nprint(shown)\n",
        34,
        {
            "Point(row=0, column=9)-Point(row=0, column=10)": (9, 10),
            "Point(row=1, column=8)-Point(row=1, column=9)": (19, 20),
        },
        (
            "Point(row=0, column=9)-Point(row=0, column=10)",
            "Point(row=1, column=8)-Point(row=1, column=9)",
        ),
    ),
    (
        "multibyte source",
        "é = 1; shown = 1; print(shown)\n",
        32,
        {
            "Point(row=0, column=16)-Point(row=0, column=17)": (16, 17),
            "Point(row=0, column=5)-Point(row=0, column=6)": (5, 6),
        },
        (),
    ),
]

ROW_ZERO_KEY = re.compile(r"^Point\(row=0, column=(\d+)\)-Point\(row=0, column=(\d+)\)$")


def _field(record, name):
    if isinstance(record, dict):
        return record[name]
    return getattr(record, name)


def probe_build_mutation_span_index():
    mismatches = []
    try:
        from honest_test.mutation_spans import build_mutation_span_index
        from honest_test import parse_source
    except ImportError as fault:
        return [f"red: import failed: {fault}"]

    for label, source, expected_length, expected_spans, distinct_keys in ROWS:
        encoded = source.encode("utf-8")
        index = build_mutation_span_index(parse_source(source), source)
        spans = _field(index, "spans")

        actual_length = _field(index, "source_byte_length")
        if actual_length != expected_length:
            mismatches.append(f"{label}: source_byte_length {actual_length!r}, expected {expected_length!r}")

        expected_digest = hashlib.sha256(encoded).hexdigest()
        actual_digest = _field(index, "source_digest")
        if actual_digest != expected_digest:
            mismatches.append(f"{label}: source_digest {actual_digest!r}, expected {expected_digest!r}")

        for key, (start, end) in expected_spans.items():
            if key not in spans:
                mismatches.append(f"{label}: spans lacks key {key!r}")
                continue
            span = spans[key]
            actual = (_field(span, "start_byte"), _field(span, "end_byte"))
            if actual != (start, end):
                mismatches.append(f"{label}: span for {key!r} is {actual!r}, expected {(start, end)!r}")
            if encoded[start:end] != b"1":
                mismatches.append(f"{label}: source bytes {start}:{end} are {encoded[start:end]!r}, expected b'1'")

        if distinct_keys:
            if len(set(distinct_keys)) != len(distinct_keys):
                mismatches.append(f"{label}: the keys for the two '1' nodes are not distinct")
            for key in distinct_keys:
                if key not in spans:
                    mismatches.append(f"{label}: distinct-key check lacks key {key!r}")

        for key, span in spans.items():
            match = ROW_ZERO_KEY.match(key)
            if match is None:
                continue
            columns = (int(match.group(1)), int(match.group(2)))
            actual = (_field(span, "start_byte"), _field(span, "end_byte"))
            if columns != actual:
                mismatches.append(f"{label}: row-0 key {key!r} columns {columns!r} differ from span {actual!r}")

    return mismatches


def run():
    mismatches = probe_build_mutation_span_index()
    for line in mismatches:
        print(line)
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(run())
