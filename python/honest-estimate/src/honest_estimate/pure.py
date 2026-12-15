"""Measure and project from declaration data and supplied models."""

from math import log2

# §7.1 — the boundary role is the authority. A boundary/orchestrator role IS an elementary process.
_BOUNDARY_ROLES = frozenset({"boundary_in", "boundary_out", "orchestrator"})


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::_invoked_within -> feature=python/honest-estimate/features/honest-estimate.feature::_invoked_within collects every function a sibling invokes -> test=python/honest-estimate/conformance/laws_he.py::_probe_invoked_within
# hd: _invoked_within
def _invoked_within(module):
    """Every function name some sibling in the module invokes (the interior of the call graph)."""
    return {name for f in module["functions"] for name in f["invokes"]}


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::elementary_processes -> feature=specs/features/honest-estimate.feature::elementary_processes lists a module's boundary contracts -> test=python/honest-estimate/conformance/laws_he.py::_probe_elementary_processes
# hd: elementary_processes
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
    return sorted(f["name"] for f in filter(lambda function: function["role"] == "fn" and function["name"] not in invoked, module["functions"]))


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::_under_declared -> feature=python/honest-estimate/features/honest-estimate.feature::_under_declared reports when a module fell back to the invoke graph -> test=python/honest-estimate/conformance/laws_he.py::_probe_under_declared
# hd: _under_declared
def _under_declared(module):
    """True when the module has functions but no boundary/orchestrator role, so elementary_processes
    fell back to the invoke graph (§7.1). Surfaced, never hidden."""
    return bool(module["functions"]) and not any(f["role"] in _BOUNDARY_ROLES for f in module["functions"])


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::_routed_targets -> feature=python/honest-estimate/features/honest-estimate.feature::_routed_targets collects the functions reached from the input boundary -> test=python/honest-estimate/conformance/laws_he.py::_probe_routed_targets
# hd: _routed_targets
def _routed_targets(module):
    """The functions reached from the input boundary — a route or an entry targets them. The user-
    facing transactions, the IFPUG-countable subset of the processes (§6.1)."""
    return {r["target"] for r in module["routes"]} | {e["target"] for e in module["entries"]}


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::vfp -> feature=specs/features/honest-estimate.feature::vfp counts the processes and splits the IFPUG-countable subset -> test=python/honest-estimate/conformance/laws_he.py::_probe_vfp
# hd: vfp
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
        "ilf_eif_modelled": False,
    }


