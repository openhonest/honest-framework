import signal

from honest_mutation.worker import SuiteAlarm, expire_suite


def probe_expire_suite_boundary():
    try:
        expire_suite(signal.SIGALRM, None)
    except SuiteAlarm as alarm:
        trace = alarm.__traceback__
        while trace.tb_next is not None:
            trace = trace.tb_next
        if trace.tb_frame.f_code is not expire_suite.__code__:
            return ["SuiteAlarm was raised off the expire_suite boundary"]
    else:
        return ["SIGALRM did not raise SuiteAlarm"]

    try:
        result = expire_suite(signal.SIGTERM, None)
    except SuiteAlarm:
        return ["an unrelated signal raised SuiteAlarm"]
    return [] if result is None else [f"unexpected handler result: {result!r}"]
