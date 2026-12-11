Feature: honest-alerts - generated, at least one scenario per function (79 total)

  At least one scenario per declared function, the subject the function name (extended behavioral
  coverage keyed by the # hd: traceability stamps). Every declared function in the .hd has a
  scenario, a bijection onto the declared function set with no function uncovered.
  Derived from honest-alerts.hd alone (the function's role, signature and note).
  send_and_wait, run_send_and_wait and wait_for_reply are removed from the .hd and carry no
  scenario here.

  # hd: python/honest-alerts/honest-alerts.hd::register_message_type
  Scenario: register_message_type is available as an honest_alerts public export
    Given the installed honest_alerts Python package
    When the host inspects the package's public exports
    Then register_message_type is listed in __all__ and resolves to a callable attribute of honest_alerts

  Scenario: register_message_type
    Given message_type: str and message_versions: list<str> and context: dict<str, any> and conn: any
    When register_message_type is called
    Then it is the message-type registration door the world calls, nothing inside the module calls it, and it hands its input to run_register_message_type and returns what that returns
    And it registers the closed set of message_version values a message_type supports, each application owning the versions for its own message types with no framework-level version set
    And it returns RegisterResult echoing the message_type and the versions now recorded on success
    And it returns a client Fault when message_versions is empty or message_type is malformed
    And it never raises; the Fault returns as a bare union arm (RegisterResult | Fault)

  # hd: python/honest-alerts/honest-alerts.hd::send
  Scenario: send is available as an honest_alerts public export
    Given the installed honest_alerts Python package
    When the host inspects the package's public exports
    Then the literal __all__ lists exactly send, acknowledge, register_message_type, advance, mailbox, is_terminated and alert_tables_schema, in any order
    And send resolves to a callable attribute of honest_alerts
    And existing package bindings outside __all__ remain available through explicit named imports

  Scenario: send
    Given message_type: str and recipient: ActorRef and payload: dict<str, any> and opts: SendOpts and context: dict<str, any> and conn: any
    When send is called
    Then it is the primary send door, fire-and-forget with respect to the sender; the world calls it, nothing inside the module does, and it hands its input to run_send and returns what that returns
    And opts is a closed bag carrying only message_version, subject_label_id, body_label_id, channel, dom_surface, dom_target, reply_options, termination and ack_scope, never message_id, sender, sent_at, reply_required or resume_token
    And a message_version missing from opts, or outside the registered closed set for this message_type, is a client Fault; honest-alerts never defaults message_version
    And send leaves reply_required false and sets no resume_token; sender is taken from context, message_id and sent_at are generated
    And it returns SendResult carrying the count of deliveries queued on success
    And it never raises; the Fault returns as a bare union arm (SendResult | Fault), so the calling link decides whether a failed send stops its chain

  # hd: python/honest-alerts/honest-alerts.hd::acknowledge
  Scenario: acknowledge is available as an honest_alerts public export
    Given the installed honest_alerts Python package
    When the host inspects the package's public exports
    Then acknowledge is listed in __all__ and resolves to a callable attribute of honest_alerts

  Scenario: acknowledge
    Given message_id: str and actor_ref: ActorRef and reply_payload: dict<str, any> and session: SessionId | NOTHING and acknowledged_at: int and context: dict<str, any> and conn: any
    When acknowledge is called
    Then it is the acknowledge door recording that a recipient acted on a message so the message can terminate; the world calls it, nothing inside the module does, and it hands its input to run_acknowledge and returns what that returns
    And actor_ref is pure identity carrying no session; the mailbox projection reads its id for an actor- or broadcast-scoped ack
    And session is the acking DOM session taken as an explicit parameter, carried onto the alert.acknowledged event as data so a session-scoped ack terminates the message when it equals the viewing_session a later mailbox read is taken for, NOTHING when the ack did not come in under a DOM session
    And acknowledged_at is the epoch-seconds UTC moment read at the boundary and passed in, never computed in the pure core
    And the ack event carries no scope word; the message's own ack_scope is the only scope vocabulary
    And it returns AckResult on success, or a Fault; it never raises, the Fault returning as a bare union arm (AckResult | Fault); there is no read_mailbox door because reading a mailbox is a pure projection reached by import

  Scenario: run_register_message_type
    Given message_type: str and message_versions: list<str> and context: dict<str, any> and conn: any
    When run_register_message_type is called
    Then it runs the registration path and is the single mutator of the registered-types record
    And it first reads the existing registration for message_type with read_registered_type, then hands message_type, message_versions and that existing RegisteredType-or-NOTHING to build_registered_type
    And on a build_registered_type Fault (empty version set, malformed message_type, or a refused differing re-registration) it returns the Fault without writing
    And on a RegisterDecision with action noop (the arriving whole declaration byte-identical to the stored one) it writes nothing and returns RegisterResult echoing the stored type and versions
    And on a RegisterDecision with action write (the type was never registered) it writes the decision's RegisteredType through write_registered_type, then returns RegisterResult echoing the type and versions now recorded
    And on a failed write it returns a Fault built via alerts_fault
    And no pure function mutates; it owns the one record and returns RegisterResult | Fault so any failure bubbles to the door by return

  # hd: python/honest-alerts/honest-alerts.hd::run_register_message_type
  # spec: Honest Alerts §§3b.1 and 6b (as cited by the declaration)
  Scenario: run_register_message_type returns an actionable fault when the store write fails
    Given message_type: str and message_versions: list<str> describe a valid first registration, context: dict<str, any> is the current manifest, and conn: any is a real database connection whose registered-types store refuses the write
    When run_register_message_type is called
    Then it returns a bare registration_write_failed Fault with category server and no registration is recorded
    And the message explains the failed registration write and gives the caller a meaningful next action

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  Scenario: run_send
    Given message_type: str and recipient: ActorRef and payload: dict<str, any> and opts: SendOpts and context: dict<str, any> and conn: any
    When run_send is called
    Then it runs the send path and is the single mutator of the message and the delivery records
    And it obtains the message ID parts from new_message_id, assembles the UUID v7 message ID with uuid7_from_parts, obtains the send time from now, reads the registered-types record with read_registered_type, extracts the controlled fields from opts, and hands them with message_type, recipient, payload, the sender (from context) and that RegisteredType to build_message, which assembles and validates one immutable Message
    And a message_type that was never registered (read_registered_type answers NOTHING) comes back from build_message as a client Fault code unregistered_message_type, a message_version outside the registered closed set as code message_version_not_registered, a message carrying no message_version as code missing_message_version, and a malformed termination as code invalid_termination, all client, and it returns any of them without writing
    And it pulls the matching routes with read_routes and hands the message and routes to supervise, the pure core that returns a DeliveryPlan
    And it owns one transaction on the caller's conn and never operates the transaction directly: acquisition, commit and rollback are the three thin terminus boundaries begin_send, commit_send and rollback_send, each reporting a plain outcome by value
    And after supervise and before the first write or append it invokes begin_send once: on acquired it proceeds, on active it returns a transaction_active Fault and on unavailable a transaction_unavailable Fault, and a validation Fault from build_message returns before begin_send
    And it writes each Delivery in the plan through write_delivery on that conn, branching each write via the pure recognizer is_failed_arm, then appends alert.sent through the append_in_transaction seam with the Message as payload and the message_id as aggregate_id, on the same conn and without committing
    And no pure function mutates; it applies each return into the one message and the one plan and is the single mutator that owns the transaction through begin_send, commit_send and rollback_send
    And on each of the delivery_write_failed, append_failed and commit_failed paths it passes its triggering Fault and rollback_send's return to with_rollback_outcome and returns that result
    And it returns SendResult carrying the count written, or a Fault built via alerts_fault, as a bare union arm (SendResult | Fault) so any failure bubbles to the door by return, never a swallowed send

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: run_send commits the delivery rows and the alert.sent event together on success
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts and context: dict<str, any> describe a valid send with a matching route
    And conn: any is a real database connection where every delivery row writes clean, the alert.sent append writes clean, and the commit succeeds
    When run_send is called
    Then write_delivery returns a DeliveryWriteOk for each delivery (is_failed_arm false), the append_in_transaction seam returns an Event and not a Fault, and commit_send returns a CommitOk (is_failed_arm false)
    And it returns a SendResult carrying the count of delivery rows written
    And after the single commit the delivery rows and the alert.sent event are both present, having landed together in the one owned transaction

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: run_send rolls back and returns append_failed when the alert.sent append faults
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts and context: dict<str, any> describe a valid send with a matching route
    And conn: any is a real database connection where the delivery rows write clean but the append_in_transaction seam returns an honest-observe Fault
    When run_send is called
    Then it invokes rollback_send, commits nothing, and appends no alert.sent event
    And it returns a bare append_failed Fault with category server built via alerts_fault
    And no delivery rows and no alert.sent event remain after the rollback
    And detail.message_id carries the generated message ID for the failed send
    And detail.observe carries honest-observe's own code from the append Fault and detail.observe_detail carries honest-observe's own detail, so the append Fault passes its code and detail through into the returned Fault at the seam

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: run_send returns an actionable fault when the event append rolls back
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts and context: dict<str, any> describe a valid send with a matching route
    And conn: any is a real database connection where delivery rows can be written, the alert.sent append fails and the rollback succeeds
    When run_send is called
    Then it returns a bare append_failed Fault with category server and no delivery rows from the send are committed
    And the message is a human sentence naming what went wrong and what the caller should do instead
    And detail.message_id carries the generated message ID for the failed send

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: run_send rolls back and returns delivery_write_failed when a delivery row write fails
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts and context: dict<str, any> describe a valid send with a matching route
    And conn: any is a real database connection where write_delivery returns a DeliveryWriteFailed carrying the database error string
    When run_send is called
    Then it recognizes the failed arm via is_failed_arm, invokes rollback_send, and appends no alert.sent event
    And it returns a bare delivery_write_failed Fault with category server built via alerts_fault whose detail.detail carries the writer reason
    And nothing is committed: no delivery rows and no alert.sent event remain
    And detail.message_id carries the generated message ID for the failed send

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: run_send carries the honest-observe sequence_read marker through append_failed detail
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts and context: dict<str, any> describe a valid send with a matching route
    And conn: any is a real database connection where the delivery rows write clean but the append_in_transaction seam returns an honest-observe Fault whose detail carries a sequence_read stage marker
    When run_send is called
    Then it invokes rollback_send and returns a bare append_failed Fault with category server
    And detail.observe carries honest-observe's own code from the append Fault and detail.observe_detail carries honest-observe's own detail, so the sequence_read stage marker is not lost at the seam

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: run_send returns commit_failed by value when the single commit fails
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts and context: dict<str, any> describe a valid send with a matching route
    And conn: any is a real database connection where every delivery row writes clean and the alert.sent append writes clean, but commit_send returns a CommitFailed carrying the database error string
    When run_send is called
    Then it recognizes the failed arm via is_failed_arm and returns a bare commit_failed Fault with category server built via alerts_fault whose detail.detail carries the commit reason, never a raise
    And it invokes rollback_send once to end the owned transaction and, the rollback succeeding, returns the commit_failed Fault unchanged with no detail.rollback key
    And no delivery rows and no alert.sent event are committed
    And detail.message_id carries the generated message ID for the failed send

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  # spec: Honest Alerts §6.1 (the one-transaction rule, as cited by the declaration)
  Scenario: run_send never produces a split state between the delivery rows and the alert.sent event
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts and context: dict<str, any> describe a valid send with a matching route
    And conn: any is a real database connection exercised across the clean path and each failure path
    When run_send is called
    Then there is no path where the delivery rows commit without the alert.sent event or the alert.sent event commits without the delivery rows
    And the single commit_send is the only commit, so the delivery rows and the alert.sent append land together or not at all
    And every failure after acquisition (a DeliveryWriteFailed from write_delivery, an honest-observe Fault from the append_in_transaction seam, or a CommitFailed from commit_send) rolls back through rollback_send, leaving nothing partial committed

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: run_send commits on real SQLite under legacy control and explicit driver autocommit
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts and context: dict<str, any> describe a valid send with a matching route
    And conn: any is, in separate controls, a real SQLite connection under legacy transaction control with the default isolation_level, one with isolation_level None and, where supported, one with autocommit=True
    When run_send is called
    Then it returns a SendResult carrying the count of delivery rows written
    And a second connection to the same database reads the delivery rows and the alert.sent event, and conn.in_transaction is false

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: run_send refuses a pre-open caller transaction and leaves it untouched
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts and context: dict<str, any> describe a valid send with a matching route
    And conn: any is a real SQLite connection already inside a caller transaction that holds an uncommitted row
    When run_send is called
    Then it returns a transaction_active Fault with category client whose detail is the generated message_id
    And the Fault message is a human sentence naming the cause, that conn already has a transaction in progress this send does not own, and what the caller should do instead
    And it writes no delivery row, appends no event and invokes neither commit_send nor rollback_send
    And conn.in_transaction is still true and the caller's uncommitted row is still present and uncommitted

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: run_send returns transaction_unavailable before any write
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts and context: dict<str, any> describe a valid send with a matching route
    And conn: any is, in separate controls, a real connection with autocommit=False where supported and a connection wrapper whose BEGIN is refused
    When run_send is called
    Then it returns a transaction_unavailable Fault with category server whose detail.message_id is the generated message ID and whose detail.detail is the BeginOutcome detail
    And the Fault message is a human sentence naming the cause, that an owned transaction cannot be established on conn or its state cannot be read, and what the caller should do instead
    And it writes no delivery row, appends no event and invokes neither commit_send nor rollback_send

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: run_send returns a validation fault before acquiring a transaction
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts and context: dict<str, any> describe a send of a message_type that was never registered
    And conn: any is a real SQLite connection already inside a caller transaction
    When run_send is called
    Then it returns the unregistered_message_type Fault with category client, not transaction_active, because the validation Fault returns before begin_send
    And it writes nothing and the caller transaction is still open

  # hd: python/honest-alerts/honest-alerts.hd::run_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: run_send preserves the triggering fault and the rollback evidence when rollback fails
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts and context: dict<str, any> describe a valid send with a matching route
    And conn: any is a connection wrapper delegating to a real SQLite connection whose rollback raises, in separate controls where the delivery write fails, the alert.sent append faults and the commit fails
    When run_send is called
    Then it returns a Fault by value keeping the triggering code, delivery_write_failed, append_failed or commit_failed respectively, with its message and category server
    And detail keeps every key of the triggering Fault by value: message_id with detail for delivery_write_failed and commit_failed, and message_id with observe and observe_detail for append_failed
    And detail.rollback is the rollback error string
    And it raises nothing and does not commit after the failed rollback

  # hd: python/honest-alerts/honest-alerts.hd::run_acknowledge
  Scenario: run_acknowledge
    Given message_id: str and actor_ref: ActorRef and reply_payload: dict<str, any> and session: SessionId | NOTHING and acknowledged_at: int and context: dict<str, any> and conn: any
    When run_acknowledge is called
    Then it runs the acknowledge path and is the single mutator of the acknowledgment event
    And it hands message_id, actor_ref, reply_payload, session and acknowledged_at to build_ack_event, the pure function that assembles the alert.acknowledged payload
    And it emits alert.acknowledged through the emit seam with the message_id as aggregate_id, so the event folds under the same aggregate as alert.sent and feeds the mailbox projection that terminates the message
    And it returns AckResult on a clean emit, or a Fault built via alerts_fault on a failed one, as a bare union arm (AckResult | Fault) so a failed acknowledge bubbles to the door by return
    And on a failed append it returns ack_append_failed with category server, detail.message_id equal to the supplied message ID and detail.observe equal to the underlying append fault code

  Scenario: build_registered_type
    Given message_type: str and message_versions: list<str> and existing: RegisteredType | NOTHING
    When build_registered_type is called
    Then it assembles and validates one registration from its parts, applies the re-registration rule against what is already stored, and returns a RegisterDecision or a Fault, pure, no world
    And an empty message_versions set, or a malformed (non-dot-namespaced or empty) message_type, returns a client Fault via alerts_fault before any re-registration comparison
    And when existing is NOTHING the type was never registered, so it returns a RegisterDecision with action write carrying the arriving record
    And when existing is a stored record and the arriving whole declaration (message_type and its message_versions set taken whole) is byte-identical to it, re-registration changes nothing, so it returns a RegisterDecision with action noop carrying the stored record
    And when existing is a stored record and the arriving declaration differs from it in any way, it refuses, returning a client Fault via alerts_fault whose detail names the existing declaration against the arriving one (both message_type values and both message_versions sets) and whose message says to change the arriving declaration to match the stored one or remove the existing registration first
    And the refusal is wrong in itself and never retryable; sending the same differing declaration again fails the same way

  # hd: python/honest-alerts/honest-alerts-pure.hd::_is_dotted
  # spec: Honest Alerts §3b.1 (as cited by the declaration)
  Scenario: _is_dotted accepts only dotted names with nonempty components
    Given message_type: any is "approval.requested", "a.b.c", "A-1.b_2", "", "approval", ".", ".requested", "approval.", "approval..requested", or the number 7
    When _is_dotted is called
    Then it returns true for the first three strings and false for every other supplied value

  # hd: python/honest-alerts/honest-alerts-pure.hd::build_registered_type
  Scenario: build_registered_type rejects malformed registration with a corrective message
    Given message_type: str is "", "approval", ".", ".requested", "approval." or "approval..requested" with a nonempty message_versions: list<str>, or is "approval.requested" with an empty message_versions list
    And existing: RegisteredType | NOTHING is the current registration or NOTHING
    When build_registered_type is called
    Then it returns an invalid_registration client Fault whose message explains the missing namespace or version set and directs the caller to supply a dot-namespaced type and at least one version
    And detail.message_type and detail.message_versions carry the supplied values

  # hd: python/honest-alerts/honest-alerts-pure.hd::build_registered_type
  Scenario: build_registered_type explains a conflicting registration and its remedies
    Given message_type: str is a registered type, message_versions: list<str> differs from its stored set, and existing: RegisteredType | NOTHING contains the stored declaration
    When build_registered_type is called
    Then it returns a refused_registration client Fault with the full stored record in detail.existing and the full supplied record in detail.arriving
    And the message explains the conflict and advises matching the stored declaration or removing it before registering the new one

  Scenario: build_message
    Given message_type: str and recipient: ActorRef and payload: dict<str, any> and opts: SendOpts and sender: ActorRef and message_id: str and sent_at: int and reply_required: bool and registered: RegisteredType | NOTHING
    When build_message is called
    Then it assembles one immutable Message from its already-computed parts and validates it, returning the Message or a Fault, a pure constructor that reads no clock, random source or database
    And the message_id assembled by uuid7_from_parts, the sent_at read by now, the sender (from context) and reply_required (false for send, true for send_and_wait) are passed in
    And it reads the controlled fields out of opts (message_version, subject_label_id, body_label_id, channel, dom_surface, dom_target, reply_options, termination, ack_scope) and places each into the Message
    And a registered of NOTHING (the message_type was never registered), or a message_version that is not a member of registered.message_versions, returns a client Fault via alerts_fault
    And a termination whose fields do not match its condition returns a client Fault via alerts_fault
    And it never raises and never substitutes a default message_version; the only authority for which versions exist is the registered record

  # hd: python/honest-alerts/honest-alerts-pure.hd::build_message
  # spec: Honest Alerts §§3.3 and 6b (as cited by the declaration)
  Scenario: build_message rejects an irrelevant ttl for never termination
    Given message_type: str and a registered: RegisteredType containing the message_version in opts: SendOpts, with opts.termination naming never, ttl_seconds 10, and event_type and event_filter both NOTHING
    And recipient: ActorRef, payload: dict<str, any>, sender: ActorRef, message_id: str, sent_at: int and reply_required: bool are otherwise valid
    When build_message is called
    Then it returns an invalid_termination Fault with category client

  # hd: python/honest-alerts/honest-alerts-pure.hd::build_message
  Scenario: build_message accepts each well-formed termination condition
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, sender: ActorRef, message_id: str, sent_at: int, reply_required: bool and registered: RegisteredType | NOTHING are valid for a send
    And opts: SendOpts carries a registered version and one of these terminations
      | condition    | ttl_seconds | event_type   | event_filter |
      | ttl          | 10          | NOTHING      | NOTHING      |
      | event        | NOTHING     | system.ready | NOTHING      |
      | event        | NOTHING     | system.ready | {"ok": true} |
      | acknowledged | NOTHING     | NOTHING      | NOTHING      |
      | never        | NOTHING     | NOTHING      | NOTHING      |
    When build_message is called
    Then it returns a Message preserving the supplied termination

  # hd: python/honest-alerts/honest-alerts-pure.hd::build_message
  Scenario: build_message rejects fields outside the chosen termination condition
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, sender: ActorRef, message_id: str, sent_at: int, reply_required: bool and registered: RegisteredType | NOTHING are valid for a send
    And opts: SendOpts carries a registered version and a termination with a missing or unsupported condition, a required field omitted, or an inapplicable field populated
    When build_message is called
    Then it returns an invalid_termination client Fault whose message identifies the mismatch and gives the correction for the condition
    And for ttl the correction is to supply ttl_seconds and clear inapplicable event_type and event_filter
    And for event the correction is to supply event_type, leave ttl_seconds as NOTHING, and optionally specify event_filter
    And for acknowledged or never the correction is to clear any supplied ttl_seconds, event_type or event_filter to NOTHING
    And for a missing or unsupported condition the correction is to supply a supported TerminationSpec

  # hd: python/honest-alerts/honest-alerts-pure.hd::build_message
  Scenario: build_message explains registration and version faults
    Given message_type: str, recipient: ActorRef, payload: dict<str, any>, opts: SendOpts, sender: ActorRef, message_id: str, sent_at: int, reply_required: bool and registered: RegisteredType | NOTHING are otherwise valid but the type is unregistered, the version is missing, or the version is outside its registered set
    When build_message is called
    Then it returns a client Fault with code unregistered_message_type, missing_message_version or message_version_not_registered, respectively
    And the message explains which case failed and directs the caller to register the type, supply a registered version or use or register an allowed version, respectively
    And each fault carries the selected type in detail.message_type
    And the version faults also carry detail.message_version, which is NOTHING when missing or the supplied value when outside the registered set

  Scenario: supervise
    Given message: Message and routing_table: list<AlertRoute>
    When supervise is called
    Then it is the pure supervisor core producing the delivery plan from a message and the routing table, stateless with no memory between invocations, writing nothing
    And it keeps the routes whose message_type matches the message's type (including trailing-wildcard match) and whose sender_type is NOTHING or equals the message sender's type, and sorts the kept routes by priority ascending
    And a route naming "order.placed" without a wildcard matches "order.placed" and does not match the different type "order.placed.extra"
    And for each route, for each ChannelConfig, it resolves the recipient (the config's recipient_spec if set, else the message recipient), computes deliver_at as the message sent_at plus the config's delay_seconds, and builds one pending Delivery; the Deliveries in route-and-channel order are the DeliveryPlan
    And in unit 1 a routing table with no matching route yields a DeliveryPlan with an empty delivery list
    And it returns DeliveryPlan alone, a plan out, no world

  # hd: python/honest-alerts/honest-alerts-pure.hd::supervise
  # spec: Honest Alerts §§5.1 and 6.1 (as cited by the declaration)
  Scenario: supervise delivers immediately for an absent channel delay
    Given message: Message has sent_at 123 and routing_table: list<AlertRoute> contains one matching route and one channel whose delay_seconds is NOTHING
    When supervise is called
    Then it returns a plan with one pending delivery whose deliver_at is 123

  Scenario: build_ack_event
    Given message_id: str and actor_ref: ActorRef and reply_payload: dict<str, any> and session: SessionId | NOTHING and acknowledged_at: int
    When build_ack_event is called
    Then it assembles the AckPayload of the alert.acknowledged event from its parts, pure, no world and no fault
    And message_id is carried so the mailbox projection can match acks to their message
    And actor_ref is the acknowledging actor, pure identity whose id goes into the payload for an actor- or broadcast-scoped ack
    And reply_payload reaches the alert.acknowledged payload, for example the chosen reply option's payload
    And acknowledged_at, read at the boundary and passed in, reaches the alert.acknowledged payload; this pure function never calls now()
    And session is placed on the payload as a typed SessionId (ActorRef carrying no session), so a session-scoped ack terminates the message when this acking session equals the viewing_session a mailbox read is taken for, NOTHING when the ack did not come in under a DOM session
    And it places no scope word on the payload; the only scope vocabulary is the message's own ack_scope, on which is_terminated dispatches, not anything this payload carries

  # hd: python/honest-alerts/honest-alerts-pure.hd::advance
  Scenario: advance is available as an honest_alerts public export
    Given the installed honest_alerts Python package
    When the host inspects the package's public exports
    Then advance is listed in __all__ and resolves to a callable attribute of honest_alerts

  Scenario: advance
    Given state: AlertState and event: AlertEvent
    When advance is called
    Then it is the pure message-lifecycle transition function: given the current AlertState and an AlertEvent it returns the next AlertState when the pair names a declared transition
    And the declared transitions are exactly: created deliver->delivered, created fail->failed, created expire->expired; delivered read->read, delivered acknowledge->acknowledged, delivered action->actioned, delivered escalate->escalated, delivered expire->expired; read acknowledge->acknowledged, read action->actioned, read escalate->escalated, read expire->expired; escalated acknowledge->acknowledged, escalated action->actioned, escalated expire->expired
    And acknowledged, actioned, expired and failed are terminal: any event from them is undeclared
    And acknowledge from acknowledged and read from created each return an invalid_transition server Fault
    And an event undeclared from the given state returns a Fault via alerts_fault with category server
    And it is pure, a state and an event in and the next state or a fault out, reached by import, consulting no exposed object

  # hd: python/honest-alerts/honest-alerts-pure.hd::mailbox
  Scenario: mailbox is available as an honest_alerts public export
    Given the installed honest_alerts Python package
    When the host inspects the package's public exports
    Then mailbox is listed in __all__ and resolves to a callable attribute of honest_alerts

  # hd: python/honest-alerts/honest-alerts-pure.hd::advance
  Scenario: advance explains an undeclared lifecycle transition
    Given state: AlertState is acknowledged and event: AlertEvent is acknowledge, or state is created and event is read
    When advance is called
    Then it returns an invalid_transition server Fault whose message identifies the state and event and explains that only declared pairs advance the lifecycle and terminal states accept no event
    And detail.state and detail.event carry the supplied state and event

  Scenario: mailbox
    Given actor_ref: ActorRef and at_time: int and events: list<any> and viewing_session: SessionId | NOTHING
    When mailbox is called
    Then it is an actor's mailbox as a pure projection over the events handed to it: which messages addressed to this actor have not yet terminated at at_time for the viewer the read is taken for
    And recipient type matches the viewing actor, an absent recipient ID covers the type, and a supplied tenant matches the viewing tenant
    And it returns the whole Message from the Event payload, including its unchanged application payload
    And it never queries honest-observe's raw log; the caller selects the event set through an honest-observe projection and passes it as events, and mailbox folds over exactly those and reads nothing else
    And viewing_session is an explicit SessionId or NOTHING, never a defaulted optional: a real DOM read passes the session the page is rendered for, a suspended send_and_wait waiter passes NOTHING (the waiter view); it is passed straight through to is_terminated unchanged and no session is read off actor_ref
    And it keeps the alert.sent events whose recipient matches actor_ref and whose sent_at is at or before at_time, invokes is_terminated for each (handing it actor_ref, at_time, events and viewing_session) to drop the terminated ones, and returns the pending Messages ordered by sent_at ascending
    And a pending message sent exactly at at_time is included and one sent later is excluded
    And when is_terminated returns an unknown_ack_scope server Fault on the no-match row of its ack_scope dispatch, that same Fault travels by return

  # hd: python/honest-alerts/honest-alerts-pure.hd::is_terminated
  Scenario: is_terminated is available as an honest_alerts public export
    Given the installed honest_alerts Python package
    When the host inspects the package's public exports
    Then is_terminated is listed in __all__ and resolves to a callable attribute of honest_alerts

  # hd: python/honest-alerts/honest-alerts-pure.hd::is_terminated
  Scenario: is_terminated
    Given msg: Message and actor_ref: ActorRef and at_time: int and events: list<any> and viewing_session: SessionId | NOTHING
    When is_terminated is called
    Then it decides whether one message has terminated for the viewer the read is taken for at at_time, the predicate mailbox folds with, reading msg.termination and branching on its condition
    And for ttl it is active at exactly sent_at plus ttl_seconds and terminated one second after that deadline
    And for event it is terminated when an event of the spec's event_type at or after sent_at matches the optional event_filter
    And a matching event at exactly sent_at terminates it, while one before sent_at does not
    And for never it is never terminated
    And for acknowledged it selects the alert.acknowledged event slice for this message (every event whose payload.message_id equals the message's id) and dispatches on the message's ack_scope through the scope_terminated table, one row per AckScope member plus a no-match row, never an if ladder
    And a session-scoped ack terminates only when an ack's acking session equals viewing_session, and viewing_session of NOTHING (the waiter view) never matches, so a session dismissal never ends a waiter
    And an actor-scoped ack terminates for every viewer on an ack by the recipient actor; a broadcast-scoped ack terminates for every viewer on an ack by any recipient
    And an ack from a non-recipient does not terminate an actor-scoped message (no ack whose actor_id equals actor_ref.id) nor a broadcast-scoped message (the ack slice for this message is empty)
    And the no-match row is reached only if ack_scope is a value the table does not carry, a program bug not client input, so it returns a server Fault via alerts_fault (code unknown_ack_scope, category server) rather than a silent False
    And it consults no lifecycle state machine; it is pure, returning bool | Fault, the Fault travelling by return so mailbox returns list<Message> | Fault
    And an unknown_ack_scope Fault carries the declared scope alternatives in detail.accepted and the unmatched scope in detail.arrived
    And that fault message identifies the unmatched scope and every accepted scope and says that no branch matched

  # hd: python/honest-alerts/honest-alerts-pure.hd::is_terminated
  # spec: Honest Alerts §6b
  Scenario: is_terminated reports an unknown termination condition as a server fault
    Given msg: Message carries an unmatched termination condition from an invalid domain record, actor_ref: ActorRef is the mailbox actor, at_time: int and events: list<any> are supplied, and viewing_session: SessionId | NOTHING is the viewer
    When is_terminated is called
    Then it returns an unknown_termination_condition server Fault
    And detail.accepted carries the declared termination conditions and detail.arrived carries the unmatched value
    And the message identifies the unmatched condition and every accepted condition and says that no branch matched

  # hd: python/honest-alerts/honest-alerts-pure.hd::event_at_or_after
  # spec: Honest Alerts §§3.1 and 4.1; Honest Observe §2.1
  Scenario: event_at_or_after compares canonical Observe timestamps at microsecond precision
    Given timestamp: any and sent_at: int are the following UTC timestamp and epoch-second pairs
      | timestamp                   | sent_at      | matches |
      | 1970-01-01T00:00:00.999999Z | 1            | false   |
      | 1970-01-01T00:00:01.000000Z | 1            | true    |
      | 1970-01-01T00:00:01.000001Z | 1            | true    |
      | 0001-01-01T00:00:00.000000Z | -62135596800 | true    |
      | 2000-02-29T23:59:59.000000Z | 951868799    | true    |
      | 2024-04-30T12:34:55.999999Z | 1714480496   | false   |
      | 2024-04-30T12:34:56.000000Z | 1714480496   | true    |
      | 9999-12-31T23:59:59.999999Z | 253402300799 | true    |
    When event_at_or_after is called
    Then it returns the matches value for each pair

  # hd: python/honest-alerts/honest-alerts-pure.hd::event_at_or_after
  # spec: Honest Alerts §§3.1 and 4.1; Honest Observe §2.1
  Scenario: event_at_or_after accepts legacy integers and rejects unsupported timestamps
    Given sent_at: int is 0 and timestamp: any is the legacy integer -1, 0, or 1, or is true, false, NOTHING, or "not a timestamp"
    And the invalid calendar pairs are "0000-12-31T23:59:59.999999Z" with sent_at -62135596801 and "2001-02-29T23:59:59.999999Z" with sent_at 983318400
    When event_at_or_after is called
    Then it returns true only for the integer 0 and the integer 1
    And it returns false for both invalid calendar pairs

  # hd: python/honest-alerts/honest-alerts-pure.hd::is_terminated
  # spec: Honest Alerts §4.1; Honest Observe §2.1
  Scenario: is_terminated skips a malformed timestamp and matches a later Observe event
    Given msg: Message was sent at UTC epoch second 1 and ends on system.ready, actor_ref: ActorRef is the mailbox actor, at_time: int is 2, and viewing_session: SessionId | NOTHING is NOTHING
    And events: list<any> contains a system.ready event with a malformed timestamp followed by a matching Observe event whose timestamp is "1970-01-01T00:00:01.000001Z"
    When is_terminated is called
    Then it returns true for both events together and false if only the malformed event is supplied

  Scenario: terminated_session
    Given acks: list<any> and actor_ref: ActorRef and viewing_session: SessionId | NOTHING
    When terminated_session is called
    Then it is the session-scoped row of the scope_terminated dispatch, answering whether a session-scoped message has been acknowledged for the viewer the read is taken for
    And acks is the alert.acknowledged event slice for this message, already selected by is_terminated
    And actor_ref is unused by this row, present only so every row of the dispatch shares one signature
    And it is terminated only when viewing_session is not NOTHING and some ack's acking session (payload.session) equals viewing_session
    And viewing_session of NOTHING is the waiter view and equals no session, so the NOTHING case returns false and a session dismissal never ends a waiting send_and_wait
    And a session-scoped ack by one DOM session therefore terminates only for that same session; other sessions of the same actor still see it; it is pure, a boolean out, no world and no fault

  Scenario: terminated_actor
    Given acks: list<any> and actor_ref: ActorRef and viewing_session: SessionId | NOTHING
    When terminated_actor is called
    Then it is the actor-scoped row of the scope_terminated dispatch, answering whether an actor-scoped message has been acknowledged for every viewer
    And acks is the alert.acknowledged event slice for this message, already selected by is_terminated
    And actor_ref is the recipient actor whose mailbox is being computed, pure identity read for its id
    And viewing_session is ignored here; an actor-scoped ack terminates for every viewer, the waiter (viewing_session = NOTHING) included
    And it is terminated when some ack's payload.actor_id equals actor_ref.id, that is, when the recipient actor acknowledged on any one of its sessions; it is pure, a boolean out, no world and no fault

  Scenario: terminated_broadcast
    Given acks: list<any> and actor_ref: ActorRef and viewing_session: SessionId | NOTHING
    When terminated_broadcast is called
    Then it is the broadcast-scoped row of the scope_terminated dispatch, answering whether a broadcast-scoped message has been acknowledged for every viewer
    And acks is the alert.acknowledged event slice for this message, already selected by is_terminated
    And actor_ref and viewing_session are both ignored here; a broadcast-scoped ack by any one recipient terminates for every viewer, the waiter (viewing_session = NOTHING) included
    And it is terminated when the acks slice is non-empty, that is, when any recipient acknowledged; it is pure, a boolean out, no world and no fault

  Scenario: alerts_fault
    Given code: str and message: str and category: FaultCategory and detail: dict<str, any>
    When alerts_fault is called
    Then it builds one honest-alerts Fault record from its parts, the single place honest-alerts assembles a fault
    And code is the specific reason (approval_timeout, approval_rejected, or a build/send failure code); message is the human sentence naming what went wrong and what to do instead; category is who is responsible, a FaultCategory member client or server, never free text; detail is the structured context a test reads without parsing the message
    And it sets the reserved is_err tag true and returns the Fault, carried by the return as a bare union arm and recognized by is_fault, never raised and never wrapped in an ok/err envelope
    And it is pure, reading no world

  # hd: python/honest-alerts/honest-alerts.hd::new_message_id
  # spec: Honest Alerts §3.1 (as cited by the declaration)
  Scenario: new_message_id
    Given no parameters
    When new_message_id is called
    Then it returns MessageIdParts containing the UTC Unix epoch milliseconds as unix_ms
    And random_a and random_b contain the unsigned values of the two-byte and eight-byte entropy samples, respectively
    And the message ID timestamp is supplied separately from the send time returned by now

  # hd: python/honest-alerts/honest-alerts-pure.hd::uuid7_from_parts
  # spec: Honest Alerts §3.1; RFC 9562 §5.7
  Scenario: uuid7_from_parts preserves the timestamp and entropy fields in canonical text
    Given unix_ms: int is 1645557742000 and random_a: int and random_b: int are the following pairs
      | random_a | random_b             |
      | 3267     | 1784793296645077391  |
      | 3266     | 1784793296645077391  |
      | 64707    | 15619851351927241103 |
    When uuid7_from_parts is called
    Then it returns "017f22e2-79b0-7cc3-98c4-dc0c0c07398f" for the first and third pairs and "017f22e2-79b0-7cc2-98c4-dc0c0c07398f" for the second pair
    And unix_ms 1 with both entropy parts zero returns "00000000-0001-7000-8000-000000000000"

  Scenario: now
    Given no parameters
    When now is called
    Then it is a reader that pulls the current wall-clock time as epoch seconds UTC
    And it reads the clock and nothing else
    And run_send invokes it once and applies its answer two ways: as the message's sent_at, and, added to each channel's delay_seconds, as each delivery's deliver_at
    And it is also the input-side clock reader the boundary uses to obtain acknowledged_at before calling the acknowledge door, so the acknowledgment time is read at the boundary and handed in as a parameter, never computed in the pure core
    And it is a reader for the same reason new_message_id is: a clock read inside a pure function is the hidden-clock leak the role declaration makes visible

  Scenario: read_routes
    Given message_type: str and conn: any
    When read_routes is called
    Then it is a reader that reads the alert_routes routing table from honest-persist for the routes that could match a message type, awaited because the read is I/O
    And message_type is the message's dot-namespaced type; the read returns every AlertRoute whose message_type matches it or wildcard-matches it, which the pure supervisor then filters and sorts, so the match decision lives in the pure core, not the query
    And conn is a standard DB-API connection (PEP 249), the injected honest-persist connection, held and passed, never read by any pure function; the alerts-owned tables and the event log are reached through the same conn, and run_send writes the delivery rows then appends alert.sent on that one conn and commits once, so the rows and the append land together or not at all
    And it reads database:given, honest-alerts' own tables whose connection it is handed at run time
    And it reads the alert_routes table name and columns from the alert_tables_schema manifest rather than hardcoding them, so the routing-table read and the manifest cannot drift
    And run_send invokes it and passes the routes to supervise

  Scenario: read_registered_type
    Given message_type: str and conn: any
    When read_registered_type is called
    Then it is a reader that reads the registered-types table from honest-persist for the RegisteredType record of one message_type, awaited because the read is I/O
    And message_type is the message's dot-namespaced type; the read returns that type's RegisteredType, carrying the closed set of versions the registering application declared, or NOTHING when the type was never registered
    And conn is a standard DB-API connection (PEP 249), the injected honest-persist connection, held and passed, never read by any pure function; the alerts-owned tables and the event log are reached through the same conn, and run_send writes the delivery rows then appends alert.sent on that one conn and commits once, so the rows and the append land together or not at all
    And it reads database:given, honest-alerts' own registered-types table whose connection it is handed at run time
    And it reads the alert_registered_types table name and columns from the alert_tables_schema manifest rather than hardcoding them, so the registry read and the manifest cannot drift
    And run_send invokes it and passes the record to build_message, which validates the message's message_version against it; a NOTHING answer (unregistered type) or a version outside the set is a client fault build_message returns
    And run_register_message_type also invokes it, to read the existing registration before deciding the re-registration rule: a NOTHING answer means the message_type was never registered and the registration is a first write, and a stored record is the declaration the arriving one is compared against byte for byte

  # hd: python/honest-alerts/honest-alerts.hd::write_delivery
  Scenario: write_delivery
    Given delivery: Delivery and conn: any
    When write_delivery is called
    Then it is an output boundary that writes one pending delivery record into the alert_deliveries queue table through honest-persist, awaited because the insert is I/O
    And delivery is one Delivery the supervisor produced, status pending
    And conn is a standard DB-API connection (PEP 249), the injected honest-persist connection on run_send's open transaction; the alerts-owned tables and the event log are reached through the same conn, so the delivery rows and the alert.sent append share the one transaction run_send owns
    And it is a terminus: it does only the write and reports its outcome by value, the way honest-observe's write boundaries report a WriteOutcome; it constructs no Fault and reads nothing
    And run_send invokes it once per delivery in the plan and branches the two arms via the pure recognizer is_failed_arm
    And it writes database:given, honest-alerts' own alert_deliveries table, reading that table name and columns from the alert_tables_schema manifest rather than hardcoding them, so the delivery-queue write and the manifest cannot drift
    And it catches the database error at its own boundary and never raises
    And on a clean insert it returns a DeliveryWriteOk with ok true, and the writer leaves the commit to the send transaction, never committing
    And on a refused or failed insert (for example an OperationalError from a missing alert_deliveries table, or an integrity refusal) it returns a DeliveryWriteFailed carrying the database error string in detail, and it neither commits nor rolls back, leaving run_send to roll back through rollback_send

  # hd: python/honest-alerts/honest-alerts.hd::commit_send
  Scenario: commit_send
    Given conn: any
    When commit_send is called
    Then it commits run_send's one owned transaction on conn, the connection begin_send answered acquired for, so the delivery rows and the alert.sent append land together
    And inside one try that catches Exception it calls conn.execute('COMMIT') when getattr(conn, 'autocommit', -1) is True and conn.commit() otherwise
    And it returns CommitOk with ok true, or on any exception CommitFailed with the error string in detail
    And it does not roll back, builds no Fault and never raises; its side effect is writing database:given, and it is awaited because the commit is I/O

  # hd: python/honest-alerts/honest-alerts.hd::commit_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: commit_send makes the owned writes durable in each supported commit mode
    Given conn: any is, in separate controls, a real SQLite connection under legacy transaction control and, where supported, one with autocommit=True, each holding one uncommitted row in an acquired transaction
    When commit_send is called
    Then it returns CommitOk with ok true
    And a second connection to the same database reads the row and conn.in_transaction is false

  # hd: python/honest-alerts/honest-alerts.hd::commit_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: commit_send reports a failed commit by value without rolling back
    Given conn: any is a real SQLite connection in an acquired transaction whose commit the database refuses
    When commit_send is called
    Then it returns CommitFailed with the database error string in detail and raises nothing
    And it invokes no rollback, so the transaction may still be open for run_send to end through rollback_send

  # hd: python/honest-alerts/honest-alerts.hd::rollback_send
  Scenario: rollback_send
    Given conn: any
    When rollback_send is called
    Then it ends run_send's one owned transaction on conn without committing, discarding every uncommitted delivery row and the uncommitted alert.sent append
    And inside one try that catches Exception, when getattr(conn, 'autocommit', -1) is True it calls conn.execute('ROLLBACK') only when conn.in_transaction is true, and in every other mode it calls conn.rollback()
    And it returns RollbackOutcome with rolled_back true, or on any exception RollbackFailed with the error string in detail
    And it builds no Fault, never raises and never commits; run_send invokes it once per failed send, after a DeliveryWriteFailed, an append Fault or a CommitFailed, and never after a refused acquisition
    And its side effect is writing database:given, and it is awaited because the rollback is I/O

  # hd: python/honest-alerts/honest-alerts.hd::rollback_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: rollback_send discards the owned writes in each supported commit mode
    Given conn: any is, in separate controls, a real SQLite connection under legacy transaction control and, where supported, one with autocommit=True, each holding one uncommitted row in an acquired transaction
    When rollback_send is called
    Then it returns RollbackOutcome with rolled_back true
    And the row is absent and conn.in_transaction is false

  # hd: python/honest-alerts/honest-alerts.hd::rollback_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: rollback_send succeeds under autocommit True when SQLite already ended the transaction
    Given conn: any is a real sqlite3 connection with autocommit=True whose in_transaction is false, where supported
    When rollback_send is called
    Then it executes no ROLLBACK and returns RollbackOutcome with rolled_back true

  # hd: python/honest-alerts/honest-alerts.hd::rollback_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: rollback_send reports a driver rollback failure by value
    Given conn: any is a connection wrapper delegating to a real sqlite3 connection whose rollback raises
    When rollback_send is called
    Then it returns RollbackFailed with the error string in detail
    And it raises nothing and commits nothing

  # hd: python/honest-alerts/honest-alerts.hd::begin_send
  Scenario: begin_send
    Given conn: any
    When begin_send is called
    Then it acquires run_send's one owned transaction before any write on conn, the caller's sqlite3 connection or a wrapper that delegates to one, and returns a BeginOutcome whose answer is acquired, active or unavailable
    And detail is a str naming the reason when answer is unavailable and NOTHING when answer is acquired or active
    And it reads the commit mode as getattr(conn, 'autocommit', -1) first, then conn.in_transaction, then calls conn.execute('BEGIN'), all inside one try that catches Exception
    And it never commits, never rolls back, builds no Fault and never raises; its side effect is writing database:given, and it is awaited because it is I/O

  # hd: python/honest-alerts/honest-alerts.hd::begin_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: begin_send acquires a transaction on a real SQLite connection under legacy transaction control
    Given conn: any is, in separate controls, a real sqlite3 connection under legacy transaction control with the default isolation_level and one with isolation_level None, neither in a transaction
    When begin_send is called
    Then it returns answer acquired with detail NOTHING
    And conn.in_transaction is true afterwards

  # hd: python/honest-alerts/honest-alerts.hd::begin_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: begin_send acquires a transaction under explicit driver autocommit when the driver supports it
    Given conn: any is a real sqlite3 connection opened with autocommit=True and not in a transaction, on a Python whose sqlite3 supports the autocommit attribute (3.12 and later)
    When begin_send is called
    Then it returns answer acquired with detail NOTHING
    And conn.in_transaction is true afterwards

  # hd: python/honest-alerts/honest-alerts.hd::begin_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: begin_send refuses autocommit False as unavailable and executes nothing
    Given conn: any is a real sqlite3 connection opened with autocommit=False, on a Python whose sqlite3 supports the autocommit attribute (3.12 and later)
    When begin_send is called
    Then it returns answer unavailable with a detail naming autocommit=False
    And it executes nothing on conn

  # hd: python/honest-alerts/honest-alerts.hd::begin_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: begin_send answers active and leaves a pre-open transaction untouched
    Given conn: any is, in separate controls, a real sqlite3 connection under legacy transaction control and, where supported, one with autocommit=True, each already inside a caller transaction that holds an uncommitted row
    When begin_send is called
    Then it returns answer active with detail NOTHING and executes nothing
    And conn.in_transaction is still true and the caller's uncommitted row is still visible on conn and not committed

  # hd: python/honest-alerts/honest-alerts.hd::begin_send
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: begin_send answers unavailable when the transaction cannot be established or read
    Given conn: any is, in separate controls, a closed sqlite3 connection, an object with no in_transaction attribute, and a connection wrapper whose BEGIN is refused
    When begin_send is called
    Then each returns answer unavailable with the error string in detail
    And it raises nothing

  # hd: python/honest-alerts/honest-alerts-pure.hd::with_rollback_outcome
  Scenario: with_rollback_outcome
    Given fault: Fault and rolled: RollbackOutcome | RollbackFailed
    When with_rollback_outcome is called
    Then it joins a failed send's triggering Fault, delivery_write_failed, append_failed or commit_failed, with what rollback_send reported, branching with is_failed_arm
    And it is pure: records in, Fault out, no world, and it does not mutate fault

  # hd: python/honest-alerts/honest-alerts-pure.hd::with_rollback_outcome
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: with_rollback_outcome returns the triggering fault unchanged after a successful rollback
    Given fault: Fault is, in separate controls, a delivery_write_failed, an append_failed and a commit_failed Fault and rolled: RollbackOutcome has rolled_back true
    When with_rollback_outcome is called
    Then it returns fault unchanged with no detail.rollback key

  # hd: python/honest-alerts/honest-alerts-pure.hd::with_rollback_outcome
  # spec: Honest Alerts §§6.1 and 6b (as cited by the declaration)
  Scenario: with_rollback_outcome keeps the triggering evidence and adds the rollback reason
    Given fault: Fault is, in separate controls, a delivery_write_failed, an append_failed and a commit_failed Fault and rolled: RollbackFailed carries detail "disk I/O error"
    When with_rollback_outcome is called
    Then it returns a new Fault built via alerts_fault with the same code, message and category
    And the new detail holds every key and value of fault's detail plus rollback equal to the string "disk I/O error"
    And the input fault is equal to its value before the call and has no rollback key

  # hd: python/honest-alerts/honest-alerts-pure.hd::is_failed_arm
  Scenario: is_failed_arm recognizes the shared {detail} failure arm of a write-outcome union
    Given value: any
    When is_failed_arm is called
    Then it recognizes the shared {detail} failure-arm shape used by both write_delivery and commit_send: the DeliveryWriteFailed arm of write_delivery's DeliveryWriteOk | DeliveryWriteFailed return and the CommitFailed arm of commit_send's CommitOk | CommitFailed return are one record shape, a failure arm carrying a single detail string, versus the ok arm carrying a single ok bool
    And it is the write-outcome peer of honest-observe's is_sequence_read_failed recognizing the SequenceReadFailed arm of a value|failure union, and of honest-type's is_fault recognizing the Fault arm of a value|Fault union
    And it is true for a DeliveryWriteFailed {detail} value and true for a CommitFailed {detail} value
    And it is false for a DeliveryWriteOk {ok} value, false for a CommitOk {ok} value, and false for a non-arm value such as a plain dict or NOTHING
    And is_fault recognizes a Fault by the reserved is_err tag and so does not recognize these honest-alerts-local arms, so this recognizer is declared locally in honest-alerts and no other package is changed
    And it is pure: a shape test, no world, no fault
    And run_send invokes it at both write-outcome branch points: once per delivery to branch write_delivery's return (on a DeliveryWriteFailed it rolls back through rollback_send and returns the delivery_write_failed Fault), and once on the clean path to branch commit_send's return (on a CommitFailed it rolls back through rollback_send and returns the commit_failed Fault by value)
    And it is true for a RollbackFailed {detail} value and false for a RollbackOutcome value, the branch with_rollback_outcome invokes it for

  Scenario: write_registered_type
    Given registered_type: RegisteredType and conn: any whose driver accepts the insert
    When write_registered_type is called
    Then it is an output boundary that writes one RegisteredType record into the module-owned registered-types table through honest-persist, awaited because the insert is I/O
    And registered_type is the record run_register_message_type assembled: the dot-namespaced message_type and the closed set of versions the application declared for it
    And conn is a standard DB-API connection (PEP 249), the injected honest-persist connection; the alerts-owned tables and the event log are reached through the same conn, and run_send writes the delivery rows then appends alert.sent on that one conn and commits once, so the rows and the append land together or not at all
    And it is a terminus: it does only the write and returns the existing success outcome; it constructs no Fault and reads nothing
    And run_register_message_type invokes it once per registration
    And it writes database:given, honest-alerts' own registered-types table, reading that table name and columns from the alert_tables_schema manifest rather than hardcoding them, so the registry write and the manifest cannot drift
    And it returns a RegisteredTypeWriteOk record with ok true

  # hd: python/honest-alerts/honest-alerts.hd::write_registered_type
  # spec: Honest Alerts §§3b.1 and 10b (as cited by the declaration)
  Scenario: write_registered_type returns a refused insert reason without ending the transaction
    Given registered_type: RegisteredType is a valid registration and conn: any is a real database connection whose driver refuses the insert in the caller's open transaction
    When write_registered_type is called
    Then it returns a RegisteredTypeWriteRefused record with ok false and the reported driver reason as data
    And no registration is inserted and the writer leaves commit and rollback to the caller

  # hd: python/honest-alerts/honest-alerts.hd::emit
  Scenario: emit
    Given event_type: str and aggregate_type: str and aggregate_id: str and payload: dict<str, any> and context: dict<str, any> and event_version: str and conn: any
    When emit is called
    Then it is the emit seam into honest-observe: it calls honest-observe's frozen emit door to append one alert.acknowledged event to the event log on honest-observe's own committing path, awaited because emit is I/O
    And its signature is honest-observe.emit's contract exactly as frozen on main, built to that contract without redefining or widening it; the return is honest-observe's own Event-or-Fault, carried out as any because honest-observe owns that type
    And event_type is alert.acknowledged
    And aggregate_type is always alert and aggregate_id is the message_id, so every event about one message folds under one aggregate
    And payload is the acknowledgment facts (the AckPayload)
    And context is the current manifest, from which honest-observe extracts the auth and meta partitions, and event_version is the alert event schema version
    And conn is a standard DB-API connection (PEP 249), the injected honest-observe log connection
    And it is a terminus that does only the append; run_acknowledge invokes it for alert.acknowledged
    And emit commits on honest-observe's own path, unlike the append_in_transaction seam the send path uses, which leaves the commit to run_send
    And a returned Observe Fault passes through unchanged
    And the seam is a thin pass-through that builds no fault and converts nothing, because honest-observe's emit returns a Fault by value on any failure (including a missing event-log table) and never raises past this seam; emit returns honest-observe's Event or Fault unchanged

  # hd: python/honest-alerts/honest-alerts.hd::append_in_transaction
  Scenario: append_in_transaction
    Given event_type: str and aggregate_type: str and aggregate_id: str and payload: dict<str, any> and context: dict<str, any> and event_version: str and conn: any
    When append_in_transaction is called
    Then it is the append_in_transaction seam into honest-observe: it calls honest-observe's frozen append_in_transaction door to append the alert.sent event onto the caller's own open transaction without committing, awaited because the append is I/O
    And its signature is honest-observe.append_in_transaction's contract exactly as frozen on main, built to that contract without redefining or widening it; the return is honest-observe's own Event-or-Fault, carried out as any because honest-observe owns that type
    And event_type is alert.sent, aggregate_type is always alert and aggregate_id is the message_id, so every event about one message folds under one aggregate
    And payload is the Message, context is the current manifest from which honest-observe extracts the auth and meta partitions, and event_version is the alert event schema version
    And conn is a standard DB-API connection (PEP 249), the same conn run_send writes the delivery rows on, already inside the transaction run_send opened, so the alert.sent append and the delivery rows share one transaction and land together or not at all when run_send commits
    And the one difference from the emit seam is who owns the commit: it writes the event into the caller's open transaction and never commits or rolls back on its own, so the commit stays with run_send
    And it is a terminus that does only the append; run_send invokes it for alert.sent
    And the seam is a thin pass-through that builds no fault and converts nothing, because honest-observe's append_in_transaction returns a Fault by value on any failure (including a failed insert) and never raises past this seam
    And a returned Observe Fault passes through unchanged, carrying honest-observe's own code and detail (including a sequence_read stage marker on a read-stage failure), and run_send rolls back on it through rollback_send

  # hd: python/honest-alerts/honest-alerts-pure.hd::alert_tables_schema
  # spec: Honest Alerts §10b (as cited by the declaration)
  Scenario: alert_tables_schema declares the required indexes and mutable tables
    Given no parameters
    When alert_tables_schema is called
    Then it returns manifests for exactly alert_routes, alert_deliveries and alert_registered_types
    And alert_routes declares an index on message_type
    And alert_deliveries declares indexes on the ordered column pair status and deliver_at, and on message_id
    And alert_registered_types declares no secondary index
    And each table is explicitly declared mutable rather than append-only

  # hd: python/honest-alerts/honest-alerts-pure.hd::alert_tables_schema
  Scenario: alert_tables_schema is available as an honest_alerts public export
    Given the installed honest_alerts Python package
    When the host inspects the package's public exports
    Then alert_tables_schema is listed in __all__ and resolves to a callable attribute of honest_alerts

  Scenario: alert_tables_schema
    Given no parameters
    When alert_tables_schema is called
    Then it is a pure function that returns the three alerts-owned honest-persist table manifests as data: alert_routes (the routing table), alert_deliveries (the delivery queue) and alert_registered_types (the message-type registry), all living in the same honest-persist database as the honest-observe event log so run_send can write the delivery rows and append alert.sent across both inside one transaction
    And it is the honest-alerts twin of honest-observe's event_log_schema
    And each manifest names that table's columns and their types and the indexes the module's reads need: alert_routes keyed by route_id with message_type (supporting a trailing wildcard), a nullable sender_type, channels and a nullable escalation as JSON text, an integer priority, and an index on message_type; alert_deliveries keyed by delivery_id with message_id, route_id, channel, recipient as JSON text, an integer deliver_at in epoch seconds UTC, a status of pending, delivered or failed, and indexes on (status, deliver_at) and on message_id; alert_registered_types keyed by message_type with message_versions as JSON text
    And unlike the event log these tables are not append-only: alert_deliveries rows move from pending to delivered or failed and alert_registered_types accepts a byte-identical re-registration as a no-op; the manifest declares the mutable table shape honest-persist enforces
    And it is pure: it returns the manifest as data, reads no world and takes no argument, because the schema is fixed; the return is any because honest-persist owns the manifest type
    And it is reached by import so honest-persist's migration can create the three tables from one declared shape, and the module's table-touching functions read their table name and columns from this manifest rather than hardcoding them

  Scenario: append_owned_send rolls back its transaction when the append is cancelled
    Given a send that owns the transaction and has reached its event append
    When the pending append is cancelled
    Then the owned transaction is rolled back before the cancellation propagates
    And a rollback refusal remains visible on the cancellation

  Scenario: _read decodes a row from an existing registered-types table
    Given an existing registry table and a message type
    When _read checks the row for that type
    Then it returns the decoded registered type or NOTHING for an absent row

  # hd: python/honest-alerts/honest-alerts-pure.hd::_shape_fault
  # conformance: python/honest-alerts/conformance/laws_build_registered_type_malformed_reason.py
  Scenario: _shape_fault rejects the malformed registration with a corrective message
    Given a registration with a malformed name or an empty version set
    When build_registered_type receives the declaration
    Then the client Fault carries the supplied message type and version set


  # hd: python/honest-alerts/honest-alerts-pure.hd::_refuse
  # conformance: python/honest-alerts/conformance/laws_build_registered_type_conflict_reason.py
  Scenario: _refuse returns both conflicting registration declarations
    Given a stored registration and a different valid declaration for the same message type
    When build_registered_type compares the records
    Then the refusal carries both complete declarations


  # hd: python/honest-alerts/honest-alerts-pure.hd::_decide
  # conformance: python/honest-alerts/conformance/laws_build_registered_type.py
  Scenario: _decide selects a registration decision from the existing and arriving declarations
    Given a well-formed declaration and either NOTHING or the stored registration
    When build_registered_type evaluates the declaration
    Then a first registration writes and an identical registration is a no-op


  # hd: python/honest-alerts/honest-alerts-pure.hd::_fault
  # conformance: python/honest-alerts/conformance/laws_build_message_version_fault_reasons.py
  Scenario: _fault returns the message type and version with the validation Fault
    Given a message with an unregistered type or an unregistered version
    When build_message validates the options
    Then the client Fault identifies the reason and carries the supplied type and version


  # hd: python/honest-alerts/honest-alerts-pure.hd::_assemble
  # conformance: python/honest-alerts/conformance/laws_build_message.py
  Scenario: _assemble assembles an immutable Message from supplied parts
    Given registered message options and supplied sender, recipient and payload
    When build_message accepts the options
    Then the returned Message carries the supplied fields


  # hd: python/honest-alerts/honest-alerts-pure.hd::_ttl
  # conformance: python/honest-alerts/conformance/laws_is_terminated.py
  Scenario: _ttl terminates after the message lifetime elapses
    Given a message sent at 1000 with a TTL of 10 seconds
    When is_terminated is called at times 1010 and 1011
    Then the verdicts are false and true respectively


  # hd: python/honest-alerts/honest-alerts-pure.hd::_event
  # conformance: python/honest-alerts/conformance/laws_is_terminated_observe_timestamp.py
  Scenario: _event accepts a matching later Observe event after a malformed timestamp
    Given an event-terminated message and a malformed timestamp followed by a matching later Observe event
    When is_terminated evaluates the events
    Then the later matching event terminates the message


  # hd: python/honest-alerts/honest-alerts-pure.hd::_never
  # conformance: python/honest-alerts/conformance/laws_is_terminated.py
  Scenario: _never leaves a message pending under the never condition
    Given a message with termination condition never
    When is_terminated evaluates it
    Then the verdict is false


  # hd: python/honest-alerts/honest-alerts-pure.hd::_acknowledged
  # conformance: python/honest-alerts/conformance/laws_is_terminated.py
  Scenario: _acknowledged applies acknowledgments using the declared message scope
    Given an acknowledged-condition message with a declared acknowledgment scope
    When is_terminated evaluates its matching acknowledgments
    Then the verdict follows the declared scope and viewer


  # hd: python/honest-alerts/honest-alerts-pure.hd::_fold
  # conformance: python/honest-alerts/conformance/laws_mailbox.py
  Scenario: _fold carries the termination Fault through the mailbox projection
    Given a mailbox event whose acknowledgment scope yields an unknown_ack_scope server Fault
    When mailbox folds the event verdicts
    Then the mailbox returns the original termination Fault
