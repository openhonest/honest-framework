"""The construction-time rule sub-core (section 4.1): HC007, HC003, HC006, HC011, the
state-machine rules, the vocabulary/binding pairing rules, and the link rules."""

import itertools

from ._util import choose, pick, read_or
from .analysis import link_is_impure, module_mutable_globals
from .bindings import (
    _module_assignments,
    binding_keys,
    binding_slots,
    construction_maps,
    vocabulary_binding_pairs,
    vocabulary_types,
)
from .decorators import (
    _keyword_value,
    decorator_expression,
    decorator_target,
    decorators_of,
    has_decorator,
    is_boundary_decorator,
)
from .diagnostics import diagnostic
from .nodes import _field, _text, call_arguments, canonical_name, literal_string, own_body, string_members
from .rules_ast import _calls_named, _language, _top_level_functions


def _hc007(ctx):
    chains = _calls_named(ctx, "chain")
    empty = filter(lambda c: len(call_arguments(ctx, c)["positionals"]) == 0, chains)
    return [
        diagnostic(ctx, "HC007", "error", "empty chain: chain() constructed with no links", c)
        for c in empty
    ]


def _set_members(base):
    sets = filter(lambda bt: bt["kind"] == "set", base.values())
    return [bt["members"] for bt in sets]


def _hc003(ctx):
    out = []
    for vocab in _calls_named(ctx, "vocabulary"):
        sets = _set_members(vocabulary_types(ctx, vocab)["base_types"])
        overlap = any(len(a & b) > 0 for a, b in itertools.combinations(sets, 2))
        out.extend(
            pick(
                overlap,
                lambda: [
                    diagnostic(ctx, "HC003", "error", "recognizer overlap: two Set recognizers share a value", vocab)
                ],
                lambda: [],
            )
        )
    return out


def _hc011(ctx):
    out = []
    for vocab in _calls_named(ctx, "vocabulary"):
        base = vocabulary_types(ctx, vocab)["base_types"]
        predicates = filter(lambda bt: bt["kind"] == "predicate", base.values())
        out.extend(
            [
                diagnostic(ctx, "HC011", "info", "predicate recognizer cannot be sampled statically; see the runtime check", vocab)
                for _ in predicates
            ]
        )
    return out


def _dict_pairs(node):
    return pick(
        node is None or node.type != "dictionary",
        lambda: [],
        lambda: list(filter(lambda c: c.type == "pair", node.named_children)),
    )


def _string_value(node):
    return pick(
        node is not None and node.type == "string",
        lambda: literal_string(node),
        lambda: None,
    )


def _vocab_members(ctx, vocab_node):
    base = pick(vocab_node is None, lambda: {}, lambda: vocabulary_types(ctx, vocab_node)["base_types"])
    members = set()
    for bt in filter(lambda bt: bt["kind"] == "set", base.values()):
        members.update(bt["members"])
    return members


def _tuple_strings(node):
    return pick(
        node is None or node.type != "tuple",
        lambda: [],
        lambda: [literal_string(c) for c in filter(lambda c: c.type == "string", node.named_children)],
    )


def _at(items, index):
    return pick(len(items) > index, lambda: items[index], lambda: None)


def _transitions(ctx, dict_node):
    out = []
    for pair in _dict_pairs(dict_node):
        parts = _tuple_strings(_field(pair, "key"))
        out.append(
            {"from": _at(parts, 0), "event": _at(parts, 1), "to": _string_value(_field(pair, "value"))}
        )
    return out


def _sm_reachable(initial, transitions):
    graph = {}
    for transition in transitions:
        graph.setdefault(transition["from"], set()).add(transition["to"])
    seen = {initial}
    frontier = [initial]
    while frontier:
        node = frontier.pop()
        fresh = read_or(graph, node, set()) - seen
        seen |= fresh
        frontier.extend(fresh)
    return seen


def _terminal_states(ctx, node):
    return pick(node is None, lambda: set(), lambda: set(string_members(ctx, node)))


def _sm03(ctx, machine, states, initial, reachable):
    unreachable = list(filter(lambda s: s not in reachable and s != initial, states))
    return [
        diagnostic(ctx, "HC-SM03", "warning", "state unreachable from the initial state", machine)
        for _ in unreachable
    ]


