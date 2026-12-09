# scenario: send_message sends the message dict
# inherits: hd=python/honest-mutation/honest-mutation.hd::send_message -> feature=specs/features/honest-mutation.feature::send_message sends the message dict
"""send_message sends the message dict."""

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


import multiprocessing

from _support import canonical
from honest_mutation.run import send_message

_MESSAGE = {"ending": "os_error", "errno": 28, "reason": "no space", "law": None}


def probe_send_message_dict():
    bad = canonical()
    receiving, sending = multiprocessing.Pipe(False)
    check(bad, "answer", send_message(sending, dict(_MESSAGE)), None)
    if not receiving.poll(5):
        return bad + ["nothing was sent"]
    got = receiving.recv()
    check(bad, "plain dict", type(got).__name__, "dict")
    check(bad, "received", got, _MESSAGE)
    return bad
