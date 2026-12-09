# scenario: run_job_statement writes only the statement its word selects
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_job_statement -> feature=specs/features/honest-mutation.feature::run_job_statement writes only the statement its word selects
"""run_job_statement writes only the statement its word selects."""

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


def probe_run_job_statement_writes_only_the_statement_its_word_selec():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(PGOPTIONS="-c log_min_error_statement=error", PGSERVICE="elsewhere", PGHOSTADDR="192.0.2.1", PGPASSWORD="inherited", PROBE_MARKER="m")
        b = programs(tmp); c = cluster(tmp, b)
        head = ["-X", "-q", "-w", "-v", "ON_ERROR_STOP=1", "-h", c["socket"], "-p", "5432", "-U", "postgres", "-d"]
        def environment(row, label):
            check(bad, f"{label} only PGPASSWORD of the PG names", sorted(row["pg"]), ["PGPASSWORD"])
            check(bad, f"{label} the superuser password", row["pg"].get("PGPASSWORD") == ADMIN_PW, True)
            check(bad, f"{label} no password in argv", ADMIN_PW in json.dumps(row["argv"]) or JOB_PW in json.dumps(row["argv"]), False)
            check(bad, f"{label} session umask inherited", [row["own_session"], row["umask"], row["marker"]], [True, 0o077, "m"])

        f = fixture(c); r, d = f["role"], f["database"]
        want = {"create_role": f"CREATE ROLE {r} LOGIN PASSWORD '{JOB_PW}' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 5",
                "create_database": f"CREATE DATABASE {d} CONNECTION LIMIT 0", "revoke_connect": f"REVOKE CONNECT ON DATABASE {d} FROM PUBLIC",
                "grant_connect": f"GRANT CONNECT, CREATE ON DATABASE {d} TO {r}", "own_schema": f"ALTER SCHEMA public OWNER TO {r}",
                "open_database": f"ALTER DATABASE {d} CONNECTION LIMIT -1", "drop_database": f"DROP DATABASE {d} WITH (FORCE)", "drop_role": f"DROP ROLE {r}"}
        for word, text in want.items():
            programs(tmp)
            check(bad, f"{word} true", unit.run_job_statement(c, f, word, JOB_PW if word == "create_role" else None), True)
            row = rows(b)[0]
            check(bad, f"{word} text", " ".join(row["stdin"].split()).rstrip(";") == text, True)
            check(bad, f"{word} database", row["argv"], head + [d if word == "own_schema" else "postgres", "-f", "-"])
            environment(row, word)
    return bad