# §7.2 — the Honest boundary-role → COSMIC data-movement mapping (uncertified, see §15).
_MOVEMENT_BY_ROLE = {"boundary_in": 1, "boundary_out": 1, "orchestrator": 0, "fn": 0}
_MOVEMENT_BY_EFFECT = {"reads": 1, "writes": 1, "reads_writes": 2}
_CFP_FLOOR = 2


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::_process_movements -> feature=python/honest-estimate/features/honest-estimate.feature::_process_movements counts one process's data movements -> test=python/honest-estimate/conformance/laws_he.py::_probe_process_movements
# hd: _process_movements
def _process_movements(f):
    """The data movements one process declares (§7.2): an Entry/eXit from its role, a Read/Write per
    side effect. COSMIC floors a functional process at two movements."""
    from_role = {f["role"]: 0, **_MOVEMENT_BY_ROLE}[f["role"]]
    from_effects = sum({se["direction"]: 0, **_MOVEMENT_BY_EFFECT}[se["direction"]] for se in f["side_effects"])
    return max(from_role + from_effects, _CFP_FLOOR)


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::cfp -> feature=specs/features/honest-estimate.feature::cfp sums the COSMIC data movements over the elementary processes -> test=python/honest-estimate/conformance/laws_he.py::_probe_cfp
# hd: cfp
def cfp(module):
    """COSMIC CFP (§7.2, Honest mapping, uncertified): the sum of data movements over every elementary
    process, each movement one CFP, each process floored at two."""
    functions = {f["name"]: f for f in module["functions"]}
    return sum(_process_movements(functions[name]) for name in elementary_processes(module))


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::_cardinalities -> feature=python/honest-estimate/features/honest-estimate.feature::_cardinalities reads the module's closed cardinalities -> test=python/honest-estimate/conformance/laws_he.py::_probe_cardinalities
# hd: _cardinalities
def _cardinalities(module):
    """The closed cardinalities declared in the module: each set's member count, each vocabulary's
    (the sum of its referenced sets' cardinalities, since a classification lands in one state of one
    set), and each composed type's field list for recursion."""
    sets = {s["name"]: len(s["members"]) for s in module["sets"]}
    vocabs = {v["name"]: sum({name: 0, **sets}[name] for name in v["sets"]) for v in module["vocabularies"]}
    records = {t["name"]: t["record"] for t in filter(lambda declared: declared["record"], module["types"])}
    return sets, vocabs, records


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::_head_atom -> feature=python/honest-estimate/features/honest-estimate.feature::_head_atom reads a type's head atom -> test=python/honest-estimate/conformance/laws_he.py::_probe_head_atom
# hd: _head_atom
def _head_atom(type_atoms):
    """The head atom name of a declared type (its first atom); '' when the type is empty."""
    return {True: lambda: type_atoms[0]["name"], False: lambda: ""}[bool(type_atoms)]()


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::_bits_of -> feature=python/honest-estimate/features/honest-estimate.feature::_bits_of measures one typed slot, recursing into composed types -> test=python/honest-estimate/conformance/laws_he.py::_probe_bits_of
# hd: _bits_of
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


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::_closed_names -> feature=python/honest-estimate/features/honest-estimate.feature::_closed_names reaches the closed vocabularies a type names -> test=python/honest-estimate/conformance/laws_he.py::_probe_depth_edges
# hd: _closed_names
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


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::_dispatched_names -> feature=python/honest-estimate/features/honest-estimate.feature::_dispatched_names gathers the vocabularies one process commits to -> test=python/honest-estimate/conformance/laws_he.py::_probe_depth_edges
# hd: _dispatched_names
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


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::depth -> feature=specs/features/honest-estimate.feature::depth sums bits and cases over the closed vocabularies a process commits to -> test=python/honest-estimate/conformance/laws_he.py::_probe_depth
# hd: depth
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


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::quality -> feature=specs/features/honest-estimate.feature::quality reports the build-time defect proxies per process -> test=python/honest-estimate/conformance/laws_he.py::_probe_quality
# hd: quality
def quality(mutants_total, mutants_equivalent, escaped_defects, process_count):
    """The QUALITY proxies (§6.4), build-time, code-tier: mutation density (non-equivalent mutants
    admitted per elementary process) and escaped-defect density (held-out-suite escapes per process).
    Densities are absent when the process count is zero or negative."""
    match bool(process_count <= 0):
        case True:
            return {
                "mutation_density_per_process": None,
                "escaped_defect_density": None,
                "proxy": True,
            }
    return {
        "mutation_density_per_process": (mutants_total - mutants_equivalent) / process_count,
        "escaped_defect_density": escaped_defects / process_count,
        "proxy": True,
    }


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::cost -> feature=specs/features/honest-estimate.feature::cost projects a dollar band from breadth and depth, priced by work class -> test=python/honest-estimate/conformance/laws_he.py::_probe_cost
# hd: cost
def cost(cosmic_cfp, case_count, work_class, rate_model):
    """Project the dated cost of the declared breadth and cases from caller-supplied rates."""
    absent = {
        "total": None, "compute": None, "oversight": None, "tooling": None, "cases": None,
        "projected_band": None, "priced_at_date": None, "price_basis": "uncalibrated — verify",
        "work_class": work_class, "uncalibrated": True,
    }
    match bool(rate_model is None):
        case True:
            return absent
    absent["priced_at_date"] = rate_model["price_date"]
    rates = rate_model["rates"].get(work_class)
    match bool(rates is None):
        case True:
            return {**absent, "price_basis": f"uncalibrated — no rate for work class {work_class!r}"}

    components = {
        "compute": ("compute_per_cfp", cosmic_cfp),
        "oversight": ("oversight_per_cfp", cosmic_cfp),
        "tooling": ("tooling_per_cfp", cosmic_cfp),
        "cases": ("per_case", case_count),
    }
    bands = {}
    for rate_key, _ in components.values():
        match rates[rate_key]:
            case {"low": low, "high": high}:
                match bool(low > high):
                    case True:
                        return {**absent, "price_basis": f"uncalibrated — invalid rate band {rate_key!r}"}
                bands[rate_key] = rates[rate_key]
            case dict():
                return {**absent, "price_basis": f"uncalibrated — invalid rate band {rate_key!r}"}
    calibrated = {**absent, "price_basis": rate_model["price_basis"], "uncalibrated": False}
    match (bool(bands), len(bands) == len(components)):
        case (False, False):
            dollars = {name: quantity * rates[key] for name, (key, quantity) in components.items()}
            total = sum(dollars.values())
            return {**calibrated, **dollars, "total": total, "projected_band": {"low": total, "high": total}}
        case (True, True):
            dollars = {
                name: {"low": quantity * bands[key]["low"], "high": quantity * bands[key]["high"]}
                for name, (key, quantity) in components.items()
            }
            total = {
                "low": sum(component["low"] for component in dollars.values()),
                "high": sum(component["high"] for component in dollars.values()),
            }
            return {**calibrated, **dollars, "total": total, "projected_band": {**total}}
        case _:
            return {**absent, "price_basis": "uncalibrated — mixed scalar and band rates"}


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::duration -> feature=specs/features/honest-estimate.feature::duration projects a wall-clock band from an injected rate model -> test=python/honest-estimate/conformance/laws_he.py::_probe_duration
# hd: duration
def duration(cosmic_cfp, rate_model):
    """The projected DURATION band in days, wall-clock (§6.3), from size via the model's throughput.
    Uncalibrated without a model; no constant is fabricated."""
    match bool(rate_model is None):
        case True:
            return {"projected_low_days": None, "projected_high_days": None, "uncalibrated": True}
    return {"projected_low_days": cosmic_cfp / rate_model["fast_cfp_per_day"], "projected_high_days": cosmic_cfp / rate_model["slow_cfp_per_day"], "uncalibrated": False}


