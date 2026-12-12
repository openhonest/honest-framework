"""honest-estimate conformance: the generative proof.

Probes every branch of the three SIZE readings: the §7.1 role-authority process rule and its flagged
invoke-graph fallback, the VFP IFPUG split and zero-process ratio, the §7.2 CFP data-movement mapping
with its two-movement floor, the depth recursion over sets, vocabularies, and composed types with the
§7.4 open-parameter flagging and its cycle guard, and the size boundary's success and two fault paths.
Each probe returns a list of failures; run() aggregates.
"""

import math

import honest_estimate
from honest_estimate import cfp, cost, depth, duration, elementary_processes, estimate, jones, quality, size, vfp
from honest_estimate.estimate import (
    _bits_of,
    _bits_per_process,
    _cardinalities,
    _head_atom,
    _invoked_within,
    _process_movements,
    _routed_targets,
    _under_declared,
)

_RATE = {"rates": {"specified": {"compute_per_cfp": 2, "oversight_per_cfp": 3, "tooling_per_cfp": 1, "per_case": 5}}, "fast_cfp_per_day": 6, "slow_cfp_per_day": 3, "price_date": "2026-07-27", "price_basis": "provider X"}
_NATIVE = {"loc_per_fp": 50, "cost_per_fp": 1000, "defect_potential": 5, "schedule": 10}
_JONES = {"loc_per_fp": 100, "cost_per_fp": 2000, "defect_potential": 4, "schedule": 8}

_HD_A = (
    'module m\n  layer tooling\n  set PAIR = { "a", "b" }\n  set QUAD = { "w", "x", "y", "z" }\n'
    '  boundary_in fn recognise : (raw: PAIR) -> str side_effect reads "store"\n'
    '  boundary_out fn emit : (v: QUAD) -> str side_effect writes "store"'
)
_HD_B = (
    'module m\n  layer tooling\n  set MODE = { "on", "off" }\n'
    "  boundary_in fn act : (mode: MODE, note: str) -> str"
)


def _module(functions=(), sets=(), vocabularies=(), types=(), routes=(), entries=()):
    return {
        "functions": list(functions),
        "sets": list(sets),
        "vocabularies": list(vocabularies),
        "types": list(types),
        "routes": list(routes),
        "entries": list(entries),
    }


def _fn(name, role="fn", invokes=(), params=(), side_effects=(), ret=()):
    return {"name": name, "role": role, "invokes": list(invokes), "params": list(params), "side_effects": list(side_effects), "ret": [{"name": r} for r in ret]}


def _param(name, type_name):
    return {"name": name, "type": [{"name": type_name}] if type_name else []}


def _set(name, n):
    return {"name": name, "members": [{"value": f"v{i}"} for i in range(n)]}


def _record(name, fields):
    return {"name": name, "record": [_param(fname, ftype) for fname, ftype in fields], "alias": []}


def _se(direction):
    return {"direction": direction, "target": "db"}


def _probe_exports():
    """The public surface is exactly these five names, in this order."""
    return (
        []
        if honest_estimate.__all__ == ["cfp", "cost", "depth", "duration", "elementary_processes", "estimate", "jones", "quality", "size", "vfp"]
        else [f"__all__ drifted: {honest_estimate.__all__}"]
    )


def _probe_size_success():
    """size reads a .hd module and reports CFP, VFP, bits, and open flags, wrapped in ok()."""
    bad = []
    expected_a = {
        "ok": {
            "cosmic_cfp": 4,
            "vfp": {"total": 2, "ifpug_countable": 0, "beyond_ifpug_internal": 2, "internal_share_ratio": 1.0, "under_declared": False, "ilf_eif_modelled": False},
            "bits_of_case_distinction": 3.0,
            "case_count": 6,
            "open_vocab_flags": [],
            "cfp_certified": False,
        }
    }
    if size(_HD_A) != expected_a:
        bad.append(f"size fixture A: {size(_HD_A)}")
    expected_b = {
        "ok": {
            "cosmic_cfp": 2,
            "vfp": {"total": 1, "ifpug_countable": 0, "beyond_ifpug_internal": 1, "internal_share_ratio": 1.0, "under_declared": False, "ilf_eif_modelled": False},
            "bits_of_case_distinction": 1.0,
            "case_count": 2,
            "open_vocab_flags": [{"process": "act", "param": "note", "type": "str"}],
            "cfp_certified": False,
        }
    }
    if size(_HD_B) != expected_b:
        bad.append(f"size fixture B: {size(_HD_B)}")
    return bad


