# scenario: CLI HC-R001 preserves ownership and resolves only linked cross-file edges
# inherits: hd=python/honest-check/honest-check-command.hd::_whole_program -> feature=specs/features/honest-check.feature::CLI HC-R001 preserves ownership and resolves only linked cross-file edges
"""Normal command path for attribution, module collisions, and linked dispatch."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check.orchestrate import run_check


def probe_cli_owned_roles():
    failures = []

    def check(label, files, sources, expected):
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            for name, source in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source, encoding="utf-8")
            stdout = StringIO()
            with redirect_stdout(stdout):
                run_check([str(root / source) for source in sources])
            actual = [
                line.removeprefix(f"{root}/").split(":", 1)[0]
                for line in stdout.getvalue().splitlines()
                if ": error HC-R001" in line
            ]
        if actual != expected:
            failures.append(f"{label}: expected {expected!r}, got {actual!r}")

    root = "@helper\ndef live(): return 1\n"
    check("disconnected owner", {
        "left/root.py": root, "right/work.py": "def spare(): return 2\n",
    }, ("left/root.py", "right/work.py"), [])
    check("duplicate function", {
        "left/root.py": root,
        "right/root.py": "@helper\ndef seed(): return 2\n",
        "right/work.py": "def live(): return 3\n",
    }, ("left/root.py", "right/root.py", "right/work.py"), ["right/work.py"])

    dispatch = root + 'routes = {"live": live}\n@helper\ndef serve(): return routes["live"]()\n'
    other = '@helper\ndef seed(): return 2\ndef spare(): return 3\nroutes = {"spare": spare}\n'
    check("duplicate table", {
        "left/root.py": dispatch, "right/work.py": other,
    }, ("left/root.py", "right/work.py"), ["right/work.py"])

    handler = 'def receiver(): return 3\nhandlers = {"x": receiver}\nbroken =\n'
    adopted = "@helper\ndef anchor(): return 0\n"
    for label, prefix, expected in (
        ("aliased recovered dispatch", "from right.routes import handlers as queue\n", []),
        ("unlinked recovered dispatch", "", ["right/routes.py"]),
    ):
        check(label, {
            "left/__init__.py": "", "right/__init__.py": "",
            "left/door.py": prefix + '@helper\ndef serve(): return queue["x"]()\n',
            "right/routes.py": handler.replace("handlers", "queue") if not prefix else handler,
            "right/anchor.py": adopted,
        }, ("left/door.py", "right/routes.py", "right/anchor.py"), expected)

    check("parameter shadows imported dispatch", {
        "left/__init__.py": "", "right/__init__.py": "",
        "left/door.py": (
            "from right.routes import handlers as queue\n"
            '@helper\ndef serve(queue): return queue["x"]()\n'
        ),
        "right/routes.py": handler,
        "right/anchor.py": adopted,
    }, ("left/door.py", "right/routes.py", "right/anchor.py"), ["right/routes.py"])

    base = "python/honest-demo"
    primary = base + "/src/honest_demo/primary.py"
    sibling = base + "/src/honest_demo/sibling.py"
    check("sibling and base roots", {
        base + "/honest-demo.hd": "module honest-demo\n  layer correctness\n  fn primary : () -> int\n",
        base + "/honest-demo-sibling.hd": (
            f"# Ownership: this declaration owns {sibling}\n"
            "module honest-demo-sibling\n  layer correctness\n  fn sibling : () -> int\n"
        ),
        primary: "def primary(): return 1\ndef stray(): return 2\n",
        sibling: "def sibling(): return 1\ndef primary(): return 2\n",
    }, (primary, sibling), [primary, sibling])
    return failures
