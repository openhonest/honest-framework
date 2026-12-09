# scenario: write_owner_record puts the record in place through a draft
# inherits: hd=python/honest-mutation/honest-mutation.hd::write_owner_record -> feature=specs/features/honest-mutation.feature::write_owner_record puts the record in place through a draft
"""write_owner_record puts the record in place through a draft."""

import json, os, pathlib, shutil, stat, subprocess, sys, tempfile, time
import honest_mutation.run as unit

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

ADMIN_PW, JOB_PW = "ad" * 16, "5e" * 16
STAND_IN = r"""#!@PY@
import json, os, pathlib, subprocess, sys, time
here = pathlib.Path(__file__).resolve().parent
plan = json.loads((here / "plan.json").read_text())
stdin = sys.stdin.read() if pathlib.Path(__file__).name == "psql" else ""
mask = os.umask(0); os.umask(mask)
with open(here / "log", "a") as log:
    log.write(json.dumps({"name": pathlib.Path(__file__).name, "argv": sys.argv[1:], "stdin": stdin, "umask": mask, "own_session": os.getsid(0) == os.getpid(),
                          "pg": {k: v for k, v in os.environ.items() if k.startswith("PG")}, "marker": os.environ.get("PROBE_MARKER")}) + "\n")
if plan["do"] == "hang":
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(200)"])
    (here / "pids").write_text(f"{os.getpid()} {child.pid}")
    time.sleep(200)
sys.exit(plan["do"])
"""
def programs(tmp, do=0, names=("initdb", "pg_ctl", "psql")):
    directory = pathlib.Path(tmp, "bin"); directory.mkdir(exist_ok=True)
    for name in names:
        (directory / name).write_text(STAND_IN.replace("@PY@", sys.executable)); (directory / name).chmod(0o700)
    (directory / "plan.json").write_text(json.dumps({"do": do})); (directory / "log").write_text("")
    return directory
def rows(binaries):
    return [json.loads(line) for line in (binaries / "log").read_text().splitlines()]
def cluster(tmp, binaries):
    directory = pathlib.Path(tmp, "run")
    return {"directory": str(directory), "socket": str(directory / "s"), "binaries": str(binaries), "admin_password": ADMIN_PW, "connections_per_job": 5}
def fixture(c):
    return {"database": "job_x_db", "role": "job_x_role", "directory": c["directory"] + "/job-89abcdef", "target": f"host={c['socket']} port=5432 user=job_x_role dbname=job_x_db password={JOB_PW}"}
def mode(path):
    return stat.S_IMODE(os.lstat(path).st_mode)
def alive(pid):
    return subprocess.run(["/bin/ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()[:1] not in ("", "Z")
def hung(bad, binaries, call, bound):
    began = time.monotonic()
    answer = call()
    took = time.monotonic() - began
    check(bad, "answer at the bound", answer, False if not isinstance(answer, type(None)) else None)
    check(bad, f"ends near {bound}s", bound - 1 <= took <= bound + 8, True)
    pids = [int(p) for p in (binaries / "pids").read_text().split()]
    time.sleep(0.5)
    check(bad, "process group gone", [alive(p) for p in pids], [False, False])


def probe_write_owner_record_puts_the_record_in_place_through_a_draft():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        c = cluster(tmp, programs(tmp))
        old = os.umask(0o277)
        try:
            ok = unit.write_owner_record(c, 42, "Mon Jan 1")
        finally:
            os.umask(old)
        record = pathlib.Path(c["directory"] + ".owner")
        check(bad, "written", [ok, mode(record), pathlib.Path(str(record) + ".tmp").exists()], [True, 0o600, False])
        check(bad, "content", json.loads(record.read_text()), {"pid": 42, "started": "Mon Jan 1", "directory": c["directory"]})
        check(bad, "no secret", ADMIN_PW in record.read_text(), False)
    return bad
