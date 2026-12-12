"""Exercise the observation protocol without running a process."""

from types import SimpleNamespace

from honest_test.io_boundary import _observe_mutation_child


def run():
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
