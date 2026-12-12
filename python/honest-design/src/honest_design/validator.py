"""The .hd validator: Module IR -> [fault].

Pure. An empty list is a valid module. The checks are the declaration-level duals of the structural
rules honest-check enforces on code (rules.hd): every intra-module reference resolves, names are
unique, and the pure-function boundary discipline holds. These are the faults honest-check's
conformance tier consumes to check code against its declaration.

Scope: everything decidable from ONE module's IR, and verified to raise nothing on the real .hd
corpus. Three rules are deliberately out of this per-module pass because they need context this
module does not carry, or because the corpus shows the rule as stated does not hold:

- unknown_type / unknown reference to a sibling module — a type or invoke may resolve in another
  module; deciding it needs the whole workspace, so it belongs to a document-level pass.
- unreachable_role — reachability spans dispatch handlers, boundary/orchestrator roots, cross-module
  invokes, and pure-helper call chains the .hd does not name; a per-module pass produces false
  positives on the real corpus, so this stays with honest-check's code-level HC-R001.
- orchestrator-carries-no-side-effect — the corpus has orchestrators that legitimately declare a
  side effect (honest-persist migrate/execute), so the rule as first drafted does not hold and is
  not enforced.
"""

from honest_design.field_provenance import ordered_path_faults
from honest_design.result import fault
from honest_design.side_policy import couples_on as couples_on


def _declared_functions(module):
    return {f["name"] for f in module["functions"]}


def _unknown_links(module):
    """Every chain link names a declared function (dual of HC001)."""
    declared = _declared_functions(module)
    return [
        fault("unknown_link", f"Chain '{c['name']}' references undeclared function '{link}'", "client", {"chain": c["name"], "link": link})
        for c in module["chains"]
        for link in filter(lambda name: name not in declared, c["links"])
    ]


def _missing_note(module):
    """Every function carries a note: the domain description a person already had to write once,
    read by every downstream tool instead of re-derived or guessed. The optimal moment to require
    it is at authoring time, while the author still has the context; it is not recoverable later."""
    return [
        fault("missing_note", f"Function '{f['name']}' has no note; every function needs one", "client", {"function": f["name"]})
        for f in filter(lambda function: not function["note"].strip(), module["functions"])
    ]


def _unknown_targets(module):
    """Every route and entry targets a declared function (dual of HC001 for the input boundary)."""
    declared = _declared_functions(module)
    routes = [
        fault("unknown_target", f"Route '{r['method']} {r['path']}' targets undeclared function '{r['target']}'", "client", {"target": r["target"]})
        for r in filter(lambda route: route["target"] not in declared, module["routes"])
    ]
    entries = [
        fault("unknown_target", f"Entry '{e['callsite']}' targets undeclared function '{e['target']}'", "client", {"target": e["target"]})
        for e in filter(lambda entry: entry["target"] not in declared, module["entries"])
    ]
    return routes + entries


_UNIQUE_KINDS = ("functions", "types", "sets", "chains", "vocabularies", "envs", "stores")


def _duplicate_names(module):
    """Names are unique within each declaration kind (duals of HC004/HC005/HC006)."""
    faults = []
    for kind in _UNIQUE_KINDS:
        seen = set()
        for name in [d["name"] for d in module[kind]]:
            match name in seen:
                case True:
                    faults.append(fault("duplicate_name", f"Duplicate {kind[:-1]} name '{name}'", "client", {"kind": kind, "name": name}))
            seen.add(name)
    return faults


# A side effect reads the environment by name when its target carries this prefix.
ENV_TARGET = "env:"


def _env_reads(module):
    """Every (function, variable name) pair where a side effect reads the environment by name."""
    return [(f, se["target"][len(ENV_TARGET):])
            for f in module["functions"] for se in filter(
                   lambda se: se["target"].startswith(ENV_TARGET),
                   f["side_effects"],
               )]


# The layers a module may declare, in the order a layered system's seams run: a module calls
# toward the foundation and not away from it. The word was free text and nothing read it, so
# values ran by convention and one more was always one keystroke away. It is closed because
# measures are keyed on it, and a measure keyed on a word anyone may coin measures nothing.
# correctness sits below foundation: the pure substrate is foundation, and the checker, the test
# harness, the declaration layer, the BDD engine, and the error-policy leaf are correctness.
LAYERS = ("foundation", "correctness", "data", "domain", "application", "ui", "tooling")


