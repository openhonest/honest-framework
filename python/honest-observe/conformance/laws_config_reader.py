# scenario: read_config loads an explicit configuration file
# inherits: hd=python/honest-observe/honest-observe-config-reader.hd::read_config -> feature=specs/features/honest-observe.feature::read_config loads an explicit configuration file
# scenario: _load_config_file preserves the setting path or reports a file fault
# inherits: hd=python/honest-observe/honest-observe-config-reader.hd::_load_config_file -> feature=specs/features/honest-observe.feature::_load_config_file preserves the setting path or reports a file fault
# scenario: _read_config_table distinguishes missing and invalid files
# inherits: hd=python/honest-observe/honest-observe-config-reader.hd::_read_config_table -> feature=specs/features/honest-observe.feature::_read_config_table distinguishes missing and invalid files

from pathlib import Path
from tempfile import TemporaryDirectory

from honest_type import is_fault


def probe_read_config_file():
    from honest_observe import auto_tail, load_config, read_config

    with TemporaryDirectory() as folder:
        root = Path(folder)
        path = root / "observe.toml"
        if read_config(str(path)) != load_config({}):
            return ["a missing file must resolve through the loader's empty-table defaults"]
        path.write_text('[otel]\nservice = "observe α"\n[development]\nenabled = true\nauto_tail = true', encoding="utf-8")
        expected = load_config({"otel": {"service": "observe α"}, "development": {"enabled": True, "auto_tail": True}})
        loaded = read_config(str(path))
        if loaded != expected or not auto_tail(loaded):
            return [f"a valid file must resolve through the same loader and toggles: {loaded!r}"]
        path.write_text("[event_log]\nretention_days = false", encoding="utf-8")
        expected = load_config({"event_log": {"retention_days": False}})
        if read_config(str(path)) != expected:
            return ["a valid TOML table with an invalid field must preserve the loader's exact Fault"]

        path.write_bytes(b"[otel\n")
        malformed = read_config(str(path))
        path.write_bytes(b"\xff")
        encoding = read_config(str(path))
        unreadable = read_config(str(root))
        failures = []
        for file, answer in ((path, malformed), (path, encoding), (root, unreadable)):
            if not is_fault(answer) or answer["code"] != "invalid_config" or answer["category"] != "client":
                failures.append(f"{file}: expected bare invalid_config, got {answer!r}")
                continue
            detail = answer["detail"]
            if set(detail) != {"path", "file", "reason"} or detail["path"] != "$" or detail["file"] != str(file) or not detail["reason"]:
                failures.append(f"{file}: expected root Fault with filename and reason, got {answer!r}")
            if str(file) not in answer["message"] or detail["reason"] not in answer["message"]:
                failures.append(f"{file}: expected message to identify the file and failure, got {answer!r}")
        return failures
