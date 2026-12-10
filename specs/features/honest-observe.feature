Feature: honest-observe - generated, one scenario per function (17 total)
  The function-point measure for honest-observe: at least one scenario per declared
  function, the scenario subject being the function name. 17 functions, 17 scenarios.

  Scenario: new_event_id
    Given no parameters
    When new_event_id is called
    Then it reads the random source and nothing else
    And it returns a fresh UUID v7 event id as a str, time-ordered so the log sorts by creation without a separate column
    But it never reuses an id
    And it raises no fault, being a reader of the world rather than a pure function

  Scenario: event_timestamp
    Given no parameters
    When event_timestamp is called
    Then it reads the clock and nothing else
    And it returns the current wall-clock time as an ISO-8601 microsecond UTC str, the event's timestamp
    But it raises no fault, being a reader of the world rather than a pure function

  Scenario: next_sequence
    Given aggregate_id: str and conn: any
    When next_sequence is called
    Then it reads the event log through the injected database connection conn for the next per-aggregate sequence number
    And on a clean read it returns the next per-aggregate sequence number as a plain int, a counter that is unique and increasing within one aggregate_id, fixing order within the aggregate without a global lock
    And on a database failure -- for example an OperationalError from a missing event-log table inside the caller's open transaction -- it catches the exception at this boundary and returns a SequenceReadFailed carrying the error in detail
    And it builds no Fault and never raises, so its return is int | SequenceReadFailed, recognized by is_sequence_read_failed
    And it is awaited because the read is I/O
    But conn is never read by any pure function, only held and passed to the boundary

  Scenario: append_event
    Given event: Event and schema: any and conn: any
    When append_event is called
    Then it appends the one built envelope to the append-only event log through the injected connection conn and returns a WriteOutcome
    And schema is the event-log table manifest (the table and columns to write) that run_emit computed with event_log_schema and handed in, so this boundary consumes the supplied schema rather than reading it itself and stays a thin write
    And on a clean write the WriteOutcome is ok true with empty detail, and on a failed write it is ok false carrying the error detail
    And it does only the write and builds no Fault, because a boundary is a terminus and leaves fault construction to the orchestrator, run_emit reading this outcome and building the emit_failed Fault via observe_fault
    And it is awaited because the append is I/O, and it never raises
    And it issues no update or delete, the log being append-only

  Scenario: run_emit
    Given event_type: str and aggregate_type: str and aggregate_id: str and payload: dict and context: dict and event_version: str and conn: any
    When run_emit is called
    Then it is the single mutator of the event value, invoking its own readers new_event_id, event_timestamp and next_sequence to pull the three impure parts
    And it branches next_sequence's int | SequenceReadFailed return on the arm via is_sequence_read_failed BEFORE building the event, the same shape as branching on is_fault
    And on a SequenceReadFailed (is_sequence_read_failed true) it builds the emit_failed Fault via observe_fault WITHOUT writing anything, putting the database error from the arm's detail into the fault and naming a sequence_read stage marker in the fault detail so a reader can tell a read-stage failure from a write-stage failure, and it returns that Fault, nothing being written to the log so there is no partial append
    And on an int it applies the sequence into the envelope and proceeds
    And it invokes extract_auth and extract_meta to pull the auth and meta partitions from context
    And it hands all parts to build_event, which assembles and validates one immutable envelope, and applies each return into the one value without any pure function mutating
    And on a build_event Fault (an empty required field) it returns the Fault without writing
    And otherwise it invokes event_log_schema for the event-log table manifest (the table and columns to write) and passes that schema data into append_event along with the built event, so the write boundary consumes the schema rather than reading it itself
    And it appends through append_event, reads the WriteOutcome, and returns the event on a clean write or builds the emit_failed Fault via observe_fault on a failed one
    And it is awaited because next_sequence and append_event are I/O
    But it returns Event | Fault so the fault bubbles to the door by return, never a swallowed log line

  Scenario: emit
    Given event_type: str and aggregate_type: str and aggregate_id: str and payload: dict and context: dict and event_version: str and conn: any
    When emit is called
    Then it is the one door that writes an event to the log, called from inside an application chain link declared at the boundary
    And it hands its input to run_emit and returns what run_emit returns, the appended Event or a Fault
    And when the sequence read fails run_emit returns the emit_failed Fault without writing, so the door returns that typed Fault as data rather than raising, nothing having been written to the log
    And it is awaited because run_emit is
    But it returns Event | Fault rather than raising, because the calling link decides whether a failed emit stops its chain
    And nothing inside the module calls it, the world calling in here

  Scenario: extract_auth
    Given context: dict
    When extract_auth is called
    Then it pulls the auth partition out of the current manifest at the context's auth key for attachment to the envelope
    And it returns that block as a dict, carried verbatim and copied without inspecting a field
    But it is pure, a map read with no world and no fault

  Scenario: extract_meta
    Given context: dict
    When extract_meta is called
    Then it pulls the optional application-metadata partition out of the current manifest at the context's meta key
    And it returns that open map as a dict, carried verbatim and never read by the framework
    But it is pure, a map read with no world and no fault

  Scenario: build_event
    Given event_type: str and event_version: str and aggregate_type: str and aggregate_id: str and payload: dict and auth: dict and meta: dict and event_id: str and timestamp: str and sequence: int
    When build_event is called
    Then it assembles one immutable Event envelope from its already-computed parts and validates it, being the one place the envelope is built
    And it returns the Event
    But when a required field is empty it returns a Fault with code empty_required_field as a bare union arm (Event | Fault), never raising
    And it is a pure constructor, the impure parts event_id, timestamp and sequence and the extracted auth and meta passed in, so it runs without a clock, a random source or a database

  Scenario: is_sequence_read_failed
    Given value: any
    When is_sequence_read_failed is called
    Then it recognizes the SequenceReadFailed arm of next_sequence's int | SequenceReadFailed return, the read-side peer of how honest-type's is_fault recognizes the Fault arm of a value | Fault union
    And it returns true when the value is a SequenceReadFailed (the failure arm's record shape) and false when it is the plain int success arm
    And run_emit and run_append_in_transaction invoke it to branch next_sequence's return exactly as they branch on is_fault
    But it is pure, a shape test with no world and no fault

  Scenario: observe_fault
    Given code: str and message: str and detail: dict
    When observe_fault is called
    Then it builds one observe Fault record from its parts, the single place honest-observe assembles a fault
    And it sets the reserved is_err tag true and returns the Fault, recognized by is_fault, never raised and never wrapped in an ok/err envelope
    And build_event invokes it for an empty required field and run_emit invokes it for a failed append
    But it is pure, reading no world

  Scenario: matches
    Given event: Event and event_types: list
    When matches is called
    Then it returns true when the event's type is one of the requested event_types, being the one place the event-type filter is decided
    And it returns a bool
    But it is pure, a membership test with no world and no fault

  Scenario: apply_projection
    Given projection: Projection and events: list and fold: Callable and initial_state: any
    When apply_projection is called
    Then it reads the projection handle's event_types and invokes matches to keep only the events the projection filters to, then folds them in order into a derived read model
    And the filter lives in the one Projection handle and is not copied into a loose argument beside it
    And fold is the pure (state, event) -> state accumulator and initial_state its seed, returning new state each step
    And it returns the folded state as any, the only read path over the raw log, reached by import
    But it is pure, no I/O and no mutation, so a projection cannot drift from the log

  Scenario: event_log_schema
    Given no parameters
    When event_log_schema is called
    Then it returns the honest_event_log table manifest as data, the append-only event-log schema honest-persist enforces, with update and delete rejected against the table
    And it names the columns of the envelope and the indexes the common projection filters need: by event type, by aggregate, by timestamp, and by aggregate-and-sequence
    And run_emit and run_append_in_transaction invoke it for this pure schema manifest (the table and columns to write) and pass it into their write boundaries, so the boundary consumes the schema rather than reading it itself
    But it is pure, taking no argument because the schema is fixed, reading no world and returning no fault, also reached by import so honest-persist's migration can create the table from one declared shape

  Scenario: append_in_transaction appends an event inside the caller's own open transaction without committing
    Given event_type: str and aggregate_type: str and aggregate_id: str and payload: dict and context: dict and event_version: str and conn: any
    When append_in_transaction is called
    Then it is the second event-writer door, a peer of emit and never a change to it, the one the world calls in here and nothing inside the module calls
    And it hands its input to run_append_in_transaction and returns what it returns
    And event_type, aggregate_type, aggregate_id and payload are the event, context is the current manifest from which the auth and meta partitions are extracted, and event_version is the schema version the caller states
    And conn is the caller's own DB-API connection, already inside an open transaction, on which the event is inserted and left uncommitted, the one database guarantee being that the event log and the caller's tables share one database reached through this conn
    And it builds the exact same envelope as emit through the same build_event, so an event written this way is indistinguishable in the log from one emit wrote, the only difference being who owns the commit
    And it returns the appended Event on success, sitting uncommitted in the caller's transaction so that when the caller commits the event is in the log together with the caller's own rows, and when the caller rolls back the event is gone from the log, commit and rollback belonging to the caller
    And it returns a Fault as data with code append_failed and category server when the insert reports or raises a failure, leaving the caller's transaction open and untouched to roll back
    And when the sequence read fails run_append_in_transaction returns the append_failed Fault without writing anything, so the door returns that typed Fault as data rather than raising, and the caller keeps control of its transaction -- the connection is still in its transaction, the caller's own earlier row written in that transaction is still visible, and the caller can still roll back and commit afterwards
    And it returns build_event's own validation fault without writing when a required field is empty
    And it is awaited because run_append_in_transaction is
    But it never raises to the caller and never commits or rolls back

  Scenario: run_append_in_transaction runs the transactional-append path and returns the append_failed fault as data
    Given event_type: str and aggregate_type: str and aggregate_id: str and payload: dict and context: dict and event_version: str and conn: any
    When run_append_in_transaction is called
    Then it runs the transactional-append path, a peer of run_emit that threads the same pure core, leaving run_emit unchanged
    And it is the single mutator of the event value, pulling the three impure parts new_event_id, event_timestamp and next_sequence, with next_sequence read on the caller's conn that the one-database guarantee lets it share with the caller's rows
    And it branches next_sequence's int | SequenceReadFailed return on the arm via is_sequence_read_failed BEFORE building the event, the same shape as branching on is_fault
    And on a SequenceReadFailed (is_sequence_read_failed true) it builds the append_failed Fault via observe_fault WITHOUT writing anything, putting the database error from the arm's detail into the fault and naming a sequence_read stage marker in the fault detail so a reader can tell a read-stage failure from a write-stage failure, and it returns that Fault, nothing being written to the log or the caller's connection after a failed sequence read so the caller's transaction is left open and untouched, under the caller's control to roll back
    And on an int it applies the sequence into the envelope and proceeds
    And it invokes extract_auth and extract_meta to pull the auth and meta partitions from context
    And it hands all parts to build_event, which assembles and validates one immutable envelope, applying each return into the one value without any pure function mutating
    And on a build_event Fault for an empty required field it returns the Fault without writing, leaving the caller's transaction untouched
    And otherwise it invokes event_log_schema for the event-log table manifest (the table and columns to write) and passes that schema data into insert_in_transaction along with the built event, so the write boundary consumes the schema rather than reading it itself
    And it writes through insert_in_transaction without committing, reads the WriteOutcome, and returns the event on a clean insert
    And it builds the append_failed Fault via observe_fault with code append_failed and category server when the insert reports or raises a failure, owning that fault construction because insert_in_transaction is a boundary terminus that may not call the pure constructor
    And it builds the SAME envelope as run_emit through the SAME build_event, so an event written this way is indistinguishable in the log from one emit wrote, the only difference being who owns the commit
    And a returned Event sits uncommitted in the caller's transaction so it is there in the log with the caller's rows when the caller commits and gone when the caller rolls back, and a returned Fault leaves the caller's transaction open and untouched for the caller to roll back
    And it is awaited because next_sequence and insert_in_transaction are I/O
    But it never commits and never rolls back, and it returns Event | Fault as data rather than raising

  Scenario: insert_in_transaction inserts one envelope on the caller's connection and does not commit
    Given event: Event and schema: any and conn: any
    When insert_in_transaction is called
    Then it inserts one built envelope into the event log on the caller's connection, inside the transaction the caller already opened, and does not commit, the second non-committing write boundary and a peer of append_event that never changes it
    And schema is the event-log table manifest (the table and columns to write) that run_append_in_transaction computed with event_log_schema and handed in, so this boundary consumes the supplied schema rather than reading it itself and stays a thin write
    And conn is the caller's own DB-API connection already inside an open transaction, on which it issues one parameterized INSERT into the event log and returns, leaving the row uncommitted
    And its side is a write to database:caller, not database:given, because observe writes into a connection it does not own, the one database guarantee holding only when the event log and the caller's tables share one database reached through this conn
    And like append_event it does only the write and returns a WriteOutcome, ok true on a clean insert and ok false with the error detail when the insert reports or raises a failure, so when the caller rolls back the inserted row is gone and when the caller commits it is present with the caller's rows
    And it constructs no Fault, leaving run_append_in_transaction to read the outcome and build the append_failed Fault via observe_fault, because a boundary terminus may not call the pure fault constructor
    And it is awaited because the insert is I/O
    But it does not commit and does not roll back, commit and rollback staying with the caller, and it does not raise

  # hd: python/honest-observe/honest-observe.hd::observe_fault
  Scenario: observe_fault builds a six-field server fault
    Given a code, a message and a detail
    When observe_fault is called
    Then the record has exactly is_err, code, message, category, results and detail
    And category is server and results is an empty list
    And code, message and detail are the values passed

  # hd: python/honest-observe/honest-observe.hd::emit
  Scenario: emit answers a server fault when the sequence read or the append fails
    Given a synthetic connection that fails
    When emit is awaited
    Then the fault code is emit_failed and its category is server

  # hd: python/honest-observe/honest-observe.hd::append_in_transaction
  Scenario: append_in_transaction answers a server fault when the read or the insert fails
    Given a synthetic connection that fails
    When append_in_transaction is awaited
    Then the fault code is append_failed and its category is server

  # hd: python/honest-observe/honest-observe.hd::build_event
  Scenario: build_event answers a server fault for an empty required field
    Given an empty required envelope field
    When build_event is called
    Then the fault code is empty_required_field and its category is server

  # hd: python/honest-observe/honest-observe-config.hd::load_config
  Scenario: load_config follows the configuration contract
    Given parsed settings or a loaded configuration
    When load_config is called
    Then Merges a parsed configuration table over the six-section defaults and returns the complete configuration or a bare invalid_config Fault naming the exact dotted path. Pure, with file reading owned by its caller.

  # hd: python/honest-observe/honest-observe-config.hd::_invalid_config_path
  Scenario: _invalid_config_path follows the configuration contract
    Given parsed settings or a loaded configuration
    When _invalid_config_path is called
    Then Returns the dotted path of the first invalid supplied setting, or an empty string for a valid configuration.

  # hd: python/honest-observe/honest-observe-config.hd::_invalid_section_path
  Scenario: _invalid_section_path follows the configuration contract
    Given parsed settings or a loaded configuration
    When _invalid_section_path is called
    Then Checks one known section for table shape, closed keys, and exact field types, returning a dotted path or an empty string.

  # hd: python/honest-observe/honest-observe-config.hd::framework_event_enabled
  Scenario: framework_event_enabled follows the configuration contract
    Given parsed settings or a loaded configuration
    When framework_event_enabled is called
    Then Reads a declared framework event kind and forces classify on when development is enabled.

  # hd: python/honest-observe/honest-observe-config.hd::include_manifests
  Scenario: include_manifests follows the configuration contract
    Given parsed settings or a loaded configuration
    When include_manifests is called
    Then Includes manifest values when development and its manifests toggle are enabled.

  # hd: python/honest-observe/honest-observe-config.hd::include_tracebacks
  Scenario: include_tracebacks follows the configuration contract
    Given parsed settings or a loaded configuration
    When include_tracebacks is called
    Then Includes tracebacks when development and its tracebacks toggle are enabled.

  # hd: python/honest-observe/honest-observe-config.hd::auto_tail
  Scenario: auto_tail follows the configuration contract
    Given parsed settings or a loaded configuration
    When auto_tail is called
    Then Streams automatically when development and its auto_tail toggle are enabled.

  # hd: python/honest-observe/honest-observe-config-reader.hd::read_config
  Scenario: read_config loads an explicit configuration file
    Given a present or missing path supplied by the caller
    When read_config is called
    Then it returns the resolved settings or a bare Fault

  # hd: python/honest-observe/honest-observe-config-reader.hd::_load_config_file
  Scenario: _load_config_file preserves the setting path or reports a file fault
    Given parsed settings or a read or parse failure
    When _load_config_file resolves the result
    Then a loader Fault retains its dotted setting path and a file Fault identifies the root and filename

  # hd: python/honest-observe/honest-observe-config-reader.hd::_read_config_table
  Scenario: _read_config_table distinguishes missing and invalid files
    Given an explicit path
    When _read_config_table reads it
    Then a missing file yields an empty table and other failures yield their reason