# The sides of the world are a closed set of kinds, closed the way LAYERS is and for the same
# reason: a coupling measure keyed on a word anyone may coin measures nothing. A module writes
# the kind, such as "file:design/data". The rendered system view shows the full family path, so
# KIND_FAMILIES maps each kind to the families that hold it, and the map reads it home the way it
# reads LAYERS, so the page and the gate cannot disagree. "file" maps to two families, because a
# config file read at startup and a data directory written as a store are two uses of one
# mechanism (Adam, 22 October 2026), which is why the mapping runs one kind to many families
# rather than one to one. "store" and the module's own held state are not here: they are inside
# the module, not sides of the world. A runtime is not here either (Adam, 23 October 2026): a host
# that owns the main loop and calls into the module is a caller, not a side the module pulls or
# pushes, so it is named on an entry or route and never in a side_effect. A side_effect naming one
# is therefore an unknown side kind. The validator faults a side whose kind this set does not carry
# (unknown_side_kind), the dual of unknown_layer (honest-framework-j15, enforced).
KIND_FAMILIES = {
    "clock": ("OS",),
    "random": ("OS",),
    "signal": ("OS",),
    "env": ("OS",),
    "process": ("OS",),
    "file": ("OS", "persistence"),
    "stdin": ("console",),
    "stdout": ("console",),
    "stderr": ("console",),
    "argv": ("console",),
    "exit": ("console",),
    "database": ("persistence",),
    "cache": ("persistence",),
    "index": ("persistence",),
    "HTTP": ("network",),
    "socket": ("network",),
    "DNS": ("network",),
    "mail": ("network",),
    "API": ("API",),
    "messages": ("messages",),
    "DOM": ("browser",),
    "localStorage": ("browser",),
    "sessionStorage": ("browser",),
    "cookies": ("browser",),
    "history": ("browser",),
    "clipboard": ("browser",),
    "camera": ("device",),
    "microphone": ("device",),
    "screen": ("device",),
    "location": ("device",),
    "serial": ("device",),
    "keychain": ("identity",),
    "secrets": ("identity",),
    "token": ("identity",),
}
SIDE_KINDS = tuple(KIND_FAMILIES)


def _unknown_layer(module):
    """A module's layer is one of the declared set, or it is a word somebody coined.

    A module declaring no layer at all is a different fact and not this fault: the corpus has
    modules without one, and silence is not a coined word.
    """
    unknown_layers = filter(lambda layer: bool(layer) and layer not in LAYERS, (module["layer"],))
    return [
        fault("unknown_layer", f"Layer '{layer}' is not one of {', '.join(LAYERS)}", "client", {"layer": layer})
        for layer in unknown_layers
    ]


def _unknown_side_kind(module):
    """A side_effect names a world side whose kind is one of the declared set, the dual of
    unknown_layer. The kind is the target up to any colon: a bare kind is ambient (`clock`), a
    kind with a `:name` is a specific resource (`database:mockument`, `env:DATABASE_URL`). Two
    targets are not world sides and are left to their own rules: a seam into another module (the
    `module.door` form the reader marks with a module name) and the module's own held state (a
    `store:` target). Closing the set the way LAYERS is closed means a resource named one way, so
    two modules naming it meet on one side rather than on two spellings the gate cannot join."""
    faults = []
    for function in module["functions"]:
        world_sides = filter(
            lambda side: not side["module"] and not side["target"].startswith(STORE_TARGET),
            function["side_effects"],
        )
        targets_and_kinds = (
            (side["target"], side["target"].partition(":")[0]) for side in world_sides
        )
        for target, kind in filter(lambda pair: pair[1] not in SIDE_KINDS, targets_and_kinds):
            faults.append(fault(
                "unknown_side_kind",
                f"Function '{function['name']}' names side '{target}', whose kind '{kind}' is not one of the declared world sides",
                "client",
                {"function": function["name"], "target": target, "kind": kind},
            ))
    return faults


# hd: _required_side_names
def _required_side_names(module):
    """HTTP and database sides name a resource or use given."""
    return [
        fault(
            "side_name_required",
            f"Function '{function['name']}' must name the resource for '{target}' or use '{kind}:given'",
            "client",
            {"function": function["name"], "target": target, "kind": kind},
        )
        for function in module["functions"]
        for target, (kind, _, name) in filter(
            lambda entry: entry[1][0] in {"HTTP", "database"} and not entry[1][2].strip(),
            ((side["target"], side["target"].partition(":")) for side in function["side_effects"]),
        )
    ]


def _unknown_envs(module):
    """Every environment read names a declared `env` (the configuration dual of unknown_link).

    A read that names no declaration is configuration nobody wrote down: the deployment must
    supply it and nothing in the file says so.
    """
    declared = {e["name"] for e in module["envs"]}
    return [
        fault("unknown_env", f"Function '{f['name']}' reads environment variable '{name}', which no env declares", "client", {"function": f["name"], "env": name})
        for f, name in filter(lambda pair: pair[1] not in declared, _env_reads(module))
    ]


