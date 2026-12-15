Feature: honest-page — Python supplement
  One scenario per declared function in honest-page.hd, titled by the function name so proof_run
  maps each scenario to its def. The Then lines read for a human; the executable oracle is the
  value_case entries in conformance/suite.json, with the unpinnable outputs (the app handle, the
  assembly plan, the registrations) carried by laws in conformance/laws_hp.py instead. Counted
  toward the module's function points alongside any neutral scenarios in specs/features.

  # The request path — a typed request becomes a rendered page, pure core first.

  Scenario: extract_tokens merges the three token sources by specificity
    Given path parameters, query parameters, and the _state the page collected
    When extract_tokens merges them
    Then it returns one manifest in which _state wins over a query parameter, which wins over a path parameter

  Scenario: search_chain filters the rows the manifest asks for
    Given a manifest carrying a search term
    When search_chain runs
    Then it returns only the rows that contain the term

  Scenario: page_context builds the server-side context around a title
    Given a page title
    When page_context builds the context
    Then it returns the section 6 variables, the given title among the declared defaults

  Scenario: surface_slot resolves a surface id against the declared surfaces
    Given a surface id
    When surface_slot resolves it
    Then it returns the slot that surface's markup lands in, or nothing when the id is not a declared surface

  Scenario: build_manifest classifies a request into one manifest
    Given the path parameters, query parameters, and _state of a request
    When build_manifest runs
    Then it invokes extract_tokens and returns the classified manifest

  Scenario: run_search runs the search chain over a manifest
    Given a classified manifest
    When run_search runs
    Then it invokes search_chain and returns the matching rows

  Scenario: build_home builds the home page context
    Given the home page title
    When build_home runs
    Then it invokes page_context and returns the home context

  Scenario: intake classifies every request before it reaches a handler
    Given a request and the next handler in the chain
    When intake runs
    Then it consumes _state from the GET query or POST form, builds the merged manifest and calls the next handler

  Scenario: index renders the home page
    Given a request for the site root
    When index runs
    Then it hands the title to build_home and returns the rendered full page

  Scenario: search renders the search fragment
    Given a request carrying a search manifest
    When search runs
    Then it hands the manifest to run_search and returns the rendered fragment, which does not extend the base page

  Scenario: deliver_search supplies a filtered rows context to the fragment writer
    Given a classified search manifest that matches one row
    When deliver_search runs
    Then it hands context containing only that row to the fragment writer

  Scenario: write_search_fragment renders the prepared context as a search fragment
    Given the original request and a prepared rows context
    When write_search_fragment runs
    Then it returns the rendered search fragment without the surrounding page

  Scenario: read_route_inputs hands the original request to Page routing
    Given a request routed by the application
    When read_route_inputs runs
    Then it returns the matched parameters and intake contract supplied by Page routing

  Scenario: select_route_inputs chooses only the first full match
    Given the application's ordered routes and an incoming request
    When select_route_inputs runs
    Then it selects the intake contract by the request's method and the first full match's template

  Scenario: read_page_routes reads the live application's routes
    Given a request belonging to an installed Page application
    When read_page_routes runs
    Then it returns the application's route list in its registered order

  Scenario: read_route_match reads one driver's match result
    Given a route and the original HTTP request scope
    When read_route_match runs
    Then it returns the driver's match and matched scope

  Scenario: read_intake_contracts reads the installed intake configuration
    Given an application configured with a route-specific vocabulary and binding
    When read_intake_contracts runs
    Then it returns the application's intake contract table

  Scenario: read_request_method reads the actual request method
    Given a request to a route with method-specific behavior
    When read_request_method runs
    Then it returns the method the host supplied with the request

  Scenario: read_route_path reads the matched template path
    Given a parameterized route
    When read_route_path runs
    Then it returns the route template rather than the concrete request path

  # The composition root — the app factory FastAPI runs (spec section 10.4).

  Scenario: read_bundle pulls the bundled template and static directories
    Given the package as shipped
    When read_bundle runs
    Then it returns the template and static directory paths the factory mounts

  Scenario: route_table declares the route map as data
    Given no input
    When route_table runs
    Then it returns one entry per route, each pairing a method and path with the chain that path runs

  Scenario: assembly lays out what the factory mounts, in order
    Given the bundle and the route table
    When assembly runs
    Then it returns the plan: static, templates, intake ahead of every route, one handler per route-map entry

  Scenario: install creates the application and applies the plan
    Given an assembly plan
    When install runs
    Then it creates the application object, mounts static and templates, installs intake, registers each route, and returns the application

  Scenario: install_plan prepares and mounts a caller-supplied plan
    Given an assembly plan from the caller
    When install_plan runs
    Then it passes the prepared routes and asset paths to the application mount

  Scenario: prepare_routes resolves each declared route to its handler and method list
    Given the reference route entries
    When prepare_routes runs
    Then it returns the matching handlers and response classes with one method per route in the original order

  Scenario: mount_application installs the prepared routes on FastAPI
    Given the bundled asset paths and prepared routes
    When mount_application runs
    Then the returned application serves the configured routes

  Scenario: build_app assembles the application from its parts
    Given no input
    When build_app runs
    Then it invokes read_bundle, route_table, assembly, and install, and returns the application

  Scenario: create_app is the composition root the host calls
    Given a host that imports the factory
    When create_app runs
    Then it hands off to build_app and returns the application the ASGI server runs

  # The SSE extension hook — a custom module attaches its own stream (spec section 4.5).

  Scenario: register_source registers a source on the stream
    Given a surface ID, its resolved slot, an event type, and a source
    When register_source runs
    Then it records the surface ID alongside the slot so surfaces with the same slot remain distinct

  Scenario: record_source prepares and commits a caller-supplied registration
    Given a source registration's surface ID, slot, event type and source
    When record_source runs
    Then it writes the prepared registration and returns the committed record

  Scenario: prepare_registration pairs a source with its surface and slot
    Given a surface ID, slot, event type and source
    When prepare_registration runs
    Then it returns a record preserving all four inputs

  Scenario: append_registration records the prepared registration on the stream
    Given a prepared registration
    When append_registration runs
    Then the source table contains that same registration

  Scenario: attach resolves the surface and registers the source
    Given a surface id, an event type, and a source
    When attach runs
    Then it refuses undeclared surfaces without a registration and registers declared surfaces by ID and slot

  Scenario: attach_stream lets a custom module hook into the page SSE
    Given a module registering its own source against one declared surface
    When attach_stream runs
    Then it hands off to attach and registers the source without honest-page naming that module

  Scenario: _submitted_state reads the transport for the request method
    Given a GET query state or POST form state
    When _submitted_state reads the encoded manifest
    Then a GET uses the supplied query value without reading a body and a POST uses only the form state

  Scenario: alert_stream delegates delivery using the incoming request and current registrations
    Given the endpoint is mounted with an optional Alerts stream door
    When a client requests the event stream
    Then an unconfigured endpoint returns 204 and a configured endpoint returns the door response unchanged

  Scenario: mount_alert_stream installs the declared Alerts stream route
    Given the constructed Page app and an optional Alerts stream door
    When mount_alert_stream installs the integration
    Then the app mounts the stream route and retains the host supplied door

  Scenario: deliver_alert_stream hands a request and a snapshot to the Alerts door
    Given a request, a configured Alerts door or an unconfigured one, and the source registry
    When deliver_alert_stream runs
    Then the configured door receives the request and snapshot and the unconfigured route returns 204
