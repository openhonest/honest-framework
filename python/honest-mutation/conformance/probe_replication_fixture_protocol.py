"""Exercise the replication fixture protocol without opening a server."""

from pathlib import Path
from tempfile import TemporaryDirectory

from honest_mutation import run as unit


_FIXTURE = """
from pathlib import Path
events = []

def preflight(program, search):
    events.append(("preflight", program, search))
    return None

def open_primary(law, directory, program, search):
    events.append(("open", law, directory, program, search))
    if law == "refused":
        return {"code": "synthetic"}
    if law == "raises":
        raise RuntimeError("synthetic")
    port = {"first": 1111, "second": 2222}[law]
    return {"law": law, "address": f"http://127.0.0.1:{port}", "port": port, "directory": directory}

def close_primary(primary):
    events.append(("close", primary["law"]))
    return primary["law"] != "first"
"""


def probe_replication_fixture_protocol():
    failures = []
    with TemporaryDirectory() as temp:
        root = Path(temp)
        folder = root / "honest-demo" / "conformance"
        folder.mkdir(parents=True)
        if unit.load_fixture(temp, "demo")["fault"]["code"] != "fixture_unloadable":
            failures.append("missing fixture must be refused")
        (folder / "replication_fixture.py").write_text(_FIXTURE, encoding="utf-8")
        laws = folder / "replication_laws.json"
        laws.write_text('["second","first"]', encoding="utf-8")
        listed = unit.read_replication_laws(temp, "demo")
        if listed != ["second", "first"]:
            failures.append(f"law order changed: {listed!r}")
        laws.write_text('["first","first"]', encoding="utf-8")
        if unit.read_replication_laws(temp, "demo") is not None:
            failures.append("duplicate law was accepted")
        loaded = unit.load_fixture(temp, "demo")
        if loaded["fault"]:
            return failures + [f"synthetic fixture rejected: {loaded['fault']}"]
        fixture = loaded["fixture"]
        if unit.run_preflight(fixture, "synthetic-program", "synthetic-path") is not None:
            failures.append("preflight failed")
        if fixture.events != [("preflight", "synthetic-program", "synthetic-path")]:
            failures.append(f"preflight received wrong arguments: {fixture.events!r}")

        held = unit.open_job_primaries(fixture, ["first", "second"], temp, None, None)
        bound = unit.bind_addresses(["first", "second"], held, temp)
        expected = {"first": "http://127.0.0.1:1111", "second": "http://127.0.0.1:2222"}
        if bound != {"addresses": expected, "fault": None}:
            failures.append(f"address binding changed: {bound!r}")
        if not unit.addresses_admitted(["first", "second"], expected, fixture):
            failures.append("correct address binding was refused")
        other = {**expected, "first": "http://localhost:1111"}
        if unit.addresses_admitted(["first", "second"], other, fixture):
            failures.append("address outside the loopback contract was admitted")
        if unit.bind_addresses(["first", "second"], held, str(root / "other"))["fault"] is None:
            failures.append("primary from the wrong job directory was accepted")
        if unit.close_job_primaries(fixture, held) or fixture.events[-2:] != [("close", "first"), ("close", "second")]:
            failures.append(f"close did not report failure and drain both primaries: {fixture.events!r}")
        refused = unit.open_job_primaries(fixture, ["first", "refused", "second"], temp, None, None)
        if refused["fault"] != {"code": "synthetic"} or [row["law"] for row in refused["primaries"]] != ["first"] or fixture.events[-1][1] != "refused":
            failures.append(f"open did not stop at first refusal: {refused!r}")
        try:
            unit.open_job_primaries(fixture, ["first", "raises"], temp, None, None)
        except RuntimeError as fault:
            if str(fault) != "synthetic" or fixture.events[-1] != ("close", "first"):
                failures.append(f"raised open did not close its earlier primary: {fixture.events!r}")
        else:
            failures.append("raised open returned a verdict")
    return failures