# inherits: hd=python/honest-estimate/honest-estimate-pure.hd::jones -> feature=specs/features/honest-estimate.feature::jones reports the measured ratio to the benchmark per construct -> test=python/honest-estimate/conformance/laws_he.py::_probe_jones
# hd: jones
def jones(native, jones_constants):
    """Compare native measurements with a caller-supplied benchmark and report their provenance."""
    measurements = {
        "backfiring_ratio": "loc_per_fp",
        "cost_per_fp_vs_jones": "cost_per_fp",
        "defect_potential_vs_jones": "defect_potential",
        "schedule_vs_jones": "schedule",
    }
    invalid = []
    match bool(jones_constants is not None):
        case True:
            invalid = list(filter(
                lambda key: key not in jones_constants or jones_constants[key] <= 0,
                measurements.values(),
            ))
    provenance = {"native": native, "benchmark": jones_constants, "invalid_benchmarks": invalid}
    match bool(native is None or jones_constants is None or invalid):
        case True:
            return {**dict.fromkeys(measurements), **provenance, "benchmark_source": None, "uncalibrated": True}
    ratios = {ratio: native[key] / jones_constants[key] for ratio, key in measurements.items()}
    benchmark_source = "unlabelled_caller_benchmark"
    match bool("source" in jones_constants):
        case True:
            benchmark_source = jones_constants["source"]
    return {
        **ratios,
        **provenance,
        "benchmark_source": benchmark_source,
        "uncalibrated": False,
    }
