from pathlib import Path


# inherits: hd=python/honest-gherkin/honest-gherkin-discovery.hd::_discover_features -> feature=specs/features/honest-gherkin.feature::_discover_features lists the feature file paths under a path -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: _discover_features
def _discover_features(path):
    return _resolve_feature_paths(path)


# inherits: hd=python/honest-gherkin/honest-gherkin-discovery.hd::_resolve_feature_paths -> feature=python/honest-gherkin/features/honest-gherkin.feature::_resolve_feature_paths coordinates discovery and ordering -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: _resolve_feature_paths
def _resolve_feature_paths(path):
    root = Path(path)
    return _ordered_feature_paths(root, _read_feature_candidates(root))


# inherits: hd=python/honest-gherkin/honest-gherkin-discovery.hd::_read_feature_candidates -> feature=python/honest-gherkin/features/honest-gherkin.feature::_read_feature_candidates snapshots the candidate feature paths -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: _read_feature_candidates
def _read_feature_candidates(root):
    match root.is_dir():
        case True:
            return list(filter(Path.is_file, root.rglob("*.feature")))
    return root.is_file()


# inherits: hd=python/honest-gherkin/honest-gherkin-discovery.hd::_ordered_feature_paths -> feature=python/honest-gherkin/features/honest-gherkin.feature::_ordered_feature_paths selects and orders admissible paths -> test=python/honest-gherkin/conformance/laws_hg.py::_probe_io
# hd: _ordered_feature_paths
def _ordered_feature_paths(root, candidates):
    match candidates:
        case list():
            return sorted(candidates)
        case _:
            return {True: [root], False: None}[candidates and root.suffix == ".feature"]