def _probe_size_faults():
    """A malformed .hd returns the read fault; a module-less .hd returns a no_module fault."""
    bad = []
    if "err" not in size("module m\n  fn broken : ("):
        bad.append("size on a malformed .hd should be an err Result")
    empty = size("# a comment, no module\n")
    if empty != {"err": {"is_err": True, "code": "no_module", "message": "the .hd declares no module", "category": "client", "results": [], "detail": {}}}:
        bad.append(f"size on a module-less .hd should fault no_module exactly: {empty}")
    return bad


def _probe_size_first_module():
    """When a source declares more than one module, size measures the first."""
    bad = []
    two = (
        'module first\n  layer tooling\n  set S = { "a", "b" }\n  boundary_in fn one : (x: S) -> str\n'
        "module second\n  layer tooling\n  boundary_in fn a : (p: str) -> str\n  boundary_in fn b : (q: str) -> str"
    )
    if size(two).get("ok", {}).get("vfp", {}).get("total") != 1:
        bad.append(f"size must measure the first declared module, not the last: {size(two)}")
    return bad


def _probe_elementary_processes():
    """The boundary role is the authority; the invoke-graph is only a fallback when no role exists."""
    bad = []
    # Roles populated: the processes are exactly the role-bearing functions, even one invoked by a
    # sibling. A pure fn (helper) that carries no role does not count while any role is present.
    roled = _module(functions=[
        _fn("edge", role="boundary_in", invokes=["helper"]),
        _fn("helper", role="fn"),
    ])
    if elementary_processes(roled) != ["edge"]:
        bad.append(f"role authority: {elementary_processes(roled)}")
    # For each role, a role-bearing function counts even when a sibling invokes it.
    for role in ("boundary_in", "boundary_out", "orchestrator"):
        m = _module(functions=[_fn("caller", role="fn", invokes=["contract"]), _fn("contract", role=role)])
        # caller has no role and IS a process only via... it carries no role, and a role exists, so
        # authority mode applies: only role-bearers count -> just contract.
        if elementary_processes(m) != ["contract"]:
            bad.append(f"a {role} contract must count under role authority: {elementary_processes(m)}")
    # No role at all -> fallback: a pure fn no sibling invokes is a contract; an invoked one is a helper.
    fallback = _module(functions=[
        _fn("root", invokes=["helper"]),
        _fn("helper"),
        _fn("storage", role="reader"),
    ])
    if elementary_processes(fallback) != ["root"]:
        bad.append(f"fallback rule: {elementary_processes(fallback)}")
    return bad


def _probe_under_declared():
    """under_declared is true only when a module has functions but no boundary/orchestrator role."""
    bad = []
    if _under_declared(_module(functions=[_fn("x", role="boundary_in")])):
        bad.append("a module with a boundary role is not under-declared")
    if not _under_declared(_module(functions=[_fn("x", role="fn")])):
        bad.append("a module with functions but no role is under-declared")
    if _under_declared(_module()):
        bad.append("a module with no functions is not under-declared")
    return bad


def _probe_invoked_within():
    """Every name some sibling invokes."""
    bad = []
    got = _invoked_within(_module(functions=[_fn("a", invokes=["b", "c"]), _fn("b", invokes=["c"])]))
    if got != {"b", "c"}:
        bad.append(f"_invoked_within: {got}")
    return bad


def _probe_routed_targets():
    """The union of every route target and every entry target."""
    bad = []
    got = _routed_targets(_module(routes=[{"target": "r"}], entries=[{"target": "e"}]))
    if got != {"r", "e"}:
        bad.append(f"_routed_targets: {got}")
    return bad


