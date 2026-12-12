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

  Scenario: delivery_transition distinguishes transport acceptance from delivery
    Given a message state and the complete plan's current delivery progress
    When the delivery transition is evaluated
    Then only confirmation delivers and only a nonempty exhausted plan fails

  Scenario: escalation_deadline chooses the declared clock origin
    Given message and optional confirmed delivery times
    When an escalation deadline is evaluated
    Then only an explicit delivered origin waits for or uses confirmation

  Scenario: timed_transition evaluates reply expiry and escalation in priority order
    Given the current state and explicit time and deadline evidence
    When lifecycle precedence is evaluated
    Then a valid reply wins through the expiry deadline and expiry blocks escalation

  Scenario: reply_events publishes the declared reply intent as event data
    Given a valid option with explicit acknowledgment or action intent
    When the reply event records are built
    Then replied precedes the matching outcome event and preserves actor and session data

  Scenario: lifecycle_event correlates automatic transitions with the message
    Given a selected failure, expiry or escalation
    When the lifecycle event record is built
    Then it preserves the exact event type, message identity and supplied occurrence time
