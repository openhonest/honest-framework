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

  Scenario: _read_files supports discover_files
    Given the inputs to discover_files
    When _read_files runs
    Then it should enumerate regular files in discovery order

  Scenario: _eligible_files supports discover_files
    Given the inputs to discover_files
    When _eligible_files runs
    Then it should apply source registration and exclusion globs

  Scenario: _read_settings supports read_command_config
    Given the inputs to read_command_config
    When _read_settings runs
    Then it should decode toml or return the read error

  Scenario: _config_result supports read_command_config
    Given the inputs to read_command_config
    When _config_result runs
    Then it should pair the file directory with its settings or explain a failed read

  Scenario: _read_role_paths supports role_source_path
    Given the inputs to role_source_path
    When _read_role_paths runs
    Then it should read the resolved source, enclosing declaration and package directories

  Scenario: _role_identity supports role_source_path
    Given the inputs to role_source_path
    When _role_identity runs
    Then it should derive the package and dotted module from resolved paths

  Scenario: _inventory_paths supports read_seam_inventory
    Given the inputs to read_seam_inventory
    When _inventory_paths runs
    Then it should list the nearest inventory files for each resolved source

  Scenario: _inventory_plan supports read_seam_inventory
    Given the inputs to read_seam_inventory
    When _inventory_plan runs
    Then it should select one root and order the files to read

  Scenario: _inventory_file supports read_seam_inventory
    Given the inputs to read_seam_inventory
    When _inventory_file runs
    Then it should decode one manifest or declaration or return its read error

  Scenario: _inventory_result supports read_seam_inventory
    Given the inputs to read_seam_inventory
    When _inventory_result runs
    Then it should resolve dependencies and affected declarations in discovery order, stopping at the first fault

  Scenario: _owner_bytes supports read_owner
    Given the inputs to read_owner
    When _owner_bytes runs
    Then it should read the owner bytes when accessible

  Scenario: _owner_result supports read_owner
    Given the inputs to read_owner
    When _owner_result runs
    Then it should pair a declaration or its failure with the absent counterpart

  Scenario: _legacy_module supports read_package_evidence
    Given the inputs to read_package_evidence
    When _legacy_module runs
    Then it should read the primary legacy declaration when available

  Scenario: _package_metadata supports read_package_evidence
    Given the inputs to read_package_evidence
    When _package_metadata runs
    Then it should decode available non-link package metadata

  Scenario: _split_evidence supports read_package_evidence
    Given the inputs to read_package_evidence
    When _split_evidence runs
    Then it should admit only single modules named for their files and distinguish the primary

  Scenario: _owner_rows supports _mapped_owners
    Given the inputs to _mapped_owners
    When _owner_rows runs
    Then it should select role-owner rows with string sources and owners

  Scenario: _gate_seams appends bare reference diagnostics
    Given both invalid door and bare references
    When the gate checks the declarations
    Then bare reference diagnostics follow the ordinary seam findings

  Scenario: _bare_findings respects reporting scope
    Given two modules with bare references
    When a single module is selected
    Then only that module contributes bare reference findings

  Scenario: _assigned_call_evidence follows visible reflective bindings
    Given a local target assigned by getattr or an import and another target overwritten before use
    When a call uses each target
    Then the call through the reflective binding inherits the key evidence and the overwritten binding stays quiet

  Scenario: check_source classifies interpolated reflection keys
    Given formatted names containing an unrestricted parameter, a finite Literal or an unknown expression
    When the preview rule checks those call targets
    Then it reports an error, no finding and an informational finding respectively