def _probe_vfp():
    """The IFPUG split marks a routed process countable; a module with no process has a zero ratio."""
    bad = []
    routed = _module(functions=[_fn("h", role="boundary_in")], routes=[{"target": "h"}])
    if vfp(routed) != {"total": 1, "ifpug_countable": 1, "beyond_ifpug_internal": 0, "internal_share_ratio": 0.0, "under_declared": False, "ilf_eif_modelled": False}:
        bad.append(f"vfp routed split: {vfp(routed)}")
    if vfp(_module()) != {"total": 0, "ifpug_countable": 0, "beyond_ifpug_internal": 0, "internal_share_ratio": 0.0, "under_declared": False, "ilf_eif_modelled": False}:
        bad.append(f"vfp zero-process ratio: {vfp(_module())}")
    return bad


def _probe_process_movements():
    """Entry/eXit from the role, Read/Write per side effect, floored at two. Each role and effect value
    is made observable above the floor so a wrong constant changes the count; case 'f' pins the floor."""
    bad = []
    cases = [
        (_fn("a", role="boundary_in", side_effects=[_se("reads"), _se("reads")]), 3),  # role 1 + 2 reads
        (_fn("b", role="boundary_out", side_effects=[_se("reads"), _se("reads")]), 3),  # role 1 + 2 reads
        (_fn("c", role="orchestrator", side_effects=[_se("reads"), _se("reads"), _se("reads")]), 3),  # role 0 + 3
        (_fn("d", role="fn", side_effects=[_se("writes"), _se("writes"), _se("writes")]), 3),  # role 0 + 3 writes
        (_fn("e", role="boundary_in", side_effects=[_se("reads_writes")]), 3),  # role 1 + 2
        (_fn("f", role="boundary_in"), 2),  # role 1, floored to 2 (pins the floor both ways)
        (_fn("g", role="reader", side_effects=[_se("reads_writes"), _se("reads")]), 3),  # The floor must leave the zero role contribution observable.
        (_fn("h", role="boundary_in", side_effects=[_se("reads_writes"), _se("unknown")]), 3),
    ]
    for fn, want in cases:
        got = _process_movements(fn)
        if got != want:
            bad.append(f"_process_movements {fn['role']}/{[s['direction'] for s in fn['side_effects']]} -> {got}, want {want}")
    return bad


def _probe_cfp():
    """CFP is the sum of movements over the elementary processes only."""
    bad = []
    module = _module(functions=[
        _fn("proc", role="boundary_in", side_effects=[{"direction": "reads", "target": "db"}]),
        _fn("helper", role="fn"),
    ])
    # proc is the only process (role authority); helper carries no role -> excluded. proc = 1 + 1 = 2.
    if cfp(module) != 2:
        bad.append(f"cfp should sum only the processes' movements: {cfp(module)}")
    return bad


def _probe_cardinalities():
    """Set member counts, vocabulary sums over referenced sets, and composed-type field lists."""
    bad = []
    module = _module(
        sets=[_set("S", 2), _set("T", 3)],
        vocabularies=[{"name": "V", "sets": ["S", "T"]}, {"name": "W", "sets": ["S", "MISSING"]}],
        types=[_record("R", [("a", "S")]), {"name": "Alias", "record": [], "alias": [{"name": "S"}]}],
    )
    sets, vocabs, records = _cardinalities(module)
    if sets != {"S": 2, "T": 3}:
        bad.append(f"_cardinalities sets: {sets}")
    # V = S(2) + T(3) = 5; W = S(2) + MISSING(0, the default for an undeclared set) = 2.
    if vocabs != {"V": 5, "W": 2}:
        bad.append(f"_cardinalities vocab (sum of referenced sets, missing set counts zero): {vocabs}")
    if list(records) != ["R"]:
        bad.append(f"_cardinalities records (composed only, aliases excluded): {list(records)}")
    return bad


def _probe_head_atom():
    """The head atom name, or '' when the type is empty."""
    bad = []
    if _head_atom([{"name": "Head"}, {"name": "Tail"}]) != "Head":
        bad.append("_head_atom should read the head of a union type")
    if _head_atom([]) != "":
        bad.append("_head_atom on an empty type should be ''")
    return bad


