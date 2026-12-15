Feature: honest-type — vocabulary, classification, chains, and the boundary
  One scenario per function. honest-test's auto-generation proves every case;
  each scenario names the single behaviour that proof stands on, and the count of
  scenarios is the module's directly-counted function-point size.

  # hd: python/honest-type/honest-type.hd::_choose
  Scenario: _choose returns the selected value without invoking it
    Given flag: any and when_true: any and when_false: any
    When _choose is called
    Then a truthy flag selects when_true and a falsey flag selects when_false
    And it returns the selected value unchanged, including a falsey or callable value

  # hd: python/honest-type/honest-type.hd::_pick
  Scenario: _pick calls only the selected zero-argument function
    Given flag: any and when_true: Callable and when_false: Callable
    When _pick is called
    Then it calls when_true once for a truthy flag or when_false once for a falsey flag
    And it returns that call's answer unchanged, including a falsey value

  # hd: python/honest-type/honest-type.hd::_read_or
  Scenario: _read_or indexes only a present key
    Given table: dict<any, any> and key: any and fallback: any
    When _read_or is called
    Then a present key returns its stored value unchanged, including a falsey value
    But an absent key returns fallback without indexing the table

  # types.py

  Scenario: ticket records the type a token was classified as
    Given a type name and a token value
    When ticket records them
    Then it yields a ticket carrying that type and value

  Scenario: rejection records a token that could not be placed
    Given a token, a reason, and optional detail
    When rejection records them
    Then it yields a rejection carrying that token, reason, and detail
    But when no detail is given the detail is nothing

  Scenario: fault records a processing error as data
    Given a code, a message, a category, and optional detail
    When fault records them
    Then it yields a fault carrying that code, message, category, and detail
    But when no detail is given the detail is nothing

  Scenario: ok wraps a manifest as a successful result
    Given a manifest
    When ok wraps it
    Then it yields a result marked as success carrying that manifest

  Scenario: err wraps a fault as a failed result
    Given a fault
    When err wraps it
    Then it yields a result marked as failure carrying that fault

  # recognizers.py

  Scenario: predicate builds an open-ended recognizer from a test
    Given a test that answers yes or no for a token
    When predicate builds a recognizer from it
    Then it yields a recognizer tagged as a predicate holding that test

  Scenario: insensitive builds a case-folding membership recognizer
    Given a collection of member words
    When insensitive builds a recognizer from them
    Then it yields a recognizer tagged as case-insensitive whose members are all lowercased

  Scenario: normalize coerces a declaration into a recognizer
    Given a vocabulary declaration
    When normalize coerces it
    Then a bare collection becomes a membership recognizer over those values
    But an already-tagged recognizer passes through unchanged

  Scenario: _match_set decides membership against a recognizer's values
    Given a token and a membership recognizer
    When _match_set checks the token
    Then it answers yes only when the token is one of the recognizer's values

  Scenario: _match_insensitive decides membership ignoring case
    Given a token and a case-insensitive recognizer
    When _match_insensitive checks the token
    Then it answers yes only when the token, lowercased, is one of the recognizer's values

  Scenario: _match_predicate decides a match by running the recognizer's test
    Given a token and a predicate recognizer
    When _match_predicate checks the token
    Then it answers with the result of running the recognizer's test on the token

  # hd: python/honest-type/honest-type.hd::_match_unknown
  Scenario: _match_unknown returns the Fault for an unrecognized kind
    Given a token and a recognizer whose kind is bogus
    When recognize dispatches to _match_unknown
    Then it returns an unknown_recognizer_kind server Fault with empty results
    And detail lists set, insensitive and predicate in that order and records bogus as the arrived kind
    And the message names the arrived kind and the accepted kinds and says no matcher ran

  Scenario: recognize decides whether a token matches a recognizer
    Given a token and a recognizer
    When recognize checks the token
    Then it answers yes or no by dispatching on the recognizer's kind

  Scenario: is_bounded reports whether a recognizer enumerates a finite set
    Given a recognizer
    When is_bounded inspects it
    Then it answers yes for a membership recognizer
    But it answers no for a predicate recognizer

  Scenario: members returns the enumerated values of a bounded recognizer
    Given a recognizer
    When members reads it
    Then it returns the recognizer's members for a bounded recognizer
    But it returns an empty collection for a predicate recognizer

  # reserved.py

  Scenario: is_reserved reports whether a token is a reserved word
    Given a token
    When is_reserved checks it
    Then it answers yes when the token is among the reserved words, otherwise no

  Scenario: is_reserved_field reports whether a field name belongs to Fault alone
    Given a field name
    When is_reserved_field checks it
    Then it answers yes for is_err, the mark that tells the fault arm of a bare union from the value arm, otherwise no
    But it judges field names only, which is a different reservation from the reserved words above

  Scenario: reservation_layer names the layer that reserves a token
    Given a token
    When reservation_layer inspects it
    Then it returns the name of the layer that reserves the token
    But if no layer reserves it, it returns nothing

  # vocabulary.py

  Scenario: maybe marks a binding slot as optional
    Given a slot name
    When maybe marks it
    Then it yields an optional slot wrapper carrying that name

  Scenario: is_maybe reports whether a slot is optional
    Given a slot or an optional slot wrapper
    When is_maybe inspects it
    Then it answers yes only for an optional slot wrapper

  Scenario: unwrap_maybe yields the bare slot name
    Given a slot or an optional slot wrapper
    When unwrap_maybe reads it
    Then it returns the plain slot name whether or not it was wrapped as optional

  Scenario: composed declares a multi-token type
    Given a name, the required base types and values, and the captured base type
    When composed declares them
    Then it yields a composed type that matches when the required values are present and binds the captured value

  Scenario: _check_reserved rejects a bounded type that uses a reserved word
    Given a type name and its recognizer
    When _check_reserved inspects a bounded recognizer
    Then it raises a vocabulary error naming the reserved member and its layer
    But it does nothing for a predicate recognizer

  Scenario: _check_overlap rejects two bounded types that share a value
    Given the base types of a vocabulary
    When _check_overlap compares every pair of bounded types
    Then it raises a vocabulary error naming the two types and the shared values
    And it leaves non-overlapping types alone

  Scenario: _accepts samples whether a recognizer accepts a token, tolerating a raise
    Given a recognizer and a sample token
    When _accepts applies the recognizer
    Then it returns whether the token is accepted, counting a predicate that raises as not accepting it

  Scenario: _check_catch_all rejects a predicate that accepts nearly all inputs
    Given the base types of a vocabulary
    When _check_catch_all samples each predicate against the fixed corpus
    Then it raises a vocabulary error when a predicate accepts more than 95 percent of the sample, leaving discriminating recognizers and bounded sets alone

  Scenario: _check_composed rejects a composed type referencing an unknown base
    Given the base types and the composed types
    When _check_composed validates each composed type
    Then it raises a vocabulary error when a required or captured type is not a declared base

  Scenario: _captures_conflict detects two composed types that ambiguously capture the same type
    Given two composed types
    When _captures_conflict compares them
    Then it is true when they capture the same base type and one's requirements are a subset of the other's, false otherwise

  Scenario: _check_capture_ambiguity rejects ambiguously capturing composed types
    Given the composed types of a vocabulary
    When _check_capture_ambiguity compares every pair
    Then it raises a vocabulary error when two composed types would ambiguously capture the same token, leaving disjoint requirements to honest-test

  Scenario: vocabulary builds a validated vocabulary from declarations
    Given base declarations and optional composed types
    When vocabulary builds them
    Then it normalizes each declaration and checks reserved words, overlaps, and composed bases
    But an empty set of declarations raises a vocabulary error

  Scenario: _type_names lists every type name a vocabulary defines
    Given a vocabulary
    When _type_names reads it
    Then it returns the names of all base and composed types together

  Scenario: merge combines two vocabularies into one
    Given two vocabularies
    When merge combines them
    Then it yields one vocabulary holding both sets of types
    But a name collision or a shared bounded value raises a vocabulary error

  Scenario: binding builds a binding table from type names to slots
    Given a table mapping type names to slot names
    When binding builds it
    Then it yields that mapping as plain data

  Scenario: auto_binding makes every type its own slot
    Given a vocabulary
    When auto_binding builds the identity binding
    Then every base and composed type name maps to a slot of the same name and every base type is required

  # chains.py

  Scenario: link declares a function as a chain link with metadata
    Given vocabulary and role metadata for a step
    When link declares a function with it
    Then it attaches that metadata to the function and leaves its behaviour unchanged

  Scenario: is_link reports whether a function was declared a link
    Given a function
    When is_link inspects it
    Then it answers yes only when the function carries link metadata

  # hd: python/honest-type/honest-type.hd::is_fault
  Scenario: is_fault answers no for a value that is not a record
    Given value: any is nothing, a number, a boolean, text, bytes, a sequence, a set, or an object that exposes keys without being a Mapping, including values that contain code or is_err
    When is_fault is called
    Then it returns false and raises nothing

  # hd: python/honest-type/honest-type.hd::is_fault
  Scenario: is_fault recognizes a record by the presence of is_err
    Given value: any is a record, either a dict or a read-only mapping, carrying is_err set to true or to false, and no code
    When is_fault is called
    Then it returns true

  # hd: python/honest-type/honest-type.hd::is_fault
  Scenario: is_fault keeps recognizing an untagged record that carries code during migration
    Given value: any is a record, either a dict or a read-only mapping, carrying code and no is_err
    When is_fault is called and a chain, an accumulating chain or a boundary receives that record from a link or handler
    Then it returns true
    And the chain stops on that record, the accumulating chain counts it as a fault, and the boundary routes it by its code or category

  # hd: python/honest-type/honest-type.hd::is_fault
  Scenario: is_fault answers no for a record with neither field
    Given value: any is a record carrying neither is_err nor code
    When is_fault is called
    Then it returns false

  Scenario: link_meta returns a declared link's metadata
    Given a function
    When link_meta reads it
    Then it returns the link's name, accepted and bound vocabulary, boundary and authorization marks, and emitted events
    But for an undeclared function it returns nothing

  Scenario: execute_chain runs links in sequence and short-circuits on failure
    Given a sequence of links and a starting manifest
    When execute_chain runs them
    Then it feeds each link's manifest to the next and returns the first failure if one occurs
    And if a link returns neither success nor failure it returns a server fault

  Scenario: execute_chain_async runs links in sequence, awaiting any async link
    Given a sequence of links, some async, and a starting manifest
    When execute_chain_async runs them
    Then it awaits each async link's result, short-circuits on the first failure, and returns a server fault for a link that returns neither success nor failure

  Scenario: chain composes links into a single link, async when any link is async
    Given several links
    When chain composes them
    Then it yields one link that runs them in sequence and short-circuits, returning an async link when any composed link is async

  Scenario: _run_validate_all runs every link against the same manifest
    Given a sequence of links and a manifest
    When _run_validate_all runs them all against that manifest
    Then it succeeds only when every link succeeds
    But if any fails it yields one failure carrying every result, success and failure alike

  Scenario: _run_validate_all_async runs every link against the same manifest, awaiting async links
    Given a sequence of links, some async, and a manifest
    When _run_validate_all_async runs them all against that manifest
    Then it awaits each async link, succeeds only when every link succeeds, and otherwise yields one failure carrying every result

  Scenario: validate_all composes accumulating checks into a single link
    Given several validation links
    When validate_all composes them
    Then it yields one link that runs them all against the same manifest and preserves the full picture on failure

  # classify.py

  Scenario: _safe_recognize runs a recognizer without leaking a thrown error
    Given a token and a recognizer
    When _safe_recognize runs the recognizer
    Then it returns whether the token matched and no error
    And a returned recognition Fault is preserved as the answer
    But if the recognizer's test throws it returns no match and the error message

  Scenario: _classify_token turns one token into a ticket, a rejection, or a fault
    Given one token and a vocabulary
    When _classify_token classifies it
    Then a token matching exactly one type becomes a ticket
    And a token matching no type becomes an unrecognized rejection
    And a reserved word matched only by a predicate becomes a reserved-word rejection
    But a test that throws becomes a predicate-error fault

  Scenario: _requirements_met reports whether a composed type's requirements are present
    Given a composed type and the classified tickets
    When _requirements_met checks the requirements
    Then it answers yes only when every required type is present with the required value

  Scenario: _resolve_bindings binds tickets to slots across the composition passes
    Given the tickets, rejections, vocabulary, and binding
    When _resolve_bindings runs
    Then a satisfied composed type submits every matching capture ticket to its composed slot
    And the remaining tickets submit to their base slots or produce unbound type rejections
    And a slot with multiple concrete writers stays absent and every colliding token is rejected
    And an optional vacancy produces Nothing only when there are no concrete writers
    And required base types with no token or slot value are rejected unless claimed by a firing composition

  Scenario: classify turns tokens into a manifest against a vocabulary
    Given a list of tokens, a vocabulary, and an optional binding
    When classify runs
    Then it classifies each token and resolves the bindings into a manifest
    And a token that is nothing or empty becomes a rejection rather than failing
    But a token that is not text yields a server fault

  Scenario: classify propagates an unknown recognizer Fault
    Given a vocabulary whose recognizer has an unknown kind
    When classify scans a nonempty token
    Then it returns the original unknown_recognizer_kind server Fault and runs no later recognizer
    And the token scan stops on a record carrying the reserved is_err discriminator

  Scenario: vocabulary preserves the Fault from an unknown recognizer
    Given a recognizer with an unknown kind
    When vocabulary checks catch-all sampling
    Then the original unknown_recognizer_kind server Fault returns unchanged

  # boundary.py

  Scenario: catch_at_boundary wraps a handler so faults become rendered output
    Given a handler, a table from fault codes to output, success output, and server and client defaults
    When catch_at_boundary wraps the handler and the wrapper runs
    Then a success is rendered by the success output
    And a fault that carries a category is rendered by its code's output, or the category default if its code is not listed
    But an unhandled error from the handler is rendered as a server fault

  # hd: python/honest-type/honest-type.hd::catch_at_boundary
  Scenario: catch_at_boundary sends a fault with no category and an unlisted code to the server default
    Given a handler returns a tagged fault that has a code and a message and no category
    And the output table does not list its code
    When the wrapper runs
    Then server_default receives that record and answers
    And the record has the same fields and values it had when the handler returned it
    But success_output and client_default are not called, and the wrapper does not raise

  # hd: python/honest-type/honest-type.hd::catch_at_boundary
  Scenario: catch_at_boundary sends a fault with no category to the server default even when its code is listed
    Given a handler returns a tagged fault with no category
    And the output table lists its code
    When the wrapper runs
    Then server_default receives that record and answers
    But the listed output is not called, and no category is written to the record

  # hd: python/honest-type/honest-type.hd::catch_at_boundary
  Scenario: catch_at_boundary keeps the routes of a fault that carries a category
    Given a handler returns a fault with a code, whose category is client or server
    When the wrapper runs
    Then a listed code is rendered by its output
    And an unlisted code is rendered by the default for its category

  # hd: python/honest-type/honest-type.hd::catch_at_boundary
  Scenario: catch_at_boundary keeps the routes of a legacy category until its producer migrates
    Given a handler returns a fault with a code, whose category is unauthenticated, refused or conflict
    When the wrapper runs
    Then a listed code is rendered by its output
    And an unlisted code is rendered by server_default
    And the record has the same category it had when the handler returned it

  # hd: python/honest-type/honest-type.hd::catch_at_boundary
  Scenario: catch_at_boundary sends a fault with no code to the server default
    Given a handler returns a tagged fault with no code
    And its category is absent, client, server, unauthenticated, refused or conflict
    When the wrapper runs
    Then server_default receives that record and answers
    And no code and no category is written to the record
    But no listed output, success_output or client_default is called, and the wrapper does not raise

  Scenario: check_rejections turns manifest rejections into a result before the chain
    Given a manifest carrying rejections and a rejection policy
    When check_rejections applies the policy
    Then any rejection the policy marks blocking yields a client fault
    But otherwise the manifest is returned clean with its rejections stripped

  # state_machine.py

  Scenario: _names extracts the declared names from a states or events declaration
    Given a states or events declaration
    When _names reads it
    Then it returns the member names whether the declaration is a vocabulary or a plain set of names

  # hd: python/honest-type/honest-type.hd::_one_transition_faults
  Scenario: _one_transition_faults records invalid names in transition order
    Given state_event_target: tuple<tuple<str, str>, str> and state_names: set<str> and event_names: set<str>
    When _one_transition_faults is called
    Then it lists unknown_state_in_transition, unknown_event_in_transition and unknown_target_state server Faults in that order for undeclared names
    And each fault identifies the corresponding invalid name in detail.state, detail.event or detail.target
    But a transition with all names declared gives an empty list

  # hd: python/honest-type/honest-type.hd::_state_machine_fault
  Scenario: _state_machine_fault reports the first invalid construction reference
    Given table: dict<tuple<str, str>, str> and state_names: set<str> and event_names: set<str> and initial: str
    When _state_machine_fault is called
    Then it returns the first fault in the supplied transition table order
    But with no transition faults an undeclared initial returns an unknown_initial_state server Fault with detail.initial
    And valid transitions and a declared initial give NOTHING

  # hd: python/honest-type/honest-type.hd::_transition_fault
  Scenario: _transition_fault reports the earliest reason a move cannot run
    Given machine: StateMachine and current_state: str and event: str
    When _transition_fault is called
    Then an undeclared state returns an invalid_state server Fault identifying the state
    But with a known state an undeclared event returns an invalid_event client Fault identifying the event
    And a known pair without a transition returns a no_transition client Fault identifying both names
    And a legal pair gives NOTHING

  Scenario: state_machine builds a validated transition table
    Given states, events, transitions, an initial state, and optional terminal states
    When state_machine builds the machine
    Then it yields a machine carrying the states, events, transitions, and initial and terminal states
    But it returns the first construction Fault when a transition reference or the initial state is undeclared

  Scenario: transition applies one event to compute the next state
    Given a machine, a current state, and an event
    When transition applies the event
    Then it returns the next state on success
    And an unknown state yields a server fault, an unknown event a client fault, and a missing transition a client fault

  # vocabulary helper witnesses

  # hd: python/honest-type/honest-type.hd::_reserved_fault
  Scenario: _reserved_fault reports the reserved member and its layer
    Given member: str
    When _reserved_fault is called
    Then it returns the reserved_word_in_vocabulary server Fault with the member at detail.word and its reservation layer at detail.layer.

  # hd: python/honest-type/honest-type.hd::_overlap_fault
  Scenario: _overlap_fault reports the exact shared members
    Given pair: tuple<tuple<str, set<str>>, tuple<str, set<str>>>
    When _overlap_fault is called
    Then it returns the vocabulary_overlap server Fault with detail.type_a and detail.type_b in supplied order and the sorted intersection at detail.shared.

  # hd: python/honest-type/honest-type.hd::_accept_count
  Scenario: _accept_count counts accepted sample positions
    Given recognizer: Recognizer
    When _accept_count is called
    Then Counts accepted positions in the fixed 1,000-position catch-all sample for the supplied recognizer. A sampled predicate exception counts as a non-acceptance.

  # hd: python/honest-type/honest-type.hd::_catch_all_fault
  Scenario: _catch_all_fault reports the name and corpus counts
    Given type_name: str, accepted: int
    When _catch_all_fault is called
    Then it returns the catch_all_recognizer server Fault with detail.type, detail.accepted and detail.sampled.

  # hd: python/honest-type/honest-type.hd::_requires_faults
  Scenario: _requires_faults reports each unknown required base in order
    Given comp: ComposedType, base_names: set<str>
    When _requires_faults is called
    Then it returns one unknown_composed_base server Fault for each unknown requirement in supplied requirements order. Each detail holds the composed and unknown base names. Returns an empty list when all requirements are declared.

  # hd: python/honest-type/honest-type.hd::_capture_faults
  Scenario: _capture_faults checks the base named by the capture
    Given comp: ComposedType, base_names: set<str>
    When _capture_faults is called
    Then it unwraps an optional capture before checking its base. An unknown base yields one unknown_composed_base server Fault with the composed and base names in detail, and a declared base yields an empty list.

  # hd: python/honest-type/honest-type.hd::_requires_subset
  Scenario: _requires_subset compares required name and value pairs in both directions
    Given comp_a: ComposedType, comp_b: ComposedType
    When _requires_subset is called
    Then it returns true if either set of required name and value pairs is a subset of the other. Matching only a requirement name with different values is insufficient.

  # hd: python/honest-type/honest-type.hd::_ambiguous_fault
  Scenario: _ambiguous_fault names the two conflicting compositions
    Given pair: tuple<ComposedType, ComposedType>
    When _ambiguous_fault is called
    Then it returns an ambiguous_capture server Fault with their names in detail.composed_a and detail.composed_b.

  # hd: python/honest-type/honest-type.hd::_build_vocabulary
  Scenario: _build_vocabulary normalizes and validates nonempty declarations
    Given base_declarations: dict<str, any>, composed_types: list<ComposedType> | NOTHING
    When _build_vocabulary is called
    Then it normalizes the base recognizers. Returns the first construction fault in reserve, overlap, catch-all, composed-reference, then ambiguous-capture order. Otherwise returns the normalized bases and the supplied compositions in order, using an empty list when compositions are absent.

  # hd: python/honest-type/honest-type.hd::_merge_checked
  Scenario: _merge_checked validates the combined vocabulary
    Given vocab_a: Vocabulary, vocab_b: Vocabulary
    When _merge_checked is called
    Then it combines their bases and concatenates their compositions. Returns the first overlap, composed-reference, or ambiguous-capture fault in that order, or the combined vocabulary.

  # classification helper witnesses

  # hd: python/honest-type/honest-type.hd::_pass_one_hit
  Scenario: _pass_one_hit resolves a successful recognizer hit
    Given matched_type: str | NOTHING, type_name: str, recognizer: Recognizer, token: str
    When _pass_one_hit is called
    Then it returns a done reserved-word rejection for a predicate hit on a reserved token. Otherwise a second match returns a done vocabulary_overlap Fault with both type names in match order, and a first match records the current name at matched.

  # hd: python/honest-type/honest-type.hd::_pass_one_type
  Scenario: _pass_one_type handles one recognizer outcome
    Given matched_type: str | NOTHING, type_recognizer: tuple<str, Recognizer>, token: str
    When _pass_one_type is called
    Then it returns a done predicate_error Fault when recognition throws. A miss preserves the previous match. A successful match is resolved by _pass_one_hit.

  # hd: python/honest-type/honest-type.hd::_pass_one_step
  Scenario: _pass_one_step leaves a completed token scan stopped
    Given state: dict<str, any>, type_recognizer: tuple<str, Recognizer>, token: str
    When _pass_one_step is called
    Then it returns an existing done state unchanged without running that recognizer. Otherwise it scans the supplied recognizer using the state's prior match.

  # hd: python/honest-type/honest-type.hd::_pass_one_outcome
  Scenario: _pass_one_outcome returns the completed token ticket or rejection
    Given matched_type: str | NOTHING, token: str
    When _pass_one_outcome is called
    Then it returns a ticket naming its matched type and token value, or an unrecognized rejection carrying the token.

  # hd: python/honest-type/honest-type.hd::_requirement_met
  Scenario: _requirement_met checks one required ticket value
    Given comp_requirement: tuple<str, str>, ticket_indices_by_type: dict<str, list<int>>, tickets: list<Ticket>
    When _requirement_met is called
    Then it returns true when any indexed ticket of that type has the exact required value.

  # hd: python/honest-type/honest-type.hd::_non_string_fault
  Scenario: _non_string_fault reports the nonstring token and its runtime type
    Given token: any
    When _non_string_fault is called
    Then it returns the non_string_token server Fault with the token and its runtime type name at detail.token and detail.received_type.

  # hd: python/honest-type/honest-type.hd::_append_rejection
  Scenario: _append_rejection appends one rejection to the running scan
    Given state: dict<str, any>, rej: Rejection
    When _append_rejection is called
    Then it appends it to the end of the rejection list and returns the same record without altering its tickets.

  # hd: python/honest-type/honest-type.hd::_append_ticket
  Scenario: _append_ticket appends one ticket to the running scan
    Given state: dict<str, any>, tk: Ticket
    When _append_ticket is called
    Then it appends it to the end of the ticket list and returns the same record without altering its rejections.

  # hd: python/honest-type/honest-type.hd::_scan_classified
  Scenario: _scan_classified routes the token result to its scan destination
    Given state: dict<str, any>, result: Ticket | Rejection | Fault
    When _scan_classified is called
    Then it stops on a Fault while retaining that Fault unchanged. A rejection appends to rejections and a ticket appends to tickets.

  # hd: python/honest-type/honest-type.hd::_scan_token
  Scenario: _scan_token handles invalid tokens before classification
    Given state: dict<str, any>, token: any, vocab: Vocabulary
    When _scan_token is called
    Then it appends a null_token rejection for NOTHING, stops with non_string_token for any other nonstring, and appends empty_token for the empty string. Otherwise classifies the token and routes its result into the scan.

  # hd: python/honest-type/honest-type.hd::_scan_step
  Scenario: _scan_step preserves the first stopped scan
    Given state: dict<str, any>, token: any, vocab: Vocabulary
    When _scan_step is called
    Then it passes a stopped scan back by identity without classifying the token. Otherwise it scans the next token.

  # chains helper witnesses

  # hd: python/honest-type/honest-type.hd::_advance_fault
  Scenario: _advance_fault carries the original fault into the stopped state
    Given result: Fault
    When _advance_fault is called
    Then it returns a stopped state carrying the exact Fault under stopped.

  # hd: python/honest-type/honest-type.hd::_advance_value
  Scenario: _advance_value carries the manifest into the running state
    Given result: Manifest
    When _advance_value is called
    Then it returns a running state carrying that exact manifest under running.

  # hd: python/honest-type/honest-type.hd::_advance_verdict
  Scenario: _advance_verdict selects the running or stopped state
    Given result: Manifest | Fault
    When _advance_verdict is called
    Then it uses the Fault recognizer to select stopped for a Fault and running for a manifest. The selected state preserves the original value.

  # hd: python/honest-type/honest-type.hd::_fold_step
  Scenario: _fold_step runs a link only while the fold is running
    Given state: dict<str, any>, link: Callable
    When _fold_step is called
    Then it returns a stopped state by identity without calling the link. For a running state it calls the link on its manifest once and returns the next state selected from the result.

  # hd: python/honest-type/honest-type.hd::_fold_result
  Scenario: _fold_result returns the bare chain result
    Given state: dict<str, any>
    When _fold_result is called
    Then it returns the stored Fault for a stopped state or the stored manifest for a running state, by identity.

  # hd: python/honest-type/honest-type.hd::_await_it
  Scenario: _await_it awaits the supplied awaitable
    Given value: any
    When _await_it is called
    Then it awaits it and returns the object it resolves to.

  # hd: python/honest-type/honest-type.hd::_return_it
  Scenario: _return_it returns ordinary data from an async branch
    Given value: any
    When _return_it is called
    Then it returns the same value when this asynchronous function is awaited.

  # hd: python/honest-type/honest-type.hd::_maybe_await
  Scenario: _maybe_await normalizes awaitable and direct link returns
    Given value: any
    When _maybe_await is called
    Then it awaits it when awaitable and returns what it resolves to. Returns the original value directly for a non-awaitable.

  # hd: python/honest-type/honest-type.hd::_fold_step_async_running
  Scenario: _fold_step_async_running advances a running fold with a sync or async link
    Given state: dict<str, any>, link: Callable
    When _fold_step_async_running is called
    Then it awaits its result when necessary, and returns the next state selected from the bare result.

  # hd: python/honest-type/honest-type.hd::_fold_step_async_stopped
  Scenario: _fold_step_async_stopped passes a stopped async fold through without calling the link
    Given state: dict<str, any>, link: Callable
    When _fold_step_async_stopped is called
    Then it returns the stopped state by identity without calling the proposed link.

  # hd: python/honest-type/honest-type.hd::_fold_step_async
  Scenario: _fold_step_async selects the running or stopped async fold arm
    Given state: dict<str, any>, link: Callable
    When _fold_step_async is called
    Then it selects the stopped arm when the fold has stopped and otherwise runs the link against its manifest. The running arm accepts direct and awaitable results.

  # hd: python/honest-type/honest-type.hd::_async_composed
  Scenario: _async_composed builds a deferred async link over ordered links
    Given async_run: Callable, links: list<Callable>
    When _async_composed is called
    Then it returns a coroutine function. When called with a manifest it awaits the runner with the links as a list in supplied order and the exact manifest.

  # hd: python/honest-type/honest-type.hd::_sync_composed
  Scenario: _sync_composed builds a deferred sync link over ordered links
    Given sync_run: Callable, links: list<Callable>
    When _sync_composed is called
    Then it returns a synchronous function. When called with a manifest it returns the runner result given the links as a list in supplied order and the exact manifest.

  # hd: python/honest-type/honest-type.hd::_combinator
  Scenario: _combinator selects an async wrapper only when a link is async
    Given sync_run: Callable, async_run: Callable, links: list<Callable>
    When _combinator is called
    Then it returns a coroutine function using the async runner if any link is a coroutine function. Otherwise returns a synchronous function using the sync runner. The runner is deferred until the composed function is called.
