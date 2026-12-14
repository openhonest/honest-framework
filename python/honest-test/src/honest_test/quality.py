# Source-level warnings for Gherkin steps and test doubles.

from honest_parse import line_col, walk
from honest_type import fault

from honest_test._gate_honesty import _finding
from honest_test._util import _choose, _read_or

_STEP_NAMES = {"given", "when", "then", "step"}
_DOUBLE_NAMES = {"Mock", "MagicMock", "patch", "double"}
_DOUBLE_METHODS = {"jest.fn", "sinon.stub", "patch.object", "patch.dict", "patch.multiple"}


# inherits: hd=python/honest-test/honest-test.hd::_step_names -> feature=python/honest-test/features/honest-test.feature::_step_names recognizes registered steps -> test=python/honest-test/conformance/probe_quality_limits.py::probe_quality_limits
# hd: _step_names
def _step_names(root):
    names = set()
    for call in filter(lambda node: node.type == "call", walk(root)):
        target = call.child_by_field_name("function").text.decode("utf-8")
        match target.rpartition(".")[2]:
            case "register_step":
                args = call.child_by_field_name("arguments").named_children
                for position, argument in enumerate(args):
                    match argument.type:
                        case "keyword_argument":
                            match argument.child_by_field_name("name").text:
                                case b"handler":
                                    names.add(argument.child_by_field_name("value").text.decode("utf-8"))
                        case "identifier":
                            match position:
                                case 3:
                                    names.add(argument.text.decode("utf-8"))
    return names


# inherits: hd=python/honest-test/honest-test.hd::_decorators -> feature=python/honest-test/features/honest-test.feature::_decorators reads decorators on a function -> test=python/honest-test/conformance/probe_quality_limits.py::probe_quality_limits
# hd: _decorators
def _decorators(function):
    return list(filter(lambda node: node.type == "decorator", function.parent.named_children))


# inherits: hd=python/honest-test/honest-test.hd::_double_count -> feature=python/honest-test/features/honest-test.feature::_double_count accepts two doubles at the standard limit -> test=python/honest-test/conformance/probe_quality_limits.py::probe_quality_limits
# hd: _double_count
def _double_count(function):
    pending = [function.child_by_field_name("body"), *_decorators(function)]
    count = 0
    while pending:
        node = pending.pop()
        match node.type:
            case "function_definition" | "decorated_definition" | "class_definition" | "lambda":
                continue
            case "call":
                name = node.child_by_field_name("function").text.decode("utf-8")
                count += name.rpartition(".")[2] in _DOUBLE_NAMES or ".".join(name.split(".")[-2:]) in _DOUBLE_METHODS
        pending.extend(node.named_children)
    return count


# inherits: hd=python/honest-test/honest-test.hd::_quality_warning -> feature=python/honest-test/features/honest-test.feature::_quality_warning names the observed count and threshold -> test=python/honest-test/conformance/probe_quality_limits.py::probe_quality_limits
# hd: _quality_warning
def _quality_warning(function, path, code, count, limit, unit):
    row, column = line_col(function)
    name = function.child_by_field_name("name").text.decode("utf-8")
    suffix = _choose(count == 1, "", "s")
    return _finding("warning", code, f"{name} has {count} {unit}{suffix} (limit {limit})", f"{path}:{row}:{column}")


# inherits: hd=python/honest-test/honest-test.hd::_quality_findings -> feature=python/honest-test/features/honest-test.feature::_quality_findings accepts exactly ten step lines -> test=python/honest-test/conformance/probe_quality_limits.py::probe_quality_limits
# hd: _quality_findings
def _quality_findings(root, path, max_lines, max_mocks):
    registered = _step_names(root)
    findings = []
    for function in filter(lambda node: node.type == "function_definition", walk(root)):
        name = function.child_by_field_name("name").text.decode("utf-8")
        decorators = (
            node.text.decode("utf-8").partition("(")[0].rpartition(".")[2].lstrip("@").lower()
            for node in _decorators(function)
        )
        match name in registered or any(map(_STEP_NAMES.__contains__, decorators)):
            case True:
                body = function.child_by_field_name("body")
                lines = body.end_point.row - body.start_point.row + 1
                match lines > max_lines:
                    case True:
                        findings.append(_quality_warning(function, path, "HC-P008", lines, max_lines, "body line"))
        match name.startswith("test_"):
            case True:
                count = _double_count(function)
                match count > max_mocks:
                    case True:
                        findings.append(_quality_warning(function, path, "HC-P012", count, max_mocks, "test double"))
    return findings


# inherits: hd=python/honest-test/honest-test.hd::_quality_limits -> feature=python/honest-test/features/honest-test.feature::_quality_limits validates the configured thresholds -> test=python/honest-test/conformance/probe_quality_limits.py::probe_quality_limits
# hd: _quality_limits
def _quality_limits(rules, line_limit, mock_limit):
    match rules:
        case dict():
            pass
        case _:
            return fault("invalid_test_limits", "Use a TOML table for rules.", "server", [], {})
    limits = []
    for rule, key, standard in (("HC-P008", "max_lines", line_limit), ("HC-P012", "max_mocks", mock_limit)):
        table = _read_or(rules, rule, {})
        match table:
            case dict():
                limit = _read_or(table, key, standard)
                match limit:
                    case bool():
                        pass
                    case int():
                        match limit >= 0:
                            case True:
                                limits.append(limit)
                                continue
        return fault("invalid_test_limits", f"Set [rules.{rule}] {key} to a nonnegative integer.", "server", [], {})
    return limits
