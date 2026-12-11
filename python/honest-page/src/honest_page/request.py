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
# inherits: hd=python/honest-page/honest-page.hd::search_chain -> feature=python/honest-page/features/honest-page.feature::search_chain filters the rows the manifest asks for -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: search_chain
def search_chain(manifest):
    """The chain the (GET, /search) route runs (§10.2): the classified manifest in, the rows out. Pure.
    The reference keeps the body trivial; the route map names it so honest-check can check this chain's
    first link against the fields the templates targeting /search send."""
    query = {"search": "", **manifest}["search"]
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
# inherits: hd=python/honest-page/honest-page.hd::intake -> feature=python/honest-page/features/honest-page.feature::intake classifies every request before it reaches a handler -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: intake
async def intake(request: Request, call_next):
    """The intake door (§10.3): classify what the request carries once, and hand the interior one
    manifest. Installed before every route, so each route reads `request.state.manifest` already
    resolved and no handler re-reads the request for its inputs. Async, because it awaits the request
    body and the next handler. The one HTTP read on the request path."""
    query = dict(request.query_params)
    query_state = query.pop("_state", "{}")
    state = json.loads(await _submitted_state(request, query_state))
    request.state.manifest = build_manifest(dict(request.path_params), query, state)
    response = await call_next(request)
    request_id = request.headers.get("X-Request-ID")
    response.headers.update({True: {"X-Request-ID": request_id}, False: {}}[request_id is not None])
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
    rows = run_search(request.state.manifest)
    return request.app.state.templates.TemplateResponse(request, "search_results.html", {"rows": rows})
# inherits: hd=python/honest-page/honest-page.hd::_submitted_state -> feature=python/honest-page/features/honest-page.feature::_submitted_state reads the transport for the request method -> test=python/honest-page/conformance/laws_hp.py::_law_request_path_renders
# hd: _submitted_state
async def _submitted_state(request, query_state):
    match request.method:
        case "GET":
            return query_state
        case _:
            body = await request.body()
            fields = dict(parse_qsl(body.decode("utf-8")))
            return {"_state": "{}", **fields}["_state"]