def _probe_bits_of():
    """log-2 of a set or vocabulary; the sum over a composed type's fields; open otherwise; cycle-safe."""
    bad = []
    sets = {"S": 2, "T": 4}
    vocabs = {"V": 8}
    records = {"R": [_param("a", "S"), _param("b", "T"), _param("c", "str")], "Node": [_param("child", "Node")]}
    # set and vocabulary
    if _bits_of("S", sets, vocabs, records, frozenset(), "p", "x", []) != 1.0:
        bad.append("_bits_of over a 2-member set should be 1 bit")
    if _bits_of("V", sets, vocabs, records, frozenset(), "p", "x", []) != 3.0:
        bad.append("_bits_of over an 8-state vocabulary should be 3 bits")
    # composed type: 1 (S) + 2 (T) + 0 (open str) = 3, with the str field flagged.
    flags = []
    if _bits_of("R", sets, vocabs, records, frozenset(), "p", "arg", flags) != 3.0:
        bad.append("_bits_of should sum a composed type's field bits")
    if flags != [{"process": "p", "param": "arg.c", "type": "str"}]:
        bad.append(f"_bits_of should flag an open composed-type field with its path: {flags}")
    # a single-member set or single-state vocabulary is 0 bits (no distinction) but NOT open —
    # this pins the `> 0` cardinality guard, which a `> 1` mutant would send to the open branch.
    one_set = []
    if _bits_of("ONE", {"ONE": 1}, {}, {}, frozenset(), "p", "x", one_set) != 0.0 or one_set:
        bad.append(f"_bits_of over a 1-member set is 0 bits and not open: {one_set}")
    one_vocab = []
    if _bits_of("UNI", {}, {"UNI": 1}, {}, frozenset(), "p", "x", one_vocab) != 0.0 or one_vocab:
        bad.append(f"_bits_of over a 1-state vocabulary is 0 bits and not open: {one_vocab}")
    # open scalar and non-power-of-2 real logarithm.
    open_flags = []
    if _bits_of("str", sets, vocabs, records, frozenset(), "p", "y", open_flags) != 0.0 or open_flags != [{"process": "p", "param": "y", "type": "str"}]:
        bad.append(f"_bits_of on an open type should be 0 and flagged: {open_flags}")
    if not math.isclose(_bits_of("TRI", {"TRI": 3}, {}, {}, frozenset(), "p", "z", []), math.log2(3)):
        bad.append("_bits_of over a 3-member set should be log2(3)")
    # cycle guard: a self-referential composed type resolves to open once, never infinitely.
    cyc = []
    _bits_of("Node", sets, vocabs, records, frozenset(), "p", "n", cyc)
    if cyc != [{"process": "p", "param": "n.child", "type": "Node"}]:
        bad.append(f"_bits_of must break a composed-type cycle and flag it: {cyc}")
    return bad


