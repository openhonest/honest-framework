# scenario: vocabulary preserves the Fault from an unknown recognizer
"""Check the pure vocabulary construction's fault route."""

from honest_type import vocabulary
from honest_type.recognizers import recognize


def probe_vocabulary_unknown_recognizer():
    unknown = {"kind": "future-kind"}
    expected = recognize("sample", unknown)
    built = vocabulary({"unknown": unknown})
    if built != expected:
        return [f"vocabulary changed the original recognition Fault: {built!r}"]
    return []
