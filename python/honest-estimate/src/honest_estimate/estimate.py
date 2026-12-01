"""Deductive SIZE from the .hd contract boundary (honest-estimate-architecture.md §6.1, §7.1, §7.2, §7.4).

Reads the declared surface — not the code — and emits the three deductive size readings, none fused:
VFP (the count of elementary processes, §7.1), COSMIC CFP (data movements, §7.2, an uncertified Honest
mapping), and depth (bits of specified case-distinction over closed vocabularies and composed types,
§6.1/§7.4). Pure over the .hd IR; read_hd is the one (pure) boundary. Cost, duration, and quality (the
measured and inductive dimensions) are not here — this leaf is the declaration-time, deductive half (§10).
"""

from math import log2

from honest_design import read_hd
from honest_design import err, fault, ok

# §7.1 — the boundary role is the authority. A boundary/orchestrator role IS an elementary process.
_BOUNDARY_ROLES = frozenset({"boundary_in", "boundary_out", "orchestrator"})


def _invoked_within(module):
    """Every function name some sibling in the module invokes (the interior of the call graph)."""
    return {name for f in module["functions"] for name in f["invokes"]}


def elementary_processes(module):
    """The names of `module`'s elementary processes, sorted (§7.1). The boundary role is the authority:
    where any function carries one, the processes are exactly the role-bearing functions. Only where a
    module declares no boundary/orchestrator role at all does the invoke-graph fallback apply — a pure
    function no sibling invokes is treated as a contract — and the module is then under-declared."""
    by_role = [f["name"] for f in filter(lambda function: function["role"] in _BOUNDARY_ROLES, module["functions"])]
    match bool(by_role):
        case True:
            return sorted(by_role)
    invoked = _invoked_within(module)
    return sorted(f["name"] for f in filter(lambda function: function["name"] not in invoked, module["functions"]))


def _under_declared(module):
    """True when the module has functions but no boundary/orchestrator role, so elementary_processes
    fell back to the invoke graph (§7.1). Surfaced, never hidden."""
    return bool(module["functions"]) and not any(f["role"] in _BOUNDARY_ROLES for f in module["functions"])


def _routed_targets(module):
    """The functions reached from the input boundary — a route or an entry targets them. The user-
    facing transactions, the IFPUG-countable subset of the processes (§6.1)."""
    return {r["target"] for r in module["routes"]} | {e["target"] for e in module["entries"]}


def vfp(module):
    """VFP breadth (§6.1, §7.1): the elementary-process count, split into the routed IFPUG-countable
    subset and the beyond-IFPUG internal rest, with the internal share, plus whether the count came
    from the role-graph fallback (under_declared). The split is provisional — ILF/EIF are not modelled."""
    processes = elementary_processes(module)
    routed = _routed_targets(module)
    ifpug = list(filter(routed.__contains__, processes))
    total = len(processes)
    beyond = total - len(ifpug)
    return {
        "total": total,
        "ifpug_countable": len(ifpug),
        "beyond_ifpug_internal": beyond,
        "internal_share_ratio": {True: lambda: beyond / total, False: lambda: 0.0}[bool(total)](),
        "under_declared": _under_declared(module),
    }


# §7.2 — the Honest boundary-role → COSMIC data-movement mapping (uncertified, see §15).
_MOVEMENT_BY_ROLE = {"boundary_in": 1, "boundary_out": 1, "orchestrator": 0, "fn": 0}
_MOVEMENT_BY_EFFECT = {"reads": 1, "writes": 1, "reads_writes": 2}
_CFP_FLOOR = 2


def _process_movements(f):
    """The data movements one process declares (§7.2): an Entry/eXit from its role, a Read/Write per
    side effect. COSMIC floors a functional process at two movements."""
    from_role = {f["role"]: 0, **_MOVEMENT_BY_ROLE}[f["role"]]
    from_effects = sum({se["direction"]: 0, **_MOVEMENT_BY_EFFECT}[se["direction"]] for se in f["side_effects"])
    return max(from_role + from_effects, _CFP_FLOOR)