# The scalar that means "held, never read": an opaque reference to something outside the
# process, a driver connection or a file, obtained from a boundary and handed back to boundaries.
HANDLE = "handle"


def _type_names(parts):
    """Every type name an expression mentions, at any depth: list<Connection> names both."""
    names = set()
    for part in parts:
        names.add(part["name"])
        for arg in part["args"]:
            names |= _type_names(arg)
    return names


def _reaches_handle(name, aliases, budget):
    """Whether a name is the handle scalar, or an alias that leads to it within `budget` steps.

    The budget is the number of aliases in the module, so a chain can be as long as the module
    allows and a cycle of aliases, which leads nowhere, ends when the budget does."""
    match name == HANDLE:
        case True:
            return True
    match bool(budget == 0 or name not in aliases):
        case True:
            return False
    return any(_reaches_handle(a["name"], aliases, budget - 1) for a in aliases[name])


def _handles(module):
    """The names that mean a handle: the scalar, and every alias that resolves to it."""
    aliases = {t["name"]: t["alias"] for t in filter(lambda t: t["alias"], module["types"])}
    return {HANDLE} | {name for name in filter(lambda name: _reaches_handle(name, aliases, len(aliases)), aliases)}


def _held_not_read(module):
    """A handle is held and passed to a boundary, never read.

    `any` used to carry this meaning beside its other one, a type nobody has decided, and the two
    looked alike. A pure function that names a handle in its own signature has opened it; carrying
    one inside a record it takes is holding, and is allowed.
    """
    handles = _handles(module)
    faults = []
    pure_functions = filter(lambda fn: fn["role"] in PURE_ROLES, module["functions"])
    for f in pure_functions:
        named = _type_names(f["ret"])
        for p in f["params"]:
            named |= _type_names(p["type"])
        for h in sorted(named & handles):
            faults.append(fault("handle_read", f"Pure function '{f['name']}' names the handle '{h}' in its signature; a handle is held and passed to a boundary, never read", "server", {"function": f["name"], "handle": h}))
    return faults


# The name of the value a function returns when it cannot do what it was asked.
FAULT = "Fault"


def _can_fault(module):
    """The functions whose return type says they can fail."""
    fallible = filter(lambda fn: FAULT in _type_names(fn["ret"]), module["functions"])
    return {fn["name"] for fn in fallible}


def _callees(module):
    """Every (caller, callee) pair whose answer comes back to the caller: an invoke, each handler
    of an invoked dispatch table, and each link of a chain to the next. A pair that is both invoked
    and chained is one call, so it appears once."""
    tables = {d["name"]: [e["handler"] for e in d["entries"]] for d in module["dispatches"]}
    pairs = []
    for f in module["functions"]:
        for target in f["invokes"]:
            match target in tables:
                case True:
                    pairs.extend((f["name"], callee) for callee in tables[target])
                case _:
                    pairs.append((f["name"], target))
    for c in module["chains"]:
        pairs += list(zip(c["links"], c["links"][1:]))
    return list(dict.fromkeys(pairs))


# The two roles that stand at the edge. The chain carries faults as data; the boundary is the one
# place an exception is permitted (framework spec: "Faults as data through chains, exceptions only
# at boundary", stated there in four places).
BOUNDARY_ROLES = frozenset({"boundary_in", "boundary_out"})

# The pure roles: a plain fn and an edge. An edge is a pure function a module with boundaries
# exposes as an import surface, so it keeps every pure discipline — it declares no side effect
# and names no handle — and differs from a fn only in that the world reaches it by import.
PURE_ROLES = frozenset({"fn", "edge"})


# hd: _raises_outside_boundary
def _raises_outside_boundary(module):
    """Name each raises clause declared outside an input or output boundary."""
    return [
        fault(
            "raises_outside_boundary",
            f"Function '{f['name']}' declares raises outside an input or output boundary",
            "client",
            {"function": f["name"], "role": f["role"]},
        )
        for f in filter(lambda f: f["raises"] and f["role"] not in BOUNDARY_ROLES, module["functions"])
    ]


def _fault_swallowed(module):
    """A fault bubbles up through returns: as the return value of each function, back through
    its callers, out to the boundary. Never a log line, never a flag on something shared. So if a
    callee's return says it can fault, its caller's return must say so too. A caller invoking a
    dispatch table inherits every handler's answer, because it cannot know which one ran.

    A boundary discharges that last fault by raising it, and says what it raises. Some failures
    cannot be carried by a return at all, because a caller is free to ignore one: a door that must
    stop a server starting has to raise, and a server that boots on an ignored return serves
    requests against nothing. A caller inside the chain has no such excuse. A pure function or an
    orchestrator returns the fault or has swallowed it, and a raises clause does not answer for it.
    """
    fails = _can_fault(module)
    discharged = {
        f["name"]
        for f in filter(lambda f: f.get("role") in BOUNDARY_ROLES and f.get("raises"), module["functions"])
    }
    return [
        fault("fault_swallowed", f"Function '{caller}' calls '{callee}', which can fault, and cannot return one", "server", {"function": caller, "callee": callee})
        for caller, callee in filter(lambda pair: pair[1] in fails and pair[0] not in fails and pair[0] not in discharged, _callees(module))
    ]


