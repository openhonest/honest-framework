# scenario: empty_rule_config
# inherits: hd=python/honest-check/honest-check.hd::empty_rule_config -> feature=specs/features/honest-check.feature::empty_rule_config
from itertools import compress

from honest_check.context import assemble_context
from honest_check.crossing import empty_rule_config
from honest_parse import read_root_node

_CASE = {
    "language": "python",
    "source": b"pass\n",
    "path": "pkg/first.py",
    "project_config": {},
    "assembled_config": {"HC-OR003": {"min_run": 3}},
}


def probe_empty_rule_config() -> list[str]:
    """Assemble the documented default without changing the empty project map."""
    source = _CASE["source"]
    root = read_root_node(source, _CASE["language"])
    result = empty_rule_config()
    result_type = type(result)  # honest: ignore HC-P005: the scenario requires exact built-in dict identity
    failures = list(compress(
        (
            f"empty_rule_config result type: got {result_type.__name__}, expected dict",
            f"empty_rule_config result: got {result!r}, expected {_CASE['project_config']!r}",
        ),
        (result_type is not dict, result != _CASE["project_config"]),
    ))
    match failures:
        case []:
            assembled = assemble_context(root, source, _CASE["path"], result)
            config = assembled["rule_config"]
            return list(compress(
                (
                    f"assembled rule_config: got {config!r}, expected {_CASE['assembled_config']!r}",
                    f"empty_rule_config input after assembly: got {result!r}, expected {_CASE['project_config']!r}",
                ),
                (config != _CASE["assembled_config"], result != _CASE["project_config"]),
            ))
        case _:
            return failures
