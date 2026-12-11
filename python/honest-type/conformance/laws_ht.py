"""honest-type conformance: the HT laws (honest-conformance-suite.md), generated.

This is the behavioural circle for honest-type. Instead of a human enumerating tokens and
expected manifests, honest-test's generators (enumerate_sets, adversarial_neighbors) build
the bounded input space from each subject vocabulary's own declarations, and the HT laws are
asserted across that space. The classification behaviour the JSON suite could not express —
predicates, case-insensitive Sets, composed types, Maybe binding, throwing predicates — is
all reachable here because subjects are real Python vocabularies, not JSON.

Laws covered: HT-1 (membership), HT-2 (exclusivity), HT-4 (reserved rejection), HT-5 (empty
rejection), HT-6 (unrecognized -> rejection), HT-7 (Set totality), HT-8 (predicate purity).
HT-3 (zero-drift) is inspection-only per the conformance appendix. The runner also asserts
the classify engine's rejection/fault contract (the rejection-reason vocabulary) over crafted
subjects — the edge of the bounded space.

This module is data + pure checks driven through honest_test.verify_laws; the conformance
directory is outside the honest-check gate (it builds throwing predicates on purpose), so it
is free to construct adversarial fixtures.
"""

from honest_test import adversarial_neighbors, enumerate_sets
from honest_utilities import law, verify_laws

from honest_type import (
    binding,
    classify,
    composed,
    insensitive,
    is_fault,
    maybe,
    predicate,
    vocabulary,
)
from honest_type.recognizers import recognize
from honest_type.reserved import _LAYER1, _LAYER2, _LAYER3_PYTHON, reservation_layer
from honest_type.state_machine import state_machine, transition
from honest_type.vocabulary import merge
from probe_execute_chain_async_first_fault import probe_execute_chain_async_first_fault


def _raiser(_token):
    raise ValueError("predicate boom")


# --------------------------------------------------------------------------- helpers


def _matches(vocab, token):
    """Every base-type name whose recognizer accepts `token` (a throwing predicate counts as
    no match, for the purpose of measuring overlap). The runtime analog of all_matches."""
    names = []
    for name, rec in vocab["base_types"].items():
        try:
            if recognize(token, rec):
                names.append(name)
        except Exception:
            pass
    return names


def _set_members(vocab):
    """Every Set member token the vocabulary declares, via exhaustive enumeration."""
    tokens = []
    for combo in enumerate_sets(vocab):
        tokens.extend(combo.values())
    return sorted(set(tokens))


def _generated_tokens(subject):
    """The bounded input space for a runtime subject: declared Set members, supplied
    predicate tokens, and the adversarial neighbours of every Set member."""
    members = _set_members(subject["vocab"])
    tokens = list(members) + list(subject.get("valid", []))
    for member in members:
        tokens.extend(adversarial_neighbors(member))
    return tokens


# --------------------------------------------------------------------------- runtime laws


def _ht1_membership(subject):
    vocab = subject["vocab"]
    declared = set(vocab["base_types"]) | {c["name"] for c in vocab["composed_types"]}
    bad = []
    for token in _generated_tokens(subject):
        result = classify([token], vocab)
        if is_fault(result):
            continue
        for key in result:
            if key != "_rejections" and key not in declared:
                bad.append(f"token {token!r} bound undeclared slot {key!r}")
    return bad


def _ht2_exclusivity(subject):
    vocab = subject["vocab"]
    bad = []
    for token in _generated_tokens(subject):
        hits = _matches(vocab, token)
        if len(hits) > 1:
            bad.append(f"token {token!r} matched {hits} (must match <= 1 type)")
    return bad


def _ht6_unrecognized(subject):
    vocab = subject["vocab"]
    bad = []
    for token in _generated_tokens(subject):
        if not isinstance(token, str) or token == "" or _matches(vocab, token):
            continue
        result = classify([token], vocab)
        reasons = [r["reason"] for r in result.get("_rejections", [])]
        if "unrecognized" not in reasons:
            bad.append(f"unmatched token {token!r} produced no unrecognized rejection: {result}")
    return bad