def _fault_shape(module):
    """A fault is never cryptic: it tells the programmer what went wrong and what to do instead.
    The words are not checkable, but the shape is: a module whose functions can fault declares
    a local Fault as a record with fields to say it in. A foreign Fault uses its owner’s shape."""
    declared = {t["name"]: t for t in module["types"]}
    # Shape is checked where the record is declared.
    thin = bool(_can_fault(module)) and FAULT in declared and not declared[FAULT].get("foreign") and len(declared[FAULT]["record"]) < 2
    match bool(thin):
        case True:
            return [fault("fault_shape", "Fault is declared without the fields to say what went wrong and what to do instead", "server", {"type": FAULT})]
        case _:
            return []


# The field that marks a record as the fault arm of a bare union. Only a Fault may carry it.
RESERVED_FIELDS = {"is_err": FAULT}


def _reserved_field(module):
    """A fault returns as a bare `value | Fault`, so something has to tell the two arms apart, and
    whatever tells them apart must belong to one arm alone. `is_err` is that mark, and reserving the
    name is what makes the reading exact: a reader that keyed on a contentful field would read a
    success value carrying a currency `code` or an HTTP status `code` as a failure. A record other
    than Fault that declares `is_err` takes the name back, and the union stops being readable.

    This judges only the declaration, which is why it lives here. honest-check owns the same
    reservation over the Python source, where a record is a class rather than a `type` line.
    """
    return [
        fault(
            "reserved_field",
            f"Type '{declared['name']}' declares the field '{field['name']}', which only {owner} may "
            f"carry: it is the mark that tells the fault arm of a bare union from the value arm, and a "
            f"second record carrying it makes the two arms indistinguishable. Name the field something "
            f"this type owns, and let {owner} keep the mark",
            "client",
            {"type": declared["name"], "field": field["name"]})
        for declared in module["types"]
        for field in filter(
            lambda field: field["name"] in RESERVED_FIELDS and declared["name"] != RESERVED_FIELDS[field["name"]],
            declared["record"],
        )
        for owner in (RESERVED_FIELDS[field["name"]],)
    ]


# hd: _column_direction
def _column_direction(module):
    """Refuse declared invocations that cross a forbidden column boundary."""
    forbidden = {
        "fn": BOUNDARY_ROLES | {"reader", "orchestrator"},
        "boundary_out": {"boundary_in", "reader", "orchestrator", "chain"},
    }
    roles = {f["name"]: f["role"] for f in module["functions"]}
    roles.update({c["name"]: "chain" for c in module["chains"]})
    targets_by_name = {name: [name] for name in roles}
    targets_by_name.update({d["name"]: [entry["handler"] for entry in d["entries"]] for d in module["dispatches"]})
    faults = []
    for caller in filter(lambda f: f["role"] in forbidden, module["functions"]):
        targets = (
            target
            for written in filter(lambda name: name in targets_by_name, caller["invokes"])
            for target in targets_by_name[written]
        )
        for target in filter(lambda name: roles.get(name) in forbidden[caller["role"]], targets):
            faults.append(fault(
                "column_direction",
                f"Function '{caller['name']}' in role '{caller['role']}' may not invoke "
                f"'{target}' in role '{roles[target]}'",
                "client",
                {"caller": caller["name"], "caller_role": caller["role"],
                 "target": target, "target_role": roles[target]},
            ))
    return faults


def _door_called(module):
    """A door is where the world calls in, and nothing inside the module calls one: no invokes
    names it, and it is never a chain link after the first. A read the program initiates, a clock,
    a file it chose to open, is a reader, and declaring it a door tells the truth about the column
    and a lie about the arrows."""
    boundaries = filter(lambda fn: fn["role"] == "boundary_in", module["functions"])
    doors = {fn["name"] for fn in boundaries}
    return [
        fault("door_called", f"Function '{caller}' calls '{callee}', a door; the world calls a door, nothing inside does. A read the program asks for is a reader", "server", {"function": caller, "callee": callee})
        for caller, callee in filter(lambda pair: pair[1] in doors, _callees(module))
    ]


