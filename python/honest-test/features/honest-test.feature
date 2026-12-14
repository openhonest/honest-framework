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

  Scenario: _numeric_steps requests decimal shifts in order
    Given the literal one
    Then zero precedes two in the replacement inventory

  Scenario: _numeric_refusal identifies the refused token
    Given a numeric conversion beyond the interpreter limit
    Then the fault includes the cause and UTF-8 byte range

  Scenario: _convert_numbers observes interpreter conversion limits
    Given a decimal token beyond the configured limit
    Then the decoder reports a refusal before attempting shifts

  Scenario: _observation_steps requests a sample at the cutoff
    Given a bounded source reaching its sampling interval
    Then the observer requests group memory before another wait

  Scenario: include_observation passes back the completed observation
    Given an observer returning captured output
    Then the final request retains the observation

  Scenario: _predicate_findings collects predicate generation failures
    Given a predicate with missing supplied values
    Then the findings name that predicate

  Scenario: _source_node matches a predicate by source line and name
    Given a decorated predicate
    Then the decorator line locates its definition

  Scenario: _strategy follows a predicate delegate
    Given a predicate delegating to a length check
    Then the delegate supplies the generation strategy

  Scenario: _collection_verdict reports both rebinding sites
    Given two rebindings at different lines
    Then the message contains both source locations

  Scenario: _collection_message formats ordered rejection sites
    Given multiple collection findings
    Then a semicolon and space separate each location and message pair

  Scenario: _invoke_monitored runs the instrumented link once
    Given a link writing to the monitored streams
    Then the monitor records the writes in call order

  Scenario: _module_files lists Python sources
    Given a source directory with sibling modules
    Then each Python file is available for ordered import

  Scenario: _module_stems orders imports by path
    Given two modules in the same directory
    Then the earlier path supplies the first stem

  Scenario: _import_modules restores the import environment
    Given a module whose initialization fails
    Then the original path and cached modules survive the exception

  Scenario: _module_inventory combines live metadata with exposed components
    Given modules with chains and components
    Then the live inventory retains declaration order

  Scenario: _read_declarations reads available adjacent declarations
    Given a Python module with a sibling declaration
    Then the declaration text reaches the component inventory

  Scenario: _sample_steps sums resident memory for the selected group
    Given two matching rows and an unrelated process
    Then only the matching KiB count toward the byte total

  Scenario: _child_command prepares the isolated source command
    Given a source string
    Then the command passes the whole source as one isolated interpreter argument

  Scenario: _cleanup_steps requires evidence before clearing a signal refusal
    Given a stopped leader and another live group member
    Then the cleanup refusal remains observable

  Scenario: _reap_group reaps a leader after a refused group signal
    Given a child whose process group cannot be signaled
    Then the individual child is stopped and reaped

  Scenario: _read_chunk reads one ready stream
    Given a source writing both output streams
    Then each ready descriptor contributes its own bytes

  Scenario: _rss_rows decodes row pairs from ps
    Given rows with process group IDs and memory in KiB
    Then the decoded pairs retain both numeric fields

  Scenario: _group_states filters process states to the owned group
    Given a process table with multiple process groups
    Then only members of the requested group contribute states

  Scenario: _wait_flags requests nonblocking exit observation without reaping
    Given an exited leader
    Then the same leader remains observable twice

  Scenario: _check_values chooses values at a CHECK boundary
    Given a closed numeric constraint
    Then the conforming value satisfies it and the violating value fails it

  Scenario: _base_row fills a row from declared types
    Given a table with multiple columns
    Then each column receives its type example

  Scenario: _table_cases enumerates each checked column
    Given a table with one CHECK
    Then one pair of full rows exercises the constraint

  Scenario: _load_component reports loader completion
    Given a loader raising an ordinary exception
    Then the attempt reports failure

  Scenario: _startup_observation pairs the original name with loader completion
    Given a component and its loader result
    Then the observation retains the supplied name and status

  Scenario: _schema_steps prepares schema SQL in contract order
    Given a table with one non-nullable field
    Then round trip, unknown column, omitted field and empty set run in order

  Scenario: _row_value selects native sample values
    Given a BLOB column
    Then the inserted example carries bytes

  Scenario: _column_def retains nullability
    Given a non-nullable column
    Then its definition includes NOT NULL

  Scenario: _create_sql includes the primary key
    Given a table with a declared key
    Then the created table retains that key

  Scenario: _execute_schema propagates fixture errors
    Given a database refusing table creation
    Then the original setup exception reaches the caller
