"""The boundary layer: the readers and writers that touch the filesystem and the
streams (§3.1, §3.2, §6). I/O lives here; the pure resolvers (resolve_rule_config,
resolve_project_config, read_fault) build the records off what these read. A reader
hands the world's value on and asks nothing of the program."""

import fnmatch
import json
import os
import re
import sys
import tomllib
from itertools import takewhile
from pathlib import Path

from honest_design import read_hd
from honest_parse import language_of

from ._util import choose, pick, read_or

_READ_ERRORS = (OSError, UnicodeDecodeError)
_CONFIG_ERRORS = (OSError, ValueError)
_METADATA_ERRORS = (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError)
_EXTRA_SOURCE_SUFFIXES = (".ts", ".tsx")
_ADOPTION_LEVELS = {"Structural", "Boundary", "Typed", "Declared"}


def read_source(path):
    """Read one file's complete contents as raw bytes (§3.4). The reader on the
    filesystem side; it decodes nothing."""
    with open(path, "rb") as handle:
        return handle.read()


def _find_config():
    current = Path.cwd()
    candidates = [current] + list(current.parents)
    found = next(filter(lambda d: (d / "honest-check.toml").exists(), candidates), None)
    return pick(found is None, lambda: None, lambda: found / "honest-check.toml")


def _load_toml():
    path = _find_config()
    return pick(path is None, lambda: {}, lambda: tomllib.loads(path.read_text(encoding="utf-8")))


def load_config():
    """The raw [rules] table of the nearest-ancestor honest-check.toml, or the empty
    dict (§3.1). A thin reader: it hands the section on, building no record."""
    match _load_toml():
        case {"rules": section}:
            return section
        case _:
            return dict()


def load_project_config():
    """The raw [check] table of the nearest-ancestor honest-check.toml, or the empty
    dict (§3.1). Distinct from load_config, which reads [rules]."""
    match _load_toml():
        case {"check": section}:
            return section
        case _:
            return dict()


def resolve_rule_config(data):
    """Build the [rules] RuleConfig from the raw table: {"HC-OR003": {"min_run": N}}
    when the project set min_run, else the empty map (§3.1). Pure."""
    project = read_or(data, "HC-OR003", {})
    min_run = read_or(project, "min_run", None)
    return pick(min_run is None, lambda: {}, lambda: {"HC-OR003": {"min_run": min_run}})


def resolve_project_config(data):
    """Build the [check] ProjectConfig from the raw table, applying the documented
    defaults: exclude empty, adoption 'Declared', format_manifest empty (§3.1,
    §9.4). Pure."""
    raw_adoption = read_or(data, "adoption", "Declared")
    return {
        "exclude": read_or(data, "exclude", []),
        "adoption": choose(raw_adoption in _ADOPTION_LEVELS, raw_adoption, "Declared"),
        "format_manifest": read_or(data, "format_manifest", ""),
    }


def _recognized(path):
    return bool("ok" in language_of(path) or path.endswith(_EXTRA_SOURCE_SUFFIXES))


def _excluded(path, exclude):
    return any(
        fnmatch.fnmatch(path, pattern) or fnmatch.fnmatch(Path(path).name, pattern)
        for pattern in exclude
    )


def _keep(path, exclude):
    return bool(_recognized(path) and not _excluded(path, exclude))


# hd: _read_files
def _read_files(paths):
    files = list()
    for node in map(Path, paths):
        match node.is_dir(), node.is_file():
            case True, _:
                files.extend(map(str, filter(Path.is_file, node.rglob("*"))))
            case False, True:
                files.append(str(node))
    return files


# hd: _eligible_files
def _eligible_files(files, exclude):
    return list(filter(lambda path: _keep(path, exclude), files))


def discover_files(paths, exclude):
    """Walk each requested path, keeping every recognized source file no exclude glob
    matches; a directory is walked, a nonexistent or unrecognized path drops out
    (§3.2)."""
    return _eligible_files(_read_files(paths), exclude)


