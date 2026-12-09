# scenario: condition_from_narrowing returns NoMatch for a singleton unknown operator
# inherits: hd=python/honest-persist/honest-persist.hd::condition_from_narrowing -> feature=specs/features/honest-persist.feature::condition_from_narrowing returns NoMatch for a singleton unknown operator
from honest_persist import condition_from_narrowing


def probe_singleton_unknown_operator():
    narrowing = {"or": [{"id": {"unknown_op": 1}}]}
    expected = {
        "table": "operators",
        "looked_for": ["unknown_op"],
        "rows": ["between", "contains", "endswith", "eq", "gt", "gte", "in",
                 "is_not_null", "is_null", "like", "lt", "lte", "ne", "not_in", "startswith"],
        "reason": "no_row_for_the_key",
        "detail": "{'unknown_op': 1}",
    }
    try:
        result = condition_from_narrowing(narrowing)
    except IndexError:
        return ['a singleton unknown operator must return NoMatch without raising']
    return [] if result == expected else ['a singleton unknown operator must return NoMatch without raising']