def _ht7_totality(subject):
    # Totality is checked against the subject's hand-written `declared` members (an independent oracle),
    # NOT against _set_members(vocab) — the latter reads the constructed vocabulary's own frozenset back,
    # so a member the constructor dropped would vanish from both the input and the matcher and the law
    # could never fail. Sourcing the members independently makes a construction-time drop a real failure.
    vocab = subject["vocab"]
    bad = []
    for member in subject.get("declared", []):
        result = classify([member], vocab)
        hits = _matches(vocab, member)
        if not hits:
            bad.append(f"declared Set member {member!r} is unrecognizable (dead type)")
        # Totality is about the member itself; a missing_required rejection for *other*
        # required types (token None) is correct engine behaviour, not a dead type.
        own = [r for r in result.get("_rejections", []) if r.get("token") == member]
        if own:
            bad.append(f"declared Set member {member!r} was rejected: {own}")
    return bad


def _ht8_purity(subject):
    vocab = subject["vocab"]
    bad = []
    for token in _generated_tokens(subject):
        if classify([token], vocab) != classify([token], vocab):
            bad.append(f"classify is not pure for token {token!r}")
    return bad


# --------------------------------------------------------------------------- construction laws


def _construction_rejected(subject):
    """The subject is a (build thunk, expected-substring(s)) pair; building it must return a fault
    value (section 11.2: a construction error is data, not a raise) whose message carries every
    expected substring."""
    build, expect = subject["build"], subject["expect"]
    expects = [expect] if isinstance(expect, str) else expect
    result = build()
    if not (isinstance(result, dict) and "code" in result):
        return ["construction succeeded; expected a fault value"]
    message = result.get("message", "")
    missing = [needle for needle in expects if needle not in message]
    return [f"returned a fault but message missing {missing}: {message!r}"] if missing else []


def _catch_all_admits_discriminating():
    """A predicate accepting a middling fraction of the corpus (~63%) is a discriminating type, not a
    catch-all, and must construct (section 13.3). Pins the 95% threshold's acceptance count — a doubled
    or off-by-one count would wrongly reject it. A live predicate, so it lives here, not in suite.json."""
    bad = []
    result = vocabulary({"midfreq": predicate(lambda token: len(token) <= 10)})
    if isinstance(result, dict) and "code" in result:
        bad.append(f"a ~63%-accepting predicate must construct, not come back as a catch-all fault: {result.get('message')!r}")
    return bad


# --------------------------------------------------------------------------- engine contract law


def _classify_contract(subject):
    """Assert classify's rejection/fault contract on a crafted (vocab, bind, tokens) subject:
    the expected fault code, rejection reasons, and manifest slots."""
    vocab = subject["vocab"]
    bind = binding(subject["bind"]) if "bind" in subject else None
    result = classify(subject["tokens"], vocab, bind)
    bad = []
    if "fault" in subject:
        failure = result if is_fault(result) else {}
        if not is_fault(result) or failure.get("code") != subject["fault"]:
            bad.append(f"expected fault {subject['fault']!r}, got {result}")
        for field in ("message", "category", "detail"):
            key = f"expect_{field}"
            if key in subject and failure.get(field) != subject[key]:
                bad.append(f"fault {field} {failure.get(field)!r} != {subject[key]!r}")
        return bad
    reasons = [r["reason"] for r in result.get("_rejections", [])]
    for reason in subject.get("reasons", []):
        if reason not in reasons:
            bad.append(f"expected rejection reason {reason!r}, got reasons {reasons}")
    for slot, value in subject.get("manifest", {}).items():
        if slot not in result or result.get(slot) != value:
            bad.append(f"expected manifest[{slot!r}]={value!r}, got {result}")
    return bad


# --------------------------------------------------------------------------- subjects

_PROTOCOL_HOST = {"protocol": {"http", "https"}, "host": {"example.com"}}

RUNTIME_SUBJECTS = [
    # `declared` is the hand-written list of every Set member each subject declares — an independent
    # oracle for totality (_ht7): it is NOT read back from the constructed vocabulary, so a member
    # dropped or mangled during construction is caught rather than silently dropped from both sides.
    ("two_sets", {"vocab": vocabulary({"color": {"red", "green"}, "size": {"small", "large"}}), "declared": ["red", "green", "small", "large"]}),
    ("insensitive", {"vocab": vocabulary({"lang": insensitive({"EN", "FR"})}), "valid": ["en", "Fr"], "declared": ["EN", "FR"]}),
    ("predicate", {"vocab": vocabulary({"digits": predicate(str.isdigit)}), "valid": ["1", "42", "007"]}),
    (
        "mixed",
        {
            "vocab": vocabulary({"color": {"red"}, "digits": predicate(str.isdigit)}),
            "valid": ["7"],
            "declared": ["red"],
        },
    ),
]