def _door_orchestrator(module):
    """Every door hands its input to exactly one orchestrator, which runs the core. A door reaching
    no orchestrator has put logic in the wall or wired itself straight to a pure function; a door
    reaching two has split the single path the world takes in. One door, one orchestrator."""
    roles = {function["name"]: function["role"] for function in module["functions"]}
    doors = [
        function["name"]
        for function in filter(lambda fn: fn["role"] == "boundary_in", module["functions"])
    ]
    handoffs = {door: [] for door in doors}
    orchestrators = {name for name in filter(lambda name: roles[name] == "orchestrator", roles)}
    caller_pairs = filter(
        lambda pair: pair[0] in handoffs and pair[1] in orchestrators,
        _callees(module),
    )
    for caller, callee in caller_pairs:
        handoffs[caller].append(callee)
    return [
        fault(
            "door_orchestrator",
            f"Door '{door}' hands to {len(assigned)} orchestrator(s); every door hands its input to exactly one, which runs the core",
            "server",
            {"function": door, "orchestrators": assigned},
        )
        for door in filter(lambda name: len(handoffs[name]) != 1, doors)
        for assigned in (handoffs[door],)
    ]


def _reader_calls(module):
    """A reader answers the program and asks nothing of it: it invokes nothing and heads no chain."""
    readers = {fn["name"] for fn in filter(lambda fn: fn["role"] == "reader", module["functions"])}
    return [
        fault("reader_calls", f"Reader '{caller}' calls '{callee}'; a reader answers the program and asks nothing of it", "server", {"function": caller, "callee": callee})
        for caller, callee in filter(lambda pair: pair[0] in readers, _callees(module))
    ]


# A side effect reaches a store by name when its target carries this prefix.
STORE_TARGET = "store:"


def _store_reads(module):
    """Every (function, store name) pair where a side effect names a store."""
    return [(f, se["target"][len(STORE_TARGET):])
            for f in module["functions"] for se in filter(
                   lambda se: se["target"].startswith(STORE_TARGET),
                   f["side_effects"],
               )]


def _store_of_impure(module):
    """A store holds the answers of a pure fn and nothing else. A boundary's answer comes from
    the world and can go stale; an orchestrator's answer is a sequence, not a value to keep."""
    roles = {f["name"]: f["role"] for f in module["functions"]}
    return [
        fault("store_of_impure", f"Store '{st['name']}' holds the answers of '{st['fn']}', which is not a pure fn; only a pure function's answer can be held without going stale", "server", {"store": st["name"], "fn": st["fn"]})
        for st in filter(lambda st: roles.get(st["fn"]) != "fn", module["stores"])
    ]


def _unknown_stores(module):
    """Every side effect naming a store names a declared one (the dual of unknown_env)."""
    declared = {st["name"] for st in module["stores"]}
    return [
        fault("unknown_store", f"Function '{f['name']}' reaches store '{name}', which no store declares", "client", {"function": f["name"], "store": name})
        for f, name in filter(lambda pair: pair[1] not in declared, _store_reads(module))
    ]


def _store_not_orchestrator(module):
    """Only an orchestrator reaches a store: it is the thing that keeps what each step returned.
    A pure fn reaching one is already impure; a boundary reaching one has confused the world
    with the process's own memory."""
    return [
        fault("store_not_orchestrator", f"Function '{f['name']}' reaches store '{name}', and it is a {f['role']}; only an orchestrator keeps what a step returned", "server", {"function": f["name"], "store": name})
        for f, name in filter(lambda pair: pair[0]["role"] not in ("orchestrator", "fn"), _store_reads(module))
    ]


# --- the I/O surface: every side of the world a boundary touches is on a declared list ---------

_INPUT_ROLES = ("boundary_in", "reader")
_READS = ("reads", "reads_writes")
_WRITES = ("writes", "reads_writes")
# Targets closed by their own declarations, outside the inputs and outputs lists.
_OWN = (ENV_TARGET, STORE_TARGET)


def _world_targets(f, directions):
    """The sides of the world a function's side effects touch in the given directions, leaving
    out env: and store: targets, which their own declarations close.

    A side naming another module's door answers by its module. The surface lists what is outside
    the module, which is the module; which door a function enters is that function's business. So
    `reads "honest-parse.parse_source"` is listed in the surface as `honest-parse`, and matching
    the whole string would make the surface hold the door as well, which is one fact in two places.
    """
    return [se["module"] or se["target"] for se in filter(
                   lambda se: se["direction"] in directions and not se["target"].startswith(_OWN),
                   f["side_effects"],
               )]


def _boundaries(module):
    roles = _INPUT_ROLES + ("boundary_out",)
    return list(filter(lambda fn: fn["role"] in roles, module["functions"]))


