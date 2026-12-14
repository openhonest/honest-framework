"""The request path (honest-page-architecture.md §10): a typed request becomes a rendered page.

The pure core comes first. extract_tokens merges the three token sources into one manifest;
search_chain filters the rows the manifest asks for; page_context builds the server-side context
around a title. The orchestrators (build_manifest, run_search, build_home) each run one path and
delegate to one pure function. The doors (intake, index, search) are what the HTTP world calls: they
read the request and answer by their return. intake is the one async door — it awaits the request
body and the next handler — and index and search are plain, because constructing a template response
awaits nothing.
"""

import json
from urllib.parse import parse_qsl

from fastapi import Request
from fastapi.responses import JSONResponse
from honest_type import check_rejections, classify, fault, is_fault

from honest_page.routing import route_inputs


# §6 context defaults. Every context variable is optional: a handler may pass none of them and the
# page still renders. page_context builds the full set around the one value the caller gives, the
# title, so a handler names the title and takes the rest.
_CONTEXT_DEFAULTS = {
    "app_name": "Honest App",
    "lang": "en",
    "theme": "auto",
    "request_id": "",
}

# The rows the reference search chain filters (§10.2). The reference keeps the body a trivial demo:
# what matters is that the route map names the chain, so honest-check checks its first link against
# the fields the templates send.
_SEARCH_ROWS = ("alpha", "beta", "gamma")
_FAULT_HTTP_STATUS = {"client": 422, "server": 500}
_EMPTY_STATE = "{}"
# inherits: hd=python/honest-page/honest-page.hd::extract_tokens -> feature=python/honest-page/features/honest-page.feature::extract_tokens merges the three token sources by specificity -> test=python/honest-page/conformance/laws_hp.py::_law_intake_precedence
# hd: extract_tokens
def extract_tokens(path_params, query_params, state):
    """Merge the three token sources one request carries into one manifest (§10.3): path parameters,
    query parameters, and the `_state` domx collected from the DOM. Precedence is declared, not
    incidental: `_state` wins over query parameters, which win over path parameters, because state the
    user established in the page is more specific than anything encoded in the URL. Pure over the three
    already-extracted mappings."""
    return {**path_params, **query_params, **state}
# inherits: hd=python/honest-page/honest-page.hd::build_manifest -> feature=python/honest-page/features/honest-page.feature::build_manifest classifies a request into one manifest -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: build_manifest
def build_manifest(path_params, query_params, state):
    """Classify one request into one manifest (§10.3): hand the three sources to extract_tokens."""
    return extract_tokens(path_params, query_params, state)


# inherits: hd=python/honest-page/honest-page.hd::read_route_inputs -> feature=python/honest-page/features/honest-page.feature::read_route_inputs hands the original request to Page routing -> test=python/honest-page/conformance/laws_hp.py::_law_classified_intake_and_reply
# hd: read_route_inputs
def read_route_inputs(request):
    return route_inputs(request)


# inherits: hd=python/honest-page/honest-page.hd::classify_manifest -> feature=specs/features/honest-page.feature::classify_manifest applies a route vocabulary and binding to merged transport values -> test=python/honest-page/conformance/laws_hp.py::_law_classified_intake_and_reply
# hd: classify_manifest
def classify_manifest(merged, contract):
    match contract:
        case None:
            return merged
        case _:
            as_token = {True: lambda value: value, False: json.dumps}
            tokens = [as_token[isinstance(value, str) or value is None](value) for value in merged.values()]
            result = classify(tokens, contract["vocabulary"], contract["binding"])
            screen = {True: lambda value: value, False: check_rejections}
            return screen[is_fault(result)](result)
# inherits: hd=python/honest-page/honest-page.hd::search_chain -> feature=python/honest-page/features/honest-page.feature::search_chain filters the rows the manifest asks for -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: search_chain
def search_chain(manifest):
    """The chain the (GET, /search) route runs (§10.2): the classified manifest in, the rows out. Pure.
    The reference keeps the body trivial; the route map names it so honest-check can check this chain's
    first link against the fields the templates targeting /search send."""
    query = manifest.get("search") or ""
    return list(filter(lambda row: query in row, _SEARCH_ROWS))
# inherits: hd=python/honest-page/honest-page.hd::run_search -> feature=python/honest-page/features/honest-page.feature::run_search runs the search chain over a manifest -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: run_search
def run_search(manifest):
    """Run the search chain over a manifest (§10.2): delegate to search_chain."""
    return search_chain(manifest)
