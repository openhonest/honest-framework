# scenario: event_timestamp
"""honest-observe generative law for event_timestamp: it pulls the current wall-clock time as an
ISO-8601 microsecond UTC string, the event's timestamp (specs/features/honest-observe.feature, subject
event_timestamp; emit.py note "ISO-8601 microsecond UTC string"). This law pins the FORMAT of that
string against the REAL event_timestamp() output -- no mocks, no clock substitution. It drives the real
reader and asserts on what it returns:

  - the returned string ends with the UTC marker "Z";
  - it matches the ISO-8601 microsecond pattern YYYY-MM-DDTHH:MM:SS.ffffff then Z, carrying six
    fractional (microsecond) digits;
  - with the Z stripped it parses via datetime.fromisoformat to an aware UTC instant that lands within a
    small window of a clock read taken around the call, so it really is the current wall-clock time.

These are the two constant_replace survivors on emit.py: blanking the strftime format
"%Y-%m-%dT%H:%M:%S.%f" to "" yields "" + "Z" == "Z", which has no digits and fails the pattern and the
microsecond check and the parse; blanking the UTC marker "Z" to "" drops the trailing "Z" and fails the
endswith / pattern checks.
"""

import datetime
import re

from honest_observe.emit import event_timestamp

# ISO-8601 microsecond UTC: four-digit year, two each month/day, T, HH:MM:SS, dot, exactly six
# fractional digits, then the literal UTC marker Z. Six digits is microsecond precision.
_ISO_MICRO_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z$")


def _law_event_timestamp_ends_with_utc_marker():
    """The returned string ends with the UTC marker "Z" -- blanking the "Z" constant drops it."""
    bad = []
    ts = event_timestamp()
    if not isinstance(ts, str):
        bad.append(f"event_timestamp must return a str, got {type(ts).__name__}: {ts!r}")
        return bad
    if not ts.endswith("Z"):
        bad.append(f"event_timestamp must end with the UTC marker 'Z': {ts!r}")
    return bad


def _law_event_timestamp_iso_microsecond_pattern():
    """The string matches ^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}\\.\\d{6}Z$ and so carries six
    fractional (microsecond) digits -- blanking the strftime format yields just 'Z', which has no digits
    and fails the pattern; dropping the microseconds fails the six-digit fractional group."""
    bad = []
    ts = event_timestamp()
    if not isinstance(ts, str):
        bad.append(f"event_timestamp must return a str, got {type(ts).__name__}: {ts!r}")
        return bad
    if not _ISO_MICRO_UTC.match(ts):
        bad.append(
            f"event_timestamp must match ISO-8601 microsecond UTC YYYY-MM-DDTHH:MM:SS.ffffffZ: {ts!r}"
        )
        return bad
    # Six fractional digits == microsecond precision, pinned explicitly off the matched string.
    frac = ts.split(".", 1)[1].rstrip("Z")
    if len(frac) != 6:
        bad.append(f"event_timestamp must carry six fractional (microsecond) digits: {frac!r} in {ts!r}")
    return bad


def _law_event_timestamp_is_current_wall_clock_utc():
    """With the Z stripped it parses (datetime.fromisoformat) to an aware UTC instant within a small
    window of a clock read taken around the call, so it is the CURRENT wall-clock time, not a fixed or
    empty string -- blanking the format yields 'Z', which strips to '' and will not parse at all."""
    bad = []
    before = datetime.datetime.now(datetime.timezone.utc)
    ts = event_timestamp()
    after = datetime.datetime.now(datetime.timezone.utc)

    if not isinstance(ts, str) or not ts.endswith("Z"):
        bad.append(f"event_timestamp must be a str ending in 'Z' to carry a UTC instant: {ts!r}")
        return bad

    body = ts[:-1]  # strip the UTC marker; fromisoformat parses the naive microsecond datetime.
    try:
        parsed = datetime.datetime.fromisoformat(body)
    except ValueError as exc:
        bad.append(f"event_timestamp body must parse as an ISO-8601 microsecond datetime: {body!r} ({exc})")
        return bad

    parsed_utc = parsed.replace(tzinfo=datetime.timezone.utc)
    # A generous window: the instant must sit between the two clock reads bracketing the call,
    # with a few seconds of slack either side for scheduling. A fixed/empty string cannot land here.
    slack = datetime.timedelta(seconds=5)
    if not (before - slack <= parsed_utc <= after + slack):
        bad.append(
            f"event_timestamp must be the current wall-clock time: parsed {parsed_utc.isoformat()} "
            f"not within [{(before - slack).isoformat()}, {(after + slack).isoformat()}] ({ts!r})"
        )
    return bad


_LAWS = {
    "event_timestamp_ends_with_utc_marker": _law_event_timestamp_ends_with_utc_marker,
    "event_timestamp_iso_microsecond_pattern": _law_event_timestamp_iso_microsecond_pattern,
    "event_timestamp_is_current_wall_clock_utc": _law_event_timestamp_is_current_wall_clock_utc,
}


def run(_suite_path=None):
    failed = {}
    for name, law in _LAWS.items():
        try:
            msgs = law()
        except Exception as exc:
            msgs = [f"law raised {type(exc).__name__}: {exc}"]
        if msgs:
            failed[name] = msgs
    passed = len(_LAWS) - len(failed)
    for name, msgs in failed.items():
        print(f"FAIL HO-law [{name}]: {msgs}")
    print(f"event_timestamp laws: {passed} passed, {len(failed)} failed, {len(_LAWS)} total")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(run())
