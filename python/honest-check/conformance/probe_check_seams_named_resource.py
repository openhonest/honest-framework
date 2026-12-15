# scenario: check_seams reports named world-resource coupling at the writer
# inherits: hd=python/honest-check/honest-check.hd::check_seams -> feature=specs/features/honest-check.feature::check_seams reports named world-resource coupling at the writer
"""Controls for HC-REF009 using parsed module declarations."""

from honest_check import check_seams
from honest_design import read_hd


def probe_check_seams_named_resource():
    paths = {"writer": "writer/writer.hd", "reader": "reader/reader.hd", "target": "target/target.hd"}
    cases = (
        ("named", "writes", "file:design/data", "file:design/data", ["writer"], 1),
        ("read-write writer", "reads_writes", "messages:inbox", "messages:inbox", ["writer"], 1),
        ("read-write reader", "writes", "file:design/data", "file:design/data", ["writer"], 1),
        ("all writers in scope", "writes", "database:mockument", "database:mockument", [], 1),
        ("writer outside scope", "writes", "file:design/data", "file:design/data", ["reader"], 0),
        ("different resources", "writes", "file:design/data", "file:design/other", [], 0),
        ("ambient", "writes", "file", "file", [], 0),
        ("runtime provided", "writes", "database:given", "database:given", [], 0),
        ("internal state", "writes", "store:cache", "store:cache", [], 0),
        ("qualified seam", "writes", "target.open", "target.open", [], 0),
        ("self-pair only", "reads_writes", "file:design/data", "file:design/else", [], 0),
    )
    failures = []
    for label, direction, written, read, scope, count in cases:
        reader_direction = "reads_writes" if label == "read-write reader" else "reads"
        sources = (
            f'module writer\n  boundary_out fn put : () -> str side_effect {direction} "{written}"\n',
            f'module reader\n  reader fn get : () -> str side_effect {reader_direction} "{read}"\n',
            'module target\n  boundary_in fn open : () -> str\n',
        )
        modules = [read_hd(source)["ok"]["modules"][0] for source in sources]
        findings = check_seams({m["name"]: m for m in modules}, paths, {}, set(), scope)
        questions = [finding for finding in findings if finding["rule_id"] == "HC-REF009"]
        if len(questions) != count:
            failures.append(f"{label}: expected {count} question(s), got {questions!r}")
        for question in questions:
            if question.get("context") != "" or question.get("fixable") is not False:
                failures.append(f"{label}: expected a non-fixable question without source context: {question!r}")
            if question["severity"] != "info" or question["source_location"] != paths["writer"]:
                failures.append(f"{label}: wrong severity or location: {question!r}")
            if not all(word in question["message"] for word in ("writer", "reader", written)):
                failures.append(f"{label}: missing pair or resource: {question!r}")
    return failures + probe_named_resource_questions_exclude_seams()


# scenario: named_resource_questions excludes explicitly connected modules
# inherits: hd=python/honest-check/honest-check.hd::named_resource_questions -> feature=specs/features/honest-check.feature::named_resource_questions excludes explicitly connected modules
def probe_named_resource_questions_exclude_seams():
    failures = []
    for caller in ("writer", "reader"):
        writer = (
            'module writer\n  boundary_in fn open : () -> str\n'
            '  boundary_out fn put : () -> str side_effect writes "file:design/data"\n'
        )
        reader = (
            'module reader\n  boundary_in fn open : () -> str\n'
            '  reader fn get : () -> str side_effect reads "file:design/data"\n'
        )
        if caller == "writer":
            writer += '  boundary_out fn visit : () -> str side_effect writes "reader.open"\n'
        else:
            reader += '  reader fn visit : () -> str side_effect reads "writer.open"\n'
        modules = [read_hd(source)["ok"]["modules"][0] for source in (writer, reader)]
        findings = check_seams({m["name"]: m for m in modules}, {}, {}, set(), [])
        if any(finding["rule_id"] == "HC-REF009" for finding in findings):
            failures.append(f"{caller}: explicit seam should suppress the resource question")
    return failures
