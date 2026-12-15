"""Compute predicate test inputs and classifications from supplied syntax and values."""

from honest_parse import walk

from honest_test._util import _choose, _pick, _read_or

_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789"
_CHAR_METHODS = {"isdigit", "isalpha", "isupper", "islower", "isalnum"}
_calls_in = lambda node: list(filter(lambda n: n.type == "call", walk(node)))
_call_functions = lambda node: list(filter(lambda f: f is not None, map(lambda c: c.child_by_field_name("function"), _calls_in(node))))
_simple_call_names = lambda node: set(f.text.decode("utf-8") for f in filter(lambda f: f.type == "identifier", _call_functions(node)))
_method_names = lambda node: set(f.child_by_field_name("attribute").text.decode("utf-8") for f in filter(lambda f: f.type == "attribute", _call_functions(node)))
_comparisons = lambda node: list(filter(lambda n: n.type == "comparison_operator", walk(node)))
_len_comparison = lambda node: next(filter(lambda c: "len" in _simple_call_names(c), _comparisons(node)), None)
_comparison_tokens = lambda comparison: [_choose("len" in _simple_call_names(child), "LEN", child.text.decode("utf-8")) for child in comparison.children]
_integer_literal = lambda token: token.isdecimal() or (token[:1] in ("-", "+") and token[1:].isdecimal())
_string_at = lambda n: _CHARS * (n // len(_CHARS)) + _CHARS[:max(n, 0) % len(_CHARS)]


# inherits: hd=python/honest-test/honest-test-predicates.hd::classify_predicate -> feature=specs/features/honest-test.feature::classify_predicate selects generation classes for declared syntax markers -> test=python/honest-test/conformance/probe_classify_predicate_declared_markers.py::probe_classify_predicate_declared_markers
# inherits: hd=python/honest-test/honest-test-predicates.hd::classify_predicate -> feature=specs/features/honest-test.feature::classify_predicate sorts one predicate into its generation class -> test=python/honest-test/conformance/probe_classify_predicate.py::probe_classify_predicate
# hd: classify_predicate
def classify_predicate(predicate_node):
    """Sort one predicate into its generation class from its AST (section 2): a len(s)
    comparison is length_bounded, an is-method call is character_class, an int()/float()
    call or a numeric comparison is numeric. A call the single node cannot locate in the
    codebase falls to external_lookup, the safe default."""
    call_names = _simple_call_names(predicate_node)
    numeric = bool(call_names & {"int", "float"}) or any(
        any(operand.type in {"integer", "float"} for operand in comparison.named_children)
        for comparison in _comparisons(predicate_node)
    )
    markers = {
        "length_bounded": "len" in call_names,
        "character_class": len(_method_names(predicate_node) & _CHAR_METHODS) > 0,
        "numeric": numeric,
    }
    order = ("length_bounded", "character_class", "numeric")
    hit = next(filter(lambda name: markers[name], order), None)
    return _pick(hit is None, lambda: "external_lookup", lambda: hit)


# inherits: hd=python/honest-test/honest-test-predicates.hd::enumerate_lengths -> feature=specs/features/honest-test.feature::enumerate_lengths generates the strings for a length-bounded predicate -> test=python/honest-test/conformance/probe_enumerate_lengths.py::probe_enumerate_lengths
# hd: enumerate_lengths
def enumerate_lengths(predicate_node):
    """Generate the strings for a length-bounded predicate (section 3.4): one valid string
    at every length in the range, and the invalid boundary lengths just outside — one over
    the maximum always, one under the minimum when the minimum exceeds one. A pure lower
    bound with no maximum generates nothing here."""
    # inherits: hd=python/honest-test/honest-test-predicates.hd::_lower_from -> feature=specs/features/honest-test.feature::_lower_from derives the lower length from operators before the length expression -> test=python/honest-test/conformance/probe_enumerate_lengths.py::probe_enumerate_lengths
    # hd: _lower_from
    def _lower_from(before):
        table = {"<=": lambda value: value, "<": lambda value: value + 1}
        match before:
            case [*_, token, operator]:
                reader = _read_or(table, operator, None)
            case _:
                reader = None
        return _pick(reader is None or not _integer_literal(token), lambda: 1, lambda: reader(int(token)))

    # inherits: hd=python/honest-test/honest-test-predicates.hd::_upper_from -> feature=specs/features/honest-test.feature::_upper_from derives the upper length from operators after the length expression -> test=python/honest-test/conformance/probe_enumerate_lengths.py::probe_enumerate_lengths
    # hd: _upper_from
    def _upper_from(after):
        table = {
            "==": lambda value: [(value, value)],
            "<=": lambda value: [(None, value)],
            "<": lambda value: [(None, value - 1)],
        }
        match after:
            case [operator, token, *_]:
                reader = _read_or(table, operator, None)
            case _:
                reader = None
        return _pick(reader is None or not _integer_literal(token), list, lambda: reader(int(token)))

    # inherits: hd=python/honest-test/honest-test-predicates.hd::_range_cases -> feature=specs/features/honest-test.feature::_range_cases enumerates valid lengths and the adjacent rejection boundaries -> test=python/honest-test/conformance/probe_enumerate_lengths.py::probe_enumerate_lengths
    # hd: _range_cases
    def _range_cases(low, high):
        valid = [_string_at(n) for n in range(low, high + 1)]
        under = _choose(low > 1, [_string_at(low - 1)], [])
        return {"valid": valid, "invalid": [_string_at(high + 1)] + under}

    # inherits: hd=python/honest-test/honest-test-predicates.hd::_from_comparison -> feature=specs/features/honest-test.feature::_from_comparison builds length cases from the parsed comparison -> test=python/honest-test/conformance/probe_enumerate_lengths.py::probe_enumerate_lengths
    # hd: _from_comparison
    def _from_comparison(comparison):
        tokens = _comparison_tokens(comparison)
        position = tokens.index("LEN")
        match _upper_from(tokens[position + 1:]):
            case [(None, high)]:
                return _range_cases(_lower_from(tokens[:position]), high)
            case [(low, high)]:
                return _range_cases(low, high)
            case _:
                return {"valid": [], "invalid": []}

    comparison = _len_comparison(predicate_node)
    return _pick(comparison is None, lambda: {"valid": [], "invalid": []}, lambda: _from_comparison(comparison))


# inherits: hd=python/honest-test/honest-test-predicates.hd::fibonacci_sequence -> feature=specs/features/honest-test.feature::fibonacci_sequence generates the numeric probe values -> test=python/honest-test/conformance/probe_fibonacci_sequence.py::probe_fibonacci_sequence
# hd: fibonacci_sequence
def fibonacci_sequence(limit, negative):
    """The Fibonacci probe values from zero up to limit (section 3.3): the negatives of the
    strictly-positive terms, then the non-negative sequence, when negative is true; the
    non-negative sequence alone otherwise."""
    seq = [0, 1]
    while seq[-1] < limit:
        seq.append(seq[-1] + seq[-2])
    negatives = [-value for value in filter(lambda v: v > 0, seq)]
    return _choose(negative, negatives + seq, list(seq))


# inherits: hd=python/honest-test/honest-test-predicates.hd::supplied_cases -> feature=specs/features/honest-test.feature::supplied_cases resolves one predicate's programmer-supplied values -> test=python/honest-test/conformance/probe_supplied_cases.py::probe_supplied_cases
# hd: supplied_cases
def supplied_cases(predicate_name, supplied_values):
    """Resolve one predicate's programmer-supplied values from the config (section 3.6).
    A present entry yields its valid and invalid lists with missing false; an absent one
    yields empty lists with missing true — the missing_supplied_values warning case."""
    entry = _read_or(supplied_values, predicate_name, None)
    return _pick(
        entry is None,
        lambda: {"valid": [], "invalid": [], "missing": True},
        lambda: {"valid": entry["valid"], "invalid": entry["invalid"], "missing": False},
    )
