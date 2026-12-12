Feature: Page route intake and Alerts replies

  Scenario: route_inputs matches the actual method and route template before dispatch
    Given a request to a parameterized route and explicit per-route intake data
    When route_inputs matches the request
    Then it provides the path parameters and the selected vocabulary and binding

  Scenario: classify_manifest applies a route vocabulary and binding to merged transport values
    Given merged path, query and domx values for a route
    When classify_manifest classifies the values using the host's vocabulary and binding
    Then it delivers bound manifest slots or a structured Fault for rejected input

  Scenario: request_manifest coordinates decoding and classification before dispatch
    Given an incoming request with path, query and transported state
    When request_manifest decodes that transport and merges the values
    Then it returns the classified application manifest or an input Fault

  Scenario: alert_reply delegates a reply request through the host Alerts door
    Given the declared parameterized reply endpoint
    When alert_reply receives a submitted option
    Then it delegates the original request to the host door and returns the door's response
    And an unconfigured door responds with 503

  Scenario: deliver_alert_reply handles the availability of the host reply door
    Given a request and the optional host Alerts reply door
    When deliver_alert_reply selects the configured delivery path
    Then it returns the host response or a service-unavailable response