def _probe_depth():
    """A process commits through its input params, its own eXit, and the returns of fns/readers it
    dispatches on; a non-process helper's own params are skipped; a vocabulary reached by two channels
    counts once (§6.1, Rulings 1 and 2)."""
    bad = []
    lang = {"name": "Lang", "sets": ["G"]}
    # Input only: proc takes S(2); helper carries no boundary role, so its own param is skipped.
    module = _module(
        functions=[
            _fn("proc", role="boundary_in", params=[_param("m", "S")]),
            _fn("helper", role="fn", params=[_param("z", "S")]),
        ],
        sets=[_set("S", 2)],
    )
    if depth(module) != {"bits": 1.0, "cases": 2, "open_flags": []}:
        bad.append(f"depth should skip a non-process function's params: {depth(module)}")
    # Dispatched vocab: an orchestrator that invokes a fn returning a 10-member vocab counts it, though
    # the orchestrator's own inputs are open. This is the parse pattern.
    disp = _module(
        functions=[
            _fn("run", role="orchestrator", invokes=["choose"], params=[_param("p", "str")]),
            _fn("choose", role="fn", params=[_param("p", "str")], ret=["Lang"]),
        ],
        sets=[_set("G", 10)],
        vocabularies=[lang],
    )
    got = depth(disp)
    if not math.isclose(got["bits"], math.log2(10)) or got["cases"] != 10 or got["open_flags"] != [{"process": "run", "param": "p", "type": "str"}]:
        bad.append(f"depth should count a vocab returned by an invoked fn, path still flagged: {got}")
    # Own eXit: a boundary_out returning the vocab counts it too.
    exit_mod = _module(
        functions=[_fn("classify", role="boundary_out", params=[_param("x", "str")], ret=["Lang"])],
        sets=[_set("G", 10)],
        vocabularies=[lang],
    )
    got = depth(exit_mod)
    if not math.isclose(got["bits"], math.log2(10)) or got["cases"] != 10:
        bad.append(f"depth should count a vocab on the process's own eXit: {got}")
    # Distinct once: Lang reached on the input AND via the invoked fn's return is one commitment.
    dedup = _module(
        functions=[
            _fn("both", role="orchestrator", invokes=["choose"], params=[_param("m", "Lang")], ret=["str"]),
            _fn("choose", role="fn", params=[_param("p", "str")], ret=["Lang"]),
        ],
        sets=[_set("G", 10)],
        vocabularies=[lang],
    )
    got = depth(dedup)
    if not math.isclose(got["bits"], math.log2(10)) or got["cases"] != 10:
        bad.append(f"depth should count a vocab reached by two channels once: {got}")
    return bad


def _probe_depth_edges():
    """The channel edges (§6.1): a composed-type input recurses to its closed fields and breaks a cycle;
    an invoked target that is not a pure function or reader does not contribute through the caller, and
    an invoked name the module does not declare is skipped."""
    bad = []
    # Composed-type input: R carries a closed MODE field and a self-reference. _closed_names reaches
    # MODE and stops at the cycle, so the process commits to MODE once.
    rec_mod = _module(
        functions=[_fn("p", role="boundary_in", params=[_param("r", "R")])],
        sets=[_set("MODE", 2)],
        types=[_record("R", [("mode", "MODE"), ("self", "R")])],
    )
    got = depth(rec_mod)
    if not math.isclose(got["bits"], 1.0) or got["cases"] != 2:
        bad.append(f"depth should recurse a composed input to its closed field and break the cycle: {got}")
    # Invoked non-fn and undeclared invoke: `o` dispatches on an orchestrator (filtered) and a ghost
    # name (absent), so `o` itself commits nothing; the orchestrator `sub` still counts MODE on its own
    # eXit. Total is MODE once, from sub.
    edge_mod = _module(
        functions=[
            _fn("o", role="orchestrator", invokes=["sub", "ghost"], params=[_param("x", "str")]),
            _fn("sub", role="orchestrator", params=[_param("y", "str")], ret=["MODE"]),
        ],
        sets=[_set("MODE", 2)],
    )
    got = depth(edge_mod)
    if not math.isclose(got["bits"], 1.0) or got["cases"] != 2:
        bad.append(f"depth should not count a non-fn invoke or an undeclared invoke through the caller: {got}")
    single = _module(
        functions=[
            _fn("o", role="orchestrator", invokes=["pull", "empty"], params=[_param("fixed", "ONLY")]),
            _fn("pull", role="reader", ret=["Choice"]),
            _fn("empty", role="reader"),
        ],
        sets=[_set("ONLY", 1), _set("CHOICE_SET", 1)],
        vocabularies=[{"name": "Choice", "sets": ["CHOICE_SET"]}],
    )
    single["functions"][0].pop("ret")
    single["functions"][2].pop("ret")
    measured = depth(single)
    if measured != {"bits": 0.0, "cases": 2, "open_flags": []}:
        bad.append(f"depth should count singleton inputs and reader replies with zero bits: {measured}")
    return bad