def _sm04(ctx, machine, states, transitions, terminal, reachable):
    # A reachable state with no outgoing transition that is not declared terminal is a
    # dead state (§HC-SM04). It is gated on reachability so an unreachable state is
    # HC-SM03's one finding, not two; terminal states are sinks by declaration, so they
    # are exempt. HC-SM04's `terminal` is read off the state_machine(...) call.
    dead = list(filter(
        lambda s: s in reachable and not any(t["from"] == s for t in transitions) and s not in terminal,
        states,
    ))
    return [
        diagnostic(ctx, "HC-SM04", "warning", "state has no outgoing transition and is not declared terminal", machine)
        for _ in dead
    ]


def _state_machine_rules(ctx, machine, startup):
    keywords = call_arguments(ctx, machine)["keywords"]
    states = _vocab_members(ctx, read_or(keywords, "states", None))
    events = _vocab_members(ctx, read_or(keywords, "events", None))
    initial = _string_value(read_or(keywords, "initial", None))
    transitions = _transitions(ctx, read_or(keywords, "transitions", None))
    bad_state = any(t["from"] not in states or t["to"] not in states for t in transitions)
    bad_event = any(t["event"] not in events for t in transitions)
    bad_initial = bool(initial is not None and initial not in states)
    # HC-SM03 and HC-SM04 are reachability-and-shape findings that only read a sound
    # machine: a bad transition (HC-SM01), a bad event (HC-SM02) or a bad initial state
    # (HC-SM05) is the structural fault, and echoing it as a storm of unreachable or
    # dead states would bury the one finding that names the cause.
    sound = not startup and not bad_state and not bad_event and not bad_initial
    reachable = pick(sound, lambda: _sm_reachable(initial, transitions), set)
    return (
        pick(bad_state, lambda: [diagnostic(ctx, "HC-SM01", "error", "transition-table state not in the states vocabulary", machine)], lambda: [])
        + pick(bad_event, lambda: [diagnostic(ctx, "HC-SM02", "error", "transition-table event not in the events vocabulary", machine)], lambda: [])
        + pick(bad_initial, lambda: [diagnostic(ctx, "HC-SM05", "error", "initial state not in the states vocabulary", machine)], lambda: [])
        + pick(sound, lambda: _sm03(ctx, machine, states, initial, reachable), lambda: [])
        + pick(sound, lambda: _sm04(ctx, machine, states, transitions, _terminal_states(ctx, read_or(keywords, "terminal", None)), reachable), lambda: [])
    )


def _hc_state_machines(ctx, startup):
    out = []
    for machine in _calls_named(ctx, "state_machine"):
        out.extend(_state_machine_rules(ctx, machine, startup))
    return out


# ---- vocabulary/binding pairing rules (§HC004, §HC005, §HC-P013) -------------

_ROUTING_KEYS = {"db_id", "tenant_id", "credential"}


def _composed_bases(surface):
    bases = set()
    for composed in surface["composed"]:
        bases |= composed["requires_bases"] | composed["captures_bases"]
    return bases


def _hc004(ctx):
    out = []
    for vocabs, binding in vocabulary_binding_pairs(ctx):
        bound = binding_keys(ctx, binding)
        for vocab in vocabs:
            surface = vocabulary_types(ctx, vocab)
            composed = _composed_bases(surface)
            dead = filter(lambda n: n not in bound and n not in composed, surface["base_names"])
            out.extend(
                diagnostic(ctx, "HC004", "warning", "vocabulary type defined but never bound or composed", vocab)
                for _ in dead
            )
    return out


def _hc_p013(ctx):
    out = []
    for vocabs, binding in vocabulary_binding_pairs(ctx):
        base = {}
        defining = {}
        for vocab in vocabs:
            types = vocabulary_types(ctx, vocab)["base_types"]
            base.update(types)
            for name in types:
                defining.setdefault(name, vocab)
        for type_name, slot in binding_slots(ctx, binding).items():
            info = read_or(base, type_name, {"kind": None})
            fire = slot in _ROUTING_KEYS and info["kind"] == "predicate" and type_name in defining
            out.extend(
                pick(
                    fire,
                    lambda: [diagnostic(ctx, "HC-P013", "error", "routing key bound to a predicate recognizer instead of a bounded Set", defining[type_name])],
                    lambda: [],
                )
            )
    return out


