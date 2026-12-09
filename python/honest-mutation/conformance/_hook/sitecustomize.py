"""The runner's audit hook. It is a check inside Python, not confinement by the operating system: it watches the
subprocess launch event and the execution of honest_mutation files, and nothing else."""
import importlib.util
import os
import shutil
import sys

_TMP, _LOG, _SRC = (os.environ.get(key) for key in ("CONFORMANCE_TMP", "CONFORMANCE_LOG", "CONFORMANCE_SRC"))
_PROGRAMS = ("initdb", "pg_ctl", "psql", "postgres")


def _note(line):
    descriptor = os.open(_LOG, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    os.write(descriptor, (line + "\n").encode())
    os.close(descriptor)


def _refuse_unless_stand_in(program, env):
    search = {True: os.environ, False: env}[env is None]
    found = shutil.which(program, path=search.get("PATH")) or program
    match os.path.realpath(found).startswith(_TMP + os.sep):
        case False:
            _note("refused " + found)
            raise RuntimeError("conformance: refused a PostgreSQL program that is not a stand-in")


def _record_foreign(name):
    match (os.sep + "honest_mutation" + os.sep in name, os.path.realpath(name).startswith((_SRC + os.sep, _TMP + os.sep))):
        case (True, False):
            _note("foreign_import " + os.path.realpath(name))


def _hook(event, args):
    match event:
        case "subprocess.Popen":
            program = os.fsdecode(args[0])
            match os.path.basename(program) in _PROGRAMS:
                case True:
                    _refuse_unless_stand_in(program, args[3])
        case "exec":
            _record_foreign(getattr(args[0], "co_filename", ""))


def _chain():
    """Run the next sitecustomize on the path too, searching only past this one, so that none is hidden and none repeats."""
    here = os.path.dirname(os.path.realpath(__file__))
    paths = list(map(lambda entry: os.path.realpath(entry or "."), sys.path))
    later = paths[[*paths, here].index(here) + 1:]
    others = filter(os.path.isfile, map(lambda entry: os.path.join(entry, "sitecustomize.py"), filter(lambda entry: entry != here, later)))
    for other in list(others)[:1]:
        spec = importlib.util.spec_from_file_location("_next_sitecustomize", other)
        spec.loader.exec_module(importlib.util.module_from_spec(spec))


match _LOG:
    case str():
        sys.addaudithook(_hook)
_chain()