def cfp(module):
    """COSMIC CFP (§7.2, Honest mapping, uncertified): the sum of data movements over every elementary
    process, each movement one CFP, each process floored at two."""
    functions = {f["name"]: f for f in module["functions"]}
    return sum(_process_movements(functions[name]) for name in elementary_processes(module))


def _cardinalities(module):
    """The closed cardinalities declared in the module: each set's member count, each vocabulary's
    (the sum of its referenced sets' cardinalities, since a classification lands in one state of one
    set), and each composed type's field list for recursion."""
    sets = {s["name"]: len(s["members"]) for s in module["sets"]}
    vocabs = {v["name"]: sum({name: 0, **sets}[name] for name in v["sets"]) for v in module["vocabularies"]}
    records = {t["name"]: t["record"] for t in filter(lambda declared: declared["record"], module["types"])}
    return sets, vocabs, records


def _head_atom(type_atoms):
    """The head atom name of a declared type (its first atom); '' when the type is empty."""
    return {True: lambda: type_atoms[0]["name"], False: lambda: ""}[bool(type_atoms)]()


def _bits_of(type_name, sets, vocabs, records, seen, process, path, open_flags):
    """Bits a single typed slot contributes (§6.1): log-2 of a set's or vocabulary's cardinality, or
    the sum over a composed type's fields (a product of cardinalities, so the log is the sum of logs),
    recursing. Any other type — a raw scalar, an unknown name, or a cycle — is open: it contributes
    nothing and is flagged (§7.4)."""
    match bool({type_name: 0, **sets}[type_name] > 0):
        case True:
            return log2(sets[type_name])
    match bool({type_name: 0, **vocabs}[type_name] > 0):
        case True:
            return log2(vocabs[type_name])
    match bool(type_name in records and type_name not in seen):
        case True:
            return sum(
                _bits_of(_head_atom(field["type"]), sets, vocabs, records, seen | {type_name}, process, f"{path}.{field['name']}", open_flags)
                for field in records[type_name]
            )
    open_flags.append({"process": process, "param": path, "type": type_name})
    return 0.0


def _closed_names(type_name, sets, vocabs, records, seen):
    """The set of closed set/vocabulary names a type reaches, recursing composed types, cycle-safe. A
    raw scalar, an unknown name, or a cycle reaches nothing. The name-level companion to _bits_of: depth
    sums bits and cases over the distinct names a process commits to (§6.1)."""
    match bool({type_name: 0, **sets}[type_name] > 0 or {type_name: 0, **vocabs}[type_name] > 0):
        case True:
            return {type_name}
    match bool(type_name in records and type_name not in seen):
        case True:
            reached = set()
            for field in records[type_name]:
                reached |= _closed_names(_head_atom(field["type"]), sets, vocabs, records, seen | {type_name})
            return reached
    return set()


def _dispatched_names(f, functions, sets, vocabs, records):
    """The distinct closed vocabularies one elementary process commits to (§6.1, Rulings 1 and 2): those
    its input parameters carry, those on its own eXit return, and those returned by a pure function or
    reader it invokes and dispatches on. Each name once; a vocabulary reached by two channels is one
    commitment, not two."""
    names = set()
    for param in f["params"]:
        names |= _closed_names(_head_atom(param["type"]), sets, vocabs, records, frozenset())
    for atom in {"ret": [], **f}["ret"]:
        names |= _closed_names(atom["name"], sets, vocabs, records, frozenset())
    for callee in f["invokes"]:
        helper = functions.get(callee)
        match bool(helper is not None and helper["role"] in ("fn", "reader")):
            case True:
                for atom in {"ret": [], **helper}["ret"]:
                    names |= _closed_names(atom["name"], sets, vocabs, records, frozenset())
    return names


