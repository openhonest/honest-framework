# Observe the live router and select the request's declared intake contract.

from starlette.routing import Match


# inherits: hd=python/honest-page/honest-page-routing.hd::route_inputs -> feature=specs/features/honest-page.feature::route_inputs matches the actual method and route template before dispatch -> test=python/honest-page/conformance/laws_hp.py::_law_classified_intake_and_reply
# hd: route_inputs
def route_inputs(request):
    return select_route_inputs(request)


# inherits: hd=python/honest-page/honest-page-routing.hd::select_route_inputs -> feature=python/honest-page/features/honest-page.feature::select_route_inputs chooses only the first full match -> test=python/honest-page/conformance/laws_hp.py::_law_classified_intake_and_reply
# hd: select_route_inputs
def select_route_inputs(request):
    for route in read_page_routes(request):
        match read_route_match(route, request):
            case Match.FULL, scope:
                path_params = {"path_params": {}, **scope}["path_params"]
                contracts = read_intake_contracts(request)
                route_key = (read_request_method(request), read_route_path(route))
                return path_params, contracts.get(route_key)
    return {}, None


# inherits: hd=python/honest-page/honest-page-routing.hd::read_page_routes -> feature=python/honest-page/features/honest-page.feature::read_page_routes reads the live application's routes -> test=python/honest-page/conformance/laws_hp.py::_law_classified_intake_and_reply
# hd: read_page_routes
def read_page_routes(request):
    return request.app.routes


# inherits: hd=python/honest-page/honest-page-routing.hd::read_route_match -> feature=python/honest-page/features/honest-page.feature::read_route_match reads one driver's match result -> test=python/honest-page/conformance/laws_hp.py::_law_classified_intake_and_reply
# hd: read_route_match
def read_route_match(route, request):
    return route.matches(request.scope)


# inherits: hd=python/honest-page/honest-page-routing.hd::read_intake_contracts -> feature=python/honest-page/features/honest-page.feature::read_intake_contracts reads the installed intake configuration -> test=python/honest-page/conformance/laws_hp.py::_law_classified_intake_and_reply
# hd: read_intake_contracts
def read_intake_contracts(request):
    return request.app.state.intake_contracts


# inherits: hd=python/honest-page/honest-page-routing.hd::read_request_method -> feature=python/honest-page/features/honest-page.feature::read_request_method reads the actual request method -> test=python/honest-page/conformance/laws_hp.py::_law_classified_intake_and_reply
# hd: read_request_method
def read_request_method(request):
    return request.method


# inherits: hd=python/honest-page/honest-page-routing.hd::read_route_path -> feature=python/honest-page/features/honest-page.feature::read_route_path reads the matched template path -> test=python/honest-page/conformance/laws_hp.py::_law_classified_intake_and_reply
# hd: read_route_path
def read_route_path(route):
    return route.path