def write_report(text):
    """Print the already-rendered report to stdout and report that the write
    completed (§6). The CLI path's one output boundary."""
    print(text)
    return True


# inherits: hd=python/honest-check/honest-check.hd::write_startup_error -> feature=specs/features/honest-check.feature::write_startup_error writes a rendered payload and newline -> test=python/honest-check/conformance/probe_write_startup_error.py::probe_write_startup_error
# hd: write_startup_error
def write_startup_error(text):
    print(text, file=sys.stderr)
    return True


# inherits: hd=python/honest-check/honest-check-command.hd::write_cli_error -> feature=specs/features/honest-check.feature::write_cli_error writes one prepared message and one newline -> test=python/honest-check/conformance/probe_write_cli_error.py::probe_write_cli_error
# hd: write_cli_error
def write_cli_error(text):
    print(text, file=sys.stderr)
    return True


def pair_source(path, text):
    """Join a discovered path with its already-read bytes into a SourceFile, deciding
    nothing (§2.1)."""
    return {"path": path, "text": text}


def read_fault(reason):
    """Build honest-check's {problem, remedy} Fault from a raw read-failure reason
    (§HC-R002). Pure: the reader observed the failure; this assembles the record."""
    return {
        "problem": reason,
        "remedy": "correct the --declaration path, or fix the declaration so honest-design can parse it",
    }


def _parse_hd(hd_path, text):
    result = read_hd(text)
    return pick(
        "ok" in result,
        lambda: result["ok"]["modules"][0],
        lambda: f"honest-design could not parse {hd_path}: {read_or(result, 'err', 'unknown error')}",
    )


def read_declaration(hd_path):
    """Read the named .hd and parse it through honest-design's read_hd: the parsed
    Declaration on success, a raw str reason when the file is missing or will not
    parse (§2.1). The failure travels by return (§HC-R002)."""
    node = Path(hd_path)
    return pick(
        node.exists(),
        lambda: _parse_hd(hd_path, node.read_text(encoding="utf-8")),
        lambda: f"the --declaration path {hd_path} names no file",
    )


def _nearest_declaration_path(path):
    """The canonical file X.hd of the nearest enclosing directory X that holds one, whatever X is called (682f785)."""
    parents = filter(lambda parent: parent.name, Path(path).resolve().parents)
    candidates = (parent / f"{parent.name}.hd" for parent in parents)
    return next(filter(Path.is_file, candidates), None)


# inherits: hd=python/honest-check/honest-check-command.hd::role_source_path -> feature=specs/features/honest-check.feature::role_source_path identifies the package and Python module -> test=python/honest-check/conformance/probe_role_source_path.py::probe_role_source_path
# hd: role_source_path
def role_source_path(path):
    return _role_identity(*_read_role_paths(path))


# hd: _read_role_paths
def _read_role_paths(path):
    source = Path(path).resolve()
    declaration = _nearest_declaration_path(source)
    parents = tuple(takewhile(lambda parent: parent.joinpath("__init__.py").is_file(), source.parents))
    return source, declaration, parents


# hd: _role_identity
def _role_identity(source, declaration, parents):
    package = next(reversed(parents), source.parent)
    anchor = pick(bool(parents), lambda: package.parent, lambda: package)
    root = pick(declaration is None, lambda: package, lambda: declaration.parent)
    module_root = pick(declaration is None, lambda: anchor, lambda: declaration.parent)
    relative = source.relative_to(module_root).with_suffix("")
    parts = relative.parts
    match parts:
        case ("src", *module):
            parts = module
    match parts:
        case (*module, "__init__"):
            parts = module
    return {"package": str(root), "module": ".".join(parts), "source": str(source)}


# inherits: hd=python/honest-check/honest-check-command.hd::read_role_candidate -> feature=specs/features/honest-check.feature::read_role_candidate distinguishes admitted and unavailable split evidence -> test=python/honest-check/conformance/probe_read_role_candidate.py::probe_read_role_candidate
# hd: read_role_candidate
def read_role_candidate(path):
    candidate = Path(path)
    try:
        parsed = pick(
            not candidate.is_symlink() and candidate.is_file(),
            lambda: read_hd(candidate.read_text(encoding="utf-8")),
            dict,
        )
    except _READ_ERRORS:
        return dict()
    return parsed


