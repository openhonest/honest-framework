"""Resolve names in an explicitly supplied complete .hd workspace."""

import argparse
import json
from pathlib import Path
import re
import sys
import tomllib

from honest_design import read_hd
from honest_design.type_resolution import check_type_references, collect_type_references


_BUILTIN_NAMES = ("str", "int", "bool", "void", "any", "handle", "list", "dict", "set", "Callable", "bytes", "float", "tuple")
_REQUIREMENT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*")


def distribution_name(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def read_distributions(folders):
    distributions = {}
    for folder in sorted(folders):
        manifest = folder / "pyproject.toml"
        try:
            metadata = tomllib.loads(manifest.read_text(encoding="utf-8"))
        except FileNotFoundError:
            metadata = {}
        project = metadata.get("project", {})
        dependencies = set()
        for requirement in project.get("dependencies", []):
            match = _REQUIREMENT_NAME.match(requirement.strip())
            if match is None:
                raise ValueError(f"{manifest}: invalid dependency {requirement!r}")
            dependencies.add(distribution_name(match[0]))
        distributions[folder] = (distribution_name(project.get("name", "")), dependencies)
    return distributions


def read_declarations(root, paths):
    declarations = []
    for path in paths:
        document = read_hd(path.read_text(encoding="utf-8"))
        if "ok" not in document:
            raise ValueError(f"{path}: {document['err']['message']}")
        for ordinal, module in enumerate(document["ok"]["modules"], start=1):
            identity = f"{path.relative_to(root).as_posix()}#{ordinal}"
            name_kinds = {
                item["name"]: "foreign" if item.get("foreign") else "local"
                for field in ("types", "sets", "vocabularies")
                for item in module[field]
            }
            declarations.append((identity, path.parent, module, name_kinds))
    if not declarations:
        raise ValueError(f"{root}: no declarations")
    return declarations


def resolve_workspace(root):
    paths = sorted(root.glob("honest-*/honest-*.hd"))
    declarations = read_declarations(root, paths)
    distributions = read_distributions({path.parent for path in paths})
    references, scopes = [], []
    for identity, folder, module, names in declarations:
        distribution, dependencies = distributions[folder]
        owners = [
            {"declaration_id": other_id, "names": sorted(other_names)}
            for other_id, other_folder, _, other_names in declarations
            if other_id != identity
            and ((distribution and other_folder == folder)
                 or distributions[other_folder][0] in dependencies)
        ]
        references.extend(collect_type_references(identity, module))
        scopes.append({
            "declaration_id": identity,
            "local_names": sorted(name for name, kind in names.items() if kind == "local"),
            "foreign_declared_names": sorted(name for name, kind in names.items() if kind == "foreign"),
            "builtin_names": list(_BUILTIN_NAMES),
            "sibling_owners": owners,
            "workspace_complete": True,
        })
    return check_type_references(references, scopes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    arguments = parser.parse_args()
    try:
        report = resolve_workspace(arguments.workspace)
    except (OSError, ValueError) as error:
        print(f"workspace type check: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(bool(report["unknown"] or report["unresolved"]))


if __name__ == "__main__":
    sys.exit(main())