def _surface_undeclared(module):
    """A module with boundaries and no inputs or outputs list has an open surface: one fault for
    the module, not one per boundary, because the fix is one declaration."""
    match bool(_boundaries(module) and not module["surface_declared"]):
        case True:
            n = len(_boundaries(module))
            word = ("boundaries", "boundary")[n == 1]
            return [fault("surface_undeclared", f"Module '{module['name']}' has {n} {word} and declares no inputs or outputs, so its surface is open", "client", {"module": module["name"]})]
    return []


def _surface_unknown(module):
    """Every side a boundary reads is in inputs and every side it writes is in outputs; a
    reads_writes side is in both. Only checked once the module declares a surface at all."""
    match not module["surface_declared"]:
        case True:
            return []
    ins = {m["value"] for m in module["inputs"]}
    outs = {m["value"] for m in module["outputs"]}
    faults = []
    for f in _boundaries(module):
        for t in _world_targets(f, _READS):
            match t not in ins:
                case True:
                    faults.append(fault("surface_unknown", f"Function '{f['name']}' reads '{t}', which inputs does not list", "client", {"function": f["name"], "target": t, "side": "inputs"}))
        for t in _world_targets(f, _WRITES):
            match t not in outs:
                case True:
                    faults.append(fault("surface_unknown", f"Function '{f['name']}' writes '{t}', which outputs does not list", "client", {"function": f["name"], "target": t, "side": "outputs"}))
    return faults


def _surface_unused(module):
    """A listed side no boundary touches is a stale declaration. Only once the module has a
    boundary, so a skeleton written surface-first is not a fault while its boundaries arrive."""
    match not _boundaries(module):
        case True:
            return []
    read = {t for f in _boundaries(module) for t in _world_targets(f, _READS)}
    written = {t for f in _boundaries(module) for t in _world_targets(f, _WRITES)}
    faults = [fault("surface_unused", f"inputs lists '{m['value']}', which no boundary reads", "client", {"side": "inputs", "target": m["value"]})
              for m in filter(lambda m: m["value"] not in read, module["inputs"])]
    faults += [fault("surface_unused", f"outputs lists '{m['value']}', which no boundary writes", "client", {"side": "outputs", "target": m["value"]})
               for m in filter(lambda m: m["value"] not in written, module["outputs"])]
    return faults


def _boundary_without_surface(module):
    """A boundary touches a side of the world, or it is not a boundary, with one case the direction
    of initiation settles. A reader reads something and an output boundary writes something. A door
    (boundary_in) either reads a side or is called by a named host: a boundary_in that an entry or a
    route names receives its data as arguments from that caller, so it touches no side on the way in
    and is honest without one (Adam, 23 October 2026). A boundary_in with no side and no caller is a
    door nobody can reach that touches nothing, and it is the fault it always was. The environment is
    the world, so a reader of nothing but env: variables reads."""
    called = {e["target"] for e in module["entries"]} | {r["target"] for r in module["routes"]}
    faults = []
    for f in _boundaries(module):
        reads = [se for se in filter(lambda se: se["direction"] in _READS and not se["target"].startswith(STORE_TARGET), f["side_effects"])]
        match bool(f["role"] == "reader" and not reads):
            case True:
                faults.append(fault("boundary_without_surface", f"Function '{f['name']}' is a reader that reads nothing; a boundary touches a side of the world", "server", {"function": f["name"]}))
        match bool(f["role"] == "boundary_in" and not reads and f["name"] not in called):
            case True:
                faults.append(fault("boundary_without_surface", f"Function '{f['name']}' is a boundary_in that reads no side and no entry or route names it; a door reads a side or is called by a named host", "server", {"function": f["name"]}))
        match bool(f["role"] == "boundary_out" and not _world_targets(f, _WRITES)):
            case True:
                faults.append(fault("boundary_without_surface", f"Function '{f['name']}' is a boundary_out that writes nothing; a boundary that only reads is a reader", "server", {"function": f["name"]}))
    return faults


def _door_takes_readable(module):
    """A door does not take what the module can read for itself: a parameter whose declared type
    a reader in the module returns lets a caller hand the module a second truth."""
    declared = {t["name"] for t in module["types"]} | {v["name"] for v in module["vocabularies"]}
    readable = {a["name"] for f in filter(lambda f: f["role"] == "reader", module["functions"]) for a in f["ret"]} & declared
    return [
        fault("door_takes_readable", f"Door '{f['name']}' takes a {a['name']}, which a reader in this module returns; the module can read it for itself", "server", {"function": f["name"], "type": a["name"]})
        for f in filter(lambda f: f["role"] == "boundary_in", module["functions"])
        for p in f["params"] for a in filter(lambda a: a["name"] in readable, p["type"])
    ]