# ---- link rules (§HC008, §HC010) --------------------------------------------

_HC008_WATCH = {
    "python": {
        # Filesystem
        "open", "pathlib.Path.open", "pathlib.Path.read_text", "pathlib.Path.write_text",
        "pathlib.Path.read_bytes", "pathlib.Path.write_bytes", "os.open", "os.read",
        "os.write", "os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.listdir",
        "os.walk", "shutil.copy", "shutil.move", "shutil.rmtree", "tempfile.*",
        "mmap.mmap",
        # Process / shell
        "subprocess.run", "subprocess.Popen", "subprocess.call", "subprocess.check_output",
        "os.system", "os.popen", "os.execvp", "os.spawn*", "os.fork",
        # Network
        "socket.*", "http.client.*", "urllib.request.*", "urllib.urlopen",
        "requests.*", "httpx.*", "aiohttp.*", "urllib3.*", "smtplib.*",
        "ftplib.*", "poplib.*", "imaplib.*", "telnetlib.*", "ssl.*",
        # Process state / stdio
        "print", "input", "sys.stdout.write", "sys.stderr.write",
        "sys.stdin.read", "logging.*",
        # Database drivers
        "psycopg2.connect", "psycopg.connect", "asyncpg.connect", "sqlite3.connect",
        "aiosqlite.connect", "pymongo.MongoClient", "redis.Redis",
        # Randomness
        "random.*", "secrets.*", "uuid.uuid1", "uuid.uuid3", "uuid.uuid4", "uuid.uuid5",
        "os.urandom",
        # Time
        "time.time", "time.time_ns", "time.monotonic", "time.perf_counter",
        "time.process_time", "time.sleep",
        "datetime.datetime.now", "datetime.datetime.utcnow", "datetime.datetime.today",
        "datetime.date.today",
        # Environment / process
        "os.environ", "os.getenv", "os.getlogin", "os.getpid", "os.getppid",
        "os.getcwd", "os.uname", "os.environ.get", "getpass.getpass", "getpass.getuser",
        "platform.*", "sys.argv", "sys.version", "sys.path", "__file__", "__name__",
        # Thread / process state
        "threading.current_thread", "threading.get_ident", "threading.active_count",
        "multiprocessing.current_process", "multiprocessing.cpu_count",
        "asyncio.get_event_loop", "asyncio.current_task",
        # Object identity
        "id",
    },
    "javascript": {
        # Filesystem / Node
        "fs.*", "fsp.*",
        # Network
        "fetch", "XMLHttpRequest", "http.request", "https.request",
        "WebSocket", "EventSource", "navigator.sendBeacon",
        # Storage (browser)
        "localStorage.*", "sessionStorage.*", "indexedDB.*", "caches.*",
        # Process / stdio
        "process.stdout.write", "process.stderr.write", "process.stdin.*",
        "console.log", "console.error", "console.warn", "console.info", "console.debug",
        # Database drivers
        "pg.*", "mongodb.*", "redis.*", "mysql.*", "sqlite3.*",
        # Randomness
        "Math.random", "crypto.getRandomValues", "crypto.randomUUID",
        # Time
        "Date.now", "performance.now",
        # Environment / process
        "process.env", "process.pid", "process.cwd", "process.argv",
        "process.platform", "process.version", "document.cookie",
    },
}


def _is_boundary_link(ctx, fdef):
    return any(is_boundary_decorator(ctx, d) for d in decorators_of(ctx, fdef))


