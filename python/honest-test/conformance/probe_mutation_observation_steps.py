"""Exercise the observation protocol without running a process."""

from types import SimpleNamespace

from honest_test.io_boundary import _check_mutation_sampling, _observe_mutation_child


def probe_sampler_timeout():
    steps = _observe_mutation_child(1024, 0.5, 4, 2.0)
    assert next(steps) == ("clock", ())
    assert steps.send(0.0) == ("registered", ())
    assert steps.send(True) == ("clock", ())
    assert steps.send(0.5) == ("rss", (1.5,))
    try:
        steps.send({"code": "sample_timeout"})
    except StopIteration as completed:
        assert completed.value == {"output": "", "completed": False}
    else:
        raise AssertionError("A timed-out sample must finish observation without another read")


def run():
    assert _check_mutation_sampling(0)["code"] == "unbounded_child"
    assert _check_mutation_sampling(1) is None
    probe_sampler_timeout()
    streams = (SimpleNamespace(data=0, fileobj=10), SimpleNamespace(data=1, fileobj=11))
    steps = _observe_mutation_child(1024, 0.5, 4, 2.0)
    exchange = (
        (None, ("clock", ())),
        (0.0, ("registered", ())),
        (True, ("clock", ())),
        (0.5, ("rss", (1.5,))),
        (None, ("exited", ())),
        (True, ("clock", ())),
        (0.5, ("events", (0.5,))),
        ([(streams[0], b"abcdef"), (streams[1], b"warn"), (streams[0], b"")], ("unregister", (10,))),
        (None, ("registered", ())),
        (False, ("exited", ())),
    )
    for response, expected in exchange:
        assert steps.send(response) == expected
    try:
        steps.send(True)
    except StopIteration as completed:
        assert completed.value == {"output": "abcdwarn", "completed": True}
    else:
        raise AssertionError("The finished child must return a final observation")
    return 0