def _probe_quality():
    """Mutation and escaped-defect densities require a positive process count."""
    bad = []
    if quality(10, 2, 1, 4) != {"mutation_density_per_process": 2.0, "escaped_defect_density": 0.25, "proxy": True}:
        bad.append(f"quality: {quality(10, 2, 1, 4)}")
    absent = {"mutation_density_per_process": None, "escaped_defect_density": None, "proxy": True}
    for process_count in (0, -1):
        got = quality(4, 0, 2, process_count)
        if got != absent:
            bad.append(f"quality with {process_count} processes: {got}")
    return bad


def _probe_cost():
    """Cost sums a breadth term (CFP times the per-CFP rates) and a depth term (cases times the per-case
    rate), both read under the work class; a missing model or an unpriced class yields no figure and
    fabricates no constant."""
    bad = []
    got = cost(10, 4, "specified", _RATE)
    want = {"total": 80, "projected_band": {"low": 80, "high": 80}, "compute": 20, "oversight": 30, "tooling": 10, "cases": 20, "priced_at_date": "2026-07-27", "price_basis": "provider X", "work_class": "specified", "uncalibrated": False}
    if got != want:
        bad.append(f"cost calibrated: {got}")
    no_model = cost(10, 4, "specified", None)
    if no_model != {"total": None, "projected_band": None, "compute": None, "oversight": None, "tooling": None, "cases": None, "priced_at_date": None, "price_basis": "uncalibrated — verify", "work_class": "specified", "uncalibrated": True}:
        bad.append(f"cost uncalibrated with no model: {no_model}")
    no_rate = cost(10, 4, "exploratory", _RATE)
    if no_rate != {
        "total": None, "projected_band": None, "compute": None, "oversight": None, "tooling": None, "cases": None,
        "priced_at_date": "2026-07-27", "price_basis": "uncalibrated — no rate for work class 'exploratory'",
        "work_class": "exploratory", "uncalibrated": True,
    }:
        bad.append(f"cost uncalibrated when the work class is unpriced: {no_rate}")
    bands = {
        "compute_per_cfp": {"low": 2, "high": 4},
        "oversight_per_cfp": {"low": 3, "high": 5},
        "tooling_per_cfp": {"low": 1, "high": 2},
        "per_case": {"low": 5, "high": 8},
    }
    model = {**_RATE, "rates": {"specified": bands}}
    projected = cost(10, 4, "specified", model)
    want_band = {
        **want,
        "compute": {"low": 20, "high": 40},
        "oversight": {"low": 30, "high": 50},
        "tooling": {"low": 10, "high": 20},
        "cases": {"low": 20, "high": 32},
        "total": {"low": 80, "high": 142},
        "projected_band": {"low": 80, "high": 142},
    }
    if projected != want_band:
        bad.append(f"cost band: {projected}")
    for key in bands:
        inverted = {**model, "rates": {"specified": {**bands, key: {"low": 9, "high": 3}}}}
        refused = cost(10, 4, "specified", inverted)
        if refused != {**no_model, "priced_at_date": model["price_date"], "price_basis": f"uncalibrated — invalid rate band {key!r}"}:
            bad.append(f"cost inverted band {key}: {refused}")
    malformed = {**model, "rates": {"specified": {**bands, "per_case": {"low": 5}}}}
    refused = cost(10, 4, "specified", malformed)
    if refused != {**no_model, "priced_at_date": model["price_date"], "price_basis": "uncalibrated — invalid rate band 'per_case'"}:
        bad.append(f"cost incomplete band: {refused}")
    flat = {**model, "rates": {"specified": {**bands, "per_case": {"low": 5, "high": 5}}}}
    projected = cost(10, 4, "specified", flat)
    if projected != {**want_band, "cases": {"low": 20, "high": 20}, "total": {"low": 80, "high": 130}, "projected_band": {"low": 80, "high": 130}}:
        bad.append(f"cost flat band: {projected}")
    mixed = {**model, "rates": {"specified": {**bands, "per_case": 5}}}
    refused = cost(10, 4, "specified", mixed)
    if refused != {**no_model, "priced_at_date": model["price_date"], "price_basis": "uncalibrated — mixed scalar and band rates"}:
        bad.append(f"cost mixed rates: {refused}")
    return bad