def depth(module):
    """The depth reading (§6.1, §7.4): bits and cases of specified case-distinction over the closed
    vocabularies each elementary process commits to. A process commits through its input parameters, its
    own eXit return, and the returns of the pure functions or readers it dispatches on; a vocabulary
    reached by more than one channel counts once. Bits is the sum of log-2 of each vocabulary's
    cardinality; cases is the sum of the cardinalities, so a ten-way and a four-way are fourteen cases,
    not forty. An open scalar input with no declared partition contributes nothing and is flagged."""
    sets, vocabs, records = _cardinalities(module)
    cardinality = {**sets, **vocabs}
    functions = {f["name"]: f for f in module["functions"]}
    processes = set(elementary_processes(module))
    bits = 0.0
    cases = 0
    open_flags = []
    for f in module["functions"]:
        match bool(f["name"] not in processes):
            case True:
                continue
        for param in f["params"]:
            _bits_of(_head_atom(param["type"]), sets, vocabs, records, frozenset(), f["name"], param["name"], open_flags)
        for name in _dispatched_names(f, functions, sets, vocabs, records):
            bits += log2(cardinality[name])
            cases += cardinality[name]
    return {"bits": bits, "cases": cases, "open_flags": open_flags}


def size(source):
    """Measure one declaration supplied as text."""
    return run_size(source)


# inherits: hd=python/honest-estimate/honest-estimate.hd::read_document -> feature=specs/features/honest-estimate.feature::read_document returns the declaration reader outcome unchanged -> test=python/honest-estimate/conformance/laws_he.py::_probe_document_path
# hd: read_document
def read_document(source):
    """Read exactly the supplied declaration text."""
    return read_hd(source)


# inherits: hd=python/honest-estimate/honest-estimate.hd::run_size -> feature=specs/features/honest-estimate.feature::run_size reports size or a parse refusal for supplied text -> test=python/honest-estimate/conformance/laws_he.py::_probe_document_path
# hd: run_size
def run_size(source):
    """Read and measure the first module in the declaration."""
    return size_document(read_document(source))


# inherits: hd=python/honest-estimate/honest-estimate.hd::size_document -> feature=specs/features/honest-estimate.feature::size_document measures parsed declaration data and carries a parse fault unchanged -> test=python/honest-estimate/conformance/laws_he.py::_probe_document_path
# hd: size_document
def size_document(document):
    """Measure parsed declaration data or pass its parse fault back unchanged."""
    match bool("err" in document):
        case True:
            return document
    modules = document["ok"]["modules"]
    match bool(not modules):
        case True:
            return err(fault("no_module", "the .hd declares no module", "client", {}))
    module = modules[0]
    measured = depth(module)
    return ok(
        {
            "cosmic_cfp": cfp(module),
            "vfp": vfp(module),
            "bits_of_case_distinction": measured["bits"],
            "case_count": measured["cases"],
            "open_vocab_flags": measured["open_flags"],
            "cfp_certified": False,
        }
    )


def quality(mutants_total, mutants_equivalent, escaped_defects, process_count):
    """The QUALITY proxies (§6.4), build-time, code-tier: mutation density (non-equivalent mutants
    admitted per elementary process) and escaped-defect density (held-out-suite escapes per process).
    A labelled proxy, not Jones's full defect construct; a module with no process reads zero density."""
    processes = process_count or 1
    return {
        "mutation_density_per_process": (mutants_total - mutants_equivalent) / processes,
        "escaped_defect_density": escaped_defects / processes,
        "proxy": True,
    }


def cost(cosmic_cfp, case_count, work_class, rate_model):
    """The projected COST band in dollars, dated (§6.2, I6), the sum of a breadth term and a depth term.
    The breadth term is CFP times the per-CFP rates; the depth term is the case count (§6.1) times a
    per-case rate. Both rates are read from the injected model's `rates` under the work class, because
    effort per case varies by the kind of work. When the model is absent, or prices no rate for this
    work class, no dollar figure is produced and the result is marked uncalibrated; the caller supplies
    the model and no constant is fabricated here (§5.3, §13)."""
    match bool(rate_model is None):
        case True:
            return {"total": None, "compute": None, "oversight": None, "tooling": None, "cases": None, "priced_at_date": None, "price_basis": "uncalibrated — verify", "work_class": work_class, "uncalibrated": True}
    rates = rate_model["rates"].get(work_class)
    match bool(rates is None):
        case True:
            return {"total": None, "compute": None, "oversight": None, "tooling": None, "cases": None, "priced_at_date": rate_model["price_date"], "price_basis": f"uncalibrated — no rate for work class {work_class!r}", "work_class": work_class, "uncalibrated": True}
    compute = cosmic_cfp * rates["compute_per_cfp"]
    oversight = cosmic_cfp * rates["oversight_per_cfp"]
    tooling = cosmic_cfp * rates["tooling_per_cfp"]
    cases = case_count * rates["per_case"]
    return {"total": compute + oversight + tooling + cases, "compute": compute, "oversight": oversight, "tooling": tooling, "cases": cases, "priced_at_date": rate_model["price_date"], "price_basis": rate_model["price_basis"], "work_class": work_class, "uncalibrated": False}


