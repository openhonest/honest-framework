# scenario: discover_files filters requested paths and glob matches
# inherits: hd=python/honest-check/honest-check.hd::discover_files -> feature=specs/features/honest-check.feature::discover_files filters requested paths and glob matches
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check import discover_files


def probe_discover_files_contract():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        keep = root / "keep.py"
        name_only = root / "excluded_by_name.py"
        path_only = root / "excluded_by_path.py"
        unrecognized = root / "input.unknown"
        missing = root / "missing.py"
        for path in (keep, name_only, path_only, unrecognized):
            path.touch()
        requested = [str(path) for path in (keep, name_only, path_only, unrecognized, missing)]
        actual = discover_files(requested, [name_only.name, str(path_only)])
        return [] if actual == [str(keep)] else ["requested file selection"]