# hd: read_package_evidence
def read_package_evidence(path):
    """Read the nearest package's legacy declaration or its split-role evidence."""
    source = Path(path).resolve()
    hd_path = _nearest_declaration_path(source)
    match hd_path:
        case None:
            return None
    root = hd_path.parent
    siblings = sorted(
        filter(lambda candidate: candidate != hd_path, root.glob("honest-*.hd"))
    )
    match siblings:
        case []:
            return _legacy_module(hd_path)
    candidates = [(candidate, read_role_candidate(candidate)) for candidate in (hd_path, *siblings)]
    return _split_evidence(source, hd_path, candidates, _package_metadata(root))


# hd: _legacy_module
def _legacy_module(path):
    try:
        parsed = _base_declaration(path)
    except _READ_ERRORS:
        return None
    return parsed


# hd: _package_metadata
def _package_metadata(root):
    path = root.joinpath("pyproject.toml")
    try:
        match path.is_symlink() or not path.is_file():
            case True:
                return dict()
        return tomllib.loads(path.read_bytes().decode("utf-8"))
    except _METADATA_ERRORS:
        return dict()


# hd: _split_evidence
def _split_evidence(source, primary, candidates, metadata):
    declarations = {}
    for candidate, parsed in candidates:
        modules = pick("ok" in parsed, lambda: parsed["ok"]["modules"], tuple)
        single_module = choose(len(modules) == 1, modules, ())
        for module in filter(lambda module: module["name"] == candidate.stem, single_module):
            declarations[candidate.name] = module
    return {
        "source_path": source.relative_to(primary.parent).as_posix(),
        "primary": declarations.pop(primary.name, None),
        "siblings": declarations,
        "metadata": metadata,
    }


_OWNERSHIP_LINE = re.compile(r"^# Ownership: this declaration owns (\S+)(.*)$")
_OWNED_FILE = re.compile(r"^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)+\.[A-Za-z0-9]+$")
_NO_CLAIM = {"kind": "none", "path": "", "reason": ""}


def _first_hit(rows, fallback):
    """The value of the first (hit, value) row whose hit is true, else fallback."""
    return next(map(lambda row: row[1], filter(lambda row: row[0], rows)), fallback)


def read_ownership(text):
    """The ownership claim on the first line of a declaration (§3.6): {kind, path,
    reason}. kind is 'none' when the line is not an Ownership line, 'file' when it
    names exactly one source file by a path from the repository root, and 'malformed'
    when it starts as an Ownership line and does not. A second path, a wildcard, a
    directory or a missing path is malformed; it is never guessed at."""
    first, _, _ = text.partition("\n")
    matched = _OWNERSHIP_LINE.match(first)
    token, rest = pick(matched is None, lambda: ("", ""), lambda: (matched.group(1), matched.group(2)))
    path = token.removesuffix(".")
    extra = any(map(lambda word: "/" in word or "*" in word, rest.split()))
    rows = [
        (not first.startswith("# Ownership:"), _NO_CLAIM),
        (matched is None, {"kind": "malformed", "path": "", "reason": "it names no file after 'owns'"}),
        (extra or "*" in path or "?" in path, {"kind": "malformed", "path": path, "reason": "it names more than one file or a pattern"}),
        (_OWNED_FILE.match(path) is None, {"kind": "malformed", "path": path, "reason": f"{path!r} is not one source file"}),
    ]
    return _first_hit(rows, {"kind": "file", "path": path, "reason": ""})


def read_head(hd_path):
    """The head of a declaration file for its ownership claim, decoded leniently."""
    with open(hd_path, "rb") as handle:
        return handle.read(4000).decode("utf-8", errors="replace")


def _is_utf8(raw):
    return raw.decode("utf-8", errors="replace").count("\ufffd") == 0