CONSTRUCTION_SUBJECTS = [
    ("empty_vocab", {"build": lambda: vocabulary({}), "expect": "HT-5"}),
    ("reserved_framework", {"build": lambda: vocabulary({"t": {"manifest"}}), "expect": "reserved"}),
    ("reserved_crosslang", {"build": lambda: vocabulary({"t": {"class"}}), "expect": "reserved"}),
    ("reserved_python", {"build": lambda: vocabulary({"t": {"lambda"}}), "expect": "reserved"}),
    ("set_overlap", {"build": lambda: vocabulary({"a": {"x"}, "b": {"x"}}), "expect": "share"}),
    ("catch_all_predicate", {"build": lambda: vocabulary({"anything": predicate(lambda token: True)}), "expect": ["nearly all", "discriminating type (HC011)"]}),
    (
        "ambiguous_capture",
        {
            "build": lambda: vocabulary(
                {"a": {"x"}, "b": {"y"}, "n": {"1"}},
                composed_types=[composed("c1", {"a": "x"}, "n"), composed("c2", {"a": "x", "b": "y"}, "n")],
            ),
            "expect": "ambiguously captured",
        },
    ),
    (
        "merge_name_collision",
        {"build": lambda: merge(vocabulary({"a": {"x"}}), vocabulary({"a": {"y"}})), "expect": "type name"},
    ),
    (
        "merge_value_collision",
        {"build": lambda: merge(vocabulary({"a": {"x"}}), vocabulary({"b": {"x"}})), "expect": "share"},
    ),
    (
        "composed_unknown_require",
        {
            "build": lambda: vocabulary({"a": {"x"}}, composed_types=[composed("c", {"missing": "v"}, "a")]),
            "expect": "unknown base",
        },
    ),
    (
        "composed_unknown_capture",
        {
            "build": lambda: vocabulary({"a": {"x"}}, composed_types=[composed("c", {"a": "x"}, "missing")]),
            "expect": "captures unknown",
        },
    ),
]

EDGE_SUBJECTS = [
    ("reserved_word", {"vocab": vocabulary({"word": predicate(str.isalpha)}), "tokens": ["class"], "reasons": ["reserved_word"]}),
    ("predicate_error", {"vocab": vocabulary({"boom": predicate(_raiser)}), "tokens": ["x"], "fault": "predicate_error",
                         "expect_message": "Predicate for type 'boom' threw on token 'x'", "expect_category": "server",
                         "expect_detail": {"type_name": "boom", "token": "x", "exception": "predicate boom"}}),
    (
        "vocabulary_overlap",
        {
            "vocab": vocabulary({"starts_a": predicate(lambda t: t.startswith("a")), "ends_z": predicate(lambda t: t.endswith("z"))}),
            "tokens": ["az"],
            "fault": "vocabulary_overlap",
            "expect_message": "Token 'az' matches both 'starts_a' and 'ends_z'",
            "expect_category": "server",
            "expect_detail": {"token": "az", "types": ["starts_a", "ends_z"]},
        },
    ),
    (
        "unbound_type",
        {"vocab": vocabulary({"a": {"x"}, "b": {"y"}}), "bind": {"a": "a"}, "tokens": ["y"], "reasons": ["unbound_type"]},
    ),
    (
        "duplicate_slot",
        {"vocab": vocabulary({"a": {"x"}, "b": {"y"}}), "bind": {"a": "s", "b": "s"}, "tokens": ["x", "y"], "reasons": ["duplicate_slot"]},
    ),
    ("missing_required", {"vocab": vocabulary({"a": {"x"}, "b": {"y"}}), "tokens": ["x"], "reasons": ["missing_required"]}),
    ("empty_token", {"vocab": vocabulary({"a": {"x"}}), "tokens": [""], "reasons": ["empty_token"]}),
    ("null_token", {"vocab": vocabulary({"a": {"x"}}), "tokens": [None], "reasons": ["null_token"]}),
    ("non_string_token", {"vocab": vocabulary({"a": {"x"}}), "tokens": [42], "fault": "non_string_token"}),
    (
        "composed_bind",
        {
            "vocab": vocabulary({"protocol": {"https"}, "host": {"example.com"}}, composed_types=[composed("url", {"protocol": "https"}, "host")]),
            "tokens": ["https", "example.com"],
            "manifest": {"url": "example.com"},
        },
    ),
    (
        "composed_capture_absent",
        {
            "vocab": vocabulary({"protocol": {"https"}, "host": {"example.com"}}, composed_types=[composed("url", {"protocol": "https"}, "host")]),
            "tokens": ["https"],
            "manifest": {"protocol": "https"},
        },
    ),
    (
        "composed_maybe_nothing",
        {
            "vocab": vocabulary({"protocol": {"https"}, "host": {"example.com"}}, composed_types=[composed("url", {"protocol": "https"}, maybe("host"))]),
            "tokens": ["https"],
            "manifest": {"url": None},
        },
    ),
    (
        "composed_requirement_unmet",
        {
            "vocab": vocabulary(_PROTOCOL_HOST, composed_types=[composed("url", {"protocol": "https"}, "host")]),
            "tokens": ["http", "example.com"],
            "manifest": {"protocol": "http", "host": "example.com"},
        },
    ),
    (
        "maybe_binding_nothing",
        {
            "vocab": vocabulary({"a": {"x"}, "opt": {"y"}}),
            "bind": {"a": "a", "opt": maybe("opt")},
            "tokens": ["x"],
            "manifest": {"opt": None},
        },
    ),
]

