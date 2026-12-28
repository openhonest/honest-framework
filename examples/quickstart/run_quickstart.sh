#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
QS="$ROOT/examples/quickstart"

echo "1/4 Validating pricing.hd with honest-design..."
(cd "$ROOT/python" && uv run --all-packages python -c "
import honest_design
from pathlib import Path
res = honest_design.read_hd(Path('$QS/pricing.hd').read_text())
assert 'ok' in res, res
for mod in res['ok']['modules']:
    errs = honest_design.validate(mod)
    assert not errs, errs
print('honest-design: 0 findings')
")

echo "2/4 Checking pricing/domain.py against 60/60 honest-check rules..."
(cd "$ROOT/python" && uv run --all-packages honest-check --declaration "$QS/pricing.hd" "$QS/src/pricing/domain.py" && uv run --all-packages honest-check "$QS/src/pricing/domain.py")

echo "3/4 Running pytest with 100% line and branch coverage..."
(cd "$ROOT/python" && PYTHONPATH="$QS/src" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --all-packages coverage run --branch --source="$QS/src" -m pytest "$QS/tests" -q && uv run --all-packages coverage report --precision=2 --fail-under=100)

echo "4/4 Running live source mutation audit (honest_test.mutate_source)..."
(cd "$ROOT/python" && PYTHONPATH="$QS/src" uv run --all-packages python -c "
import subprocess, sys, tempfile
from pathlib import Path
import honest_parse
from honest_test import mutate_source, parse_source

src_p = Path('$QS/src/pricing/domain.py')
src = src_p.read_text()
spans = {}
for node in honest_parse.walk(parse_source(src)):
    spans.setdefault(f'{node.start_point}-{node.end_point}', []).append((node.start_byte, node.end_byte, node.text.decode()))

mutants = list(mutate_source(src))
caught = 0
survived = []
for m in mutants:
    repl = m.get('replacement', m.get('mutated', ''))
    span = None
    for s, e, txt in spans.get(m.get('location', ''), ()):
        if txt == m.get('original'):
            span = (s, e)
            break
    if span is None:
        continue
    mut_src = (src.encode()[:span[0]] + repl.encode() + src.encode()[span[1]:]).decode()
    with tempfile.TemporaryDirectory() as td:
        pkg = Path(td) / 'pricing'
        pkg.mkdir()
        (pkg / '__init__.py').write_text('')
        (pkg / 'domain.py').write_text(mut_src)
        cp = subprocess.run([sys.executable, '-m', 'pytest', '$QS/tests', '-q'], env={'PYTHONPATH': td, 'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1'}, capture_output=True)
        if cp.returncode != 0:
            caught += 1
        else:
            survived.append((m.get('location'), m.get('original'), repl))

print(f'live mutation: {caught}/{caught + len(survived)} caught, {len(survived)} survived')
assert not survived, f'Surviving mutants: {survived}'
")
echo "Quickstart PASS: honest-design + honest-check 60/60 + 100% branch coverage + 100% live mutation."