def _unawaited_caller(module):
    """An awaited callee makes its caller awaited too, along every call whose answer comes back:
    an invokes, each handler of an invoked dispatch table, each chain link to the next, out to
    the door, whose caller is the world and awaits it. The same edges a fault travels, because
    the promise carries the fault inside it. A caller left unmarked is a call somebody will
    write wrong, and the sign is a warning on a later line naming neither function.

    A pure fn may carry the word: it then awaits what it is handed, as honest-type's
    execute_chain_async awaits the links it is given. Nothing about waiting touches the world,
    so the word says nothing about purity, and whether the code is in fact async is
    honest-check HC-R003's question, not this one's."""
    awaited = {fn["name"] for fn in filter(lambda fn: fn["awaited"], module["functions"])}
    return [
        fault("unawaited_caller", f"Function '{caller}' calls '{callee}', which must be awaited, and is not itself awaited", "server", {"function": caller, "callee": callee})
        for caller, callee in filter(lambda pair: pair[1] in awaited and pair[0] not in awaited, _callees(module))
    ]


def _impure_pure_functions(module):
    """A pure `fn` or `edge` declares no side effect — only a boundary may."""
    return [
        fault("impure_pure_function", f"Pure function '{f['name']}' declares a side effect", "server", {"function": f["name"]})
        for f in filter(lambda fn: fn["role"] in PURE_ROLES and fn["side_effects"], module["functions"])
    ]


# The format's own scalars and generics (§3.2 of the honest-design spec), the words that are not
# a contract. Every other atom in a signature is a named type, whether this module declares it or
# a sibling does: a type that turns up in many modules is a contract, which is what a type is for,
# so nothing here reads a shared name as a weaker name than a local one (Adam, 2026-11-14).
PRIMITIVES = frozenset({
    "str", "int", "bool", "float", "bytes", "void", "any", "handle", "NOTHING",
    "list", "dict", "set", "tuple", "Callable",
})


# inherits: hd=python/honest-design/honest-design.hd::_edge_role_withdrawn -> feature=python/honest-design/features/honest-design.feature::_edge_role_withdrawn faults a function declared an edge -> test=python/honest-design/conformance/probe_edge_role_withdrawn_legacy.py::probe_edge_role_withdrawn_legacy
# inherits: hd=python/honest-design/honest-design.hd::_edge_role_withdrawn -> feature=python/honest-design/features/honest-design.feature::_edge_role_withdrawn accepts reader and boundary_in in column 1 -> test=python/honest-design/conformance/probe_edge_role_withdrawn_column_one.py::probe_edge_role_withdrawn_column_one
# inherits: hd=python/honest-design/honest-design.hd::_edge_role_withdrawn -> feature=python/honest-design/features/honest-design.feature::_edge_role_withdrawn accepts the other supported roles -> test=python/honest-design/conformance/probe_edge_role_withdrawn_other_roles.py::probe_edge_role_withdrawn_other_roles
# hd: _edge_role_withdrawn
def _edge_role_withdrawn(module):
    """The `edge` role is withdrawn. A pure function the world reaches with nothing inside the
    module calling it does not belong to this module, and no role should have let it sit here.

    Adam withdrew it on 2026-11-14, after a measurement of his own rule that a declared function
    justifies its place three ways and no others: a boundary the world requires, an orchestrator
    joining at least one boundary and one pure function, or a pure function at least one
    orchestrator or pure function calls. An edge satisfies none of them by construction, because
    "nothing inside the module invokes it" was written into its definition. The role named the
    exception rather than fixing it, and once named it became the hiding place: a rule set or a
    decision table written into an edge is reached by whatever imports it, and no other check
    objects, because every other check asks what the module calls or what the module touches.

    What to write instead, which depends on who reaches the function and is decided from the
    declarations, never by taste.

    Many modules import it: it is a shared contract and belongs in a utility module of its own,
    where its purpose is plain. Sitting inside a module that merely happens to host it misleads
    every reader about what that module is. honest-type's 21 world-reached functions have eleven
    importers and are this case.

    One module imports it: it belongs in that module, as a plain `fn` its own orchestrator or
    pure functions call. honest-gherkin's 4 are this case; honest-test is the only importer.

    Nothing imports it and nothing inside calls it: it is reached by nothing, so no input ever
    arrives at it, finite testability is undefined for it, and the declaration asserts work that
    answers to nobody. Either it is dead and goes, or something reaches it by a path the
    declaration does not admit, which makes the declaration false. 44 functions in the framework
    are in this state today.
    """
    return [
        fault(
            "edge_role_withdrawn",
            f"'{f['name']}' is declared an edge, and the edge role is withdrawn. A pure function "
            "the world reaches that nothing in this module calls belongs to whoever calls it: to "
            "a utility module of its own when many modules import it, so its purpose is plain "
            "rather than hidden inside a module that merely hosts it; to the importing module as "
            "a plain fn when one module imports it. Remove the function when nothing reaches it, "
            "because a function no path arrives at cannot be tested and answers to nobody",
            "server", {"function": f["name"]})
        for f in filter(
               lambda f: f["role"] == "edge",
               module["functions"],
           )
    ]


