Feature: honest-auth — one or more scenarios per declared function
  honest-auth is a pure library: it owns no door, reader or orchestrator, and every function is
  pure composition over a provider's injected callables, reached by import. A failure returns as a
  bare union arm (value | Fault), recognized by honest-type's is_fault off the reserved is_err tag,
  never raised and never wrapped in an ok/err envelope. authenticate and register_auth_provider each
  carry more than one decision path, so each gets one scenario per path.

  # --- building and holding faults and the registry -------------------------

  # hd: python/honest-auth/honest-auth.hd::auth_fault
  Scenario: auth_fault builds one AuthFault record from its parts
    Given category: Category and auth_category: AuthCategory and code: str and message: str and detail: dict<str, any>
    When auth_fault is called
    Then it returns a Fault with is_err true, empty results and the five supplied values

  Scenario: empty_registry returns a fresh Registry with no provider
    Given nothing
    When empty_registry is called
    Then it returns a fresh Registry whose provider field is NOTHING, the seed register_auth_provider extends
    And it reads no world and holds no module state, the registry being a value a run threads

  # hd: python/honest-auth/honest-auth.hd::validate_provider
  Scenario: validate_provider checks a provider is well-formed before registration
    Given a synthetic provider with all seven fields, a four-key fault_mapping and an empty expected_status_override
    When validate_provider is called
    Then it returns the provider unchanged

  # hd: python/honest-auth/honest-auth.hd::validate_provider
  Scenario: validate_provider rejects unauthenticated mapped to anything but 401
    Given a synthetic provider whose fault_mapping sends unauthenticated to a value other than 401
    When validate_provider is called
    Then it returns invalid_provider with category server and auth_category provider_error
    And a provider that maps expired, revoked or forged to another status is still accepted

  # hd: python/honest-auth/honest-auth.hd::validate_provider
  Scenario: validate_provider rejects a missing field, a reserved key or an unknown override key
    Given a synthetic provider lacking any one field, or lacking any one of the four mapping keys, or declaring provider_error in fault_mapping, or overriding valid or malformed
    When validate_provider is called
    Then it returns invalid_provider with category server and auth_category provider_error

  Scenario: registered_provider returns the registry's active provider or NOTHING
    Given registry: Registry
    When registered_provider is called
    Then it returns the registry's active provider, or NOTHING when none is registered
    And NOTHING carries no is_err tag and is never recognized by is_fault, keeping the bounded absence disjoint from a Fault
    And it is a field read, reading no world and returning no fault

  # --- register_auth_provider, one scenario per decision path ---------------

  Scenario: register_auth_provider returns a new Registry on success
    Given registry: Registry and provider: AuthProvider
    When register_auth_provider is called
    Then it returns a new Registry carrying the provider when the registry holds none and the provider is well-formed
    And it never mutates its argument, so two runs never collide
    And it reads no world, registration happening at application startup before any request is served

  Scenario: register_auth_provider faults with already_registered when a provider is active
    Given registry: Registry and provider: AuthProvider
    When register_auth_provider is called
    Then it invokes auth_fault to return a fault with code already_registered when the registry already holds a provider, since exactly one provider is active per application
    And the fault is recognized by is_fault, returned as a bare union arm with no envelope

  Scenario: register_auth_provider faults with invalid_provider for a malformed provider
    Given registry: Registry and provider: AuthProvider
    When register_auth_provider is called
    Then it invokes validate_provider and returns the fault with code invalid_provider that validate_provider produces when the provider is malformed
    And the fault is recognized by is_fault, returned as a bare union arm with no envelope

  # --- authenticate, one scenario per decision path -------------------------

  # hd: python/honest-auth/honest-auth.hd::authenticate
  Scenario: authenticate rejects a token that fails actor_recognizer before resolve_actor
    Given a synthetic provider whose recognizer rejects the token
    When authenticate is called
    Then it returns malformed_token with category client and auth_category unauthenticated, and resolve_actor is not called

  # hd: python/honest-auth/honest-auth.hd::authenticate
  Scenario: authenticate lets a recognizer exception propagate
    Given a synthetic recognizer that raises
    When authenticate is called
    Then the same exception propagates

  # hd: python/honest-auth/honest-auth.hd::authenticate
  Scenario: authenticate hands a recognized token to resolve_actor and returns its result unchanged
    Given an accepted token whose resolver returns an Actor or a Fault
    When authenticate is called
    Then that value is returned unchanged

  # hd: python/honest-auth/honest-auth.hd::authenticate
  Scenario: authenticate replaces a non-Actor non-Fault return with a contract violation
    Given an accepted token whose resolver returns nothing, an empty text, list or record, a lone ok or err record, or a value actor_contract refuses
    When authenticate is called
    Then it returns provider_contract_violation with category server and auth_category provider_error

  # hd: python/honest-auth/honest-auth.hd::fault_status
  Scenario: fault_status translates an AuthFault into an HTTP status
    Given a Fault whose auth_category is a key of fault_mapping
    When fault_status is called
    Then it returns the mapped status

  # hd: python/honest-auth/honest-auth.hd::fault_status
  Scenario: fault_status answers 500 for provider_error
    Given a Fault whose auth_category is provider_error and a fault_mapping without that key
    When fault_status is called
    Then it returns 500

  # --- the four per-class outcome checkers ---------------------------------

  # hd: python/honest-auth/honest-auth.hd::_expect_actor
  Scenario: _expect_actor checks the valid token class resolved to an Actor
    Given cls: TokenClass and provider: AuthProvider and accepted: bool and result: Actor | Fault
    When _expect_actor is called
    Then it is true only when result is not a fault

  # hd: python/honest-auth/honest-auth.hd::_expect_gated_fault
  Scenario: _expect_gated_fault checks revoked, expired and forged failed at resolution
    Given cls: TokenClass and provider: AuthProvider and accepted: bool and result: Actor | Fault
    When _expect_gated_fault is called
    Then it is true only when accepted, the auth_category is a key of fault_mapping, and the status equals the override or 401
    And it is false for provider_error even when the override for cls is 500

  # hd: python/honest-auth/honest-auth.hd::_expect_missing_fault
  Scenario: _expect_missing_fault checks the missing class with either recognizer answer
    Given cls: TokenClass and provider: AuthProvider and accepted: bool and result: Actor | Fault
    When _expect_missing_fault is called
    Then it applies the same fault and status test whether or not accepted
    And it is false for provider_error even when the override for missing is 500

  # hd: python/honest-auth/honest-auth.hd::_expect_recognizer_reject
  Scenario: _expect_recognizer_reject checks the malformed class was rejected at the recognizer
    Given cls: TokenClass and provider: AuthProvider and accepted: bool and result: Actor | Fault
    When _expect_recognizer_reject is called
    Then it is true only when not accepted, the code is malformed_token and the status is 401

  # hd: python/honest-auth/honest-auth.hd::validate_provider
  Scenario: validate_provider rejects malformed field values without invoking them
    Given candidates with malformed record, name, callable and status table values
    When validate_provider checks each candidate
    Then it returns invalid_provider with the malformed fields and never invokes provider callables

  # hd: python/honest-auth/honest-auth.hd::authenticate
  Scenario: authenticate applies a finite Set recognizer
    Given a finite Set of accepted wire tokens
    When authenticate runs the recognizer
    Then only a member token reaches the resolver

  # --- the honesty verifier and the determinism check -----------------------

  # hd: python/honest-auth/honest-auth.hd::authentication_honesty
  Scenario: authentication_honesty folds every token class through its required outcome
    Given a sound synthetic provider and context {}
    When authentication_honesty is called
    Then it returns the provider unchanged

  # hd: python/honest-auth/honest-auth.hd::authentication_honesty
  Scenario: authentication_honesty fails a class that returns provider_error
    Given a resolver that returns its own provider_error Fault, or a contract violation, for revoked, expired, missing or forged
    And expected_status_override expects 500 for that class
    When authentication_honesty is called
    Then it returns dishonest_provider with category server and auth_category provider_error
    And detail.wrong_classes lists exactly that class

  Scenario: resolve_actor_deterministic reports whether the same token resolves twice alike
    Given provider: AuthProvider and token: Token
    When resolve_actor_deterministic is called
    Then it calls the provider's injected resolve_actor twice on token under the same backing state and compares the two returns — two Actors or two AuthFaults with equal full values, taking the first observation before resolving again
    And it returns true when they agree and false when they differ, propagating no honest-auth fault and reading no world of its own

  # hd: python/honest-auth/honest-auth.hd::_is_member
  Scenario: _is_member rejects non-Actors before provider membership
    Then rejects absent, empty, or legacy envelope values before using the provider membership predicate.

  # hd: python/honest-auth/honest-auth.hd::_resolved
  Scenario: _resolved preserves legitimate resolution and refuses invalid results
    Then resolves the token captured by authenticate, preserving a valid Actor or Fault and naming a resolver contract violation otherwise.

  # hd: python/honest-auth/honest-auth.hd::_class_wrong
  Scenario: _class_wrong reports the bad token class even for a matching error status
    Then processes one class of the verifier using its captured provider and context, and answers whether its checker rejects the observation.

  # hd: python/honest-auth/honest-auth.hd::_determinism_key
  Scenario: _determinism_key distinguishes full Fault values and Actors
    Then it distinguishes Actors and Faults and compares their full returned values.

  # hd: python/honest-auth/honest-auth.hd::_mapping_problems
  Scenario: _mapping_problems reports missing reserved and incorrect mapping keys
    Then lists missing required, reserved, and incorrect fixed mapping keys of the provider being checked.

  # hd: python/honest-auth/honest-auth.hd::_override_problems
  Scenario: _override_problems reports an unsupported token class override
    Then lists forbidden expected-status override keys of the provider being checked.

  # hd: python/honest-auth/honest-auth.hd::_register_validated
  Scenario: _register_validated admits only a validated provider to an empty registry
    Then validates the captured provider for an empty registry and propagates its fault or constructs the new registry.


  # hd: python/honest-auth/honest-auth.hd::_recognizes_token
  Scenario: _recognizes_token dispatches to a predicate or finite Set
    Given a predicate or a finite Set and a wire token
    When _recognizes_token is called
    Then it uses the predicate result or Set membership for string and absent tokens


  # hd: python/honest-auth/honest-auth.hd::_status_table
  Scenario: _status_table validates status keys and range
    Given a candidate mapping from string keys to HTTP failure statuses
    When _status_table is called
    Then it accepts integer values from 400 through 599 and refuses non-mappings, non-string keys and all other values

  # hd: python/honest-auth/honest-auth.hd::_provider_problems
  Scenario: _provider_problems reports invalid provider fields
    Given a provider mapping with missing or ill-shaped fields
    When _provider_problems is called
    Then it names the offending fields before applying semantic checks to structurally valid tables
