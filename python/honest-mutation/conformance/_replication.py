"""The law list and stand-in fixture of a synthetic persist module. The stand-in starts nothing, opens no socket and makes no file."""

STAND_IN_FIXTURE = """# STAND-IN, not the Persist replication fixture. Its records have the verified shape and nothing listens at them.
_ports = iter(range(1, 60000))


def preflight(server_program, search_path):
    return None


def open_primary(law, directory, server_program, search_path):
    port = next(_ports)
    return {"law": law, "directory": directory, "port": port, "address": f"http://127.0.0.1:{port}"}


def close_primary(primary):
    return True
"""
LAW_FILES = {"honest-persist/conformance/replication_laws.json": '["a_law"]',
             "honest-persist/conformance/replication_fixture.py": STAND_IN_FIXTURE}
