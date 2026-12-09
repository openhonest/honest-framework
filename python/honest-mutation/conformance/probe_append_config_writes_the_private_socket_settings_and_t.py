# scenario: append_config writes the private socket settings and the parent reserve
# inherits: hd=python/honest-mutation/honest-mutation.hd::append_config -> feature=specs/features/honest-mutation.feature::append_config writes the private socket settings and the parent reserve
"""append_config writes the private socket settings and the parent reserve."""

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


def probe_append_config_writes_the_private_socket_settings_and_t():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        for workers, most in ((7, 38), (9, 48)):
            shutil.rmtree(tmp + "/run", ignore_errors=True)
            c = cluster(tmp, programs(tmp)); os.makedirs(c["directory"] + "/data", mode=0o755)
            conf = pathlib.Path(c["directory"], "data", "postgresql.conf"); conf.write_text("first\n")
            check(bad, "true", unit.append_config(c, workers), True)
            lines = [l.replace(" ", "") for l in conf.read_text().splitlines() if l]
            want = ["listen_addresses=''", "port=5432", f"unix_socket_directories='{c['socket']}'", "unix_socket_permissions=0700", f"max_connections={most}", "superuser_reserved_connections=3",
                    "log_statement='none'", "log_min_error_statement='panic'", "log_min_duration_statement=-1", "log_min_duration_sample=-1", "log_transaction_sample_rate=0"]
            check(bad, f"{workers} workers", [lines[0], lines[1:]], ["first", want])
            check(bad, "data mode", mode(c["directory"] + "/data"), 0o700)
        conf.unlink(); conf.mkdir()
        check(bad, "unwritable", unit.append_config(c, 7), False)
    return bad
