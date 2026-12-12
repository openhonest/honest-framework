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

  Scenario: sample_message_id combines one clock sample and two entropy samples
    Given the supplied inputs for sample_message_id
    When sample_message_id is called
    Then it combines one clock sample and two entropy samples

  Scenario: read_clock_ns returns the wall clock in native nanoseconds
    Given the supplied inputs for read_clock_ns
    When read_clock_ns is called
    Then it returns the wall clock in native nanoseconds

  Scenario: read_entropy reads exactly the requested entropy bytes
    Given the supplied inputs for read_entropy
    When read_entropy is called
    Then it reads exactly the requested entropy bytes

  Scenario: message_id_parts converts clock and entropy samples into UUID parts
    Given the supplied inputs for message_id_parts
    When message_id_parts is called
    Then it converts clock and entropy samples into UUID parts

  Scenario: query_one returns one raw row for a prepared parameterized query
    Given the supplied inputs for query_one
    When query_one is called
    Then it returns one raw row for a prepared parameterized query

  Scenario: query_all returns all raw rows for a prepared query
    Given the supplied inputs for query_all
    When query_all is called
    Then it returns all raw rows for a prepared query

  Scenario: select_columns prepares a query for the requested columns in order
    Given the supplied inputs for select_columns
    When select_columns is called
    Then it prepares a query for the requested columns in order

  Scenario: load_registered_type reads a registration when the registry table exists
    Given the supplied inputs for load_registered_type
    When load_registered_type is called
    Then it reads a registration when the registry table exists

  Scenario: registered_type_query prepares the registration lookup with a bound type parameter
    Given the supplied inputs for registered_type_query
    When registered_type_query is called
    Then it prepares the registration lookup with a bound type parameter

  Scenario: load_routes loads all routes in the driver order for supervision
    Given the supplied inputs for load_routes
    When load_routes is called
    Then it loads all routes in the driver order for supervision

  Scenario: decode_routes decodes raw route columns and nullable JSON fields
    Given the supplied inputs for decode_routes
    When decode_routes is called
    Then it decodes raw route columns and nullable JSON fields

  Scenario: prepare_insert prepares parameterized SQL and serialized values in manifest order
    Given the supplied inputs for prepare_insert
    When prepare_insert is called
    Then it prepares parameterized SQL and serialized values in manifest order

  Scenario: read_delivery_uuid reads a fresh UUID for one delivery row
    Given the supplied inputs for read_delivery_uuid
    When read_delivery_uuid is called
    Then it reads a fresh UUID for one delivery row

  Scenario: insert_delivery queues a delivery on the supplied transaction
    Given the supplied inputs for insert_delivery
    When insert_delivery is called
    Then it queues a delivery on the supplied transaction

  Scenario: insert_registration commits a clean registration and preserves a refused transaction
    Given the supplied inputs for insert_registration
    When insert_registration is called
    Then it commits a clean registration and preserves a refused transaction

  Scenario: registration_refusal reads the integrity exception advertised by the connection
    Given the supplied inputs for registration_refusal
    When registration_refusal is called
    Then it reads the integrity exception advertised by the connection

  Scenario: execute_insert executes the prepared insert and surfaces the specified driver refusal
    Given the supplied inputs for execute_insert
    When execute_insert is called
    Then it executes the prepared insert and surfaces the specified driver refusal

  Scenario: commit_registration commits the supplied registration connection
    Given the supplied inputs for commit_registration
    When commit_registration is called
    Then it commits the supplied registration connection

  Scenario: refused_insert preserves the driver reason in a registration refusal
    Given the supplied inputs for refused_insert
    When refused_insert is called
    Then it preserves the driver reason in a registration refusal

  Scenario: acquire_send reports acquisition on the supplied send connection
    Given the supplied inputs for acquire_send
    When acquire_send is called
    Then it reports acquisition on the supplied send connection

  Scenario: begin_owned begins a transaction only when the connection can hand send ownership
    Given the supplied inputs for begin_owned
    When begin_owned is called
    Then it begins a transaction only when the connection can hand send ownership

  Scenario: begin_outcome converts each transaction acquisition observation into its outcome
    Given the supplied inputs for begin_outcome
    When begin_outcome is called
    Then it converts each transaction acquisition observation into its outcome

  Scenario: commit_owned commits the owned send using the active driver mode
    Given the supplied inputs for commit_owned
    When commit_owned is called
    Then it commits the owned send using the active driver mode

  Scenario: rollback_owned rolls back the owned send when a rollback is still needed
    Given the supplied inputs for rollback_owned
    When rollback_owned is called
    Then it rolls back the owned send when a rollback is still needed

  Scenario: finish_send runs the selected transaction action and returns its outcome
    Given the supplied inputs for finish_send
    When finish_send is called
    Then it runs the selected transaction action and returns its outcome

  Scenario: finish_outcome preserves driver errors and operation-specific success keys
    Given the supplied inputs for finish_outcome
    When finish_outcome is called
    Then it preserves driver errors and operation-specific success keys

  Scenario: append_with_rollback rolls back the same connection before propagating a cancelled append
    Given the supplied inputs for append_with_rollback
    When append_with_rollback is called
    Then it rolls back the same connection before propagating a cancelled append

  Scenario: append_attempt returns the append response or its cancellation
    Given the supplied inputs for append_attempt
    When append_attempt is called
    Then it returns the append response or its cancellation

  Scenario: rollback_failure_note formats the rollback diagnostic with the driver detail
    Given the supplied inputs for rollback_failure_note
    When rollback_failure_note is called
    Then it formats the rollback diagnostic with the driver detail

  Scenario: note_rollback_failure attaches a prepared diagnostic to the original cancellation
    Given the supplied inputs for note_rollback_failure
    When note_rollback_failure is called
    Then it attaches a prepared diagnostic to the original cancellation
