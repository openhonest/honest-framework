Feature: Honest Test process observation

  Scenario: _launch_bounded_child preserves the final process observation
    Given a child observation with a deadline that has already expired
    When the bounded observer returns its final result
    Then it answers with an incomplete observation and the child group is reaped

  Scenario: _observe_mutation_child applies the deadline and collects child evidence
    Then the observer retains the bounded output and returns a final observation

  Scenario: run_suite reports predicate case failures and missing values
    Given delegates, supplied cases, a recursive predicate, and an invalid numeric limit
    When the source directory is checked
    Then generated inputs reach the delegates and each refusal is reported at its predicate

  Scenario: run_suite counts a broken declared transition
    Given a loaded machine declares a transition from an unknown state
    When the source directory is checked
    Then the report counts one machine failure

  Scenario: load_under_test preserves nested chain declaration order
    Given a chain contains an empty chain and repeats a link in different nested chains
    When the declaration is loaded
    Then the contract retains both references and uses the first leaf's vocabulary and binding
    And a boundary in the later nested chain is reflected in the contract

  Scenario: load_under_test propagates a cyclic metadata reader failure
    Given cyclic chain metadata whose reader fails on its third read
    When the declaration is loaded
    Then the loader propagates that failure

  Scenario: run_suite distinguishes accepted adversarial state inputs
    Given a transition reader accepts one generated invalid state
    When the machine is checked
    Then the report adds one failure and removes one adversarial rejection

  Scenario: run_suite rejects an infinite Fibonacci limit before sampling
    Given a predicate configures an infinite Fibonacci limit
    When the source directory is checked
    Then the report rejects the limit before invoking the generator

  Scenario: run_mutant_suite propagates a sampler refusal before launch
    Given the process sampler returns a Fault before launch
    When the source is submitted
    Then the entry point returns the same Fault and starts no child

  Scenario: run_suite propagates an unchanged-source launch refusal
    Given the process launcher returns a Fault for the unchanged source
    When the source directory is checked
    Then the same Fault is returned without starting candidates or writing coverage

  Scenario: run_suite starts no later baseline after a launch refusal
    Given two unchanged sources have candidate edits and the first launch returns a Fault
    When the source directory is checked
    Then the second source is never launched

  Scenario: run_suite starts no baseline after a sampler refusal
    Given a source has candidate edits and the preflight sampler returns a Fault
    When the source directory is checked
    Then the same Fault is returned without launching any source or writing coverage

  Scenario: _lookup looks up a named function
    Given a portable value oracle case
    Then the mapped callable retains its identity

  Scenario: _record_fault records the missing function name
    Given a portable value oracle case
    Then the first resolution fault names the missing symbol

  Scenario: _resolve resolves nested references
    Given a portable value oracle case
    Then a reference inside a list resolves to its callable

  Scenario: _resolve_args preserves positional argument order
    Given a portable value oracle case
    Then the resolved arguments follow the supplied order

  Scenario: _apply requests nested applications before their parents
    Given a portable value oracle case
    Then a child result becomes the argument of its parent

  Scenario: _call_steps prepares positional applications before keyword applications
    Given a portable value oracle case
    Then the final request contains the completed positional and keyword values

  Scenario: _execute_calls drives each requested coroutine to completion
    Given a portable value oracle case
    Then the next application receives the finished value