RUNTIME_LAWS = [
    law("HT-1", "classify only ever binds declared type names", _ht1_membership),
    law("HT-2", "no token is classified as two types", _ht2_exclusivity),
    law("HT-6", "an unrecognized token produces a rejection, never a silent default", _ht6_unrecognized),
    law("HT-7", "every declared Set member is recognizable (no dead types)", _ht7_totality),
    law("HT-8", "classify is a pure function of its inputs", _ht8_purity),
]
CONSTRUCTION_LAWS = [law("HT-4/HT-5", "invalid vocabularies are rejected at construction", _construction_rejected)]
ENGINE_LAWS = [law("HT-engine", "classify honours its rejection/fault contract", _classify_contract)]


def _sm_construction_rejected(subject):
    """An invalid state machine must come back as a fault value (section 11.2) whose message
    carries the expected substring."""
    build, expect = subject["build"], subject["expect"]
    result = build()
    if not (isinstance(result, dict) and "code" in result):
        return ["construction succeeded; expected a fault value"]
    message = result.get("message", "")
    return [] if expect in message else [f"returned a fault but message missing {expect!r}: {message!r}"]


def _sm_from_vocabulary(subject):
    """A state machine whose states/events are honest-type vocabularies must build and
    transition over its declared names (the vocabulary path of _names)."""
    machine = state_machine(
        vocabulary({"state": {"idle", "running"}}),
        vocabulary({"event": {"start"}}),
        {("idle", "start"): "running"},
        "idle",
    )
    result = transition(machine, "idle", "start")
    if is_fault(result) or result.get("state") != "running":
        return [f"vocabulary-built machine did not transition idle->running: {result}"]
    return []


SM_CONSTRUCTION_SUBJECTS = [
    ("unknown_from_state", {"build": lambda: state_machine({"a"}, {"e"}, {("b", "e"): "a"}, "a"), "expect": "unknown state"}),
    ("unknown_event", {"build": lambda: state_machine({"a"}, {"e"}, {("a", "x"): "a"}, "a"), "expect": "unknown event"}),
]
def _sm_immutable(subject):
    """A constructed machine is immutable (section 7c 'no mutation'): the envelope and its transition
    table are read-only mappings and terminal is a tuple, so a shared machine constant cannot be
    corrupted at runtime. Each mutation attempt must raise."""
    machine = state_machine({"a", "b"}, {"e"}, {("a", "e"): "b"}, "a", terminal=["b"])
    bad = []
    try:
        machine["initial"] = "b"
        bad.append("the machine envelope must be read-only (assigning a key should raise)")
    except TypeError:
        pass
    try:
        machine["transitions"][("b", "e")] = "a"
        bad.append("the transition table must be read-only (assigning a key should raise)")
    except TypeError:
        pass
    try:
        machine["terminal"].append("c")
        bad.append("terminal must be an immutable tuple (append should raise)")
    except AttributeError:
        pass
    return bad


SM_LAWS = [
    law("SM-construct", "an invalid state machine is rejected at construction", _sm_construction_rejected),
]
SM_VOCAB_LAWS = [
    law("SM-vocab", "states/events may be declared as vocabularies", _sm_from_vocabulary),
]
SM_IMMUTABLE_LAWS = [
    law("SM-immutable", "a constructed machine cannot be mutated", _sm_immutable),
]


