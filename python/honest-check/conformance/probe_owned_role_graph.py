# scenario: _owned_role_graph names definitions and tables by module
# inherits: hd=python/honest-check/honest-check.hd::_owned_role_graph -> feature=specs/features/honest-check.feature::_owned_role_graph names definitions and tables by module
"""Verify exact dispatch edges through the owner-qualified route."""

from honest_check.context import build_context
from honest_check.crossing import _role_entries
from honest_check.role_graph import _owned_role_graph


def probe_owned_role_graph():
    contexts = []
    for name, raw in (
        ("left", b"from relay import routes as queue\ndef send(): return queue['x']()\n"),
        ("relay", b"from right import routes\n"),
        ("right", b"def handle(): return 1\nroutes = {'x': handle}\n"),
        ("unused", b"def handle(): return 2\ndef read(): return list(map(handle, (1,)))\nroutes = {'x': handle}\n"),
    ):
        path = f"/{name}.py"
        context = build_context(raw, path, {})
        context["role_source"] = {"package": name, "module": name, "source": path}
        context["role_cards"] = {}
        contexts.append(context)
    graph = _owned_role_graph(contexts, _role_entries(contexts))
    expected = {("/right.py", "table", "routes")}
    actual = graph[("/left.py", "function", 34)]
    failures = [] if actual == expected else [f"linked dispatch: expected {expected!r}, got {actual!r}"]
    callback = graph[("/unused.py", "function", 23)]
    if callback != {("/unused.py", "function", 0)}:
        failures.append(f"built-in callback did not reach its local function: {callback!r}")
    raw = (
        b"from honest_check._util import read_or\n"
        b"def handler(): return 1\n"
        b"def factory(): return handler\n"
        b"def fallback(): return 2\n"
        b"def direct(): return 3\n"
        b"def declared(): return 4\n"
        b"def consume(fn): return fn()\n"
        b"dispatch = {'a': factory(), 'b': lambda: handler()}\n"
        b"def entry():\n"
        b"    selected = read_or(dispatch, 'x', fallback)\n"
        b"    selected()\n"
        b"    read_or(dispatch, 'x', direct)()\n"
        b"    read_or(dispatch, 'x')()\n"
        b"    factory()()\n"
        b"    (left, right) = (1, 2)\n"
        b"    value = 1\n"
        b"    value()\n"
        b"    return consume(handler)\n"
    )
    context = build_context(raw, "/case.py", {})
    context["role_source"] = {"package": "case", "module": "case", "source": "/case.py"}
    context["role_cards"] = {}
    entries = _role_entries([context])
    keys = {entry["name"]: ("/case.py", "function", entry["fdef"].start_byte) for entry in entries}
    context["role_cards"] = {
        keys["declared"][2]: ("case", {"name": "declared"}),
        keys["entry"][2]: ("case", {"name": "entry", "invokes": ["declared", "missing"]}),
    }
    graph = _owned_role_graph([context], entries)
    table = ("/case.py", "table", "dispatch")
    if graph[table] != {keys["factory"], keys["handler"]}:
        failures.append(f"dispatch expressions: {graph[table]!r}")
    if not {keys["handler"], keys["fallback"], keys["direct"], keys["declared"], keys["consume"], table} <= graph[keys["entry"]]:
        failures.append(f"resolved callbacks: {graph[keys['entry']]!r}")
    fixtures = (
        ("owner", "pkg.owner", b"def relative(): return 1\n"),
        ("peer", "pkg.peer", (
            b"from honest_check._util import read_or\n"
            b"dispatch = {'x': relative}\n"
            b"def read(): return relative()\n"
            b"def recovered_callback(): return read_or(dispatch, 'x', relative)()\n"
        )),
        ("right", "remote.routes", b"def target(): return 1\nroutes = {'x': target}\n"),
        ("reader", "client.door", (
            b"from remote import routes as remote_alias\n"
            b"def adopted(): return remote_alias.routes['x']()\n"
            b"def unrelated(obj): return obj.routes\n"
            b"def predicate(value): return value\n"
            b"routes = {'local': predicate}\n"
            b"def qualified_only(obj): return obj.predicate(1)\n"
            b"def obj(): return 1\n"
            b"def unresolved_attribute(): return obj.missing()\n"
            b"def import_only():\n    import remote.routes\n    return 1\n"
            b"def filtered(values): return list(filter(predicate, values))\n"
            b"def parameter_shadow(map, values): return map(predicate, values)\n"
            b"def needs_callback(value, callback): return callback(value)\n"
            b"def missing(): return needs_callback(1)\n"
            b"def imported_callback(): return needs_callback(2, remote_alias.target)\n"
            b"def map(callback, values): return values\n"
            b"def module_shadow(values): return map(predicate, values)\n"
            b"def declared_only(): return 2\n"
            b"def locally_bound():\n    from remote.routes import target\n    return target()\n"
        )),
    )
    contexts = []
    for name, dotted, source in fixtures:
        path = f"/{name}.py"
        ctx = build_context(source, path, {})
        ctx["role_source"] = {"package": dotted.split(".")[0], "module": dotted, "source": path}
        ctx["role_cards"] = {}
        contexts.append(ctx)
    entries = _role_entries(contexts)
    keys = {entry["name"]: (entry["ctx"]["role_source"]["source"], "function", entry["fdef"].start_byte) for entry in entries}
    contexts[2]["role_cards"] = {keys["target"][2]: ("remote-role", {"name": "target"})}
    contexts[3]["role_cards"] = {keys["declared_only"][2]: ("client-role", {
        "name": "declared_only", "pure_calls": ["remote-role.target"],
    })}
    graph = _owned_role_graph(contexts, entries)
    checks = {
        "read": {keys["relative"]},
        "recovered_callback": {keys["relative"], ("/peer.py", "table", "dispatch")},
        "adopted": {("/right.py", "table", "routes")},
        "unrelated": set(),
        "qualified_only": set(),
        "unresolved_attribute": set(),
        "import_only": set(),
        "parameter_shadow": set(),
        "module_shadow": {keys["map"]},
        "imported_callback": {keys["needs_callback"], keys["target"]},
        "filtered": {keys["predicate"]},
        "missing": {keys["needs_callback"]},
        "declared_only": {keys["target"]},
        "locally_bound": {keys["target"]},
    }
    for name, expected in checks.items():
        actual = graph[keys[name]]
        if actual != expected:
            failures.append(f"{name}: expected {expected!r}, got {actual!r}")
    if graph[("/peer.py", "table", "dispatch")] != {keys["relative"]}:
        failures.append("dispatch table did not recover the unique handler in its package")
    return failures
