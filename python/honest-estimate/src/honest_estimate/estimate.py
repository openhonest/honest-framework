"""Read declarations and assemble size and assessment results."""

from honest_design import err, fault, ok, read_hd

from honest_estimate.pure import (
    _bits_of as _bits_of,
    _cardinalities as _cardinalities,
    _closed_names as _closed_names,
    _dispatched_names as _dispatched_names,
    _head_atom as _head_atom,
    _invoked_within as _invoked_within,
    _process_movements as _process_movements,
    _routed_targets as _routed_targets,
    _under_declared as _under_declared,
    cfp as cfp,
    cost as cost,
    depth as depth,
    duration as duration,
    elementary_processes as elementary_processes,
    jones as jones,
    quality as quality,
    vfp as vfp,
)


# inherits: hd=python/honest-estimate/honest-estimate.hd::size -> feature=specs/features/honest-estimate.feature::size reads a .hd module and reports its three deductive size readings -> test=python/honest-estimate/conformance/laws_he.py::_probe_size_success
# hd: size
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


# inherits: hd=python/honest-estimate/honest-estimate.hd::_bits_per_process -> feature=python/honest-estimate/features/honest-estimate.feature::_bits_per_process divides depth bits by the process count -> test=python/honest-estimate/conformance/laws_he.py::_probe_bits_per_process
# hd: _bits_per_process
def _bits_per_process(report):
    """The integrity tripwire (§9): bits over VFP; zero when the module declares no process."""
    total = report["vfp"]["total"]
    return {True: lambda: report["bits_of_case_distinction"] / total, False: lambda: 0.0}[bool(total)]()


# inherits: hd=python/honest-estimate/honest-estimate.hd::estimate -> feature=specs/features/honest-estimate.feature::estimate assembles the full artifact for one module -> test=python/honest-estimate/conformance/laws_he.py::_probe_estimate
# hd: estimate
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