def _probe_duration():
    """A projected day band from an injected model; uncalibrated with no model."""
    bad = []
    if duration(12, _RATE) != {"projected_low_days": 2.0, "projected_high_days": 4.0, "uncalibrated": False}:
        bad.append(f"duration calibrated: {duration(12, _RATE)}")
    if duration(12, None) != {"projected_low_days": None, "projected_high_days": None, "uncalibrated": True}:
        bad.append(f"duration uncalibrated: {duration(12, None)}")
    return bad


def _probe_jones():
    """Report ratios, supplied provenance and invalid benchmark denominators."""
    bad = []
    calibrated = {
        "backfiring_ratio": 0.5, "cost_per_fp_vs_jones": 0.5,
        "defect_potential_vs_jones": 1.25, "schedule_vs_jones": 1.25,
        "native": _NATIVE, "benchmark": _JONES,
        "benchmark_source": "unlabelled_caller_benchmark", "invalid_benchmarks": [],
        "uncalibrated": False,
    }
    for constants, want in (
        (_JONES, calibrated),
        ({**_JONES, "defect_potential": 0.5}, {
            **calibrated,
            "benchmark": {**_JONES, "defect_potential": 0.5},
            "defect_potential_vs_jones": 10.0,
        }),
        ({**_JONES, "source": "caller"}, {**calibrated, "benchmark": {**_JONES, "source": "caller"}, "benchmark_source": "caller"}),
    ):
        got = jones(_NATIVE, constants)
        if got != want:
            bad.append(f"jones calibrated: {got}")
    absent = {
        "backfiring_ratio": None, "cost_per_fp_vs_jones": None,
        "defect_potential_vs_jones": None, "schedule_vs_jones": None,
        "benchmark_source": None, "uncalibrated": True,
    }
    broken = {"loc_per_fp": 0, "cost_per_fp": -2, "schedule": 8, "source": "caller"}
    for native, constants, invalid in (
        (None, _JONES, []),
        (_NATIVE, None, []),
        (_NATIVE, broken, ["loc_per_fp", "cost_per_fp", "defect_potential"]),
        (None, broken, ["loc_per_fp", "cost_per_fp", "defect_potential"]),
    ):
        got = jones(native, constants)
        if got != {**absent, "native": native, "benchmark": constants, "invalid_benchmarks": invalid}:
            bad.append(f"jones uncalibrated: {got}")
    return bad


def _probe_bits_per_process():
    """Bits over VFP; zero when the module declares no process."""
    bad = []
    if _bits_per_process({"bits_of_case_distinction": 6.0, "vfp": {"total": 3}}) != 2.0:
        bad.append("_bits_per_process should divide bits by the process count")
    if _bits_per_process({"bits_of_case_distinction": 0.0, "vfp": {"total": 0}}) != 0.0:
        bad.append("_bits_per_process with no process should be zero")
    return bad


def _probe_estimate():
    """The full §13 artifact for one module, and the size fault on a malformed source."""
    bad = []
    build = {"mutants_total": 10, "mutants_equivalent": 2, "escaped_defects": 1, "native": _NATIVE, "honest_check_clean": True, "work_class": "specified"}
    got = estimate(_HD_B, _RATE, _JONES, build)
    ok_body = got.get("ok", {})
    if ok_body.get("size", {}).get("cosmic_cfp") != 2:
        bad.append(f"estimate should embed the size reading: {got}")
    if ok_body.get("cost", {}).get("total") != 22 or ok_body.get("duration", {}).get("uncalibrated") is not False:
        bad.append(f"estimate should project cost and duration from the model: {ok_body.get('cost')} {ok_body.get('duration')}")
    if ok_body.get("quality", {}).get("mutation_density_per_process") != 8.0:
        bad.append(f"estimate should embed the quality proxy: {ok_body.get('quality')}")
    if ok_body.get("jones", {}).get("uncalibrated") is not False:
        bad.append(f"estimate should embed the jones comparison: {ok_body.get('jones')}")
    # The whole integrity and assumptions dicts, so a blanked or swapped key is caught.
    if ok_body.get("integrity") != {"bits_per_process": 1.0, "honest_check_conformance_clean": True, "umbra_silence_index": None}:
        bad.append(f"estimate integrity block: {ok_body.get('integrity')}")
    if ok_body.get("assumptions") != {"rate_model": _RATE, "jones_constants": _JONES}:
        bad.append(f"estimate should ledger the supplied models: {ok_body.get('assumptions')}")
    # An absent model is recorded as uncalibrated on both keys, not fabricated.
    uncal = estimate(_HD_B, None, None, build).get("ok", {})
    if uncal.get("assumptions") != {"rate_model": "uncalibrated — verify", "jones_constants": "uncalibrated — verify"}:
        bad.append(f"estimate should ledger both absent models as uncalibrated: {uncal.get('assumptions')}")
    if uncal.get("cost", {}).get("uncalibrated") is not True:
        bad.append("estimate with no model should mark cost uncalibrated")
    # A malformed source returns the size fault.
    if "err" not in estimate("module m\n  fn broken : (", _RATE, _JONES, build):
        bad.append("estimate on a malformed .hd should return the size fault")
    return bad


