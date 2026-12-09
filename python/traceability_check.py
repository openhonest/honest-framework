#!/usr/bin/env python3
"""Check staged definitions against their declaration and provenance chain."""

import ast
from pathlib import PurePosixPath
import re
import subprocess
import sys
import tomllib

from honest_check.boundary import read_ownership
from honest_design import read_hd

_EXEMPT = {"honest-check", "honest-type", "honest-parse", "honest-errors", "honest-design"}
_SOURCE = re.compile(r"python/(honest-[^/]+)/src/.+\.py")
_CHAIN = re.compile(
    r"# inherits: hd=(\S+\.hd)::([A-Za-z_]\w*)"
    r" -> feature=\S+\.feature::([A-Za-z_]\w*)(?: .+)?"
    r" -> test=\S+\.py::[A-Za-z_]\w*"
)
_FILE_MODES = {"100644", "100755"}


def git(*args):
    return subprocess.check_output(["git", *args]).decode("utf-8")


def index_files():
    entries = {}
    for row in git("ls-files", "--stage", "-z").split("\0"):
        if row:
            fields, path = row.split("\t", 1)
            mode, object_name, stage = fields.split()
            entries.setdefault(path, []).append((mode, object_name, stage))
    return entries


def staged_text(index, path):
    records = index.get(path, [])
    if len(records) != 1 or records[0][0] not in _FILE_MODES or records[0][2] != "0":
        raise ValueError(f"{path} has no single regular staged blob")
    return git("cat-file", "blob", records[0][1])


def package_evidence(index, package):
    folder = PurePosixPath("python", package)
    primary = str(folder / f"{package}.hd")
    metadata = tomllib.loads(staged_text(index, str(folder / "pyproject.toml")))
    rows = metadata.get("tool", {}).get("honest-check", {}).get("role-owners", [])
    if not isinstance(rows, list):
        raise ValueError(f"{folder}/pyproject.toml: role-owners must be a list")
    declarations = {}
    claims = {}
    for path in sorted(index):
        item = PurePosixPath(path)
        if item.parent != folder or item.suffix != ".hd":
            continue
        text = staged_text(index, path)
        claim = read_ownership(text)
        if claim["kind"] == "malformed":
            raise ValueError(f"{path}: malformed Ownership line: {claim['reason']}")
        parsed = read_hd(text)
        if "ok" not in parsed:
            raise ValueError(f"{path}: cannot parse declaration: {parsed['err']['message']}")
        modules = parsed["ok"]["modules"]
        if len(modules) != 1:
            raise ValueError(f"{path}: expected one declaration module")
        declarations[path] = {function["name"] for function in modules[0]["functions"]}
        if claim["kind"] == "file":
            claimed = PurePosixPath(claim["path"])
            if claimed.is_absolute() or ".." in claimed.parts or not claimed.is_relative_to(folder / "src"):
                raise ValueError(f"{path}: Ownership must name a source file in {folder}/src")
            staged_text(index, str(claimed))
            claims.setdefault(str(claimed), []).append(path)
    if primary not in declarations:
        raise ValueError(f"{primary}: missing canonical declaration")
    return folder, primary, declarations, claims, rows


def source_owner(evidence, source):
    folder, primary, declarations, claims, rows = evidence
    owners = claims.get(source, [])
    if len(owners) > 1:
        raise ValueError(f"conflicting declarations own this file: {', '.join(owners)}")
    owner = owners[0] if owners else primary
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError(f"{folder}/pyproject.toml: malformed role-owners row")
        given, definition, target = (row.get(key) for key in ("source", "definition", "owner"))
        if not all(isinstance(item, str) and item for item in (given, definition, target)):
            raise ValueError(f"{folder}/pyproject.toml: malformed role-owners row")
        given_path = PurePosixPath(given)
        named, separator, symbol = target.partition("::")
        if given_path.is_absolute() or ".." in given_path.parts or not separator or not symbol:
            raise ValueError(f"{folder}/pyproject.toml: invalid role-owners path or symbol")
        if str(folder / given_path) == source and (str(folder / named) != owner or symbol != definition):
            raise ValueError(f"{owner} conflicts with the role-owners row for {definition}: {target}")
    return owner, declarations[owner]


def findings(source, owner, declared):
    lines = source.splitlines()
    if lines and re.fullmatch(r"# bootstrap-exempt: \S.*", lines[0]):
        return []
    errors = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name not in declared:
            errors.append(f"line {node.lineno}: {node.name} is absent from {owner}")
        index = node.lineno - 2
        if index < 0 or lines[index].strip() != f"# hd: {node.name}":
            errors.append(f"line {node.lineno}: expected # hd: {node.name} above the definition")
            continue
        index -= 1
        chains = []
        while index >= 0 and lines[index].lstrip().startswith("# inherits:"):
            chains.append(_CHAIN.fullmatch(lines[index].strip()))
            index -= 1
        if not chains or not all(chain and chain.groups() == (owner, node.name, node.name) for chain in chains):
            errors.append(f"line {node.lineno}: expected matching provenance for {owner}::{node.name}")
    return errors


def main():
    index = index_files()
    paths = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").split("\0")
    evidence = {}
    failed = False
    for path in paths:
        matched = _SOURCE.fullmatch(path)
        if not matched or matched[1] in _EXEMPT:
            continue
        package = matched[1]
        try:
            if package not in evidence:
                evidence[package] = package_evidence(index, package)
            owner, declared = source_owner(evidence[package], path)
            errors = findings(staged_text(index, path), owner, declared)
        except (ValueError, OSError, SyntaxError, subprocess.CalledProcessError) as fault:
            errors = [str(fault)]
        for error in errors:
            print(f"{path}: {error}", file=sys.stderr)
        failed = failed or bool(errors)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
