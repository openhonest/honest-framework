# scenario: claim_directory writes the owner record as JSON
# inherits: hd=python/honest-mutation/honest-mutation.hd::claim_directory -> feature=specs/features/honest-mutation.feature::claim_directory writes the owner record as JSON
"""claim_directory writes the owner record as JSON."""

import json, os, pathlib, signal, subprocess, sys, tempfile
import honest_mutation.run as unit
from _support import canonical

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

def ended():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    start = unit.process_start(child.pid)
    child.kill(); child.wait()
    return child.pid, start


def probe_claim_directory_writes_the_owner_record_as_json():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        unit.claim_directory(tmp, "owner.json", {"pid": 7, "start": "x"})
        check(bad, "record", json.loads(pathlib.Path(tmp, "owner.json").read_text()), {"pid": 7, "start": "x"})
        check(bad, "files", sorted(os.listdir(tmp)), ["owner.json"])
    return bad
