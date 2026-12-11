"""The HMAC signature over a toggle (section 5.2).

The signature covers flag, state, and timestamp together, so a tampered body invalidates it and a
replayed request falls outside the window. The shared secret never travels over the wire. `now` is
injected — reading the clock is boundary I/O — so verification stays a pure function the tests drive.
"""

import hashlib
import hmac


# inherits: hd=python/honest-features/honest-features.hd::build_signature -> feature=specs/features/honest-features.feature::build_signature signs a toggle with HMAC-SHA256 -> test=python/honest-features/conformance/laws_hf.py::_law_build_signature
# hd: build_signature
def build_signature(secret, flag, state, timestamp):
    """The HMAC-SHA256 hexdigest over the message '{flag}:{state}:{timestamp}' (section 5.2). Pure."""
    message = f"{flag}:{state}:{timestamp}".encode()
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


# inherits: hd=python/honest-features/honest-features.hd::verify_signature -> feature=specs/features/honest-features.feature::verify_signature rejects tampered or replayed toggles -> test=python/honest-features/conformance/laws_hf.py::_law_verify_signature
# hd: verify_signature
def verify_signature(secret, flag, state, timestamp, signature, now, window):
    """Verify a toggle signature (section 5.2): reject a timestamp outside the replay window, then
    constant-time compare against the expected signature. `now` is injected boundary time, and
    `window` is required, resolved at the boundary from config, so a caller never silently inherits
    a replay tolerance it did not choose (HC-P015). Pure."""
    outside_window = abs(now - timestamp) > window
    outcomes = {
        True: lambda: False,
        False: lambda: hmac.compare_digest(build_signature(secret, flag, state, timestamp), signature),
    }
    return outcomes[outside_window]()
