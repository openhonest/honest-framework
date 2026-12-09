# scenario: condition_from_narrowing refuses a comparison naming all fifteen known operators
# inherits: hd=python/honest-persist/honest-persist.hd::condition_from_narrowing -> feature=specs/features/honest-persist.feature::condition_from_narrowing refuses a comparison naming all fifteen known operators
from honest_persist import condition_from_narrowing


def probe_persist_all_operators():
    try:
        operators = ["between", "contains", "endswith", "eq", "gt", "gte", "in",
                     "is_not_null", "is_null", "like", "lt", "lte", "ne", "not_in", "startswith"]
        result = condition_from_narrowing({"id": dict.fromkeys(operators, 1)})
        observed = (result.get("is_err"), result.get("code"), result.get("category"), result.get("detail"))
        expected = (True, "comparison_operator_count", "refused", {"named": operators})
    except KeyError:
        return ['contract mismatch for all_operators']
    return [] if observed == expected else ['contract mismatch for all_operators']