def read_owner(hd_path):
    """The one owning sibling declaration read for use: {declaration, fault}. The
    fault names why the file cannot be used: unreadable, not UTF-8, or not parsing."""
    raw = _owner_bytes(hd_path)
    match raw:
        case None:
            return _owner_result(f"{hd_path} cannot be read")
    parsed = pick(_is_utf8(raw), lambda: read_declaration(str(hd_path)), lambda: f"{hd_path} is not UTF-8 text")
    return _owner_result(parsed)


# hd: _owner_bytes
def _owner_bytes(hd_path):
    match os.access(hd_path, os.R_OK):
        case False:
            return None
    return Path(hd_path).read_bytes()


# hd: _owner_result
def _owner_result(parsed):
    return choose(
        hasattr(parsed, "keys"),
        {"declaration": parsed, "fault": None},
        {"declaration": None, "fault": f"the owning declaration cannot be used: {parsed}"},
    )


def _siblings_of(base):
    return sorted(filter(lambda p: p != base, base.parent.glob("*.hd")))


def _base_declaration(base):
    parsed = read_declaration(str(base))
    return choose(hasattr(parsed, "keys"), parsed, None)


def _mapped_owners(base, node):
    """The declarations that pyproject role-owners rows name for source file node: the owner
    file names of every row whose source resolves to node. An unreadable pyproject names none."""
    named = _owner_rows(_package_metadata(base.parent))
    here = filter(lambda row: (base.parent / row["source"]).resolve() == node, named)
    return list(map(lambda row: row["owner"].partition("::")[0], here))


# hd: _owner_rows
def _owner_rows(metadata):
    match metadata:
        case {"tool": {"honest-check": {"role-owners": list() as rows}}}:
            return list(filter(lambda row: isinstance(row, dict) and isinstance(row.get("source"), str) and isinstance(row.get("owner"), str), rows))
    return []


def _resolve_in_package(node, base):
    root = base.parent.parent.parent
    claims = list(map(lambda hd: (hd, read_ownership(read_head(hd))), [base, *_siblings_of(base)]))
    owns = lambda hc: hc[1]["kind"] == "file" and (root / hc[1]["path"]).resolve() == node
    owners = list(map(lambda hc: hc[0], filter(owns, claims)))
    broken = list(filter(lambda hc: hc[1]["kind"] == "malformed" and hc[0] != base, claims))
    sibling, disagree = None, False
    match owners:
        case [owner]:
            match owner != base:
                case True:
                    sibling = owner
                    disagree = any(map(lambda name: name != owner.name, _mapped_owners(base, node)))
    def malformed_fault():
        path, claim = next(iter(broken))
        return {"declaration": None, "fault": f"{path.name} has a malformed Ownership line: {claim['reason']}"}

    rows = [
        (disagree, lambda: {"declaration": None, "fault": f"Ownership names {sibling.name} but a pyproject role-owners row names another declaration for this file"}),
        (bool(broken), malformed_fault),
        (len(owners) > 1, lambda: {"declaration": None, "fault": "conflicting declarations own this file: " + ", ".join(map(lambda hd: hd.name, owners))}),
        (sibling is not None, lambda: read_owner(sibling)),
    ]
    # An unclaimed or primary-owned source uses the package evidence.
    return _first_hit(rows, lambda: {"declaration": read_package_evidence(node), "fault": None})()


# hd: resolve_declaration
def resolve_declaration(path):
    """The declaration evidence governing one source file in base mode and the fault, if
    any, that stops it being chosen: {declaration, fault} (§3.6). A sibling declaration in
    the package folder governs the file when its first line says it owns exactly that
    file. Two owners, an owner that does not parse or read, and a sibling whose Ownership
    line is malformed are faults, and the file then has no declaration. When no
    declaration owns the file, the nearest package's own declaration governs it through
    read_package_evidence: its legacy declaration, or its split-role evidence."""
    base = _nearest_declaration_path(path)
    return pick(
        base is None,
        lambda: {"declaration": None, "fault": None},
        lambda: _resolve_in_package(Path(path).resolve(), base),
    )