# inherits: hd=python/honest-check/honest-check.hd::_links -> feature=specs/features/honest-check.feature::_links selects direct top-level JavaScript link callbacks -> test=python/honest-check/conformance/probe_links_javascript_wrappers.py::probe_links_javascript_wrappers
# hd: _links
def _links(ctx):
    """Select non-boundary Python links and direct JavaScript inline callbacks."""
    match _language(ctx):
        case "javascript":
            declarations = filter(
                lambda node: node.type == "lexical_declaration" and node.children[0].type == "const",
                ctx["root"].named_children,
            )
            bindings = (binding for declaration in declarations for binding in declaration.named_children)
            values = (_field(binding, "value") for binding in bindings)
            calls = filter(lambda node: node is not None and node.type == "call_expression", values)
            callbacks = []
            for call in calls:
                head = _field(call, "function")
                arguments_node = _field(call, "arguments")
                members = arguments_node and arguments_node.named_children or ()
                arguments = list(filter(lambda node: node.type != "comment", members))
                direct = head is not None and head.type == "identifier" and head.text == b"link" and not any(
                    child.type == "optional_chain" for child in call.named_children
                )
                inline = (
                    arguments_node is not None and arguments_node.type == "arguments"
                    and len(arguments) == 2 and arguments[0].type == "object"
                    and arguments[1].type in {"arrow_function", "function_expression"}
                )
                match direct and inline:
                    case False:
                        continue
                keys = (
                    _field(member, "key") or member
                    for member in filter(lambda node: node.type != "comment", arguments[0].named_children)
                )
                readable = all(
                    key.type in {"property_identifier", "shorthand_property_identifier", "number", "string"}
                    and not any(child.type == "escape_sequence" for child in key.named_children)
                    and key.text not in {b"boundary", b"'boundary'", b'"boundary"'}
                    for key in keys
                )
                callbacks.extend(pick(readable, lambda: [arguments[1]], list))
            return callbacks
        case _:
            return list(filter(
                lambda f: has_decorator(ctx, f, "link") and not _is_boundary_link(ctx, f),
                _top_level_functions(ctx),
            ))


def _hc008(ctx):
    watch = read_or(_HC008_WATCH, _language(ctx), set())
    mutable = module_mutable_globals(ctx)
    firing = filter(lambda f: link_is_impure(ctx, f, watch, mutable), _links(ctx))
    return [
        diagnostic(ctx, "HC008", "warning", "link may be impure: it calls I/O or reads a mutable global without boundary=True", f)
        for f in firing
    ]


def _link_decorators(ctx, fdef):
    return list(filter(
        lambda node: read_or(ctx["aliases"], decorator_target(node), decorator_target(node)) == "link",
        decorators_of(ctx, fdef),
    ))


def _vocab_base_names(ctx, text, construction):
    node = read_or(construction, text, None)
    return pick(node is None, lambda: set(), lambda: vocabulary_types(ctx, node)["base_names"])


def _bind_reverse(ctx, text, construction):
    node = pick(text is None, lambda: None, lambda: read_or(construction, text, None))
    slots = pick(node is None, lambda: {}, lambda: binding_slots(ctx, node))
    return {slot: type_name for type_name, slot in slots.items()}


def _param_identifier(fdef):
    params = _field(fdef, "parameters")
    children = pick(params is None, lambda: [], lambda: list(params.named_children))
    first = pick(len(children) == 0, lambda: None, lambda: children[0])
    return pick(first is not None and first.type == "identifier", lambda: first.text.decode("utf-8"), lambda: None)


def _subscript_string_key(node):
    others = list(filter(lambda c: c != _field(node, "value"), node.named_children))
    key = pick(len(others) == 0, lambda: None, lambda: others[0])
    return pick(key is not None and key.type == "string", lambda: literal_string(key), lambda: None)


def _produced_keys(ctx, fdef, manifest_param):
    keys = set()
    body = own_body(fdef)
    assigns = filter(lambda n: n.type == "assignment", body)
    for assignment in assigns:
        left = _field(assignment, "left")
        hit = bool(
            left is not None
            and left.type == "subscript"
            and _text(_field(left, "value")) == manifest_param
        )
        keys.update(pick(hit, lambda: {_subscript_string_key(left)}, lambda: set()))
    returns = filter(lambda n: n.type == "return_statement", body)
    for statement in returns:
        value = next(filter(lambda c: c.type == "dictionary", statement.named_children), None)
        keys.update(pick(value is None, lambda: set(), lambda: _dict_literal_keys(value)))
    return keys - {None}


def _dict_literal_keys(node):
    pairs = filter(lambda c: c.type == "pair", node.named_children)
    strings = filter(lambda p: _field(p, "key").type == "string", pairs)
    return set(literal_string(_field(p, "key")) for p in strings)


