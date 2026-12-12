Feature: Error capture with explicit cadence storage

  Scenario: capture returns a committed report, response and due actions
    Given an atomic cadence state boundary and a failure with an immediate period cadence
    When the host captures the failure twice for the same display key
    Then the first result shows the report and the second acknowledges without showing it again

  Scenario: handle_failure stops before storage on invalid input and forwards a storage Fault
    Given a malformed payload, unknown source, invalid cadence, unknown preset, or failed state boundary
    When the failure chain runs
    Then it returns the original Fault and never writes state on failure

  Scenario: commit_cadence invokes the supplied atomic boundary once
    Given a pure cadence transition and a host state boundary
    When the transition is submitted for atomic commit
    Then the host receives that transition once and its outcome is returned unchanged