# inherits: hd=python/honest-check/honest-check-command.hd::discover_declaration -> feature=specs/features/honest-check.feature::discover_declaration keeps split package inputs for definition resolution -> test=python/honest-check/conformance/probe_discover_declaration.py::probe_discover_declaration
# inherits: hd=python/honest-check/honest-check-command.hd::discover_declaration -> feature=specs/features/honest-check.feature::discover_declaration -> test=python/honest-check/conformance/probe_discover_declaration_nearest.py::probe_discover_declaration_nearest
# inherits: hd=python/honest-check/honest-check-command.hd::discover_declaration -> feature=specs/features/honest-check.feature::discover_declaration uses the nearest canonical declaration -> test=python/honest-check/conformance/probe_discover_declaration_canonical.py::probe_discover_declaration_canonical
# hd: discover_declaration
def discover_declaration(path):
    """The declaration evidence governing one source file in base mode, or NOTHING when none
    governs it or the choice faulted (§2.1, §3.6). Callers that need the fault use
    resolve_declaration."""
    return resolve_declaration(path)["declaration"]


def _load_json(path):
    node = Path(path)
    return pick(node.exists(), lambda: json.loads(node.read_text(encoding="utf-8")), lambda: None)


def read_format_manifest(path):
    """honest-format's emitted vocabulary for a configured path, or the NOTHING arm
    (None) for an empty path or a manifest that cannot be read or parsed (§HC-REF004).
    The spec states no fault here, so the rule stands down rather than failing. The
    malformed-manifest catch lives here, at the reader door, not in an interior helper:
    a boundary is the one place an exception from the outside world is caught (P08)."""
    try:
        manifest = pick(path == "", lambda: None, lambda: _load_json(path))
    except ValueError:
        manifest = None
    return manifest


# hd: read_seam_inventory
def read_seam_inventory(paths):
    plan = _inventory_plan(_inventory_paths(paths))
    return _inventory_result(plan, map(_inventory_file, plan["files"]))


# hd: _inventory_paths
def _inventory_paths(paths):
    candidates = dict()
    listings = dict()
    try:
        for source in map(lambda path: Path(path).resolve(), paths):
            for parent in source.parents:
                match parent in candidates:
                    case False:
                        candidates[parent] = sorted(parent.glob("honest-*/honest-*.hd"))
                match candidates[parent]:
                    case [_, *_] as files:
                        listings[source] = files
                        break
    except _CONFIG_ERRORS as error:
        return error
    return listings


# hd: _inventory_plan
def _inventory_plan(listings):
    match listings:
        case BaseException():
            return {"files": [], "problem": f"cannot read seam inventory: {listings}"}
    roots = {}
    affected = set()
    for source, listing in listings.items():
        root = next(iter(listing)).parent.parent
        roots[root] = listing
        affected.add(source.relative_to(root).parts[0])
    match sorted(roots):
        case []:
            return {"files": [], "affected": affected}
        case [root]:
            files = []
            seen = set()
            for path in roots[root]:
                match path.parent in seen:
                    case False:
                        files.append(path.parent / "pyproject.toml")
                        seen.add(path.parent)
                files.append(path)
            return {"files": files, "affected": affected}
    return {"files": [], "problem": "conflicting seam inventory roots: " + ", ".join(str(root) for root in sorted(roots))}


# hd: _inventory_file
def _inventory_file(path):
    try:
        match path.name:
            case "pyproject.toml":
                match path.is_file():
                    case True:
                        return tomllib.loads(path.read_text(encoding="utf-8"))
                return None
        return read_hd(path.read_text(encoding="utf-8"))
    except _CONFIG_ERRORS as error:
        return error