def _hc010(ctx):
    construction = construction_maps(ctx)
    out = []
    for fdef in _top_level_functions(ctx):
        for decorator in _link_decorators(ctx, fdef):
            emits_text = _keyword_value(decorator, "emits")
            emits = _vocab_base_names(ctx, emits_text, construction)
            accepts = _vocab_base_names(ctx, _keyword_value(decorator, "accepts"), construction)
            reverse = _bind_reverse(ctx, _keyword_value(decorator, "bind"), construction)
            produced = set(read_or(reverse, key, None) for key in _produced_keys(ctx, fdef, _param_identifier(fdef)))
            phantom = emits - produced - accepts
            fire = emits_text is not None and len(phantom) > 0
            out.extend(
                pick(
                    fire,
                    lambda: [diagnostic(ctx, "HC010", "warning", "link declares an emission it never produces", fdef)],
                    lambda: [],
                )
            )
    return out


def _chain_vocabulary(ctx, construction, decorator, slot):
    argument = _chain_vocab_argument(ctx, decorator, slot)
    match getattr(argument, "type", None):
        case "identifier":
            vocab = read_or(construction, _text(argument), None)
        case "call":
            vocab = argument
        case _:
            return None
    match vocab is not None and canonical_name(ctx, vocab) == "vocabulary":
        case True:
            surface = vocabulary_types(ctx, vocab)
            return surface["base_names"] | surface["composed_type_names"]
    return None


def _chain_vocab_argument(ctx, decorator, slot):
    expression = decorator_expression(decorator)
    args = call_arguments(ctx, expression)
    match slot, args["positionals"]:
        case "accepts", [first, *_]:
            return read_or(args["keywords"], slot, first)
    return read_or(args["keywords"], slot, None)


def _chain_link(ctx, definition, construction, argument):
    decorators = _link_decorators(ctx, definition)
    match decorators:
        case [decorator]:
            accepts = _chain_vocabulary(ctx, construction, decorator, "accepts")
            emits = _chain_vocabulary(ctx, construction, decorator, "emits")
            has_vocabulary = any(
                _text(_chain_vocab_argument(ctx, decorator, slot)) not in {None, "None"}
                for slot in ("accepts", "emits")
            )
            return (accepts, emits), pick(has_vocabulary, list, lambda: [_missing_link(ctx, argument)])
        case _:
            return (None, None), [_missing_link(ctx, argument)]


def _missing_link(ctx, argument):
    return diagnostic(
        ctx, "HC001", "error",
        f"Chain link {_text(argument)!r} has no vocabulary. Declare its accepted and emitted vocabulary with @link.",
        argument,
    )


def _hc_chain_links(ctx):
    chains = list(_calls_named(ctx, "chain"))
    match chains:
        case []:
            return []
    definitions = {}
    for definition in _top_level_functions(ctx):
        definitions.setdefault(_text(_field(definition, "name")), []).append(definition)
    construction = construction_maps(ctx)
    findings = []
    for chain in chains:
        upstream = None
        for argument in call_arguments(ctx, chain)["positionals"]:
            match argument.type:
                case "lambda":
                    findings.append(_missing_link(ctx, argument))
            match read_or(definitions, _text(argument), []):
                case [definition]:
                    (accepts, emits), missing = _chain_link(ctx, definition, construction, argument)
                    findings.extend(missing)
                    match upstream, accepts:
                        case set(), set():
                            absent = accepts - upstream
                            findings.extend(pick(
                                bool(absent),
                                lambda: [diagnostic(
                                    ctx, "HC002", "error",
                                    f"Chain link {_text(argument)!r} accepts types absent from upstream emissions: {sorted(absent)!r}.",
                                    argument,
                                )],
                                list,
                            ))
                    upstream = emits
                case _:
                    upstream = None
    return findings


def check_chain_intake(contexts, boundary_vocabularies):
    match bool(boundary_vocabularies):
        case False:
            return []
    findings = []
    for ctx in contexts:
        definitions = {_text(_field(definition, "name")): definition for definition in _top_level_functions(ctx)}
        construction = construction_maps(ctx)
        assignments = filter(
            lambda assignment: _text(_field(assignment, "left")) in boundary_vocabularies,
            _module_assignments(ctx),
        )
        for assignment in assignments:
            chain = _field(assignment, "right")
            match getattr(chain, "type", None):
                case "call":
                    match canonical_name(ctx, chain), call_arguments(ctx, chain)["positionals"]:
                        case "chain", [first, *_]:
                            definition = read_or(definitions, _text(first), None)
                            for fdef in choose(definition is not None, (definition,), ()):
                                route_name = _text(_field(assignment, "left"))
                                findings.extend(_intake_link_findings(
                                    ctx, fdef, construction, first, boundary_vocabularies[route_name],
                                ))
    return findings


