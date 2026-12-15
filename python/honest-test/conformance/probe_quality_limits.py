"""Check reported test quality thresholds with parsed and runnable Python."""
from contextlib import chdir, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from _cleanup_control import run_suite
from honest_test.analyze import parse_source


def probe_quality_report():
    with TemporaryDirectory() as directory, chdir(directory):
        Path("examples.py").write_text(
            "def given(handler): return handler\n"
            "@given\n"
            "def sample():\n    pass\n    pass\n"
            "def test_example():\n    Mock()\n",
            encoding="utf-8",
        )
        Path("honest-test.toml").write_text(
            "[rules.HC-P008]\nmax_lines = 1\n[rules.HC-P012]\nmax_mocks = 0\n", encoding="utf-8",
        )
        with redirect_stdout(StringIO()) as output:
            report = run_suite(directory)
        assert report["warnings"] == 2 and report["failures"] == 0, report
        assert report["findings"] == [
            {"kind": "warning", "code": "HC-P008", "location": "examples.py:3:1",
             "message": "sample has 2 body lines (limit 1)"},
            {"kind": "warning", "code": "HC-P012", "location": "examples.py:6:1",
             "message": "test_example has 1 test double (limit 0)"},
        ]
        assert "HC-P008 (examples.py:3:1)" in output.getvalue()
        assert "HC-P012 (examples.py:6:1)" in output.getvalue()
        Path("honest-test.toml").write_text("[rules.HC-P012]\nmax_mocks = -1\n", encoding="utf-8")
        assert run_suite(directory)["code"] == "invalid_test_limits"

        Path("honest-test.toml").unlink()
        Path("examples.py").write_text(
            "def given(handler): return handler\n"
            "@given\ndef at_limit():\n" + "    pass\n" * 10
            + "@given\ndef over_limit():\n" + "    pass\n" * 11
            + "def test_at_limit(): Mock(); MagicMock()\n"
            + "def test_over_limit(): Mock(); double(); jest.fn()\n",
            encoding="utf-8",
        )
        with redirect_stdout(StringIO()):
            defaults = run_suite(directory)
        assert defaults["warnings"] == 2 and defaults["failures"] == 0
        assert [finding["message"] for finding in defaults["findings"]] == [
            "over_limit has 11 body lines (limit 10)",
            "test_over_limit has 3 test doubles (limit 2)",
        ]


def probe_quality_limits():
    from honest_test.quality import _quality_findings, _quality_limits

    assert _quality_limits({}, 10, 2) == [10, 2]
    assert _quality_limits({"HC-P012": {"max_mocks": 4}}, 10, 2) == [10, 4]
    assert _quality_limits(False, 10, 2) == {
        "is_err": True, "code": "invalid_test_limits", "category": "server", "detail": {}, "results": [],
        "message": "Use a TOML table for rules.",
    }
    for invalid in (False, {"max_lines": True}, {"max_lines": -1}, {"max_lines": 0.5}):
        problem = _quality_limits({"HC-P008": invalid}, 10, 2)
        assert problem == {
            "is_err": True, "code": "invalid_test_limits", "category": "server", "detail": {}, "results": [],
            "message": "Set [rules.HC-P008] max_lines to a nonnegative integer.",
        }

    def inspect(source, lines=10, mocks=2):
        return _quality_findings(parse_source(source), "cases.py", lines, mocks)

    step = "@bdd.given('a value')\ndef example():\n" + "    pass\n" * 10
    assert inspect(step) == []
    assert inspect(step + "    pass\n") == [
        {"kind": "warning", "code": "HC-P008", "location": "cases.py:2:1",
         "message": "example has 11 body lines (limit 10)"},
    ]
    for decorator in ("when", "then", "step"):
        assert inspect(f"@{decorator}('x')\nasync def action():\n    pass\n    pass\n", lines=1)[0]["code"] == "HC-P008"
    handler = "def action():\n    pass\n    pass\n"
    assert inspect(handler + "register_step(r, k, p, action)\n", lines=1)[0]["code"] == "HC-P008"
    assert inspect(handler + "register_step(r, k, p, handler=action)\n", lines=1)[0]["code"] == "HC-P008"
    assert inspect(handler + "register_step(r, 'when', pattern=action, handler=other)\n", lines=1) == []
    assert inspect(handler + "other(r, k, p, action)\n", lines=1) == []
    test = "def test_two():\n    Mock()\n    mock.MagicMock()\n"
    assert inspect(test) == []
    for call in ("patch", "patch.object", "patch.dict", "patch.multiple", "unittest.mock.patch", "jest.fn", "sinon.stub", "double"):
        assert inspect(test + f"    {call}()\n") == [
            {"kind": "warning", "code": "HC-P012", "location": "cases.py:1:1",
             "message": "test_two has 3 test doubles (limit 2)"},
        ]
    assert inspect(test + "    # Mock()\n    'double()'\n    def helper(): patch()\n    fake.stub()\n") == []
    assert inspect("@patch('x')\ndef test_method():\n    Mock()\n    double()\n")[0]["code"] == "HC-P012"
    assert inspect("@ordinary\ndef helper():\n    Mock()\n    double()\n", 1, 0) == []
    assert inspect(test + "    @patch('x')\n    def inner(): pass\n") == []
    assert inspect(test + "    class Helper:\n        value = Mock()\n") == []
    assert inspect(test + "    make = lambda: MagicMock()\n") == []
    assert inspect(test, mocks=3) == []
    assert inspect("class Suite:\n    def test_method(self):\n        mock.patch.dict()\n", mocks=0) == [
        {"kind": "warning", "code": "HC-P012", "location": "cases.py:2:5",
         "message": "test_method has 1 test double (limit 0)"},
    ]


def run():
    probe_quality_report()
    probe_quality_limits()
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
