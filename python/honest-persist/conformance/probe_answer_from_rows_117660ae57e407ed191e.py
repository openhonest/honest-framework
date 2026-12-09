# scenario: answer_from_rows returns the largest numeric result
# inherits: hd=python/honest-persist/honest-persist.hd::answer_from_rows -> feature=specs/features/honest-persist.feature::answer_from_rows returns the largest numeric result
from honest_persist import answer_from_rows


def probe_persist_largest_result():
    try:
        observed = answer_from_rows({"table": "widgets"}, [{"maximum": 7.5}],
                                    {"wanted": "largest", "shaping": "dictionaries"})
        expected = 7.5
    except KeyError:
        return ['contract mismatch for largest_result']
    return [] if observed == expected else ['contract mismatch for largest_result']
