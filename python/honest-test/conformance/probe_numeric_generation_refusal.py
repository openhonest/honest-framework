"""Drive both public numeric refusal paths with inert Python source."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_test import mutate_source
from honest_test.analyze import parse_source, read_numeric_inventory
from probe_cli_host import _run_honest_test


def probe_numeric_generation_refusal():
    recovered = parse_source("x = 1\nif (:\n")
    if read_numeric_inventory(recovered) != {}:
        return ["Recovered source supplied numeric evidence"]
    one = read_numeric_inventory(parse_source("1\n"))
    if one != {0: {"value": 1, "replacements": ["0", "2"]}}:
        return ["A zero numeric shift must render without parentheses"]
    conditional = "value = left if eligible else right\n"
    flips = [row for row in mutate_source(conditional) if row["change_kind"] == "condition_flip"]
    if [(row["original"], row["replacement"]) for row in flips] != [("eligible", "not (eligible)")]:
        return ["The conditional expression no longer flips the exact test field"]
    original_limit = sys.get_int_max_str_digits()
    previous_env = os.environ.get("PYTHONINTMAXSTRDIGITS")
    os.environ["PYTHONINTMAXSTRDIGITS"] = "640"
    sys.set_int_max_str_digits(640)
    cases = (("numeric_decode_refused", "9" * 641), ("numeric_render_refused", "0x1" + "0" * 540))
    try:
        for cause, token in cases:
            prefix = "# café\na = 0\nx = "
            source = prefix + token + "\n"
            start = len(prefix.encode())
            end = start + len(token)
            result = mutate_source(source)
            expected = {
                "numeric_cause": cause,
                "problem": f"Python {cause} at UTF-8 bytes {start}:{end} for {token!r}",
                "remedy": "Use a numeric literal whose value and shifts the Python interpreter can convert.",
            }
            if result != expected:
                return [f"Expected exact {cause} fault, received {result!r}"]
            with TemporaryDirectory() as directory:
                root = Path(directory)
                src = root / "src"
                src.mkdir()
                (src / "inert.py").write_text(source, encoding="utf-8")
                result = _run_honest_test(src, root)
                if (result.returncode, result.stdout, result.stderr) != (
                    2, "", expected["problem"] + "\n" + expected["remedy"] + "\n",
                ) or (root / "coverage.json").exists():
                    return [f"CLI did not report {cause} before running cases: {result!r}"]
                (src / "z_malformed.py").write_text("if (:\n", encoding="utf-8")
                mixed = _run_honest_test(src, root)
                if mixed.returncode != 2 or "does not parse" not in mixed.stderr:
                    return [f"Parse fault lost precedence over {cause}: {mixed!r}"]
    finally:
        sys.set_int_max_str_digits(original_limit)
        if previous_env is None:
            os.environ.pop("PYTHONINTMAXSTRDIGITS", None)
        else:
            os.environ["PYTHONINTMAXSTRDIGITS"] = previous_env
    return []


def run():
    failures = probe_numeric_generation_refusal()
    for failure in failures:
        print(failure)
    return int(bool(failures))
