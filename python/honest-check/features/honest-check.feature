Feature: Checker CLI configuration admission

  Scenario: read_command_config reads only the selected configuration
    Given a nearest configuration and a separately named configuration
    When the command requests configuration
    Then the explicit path wins and an unreadable or invalid file returns its reason

  Scenario: resolve_command_config prepares CLI source paths and rule selection
    Given a parsed configuration rooted at the selected file's directory
    When command settings are resolved
    Then positional paths replace configured paths and CLI rule selection takes precedence

  Scenario: valid_config_list recognizes configured string lists
    Given a configured list option or a value of the wrong shape
    When the option's shape is checked
    Then only a list of nonempty strings is admitted

  Scenario: entry_point enforces the orchestrator rule while dynamic dispatch remains preview
    Given a source contains an orchestrator calling another orchestrator and an unbounded dynamic call
    When the CLI runs with default rules, explicit rule selection, or explicit exclusion
    Then HC-OR001 is enforced by default and can be excluded
    And HC-P018 remains available by explicit selection

  Scenario: run_check honors individual seam rules and declared database effects
    Given one source has no inventory and another calls a database writer, a reader, and a file writer
    When the applicable state and seam rules are selected individually
    Then the checker reports only the selected findings and attributes persisted writes only to database writers
