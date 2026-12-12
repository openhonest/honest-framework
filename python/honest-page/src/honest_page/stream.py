# Page's mounting adapter for the host-composed Alerts stream.

from fastapi import Request
from fastapi.responses import Response

from honest_page.hook import _REGISTERED_SOURCES
# inherits: hd=python/honest-page/honest-page.hd::alert_stream -> feature=python/honest-page/features/honest-page.feature::alert_stream delegates delivery using the incoming request and current registrations -> test=python/honest-page/conformance/laws_hp.py::_law_alert_stream_delegates_to_host
# hd: alert_stream
async def alert_stream(request: Request):
    return await deliver_alert_stream(request, request.app.state.alerts_stream)


# inherits: hd=python/honest-page/honest-page.hd::deliver_alert_stream -> feature=python/honest-page/features/honest-page.feature::deliver_alert_stream hands a request and a snapshot to the Alerts door -> test=python/honest-page/conformance/laws_hp.py::_law_alert_stream_delegates_to_host
# hd: deliver_alert_stream
async def deliver_alert_stream(request, door):
    match door:
        case None:
            return Response(status_code=204)
        case _:
            registrations = tuple(dict(entry) for entry in _REGISTERED_SOURCES)
            return await door(request, registrations)
# inherits: hd=python/honest-page/honest-page.hd::mount_alert_stream -> feature=python/honest-page/features/honest-page.feature::mount_alert_stream installs the declared Alerts stream route -> test=python/honest-page/conformance/laws_hp.py::_law_alert_stream_delegates_to_host
# hd: mount_alert_stream
def mount_alert_stream(app, stream_door):
    """Bind the host door to the stream route the Page installer mounted."""
    app.state.alerts_stream = stream_door
    return app


# inherits: hd=python/honest-page/honest-page.hd::alert_reply -> feature=specs/features/honest-page.feature::alert_reply delegates a reply request through the host Alerts door -> test=python/honest-page/conformance/laws_hp.py::_law_classified_intake_and_reply
# hd: alert_reply
async def alert_reply(request: Request):
    return await deliver_alert_reply(request, request.app.state.alerts_reply)


# inherits: hd=python/honest-page/honest-page.hd::deliver_alert_reply -> feature=specs/features/honest-page.feature::deliver_alert_reply handles the availability of the host reply door -> test=python/honest-page/conformance/laws_hp.py::_law_classified_intake_and_reply
# hd: deliver_alert_reply
async def deliver_alert_reply(request, configured_door):
    match configured_door:
        case None:
            return Response(status_code=503)
        case door:
            return await door(request)
