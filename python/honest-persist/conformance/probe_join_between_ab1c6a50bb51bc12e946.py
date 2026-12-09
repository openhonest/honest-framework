# scenario: join_between names both tables in the missing-join fault detail
# inherits: hd=python/honest-persist/honest-persist.hd::join_between -> feature=specs/features/honest-persist.feature::join_between names both tables in the missing-join fault detail
from honest_persist import join_between


def probe_persist_no_join_detail():
    try:
        result = join_between({"table": "widgets", "columns": []}, {"table": "other", "columns": []},
                              {"each": {}, "any_of": [], "none_of": []})
        observed = (result.get("is_err"), result.get("code"), result.get("category"), result.get("detail"))
        expected = (True, "no_join", "refused", {"near": "widgets", "far": "other"})
    except KeyError:
        return ['contract mismatch for no_join_detail']
    return [] if observed == expected else ['contract mismatch for no_join_detail']
