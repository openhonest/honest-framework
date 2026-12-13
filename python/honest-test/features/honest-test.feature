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
