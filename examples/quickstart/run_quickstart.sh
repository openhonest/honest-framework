#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
QS="$ROOT/examples/quickstart"
PY_RUN=(uv run --python 3.13 --all-packages)

echo "1/5 Validating pricing.hd with honest-design..."
(cd "$ROOT/python" && "${PY_RUN[@]}" python -c "
import honest_design
from pathlib import Path
res = honest_design.read_hd(Path('$QS/pricing.hd').read_text())
assert 'ok' in res, res
for mod in res['ok']['modules']:
    errs = honest_design.validate(mod)
    assert not errs, errs
print('honest-design: 0 findings')
")

echo "2/5 Checking pricing Python modules against 60/60 honest-check rules..."
(cd "$ROOT/python" && \
  "${PY_RUN[@]}" honest-check --declaration "$QS/pricing.hd" "$QS/src/pricing/domain.py" "$QS/src/pricing/routes.py" && \
  "${PY_RUN[@]}" honest-check "$QS/src/pricing/domain.py" "$QS/src/pricing/routes.py")

echo "3/5 Verifying HTMX + honest-format template seams (HC-REF001, HC-REF002, HC-REF004, zero script/eval)..."
(cd "$ROOT/python" && "${PY_RUN[@]}" python -c "
import json, re, subprocess
from pathlib import Path
from honest_check.crossing import check_references

manifest = json.loads(subprocess.check_output([
    'node', '-e',
    'import(\"$ROOT/javascript/honest-format/src/manifest.js\").then(m => console.log(JSON.stringify(m.MANIFEST)))',
], text=True))
format_vocab = {
    'hf-format': manifest['formats'],
    'hf-type': manifest['inputTypes'],
    **manifest['options'],
}
paths = [
    Path('$QS/src/pricing/routes.py'),
    Path('$QS/templates/pricing.html'),
    Path('$QS/templates/quote_fragment.html'),
]
sources = [{'path': str(p), 'text': p.read_bytes()} for p in paths]
diags = check_references(sources, format_vocab)
assert not diags, diags
for tmpl in paths[1:]:
    txt = tmpl.read_text()
    assert '<script' not in txt.lower(), f'inline script in {tmpl}'
    assert 'hx-on' not in txt.lower(), f'hx-on eval in {tmpl}'
print('cross-file HTMX + honest-format seams: 0 findings')
")

echo "4/5 Running pytest with 100% line and branch coverage..."
(cd "$ROOT/python" && PYTHONPATH="$QS/src" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 "${PY_RUN[@]}" coverage run --branch --source="$QS/src" -m pytest "$QS/tests" -q && "${PY_RUN[@]}" coverage report --precision=2 --fail-under=100)

echo "5/5 Running live source mutation audit (honest_test.mutate_source)..."
(cd "$ROOT/python" && PYTHONPATH="$QS/src" "${PY_RUN[@]}" python -c "
import subprocess, sys, tempfile
from pathlib import Path
import honest_parse
from honest_test import mutate_source, parse_source

total_caught = 0
all_survived = []
for fname in ('domain.py', 'routes.py'):
    src_p = Path('$QS/src/pricing') / fname
    src = src_p.read_text()
    spans = {}
    for node in honest_parse.walk(parse_source(src)):
        spans.setdefault(f'{node.start_point}-{node.end_point}', []).append((node.start_byte, node.end_byte, node.text.decode()))
    for m in mutate_source(src):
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
            for other in ('domain.py', 'routes.py'):
                (pkg / other).write_text((Path('$QS/src/pricing') / other).read_text())
            (pkg / fname).write_text(mut_src)
            cp = subprocess.run([sys.executable, '-m', 'pytest', '$QS/tests', '-q'], env={'PYTHONPATH': td, 'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1'}, capture_output=True)
            if cp.returncode != 0:
                total_caught += 1
            else:
                all_survived.append((fname, m.get('location'), m.get('original'), repl))

print(f'live mutation: {total_caught}/{total_caught + len(all_survived)} caught, {len(all_survived)} survived')
assert not all_survived, f'Surviving mutants: {all_survived}'
")
echo "Quickstart PASS: honest-design + honest-check 60/60 + HTMX/honest-format seams + 100% branch coverage + 100% live mutation."
