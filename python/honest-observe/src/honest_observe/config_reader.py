import tomllib

from honest_type import fault

from honest_observe.config import load_config


# inherits: hd=python/honest-observe/honest-observe-config-reader.hd::_read_config_table -> feature=specs/features/honest-observe.feature::_read_config_table distinguishes missing and invalid files -> test=python/honest-observe/conformance/laws_config_reader.py::probe_read_config_file
# hd: _read_config_table
def _read_config_table(path):
    try:
        with open(path, "rb") as settings:
            return tomllib.load(settings)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        return str(error)


# inherits: hd=python/honest-observe/honest-observe-config-reader.hd::_load_config_file -> feature=specs/features/honest-observe.feature::_load_config_file preserves the setting path or reports a file fault -> test=python/honest-observe/conformance/laws_config_reader.py::probe_read_config_file
# hd: _load_config_file
def _load_config_file(path):
    result = _read_config_table(path)
    match result:
        case str():
            return fault(
                "invalid_config", f"Correct the Observe settings file {path}: {result}", "client", [],
                {"path": "$", "file": str(path), "reason": result},
            )
        case _:
            return load_config(result)


# inherits: hd=python/honest-observe/honest-observe-config-reader.hd::read_config -> feature=specs/features/honest-observe.feature::read_config loads an explicit configuration file -> test=python/honest-observe/conformance/laws_config_reader.py::probe_read_config_file
# hd: read_config
def read_config(path):
    return _load_config_file(path)
