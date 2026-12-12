Feature: Committed Alerts delivery handoff

  Scenario: deliver_pending exposes the ordered delivery handoff
    Given committed queue rows and a registry of inert adapters
    When the host requests the pending handoff
    Then the returned event data follows due caller order

  Scenario: run_handoff stops before dispatch when preparation fails
    Given a due row without a matching Message
    When the host requests the pending handoff
    Then an explicit Fault returns before any attempt

  Scenario: build_packets selects due rows and preserves their delivery data
    Given pending, future, and already completed rows
    When the due packets are built
    Then only due pending rows become correlated packets with independent metadata

  Scenario: handoff_plan passes the packet sequence through Dispatch
    Given ordered packets with an unregistered channel between two registered deliveries
    When the packets are handed off
    Then later deliveries still run and the refusal stays in its ordered position

  Scenario: delivery_event preserves receipts and causes
    Given a delivery packet and the boundary outcome
    When a handoff event is built
    Then the payload records exact receipt status or the full refusal
