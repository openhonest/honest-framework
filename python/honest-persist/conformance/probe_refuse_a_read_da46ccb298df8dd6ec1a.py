# scenario: refuse_a_read names the read and directs it to query_ask
# inherits: hd=python/honest-persist/honest-persist.hd::refuse_a_read -> feature=specs/features/honest-persist.feature::refuse_a_read names the read and directs it to query_ask
from honest_persist import refuse_a_read


def probe_persist_named_read():
    try:
        fault = refuse_a_read({"wanted": "all"})
        message = fault.get("message", "")
        writings = ["add", "change", "change_all", "remove", "remove_all", "replace"]
        observed = (fault.get("code"), fault.get("category"), fault.get("detail"),
                    all(part in message for part in ("`all`", "takes only writings", "query_ask")))
        expected = ("read_cannot_be_deposited", "refused", {"wanted": "all", "writings": writings}, True)
    except KeyError:
        return ['contract mismatch for named_read']
    return [] if observed == expected else ['contract mismatch for named_read']