# hd: _inventory_result
def _inventory_result(plan, documents):
    remedy = "check one workspace at a time and ensure its declarations and manifests are readable and unique"
    match plan:
        case {"problem": problem}:
            return {"problem": problem, "remedy": remedy}
    declarations = {}
    locations = {}
    manifest_deps = {}
    manifests = {}
    for path, document in zip(plan["files"], documents):
        match document:
            case BaseException():
                return {"problem": f"cannot read seam inventory: {document}", "remedy": remedy}
        directory = path.parent
        match path.name:
            case "pyproject.toml":
                manifests[directory] = pick(document is None, lambda: None, lambda: read_or(document, "project", {}))
                continue
        match manifests[directory]:
            case {"name": str() as owner, "dependencies": list() as requirements}:
                names = map(lambda requirement: re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", requirement.lstrip()), requirements)
                dependencies = [re.sub(r"[-_.]+", "-", name[0]).lower() for name in filter(None, names)]
            case _:
                owner, dependencies = None, []
        match document:
            case {"ok": {"modules": modules}}:
                pass
            case _:
                return {"problem": f"unreadable declaration {path}: {document}", "remedy": remedy}
        for module in modules:
            name = module["name"]
            match name in declarations:
                case True:
                    return {"problem": f"duplicate module {name}: {locations[name]} and {path}", "remedy": remedy}
            declarations[name] = module
            locations[name] = str(path)
            manifest_deps[name] = choose(name == owner, dependencies, [])
    in_scope = sorted(filter(lambda name: Path(locations[name]).parent.name in plan["affected"], locations))
    match in_scope:
        case []:
            return None
    return {
        "declarations": declarations,
        "paths": locations,
        "manifest_deps": manifest_deps,
        "dist_roots": {str(directory) for directory in filter(lambda directory: manifests[directory] is not None, manifests)},
        "in_scope": in_scope,
    }


def read_command_config(config_path):
    path = pick(bool(config_path), lambda: Path(config_path), _find_config)
    return _config_result(path, _read_settings(path))


# hd: _read_settings
def _read_settings(path):
    match path:
        case None:
            return None
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except _CONFIG_ERRORS as error:
        return error


# hd: _config_result
def _config_result(path, data):
    match data:
        case None:
            return {"directory": "", "data": {}}
        case BaseException():
            return f"cannot read honest-check configuration {path}: {data}"
    return {"directory": str(path.absolute().parent), "data": data}


def valid_config_list(value):
    match value:
        case list() as values:
            return all(map(lambda item: isinstance(item, str) and bool(item), values))
        case _:
            return False


# inherits: hd=python/honest-check/honest-check-command.hd::resolve_command_config -> feature=python/honest-check/features/honest-check.feature::resolve_command_config prepares CLI source paths and rule selection -> test=python/honest-check/conformance/probe_checker_command_config.py::probe_checker_command_config
# hd: resolve_command_config
def resolve_command_config(args, selected):
    remedy = "correct the honest-check.toml settings or supply a valid --config file"
    match selected:
        case str() as reason:
            return {"problem": reason, "remedy": remedy}
    data = selected["data"]
    check = read_or(data, "check", {})
    rules = read_or(data, "rules", {})
    match check, rules:
        case dict(), dict():
            pass
        case _:
            return {"problem": "[check] and [rules] must be TOML tables", "remedy": remedy}
    configured_paths = read_or(check, "paths", [])
    configured_disable = read_or(rules, "disable", [])
    match valid_config_list(configured_paths), valid_config_list(configured_disable):
        case False, _:
            return {"problem": "[check].paths must be a list of nonempty strings", "remedy": remedy}
        case _, False:
            return {"problem": "[rules].disable must be a list of nonempty strings", "remedy": remedy}

    configured_exclusions = choose(
        args["report_mode"], set(), set(configured_disable) - set(args["include_rules"]),
    )
    exclude_rules = sorted(configured_exclusions | set(args["exclude_rules"]))
    paths = pick(
        bool(args["paths"]),
        lambda: args["paths"],
        lambda: [str(Path(selected["directory"]) / path) for path in configured_paths],
    )
    return {
        "args": {**args, "paths": paths, "exclude_rules": exclude_rules},
        "project": resolve_project_config(check),
        "rule_config": resolve_rule_config(rules),
    }
