# scenario: answer_from_rows returns a page in the requested row shape
# inherits: hd=python/honest-persist/honest-persist.hd::answer_from_rows -> feature=specs/features/honest-persist.feature::answer_from_rows returns a page in the requested row shape
from honest_persist import answer_from_rows


def probe_persist_page_rows():
    try:
        rows = [{"id": 7}, {"id": 4}]
        observed = answer_from_rows({"table": "widgets"}, rows, {"wanted": "page", "shaping": "dictionaries"})
        expected = rows
    except KeyError:
        return ['contract mismatch for page_rows']
    return [] if observed == expected else ['contract mismatch for page_rows']