def _reservation_layer_law():
    """reservation_layer's full domain pinned to a hand-written oracle (§2): the three reserved-word
    layers stated independently of the module, the layer name each word maps to, and the not-reserved
    case its only production caller (vocabulary construction) can never reach. HT-4 rejects vocabulary
    members that collide with these words; this law fixes the collision set itself, so dropping,
    emptying, or moving any reserved word fails here rather than silently widening what a vocabulary
    may contain. The expected words are literals, not the module's own frozensets, so the check is an
    independent oracle rather than a restatement of the code."""
    bad = []
    layer1 = frozenset({
        "manifest", "ticket", "rejection", "fault", "vocabulary", "binding",
        "link", "chain", "recognizer", "slot", "token", "widget", "grid", "cell",
    })
    layer2 = frozenset({
        "if", "else", "elif", "for", "while", "do", "switch", "case", "break",
        "continue", "return", "class", "import", "export", "from", "as", "with",
        "yield", "async", "await", "function", "def", "var", "let", "const",
        "static", "new", "delete", "try", "catch", "finally", "throw", "raise",
        "except", "true", "false", "null", "nil", "None", "undefined", "NaN",
        "self", "this", "super", "and", "or", "not", "in", "is", "typeof",
        "instanceof", "int", "float", "str", "string", "bool", "boolean", "void",
        "public", "private", "protected", "abstract", "interface", "extends",
        "implements", "print", "puts", "echo", "console", "require", "include",
        "module", "package",
    })
    layer3 = frozenset({"nonlocal", "global", "lambda", "pass", "assert", "del", "exec", "eval"})
    if _LAYER1 != layer1 or _LAYER2 != layer2 or _LAYER3_PYTHON != layer3:
        bad.append("a reserved-word layer drifted from its hand-written contract")
    if reservation_layer("definitely-not-reserved") is not None:
        bad.append("reservation_layer should return None for a non-reserved word")
    by_layer = [(word, "framework") for word in layer1] + [(word, "cross-language") for word in layer2] + [(word, "python") for word in layer3]
    for word, expected in by_layer:
        if reservation_layer(word) != expected:
            bad.append(f"reservation_layer({word!r}) != {expected!r}")
    return bad


def _non_string_token_names_the_type():
    """Section 9.5: the non_string_token fault carries the type it received, in the detail and in the
    message.

    A recognizer's contract is String to Boolean, so a non-string token is a server bug: the boundary
    failed to extract tokens as strings. What the reader needs is which boundary and what it sent, and
    the value alone does not say — 42 and "42" print the same in a log once repr is gone, and 42 versus
    42.0 versus True are three different extraction faults with the same printed value. The type is the
    part that names the bug."""
    from honest_type import classify, vocabulary

    messages = []
    for token, expected in ((42, "int"), (4.5, "float"), (True, "bool"), ({"a": 1}, "dict")):
        result = classify([token], vocabulary({"a": {"x"}}))
        fault = result if is_fault(result) else {}
        detail = fault.get("detail", {})
        if detail.get("received_type") != expected:
            messages.append(f"detail.received_type for {token!r} must be {expected!r}: {detail}")
        if expected not in fault.get("message", ""):
            messages.append(f"the message for {token!r} must name the type {expected!r}: {fault.get('message')!r}")
        if "token" not in detail:
            messages.append(f"detail must keep the token beside its type: {detail}")
    return messages


