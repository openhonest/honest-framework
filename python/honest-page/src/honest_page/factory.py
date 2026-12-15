# The composition root (honest-page-architecture.md §10.4): the application factory FastAPI runs.
#
# create_app is the one point a host calls. It hands off to build_app, which pulls the shipped bundle,
# declares the route map as data, lays out the assembly, and installs it. The pieces stay separable and
# declared: read_bundle resolves the bundled paths, route_table returns the route map as module-level
# data a tool reads by parsing, and assembly packs the mount plan. mount_application applies the
# prepared routes in FastAPI. The install entry accepts an assembly plan directly. A host
# serves the returned instance with any ASGI server.
#

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from honest_type import maybe, predicate, vocabulary

from honest_page.request import index, intake, search
from honest_page.stream import alert_reply, alert_stream, mount_alert_stream
_HERE = Path(__file__).parent

ROUTES = [
    {"method": "GET", "path": "/", "chain": "index"},
    {"method": "GET", "path": "/search", "chain": "search"},
    {"method": "GET", "path": "/api/alerts/stream", "chain": "alert_stream"},
    {"method": "POST", "path": "/api/alerts/{message_id}/reply", "chain": "alert_reply"},
]

_HANDLERS = {
    "index": (index, HTMLResponse),
    "search": (search, HTMLResponse),
    "alert_stream": (alert_stream, Response),
    "alert_reply": (alert_reply, Response),
}

_SEARCH_INTAKE = {
    "vocabulary": vocabulary({"term": predicate(lambda value: value.replace(" ", "").isalnum())}),
    "binding": {"term": maybe("search")},
}
_REFERENCE_INTAKE = {
    ("GET", "/search"): _SEARCH_INTAKE,
    ("POST", "/search"): _SEARCH_INTAKE,
}
# inherits: hd=python/honest-page/honest-page.hd::read_bundle -> feature=python/honest-page/features/honest-page.feature::read_bundle pulls the bundled template and static directories -> test=python/honest-page/conformance/laws_hp.py::_law_application_factory
# hd: read_bundle
def read_bundle():
    # Resolve the paths of the template and static directories shipped with the package (§10.4).
    return {
        "template_dir": str(_HERE / "templates"),
        "static_dir": str(_HERE / "static"),
    }
# inherits: hd=python/honest-page/honest-page.hd::route_table -> feature=python/honest-page/features/honest-page.feature::route_table declares the route map as data -> test=python/honest-page/conformance/laws_hp.py::_law_application_factory
# hd: route_table
def route_table():
    """The route map as data (§9, §10.2): one entry per route, each pairing a method and path with the
    handler that path runs. Module-level data honest-check reads by parsing, never by calling the
    factory, so it resolves a path to its chain without running the application."""
    return [dict(entry) for entry in ROUTES]
# inherits: hd=python/honest-page/honest-page.hd::assembly -> feature=python/honest-page/features/honest-page.feature::assembly lays out what the factory mounts, in order -> test=python/honest-page/conformance/laws_hp.py::_law_application_factory
# hd: assembly
def assembly(bundle, routes):
    """Lay out what the factory mounts, in order (§10.4): the static directory, the template directory,
    and the route map. Pure: the bundle's directories and the route table packed into one plan."""
    return {
        "static_dir": bundle["static_dir"],
        "template_dir": bundle["template_dir"],
        "routes": routes,
    }
# inherits: hd=python/honest-page/honest-page.hd::install -> feature=python/honest-page/features/honest-page.feature::install creates the application and applies the plan -> test=python/honest-page/conformance/laws_hp.py::_law_application_factory
# hd: install
def install(plan):
    # Prepare the routes in an assembly plan and mount the application.
    return install_plan(plan)


# inherits: hd=python/honest-page/honest-page.hd::install_plan -> feature=python/honest-page/features/honest-page.feature::install_plan prepares and mounts a caller-supplied plan -> test=python/honest-page/conformance/laws_hp.py::_law_application_factory
# hd: install_plan
def install_plan(plan):
    return mount_application(plan["static_dir"], plan["template_dir"], prepare_routes(plan["routes"]))


# inherits: hd=python/honest-page/honest-page.hd::prepare_routes -> feature=python/honest-page/features/honest-page.feature::prepare_routes resolves each declared route to its handler and method list -> test=python/honest-page/conformance/laws_hp.py::_law_application_factory
# hd: prepare_routes
def prepare_routes(routes):
    prepared = []
    for entry in routes:
        handler, response_class = _HANDLERS[entry["chain"]]
        prepared.append((entry["path"], handler, [entry["method"]], response_class))
    return prepared


# inherits: hd=python/honest-page/honest-page.hd::mount_application -> feature=python/honest-page/features/honest-page.feature::mount_application installs the prepared routes on FastAPI -> test=python/honest-page/conformance/laws_hp.py::_law_application_factory
# hd: mount_application
def mount_application(static_dir, template_dir, routes):
    app = FastAPI()
    app.mount("/static", StaticFiles(directory=static_dir), name="static")
    app.state.templates = Jinja2Templates(directory=template_dir)
    app.state.intake_contracts = dict(_REFERENCE_INTAKE)
    app.state.alerts_stream = None
    app.state.alerts_reply = None
    app.middleware("http")(intake)
    for path, handler, methods, response_class in routes:
        app.add_api_route(path, handler, methods=methods, response_class=response_class)
    return app
# inherits: hd=python/honest-page/honest-page.hd::build_app -> feature=python/honest-page/features/honest-page.feature::build_app assembles the application from its parts -> test=python/honest-page/conformance/laws_hp.py::_law_application_factory
# hd: build_app
def build_app():
    """Assemble the application from its parts (§10.4): pull the bundle, declare the routes, lay out the
    assembly, and install it."""
    bundle = read_bundle()
    routes = route_table()
    plan = assembly(bundle, routes)
    return mount_application(plan["static_dir"], plan["template_dir"], prepare_routes(plan["routes"]))
# inherits: hd=python/honest-page/honest-page.hd::create_app -> feature=python/honest-page/features/honest-page.feature::create_app is the composition root the host calls -> test=python/honest-page/conformance/laws_hp.py::_law_alert_stream_delegates_to_host
# hd: create_app
def create_app(*, stream_door=None, reply_door=None, intake_contracts=None):
    """The composition root the host calls (§10.4): hand off to build_app and return the application the
    ASGI server runs. `from honest_page import create_app; app = create_app()`."""
    app = mount_alert_stream(build_app(), stream_door)
    app.state.alerts_reply = reply_door
    match intake_contracts:
        case None:
            return app
        case _:
            app.state.intake_contracts.update(intake_contracts)
            return app