def _intake_link_findings(ctx, definition, construction, argument, boundary):
    match _link_decorators(ctx, definition):
        case [decorator]:
            accepted = _chain_vocabulary(ctx, construction, decorator, "accepts")
            exempt = _keyword_value(decorator, "boundary") == "True"
            match accepted, exempt, boundary["dynamic"]:
                case set(), False, True:
                    return [diagnostic(
                        ctx, "HC002", "error",
                        "A template sends fields with unknown names. Declare a finite intake vocabulary.",
                        argument,
                    )]
                case set(), False, False:
                    missing = accepted - boundary["fields"]
                    return pick(bool(missing), lambda: [diagnostic(
                        ctx, "HC002", "error",
                        f"First chain link {_text(argument)!r} accepts types absent from the route intake: {sorted(missing)!r}.",
                        argument,
                    )], list)
    return []


# inherits: hd=python/honest-check/honest-check.hd::check_construction -> feature=specs/features/honest-check.feature::check_construction leaves HC010 to the per-file rule group -> test=python/honest-check/conformance/probe_check_construction_hc010_per_file.py::probe_check_construction_hc010_per_file
# inherits: hd=python/honest-check/honest-check.hd::check_construction -> feature=specs/features/honest-check.feature::check_construction leaves HC005 to the per-file rule group -> test=python/honest-check/conformance/probe_check_construction_hc005_per_file.py::probe_check_construction_hc005_per_file
# inherits: hd=python/honest-check/honest-check.hd::check_construction -> feature=specs/features/honest-check.feature::check_construction -> test=python/honest-check/conformance/probe_check_construction.py::probe_check_construction
# inherits: hd=python/honest-check/honest-check.hd::check_construction -> feature=specs/features/honest-check.feature::check_construction checks optional capture base names with HC006 -> test=python/honest-check/conformance/probe_check_construction_optional_capture.py::probe_check_construction_optional_capture
# inherits: hd=python/honest-check/honest-check.hd::check_construction -> feature=specs/features/honest-check.feature::check_construction anchors JavaScript HC008 warnings to inline callbacks -> test=python/honest-check/conformance/probe_check_construction_javascript_hc008.py::probe_check_construction_javascript_hc008
# inherits: hd=python/honest-check/honest-check.hd::check_construction -> feature=specs/features/honest-check.feature::check_construction warns for published JavaScript watch-list calls -> test=python/honest-check/conformance/probe_check_construction_javascript_watch_calls.py::probe_check_construction_javascript_watch_calls
# hd: check_construction
def check_construction(ctx):
    """The construction-time rule sub-core (§4.1): HC007, HC003, HC006, HC011, the
    state-machine rules, the vocabulary/binding pairing rules HC004/HC-P013, and
    the link rule HC008, dispatched by the framework constructor each call
    resolves to."""
    return _startup_construction(ctx, False) + _hc004(ctx) + _hc_p013(ctx) + _hc008(ctx)


def _startup_construction(ctx, startup):
    composed_findings = []
    for vocab in _calls_named(ctx, "vocabulary"):
        surface = vocabulary_types(ctx, vocab)
        for composition in surface["composed"]:
            name_node = composition["name_node"]
            anchor = name_node or vocab
            name = pick(name_node is None, lambda: "", lambda: f" {literal_string(name_node)!r}")
            references = (("requires", composition["requires_bases"]), ("captures", composition["captures_bases"]))
            for relation, base_names in references:
                for base in sorted(base_names - surface["base_names"]):
                    message = f"Composed type{name} {relation} unknown base type {base!r}"
                    composed_findings.append(diagnostic(ctx, "HC006", "error", message, anchor))
    return (
        _hc007(ctx)
        + _hc003(ctx)
        + composed_findings
        + _hc011(ctx)
        + _hc_state_machines(ctx, startup)
        + _hc_chain_links(ctx)
    )