# inherits: hd=python/honest-estimate/honest-estimate.hd::read_document -> feature=specs/features/honest-estimate.feature::read_document returns the declaration reader outcome unchanged
# inherits: hd=python/honest-estimate/honest-estimate.hd::size_document -> feature=specs/features/honest-estimate.feature::size_document measures parsed declaration data and carries a parse fault unchanged
# inherits: hd=python/honest-estimate/honest-estimate.hd::run_size -> feature=specs/features/honest-estimate.feature::run_size reports size or a parse refusal for supplied text
# inherits: hd=python/honest-estimate/honest-estimate.hd::run_estimate -> feature=specs/features/honest-estimate.feature::run_estimate produces the full assessment or passes through the parse fault
def _probe_document_path():
    from honest_design import read_hd
    from honest_estimate.estimate import read_document, run_estimate, run_size, size_document

    invalid = "module broken\n  fn unterminated : ("
    refused = read_hd(invalid)
    parsed = read_hd(_HD_B)
    build = {"mutants_total": 10, "mutants_equivalent": 2, "escaped_defects": 1, "native": _NATIVE,
             "honest_check_clean": True, "work_class": "specified"}
    failures = []
    for label, received, expected in (
        ("read valid text", read_document(_HD_B), parsed),
        ("read malformed text", read_document(invalid), refused),
        ("size passed parse fault", size_document(refused), refused),
        ("size orchestrator passed parse fault", run_size(invalid), refused),
        ("estimate orchestrator passed parse fault", run_estimate(invalid, _RATE, _JONES, build), refused),
    ):
        if received != expected:
            failures.append(f"{label}: {received!r} != {expected!r}")
    for label, received in (
        ("size parsed document", size_document(parsed)),
        ("size orchestrator", run_size(_HD_B)),
        ("estimate orchestrator", run_estimate(_HD_B, _RATE, _JONES, build)),
    ):
        result = received.get("ok", {})
        measured = result.get("size", result)
        if measured.get("cosmic_cfp") != 2 or measured.get("case_count") != 2:
            failures.append(f"{label}: expected two CFP and two cases, got {received!r}")
    return failures


_PROBES = (
    _probe_document_path,
    _probe_exports,
    _probe_quality,
    _probe_cost,
    _probe_duration,
    _probe_jones,
    _probe_bits_per_process,
    _probe_estimate,
    _probe_size_success,
    _probe_size_faults,
    _probe_size_first_module,
    _probe_elementary_processes,
    _probe_under_declared,
    _probe_invoked_within,
    _probe_routed_targets,
    _probe_vfp,
    _probe_process_movements,
    _probe_cfp,
    _probe_cardinalities,
    _probe_head_atom,
    _probe_bits_of,
    _probe_depth,
    _probe_depth_edges,
)


def run():
    failures = [f for probe in _PROBES for f in probe()]
    for f in failures:
        print(f"FAIL honest-estimate law: {f}")
    print(f"honest-estimate laws: {len(_PROBES)} probes, {len(failures)} failed")
    return 0 if not failures else 1