# inherits: hd=python/honest-page/honest-page.hd::page_context -> feature=python/honest-page/features/honest-page.feature::page_context builds the server-side context around a title -> test=python/honest-page/conformance/laws_hp.py::_law_context_variables_default
# hd: page_context
def page_context(page_title):
    """Build the §6 server-side context around a title: the given title among the declared defaults.
    Pure. Every variable is optional downstream, so the base template defaults each in turn, but the
    reference renders them here so the context is one place a tool reads."""
    return {**_CONTEXT_DEFAULTS, "page_title": page_title}
# inherits: hd=python/honest-page/honest-page.hd::build_home -> feature=python/honest-page/features/honest-page.feature::build_home builds the home page context -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: build_home
def build_home(page_title):
    """Build the home page context (§10.2): delegate to page_context."""
    return page_context(page_title)
# inherits: hd=python/honest-page/honest-page.hd::request_manifest -> feature=specs/features/honest-page.feature::request_manifest coordinates decoding and classification before dispatch -> test=python/honest-page/conformance/laws_hp.py::_law_classified_intake_and_reply
# hd: request_manifest
async def request_manifest(request, query):
    query_state = query.pop("_state", _EMPTY_STATE)
    try:  # honest: ignore HC-P002: transport decoding faults are returned at the HTTP seam
        decoded = json.loads(await _submitted_state(request, query_state))
    except (UnicodeDecodeError, json.JSONDecodeError):
        decoded = None
    match decoded:
        case dict() as state:
            path_params, contract = read_route_inputs(request)
            result = classify_manifest(build_manifest(path_params, query, state), contract)
            match contract is not None and is_fault(result):
                case True:
                    return result, _FAULT_HTTP_STATUS[result["category"]]
                case _:
                    return result, None
        case _:
            return fault("invalid_state", "_state must contain a JSON object", "client", [], {}), _FAULT_HTTP_STATUS["client"]


# inherits: hd=python/honest-page/honest-page.hd::intake -> feature=python/honest-page/features/honest-page.feature::intake classifies every request before it reaches a handler -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: intake
async def intake(request: Request, call_next):
    """Classify once before route dispatch and translate Faults at the HTTP boundary."""
    result, status = await request_manifest(request, dict(request.query_params))
    match status:
        case None:
            request.state.manifest = result
            response = await call_next(request)
        case _:
            response = JSONResponse(result, status_code=status)
    request_id = request.headers.get("X-Request-ID")
    match request_id:
        case None:
            pass
        case _:
            response.headers["X-Request-ID"] = request_id
    return response
# inherits: hd=python/honest-page/honest-page.hd::index -> feature=python/honest-page/features/honest-page.feature::index renders the home page -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: index
def index(request: Request):
    """The home door (§10.2): a full page. It hands the title to build_home and renders page.html,
    which extends base.html. The request goes to the template response first, and the §6 context
    follows. The template environment the factory mounted rides on the application."""
    context = build_home("Home")
    return request.app.state.templates.TemplateResponse(request, "page.html", context)
# inherits: hd=python/honest-page/honest-page.hd::search -> feature=python/honest-page/features/honest-page.feature::search renders the search fragment -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: search
def search(request: Request):
    """The search door (§10.2): a fragment. It hands the manifest intake placed on the request to
    run_search and renders search_results.html, which does not extend base.html — it carries no
    surfaces, no scripts, no manifest, only the rows that changed."""
    return deliver_search(request, request.state.manifest)
# inherits: hd=python/honest-page/honest-page.hd::_submitted_state -> feature=python/honest-page/features/honest-page.feature::_submitted_state reads the transport for the request method -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: _submitted_state
async def _submitted_state(request, query_state):
    match request.method:
        case "GET":
            return query_state
        case _:
            body = await request.body()
            fields = dict(parse_qsl(body.decode("utf-8"), keep_blank_values=True))
            match fields:
                case {"_state": state}:
                    return state
                case _:
                    return _EMPTY_STATE


# inherits: hd=python/honest-page/honest-page.hd::deliver_search -> feature=python/honest-page/features/honest-page.feature::deliver_search supplies a filtered rows context to the fragment writer -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: deliver_search
def deliver_search(request, manifest):
    return write_search_fragment(request, {"rows": run_search(manifest)})


# inherits: hd=python/honest-page/honest-page.hd::write_search_fragment -> feature=python/honest-page/features/honest-page.feature::write_search_fragment renders the prepared context as a search fragment -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: write_search_fragment
def write_search_fragment(request, context):
    return request.app.state.templates.TemplateResponse(request, "search_results.html", context)
