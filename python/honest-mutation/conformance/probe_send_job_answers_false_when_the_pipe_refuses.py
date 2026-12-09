# scenario: send_job answers false when the pipe refuses the task
# inherits: hd=python/honest-mutation/honest-mutation.hd::send_job -> feature=specs/features/honest-mutation.feature::send_job answers false when the pipe refuses the task -> test=python/honest-mutation/conformance/probe_send_job_answers_false_when_the_pipe_refuses.py::probe_send_job_answers_false_when_the_pipe_refuses
"""send_job answers false when the pipe refuses the task."""

import multiprocessing

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

JOB = {"position": 3, "fqmn": "honest_x.a", "path": "honest-x/src/honest_x/a.py", "source": "x = 3\n"}


def probe_send_job_answers_false_when_the_pipe_refuses():
    bad = []
    receiving, sending = multiprocessing.Pipe(duplex=False)
    check(bad, "open pipe", unit.send_job({"tasks": sending}, JOB), True)
    check(bad, "the task arrived", receiving.recv(), JOB)
    check(bad, "nothing else was sent", receiving.poll(), False)
    refusing_receiver, refusing_sender = multiprocessing.Pipe(duplex=False)
    refusing_sender.close()
    check(bad, "closed pipe", unit.send_job({"tasks": refusing_sender}, JOB), False)
    check(bad, "nothing arrived at the closed one", refusing_receiver.poll(), True)
    receiving.close()
    refusing_receiver.close()
    return bad