def _callers_of(module, dispatch_name):
    """The functions that invoke a dispatch table. Their input is what the table projects from."""
    return list(filter(lambda f: dispatch_name in f["invokes"], module["functions"]))


def _record_fields(module):
    """Every declared record's fields, keyed by type name."""
    return {t["name"]: {fl["name"]: fl["type"] for fl in t["record"]} for t in filter(lambda t: t["record"], module["types"])}


def _bad_surfaces(module):
    """Every surface id is unique within its block, and a block declares at least one.

    Order is not checked, and cannot be from one module's IR: the declaration is the order, so
    there is nothing here to compare it against. Whether a rendered page matches it is a
    cross-artifact question honest-check answers by resolving the template's ids against this
    block, as HC-REF001 resolves an action target against a mounted route.
    """
    faults = []
    for block in module["surfaces"]:
        here = {"surfaces": block["name"]}
        match not block["members"]:
            case True:
                faults.append(fault("empty_surfaces", f"Surfaces block '{block['name']}' declares no surface. A page that renders none has no contract to state.", "client", here))
        seen = set()
        for member in block["members"]:
            match member["id"] in seen:
                case True:
                    faults.append(fault("duplicate_surface", f"Surfaces block '{block['name']}' declares '{member['id']}' more than once. An id names one element, so the order is ambiguous.", "client", {**here, "id": member["id"]}))
            seen.add(member["id"])
    return faults


def _bad_projections(module):
    """A dispatch entry's `from` names a real field of its caller's input, and the handler takes it.

    Without this the projection is a comment. It exists so a handler declares the slice it reads
    instead of the whole record, and a slice that names a field nobody has, or a handler whose
    parameter is a different type from the field it is fed, is the defect the notation was added
    to catch.
    """
    records = _record_fields(module)
    params_by_handler = {fn["name"]: fn["params"] for fn in module["functions"]}
    faults = []
    for table in module["dispatches"]:
        inputs = [a["name"] for c in _callers_of(module, table["name"]) for p in c["params"] for a in p["type"]]
        fields = {n: t for i in filter(lambda i: i in records, inputs) for n, t in records[i].items()}
        for entry in table["entries"]:
            here = {"dispatch": table["name"], "key": entry["key"], "projection": entry["projection"]}
            match not entry["projection"]:
                case True:
                    continue
            match entry["projection"] not in fields:
                case True:
                    faults.append(fault("unknown_projection", f"Dispatch '{table['name']}' entry '{entry['key']}' projects '{entry['projection']}', which is not a field of its caller's input", "client", here))
                    continue
            params = params_by_handler.get(entry["handler"])
            mismatch = params is None or len(params) != 1 or params[0]["type"] != fields[entry["projection"]]
            match mismatch:
                case True:
                    faults.append(fault("projection_mismatch", f"Dispatch '{table['name']}' entry '{entry['key']}' feeds '{entry['projection']}' to '{entry['handler']}', which does not take exactly that", "client", here))
    return faults


_CHECKS = (
    _bad_surfaces,
    _missing_note,
    _unknown_links,
    _unknown_targets,
    _unknown_envs,
    _unknown_layer,
    _unknown_side_kind,
    _required_side_names,
    _duplicate_names,
    _impure_pure_functions,
    _edge_role_withdrawn,
    _held_not_read,
    _raises_outside_boundary,
    _fault_swallowed,
    _fault_shape,
    _reserved_field,
    _unawaited_caller,
    _column_direction,
    _door_called,
    _door_orchestrator,
    _reader_calls,
    _store_of_impure,
    _unknown_stores,
    _store_not_orchestrator,
    _surface_undeclared,
    _surface_unknown,
    _surface_unused,
    _boundary_without_surface,
    _door_takes_readable,
    _bad_projections,
)


def check_module(module):
    """Validate a module's IR; return the list of faults (empty means valid).

    This is a boundary and the caller supplies the IR, so the shape is checked here once. A
    document (what `read_hd` returns) holds modules rather than being one, and handing one over
    is the obvious first mistake: it is named here rather than surfacing as a KeyError from
    whichever check reads a field first."""
    match "modules" in module:
        case True:
            return [fault("not_a_module", "validate takes one module's IR; this is a document. Pass each of its 'modules' in turn.", "client", {})]
    return [f for check in _CHECKS for f in check(module)] + ordered_path_faults(module, _record_fields(module))


def validate(module):
    return check_module(module)