def _binding_collision_contract():
    from itertools import permutations
    from honest_type import auto_binding

    plain = vocabulary({"currency_code": {"USD", "EUR"}, "format_name": {"money"}})
    composed_vocab = vocabulary(
        {"protocol": {"https"}, "host": {"example.org"}, "service": {"dashboard"}},
        composed_types=[
            composed("url", {"protocol": "https"}, "host"),
            composed("app", {"protocol": "https"}, "service"),
        ],
    )
    repeated_vocab = vocabulary(
        {"protocol": {"https", "http"}, "host": {"example.org", "example.net"}, "service": {"dashboard"}},
        composed_types=[composed("url", {"protocol": "https"}, maybe("host"))],
    )
    cases = (
        (plain, None, ["USD", "EUR", "USD"], {}, "currency_code", ["EUR", "USD", "USD"], ["format_name"]),
        (plain, {"currency_code": maybe("choice"), "format_name": "choice"}, ["USD", "money"], {}, "choice", ["USD", "money"], []),
        (composed_vocab, {"url": "target", "app": "target", "protocol": "protocol", "host": "host", "service": "service"},
         ["https", "example.org", "dashboard"], {"protocol": "https"}, "target", ["dashboard", "example.org"], []),
        (composed_vocab, {"url": "target", "service": "target", "protocol": "protocol", "host": "host"},
         ["https", "example.org", "dashboard"], {"protocol": "https"}, "target", ["dashboard", "example.org"], []),
    )
    failures = []
    if auto_binding(plain) != {"currency_code": "currency_code", "format_name": "format_name"}:
        failures.append("auto_binding must leave every base type required")
    for vocab, bind, tokens, slots, collision_slot, rejected, missing_types in cases:
        expected_duplicates = [
            {"token": token, "reason": "duplicate_slot", "detail": collision_slot}
            for token in rejected
        ]
        expected_missing = [
            {"token": None, "reason": "missing_required", "detail": name}
            for name in missing_types
        ]
        expected = {**slots, "_rejections": expected_duplicates + expected_missing}
        for ordering in sorted(set(permutations(tokens))):
            result = classify(list(ordering), vocab, bind)
            if result != expected:
                failures.append(f"{ordering!r} classified as {result!r}, expected {expected!r}")
    missing_captures = {
        "protocol": "https",
        "_rejections": [
            {"token": None, "reason": "missing_required", "detail": "host"},
            {"token": None, "reason": "missing_required", "detail": "service"},
        ],
    }
    if classify(["https"], composed_vocab) != missing_captures:
        failures.append("a missing required capture must leave its composed slot absent")

    bind = {"protocol": "scheme", "host": "host", "service": "target", "url": "target"}
    optional_absence = {"scheme": "https", "target": "dashboard"}
    for ordering in permutations(["https", "dashboard"]):
        if classify(list(ordering), repeated_vocab, bind) != optional_absence:
            failures.append(f"an empty optional capture displaced a concrete writer for {ordering!r}")

    bind = {"protocol": "scheme", "host": "host", "url": "target"}
    expected = {"_rejections": [
        {"token": "http", "reason": "duplicate_slot", "detail": "scheme"},
        {"token": "https", "reason": "duplicate_slot", "detail": "scheme"},
        {"token": "example.net", "reason": "duplicate_slot", "detail": "target"},
        {"token": "example.org", "reason": "duplicate_slot", "detail": "target"},
    ]}
    for ordering in permutations(["https", "http", "example.net", "example.org"]):
        result = classify(list(ordering), repeated_vocab, bind)
        if result != expected:
            failures.append(f"all matching captures and requirements must be considered for {ordering!r}: {result!r}")
    return failures


def _subjects(pairs):
    """Wrap (name, params) pairs as honest-test Subject records {name, params}, the shape
    verify_laws reads its cases as."""
    return [{"name": name, "params": params} for name, params in pairs]


def run():
    groups = [
        verify_laws(RUNTIME_LAWS, _subjects(RUNTIME_SUBJECTS)),
        verify_laws(CONSTRUCTION_LAWS, _subjects(CONSTRUCTION_SUBJECTS)),
        verify_laws(ENGINE_LAWS, _subjects(EDGE_SUBJECTS)),
        verify_laws(SM_LAWS, _subjects(SM_CONSTRUCTION_SUBJECTS)),
        verify_laws(SM_VOCAB_LAWS, _subjects([("vocabulary_states", {})])),
        verify_laws(SM_IMMUTABLE_LAWS, _subjects([("machine", {})])),
    ]
    directs = [("HT-4", "reservation_layer total", _reservation_layer_law()),
               ("HT-engine", "catch-all admits a discriminating predicate", _catch_all_admits_discriminating()),
               ("HT-6/11.7", "all colliding tokens are refused", _binding_collision_contract()),
               ("HT-9.5", "non_string_token names the received type", _non_string_token_names_the_type()),
               ("HT-12.3/12.6", "execute_chain_async returns the first fault", probe_execute_chain_async_first_fault())]

    passed = sum(g["passed"] for g in groups) + sum(1 for _, _, messages in directs if not messages)
    violations = [v for g in groups for v in g["violations"]]
    for law_id, statement, messages in directs:
        if messages:
            violations.append({"law": law_id, "statement": statement, "subject": "direct", "messages": messages})
    total = sum(g["total"] for g in groups) + len(directs)

    for v in violations:
        print(f"FAIL {v['law']} [{v['subject']}]: {v['messages']}")
    print(f"HT laws: {passed} passed, {len(violations)} failed, {total} total")
    return 0 if not violations else 1


if __name__ == "__main__":
    raise SystemExit(run())