def duration(cosmic_cfp, rate_model):
    """The projected DURATION band in days, wall-clock (§6.3), from size via the model's throughput.
    Uncalibrated without a model; no constant is fabricated."""
    match bool(rate_model is None):
        case True:
            return {"projected_low_days": None, "projected_high_days": None, "uncalibrated": True}
    return {"projected_low_days": cosmic_cfp / rate_model["fast_cfp_per_day"], "projected_high_days": cosmic_cfp / rate_model["slow_cfp_per_day"], "uncalibrated": False}


def jones(native, jones_constants):
    """The JONES comparison block (§6.5, I3): the measured local ratio between a native measurement and
    Jones's benchmark, per construct. Uncalibrated unless both the native actuals and Jones's constants
    are supplied; no benchmark value is fabricated."""
    match bool(native is None or jones_constants is None):
        case True:
            return {"backfiring_ratio": None, "cost_per_fp_vs_jones": None, "defect_potential_vs_jones": None, "schedule_vs_jones": None, "uncalibrated": True}
    return {
        "backfiring_ratio": native["loc_per_fp"] / jones_constants["loc_per_fp"],
        "cost_per_fp_vs_jones": native["cost_per_fp"] / jones_constants["cost_per_fp"],
        "defect_potential_vs_jones": native["defect_potential"] / jones_constants["defect_potential"],
        "schedule_vs_jones": native["schedule"] / jones_constants["schedule"],
        "uncalibrated": False,
    }


def _bits_per_process(report):
    """The integrity tripwire (§9): bits over VFP; zero when the module declares no process."""
    total = report["vfp"]["total"]
    return {True: lambda: report["bits_of_case_distinction"] / total, False: lambda: 0.0}[bool(total)]()


def estimate(source, rate_model, jones_constants, build_inputs):
    """Assess one declaration supplied as text."""
    return run_estimate(source, rate_model, jones_constants, build_inputs)


# inherits: hd=python/honest-estimate/honest-estimate.hd::run_estimate -> feature=specs/features/honest-estimate.feature::run_estimate produces the full assessment or passes through the parse fault -> test=python/honest-estimate/conformance/laws_he.py::_probe_document_path
# hd: run_estimate
def run_estimate(source, rate_model, jones_constants, build_inputs):
    """Assemble the full §13 estimate for one .hd module: the deductive SIZE, the projected COST and
    DURATION bands, the QUALITY proxy from build_inputs, the JONES comparison, the integrity tripwire,
    and an assumptions ledger. Every un-supplied input yields an explicit uncalibrated marker and no
    constant is fabricated. A malformed or module-less source returns the size fault, never raised."""
    sized = size_document(read_document(source))
    match bool("err" in sized):
        case True:
            return sized
    report = sized["ok"]
    return ok(
        {
            "size": report,
            "cost": cost(report["cosmic_cfp"], report["case_count"], build_inputs["work_class"], rate_model),
            "duration": duration(report["cosmic_cfp"], rate_model),
            "quality": quality(build_inputs["mutants_total"], build_inputs["mutants_equivalent"], build_inputs["escaped_defects"], report["vfp"]["total"]),
            "jones": jones(build_inputs["native"], jones_constants),
            "integrity": {"bits_per_process": _bits_per_process(report), "honest_check_conformance_clean": build_inputs["honest_check_clean"], "umbra_silence_index": None},
            "assumptions": {
                "rate_model": {True: rate_model, False: "uncalibrated — verify"}[rate_model is not None],
                "jones_constants": {True: jones_constants, False: "uncalibrated — verify"}[jones_constants is not None],
            },
        }
    )
