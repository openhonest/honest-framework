Feature: honest-mutation, the mutation gate harness

  # From mutate_capture.feature
  # Derived from python/honest-mutation/honest-mutation-capture.hd, with honest-test sections 9.6 and 9.7 as the cited spec. These are pure functions over values the mutation host passes in. The host, declared in python/honest-mutation/honest-mutation.hd, is outside this unit.

  # From mutate_report.feature
  # Derived from python/honest-mutation/honest-mutation-report.hd, with honest-test section 9.7, and section 9.6 for delivery of human output, as the cited spec. The unit is the opt-in mutation gate report and the comparison of two reports. The gate host, declared in python/honest-mutation/honest-mutation.hd, is outside this unit, and these scenarios give its observations to the unit as RunCapture records.

  # From mutate_report_run.feature
  # Derived from python/honest-mutation/honest-mutation.hd. The unit is the one run of the mutation gate, with or without a report, on both ends of the worker pipe. Cited spec sections are those of honest-test. python/mutate.py holds the root, the bounds and the worker count and hands every invocation to run_report.

  # Stated limit: SIGKILL and a host stop cannot be caught. The cluster, directories, owner record and processes can remain.
  # Separate, with no scenario here: SIGHUP, SIGQUIT and every other signal are declared unhandled.
  # Separate, with no scenario here: a standalone suite invocation is not declared by this unit.
  # Stated limit, with no control and no check: a job role can read shared catalogs and server statistics, including the names of other job databases and roles, and jobs on one server can observe disk use. Job processes run as the operating system user of the server, so a process that goes around its connection target can read or change the files of the server and of other jobs, and can signal their processes.
  # Stated limit, with no control and no check: a role limit bounds established sessions only. An attempt that is then rejected can occupy a server slot and cause another connection to be refused.
  # Replication laws use local primaries only. The fixture's own behavior is in replication-fixture.feature, with its unproven tursodb assumptions.
  # Separate, with no scenario here: which package declares the PostgreSQL driver dependencies of those laws.
  # Signal evidence: each signal case runs schedule_report in a fresh process and sends the signal to that process ID only, at the named point, with no timed sleep.
  # Separate, with no scenario here: an exception inside a recovery step or between an effect and its advance, a second exception during cleanup, and a statement that the server completes after its psql timed out.
  # Separate, with no scenario here: a previous handler that signal.getsignal answers as None.
  # Stated limit, with no control and no check: suite code can write its own connection target, a library exception can carry what the library puts in it, and a server crash or deadlock report can hold statement text.


  # hd: python/honest-mutation/honest-mutation-capture.hd::splice_outcome
  # spec: 9.7.5
  Scenario: splice_outcome names the first reason a change cannot be placed
    Given equal_text: bool and location_known: bool and text_matched: bool, as true false false, then false false false, then false true false
    When splice_outcome is called for each
    Then it returns unspliced with cause no_change, then unknown_site, then original_mismatch

  # hd: python/honest-mutation/honest-mutation-capture.hd::splice_outcome
  Scenario: splice_outcome returns NOTHING for a change that can run
    Given equal_text: bool false and location_known: bool true and text_matched: bool true
    When splice_outcome is called
    Then it returns NOTHING

  # hd: python/honest-mutation/honest-mutation-capture.hd::suite_outcome
  # spec: 9.6, 9.7.5
  Scenario: suite_outcome tells a survivor from a catch
    Given ending: SuiteEnding returned, exit_zero, exit_nonzero and suite_exception and errno: int | NOTHING that is NOTHING
    When suite_outcome is called for each
    Then returned and exit_zero are survived, and exit_nonzero and suite_exception are caught, each with cause NOTHING

  # hd: python/honest-mutation/honest-mutation-capture.hd::suite_outcome
  # spec: 9.7.5
  Scenario: suite_outcome records bounds as undecided with their cause
    Given ending alarm, then memory_error, and errno NOTHING
    When suite_outcome is called for each
    Then it returns undecided time_bound, then undecided memory_bound

  # hd: python/honest-mutation/honest-mutation-capture.hd::suite_outcome
  # spec: 9.7.5
  Scenario: suite_outcome separates storage exhaustion from other operating system errors
    Given ending os_error with errno ENOSPC, then EDQUOT, then ENOENT
    When suite_outcome is called for each
    Then the first two are undecided storage_bound and the third is caught

  # hd: python/honest-mutation/honest-mutation-capture.hd::suite_outcome
  # spec: 9.6, 9.7.5
  Scenario: suite_outcome never counts a worker or cleanup failure as caught
    Given ending worker_exception, then cleanup_failed, and errno NOTHING
    When suite_outcome is called for each
    Then each is undecided harness_fault

  # hd: python/honest-mutation/honest-mutation-capture.hd::suite_outcome
  # spec: 9.6
  Scenario: suite_outcome catches an operating system error that carries no number
    Given ending os_error and errno NOTHING
    When suite_outcome is called
    Then it returns caught with cause NOTHING

  # hd: python/honest-mutation/honest-mutation-capture.hd::suite_outcome
  # spec: 9.6, 9.7.5
  Scenario: suite_outcome records an unknown ending as a harness fault
    Given ending in turn "finished", "RETURNED" and the empty string, each with errno NOTHING and then ENOSPC
    When suite_outcome is called for each
    Then each is undecided harness_fault

  # hd: python/honest-mutation/honest-mutation-capture.hd::parent_outcome
  Scenario: parent_outcome returns NOTHING for a waiting result or a healthy busy worker
    Given has_result: bool and alive: bool and channel_failed: bool and over_memory: bool and past_deadline: bool, for a waiting result on a sound channel from a dead worker, and for no result from a live worker inside its bounds
    When parent_outcome is called for each
    Then it returns NOTHING for each

  # hd: python/honest-mutation/honest-mutation-capture.hd::parent_outcome
  # spec: 9.7.5
  Scenario: parent_outcome reports a dead worker or failed channel as harness_fault before any bound
    Given no result from a dead worker that is past its deadline and over memory, and a failed channel to a live worker
    When parent_outcome is called for each
    Then each is undecided harness_fault, never time_bound or memory_bound

  # hd: python/honest-mutation/honest-mutation-capture.hd::parent_outcome
  Scenario: parent_outcome reports memory before the deadline for a live worker
    Given no result and a sound channel and a live worker that is over memory and past deadline, then past deadline only
    When parent_outcome is called for each
    Then it returns undecided memory_bound, then undecided time_bound

  # hd: python/honest-mutation/honest-mutation-capture.hd::new_candidate
  # spec: 9.7.5
  Scenario: new_candidate records every generated change including one that cannot run
    Given unit: str and change_kind: str and location: str | NOTHING and original: str | NOTHING and replacement: str | NOTHING and label: str and span: ByteSpan | NOTHING and splice: Outcome | NOTHING, with location and span NOTHING and splice unspliced unknown_site
    When new_candidate is called
    Then the Candidate holds those eight values unchanged, with no span estimated

  # hd: python/honest-mutation/honest-mutation-capture.hd::baseline_outcome
  # spec: 9.7.3
  Scenario: baseline_outcome maps the unchanged suite's observation
    Given outcome: Outcome survived, then caught, then undecided
    When baseline_outcome is called for each
    Then it returns passed, then failed, then undecided

  # hd: python/honest-mutation/honest-mutation-capture.hd::excuses
  # spec: 9.6, 9.7.5
  Scenario: excuses accepts a declared survivor or declared time or memory bound
    Given outcome: Outcome survived, undecided time_bound and undecided memory_bound and declared: bool true
    When excuses is called for each
    Then it returns true for each

  # hd: python/honest-mutation/honest-mutation-capture.hd::excuses
  Scenario: excuses refuses infrastructure faults and everything undeclared
    Given declared true with undecided storage_bound, undecided harness_fault, caught and unspliced outcomes, and declared false with survived and undecided time_bound outcomes
    When excuses is called for each
    Then it returns false for each

  # hd: python/honest-mutation/honest-mutation-capture.hd::repeats_located
  # spec: 9.6, 9.7.6
  Scenario: repeats_located is true when one located identity occurs twice
    Given candidates: list<Candidate> holding two located candidates of equal unit, change_kind, span, original and replacement, then the same two with an unrelated candidate between them
    When repeats_located is called for each
    Then it returns true for each

  # hd: python/honest-mutation/honest-mutation-capture.hd::repeats_located
  # spec: 9.7.6
  Scenario: repeats_located tells two identities apart by any one identity value
    Given candidates: list<Candidate> of two located candidates that differ only in unit, then only in change_kind, then only in span start, then only in span end, then only in original, then only in replacement
    When repeats_located is called for each
    Then it returns false for each

  # hd: python/honest-mutation/honest-mutation-capture.hd::repeats_located
  # spec: 9.7.6
  Scenario: repeats_located ignores the values outside the identity
    Given candidates: list<Candidate> of two located candidates with equal identity values that differ only in location, then only in label, then only in splice where one cannot run
    When repeats_located is called for each
    Then it returns true for each

  # hd: python/honest-mutation/honest-mutation-capture.hd::repeats_located
  # spec: 9.7.6
  Scenario: repeats_located never repeats an unlocated candidate and drops nothing
    Given candidates: list<Candidate> of two equal candidates with span NOTHING, then one located and one unlocated candidate of otherwise equal values, then an empty list
    When repeats_located is called for each
    Then it returns false for each
    And each list holds the same candidates unchanged and in the same order

  # hd: python/honest-mutation/honest-mutation-capture.hd::capture_change
  # spec: 9.7.5
  Scenario: capture_change copies the candidate and takes the run outcome
    Given candidate: Candidate with splice NOTHING and outcome: Outcome | NOTHING caught
    When capture_change is called
    Then the ObservedChange copies the candidate's unit, change kind, span, location, original, replacement and label, with observation caught and cause NOTHING

  # hd: python/honest-mutation/honest-mutation-capture.hd::capture_change
  # spec: 9.7.5
  Scenario: capture_change lets the splice outcome win and marks an unstarted change not_run
    Given a candidate with splice unspliced no_change and a caught outcome, and a candidate with splice NOTHING and outcome NOTHING
    When capture_change is called for each
    Then the first is unspliced with no_change and the second is not_run

  # hd: python/honest-mutation/honest-mutation-capture.hd::capture_run
  # spec: 9.7.3, 9.7.5
  Scenario: capture_run keeps one entry per candidate by position
    Given baseline: BaselineOutcome passed and candidates: list<Candidate> of three, two sharing one label, and outcomes: dict<int, Outcome> giving position 0 caught and position 1 survived and unparsed: list<str> naming one unit and gate_status: int 1 and stopped: IncompleteCause | NOTHING interrupted
    When capture_run is called
    Then changes holds three entries in candidate order, caught, survived and not_run
    And baseline, unparsed, gate_status and stopped are carried unchanged

  # hd: python/honest-mutation/honest-mutation-capture.hd::capture_run
  # spec: 9.7.3
  Scenario: capture_run keeps the inventory when the baseline did not pass
    Given baseline failed and two candidates with splice NOTHING and empty outcomes and no unparsed unit and gate_status 1 and stopped NOTHING
    When capture_run is called
    Then changes holds both candidates as not_run

  # hd: python/honest-mutation/honest-mutation-capture.hd::capture_change
  # spec: 9.6, 9.7.5
  Scenario: capture_change keeps the law only for caught
    Given candidate: Candidate and outcome: Outcome | NOTHING and law: str | NOTHING naming a law, for caught, survived, undecided, not_run and an unspliced candidate with a caught outcome
    When capture_change is called for each
    Then only the caught ObservedChange carries the law

  # hd: python/honest-mutation/honest-mutation-capture.hd::capture_run
  # spec: 9.6, 9.7.5
  Scenario: capture_run reads laws by position
    Given laws: dict<int, str> naming position 0 and candidates: list<Candidate> of two caught changes sharing one label
    When capture_run is called
    Then position 0 carries the law and position 1 has law NOTHING

  # hd: python/honest-mutation/honest-mutation-capture.hd::suite_outcome
  # spec: 9.6
  Scenario: suite_outcome never counts a fixture fault as caught
    Given ending fixture_fault and errno: int | NOTHING that is NOTHING
    When suite_outcome is called
    Then it is undecided harness_fault

  # hd: python/honest-mutation/honest-mutation-report.hd::open_report
  # spec: 9.7.1
  Scenario: open_report returns the arguments unchanged and touches nothing without the report option
    Given args: list<str> holding "check" and "persist:query.py" and root: str and bounds: Bounds
    When open_report is called
    Then the session request has requested false, path NOTHING, selectors "check" then "persist:query.py", and no fault
    And the session fault is NOTHING and frozen is NOTHING
    And no file is read and no file is written

  # hd: python/honest-mutation/honest-mutation-report.hd::open_report
  # spec: 9.7.1, 9.7.3
  Scenario: open_report opens a valid request through begin_report
    Given args: list<str> holding "--evidence-report=out.json" and "check" and root: str with readable run inputs and bounds: Bounds
    When open_report is called
    Then it returns the begin_report session with frozen inputs for module check
    And out.json holds an incomplete report with cause interrupted

  # hd: python/honest-mutation/honest-mutation-report.hd::open_report
  # spec: 9.7.1
  Scenario: open_report returns the request fault of an invalid request and touches nothing
    Given args: list<str> holding in turn a report option with wrong syntax, a report option and no selector, and a report option and two selectors, and root: str and bounds: Bounds
    When open_report is called for each
    Then each session's fault equals its request fault and frozen is NOTHING
    And no file is read and no file is written

  # hd: python/honest-mutation/honest-mutation-report.hd::finish_report
  # spec: 9.7.1
  Scenario: finish_report keeps the legacy gate status when no report was requested
    Given session: ReportSession with requested false and capture: RunCapture with gate_status 0, then gate_status 1
    When finish_report is called for each
    Then it returns 0 and then 1
    And it writes no report and prints no notice

  # hd: python/honest-mutation/honest-mutation-report.hd::finish_report
  # spec: 9.7.1
  Scenario: finish_report returns the gate status when the requested report is written in full
    Given session: ReportSession with a valid request and no fault and capture: RunCapture with gate_status 1 and a writable report path
    When finish_report is called
    Then it returns 1 and the report is at the requested path

  # hd: python/honest-mutation/honest-mutation-report.hd::finish_report
  # spec: 9.7.1
  Scenario: finish_report returns 3 when the requested report cannot be written, for a passed and a failed gate
    Given session: ReportSession with a valid request whose path cannot be written and capture: RunCapture with gate_status 0, then gate_status 1
    When finish_report is called for each
    Then it returns 3 for each, which differs from success 0 and gate failure 1
    And each prints one line "mutate: report not written: write_failed: " followed by a remedy to stderr

  # hd: python/honest-mutation/honest-mutation-report.hd::finish_report
  # spec: 9.6, 9.7.1
  Scenario: finish_report keeps the publication status when its notice is lost
    Given a requested session whose report cannot be written, then one with a session fault, with capture gate_status 0 and 1, and a stderr that cannot be written
    When finish_report is called for each
    Then each call returns 3 and nothing is raised

  # hd: python/honest-mutation/honest-mutation-report.hd::main
  # spec: 9.7.8
  Scenario: main returns the status of each comparison answer
    Given argv: list<str> holding "compare" and two report paths, for report pairs that compare held, revived, unproven and not_comparable
    When main is called for each
    Then it returns 0, 10, 11 and 12 respectively

  # hd: python/honest-mutation/honest-mutation-report.hd::main
  Scenario: main returns 3 for wrong arguments
    Given argv: list<str> holding "compare" and one path
    When main is called
    Then it returns 3

  # hd: python/honest-mutation/honest-mutation-report.hd::begin_report
  # spec: 9.7.1, 9.7.4
  Scenario: begin_report freezes the inputs and replaces an older report with an incomplete placeholder
    Given args: list<str> holding a valid report option and one selector and root: str and bounds: Bounds, with an older complete report at the requested path
    When begin_report is called
    Then the session holds the frozen inputs and no fault
    And the requested path holds an incomplete report with cause interrupted, and the older complete report is gone

  # hd: python/honest-mutation/honest-mutation-report.hd::begin_report
  Scenario: begin_report records an unreadable input as the session fault without stopping the gate
    Given args: list<str> holding a valid report option and one selector and root: str with an unreadable run input and bounds: Bounds
    When begin_report is called
    Then it returns a session whose fault has problem input_unreadable
    And it raises nothing

  # hd: python/honest-mutation/honest-mutation-report.hd::begin_report
  Scenario: begin_report writes no placeholder for a malformed set-aside record
    Given args: list<str> holding a valid report option and one selector and root: str whose set-aside record is malformed and bounds: Bounds, with an older report at the requested path
    When begin_report is called
    Then the session fault has problem set_aside_malformed and frozen is NOTHING
    And no placeholder is written, the older report remains, and nothing is raised
    And a record that is valid JSON with a surrogate code point in a reason gives the same

  # hd: python/honest-mutation/honest-mutation-report.hd::begin_report
  Scenario: begin_report does not keep a failed first write
    Given args: list<str> holding a valid report option whose path cannot be written and one selector and root: str and bounds: Bounds
    When begin_report is called
    Then the session fault is NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::begin_report
  # spec: 9.7.1
  Scenario: begin_report calls no reader or writer for an invalid request
    Given args: list<str> holding an invalid report request and root: str and bounds: Bounds, with an older report on disk
    When begin_report is called
    Then the session fault is the Fault that parse_report_option gives and frozen is NOTHING
    And no reader and no writer is called, nothing is printed and the older report is unchanged

  # hd: python/honest-mutation/honest-mutation-report.hd::publish_report
  # spec: 9.7.1
  Scenario: publish_report calls nothing else when no report was requested
    Given session: ReportSession with requested false and capture: RunCapture with gate_status 1
    When publish_report is called
    Then it returns 1, reads no input, writes no report and prints no notice

  # hd: python/honest-mutation/honest-mutation-report.hd::publish_report
  Scenario: publish_report prints the notice and returns 3 for a session fault
    Given session: ReportSession with a fault of problem input_unreadable and capture: RunCapture with gate_status 0
    When publish_report is called
    Then it prints the notice for that fault and returns 3
    And it writes no report

  # hd: python/honest-mutation/honest-mutation-report.hd::publish_report
  # spec: 9.7.1, 9.7.4
  Scenario: publish_report rereads the inputs and writes the final report over the placeholder
    Given session: ReportSession with frozen inputs and no fault and capture: RunCapture for a finished run with gate_status 0
    When publish_report is called
    Then it reads the run inputs a second time, writes the report over the placeholder and returns 0

  # hd: python/honest-mutation/honest-mutation-report.hd::publish_report
  # spec: 9.7.1
  Scenario: publish_report reports a failed final write apart from the gate verdict
    Given session: ReportSession with no fault whose final write fails and capture: RunCapture with gate_status 1
    When publish_report is called
    Then it prints the write_failed notice and returns 3, not 1

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_files
  # spec: 9.7.8
  Scenario: compare_files reads the two reports and writes the comparison
    Given argv: list<str> holding "compare" and the paths of two complete reports of one module in which every earlier caught change is caught later
    When compare_files is called
    Then it reads those two files and nothing else, writes the encoded comparison to stdout and returns 0

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_files
  Scenario: compare_files refuses wrong arguments without reading a file
    Given argv: list<str> holding "compare" and three paths
    When compare_files is called
    Then it prints the bad_arguments notice and returns 3 without a read

  # hd: python/honest-mutation/honest-mutation-report.hd::read_run_files
  # spec: 9.7.4
  Scenario: read_run_files reads exactly the declared run inputs as bytes
    Given root: str holding honest-*/src Python files, a module conformance directory with a fixture and a __pycache__ file, mutants_setaside.json, the module and workspace pyproject.toml, uv.lock, mutate.py and a mutate_*.py file directly under root, for tree-sitter-honest-hd and tree-sitter-honest-jinja their grammar.js, setup.py, pyproject.toml, files under src/ and bindings/, compiled .so, .pyd and .o files and a __pycache__ file, and an unrelated notes file, and module: str
    When read_run_files is called
    Then contents holds the exact bytes of every .py file under honest-*/src, every conformance file outside __pycache__, the set-aside record, both pyproject.toml files and uv.lock
    And it holds mutate.py, the mutate_*.py file and the listed grammar sources, each with kind loaded_source
    And it holds no __pycache__ file, none of the compiled files placed under root and not the notes file, and fault is NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::read_run_files
  Scenario: read_run_files turns an unreadable input into a fault without exception text
    Given root: str with one run input that cannot be read and module: str
    When read_run_files is called
    Then fault has problem input_unreadable and holds no exception message, traceback or source text
    And it raises nothing

  # hd: python/honest-mutation/honest-mutation-report.hd::read_run_files
  # spec: 9.7.4
  Scenario: read_run_files reports an absent set-aside record as NOTHING without a fault
    Given root: str with every other run input readable and no conformance/mutants_setaside.json for module: str, so reading it answers file not found
    When read_run_files is called
    Then set_aside is NOTHING, set_aside_read is NOTHING and fault is NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::read_run_files
  # spec: 9.7.4
  Scenario: read_run_files holds the exact bytes and the defect of a set-aside record that is not JSON
    Given root: str with every run input readable and module: str whose conformance/mutants_setaside.json holds bytes that are not JSON
    When read_run_files is called
    Then set_aside holds those exact bytes and fault is NOTHING
    And set_aside_read has value NOTHING and defect not_json
    And contents holds the same bytes under the record's path, and kinds also has that path

  # hd: python/honest-mutation/honest-mutation-report.hd::read_run_files
  # spec: 9.7.4
  Scenario: read_run_files gives input_unreadable for a present set-aside record that cannot be read
    Given root: str with every other run input readable and module: str whose conformance/mutants_setaside.json is present and cannot be read
    When read_run_files is called
    Then fault has problem input_unreadable, and the record is not treated as absent
    And it raises nothing

  # hd: python/honest-mutation/honest-mutation-report.hd::read_run_files
  # spec: 9.7.4, 9.7.7
  Scenario: read_run_files decodes the set-aside record without judging its shape
    Given root: str and module: str whose set-aside record in turn is a JSON array, the JSON word null, not UTF-8, an object that repeats a key and a value nested beyond the runtime's limit
    When read_run_files is called for each
    Then the array has a value and no defect, and null has value NOTHING and defect NOTHING
    And the others have defects not_utf8, repeated_key and too_deep
    And fault is NOTHING and nothing is raised for each

  # hd: python/honest-mutation/honest-mutation-report.hd::read_run_files
  # spec: 9.7.4
  Scenario: read_run_files skips an absent listed runner or grammar source and faults an unreadable one
    Given root: str with no mutate.py and no setup.py in one grammar package, then a root where a listed grammar source is present and cannot be read, and module: str
    When read_run_files is called for each
    Then the first has fault NOTHING and does not list the absent files
    And the second has fault problem input_unreadable

  # hd: python/honest-mutation/honest-mutation-report.hd::read_run_files
  # spec: 9.7.4
  Scenario: read_run_files carries each identified parser binary under a path-free role label
    Given root: str and module: str in a process where honest_parse loads tree_sitter._binding and tree_sitter_python._binding as readable compiled extension files
    When read_run_files is called
    Then contents holds each file's exact bytes under artifact:tree_sitter._binding and artifact:tree_sitter_python._binding, with kind parser_artifact
    And no artifact label holds a directory or file name, unverified_artifacts is empty and fault is NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::read_run_files
  # spec: 9.7.4
  Scenario: read_run_files lists a required parser binary it cannot identify as unverified and not as a fault
    Given root: str and module: str in a process where tree_sitter_python._binding in turn is not loaded as a compiled extension file and has a file that cannot be read
    When read_run_files is called for each
    Then unverified_artifacts holds artifact:tree_sitter_python._binding
    And fault is NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::read_run_files
  # spec: 9.7.4
  Scenario: read_run_files records an unreadable parser binary that is not required as unknown
    Given root: str and module: str in a process with a loaded compiled tree_sitter_* binding that is not one of the two required names and whose file cannot be read
    When read_run_files is called
    Then its label is in kinds with kind parser_artifact and is not in contents
    And it is not in unverified_artifacts and fault is NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::read_trees
  # spec: 9.7.4, 9.7.6
  Scenario: read_trees gives a clean root for each source of the module under test
    Given files: RunFiles holding two clean Python sources of module: str, one with no definition, and sources of other kinds
    When read_trees is called
    Then it returns one UnitTree under each of the two source paths, each with a root and gap NOTHING
    And it returns none for any other input

  # hd: python/honest-mutation/honest-mutation-report.hd::read_trees
  # spec: 9.7.6
  Scenario: read_trees gives a gap and no root for a source that does not parse cleanly
    Given files: RunFiles with module sources that in turn are not UTF-8, hold a syntax error and omit a token the parser reports as missing, and module: str
    When read_trees is called for each
    Then the gaps are not_utf8, syntax_error and syntax_error
    And each root is NOTHING and nothing is raised

  # hd: python/honest-mutation/honest-mutation-report.hd::read_runtime
  # spec: 9.7.4
  Scenario: read_runtime returns the interpreter identity
    Given no input
    When read_runtime is called
    Then implementation is sys.implementation.name and version is the three-part interpreter version
    And it reads no environment variable

  # hd: python/honest-mutation/honest-mutation-report.hd::read_report
  Scenario: read_report returns the bytes of a readable report and NOTHING otherwise
    Given path: str of a readable report file, then of a readable file that is not JSON, then of a missing file
    When read_report is called for each
    Then the first ReportRead has the file's exact bytes as data and a document with the decoded value and no defect
    And the second has the exact bytes and a document with value NOTHING and defect not_json
    And the third has data NOTHING and document NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::read_report
  Scenario: read_report names the defect of external report bytes without raising
    Given path: str of files that in turn are not UTF-8, repeat an object key, nest beyond the runtime's limit and hold only the JSON word null
    When read_report is called for each
    Then the document defects are not_utf8, repeated_key and too_deep, each with value NOTHING
    And the null file has value NOTHING and defect NOTHING
    And data holds the exact bytes each time and nothing is raised

  # hd: python/honest-mutation/honest-mutation-report.hd::parse_report_option
  Scenario: parse_report_option separates one accepted option from one selector
    Given args: list<str> holding "--evidence-report=out.json" and "check:rules.py"
    When parse_report_option is called
    Then requested is true, path is "out.json", selectors is "check:rules.py" and fault is NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::parse_report_option
  Scenario: parse_report_option leaves arguments without the option unchanged
    Given args: list<str> holding "persist" and "check" and "--verbose"
    When parse_report_option is called
    Then requested is false, path is NOTHING, selectors holds the three arguments in their order and fault is NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::parse_report_option
  Scenario: parse_report_option faults an empty or repeated option and a wrong selector count
    Given args: list<str> with "--evidence-report=" and one selector, args with two report options and one selector, args with one report option and no selector, and args with one report option and two selectors
    When parse_report_option is called for each
    Then the first two have fault problem bad_option and the last two have fault problem selector_count
    And each has requested true and path NOTHING
    And each keeps as selectors the other arguments, unchanged and in their order

  # hd: python/honest-mutation/honest-mutation-report.hd::parse_report_option
  Scenario: parse_report_option faults the bare option
    Given args: list<str> holding "--evidence-report" and "check"
    When parse_report_option is called
    Then requested is true, path is NOTHING and fault has problem bad_option
    And selectors is "check"

  # hd: python/honest-mutation/honest-mutation-report.hd::parse_report_option
  Scenario: parse_report_option reports bad_option ahead of selector_count
    Given args: list<str> with a bare report option and no selector, args with "--evidence-report=" and two selectors, and args with two report options and no selector
    When parse_report_option is called for each
    Then each has fault problem bad_option, not selector_count, and path NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::parse_report_option
  # spec: 9.7.1
  Scenario: parse_report_option faults a path holding a NUL character
    Given args: list<str> holding a report option whose path holds a NUL character, and one selector
    When parse_report_option is called
    Then fault has problem bad_option, path is NOTHING and selectors is unchanged

  # hd: python/honest-mutation/honest-mutation-report.hd::freeze_inputs
  # spec: 9.7.4, 9.7.7
  Scenario: freeze_inputs digests every input and lists every source unit of the module
    Given request: ReportRequest selecting "check:rules.py" and files: RunFiles holding rules.py, a second source of the module, a conformance file, the set-aside record and uv.lock and runtime: Runtime and trees: dict<str, UnitTree> with a clean root for both sources
    When freeze_inputs is called
    Then files holds one 64-character lowercase hexadecimal digest per input over its exact bytes, under root-relative forward-slash paths
    And units lists both module sources with their definitions, rules.py in scope and the other not in scope
    And dependency_sha256 is the digest of uv.lock and approvals is the object that set_aside_read decoded
    And generator_sha256 is the SHA-256 of the UTF-8 compact JSON array of the sorted [path, digest] pairs of the honest_test sources

  # hd: python/honest-mutation/honest-mutation-report.hd::freeze_inputs
  Scenario: freeze_inputs gives empty approvals for an absent set-aside record
    Given request: ReportRequest and files: RunFiles with set_aside and set_aside_read NOTHING and runtime: Runtime and trees: dict<str, UnitTree>
    When freeze_inputs is called
    Then approvals is an empty dictionary, not NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::freeze_inputs
  Scenario: freeze_inputs gives NOTHING approvals for a malformed set-aside record
    Given request: ReportRequest and runtime: Runtime and trees: dict<str, UnitTree> and files: RunFiles whose set_aside_read in turn has defect not_utf8, not_json, repeated_key and too_deep, or a value that is an array, null, an object with a non-string value, and an object with a surrogate code point in a key and in a value
    When freeze_inputs is called for each
    Then approvals is NOTHING for each and nothing is raised

  # hd: python/honest-mutation/honest-mutation-report.hd::freeze_inputs
  # spec: 9.7.6
  Scenario: freeze_inputs records NOTHING definitions for a unit without a clean root
    Given request: ReportRequest and files and runtime and trees where one module source has a gap and another has a clean root and no definition
    When freeze_inputs is called
    Then the first unit is listed with its digest and definitions NOTHING
    And the second has definitions as the empty list

  # hd: python/honest-mutation/honest-mutation-report.hd::freeze_inputs
  # spec: 9.7.4
  Scenario: freeze_inputs gives a null digest to a parser binary recorded as unknown
    Given request: ReportRequest and runtime: Runtime and trees and files: RunFiles whose kinds names a parser artifact label that contents does not hold
    When freeze_inputs is called
    Then files lists that label with kind parser_artifact and sha256 NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::list_definitions
  # spec: 9.7.6
  Scenario: list_definitions lists every function and class definition with its span and digest
    Given source: bytes holding a decorated function, a class with one method and a module-level assignment, and root: Node the clean root of those bytes
    When list_definitions is called
    Then it returns three definitions, for the function, the class and the method, each with its byte span and the SHA-256 of exactly those bytes
    And the decorator is outside the function's span, the assignment is not listed and no name is recorded

  # hd: python/honest-mutation/honest-mutation-report.hd::build_entries
  # spec: 9.7.5
  Scenario: build_entries keeps the full inventory in the order given
    Given frozen: Frozen and changes: list<ObservedChange> with one change of each observation caught, survived, undecided, unspliced and not_run
    When build_entries is called
    Then it returns five entries in the same order, each copying its observation and cause
    And no caught, unspliced or not_run change is dropped, and every approval is NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::build_entries
  # spec: 9.7.5
  Scenario: build_entries keeps a worker failure as undecided with harness_fault
    Given frozen: Frozen and changes: list<ObservedChange> with one change observed undecided with cause harness_fault and one observed caught
    When build_entries is called
    Then the first entry stays undecided with harness_fault and is not caught
    And the second stays caught with cause NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::build_entries
  # spec: 9.7.6
  Scenario: build_entries gives a located change a span identity and an anchor in the smallest definition
    Given frozen: Frozen listing a method inside a class and changes: list<ObservedChange> with a verified span inside the method
    When build_entries is called
    Then the identity has that span, the unit digest, the original and replacement digests and no generator evidence digest
    And the anchor has the method's digest and the replaced range counted from the method's start

  # hd: python/honest-mutation/honest-mutation-report.hd::build_entries
  # spec: 9.7.6
  Scenario: build_entries never estimates a span for unlocated changes and lists equal ones separately
    Given frozen: Frozen and changes: list<ObservedChange> holding two equal changes with span NOTHING and a location description
    When build_entries is called
    Then it returns two entries, each with identity span NOTHING, the generator evidence digest and anchor NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::build_entries
  # spec: 9.7.6
  Scenario: build_entries gives no anchor in a unit with NOTHING definitions
    Given frozen: Frozen with a unit whose definitions are NOTHING and changes: list<ObservedChange> with a verified span in that unit
    When build_entries is called
    Then the entry has its span identity with the unit digest and anchor NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::build_entries
  # spec: 9.7.4, 9.7.6
  Scenario: build_entries still lists a change in a unit that was not frozen
    Given frozen: Frozen and changes: list<ObservedChange> with one change whose unit is not among the frozen units
    When build_entries is called
    Then the entry is listed with identity unit_sha256 NOTHING and anchor NOTHING, copying its observation and cause

  # hd: python/honest-mutation/honest-mutation-report.hd::digest_generator_evidence
  # spec: 9.7.6
  Scenario: digest_generator_evidence length-prefixes present values and marks absent ones
    Given change: ObservedChange with change_kind "k", location NOTHING, original "" and replacement "x"
    When digest_generator_evidence is called
    Then it returns the SHA-256 of these bytes in order: 01, eight big-endian bytes for 1, "k", then 00, then 01 and eight zero bytes, then 01, eight big-endian bytes for 1, "x"
    And a change whose location is "" instead of NOTHING has a different digest

  # hd: python/honest-mutation/honest-mutation-report.hd::apply_approvals
  # spec: 9.7.5, 9.7.7
  Scenario: apply_approvals marks a recorded change by the reason digest only
    Given entries: list<Entry> and changes: list<ObservedChange> in one order and approvals: dict<str, str> naming the label of the first change with a reason that quotes source
    When apply_approvals is called
    Then the first entry has an approval whose reason_sha256 is over the UTF-8 bytes of the reason, and the second entry has none
    And no label and no reason text appears in any entry, and no observation changes

  # hd: python/honest-mutation/honest-mutation-report.hd::apply_approvals
  # spec: 9.7.7
  Scenario: apply_approvals assigns no identifier from the present record
    Given entries and changes and approvals: dict<str, str> mapping one change's label to the reason "see rules.py line 4"
    When apply_approvals is called
    Then that approval holds only reason_sha256 over the reason bytes, with no identifier field

  # hd: python/honest-mutation/honest-mutation-report.hd::apply_approvals
  Scenario: apply_approvals marks a harness fault without excusing it
    Given entries and changes holding one undecided change with cause harness_fault and approvals naming its label
    When apply_approvals is called
    Then the entry is marked approved and stays undecided with harness_fault

  # hd: python/honest-mutation/honest-mutation-report.hd::placeholder_report
  # spec: 9.7.3
  Scenario: placeholder_report is incomplete with no entries, baseline or verdict
    Given frozen: Frozen and bounds: Bounds
    When placeholder_report is called
    Then complete is false, incomplete_cause is interrupted, entries is empty, baseline is NOTHING and gate_verdict is NOTHING
    And format_major is 1 and format_minor is 1
    And unverified_artifacts holds the frozen unverified_artifacts

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.3, 9.7.5
  Scenario: assemble_report reports a complete run with the gate verdict in its own field
    Given frozen: Frozen and after: RunFiles with equal digests and file set and bounds: Bounds and capture: RunCapture with a passed baseline, no stop and no unparsed unit and entries: list<Entry> with no not_run entry, for gate_status 0, then 1
    When assemble_report is called for each
    Then complete is true and incomplete_cause is NOTHING, and gate_verdict is passed, then failed

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.3, 9.7.5
  Scenario: assemble_report names an unreadable inventory and estimates nothing
    Given frozen and after and bounds and capture: RunCapture whose unparsed names one unit in scope and entries for the other units
    When assemble_report is called
    Then complete is false with cause inventory_unavailable, units_without_inventory holds that path with its frozen digest, and no entry is made for it

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.3
  Scenario: assemble_report takes the first cause that applies
    Given captures that in turn carry stopped harness_fault, a failed baseline, an undecided baseline, an unparsed unit, a changed input digest, two located entries with one identity, and a not_run entry, each also carrying the conditions that follow it in this list
    When assemble_report is called for each
    Then the causes are harness_fault, baseline_failed, baseline_undecided, inventory_unavailable, inputs_changed, harness_fault and interrupted
    And units_without_inventory lists the unparsed unit whichever cause comes first
    And every entry is kept in order with its own observation, whichever cause is named

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.3, 9.7.6
  Scenario: assemble_report finds a repeated identity across differing generator evidence and keeps every entry
    Given an otherwise complete run with capture.gate_status 1 whose entries: list<Entry> hold two located entries of equal unit, unit digest, change kind, span, original digest and replacement digest that differ in generator_evidence_sha256, anchor, observation, cause, approval and shared_run
    When assemble_report is called
    Then complete is false with cause harness_fault
    And both entries are kept in order, each with its own values

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.6
  Scenario: assemble_report stays complete for equal unlocated entries
    Given an otherwise complete run whose entries hold two equal entries with span NOTHING
    When assemble_report is called
    Then complete is true and both entries are listed

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.4
  Scenario: assemble_report treats an added or removed input file as changed inputs
    Given frozen and after: RunFiles with equal digests for the shared files and one file more, and bounds and capture and entries of an otherwise complete run
    When assemble_report is called
    Then complete is false with cause inputs_changed

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.3, 9.7.4
  Scenario: assemble_report separates an unreadable second read from changed inputs
    Given frozen: Frozen and bounds: Bounds and capture: RunCapture and entries: list<Entry> of an otherwise complete run, with after: RunFiles in turn carrying a fault of problem input_unreadable, readable but lacking one frozen file, and readable but holding one new file
    When assemble_report is called for each
    Then the first is incomplete with cause harness_fault and the other two with cause inputs_changed

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.3
  Scenario: assemble_report ranks an unreadable second read after the inventory and before changed inputs
    Given frozen and bounds and entries and after: RunFiles with a fault and a differing file set, with capture that in turn has one unparsed unit and none
    When assemble_report is called for each
    Then the first cause is inventory_unavailable and the second is harness_fault

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.5
  Scenario: assemble_report gives an incomplete run with status 0 no verdict
    Given frozen and after and bounds and capture: RunCapture with gate_status 0 and an entry observed not_run and entries
    When assemble_report is called
    Then complete is false and gate_verdict is NOTHING, never passed

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.5, 9.7.7
  Scenario: assemble_report lists set-aside records that match no entry by digest
    Given frozen: Frozen whose approvals name one label no entry matches, and after and bounds and capture and entries
    When assemble_report is called
    Then unmatched_approvals holds one approval with the reason digest, and neither the label nor the reason text

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.3, 9.7.4
  Scenario: assemble_report is incomplete for a change or unparsed path in a unit that was not frozen
    Given an otherwise complete run where in turn an entry's change names a unit that was not frozen, and capture.unparsed names a path that was not frozen
    When assemble_report is called for each
    Then the first is incomplete with cause inputs_changed
    And the second is incomplete with cause inventory_unavailable and lists that path in units_without_inventory with digest NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.3, 9.7.4
  Scenario: assemble_report names an unverified artifact as the cause and keeps the observed verdict
    Given an otherwise complete run where frozen, then after, then both hold an unverified artifact label, for gate_status 0, then 1
    When assemble_report is called for each
    Then complete is false with cause artifact_identity_unverified, never harness_fault
    And gate_verdict is passed for gate_status 0 and failed for 1
    And unverified_artifacts is the sorted union of the frozen and after labels and every observation is unchanged

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.3
  Scenario: assemble_report ranks an unverified artifact below every other cause
    Given runs with gate_status 0 holding an unverified artifact together with, in turn, a stop, a failed baseline, an undecided baseline, an unparsed unit, a faulted second read, a changed input, two located entries of one identity and a not_run entry
    When assemble_report is called for each
    Then each cause is the other condition's own cause and not artifact_identity_unverified
    And each gate_verdict is NOTHING, and unverified_artifacts still names the label

  # hd: python/honest-mutation/honest-mutation-report.hd::assemble_report
  # spec: 9.7.4
  Scenario: assemble_report leaves unverified labels out of the changed-input comparison
    Given an otherwise complete run where a required artifact label is digested in frozen, listed in after.unverified_artifacts and absent from after.contents, and every other input is equal
    When assemble_report is called
    Then incomplete_cause is artifact_identity_unverified and not inputs_changed

  # hd: python/honest-mutation/honest-mutation-report.hd::encode_report
  # spec: 9.7.2, 9.7.4
  Scenario: encode_report writes canonical JSON bytes
    Given report: Report of format 1.0 with only NOTHING and a non-ASCII module name
    When encode_report is called
    Then the bytes are UTF-8 JSON with sorted keys, no spaces after comma or colon, non-ASCII escaped and one final newline
    And only is null, and the format is the object "format" with keys "major" and "minor"

  # hd: python/honest-mutation/honest-mutation-report.hd::report_status
  # spec: 9.7.1
  Scenario: report_status returns the gate status or 3
    Given session: ReportSession and gate_status: int and result: WriteResult for these cases: not requested; requested, no fault and written, with gate_status 0 and 1; requested, no fault and not written; requested with a session fault and written
    When report_status is called for each
    Then it returns the gate status for the first three and 3 for the last two

  # hd: python/honest-mutation/honest-mutation-report.hd::parse_compare_args
  Scenario: parse_compare_args accepts exactly compare and two paths
    Given argv: list<str> holding "compare" "a.json" "b.json", then argv with one path, three paths, and another first word
    When parse_compare_args is called for each
    Then the first has earlier "a.json", later "b.json" and no fault
    And each of the others has fault problem bad_arguments with earlier NOTHING and later NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::parse_compare_args
  # spec: 9.7.8
  Scenario: parse_compare_args refuses a path holding a NUL character
    Given argv: list<str> holding "compare" and two paths of which the first, then the second, holds a NUL character
    When parse_compare_args is called for each
    Then fault has problem bad_arguments with earlier NOTHING and later NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::parse_compare_args
  Scenario: parse_compare_args refuses an argv too short to name two paths
    Given argv: list<str> that is empty, then holding only "compare"
    When parse_compare_args is called for each
    Then each has fault problem bad_arguments with earlier NOTHING and later NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  # spec: 9.7.2
  Scenario: decode_report reads a valid report and ignores unknown fields of a later minor version
    Given read: ReportRead of a valid format 1.0 report, then of a format 1.1 report with one unknown field, then of a format 1.0 report with one unknown field
    When decode_report is called for each
    Then each returns a report with the declared fields

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  # spec: 9.7.2, 9.7.3
  Scenario: decode_report refuses unreadable and invalid documents
    Given read: ReportRead that in turn has data NOTHING, a document defect of not_utf8, not_json, repeated_key and too_deep, a missing required field, a wrong type, a word outside its vocabulary and format major 2
    When decode_report is called for each
    Then report is NOTHING for each and nothing is raised

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  Scenario: decode_report digests the exact bytes read, also for a refused document
    Given read: ReportRead of a valid report, then of truncated JSON, then of a report of format major 2
    When decode_report is called for each
    Then sha256 is the lowercase hexadecimal SHA-256 of the exact bytes in data for each, with report NOTHING for the last two

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  Scenario: decode_report gives no digest when no bytes were read
    Given read: ReportRead with data NOTHING and document NOTHING
    When decode_report is called
    Then report is NOTHING and sha256 is NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  Scenario: decode_report refuses bytes with no document or a document that is no object
    Given read: ReportRead with data the bytes "[]" and document NOTHING, then with the same data and a document with no defect whose value is an empty array
    When decode_report is called for each
    Then report is NOTHING for each and sha256 is the digest of data

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  # spec: 9.7.6
  Scenario: decode_report refuses a complete report with two located entries of one identity
    Given read: ReportRead that in turn holds a report marked complete with two located entries of one identity, a report marked complete with two equal unlocated entries, and an incomplete report with two located entries of one identity
    When decode_report is called for each
    Then the first has report NOTHING
    And the other two return their reports with both entries

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  # spec: 9.7.3, 9.7.6
  Scenario: decode_report refuses a repeated identity whatever the entries' other values
    Given read: ReportRead of a report marked complete, then of an incomplete report with cause artifact_identity_unverified and one named artifact, each holding two located entries of equal unit, unit digest, change kind, span, original digest and replacement digest that differ in generator_evidence_sha256, anchor, observation and approval
    When decode_report is called for each
    Then report is NOTHING for each

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  # spec: 9.7.6
  Scenario: decode_report keeps repeats in a report incomplete for another cause
    Given read: ReportRead of a report incomplete with cause harness_fault holding two located entries of one identity with differing observations, then of a report with cause artifact_identity_unverified, one named artifact and two equal unlocated entries
    When decode_report is called for each
    Then each returns its report with both entries and their own observations

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  # spec: 9.7.2
  Scenario: decode_report refuses a surrogate code point in any string
    Given read: ReportRead of otherwise valid reports that hold a lone surrogate in turn in the module name, in a file path and in the value of an unknown field
    When decode_report is called for each
    Then report is NOTHING for each and nothing is raised

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  # spec: 9.7.2, 9.7.3
  Scenario: decode_report accepts null definitions and keeps null unit digests to incomplete reports
    Given read: ReportRead of a complete report with a unit whose definitions are null, then of an incomplete report with a null unit_sha256 and a null units_without_inventory digest, then of complete reports holding each of those two nulls
    When decode_report is called for each
    Then the first two return their reports with the nulls as NOTHING
    And the complete reports with a null digest have report NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  # spec: 9.7.2, 9.7.3
  Scenario: decode_report refuses records that contradict an unverified artifact
    Given read: ReportRead that in turn holds a complete report naming an unverified artifact, an incomplete report with cause artifact_identity_unverified and no named artifact, an incomplete report with another cause and the verdict passed, and a null file digest on a kind other than parser_artifact
    When decode_report is called for each
    Then report is NOTHING for each and nothing is raised

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  # spec: 9.7.2, 9.7.3
  Scenario: decode_report reads a passed artifact-unverified report and a null parser artifact digest
    Given read: ReportRead of an incomplete report with cause artifact_identity_unverified, one named artifact and the verdict passed, then of a complete report with a null digest on a parser_artifact file
    When decode_report is called for each
    Then each returns its report with those values

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.8
  Scenario: compare_reports answers held only when every earlier caught entry is held
    Given earlier: Decoded and later: Decoded, complete reports of one module, where every earlier caught entry is caught later and one earlier survived entry still survives
    When compare_reports is called
    Then the answer is held and not_held is empty

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.8
  Scenario: compare_reports answers revived when any caught change now survives, even with better totals
    Given earlier and later where one earlier caught change survives later with an approval, one has no match, and three earlier survivors are caught later
    When compare_reports is called
    Then the answer is revived and not_held lists the revived and the unaccounted entry

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.8
  Scenario: compare_reports answers unproven for unknown and unaccounted entries
    Given earlier: Decoded and later: Decoded, both marked complete, where earlier caught entries match later located undecided, unspliced and not_run entries and one matches nothing
    When compare_reports is called
    Then the matched ones are unknown, the unmatched one is unaccounted and the answer is unproven

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.8
  Scenario: compare_reports answers not_comparable for an absent or incomplete report or different modules
    Given pairs where one report is NOTHING, one report is incomplete, and the two modules differ
    When compare_reports is called for each
    Then the answer is not_comparable for each

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.6, 9.7.8
  Scenario: compare_reports answers not_comparable for a report incomplete for a repeated identity
    Given earlier: Decoded and later: Decoded of one module where one report is incomplete with cause harness_fault and holds two located entries of one identity, first as earlier, then as later
    When compare_reports is called for each
    Then the answer is not_comparable and not_held is empty

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.6, 9.7.8
  Scenario: compare_reports gives unlocated entries to no rule
    Given earlier with a caught change and later whose only counterpart is unlocated and caught, and a second pair where both sides are unlocated with equal generator evidence digests
    When compare_reports is called for each
    Then the earlier entry is unaccounted and the answer is unproven for each

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.8
  Scenario: compare_reports records differing inputs without making the reports not_comparable
    Given earlier and later of one module with every caught change held and a differing conformance file digest, bound and generator digest
    When compare_reports is called
    Then the answer is held and differences records each differing value, the file by its path

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.4, 9.7.8
  Scenario: compare_reports names each differing value and sorts by field
    Given earlier: Decoded and later: Decoded that differ in generator_sha256, runtime.version, dependency_sha256, bounds.timeout_seconds 30 against 60, one file digest, one file present only later, and one unit in scope earlier and left out later
    When compare_reports is called
    Then differences holds exactly those values under fields generator_sha256, runtime.version, dependency_sha256, bounds.timeout_seconds, "file:" followed by each path, and "scope:" followed by the unit path, sorted by field
    And the timeout values are "30" and "60", file values are digests, scope values are in_scope and left_out, and the earlier side of the added file is NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.8
  Scenario: compare_reports lists differences for decoded reports it cannot compare
    Given two decoded reports of different modules, then a decoded incomplete report with a later report whose bound differs
    When compare_reports is called for each
    Then each answer is not_comparable with not_held empty
    And differences names module for the first and the differing bounds field for the second

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  Scenario: compare_reports lists no differences when a report is missing
    Given earlier: Decoded whose report is NOTHING and later: Decoded holding a report, then the reverse
    When compare_reports is called for each
    Then the answer is not_comparable and differences and not_held are both empty

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.8
  Scenario: compare_reports answers unproven when two earlier entries compete for one later survivor
    Given earlier: Decoded and later: Decoded given directly to compare_reports, both marked complete and of one module, whose earlier report holds two caught entries of one identity and whose later report holds one survived entry of that identity
    When compare_reports is called
    Then both earlier entries are unaccounted with rule NOTHING, neither is revived and the answer is unproven

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.8
  Scenario: compare_reports keeps an exact pair when other candidates stay ambiguous through the later rules
    Given earlier: Decoded and later: Decoded given directly to compare_reports, both marked complete and of one module, whose earlier report holds one caught entry with an exact later caught counterpart, then two caught entries of one other identity with one later survived entry of that identity
    When compare_reports is called
    Then the exact pair is held and absent from not_held, the other two are unaccounted and the answer is unproven

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.8
  Scenario: compare_reports lists not_held in the order of the earlier entries
    Given earlier: Decoded and later: Decoded, complete reports of one module, whose earlier caught entries in order are one with no match, one matched by moved_unit to a later survivor, one matched exactly and still caught, and one matched exactly to a later undecided entry
    When compare_reports is called
    Then not_held lists the first, second and fourth in that order, as unaccounted, revived and unknown

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.8
  Scenario: compare_reports answers not_comparable for a passed report with an unverified artifact
    Given earlier: Decoded and later: Decoded of one module where one report is incomplete only for artifact_identity_unverified with the verdict passed, first as earlier, then as later
    When compare_reports is called for each
    Then the answer is not_comparable and not_held is empty

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.8
  Scenario: compare_reports applies the exact, moved unit and moved definition rules in one comparison
    Given earlier: Decoded and later: Decoded, complete reports of one module with definitions known for every unit, whose earlier report holds three caught entries in order: one with an exact later caught counterpart, one whose unit moved unchanged to another path with a later survived counterpart, and one whose definition moved with a later survived counterpart that neither earlier rule fits
    When compare_reports is called
    Then the answer is revived and the exact pair is held and absent from not_held
    And not_held lists the second entry as revived by moved_unit, then the third as revived by moved_definition

  # hd: python/honest-mutation/honest-mutation-report.hd::match_exact
  # spec: 9.7.8
  Scenario: match_exact pairs located entries with six equal identity values
    Given earlier: list<Entry> and later: list<Entry> with one located entry each of equal unit, unit digest, change kind, span, original digest and replacement digest
    When match_exact is called
    Then it returns one pairing with rule exact

  # hd: python/honest-mutation/honest-mutation-report.hd::match_exact
  Scenario: match_exact pairs nothing when any identity value differs or a span is absent
    Given later entries that each differ from the earlier entry in one of unit, unit digest, change kind, span, original digest or replacement digest, and an unlocated pair with equal generator evidence digests
    When match_exact is called for each
    Then it returns no pairing

  # hd: python/honest-mutation/honest-mutation-report.hd::match_exact
  # spec: 9.7.8
  Scenario: match_exact pairs only candidates that are one to one
    Given earlier: list<Entry> and later: list<Entry> holding one unique located pair, two earlier entries with the identity of one other later entry, and one earlier entry with the identity of two other later entries
    When match_exact is called
    Then it returns only the pairing of the unique pair, with rule exact

  # hd: python/honest-mutation/honest-mutation-report.hd::match_moved_unit
  # spec: 9.7.8
  Scenario: match_moved_unit relocates an entry whose unit moved unchanged
    Given earlier: list<Entry> and later: list<Entry> and earlier_units: list<Unit> and later_units: list<Unit> where one unit digest appears once on each side at different paths and the change kind, span, original and replacement digests are equal
    When match_moved_unit is called
    Then it returns one pairing with rule moved_unit

  # hd: python/honest-mutation/honest-mutation-report.hd::match_moved_unit
  # spec: 9.7.8
  Scenario: match_moved_unit pairs nothing when the unit digest is ambiguous or changed
    Given units where the unit digest appears twice on the later side, including a left-out unit, then twice on the earlier side, then a later unit with another digest
    When match_moved_unit is called for each
    Then it returns no pairing

  # hd: python/honest-mutation/honest-mutation-report.hd::match_moved_unit
  # spec: 9.7.8
  Scenario: match_moved_unit leaves two earlier entries that fit one later entry unpaired
    Given one unit digest appearing once in earlier_units: list<Unit> and once in later_units: list<Unit> at different paths, two entries in earlier: list<Entry> that both fit one entry in later: list<Entry> by unit digest, change kind, span, original and replacement digests
    When match_moved_unit is called
    Then it returns no pairing

  # hd: python/honest-mutation/honest-mutation-report.hd::match_moved_definition
  # spec: 9.7.8
  Scenario: match_moved_definition relocates an entry whose definition bytes are unchanged
    Given earlier and later entries with equal anchor, change kind, original digest and replacement digest but different spans, and earlier_units and later_units holding the anchor digest exactly once on each side
    When match_moved_definition is called
    Then it returns one pairing with rule moved_definition

  # hd: python/honest-mutation/honest-mutation-report.hd::match_moved_definition
  # spec: 9.7.8
  Scenario: match_moved_definition pairs nothing for an ambiguous or changed definition
    Given units where the anchor digest belongs to two definitions on one side, then an anchor digest that changed by one byte, then an entry with anchor NOTHING
    When match_moved_definition is called for each
    Then it returns no pairing

  # hd: python/honest-mutation/honest-mutation-report.hd::match_moved_definition
  # spec: 9.7.8
  Scenario: match_moved_definition leaves two earlier entries that fit one later entry unpaired
    Given the anchor digest held by exactly one definition in earlier_units: list<Unit> and one in later_units: list<Unit>, and two entries in earlier: list<Entry> that both fit one entry in later: list<Entry> by anchor, change kind, original and replacement digests
    When match_moved_definition is called
    Then it returns no pairing

  # hd: python/honest-mutation/honest-mutation-report.hd::match_moved_definition
  # spec: 9.7.8
  Scenario: match_moved_definition pairs nothing when any unit has NOTHING definitions
    Given entries that would otherwise pair by anchor, with one further unrelated unit whose definitions are NOTHING first in earlier_units: list<Unit>, then in later_units: list<Unit>
    When match_moved_definition is called for each
    Then it returns no pairing

  # hd: python/honest-mutation/honest-mutation-report.hd::encode_comparison
  Scenario: encode_comparison uses the report encoding
    Given comparison: Comparison with answer unproven, one verdict whose rule is NOTHING and no differences
    When encode_comparison is called
    Then the bytes are UTF-8 JSON with sorted keys, no spaces after comma or colon, ASCII escapes and one final newline, with rule null

  # hd: python/honest-mutation/honest-mutation-report.hd::comparison_status
  # spec: 9.7.8
  Scenario: comparison_status maps each answer and a failed write
    Given comparison: Comparison with answer held, revived, unproven and not_comparable and result: WriteResult written, then each of the four answers with result not written
    When comparison_status is called for each
    Then it returns 0, 10, 11 and 12 for the written results and 3 for each of the four failed writes

  # hd: python/honest-mutation/honest-mutation-report.hd::write_report
  Scenario: write_report replaces the target with the whole content
    Given path: str | NOTHING naming an existing file and content: bytes
    When write_report is called
    Then it writes a temporary file in the target's directory, flushes it, replaces the target with os.replace and returns written true with no fault

  # hd: python/honest-mutation/honest-mutation-report.hd::write_report
  Scenario: write_report answers write_failed for an operating system error or an absent path
    Given path that cannot be written, then path NOTHING, and content
    When write_report is called for each
    Then each returns written false with fault problem write_failed and raises nothing

  # hd: python/honest-mutation/honest-mutation-report.hd::write_report
  # spec: 9.7.1
  Scenario: write_report leaves an existing target readable and writable by its owner only
    Given a platform with POSIX permissions, path: str | NOTHING naming an existing file of mode 0644 and content: bytes, under a umask that permits group and other access
    When write_report is called
    Then it returns written true and the target's mode is 0600

  # hd: python/honest-mutation/honest-mutation-report.hd::write_comparison
  Scenario: write_comparison writes and flushes the bytes to stdout
    Given content: bytes
    When write_comparison is called
    Then stdout receives exactly those bytes, flushed, and written is true

  # hd: python/honest-mutation/honest-mutation-report.hd::write_comparison
  # spec: 9.7.8
  Scenario: write_comparison answers write_failed when stdout cannot be written
    Given content: bytes and a stdout that is a pipe whose reading end is closed, so writing raises an operating system error
    When write_comparison is called
    Then written is false with fault problem write_failed
    And it raises nothing

  # hd: python/honest-mutation/honest-mutation-report.hd::write_notice
  Scenario: write_notice prints one line for a fault and nothing for NOTHING
    Given fault: Fault | NOTHING with problem write_failed and a remedy, then fault NOTHING
    When write_notice is called for each
    Then stderr receives "mutate: report not written: write_failed: " and the remedy on one line, then nothing
    And the line is followed by exactly one newline, and the remedy wording is not part of the contract
    And each call returns written true with no fault

  # hd: python/honest-mutation/honest-mutation-report.hd::write_notice
  Scenario: write_notice answers write_failed when stderr cannot be written
    Given fault: Fault | NOTHING with problem input_unreadable and a stderr that is a pipe whose reading end is closed
    When write_notice is called
    Then written is false with fault problem write_failed
    And it raises nothing

  # hd: python/honest-mutation/honest-mutation-report.hd::write_notice
  # spec: 9.6
  Scenario: write_notice answers write_failed for an absent stderr
    Given fault: Fault | NOTHING with problem write_failed and sys.stderr that is None
    When write_notice is called for each
    Then written is false with fault problem write_failed
    And nothing is raised and stdout receives nothing

  # hd: python/honest-mutation/honest-mutation-report.hd::write_notice
  # spec: 9.6
  Scenario: write_notice answers write_failed for a closed stderr object
    Given fault: Fault | NOTHING with problem write_failed and a closed stderr object
    When write_notice is called for each
    Then written is false with fault problem write_failed
    And nothing is raised and stdout receives nothing

  # hd: python/honest-mutation/honest-mutation-report.hd::write_notice
  # spec: 9.6
  Scenario: write_notice answers write_failed when the flush fails
    Given fault: Fault | NOTHING with problem write_failed and a stderr that raises OSError on flush
    When write_notice is called for each
    Then written is false with fault problem write_failed
    And nothing is raised and stdout receives nothing

  # hd: python/honest-mutation/honest-mutation-report.hd::write_notice
  # spec: 9.6
  Scenario: write_notice writes through a stderr object that has no descriptor
    Given fault: Fault | NOTHING with problem write_failed and an in-memory stderr whose fileno is unsupported
    When write_notice is called for each
    Then the notice line and one newline are in that object
    And written is true with no fault

  # hd: python/honest-mutation/honest-mutation-report.hd::write_notice
  # spec: 9.6
  Scenario: write_notice encodes the line as UTF-8 with backslashreplace whatever stderr uses
    Given fault: Fault | NOTHING with problem write_failed and a remedy holding "é" and the lone surrogate U+DCFF, and a stderr with a file descriptor, encoding ascii and error handler strict
    When write_notice is called
    Then the descriptor receives the notice line and one newline, with "é" as its UTF-8 bytes C3 A9 and the surrogate as the six ASCII characters \udcff
    And written is true with no fault

  # hd: python/honest-mutation/honest-mutation-report.hd::build_entries
  # spec: 9.7.5
  Scenario: build_entries carries the law
    Given a caught change with a law and a survived change without one
    When build_entries is called
    Then the first Entry has that law and the second has NOTHING

  # hd: python/honest-mutation/honest-mutation-report.hd::encode_report
  # spec: 9.7.5
  Scenario: encode_report writes the law
    Given a report with a caught entry carrying a law
    When encode_report is called
    Then the entry holds that identifier and no exception text or suite output, and the format minor is 1

  # hd: python/honest-mutation/honest-mutation-report.hd::decode_report
  # spec: 9.7.5
  Scenario: decode_report accepts a report without the law
    Given bytes of a minor 0 report with no law field, then of a minor 1 report with one
    When decode_report is called for each
    Then the first decodes with law NOTHING and the second keeps its law

  # hd: python/honest-mutation/honest-mutation-report.hd::compare_reports
  # spec: 9.7.5
  Scenario: compare_reports ignores the law
    Given two reports that differ only in the law of one caught entry
    When compare_reports is called
    Then the comparison is the same as for identical reports

  # hd: python/honest-mutation/honest-mutation.hd::run_report
  # spec: 9.7.1
  Scenario: run_report returns the status the session ending gives
    Given argv: list<str> holding a valid report request and root: str and bounds: Bounds and workers: int
    When run_report is called
    Then it runs schedule_report and returns the status that ending the session gave
    And workers is the count the caller supplies, and this unit neither computes nor defaults it

  # hd: python/honest-mutation/honest-mutation.hd::run_report
  # spec: 9.7.1
  Scenario: run_report returns 3 for an invalid request without a session ending
    Given argv: list<str> holding an invalid report request and root: str and bounds: Bounds and workers: int
    When run_report is called
    Then it returns 3
    And end_session is not called

  # hd: python/honest-mutation/honest-mutation.hd::run_report
  # spec: 9.6
  Scenario: run_report is entered for every invocation of the host
    Given the host python/mutate.py with an argument that starts with --evidence-report, then with no such argument
    When the host starts
    Then each run enters run_report with the directory that holds mutate.py as root, and mutate.py's bounds and worker count
    And the root is the same when the caller's working directory is elsewhere

  # hd: python/honest-mutation/honest-mutation.hd::run_report
  # spec: 9.7.1
  Scenario: run_report returns the gate status of a run without the report option
    Given argv: list<str> without a report option and root: str and bounds: Bounds and workers: int, for a run whose changes are all caught, then one with a survivor
    When run_report is called for each
    Then it returns 0, then 1

  # hd: python/honest-mutation/honest-mutation.hd::run_report
  # spec: 9.6
  Scenario: run_report hands PATH to schedule_report as search_path
    Given argv: list<str> and root: str and bounds: Bounds and workers: int, with PATH set to two directories, then set to the empty string, then absent
    When run_report is called for each
    Then it reads PATH once and schedule_report receives search_path equal to the value, then the empty string, then NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::run_report
  Scenario: run_report hands the literal /tmp to schedule_report as run_parent
    Given argv: list<str> and root: str and bounds: Bounds and workers: int, with TMPDIR set elsewhere and with HONEST_RUN_PARENT set
    When run_report is called for each
    Then schedule_report receives run_parent /tmp both times

  # hd: python/honest-mutation/honest-mutation.hd::run_report
  # spec: 9.6
  Scenario: run_report hands the configured server program to schedule_report
    Given argv: list<str> and root: str and bounds: Bounds and workers: int, with HONEST_SYNC_SERVER set to a path, then empty, then absent while PATH holds a program named tursodb
    When run_report is called
    Then schedule_report receives server_program equal to the path, then the empty string, then NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::run_report
  # spec: 9.6
  Scenario: run_report keeps the documented commands and exit statuses
    Given the host python/mutate.py with no selector, a module whose changes are all caught, one with a survivor, a narrowed selector, a written report, an invalid request and a report that cannot be written
    When the host runs each
    Then it exits 0, 0, 1, 0, 0, 3 and 3
    And the invalid request runs no suite

  # hd: python/honest-mutation/honest-mutation.hd::run_report
  # spec: 9.6
  Scenario: run_report runs the honest_mutation beside mutate.py
    Given the host python/mutate.py, another package named honest_mutation on the caller's search path and in the caller's directory
    When the host runs from that directory
    Then the run uses honest_mutation under honest-mutation/src of the host's folder and the other package is not imported

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  Scenario: schedule_report builds the whole inventory before it runs the unchanged source
    Given argv: list<str> holding a report option and one selector and root: str and bounds: Bounds and workers: int
    When schedule_report is called
    Then for the selector it reads the sources, asks read_changes about them and builds the inventory before the unchanged source runs as a job
    And it runs the other jobs only after the unchanged source survived, then tallies and prints
    And it passes the unchanged source's outcome to tally_gate as the baseline

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  Scenario: schedule_report runs no other job when the unchanged source does not survive
    Given a selector whose unchanged source is observed caught, then one observed undecided, with a non-empty inventory
    When schedule_report is called for each
    Then no other job is sent and the module's outcomes are empty
    And tally_gate receives the unchanged source's outcome as the baseline
    And the session still ends with a capture that lists every candidate

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  Scenario: schedule_report performs the listed actions in order and reaps every spawned worker
    Given a report run that completes, then a report run that meets a failure schedule_report does not handle after workers were spawned
    When schedule_report is called for each
    Then it performs exactly the actions each Schedule lists, in their order
    And every worker it spawned is reaped on both ways out
    And the failed run leaves the incomplete placeholder report

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.7.1
  Scenario: schedule_report refuses an invalid request before any suite
    Given argv: list<str> holding in turn a report option with wrong syntax, a report option and no selector, and a report option and two selectors, and root: str and bounds: Bounds and workers: int
    When schedule_report is called for each
    Then print_refusal is called exactly once with the session's request fault and the returned status is 3
    And the status is also 3 when stderr cannot be written
    And the diagnostic is the only output
    And no source or set-aside record is read, nothing is parsed, no worker is spawned and no suite runs
    And print_record_fault, print_module, print_repeat, print_closing and end_session are not called, so no report is written and no gate verdict is given

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  Scenario: schedule_report hands the supplied worker count to start_schedule unchanged
    Given argv: list<str> and root: str and bounds: Bounds and workers: int
    When schedule_report is called
    Then every start_schedule call receives that same workers value

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report hands a failed reap listed by a Schedule to apply_reaps with its job
    Given a run in which a reap Action listed by a Schedule carries a job and reap_worker answers false for it
    When schedule_report is called
    Then after that Schedule its outcomes, reasons and that Action with its job go to apply_reaps
    And the unchanged source is judged by the outcomes apply_reaps answers

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  Scenario: schedule_report reports a cleanup fault on a judged change as that change and not as a stopped run
    Given a run with a passing unchanged source and no unparsed unit, where the parent judged one change and the reap carrying its job fails, every other change is caught and the report path is writable
    When schedule_report is called
    Then that change is undecided with harness_fault and the module's stopped is NOTHING
    And the written report is complete with the gate verdict failed, and the returned status is 1

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.7.1
  Scenario: schedule_report prints the closing line once after the module and before the session ends
    Given argv: list<str> holding a report option and one selector and root: str and bounds: Bounds and workers: int, for a run whose changes are all caught, then one with a survivor
    When schedule_report is called for each
    Then print_closing is called exactly once, after print_module and before end_session
    And it receives gate status 0, then 1

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.7.1
  Scenario: schedule_report keeps the printed gate line when the report cannot be written
    Given argv: list<str> holding a valid report request whose path cannot be written and root: str and bounds: Bounds and workers: int, for a run whose changes are all caught, then one with a survivor
    When schedule_report is called for each
    Then the suites run and print_closing states gate status 0, then 1
    And each returned status is the report failure status 3

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.7.1
  Scenario: schedule_report runs the suite and states the verdict when a valid request has an input fault
    Given argv: list<str> holding a valid report request and root: str whose run inputs give a session fault and bounds: Bounds and workers: int
    When schedule_report is called
    Then the suites still run and print_refusal is not called
    And print_closing states the gate verdict of that run
    And the returned status is 3

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.7.1
  Scenario: schedule_report judges each selector of a run without the report option
    Given argv: list<str> without a report option, holding no selector, then one, then two where the first module fails the gate, and root: str and bounds: Bounds and workers: int
    When schedule_report is called for each
    Then no selector gives status 0 with print_closing called once with 0
    And two selectors are judged in order, the second although the first failed, and the status is 1
    And build_capture and end_session are not called and no report is written

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  Scenario: schedule_report splits each selector at its first colon
    Given selectors "check", "check:", "check:rules.py" and "check:a:b"
    When schedule_report is called for each
    Then the module is check each time and only is NOTHING, NOTHING, "rules.py" and "a:b"

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  Scenario: schedule_report runs no job for a selector with no source
    Given a selector for which read_sources answers an empty list
    When schedule_report is called
    Then no job is sent and tally_gate receives a survived baseline

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report hands each spawn the root, module, worker number and bounds
    Given argv: list<str> and root: str naming a fixture tree and bounds: Bounds and workers: int
    When schedule_report is called
    Then every spawn_worker call receives that root and those bounds unchanged, the selector's module and the spawn Action's worker number
    And it receives the slot's Fixture, or NOTHING for a module that does not need PostgreSQL

  # Checked by review, with no probe: schedule_report calls print_repeat exactly once, after print_module, for a module whose inventory repeats a located identity, with and without a report request. The parts are held by build_inventory (a change listed twice), print_repeat and tally_gate here, and by assemble_report in mutate_report.feature.
  # Checked by review, with no probe: schedule_report appends each failed module's only_repeat_fails answer, in selector order, hands the list to close_run, and skips print_closing when advise is false. The parts are held by only_repeat_fails and close_run.
  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report prints no repeat diagnostic for a module without a repeated identity
    Given a run without the report option over a module with no repeated located identity, where in turn every change is caught, one change survives and the unchanged source is caught
    When schedule_report is called for each
    Then print_repeat is not called

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report prints the closing advice once for a run with a survivor
    Given a run without the report option over one module with an undeclared survivor and no repeated located identity
    When schedule_report is called
    Then print_closing is called exactly once with status 1 and the status is 1

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  Scenario: schedule_report gives the deadline reason for an unchanged source the parent stopped
    Given bounds: Bounds with deadline_seconds 45 and an unchanged source the parent stopped at the deadline
    When schedule_report is called
    Then the reason print_module receives at position -1 is 'the unmutated source did not finish within 45s'

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report prints the record diagnostic for a malformed or unreadable record in both report modes
    Given a module whose set-aside record is malformed, then present but unreadable, each judged with a valid report request and without the report option
    When schedule_report is called for each of the four runs
    Then print_record_fault is called exactly once with that module, before any worker is spawned for it
    And the gate status is 1

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report prints no record diagnostic for an absent or well formed record
    Given a module whose set-aside record is absent, then well formed, each judged with a valid report request and without the report option, where in turn every change is caught and one survives undeclared
    When schedule_report is called for each
    Then print_record_fault is not called
    And an absent record alone does not fail the gate when every change is caught

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report prints the record diagnostic whatever else the run observes
    Given a module whose read_set_aside answers NOTHING, where in turn every change is caught, one change survives, the unchanged source is caught, the unchanged source is undecided and the cleanup of the unchanged source's process fails, each with a valid report request and without the report option
    When schedule_report is called for each
    Then print_record_fault is called exactly once in each run
    And print_module is still called, and print_closing is still called once with status 1
    And a run with the report option returns the status end_session answers, and a run without it returns 1

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report prints the record diagnostic once for each module with a bad record
    Given a run without the report option over two modules whose set-aside records are bad and one module between them whose record is absent
    When schedule_report is called
    Then print_record_fault is called exactly once for each module with a bad record, with that module, before a worker is spawned for it
    And it is not called for the module with the absent record

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6, 9.7.1
  Scenario: schedule_report keeps the record diagnostic when the report cannot be written
    Given a module whose set-aside record is bad and a valid report request whose path cannot be written, then one whose run inputs give a session fault
    When schedule_report is called for each
    Then print_record_fault is called exactly once and print_refusal is not called
    And print_closing states gate status 1
    And the returned status is the report failure status 3

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6, 9.7.1
  Scenario: schedule_report makes every later print call and ends the session when delivery fails
    Given a report request for a module with a bad set-aside record, and stdout and stderr that both fail every delivery
    When schedule_report is called
    Then print_record_fault, print_module and print_closing are each still called as for working streams
    And the gate status is unchanged, end_session is called and its status is returned

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6, 9.7.1
  Scenario: schedule_report exits 3 for an invalid request with a broken stderr pipe
    Given a child process running the host with an invalid report request and a stderr pipe whose reading end is closed
    When the process runs schedule_report and exits with the status
    Then the exit status observed by the parent is 3, not 120
    And stdout receives nothing

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report keeps the gate status through process exit with broken output pipes
    Given a child process with broken stdout and stderr pipes, for a run without the report option whose changes are all caught, then one with a survivor
    When each process exits with the status schedule_report returns
    Then the exit statuses are 0, then 1

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6, 9.7.1
  Scenario: schedule_report publishes the report and keeps the gate status with broken output pipes
    Given a child process with broken stdout and stderr pipes and a report request with a writable path, for a run whose changes are all caught, then one with a survivor
    When each process exits with the status schedule_report returns
    Then the final report is written with gate verdict passed, then failed
    And the exit statuses are 0, then 1

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6, 9.7.1
  Scenario: schedule_report exits 3 when the report write fails and stderr is broken
    Given a child process with a broken stderr pipe and a report request whose path cannot be written, for a run whose changes are all caught, then one with a survivor
    When each process exits with the status schedule_report returns
    Then each exit status is 3

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report keeps the exit status when a stream is absent at start
    Given a child process started with descriptor 1 closed, then descriptor 2 closed, then both, for a run without the report option with a survivor
    When each process exits with the status schedule_report returns
    Then each exit status is 1
    And no message for an absent stream appears on the other stream

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report judges the next module after output is lost
    Given a child process with a broken stdout pipe and a run without the report option over two selectors
    When schedule_report is called
    Then workers are spawned for the second module and it is judged
    And the exit status is 1 when either module fails the gate, otherwise 0

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report starts workers after a lost stderr message
    Given a child process with a broken stderr pipe and a module with a bad set-aside record, so a diagnostic is lost before the first spawn
    When schedule_report is called
    Then the workers start and the jobs run
    And the exit status is 1

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report runs each job in its own process with no more than workers live
    Given a selector with a surviving unchanged source and N changes, N at least 3, and a suite that records its process ID, start and end, with workers: int in turn 1, 2 and N plus 2
    When schedule_report is called for each
    Then each run records N plus 1 distinct process IDs, none of them the caller's
    And at no time are more than workers of those processes live
    And none of them is still live when schedule_report returns

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report starts one cluster for the run and stops it after the last selector that needs it
    Given argv: list<str> without a report option, holding two selectors that need PostgreSQL with one that does not between them and one that does not after them, and root: str and bounds: Bounds and workers: int
    When schedule_report is called
    Then one cluster start unit runs, with append_config receiving workers, before the first spawn of the first selector that needs PostgreSQL
    And one cluster stop unit runs, after the jobs of the last selector that needs PostgreSQL and before that selector's tally_gate

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report starts no cluster for selectors that do not need PostgreSQL
    Given selectors for which needs_postgres is false
    When schedule_report is called
    Then no cluster or fixture planner, reader or door is called
    And every spawn_worker call receives the fixture NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report prepares a fixture for each spawn and removes it after the process is reaped
    Given a selector that needs PostgreSQL, with a surviving unchanged source and several changes
    When schedule_report is called
    Then for each spawn Action a fixture preparation unit completes before spawn_worker, and spawn_worker receives that Fixture
    And for each reap Action reap_worker is called first and the fixture removal unit after it, so the process is joined before its database is dropped

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report judges a job whose setup failed as a harness fault without running its suite
    Given a selector that needs PostgreSQL, where one preparation unit finishes failed, then where the cluster start unit finishes failed, with a second such selector after it
    When schedule_report is called for each
    Then no process is spawned for a slot without a fixture, and no send_job, read_worker, kill_worker or reap_worker call is made for it
    And when that slot is listed a send Action it is named in refused, so its job is undecided with harness_fault
    And the cluster start unit does not run again for the second selector

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report makes a job whose process did not start a harness fault and removes its fixture
    Given argv: list<str> and root: str and bounds: Bounds and workers: int of 1, for a selector that needs PostgreSQL and then one that does not, each with two changes, where spawn_worker answers NOTHING for the first change and a handle for the unchanged source and the second change, and then for each selector a run where spawn_worker answers NOTHING for the unchanged source
    When schedule_report is called for each
    Then for the slot without a process no send_job, read_worker, kill_worker or reap_worker call is made, and at its send Action it is named in refused
    And that job, the unchanged source at position -1 included, is undecided with harness_fault and never caught, and the module's stopped is NOTHING
    And at that slot's reap Action one fixture removal unit runs for the slot's Fixture when it has one, and none when it has none
    And where the first change failed to start, the next spawn Action of the slot calls spawn_worker again, after a preparation unit for the selector that needs PostgreSQL, and the second change runs

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report makes a failed fixture removal the fault of the job that held it
    Given a selector that needs PostgreSQL, where for one judged change reap_worker answers true and the fixture removal unit finishes failed
    When schedule_report is called
    Then that reap Action with its job goes to apply_reaps and that change is undecided with harness_fault
    And the module's stopped is NOTHING and the remaining jobs still run

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report makes a failed cluster stop a fault of the run and of no change
    Given a selector that needs PostgreSQL whose changes are all caught, where the cluster stop unit finishes failed
    When schedule_report is called
    Then that module's stopped is harness_fault and is passed to tally_gate, build_capture and print_module
    And no outcome is altered, no candidate is added and the gate status is 1

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report removes fixtures and stops the cluster when it leaves by an exception
    Given a run holding a Cluster and live job processes that meets an unhandled exception, then a KeyboardInterrupt raised by a call it makes and not by a SIGINT sent to the process
    When schedule_report is called for each
    Then the processes are reaped first, then every Fixture held is removed and the Cluster is stopped
    And release_signals is called last

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report catches signals once before the first cluster or process and releases them last
    Given argv: list<str> and root: str and bounds: Bounds and workers: int, for a valid request with two selectors, then an invalid request
    When schedule_report is called for each
    Then the valid run calls catch_signals exactly once, before the first cluster start unit or spawn_worker, and release_signals exactly once, after every other effect
    And it calls read_signal before each selector, on every schedule tick, immediately before each cluster start unit and preparation unit, after read_started, inside those two units after each effect once the advance function has answered, immediately before and after each spawn_worker and send_job, immediately before each tally_gate, and once more after the last module immediately before close_run
    And it never calls read_signal inside a cluster stop unit or a fixture removal unit
    And the invalid request does not call catch_signals

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report starts nothing more after a supported signal at each checkpoint
    Given argv: list<str> and root: str and bounds: Bounds and workers: int, for a persist report run in a fresh process that receives SIGINT, then SIGTERM, each in turn before the first selector, after read_started, after an effect inside the cluster start unit and inside a preparation unit, after the cluster start unit, after a preparation unit, after spawn_worker, after send_job, during a schedule tick and before a tally_gate
    When schedule_report is called for each
    Then after read_signal answers the number it performs no setup step, starts no cluster, fixture, process or job and judges nothing more
    And it calls kill_worker and reap_worker for every live process, then drains the abandon function of an unfinished start or preparation, then the fixture removal unit for every other held Fixture, then the cluster stop unit for a held Cluster, then release_signals
    And no job process, server, run directory or owner record of the run remains
    And a SIGINT run leaves as KeyboardInterrupt and a SIGTERM run with no earlier handler ends by SIGTERM, so neither passes

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report gives no verdict and ends no session after a supported signal
    Given argv: list<str> and root: str and bounds: Bounds and workers: int, for a report run that receives SIGINT, then SIGTERM, with a job live
    When schedule_report is called for each
    Then tally_gate, print_module, print_repeat, print_closing, build_capture and end_session are not called after the signal is read
    And the requested report stays the incomplete placeholder

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report attempts every cleanup after a signal whatever an earlier one answered
    Given argv: list<str> and root: str and bounds: Bounds and workers: int, for a signalled run with two live processes, where in turn reap_worker, a fixture removal unit and the cluster stop unit fail
    When schedule_report is called for each
    Then every later kill_worker call, reap_worker call, removal unit and stop unit is still performed, and release_signals is called last

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report finishes cleanup when a second signal arrives during it
    Given argv: list<str> and root: str and bounds: Bounds and workers: int, for a run that received SIGINT, then one that received SIGTERM, each sent a second supported signal while cleanup is running
    When schedule_report is called for each
    Then every cleanup call is still made and nothing of the run remains
    And the first number received is the one raised on the way out

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report acts on a signal that arrives during a command when the command returns
    Given argv: list<str> and root: str and bounds: Bounds and workers: int, for a persist run that receives SIGINT, then SIGTERM, while initdb of the cluster start unit, then a setup statement of a preparation unit, is running
    When schedule_report is called for each
    Then the command is not interrupted and its answer reaches the advance function
    And read_signal answers the number before the next setup step, which is not performed
    And the unfinished progress goes to abandon_cluster_start or abandon_fixture_prepare and is drained, no process is spawned and nothing of the run remains

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report runs a begun removal or stop unit to its end after a signal
    Given a persist run in a fresh process that receives SIGINT, then SIGTERM, while a statement of a fixture removal unit, then pg_ctl stop of the ordinary cluster stop unit, is running
    When schedule_report is called for each
    Then every remaining step of that unit is performed, each under its own bound, and read_signal is not called inside it
    And the finished unit is not performed again
    And the signal is read at the next checkpoint and no verdict follows

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report cleans up in dependency order after a signal inside a preparation
    Given a persist run holding a Cluster, live job processes and prepared Fixtures, that reads a signal inside a later preparation unit
    When schedule_report is called
    Then every live process is killed and reaped first
    And the unfinished preparation is then abandoned and drained, then every other held Fixture is removed, then the Cluster is stopped
    And the abandoned Fixture is removed once, no order among the other Fixtures is asserted and release_signals is last

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report publishes nothing for a signal read at the publication cutoff
    Given a report run in a fresh process that receives SIGINT, then SIGTERM, after the print_module of the last module has returned
    When schedule_report is called for each
    Then the read_signal immediately before close_run answers the number
    And close_run, print_closing, build_capture and end_session are not called
    And the requested report stays the incomplete placeholder

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report keeps a completed report for a signal after the publication cutoff
    Given a report run with a writable path, in a fresh process with the interpreter's default handlers, that receives SIGINT, then SIGTERM, on entry to close_run, print_closing, build_capture and end_session in turn
    When schedule_report is called for each
    Then read_signal is not called again and close_run, print_closing, build_capture and end_session run as in an unsignalled run
    And the report on disk is the complete report of an unsignalled run
    And release_signals restores the handlers and then redelivers the signal, so SIGINT leaves as KeyboardInterrupt and SIGTERM ends the process by that signal

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report returns 128 plus the signal when the restored handler returns
    Given a process whose own SIGINT, then SIGTERM, handler records and returns, and report runs whose unsignalled status is 0, 1 and 3, each signalled before the publication cutoff and then after it
    When schedule_report is called for each
    Then the restored handler is called once with the signal number, after the handlers are restored
    And the returned status is 130 for SIGINT and 143 for SIGTERM, in place of 0, 1 and 3
    And a run signalled before the cutoff leaves the placeholder, and a run signalled after it leaves the report an unsignalled run leaves

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report lets an exception leave unchanged when a signal was recorded
    Given a run that recorded a signal, in a process whose restored handler returns, where a call then raises an exception
    When schedule_report is called
    Then the cleanup runs, release_signals redelivers the signal and the same exception leaves
    And no 128 plus signal status is returned

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report keeps the evidence of a failed ordinary cluster stop
    Given a persist run whose pg_ctl stop exits 1 at the ordinary stop unit
    When schedule_report is called
    Then stop_server is called once, remove_run is not called and print_retained is called once, before release_signals
    And stderr holds the retained line once, with the run directory and the owner record and without the password
    And the run directory, its data directory and the owner record remain
    And the module's stopped is harness_fault and the gate status is 1

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report names the retained paths before a signal or an exception leaves
    Given persist runs whose cluster stop fails during cleanup, after SIGINT, then SIGTERM, with a returning and with the default previous handler, and after an exception
    When schedule_report is called for each
    Then stderr holds the retained line once, written before release_signals, and the run directory and owner record remain
    And a returning handler gives status 128 plus the signal, the default handler gives KeyboardInterrupt or death by SIGTERM, and the exception leaves unchanged

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report names the retained paths when a stopped cluster cannot be removed
    Given a persist run whose pg_ctl stop succeeds and whose remove_run answers false
    When schedule_report is called
    Then print_retained is called once and the module's stopped is harness_fault and the gate status is 1
    And the run directory and owner record remain

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report keeps the failure and the records when the retained line cannot be delivered
    Given persist runs whose cluster stop fails, ordinarily, after a signal and after an exception, where every write to stderr fails while print_retained runs
    When schedule_report is called for each
    Then the status, the exception and the signal delivery equal those of the same run with a working stderr
    And the run directory and owner record remain

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report leaves identifiable remains after SIGKILL
    Given argv: list<str> and root: str and bounds: Bounds and workers: int, for a persist run in a fresh process that is sent SIGKILL after it holds a Cluster and a Fixture
    When schedule_report is called
    Then no cleanup is claimed or asserted: the cluster, directories, owner record and processes can remain
    And the owner record names the killed process ID, its start time and the run directory, and the run directory is the one left behind

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report performs one effect for each step a cluster planner asks
    Given argv: list<str> and root: str and bounds: Bounds and workers: int and search_path: str | NOTHING and server_program: str | NOTHING, for a persist run with every card recorded, then runs that reach each cluster teardown step
    When schedule_report is called for each
    Then the setup cards are make_base(facts.base), read_base(facts.base), write_owner_record(cluster, pid, started), make_run_directories, write_password_file, run_initdb, remove_password_file, append_config(cluster, workers), start_server, run_cluster_revoke(cluster, "postgres") and run_cluster_revoke(cluster, "template1"), in that order
    And a teardown step calls stop_server, read_server_status, read_server_processes, remove_run or print_retained with the cluster
    And each planner receives an Answer built by effect_answer, base_answer or status_answer

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report performs one effect for each step a fixture planner asks
    Given argv: list<str> and root: str and bounds: Bounds and workers: int and search_path: str | NOTHING and server_program: str | NOTHING, for a persist run with every card recorded
    When schedule_report is called
    Then a preparation calls make_job_directory(fixture) and then run_job_statement for create_role, create_database, revoke_connect, grant_connect, own_schema and open_database
    And a removal calls run_job_statement for drop_database, then for drop_role, then remove_job_directory(fixture)
    And password is the job password for create_role

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report raises for a step outside its match
    Given a cluster planner, then a fixture planner, that answers a step no arm names
    When schedule_report is called for each
    Then it raises and performs no effect for that step

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report pulls the run facts once before the cluster start
    Given search_path: str | NOTHING and server_program: str | NOTHING and two persist selectors, with searched directories that hold the programs, then with none that does
    When schedule_report is called for each
    Then it calls read_identity, search_places with search_path, read_binaries, read_token(4), read_token(16) and read_started once in the whole run
    And when read_binaries answers empty, read_started is not called and no cluster effect is performed

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report draws new tokens before each fixture preparation
    Given a persist selector with several spawn Actions
    When schedule_report is called
    Then before each preparation it calls read_token(8), read_token(16) and read_token(4) and hands job_tokens to begin_fixture_prepare

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report abandons an unfinished unit when an exception leaves it
    Given a persist run where each cluster setup card in turn raises, then where make_job_directory and each setup statement in turn raises
    When schedule_report is called for each
    Then the processes are reaped first, the unfinished progress goes to abandon_cluster_start or abandon_fixture_prepare and is drained, then every other held Fixture is removed and a held Cluster is stopped
    And the abandoned Fixture or Cluster is not removed or stopped a second time, and no order among Fixture removals is asserted
    And the path performs only teardown steps, release_signals is last and the exception leaves

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report does not repeat a finished removal or stop
    Given a persist run where a fixture removal, then the cluster stop, finishes failed, and a later call raises
    When schedule_report is called for each
    Then the finished unit is not performed again by the finally path
    And a failed ordinary stop prints no retained line

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report keeps credentials out of argv, diagnostics and reports
    Given a persist report run with recognisable superuser and job passwords, with stand-in programs that record argv, environment and standard input, passing, then with each setup and teardown step in turn failing
    When schedule_report is called for each
    Then neither password is in any argv, in stdout or stderr written by this unit, in the report, in the owner record or in postgresql.conf, and os.environ is unchanged
    And the superuser password reaches only the password file and the PGPASSWORD of psql children
    And the job password reaches only the standard input of CREATE ROLE and the Fixture target

  # hd: python/honest-mutation/honest-mutation.hd::open_session
  Scenario: open_session calls the first report door
    Given argv: list<str> and root: str and bounds: Bounds
    When open_session is called
    Then it answers the ReportSession that mutate_report.open_report gives for those values
    And a valid request can leave the placeholder report at the requested path

  # hd: python/honest-mutation/honest-mutation.hd::print_refusal
  # spec: 9.7.1
  Scenario: print_refusal writes the one diagnostic of an invalid request to stderr
    Given fault: Fault with problem bad_option, then selector_count
    When print_refusal is called for each
    Then stderr receives the one notice line declared on Fault in mutate_report, followed by one newline
    And stdout receives nothing and the answer is NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::print_refusal
  # spec: 9.7.1
  Scenario: print_refusal does not raise when stderr cannot be written
    Given fault: Fault and a stderr that raises OSError on write
    When print_refusal is called
    Then no OSError is raised and the answer is NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::print_refusal
  # spec: 9.6
  Scenario: print_refusal absorbs a stderr flush that fails
    Given fault: Fault and a stderr that raises OSError on flush
    When print_refusal is called for each
    Then nothing is raised and the answer is NOTHING
    And stdout receives nothing

  # hd: python/honest-mutation/honest-mutation.hd::print_refusal
  # spec: 9.6
  Scenario: print_refusal writes nothing anywhere for an absent or closed stderr
    Given fault: Fault and sys.stderr that is None, then a closed stream object
    When print_refusal is called for each
    Then nothing is raised and each answer is NOTHING
    And stdout receives nothing

  # hd: python/honest-mutation/honest-mutation.hd::end_session
  Scenario: end_session calls the last report door and answers its status
    Given session: ReportSession and capture: RunCapture
    When end_session is called
    Then mutate_report.finish_report receives both and end_session answers its status

  # hd: python/honest-mutation/honest-mutation.hd::read_sources
  Scenario: read_sources reads the source files in scope
    Given root: str holding a module with two source files and module: str and only: str | NOTHING naming a part of one filename, then NOTHING
    When read_sources is called for each
    Then the first returns a Source for the one file in scope and the second a Source for each file
    And each Source holds that file's unit, fqmn, path and text

  # hd: python/honest-mutation/honest-mutation.hd::read_changes
  Scenario: read_changes returns numeric edits only for the units that parsed
    Given sources: list<Source> holding two units that parse
    When read_changes is called
    Then changes holds each generator result with its original numeric ranges
    And unparsed is empty

  # hd: python/honest-mutation/honest-mutation.hd::read_changes
  Scenario: read_changes marks a unit unparsed for each kind of parse trouble
    Given one good unit and units whose generator reports recovered missing or error nodes
    When read_changes is called
    Then unparsed names the troubled units without any changes
    And the good unit keeps its generated changes

  # hd: python/honest-mutation/honest-mutation.hd::read_set_aside
  Scenario: read_set_aside answers empty for an absent record and NOTHING for a bad one
    Given root: str and module: str whose set-aside record in turn is absent, a well formed record, malformed, and present but unreadable
    When read_set_aside is called for each
    Then it answers an empty dictionary, then the record's dictionary, then NOTHING, then NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::read_set_aside
  # spec: 9.6
  Scenario: read_set_aside answers an empty object as an empty record
    Given root: str and module: str whose set-aside record is the UTF-8 JSON object with no keys
    When read_set_aside is called
    Then it answers an empty dictionary

  # hd: python/honest-mutation/honest-mutation.hd::read_set_aside
  # spec: 9.6
  Scenario: read_set_aside answers NOTHING for each form of malformed record
    Given root: str and module: str whose set-aside record in turn has bytes that are not UTF-8, is not a JSON document, holds a number the runtime refuses, nests past the runtime limit, repeats a key in an object, is an array, is an object with a value that is not a string, holds a surrogate code point in a key, and holds a surrogate code point in a value
    When read_set_aside is called for each
    Then it answers NOTHING for each and nothing is raised

  # hd: python/honest-mutation/honest-mutation.hd::read_set_aside
  # spec: 9.6
  Scenario: read_set_aside answers NOTHING for a directory in place of the record
    Given root: str and module: str whose set-aside record path is a directory
    When read_set_aside is called
    Then it answers NOTHING and nothing is raised

  # hd: python/honest-mutation/honest-mutation.hd::read_clock
  Scenario: read_clock reads the monotonic clock
    Given no input
    When read_clock is called twice
    Then the second answer is not less than the first

  # hd: python/honest-mutation/honest-mutation.hd::wait_tick
  Scenario: wait_tick waits the poll interval and answers NOTHING
    Given no input
    When wait_tick is called
    Then it waits the host's short poll interval and answers NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::catch_signals
  # spec: 9.6
  Scenario: catch_signals installs one recording handler for SIGINT and SIGTERM
    Given no parameter, in a fresh process
    When catch_signals is called and the process is sent SIGINT, then SIGTERM
    Then it answers a handle that holds the previous handlers and the first number received
    And the handler only records: nothing is raised, the process continues and the second signal does not replace the first number

  # hd: python/honest-mutation/honest-mutation.hd::catch_signals
  # spec: 9.6
  Scenario: catch_signals leaves an ignored signal ignored
    Given no parameter, in a fresh process that ignores SIGINT, then one that ignores SIGTERM
    When catch_signals is called and the ignored signal is sent
    Then that signal stays ignored and no number is recorded for it

  # hd: python/honest-mutation/honest-mutation.hd::read_signal
  # spec: 9.6
  Scenario: read_signal answers the first supported signal without clearing it
    Given trap: handle, before any signal, then after SIGTERM followed by SIGINT
    When read_signal is called, and called twice after the signals
    Then it answers NOTHING first, then SIGTERM both times
    And it does not block

  # hd: python/honest-mutation/honest-mutation.hd::release_signals
  # spec: 9.6
  Scenario: release_signals restores the previous handlers when no signal was recorded
    Given trap: handle with no recorded number
    When release_signals is called
    Then the previous handlers are restored, nothing is raised against the process and the answer is NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::release_signals
  # spec: 9.6
  Scenario: release_signals raises the recorded signal again after restoring the handlers
    Given trap: handle in a fresh process with the interpreter's default handlers, holding SIGINT, then SIGTERM
    When release_signals is called for each
    Then it restores the previous handlers and then raises that number against this process
    And SIGINT leaves as KeyboardInterrupt and SIGTERM ends the process with that signal

  # hd: python/honest-mutation/honest-mutation.hd::release_signals
  # spec: 9.6
  Scenario: release_signals answers the number when the restored handler returns
    Given trap: handle in a fresh process whose previous SIGINT, then SIGTERM, handler records and returns, holding that signal
    When release_signals is called for each
    Then the previous handler is restored and then called once with the number
    And release_signals answers the number

  # hd: python/honest-mutation/honest-mutation.hd::needs_postgres
  # spec: 9.6
  Scenario: needs_postgres is true exactly for persist
    Given module: str "persist", then "check", then "persistum"
    When needs_postgres is called for each
    Then it returns true, then false, then false

  # hd: python/honest-mutation/honest-mutation.hd::read_identity
  # spec: 9.6
  Scenario: read_identity answers the effective user id and the process id
    Given no input
    When read_identity is called
    Then it answers Identity with the effective uid and the process id

  # hd: python/honest-mutation/honest-mutation.hd::read_binaries
  # spec: 9.6
  Scenario: read_binaries answers in order the places that hold all three programs
    Given places: list<str> holding one with only two programs, one where psql is not executable, one where initdb is a directory, and two complete ones
    When read_binaries is called
    Then it answers the two complete places in the order given and creates nothing

  # hd: python/honest-mutation/honest-mutation.hd::read_started
  # spec: 9.6
  Scenario: read_started answers the stripped start time or NOTHING
    Given pid: int, with ps answering, then missing, exiting 1 and running past 10 seconds
    When read_started is called for each
    Then it answers the stripped 'ps -o lstart= -p <pid>' text, then NOTHING for each of the others

  # hd: python/honest-mutation/honest-mutation.hd::read_token
  # spec: 9.6
  Scenario: read_token answers size random bytes as hexadecimal digits
    Given size: int 4, 8 and 16, each twice
    When read_token is called for each
    Then it answers 8, 16 and 32 hexadecimal digits and the two answers of a size differ

  # hd: python/honest-mutation/honest-mutation.hd::read_base
  # spec: 9.6
  Scenario: read_base answers one lstat of the base
    Given base: str that is a directory of mode 0700, then a symbolic link, then of mode 0755, then absent
    When read_base is called for each
    Then BaseFacts states is_directory, owner and mode of the path itself, and the absent base answers NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::read_server_status
  # spec: 9.6
  Scenario: read_server_status answers the pg_ctl status exit or NOTHING
    Given cluster: Cluster whose pg_ctl exits 0, then 3, then is missing, then does not return
    When read_server_status is called for each
    Then it runs <binaries>/pg_ctl -D <directory>/data status and answers 0, 3, NOTHING and NOTHING
    And the child has its own session, an empty standard input and discarded output, its group is killed at 10 seconds, and no file changes

  # hd: python/honest-mutation/honest-mutation.hd::read_server_processes
  # spec: 9.6
  Scenario: read_server_processes answers the pgrep exit or NOTHING
    Given cluster: Cluster with a process that names <directory>/data, then none
    When read_server_processes is called for each
    Then it answers the exit status of /usr/bin/pgrep -f <directory>/data, 0 then 1
    And it is run and bounded as read_server_status is

  # hd: python/honest-mutation/honest-mutation.hd::run_facts
  # spec: 9.6
  Scenario: run_facts collects the pulled values unchanged
    Given identity: Identity and base: str and binaries: list<str> and run_token: str and admin_password: str and started: str | NOTHING
    When run_facts is called
    Then RunFacts holds those six values

  # hd: python/honest-mutation/honest-mutation.hd::job_tokens
  # spec: 9.6
  Scenario: job_tokens collects the three tokens unchanged
    Given name: str and password: str and directory: str
    When job_tokens is called
    Then JobTokens holds those three values

  # hd: python/honest-mutation/honest-mutation.hd::effect_answer
  # spec: 9.6
  Scenario: effect_answer carries the answer of a door
    Given succeeded: bool true, then false
    When effect_answer is called for each
    Then Answer.succeeded is that value and status and base are NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::base_answer
  # spec: 9.6
  Scenario: base_answer fails only for NOTHING
    Given base: BaseFacts | NOTHING, a value of unsafe mode, then NOTHING
    When base_answer is called for each
    Then succeeded is true with that base, then false with base NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::status_answer
  # spec: 9.6
  Scenario: status_answer fails only for NOTHING
    Given status: int | NOTHING of 0, 3, then NOTHING
    When status_answer is called for each
    Then succeeded is true, true, false and status is the input

  # hd: python/honest-mutation/honest-mutation.hd::search_places
  # spec: 9.6
  Scenario: search_places lists PATH entries before the fixed directories
    Given listed: str | NOTHING "/a::/b", then "", then NOTHING
    When search_places is called for each
    Then it answers /a, /b and the six fixed directories, then the six, then the six
    And the six are /opt/homebrew/opt/postgresql@17/bin, /opt/homebrew/bin, /usr/local/bin, /usr/lib/postgresql/17/bin, /usr/lib/postgresql/16/bin and /usr/bin, in that order

  # hd: python/honest-mutation/honest-mutation.hd::begin_cluster_start
  # spec: 9.6
  Scenario: begin_cluster_start finishes failed when no place holds the programs
    Given facts: RunFacts with an empty binaries list
    When begin_cluster_start is called
    Then step is NOTHING and succeeded is false

  # hd: python/honest-mutation/honest-mutation.hd::begin_cluster_start
  Scenario: begin_cluster_start performs nothing without a built base
    Given facts: RunFacts whose base is NOTHING, then a built base
    When begin_cluster_start is called for each
    Then the first is finished and failed with no cluster, and the second asks make_base with a directory under the base

  # hd: python/honest-mutation/honest-mutation.hd::begin_cluster_start
  # spec: 9.6
  Scenario: begin_cluster_start names the run under its base from its tokens
    Given facts: RunFacts with two binaries entries
    When begin_cluster_start is called
    Then step is make_base, directory is <facts.base>/<pid>-<run_token> and socket is <directory>/s
    And binaries is the first entry, admin_password is facts.admin_password and connections_per_job is 5

  # hd: python/honest-mutation/honest-mutation.hd::advance_cluster_start
  # spec: 9.6
  Scenario: advance_cluster_start asks the setup steps in order
    Given progress: ClusterProgress and answer: Answer and facts: RunFacts, every answer succeeding and the base safe
    When advance_cluster_start is called until step is NOTHING
    Then the steps are make_base, read_base, write_owner_record, make_run_directories, write_password_file, run_initdb, remove_password_file, append_config, start_server, revoke_connect for postgres and revoke_connect for template1
    And recorded is true once write_owner_record is asked, launched is true once start_server is asked, and succeeded is true at the end

  # hd: python/honest-mutation/honest-mutation.hd::advance_cluster_start
  # spec: 9.6
  Scenario: advance_cluster_start stops before the owner record without further effect
    Given progress: ClusterProgress and answer: Answer and facts: RunFacts, where make_base fails, read_base answers NOTHING, a non directory, another owner or another mode, started is NOTHING, and write_owner_record fails
    When advance_cluster_start is called for each
    Then the progress finishes with succeeded false and asks nothing more, and a failed write_owner_record leaves recorded false

  # hd: python/honest-mutation/honest-mutation.hd::advance_cluster_start
  # spec: 9.6
  Scenario: advance_cluster_start removes the run when it fails before the server is asked to start
    Given progress: ClusterProgress and answer: Answer and facts: RunFacts, where make_run_directories, write_password_file, run_initdb, remove_password_file and append_config each in turn fail
    When advance_cluster_start is called for each
    Then remove_password_file is still asked after a failed run_initdb, and each failure ends by asking remove_run in phase removing
    And a false remove_password_file fails the start also when run_initdb succeeded, and asks neither append_config nor start_server
    And a failed remove_run asks print_retained once

  # hd: python/honest-mutation/honest-mutation.hd::advance_cluster_start
  # spec: 9.6
  Scenario: advance_cluster_start stops the server when it fails after the start was asked
    Given progress: ClusterProgress and answer: Answer and facts: RunFacts, where start_server and each revoke_connect in turn fail, with stop_server and remove_run succeeding
    When advance_cluster_start is called for each
    Then it asks stop_server and then remove_run, asks nothing more and finishes with succeeded false

  # hd: python/honest-mutation/honest-mutation.hd::advance_cluster_start
  # spec: 9.6
  Scenario: advance_cluster_start removes a failed start only when no server remains
    Given progress: ClusterProgress and answer: Answer and facts: RunFacts, where revoke_connect fails and then stop_server fails, and where start_server or revoke_connect fails, stop_server succeeds and remove_run fails, each with a status of 3, 0, 4 and NOTHING and a pgrep exit of 1, 0 and NOTHING
    When advance_cluster_start is called for each
    Then read_server_status is asked, and read_server_processes only for status 3
    And status 3 with pgrep exit 1 asks remove_run, and a false answer then asks print_retained
    And every other answer asks print_retained and no removal, at most once

  # hd: python/honest-mutation/honest-mutation.hd::advance_cluster_start
  Scenario: advance_cluster_start accepts only a base the user owns with mode 0700
    Given progress: ClusterProgress at read_base and answer: Answer with a good base, then mode 0755, another owner and a link
    When advance_cluster_start is called for each
    Then only the good base goes on to write_owner_record

  # hd: python/honest-mutation/honest-mutation.hd::advance_cluster_start
  # spec: 9.6
  Scenario: advance_cluster_start keeps a start that never succeeded unless the stop succeeds
    Given progress: ClusterProgress and answer: Answer and facts: RunFacts, where start_server fails or the start is abandoned at start_server, then stop_server fails, and then succeeds
    When advance_cluster_start is called for each
    Then a failed stop_server asks print_retained once and asks no status read, process read or removal
    And a successful stop_server asks remove_run

  # hd: python/honest-mutation/honest-mutation.hd::abandon_cluster_start
  # spec: 9.6
  Scenario: abandon_cluster_start recovers by what was already asked
    Given progress: ClusterProgress with recorded false, then recorded true and launched false, then launched true, then already in recovery
    When abandon_cluster_start is called for each
    Then it is finished, then asks remove_run in phase removing, then asks stop_server in phase stopping, then is answered unchanged
    And start_unproven is true when the abandoned step is start_server and false when it is revoke_connect

  # hd: python/honest-mutation/honest-mutation.hd::begin_cluster_stop
  # spec: 9.6
  Scenario: begin_cluster_stop begins with the server stop
    Given cluster: Cluster
    When begin_cluster_stop is called
    Then phase is stopping and step is stop_server

  # hd: python/honest-mutation/honest-mutation.hd::advance_cluster_stop
  # spec: 9.6
  Scenario: advance_cluster_stop removes the run only after the server stopped
    Given progress: ClusterProgress and answer: Answer, with stop_server succeeding and remove_run succeeding, then failing, then with stop_server failing
    When advance_cluster_stop is called for each
    Then the unit succeeds, then asks print_retained after the false remove_run and fails, then asks print_retained with no remove_run and fails
    And remove_run is asked in phase stopping

  # hd: python/honest-mutation/honest-mutation.hd::begin_fixture_prepare
  # spec: 9.6
  Scenario: begin_fixture_prepare names a fixture inside the run from its tokens
    Given cluster: Cluster and tokens: JobTokens, twice with different tokens
    When begin_fixture_prepare is called for each
    Then role is job_<name>_role, database is job_<name>_db, directory is <cluster.directory>/job-<directory> and step is make_job_directory
    And target is postgresql://<role>:<password>@/<database>?host=<socket>&port=5432 with <socket> percent-encoded, and holds no superuser password
    And the two fixtures share no name or directory

  # hd: python/honest-mutation/honest-mutation.hd::begin_fixture_prepare
  # spec: 9.6
  Scenario: begin_fixture_prepare encodes every value of the target
    Given synthetic cluster: Cluster and tokens: JobTokens whose name, password and socket hold a space, ':', '@', '/', '?', '#', '&', '=', '+', '%', a quote and a non-ASCII letter
    When begin_fixture_prepare is called
    Then splitting the target as a URL and percent-decoding its user, password, path and host parameter answers the role, password, database and socket unchanged
    And the authority holds no host and the query holds exactly host and port

  # hd: python/honest-mutation/honest-mutation.hd::begin_fixture_prepare
  # spec: 9.6
  Scenario: begin_fixture_prepare names a target persist opens on the local socket
    Given a live disposable cluster and a prepared job database and role
    When persist classifies the fixture target and its own opener connects with it, for the pool and for the writer
    Then the engine is postgresql, both connections reach the job database as the job role over the Unix socket

  # hd: python/honest-mutation/honest-mutation.hd::advance_fixture_prepare
  # spec: 9.6
  Scenario: advance_fixture_prepare asks the six setup statements in order
    Given progress: FixtureProgress and answer: Answer, every answer succeeding
    When advance_fixture_prepare is called until step is NOTHING
    Then after make_job_directory the statements are create_role, create_database, revoke_connect, grant_connect, own_schema and open_database
    And password is set for create_role and NOTHING for every later step

  # hd: python/honest-mutation/honest-mutation.hd::advance_fixture_prepare
  # spec: 9.6
  Scenario: advance_fixture_prepare removes what it made when a statement fails
    Given progress: FixtureProgress and answer: Answer, where each setup statement in turn fails and each removal answer succeeds, then fails
    When advance_fixture_prepare is called for each
    Then it asks drop_database, drop_role and remove_job_directory and finishes failed whatever they answered

  # hd: python/honest-mutation/honest-mutation.hd::advance_fixture_prepare
  # spec: 9.6
  Scenario: advance_fixture_prepare stops when the job directory is not made
    Given progress: FixtureProgress at make_job_directory and answer: Answer that failed
    When advance_fixture_prepare is called
    Then step is NOTHING and failed is true

  # hd: python/honest-mutation/honest-mutation.hd::abandon_fixture_prepare
  # spec: 9.6
  Scenario: abandon_fixture_prepare removes an unfinished preparation
    Given progress: FixtureProgress preparing, then already removing
    When abandon_fixture_prepare is called for each
    Then it asks drop_database, then the second progress is answered unchanged

  # hd: python/honest-mutation/honest-mutation.hd::begin_fixture_remove
  # spec: 9.6
  Scenario: begin_fixture_remove begins with the database drop
    Given cluster: Cluster and fixture: Fixture
    When begin_fixture_remove is called
    Then step is run_job_statement with drop_database and password is NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::advance_fixture_remove
  # spec: 9.6
  Scenario: advance_fixture_remove asks all three removals and succeeds only when all did
    Given progress: FixtureProgress and answer: Answer, with each of the three removals in turn failing, then none
    When advance_fixture_remove is called for each
    Then drop_database, drop_role and remove_job_directory are asked each time, and succeeded is true only for the last

  # hd: python/honest-mutation/honest-mutation.hd::make_job_tree
  # spec: 9.6
  Scenario: make_job_tree mirrors the workspace and writes the job source only inside the copy
    Given base: str, runner_path: str inside a made-up workspace root holding two module folders and a dotted folder, owner: Owner, and job: Job with a source that differs from the file on disk
    When make_job_tree is called
    Then the directory holds a copy of the other folder with no link in it, a copy of the folder under test whose file at the job path holds job.source, an owner.json that holds owner, no entry whose name starts with a dot, and the workspace file still holds its own text

  # hd: python/honest-mutation/honest-mutation.hd::make_job_tree
  # spec: 9.6
  Scenario: make_job_tree replaces a directory of its name left by an earlier process
    Given runner_path: str and job: Job in a made-up workspace, and a directory of the name this process would use that already holds a file
    When make_job_tree is called
    Then it answers the directory with the old file gone and the job source in place of the copy

  # hd: python/honest-mutation/honest-mutation.hd::make_job_tree
  # spec: 9.6
  Scenario: make_job_tree leaves out a root entry the user cannot read
    Given a made-up workspace root holding a readable folder and a file with no permissions
    When make_job_tree is called
    Then it answers a directory that holds the readable folder and the job source, and the unreadable file is either absent or still unreadable there

  # hd: python/honest-mutation/honest-mutation.hd::make_job_tree
  # spec: 9.6
  Scenario: make_job_tree makes a plain copy where no clone is offered
    Given a platform that offers no clone, a made-up workspace root and a job
    When make_job_tree is called
    Then the directory holds a plain copy of every non-dot entry, a write in it does not reach the workspace and the job source is in the copy of the module under test

  # hd: python/honest-mutation/honest-mutation.hd::make_job_tree
  # spec: 9.6
  Scenario: make_job_tree removes its directory and answers NOTHING when the copy fails
    Given runner_path: str whose job path is outside the workspace root
    When make_job_tree is called
    Then it answers NOTHING and no honest-mutation-job directory remains
    And ENOSPC or EDQUOT during job-tree setup removes the incomplete tree and returns the storage error number

  # hd: python/honest-mutation/honest-mutation.hd::remove_job_tree
  # spec: 9.6
  Scenario: remove_job_tree removes the directory and not what its links point at
    Given top: str holding a link to a folder outside it, then top absent
    When remove_job_tree is called for each
    Then the first call removes top and leaves the folder outside, and the second raises nothing

  # hd: python/honest-mutation/honest-mutation.hd::process_start
  # spec: 9.6
  Scenario: process_start answers the start text, the empty text, or NOTHING
    Given the number of this process, the number of a process that has ended, and a ps that cannot be run
    When process_start is called for each
    Then it answers a non-empty text for this process, the empty text for the ended one, and NOTHING when ps cannot be run

  # hd: python/honest-mutation/honest-mutation.hd::read_wall_time
  # spec: 9.6
  Scenario: read_wall_time reads the wall clock
    Given the wall clock
    When read_wall_time is called
    Then it answers seconds since the epoch within a few seconds of the clock

  # hd: python/honest-mutation/honest-mutation.hd::spawn_worker
  # spec: 9.6
  Scenario: spawn_worker writes a lease into a launcher copy only when it cannot take the lock
    Given spawn_worker running from a launcher copy whose lock another open file holds exclusively, and one on a platform with no lock, with a context whose process records whether the lease existed when it started
    When spawn_worker is called
    Then in both the lease existed at the start and holds an expiry 60 seconds ahead on the wall clock, the worker is handed NOTHING for the lock, and no lease is written when the code does not run from a launcher copy

  # hd: python/honest-mutation/honest-mutation.hd::spawn_worker
  # spec: 9.6
  Scenario: spawn_worker hands the lock to the worker and writes no lease
    Given spawn_worker running from a launcher copy on a platform with whole-file locks, with a context whose process records its arguments when it starts
    When spawn_worker is called
    Then the last argument of the worker is an open lock file, a second open file is refused an exclusive lock on it while the process object holds it, the parent's own copy is closed, and no lease file exists

  # hd: python/honest-mutation/honest-mutation.hd::hold_lock
  # spec: 9.6
  Scenario: hold_lock takes a shared lock and answers the open file
    Given a directory
    When hold_lock is called
    Then it answers an open file, a second open file is refused an exclusive lock on directory/held.lock without waiting, a shared lock is granted to a third, and the lock is free once the answer is closed

  # hd: python/honest-mutation/honest-mutation.hd::hold_lock
  # spec: 9.6
  Scenario: hold_lock answers NOTHING when the lock cannot be taken
    Given a directory whose lock another open file holds exclusively, a directory that does not exist, and a platform with no whole-file lock
    When hold_lock is called
    Then it answers NOTHING for each, raises nothing and leaves no file descriptor open

  # hd: python/honest-mutation/honest-mutation.hd::read_owner
  # spec: 9.6
  Scenario: read_owner answers this process and its start
    Given this process
    When read_owner is called
    Then it answers this process number and what process_start answers for it

  # hd: python/honest-mutation/honest-mutation.hd::claim_directory
  # spec: 9.6
  Scenario: claim_directory writes the owner record as JSON
    Given directory: str, name: str and owner: Owner
    When claim_directory is called
    Then directory/name reads back as owner and no other file is made

  # hd: python/honest-mutation/honest-mutation.hd::controller_copy
  # spec: 9.6
  Scenario: controller_copy names the launcher copy that holds a file
    Given a file inside honest-mutation-controller-x/src/honest_mutation, and one in an ordinary folder
    When controller_copy is called for each
    Then the first answers the copy directory and the second answers NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::read_claims
  # spec: 9.6
  Scenario: read_claims lists only readable entries of the two kinds
    Given base: str holding a job entry, a controller entry with a worker record and a lease, a symbolic link of the right name, an entry with no owner record, an entry with a record that is not JSON and an unrelated entry
    When read_claims is called
    Then it answers the job entry and the controller entry with its worker, its lease expiry and held true while another open file holds its lock and false when none does, and no other

  # hd: python/honest-mutation/honest-mutation.hd::decide_stale
  # spec: 9.6
  Scenario: decide_stale removes only an entry whose owner and workers are all gone
    Given claims whose owner is live, ended, unknown and reused by another process, with and without a live worker, with an unexpired lease and with an expired one, with its lock held and not held, and one not owned by the user, and now: float
    When decide_stale is called
    Then it answers only the owned entries whose owner is not live, none of whose workers is live, whose lock is not held and none of whose leases expires after now

  # hd: python/honest-mutation/honest-mutation.hd::sweep_stale
  # spec: 9.6
  Scenario: sweep_stale removes dead directories and keeps live ones
    Given base: str holding a job directory and a controller copy of an ended process, a job directory of this process, a controller copy of an ended process with a live worker, one with an unexpired lease, one with an expired lease and one whose lock another process holds
    When sweep_stale is called
    Then it answers 3, removes the dead job directory, the dead copy and the copy with the expired lease, and leaves the other four

  # hd: python/honest-mutation/honest-mutation.hd::make_base
  # spec: 9.6
  Scenario: make_base creates an absent base and leaves an existing mode
    Given base: str that is absent under a restrictive umask, then exists with mode 0755, then cannot be made
    When make_base is called for each with TMPDIR set elsewhere
    Then it answers true with base of mode 0700, true with 0755 unchanged, then false

  # hd: python/honest-mutation/honest-mutation.hd::write_owner_record
  # spec: 9.6
  Scenario: write_owner_record puts the record in place through a draft
    Given cluster: Cluster and pid: int and started: str, with a permissive umask
    When write_owner_record is called
    Then <directory>.owner.tmp is created exclusively and renamed to <directory>.owner of mode 0600
    And it is one JSON object with the keys pid, started and directory and holds no password

  # hd: python/honest-mutation/honest-mutation.hd::write_owner_record
  # spec: 9.6
  Scenario: write_owner_record removes only its draft when it fails
    Given cluster: Cluster and pid: int and started: str, where the write fails, the rename fails and an exception leaves the card, beside another run's record
    When write_owner_record is called for each
    Then no draft remains, the other record is unchanged, and an OSError answers false

  # hd: python/honest-mutation/honest-mutation.hd::make_run_directories
  # spec: 9.6
  Scenario: make_run_directories makes the run and socket directories with mode 0700
    Given cluster: Cluster with its owner record, with a permissive and a restrictive umask, then a directory that cannot be made
    When make_run_directories is called for each
    Then directory and socket have mode 0700, and the failure answers false

  # hd: python/honest-mutation/honest-mutation.hd::make_run_directories
  # spec: 9.6
  Scenario: make_run_directories records the identity of the directory it made
    Given a run with its owner record, then one whose directory already exists
    When make_run_directories is called for each
    Then the record gains the identity of the made directory and keeps its other keys, and the existing directory answers false with the record unchanged

  # hd: python/honest-mutation/honest-mutation.hd::write_password_file
  # spec: 9.6
  Scenario: write_password_file writes the password to a new private file
    Given cluster: Cluster, then the same cluster with the file already present
    When write_password_file is called for each
    Then <directory>/password has mode 0600 and holds admin_password, then it answers false and nothing is printed

  # hd: python/honest-mutation/honest-mutation.hd::remove_password_file
  # spec: 9.6
  Scenario: remove_password_file removes the password file
    Given cluster: Cluster with the file, then without it
    When remove_password_file is called for each
    Then it answers true with the file gone, then false
    And no other path in the run directory changes

  # hd: python/honest-mutation/honest-mutation.hd::run_initdb
  # spec: 9.6
  Scenario: run_initdb runs initdb with the declared arguments
    Given cluster: Cluster with a recording initdb that exits 0, then 1, then is missing
    When run_initdb is called for each
    Then the arguments are -D <directory>/data --no-locale --encoding=UTF8 -A scram-sha-256 -U postgres --pwfile=<directory>/password and hold no password
    And the child has its own session, umask 077, the inherited environment, an empty standard input and discarded output
    And it answers true only for exit 0

  # hd: python/honest-mutation/honest-mutation.hd::run_initdb
  # spec: 9.6
  Scenario: run_initdb ends initdb at its bound
    Given cluster: Cluster with an initdb that starts a child in its group and does not return
    When run_initdb is called
    Then the group is killed at 60 seconds and it answers false

  # hd: python/honest-mutation/honest-mutation.hd::append_config
  # spec: 9.6
  Scenario: append_config writes the private socket settings and the parent reserve
    Given cluster: Cluster and workers: int 7, then 9, then an unwritable configuration
    When append_config is called for each
    Then data has mode 0700 and postgresql.conf ends with listen_addresses='', port=5432, unix_socket_directories='<socket>', unix_socket_permissions=0700, max_connections of 38, then 48, superuser_reserved_connections=3, log_statement='none', log_min_error_statement='panic', log_min_duration_statement=-1, log_min_duration_sample=-1 and log_transaction_sample_rate=0
    And the unwritable case answers false

  # hd: python/honest-mutation/honest-mutation.hd::append_config
  # spec: 9.6
  Scenario: append_config keeps a failed role statement out of the server log
    Given cluster: Cluster started on installed PostgreSQL binaries through the cards, with PGOPTIONS in the parent asking for log_min_error_statement=error
    When run_job_statement runs create_role twice for one Fixture with a recognisable password, so that the second fails
    Then the server log holds the error and does not hold the password

  # hd: python/honest-mutation/honest-mutation.hd::start_server
  # spec: 9.6
  Scenario: start_server runs pg_ctl start under its bound
    Given cluster: Cluster with a pg_ctl that exits 0, then 1, then is missing, then does not return
    When start_server is called for each
    Then the arguments are -D <directory>/data -l <directory>/log -w -t 30 start, run as run_initdb runs its child
    And it answers true only for exit 0, and kills the group at 40 seconds

  # hd: python/honest-mutation/honest-mutation.hd::run_cluster_revoke
  # spec: 9.6
  Scenario: run_cluster_revoke revokes CONNECT from PUBLIC in a bounded psql
    Given cluster: Cluster and catalog: Catalog "postgres", then "template1", with a psql that exits 0, then 1, then is missing, then does not return
    When run_cluster_revoke is called for each
    Then psql runs with -X -q -w -v ON_ERROR_STOP=1 -h <socket> -p 5432 -U postgres -d postgres -f - and reads REVOKE CONNECT ON DATABASE <catalog> FROM PUBLIC from standard input
    And with PGOPTIONS, PGSERVICE and PGHOSTADDR set in the parent, the child's only variable whose name starts with PG is PGPASSWORD, no argument holds it, and the child has its own session and umask 077
    And it answers true only for exit 0, and kills the group at 30 seconds

  # hd: python/honest-mutation/honest-mutation.hd::run_cluster_revoke
  # spec: 9.6
  Scenario: run_cluster_revoke on a live cluster leaves password authentication in force
    Given cluster: Cluster started on installed PostgreSQL binaries through the cards
    When run_cluster_revoke has run for both catalogs
    Then a superuser connection without its password is refused, there is no TCP listener and PUBLIC cannot connect to postgres or template1

  # hd: python/honest-mutation/honest-mutation.hd::run_job_statement
  # spec: 9.6
  Scenario: run_job_statement writes only the statement its word selects
    Given cluster: Cluster and fixture: Fixture and statement: JobStatement of each of the eight words and password: str | NOTHING
    When run_job_statement is called for each
    Then standard input is CREATE ROLE with LOGIN PASSWORD NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 5, CREATE DATABASE with CONNECTION LIMIT 0, REVOKE CONNECT from PUBLIC, GRANT CONNECT, CREATE to the role, ALTER SCHEMA public OWNER TO the role, ALTER DATABASE CONNECTION LIMIT -1, DROP DATABASE WITH (FORCE) and DROP ROLE
    And own_schema alone runs with -d <database> and every other with -d postgres
    And password is written for create_role only and no argument holds a password

  # hd: python/honest-mutation/honest-mutation.hd::run_job_statement
  # spec: 9.6
  Scenario: run_job_statement is true only for a psql that exits 0 within its bound
    Given cluster: Cluster and fixture: Fixture, with each statement word in turn and a psql that exits 1, is missing, then does not return
    When run_job_statement is called for each
    Then it answers false, and a psql that does not return is killed with its group at 30 seconds

  # hd: python/honest-mutation/honest-mutation.hd::run_job_statement
  # spec: 9.6
  Scenario: run_job_statement limits what the job role can reach
    Given cluster: Cluster on a live server and the fixtures of two jobs
    When the six setup statements have run for each
    Then each role has no other membership and cannot connect to the other database, create, alter or drop other roles, databases or tablespaces, or run ALTER SYSTEM
    And each database is owned by the superuser and its schema public by the role

  # hd: python/honest-mutation/honest-mutation.hd::run_job_statement
  # spec: 9.6
  Scenario: run_job_statement keeps another job role out before and after CONNECT is revoked
    Given cluster: Cluster on a live server and the live role of another job, which tries to connect after each setup statement
    When the six setup statements run
    Then every attempt is refused, and the new role can connect after open_database

  # hd: python/honest-mutation/honest-mutation.hd::run_job_statement
  # spec: 9.6
  Scenario: run_job_statement gives the job role a connection limit it cannot raise or pass
    Given cluster: Cluster on a live server started for two workers, and one Fixture for each
    When each role tries to raise its limit, opens 5 connections and then one more
    Then every change and every sixth connection is refused, and the superuser can still connect

  # hd: python/honest-mutation/honest-mutation.hd::run_job_statement
  # spec: 9.6
  Scenario: run_job_statement drops a database with a session open and the role with its settings
    Given cluster: Cluster on a live server and fixture: Fixture whose killed job left a session open and changed its own password and settings
    When drop_database and then drop_role are run
    Then both answer true and neither database, role nor changed setting remains

  # hd: python/honest-mutation/honest-mutation.hd::stop_server
  # spec: 9.6
  Scenario: stop_server stops the server in immediate mode and removes nothing
    Given cluster: Cluster with a pg_ctl that exits 0, then 1, then is missing
    When stop_server is called for each
    Then the arguments are -D <directory>/data -m immediate -w -t 5 stop, the child has its own session, standard input /dev/null and discarded output
    And it answers true only for exit 0, and the directory and record remain

  # hd: python/honest-mutation/honest-mutation.hd::stop_server
  # spec: 9.6
  Scenario: stop_server answers false within the bound when the stop hangs
    Given cluster: Cluster whose pg_ctl starts a child in its group and does not return
    When stop_server is called
    Then the group is killed at 10 seconds, it answers false and the directory and record remain

  # hd: python/honest-mutation/honest-mutation.hd::remove_run
  # spec: 9.6
  Scenario: remove_run removes the record only after the directory
    Given cluster: Cluster this campaign made under a verified base, whose directory holds data and s and no job entry, with its owner record, then one whose directory cannot be removed, then one whose record cannot be removed
    When remove_run is called for each
    Then it answers true with directory and then record gone, false with the record kept, then false with the record present
    And nothing is raised and another run's directory and record are unchanged
    And a directory that is a symbolic link answers false with the link, its target and the record unchanged, and a link inside the tree leaves its target unchanged

  # hd: python/honest-mutation/honest-mutation.hd::remove_run
  # spec: 9.6
  Scenario: remove_run refuses what it cannot prove before it removes anything
    Given a directory that existed before the run, one replaced after it was made, a link, a folder deeper than the base, one outside the base, another process's run, a base of the wrong mode and a record naming another directory
    When remove_run is called for each
    Then it answers false, no removal is attempted and every file is unchanged
    And the cluster stop then asks for print_retained, which writes the recovery line unchanged

  # hd: python/honest-mutation/honest-mutation.hd::make_job_directory
  # spec: 9.6
  Scenario: make_job_directory makes the fixture directory with mode 0700
    Given fixture: Fixture, with a permissive umask, then a directory that cannot be made
    When make_job_directory is called for each
    Then fixture.directory has mode 0700, and the failure answers false

  # hd: python/honest-mutation/honest-mutation.hd::make_job_directory
  # spec: 9.6
  Scenario: make_job_directory records the identity of the directory it made
    Given a prepared fixture, then one whose directory already exists
    When make_job_directory is called for each
    Then a record with mode 0600 names the directory and its identity, and the existing directory answers false and gets no record

  # hd: python/honest-mutation/honest-mutation.hd::remove_job_directory
  # spec: 9.6
  Scenario: remove_job_directory removes the fixture tree and nothing else
    Given fixture: Fixture whose directory holds a tree and a link to a file outside, beside another job directory, then a tree that cannot be removed
    When remove_job_directory is called for each
    Then it answers true with the tree gone, the outside file and other job directory unchanged, then false with nothing raised
    And a fixture directory that is a symbolic link answers false with the link and its target unchanged

  # hd: python/honest-mutation/honest-mutation.hd::remove_job_directory
  # spec: 9.6
  Scenario: remove_job_directory refuses what it cannot prove before it removes anything
    Given a directory that existed before the job, one replaced after it was made, a link, a folder deeper than the job directory, one outside the run, a run that is not this campaign's, another name and a record naming another directory
    When remove_job_directory is called for each
    Then it answers false, no removal is attempted and every file and record is unchanged

  # hd: python/honest-mutation/honest-mutation.hd::print_retained
  # spec: 9.6
  Scenario: print_retained writes the recovery paths to stderr
    Given cluster: Cluster with a recognisable admin_password
    When print_retained is called
    Then stderr gets exactly 'mutate: PostgreSQL cluster cleanup is incomplete: run directory <directory> and owner record <directory>.owner are kept. Stop any server on <directory>/data, remove the directory, then the record.' and a newline
    And the line holds no password, and a failed delivery raises nothing

  # hd: python/honest-mutation/honest-mutation.hd::spawn_worker
  # spec: 9.6
  Scenario: spawn_worker hands its worker the given root
    Given root: str naming a fixture tree and module: str and worker: int and bounds: Bounds and fixture: Fixture | NOTHING, with the current directory elsewhere and the environment naming another tree
    When spawn_worker is called and its worker takes a job
    Then the worker's target is serve_jobs and it receives that root unchanged
    And it runs root/honest-<module>/conformance/run_conformance.py of the fixture tree

  # hd: python/honest-mutation/honest-mutation.hd::spawn_worker
  # spec: 9.6
  Scenario: spawn_worker starts one new process for one job
    Given root: str and module: str naming persist, then another module, and worker: int and bounds: Bounds and fixture: Fixture, then NOTHING
    When spawn_worker is called for each
    Then each starts one new process with one task pipe and one result pipe and answers its handle
    And the worker's timeout is bounds.timeout_seconds
    And the worker receives the fixture it is handed, and spawn_worker creates no directory, database or cluster
    And the job process is given no Cluster and no superuser password

  # hd: python/honest-mutation/honest-mutation.hd::spawn_worker
  # spec: 9.6
  Scenario: spawn_worker starts a fresh interpreter that inherits no state of the parent
    Given a parent that has changed a module attribute in memory, and two calls with the same root: str, module: str, worker: int, bounds: Bounds and fixture: Fixture | NOTHING
    When spawn_worker is called twice and each worker takes a job
    Then each process uses the multiprocessing spawn start method and runs sys.executable
    And neither job sees the parent's changed attribute
    And the two process IDs differ from each other and from the parent's

  # hd: python/honest-mutation/honest-mutation.hd::spawn_worker
  # spec: 9.6
  Scenario: spawn_worker gives the next job a working directory after an earlier job deleted its own
    Given a first job that enters a new temporary directory, deletes it and does not finish within bounds.timeout_seconds, and a second job whose suite asks for the working directory and exits zero
    When spawn_worker is called for each job in turn with the same worker: int, the first process reaped before the second starts
    Then the first job's message has ending alarm
    And the second job's message has ending exit_zero

  # hd: python/honest-mutation/honest-mutation.hd::spawn_worker
  # spec: 9.6
  Scenario: spawn_worker keeps an earlier job's audit hook out of the next job
    Given a first job whose suite adds an audit hook that writes a marker file on the event probe.sentinel, and a second job whose suite raises that event
    When spawn_worker is called for each job in turn with the same worker: int, the first process reaped before the second starts
    Then both jobs send a message
    And no marker file exists

  # hd: python/honest-mutation/honest-mutation.hd::spawn_worker
  # spec: 9.6
  Scenario: spawn_worker answers NOTHING when its process does not start
    Given root: str and module: str and worker: int and bounds: Bounds and fixture: Fixture, then NOTHING, where in turn making the first pipe, making the second pipe, building the process and starting it raises an Exception, then the parent's close of the ends the process holds raises after the start
    When spawn_worker is called for each
    Then each answers NOTHING, raises no Exception and does not retry
    And every pipe end it made has had a close attempted, also when an earlier close raised OSError
    And no process of the call is left running, and the one that had started is killed and joined
    And the fixture it was handed is not removed
    And a BaseException that is not an Exception, raised while the process starts, leaves spawn_worker after the same cleanup

  # hd: python/honest-mutation/honest-mutation.hd::send_job
  Scenario: send_job answers false when the pipe refuses the task
    Given process: handle with an open task pipe, then one whose pipe refuses the task, and job: Job
    When send_job is called for each
    Then the first answers true and the second answers false

  # hd: python/honest-mutation/honest-mutation.hd::read_worker
  Scenario: read_worker takes one look at a worker without blocking
    Given process: handle of a live worker with no result waiting and worker: int
    When read_worker is called
    Then it returns at once with a Sight for that worker that is alive, has no result, no channel failure and message NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::read_worker
  Scenario: read_worker marks a receive error as a failed channel
    Given process: handle whose result pipe raises on receive and worker: int
    When read_worker is called
    Then the Sight has channel_failed true
    And it raises nothing

  # hd: python/honest-mutation/honest-mutation.hd::read_worker
  Scenario: read_worker carries a received message dict as the Sight's message
    Given process: handle of a worker that sent a dict with the keys ending, errno, reason and law, and worker: int
    When read_worker is called
    Then Sight.message is that dict and has_result is true

  # hd: python/honest-mutation/honest-mutation.hd::read_worker
  # spec: 9.6, 9.7.5
  Scenario: read_worker treats a message with an unknown ending as a failed channel
    Given process: handle of a live worker that sent a dict with ending "finished", errno NOTHING and reason "anything", and worker: int
    When read_worker is called
    Then the Sight has has_result true, channel_failed true and message NOTHING
    And it raises nothing

  # hd: python/honest-mutation/honest-mutation.hd::kill_worker
  Scenario: kill_worker kills one worker
    Given process: handle of a live worker, with a second live worker beside it
    When kill_worker is called
    Then that worker is killed, the other is not, and the answer is NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::reap_worker
  # spec: 9.6
  Scenario: reap_worker disposes of one process and touches no fixture
    Given process: handle of a worker with a prepared fixture, then one whose disposal fails
    When reap_worker is called for each
    Then the first joins the worker, closes both pipes and answers true, leaving the database, role, directory and cluster in place
    And the second answers false and nothing is raised

  # hd: python/honest-mutation/honest-mutation.hd::reap_worker
  # spec: 9.6
  Scenario: reap_worker lets a stopping worker exit and kills one that stays past 2 seconds
    Given process: handle of a worker that exits on the stop NOTHING after running its own exit cleanup, then one that does not exit
    When reap_worker is called for each
    Then the first exits by itself, its exit cleanup has run and it is not killed
    And the second is waited for at most 2 seconds and then killed
    And each is joined and both of its pipes are closed, and the first answers true

  # hd: python/honest-mutation/honest-mutation.hd::only_repeat_fails
  # spec: 9.6
  Scenario: only_repeat_fails is true when a repeated identity is the one failure
    Given inventory: Inventory with a repeated located identity and no unparsed unit, and tally: Tally, baseline: Outcome survived, record_readable: bool true and stopped: IncompleteCause | NOTHING that is NOTHING, with every change caught, then with a set-aside survivor and an excused undecided change
    When only_repeat_fails is called for each
    Then it returns true for each

  # hd: python/honest-mutation/honest-mutation.hd::only_repeat_fails
  Scenario: only_repeat_fails is false when anything else fails the gate
    Given the arguments of a true case, changed in turn to have no repeat, a caught baseline, an undecided baseline, record_readable false, stopped harness_fault, an unparsed unit, an undeclared entry, an unspliced entry, an unexcused undecided entry, and a total one greater than the changes accounted for
    When only_repeat_fails is called for each
    Then it returns false for each

  # hd: python/honest-mutation/honest-mutation.hd::print_record_fault
  # spec: 9.6
  Scenario: print_record_fault writes the one set-aside record line to stderr
    Given module: str "check"
    When print_record_fault is called
    Then stderr receives exactly the line 'mutate: honest-check — set-aside record honest-check/conformance/mutants_setaside.json is malformed or cannot be read, so the run has no usable approvals and the gate does not pass.' followed by one newline
    And the line carries no absolute path, no record content and no exception text
    And stdout receives nothing and the answer is NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::print_record_fault
  # spec: 9.6
  Scenario: print_record_fault absorbs a stderr write that fails
    Given module: str "check" and a stderr with no file descriptor that raises OSError on write
    When print_record_fault is called for each
    Then nothing is raised and the answer is NOTHING
    And stdout receives nothing and the line is not retried

  # hd: python/honest-mutation/honest-mutation.hd::print_record_fault
  # spec: 9.6
  Scenario: print_record_fault absorbs a stderr flush that fails
    Given module: str "check" and a stderr that raises OSError on flush
    When print_record_fault is called for each
    Then nothing is raised and the answer is NOTHING
    And stdout receives nothing

  # hd: python/honest-mutation/honest-mutation.hd::print_record_fault
  # spec: 9.6
  Scenario: print_record_fault loses the line on an absent, closed or unencodable stderr
    Given module: str "check" and sys.stderr that is None, then closed, then one with a file descriptor, ascii encoding and the strict error handler
    When print_record_fault is called for each
    Then nothing is raised and each answer is NOTHING
    And stdout receives nothing

  # hd: python/honest-mutation/honest-mutation.hd::print_record_fault
  # spec: 9.6
  Scenario: print_record_fault encodes the line with the stream's own encoding and error handler
    Given module: str "check" and a stderr on a pipe with ascii encoding and the replace error handler, holding earlier text still buffered
    When print_record_fault is called for each
    Then the pipe receives the earlier text first, then the line with a question mark for its dash, then one newline

  # hd: python/honest-mutation/honest-mutation.hd::print_record_fault
  # spec: 9.6
  Scenario: print_record_fault raises an error the delivery rule does not name
    Given module: str "check" and a stderr with no file descriptor that raises RuntimeError on write
    When print_record_fault is called for each
    Then the RuntimeError is raised

  # hd: python/honest-mutation/honest-mutation.hd::print_repeat
  # spec: 9.6
  Scenario: print_repeat writes the one repeated-identity line to stderr
    Given module: str "check"
    When print_repeat is called
    Then stderr receives exactly "mutate: honest-check — repeated located identity: the generator produced one located identity more than once, so the harness cannot tell those changes apart and the gate does not pass." and a newline
    And stdout receives nothing

  # hd: python/honest-mutation/honest-mutation.hd::print_repeat
  # spec: 9.6
  Scenario: print_repeat absorbs a stderr write that fails
    Given module: str "check" and a stderr with no file descriptor that raises OSError on write
    When print_repeat is called for each
    Then nothing is raised and the answer is NOTHING
    And stdout receives nothing

  # hd: python/honest-mutation/honest-mutation.hd::print_repeat
  # spec: 9.6
  Scenario: print_repeat absorbs a stderr flush that fails
    Given module: str "check" and a stderr that raises OSError on flush
    When print_repeat is called for each
    Then nothing is raised and the answer is NOTHING
    And stdout receives nothing

  # hd: python/honest-mutation/honest-mutation.hd::print_repeat
  # spec: 9.6
  Scenario: print_repeat loses the line on an absent or closed stderr
    Given module: str "check" and sys.stderr that is None, then closed
    When print_repeat is called for each
    Then nothing is raised and stdout receives nothing

  # hd: python/honest-mutation/honest-mutation.hd::close_run
  # spec: 9.6
  Scenario: close_run passes a run with no failed module and advises
    Given repeat_only: list<bool> that is an empty list
    When close_run is called
    Then status is 0 and advise is true

  # hd: python/honest-mutation/honest-mutation.hd::close_run
  # spec: 9.6
  Scenario: close_run fails without advice when every failed module fails by a repeat alone
    Given repeat_only: list<bool> that is [true], then [true, true]
    When close_run is called for each
    Then status is 1 and advise is false for each

  # hd: python/honest-mutation/honest-mutation.hd::close_run
  # spec: 9.6
  Scenario: close_run fails with advice when any failed module fails by more than a repeat
    Given repeat_only: list<bool> that is [false], then [true, false], then [false, true]
    When close_run is called for each
    Then status is 1 and advise is true for each

  # hd: python/honest-mutation/honest-mutation.hd::build_inventory
  Scenario: build_inventory keeps every generated change and makes jobs for those that can run
    Given sources: list<Source> and parsed: Parsed, whose changes include one that can run and one that cannot be placed, and whose unparsed names one further unit
    When build_inventory is called
    Then candidates holds every generated change in generator order, with none dropped
    And jobs holds one job for each change that can run, with its inventory position and changed source
    And unparsed names the unit that did not parse

  # hd: python/honest-mutation/honest-mutation.hd::build_inventory
  # spec: 9.6
  Scenario: build_inventory keeps a change listed twice as two candidates that repeat a located identity
    Given sources: list<Source> and parsed: Parsed, whose changes list one located change from the published generator twice
    When build_inventory is called
    Then candidates holds two candidates for that change
    And mutate_capture.repeats_located of the candidates is true

  # hd: python/honest-mutation/honest-mutation.hd::build_inventory
  Scenario: build_inventory keeps a change whose numeric range is missing as a candidate with no job
    Given sources: list<Source> and parsed: Parsed, whose changes include one whose location matches no node of its unit's tree
    When build_inventory is called
    Then candidates holds that change, with the outcome unspliced and the cause unknown_site
    And jobs holds no job for its inventory position

  # hd: python/honest-mutation/honest-mutation.hd::start_schedule
  Scenario: start_schedule makes every job pending and spawns no more workers than jobs
    Given jobs: list<Job> holding two jobs and workers: int 4, then jobs holding five jobs and workers 2
    When start_schedule is called for each
    Then pending holds every job
    And each makes two workers numbered 0 and 1, with one spawn action each in that order and both listed idle in that order
    And busy, outcomes and reasons are empty and done is false

  # hd: python/honest-mutation/honest-mutation.hd::start_schedule
  Scenario: start_schedule is done at once with no jobs
    Given jobs: list<Job> that is empty and workers: int 4
    When start_schedule is called
    Then there are no workers and no actions
    And done is true

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  # spec: 9.6
  Scenario: advance_schedule keeps a delivered result although the worker has since ended
    Given schedule: Schedule with one busy worker and no pending job and sights: list<Sight> and refused: list<int> and now: float and bounds: Bounds, where the Sight holds a result with ending returned, alive false, and the worker is past its deadline
    When advance_schedule is called
    Then the job's outcome is survived with cause NOTHING
    And the one action is reap for that worker, carrying that job
    And the worker is not listed idle

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  Scenario: advance_schedule judges liveness before memory and deadline
    Given schedule: Schedule with one busy worker and sights: list<Sight> and refused: list<int> and now: float and bounds: Bounds, where the Sight has no result and alive false, with resident bytes over the cap and the deadline passed
    When advance_schedule is called
    Then the job's outcome is undecided with harness_fault

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  Scenario: advance_schedule records a bound for a live worker over its memory cap or past its deadline
    Given schedule: Schedule with one busy worker and sights: list<Sight> and refused: list<int> and now: float and bounds: Bounds, where a live worker with no result is in turn over the memory cap and past the deadline, and past the deadline only
    When advance_schedule is called
    Then the outcomes are undecided with memory_bound and undecided with time_bound

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  Scenario: advance_schedule counts equality as inside each bound
    Given schedule: Schedule with one busy worker and sights: list<Sight> and refused: list<int> and now: float and bounds: Bounds, where a live worker with no result in turn has resident bytes equal to memory_bytes, one above it, resident bytes NOTHING, has been busy exactly deadline_seconds, and longer than that
    When advance_schedule is called for each
    Then equal resident bytes, NOTHING and exactly deadline_seconds leave the worker busy with no outcome
    And one byte above is undecided with memory_bound and longer than deadline_seconds is undecided with time_bound

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  Scenario: advance_schedule records the host's reason for each bound
    Given schedule: Schedule with one busy worker and sights: list<Sight> and refused: list<int> and now: float and bounds: Bounds with deadline_seconds 45, where a live worker is past its deadline, then over its memory cap, then not alive with no result
    When advance_schedule is called for each
    Then the reason at the job's position is 'killed at the 45s deadline', then 'killed at the worker memory ceiling'
    And the harness_fault has a reason that is not empty

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  Scenario: advance_schedule records a delivered message's reason
    Given schedule: Schedule with one busy worker and sights: list<Sight> and refused: list<int> and now: float and bounds: Bounds, where the delivered message has a reason
    When advance_schedule is called
    Then reasons holds that text at the job's position

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  Scenario: advance_schedule treats a refused send as a failed channel
    Given schedule: Schedule with one busy worker and sights: list<Sight> and refused: list<int> and now: float and bounds: Bounds, where refused names the busy worker, which is alive and inside its bounds
    When advance_schedule is called
    Then the job's outcome is undecided with harness_fault

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  # spec: 9.6, 9.7.5
  Scenario: advance_schedule records the parent's diagnostic for a failed channel with a result
    Given schedule: Schedule with one busy worker and no pending job and sights: list<Sight> and refused: list<int> that is empty and now: float and bounds: Bounds, where the worker is alive, has_result true, channel_failed true and message NOTHING
    When advance_schedule is called
    Then the job's outcome is undecided with harness_fault
    And the job's reason is "the worker or its channel failed"
    And the actions are kill then reap, and the reap carries the held job

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  Scenario: advance_schedule judges a refused worker that has no Sight
    Given schedule: Schedule with busy workers 0 and 1 and no pending job and sights: list<Sight> that is empty and refused: list<int> naming 1 then 0 and now: float and bounds: Bounds
    When advance_schedule is called
    Then both jobs are undecided with harness_fault and no result or observation is assumed
    And worker 1 and then worker 0 each get kill then reap actions, each reap carrying that worker's judged job, and no spawn is listed

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  Scenario: advance_schedule judges refused workers without a Sight after those with one
    Given schedule: Schedule with busy workers 0 and 1 and no pending job and sights: list<Sight> holding only a dead worker 1 and refused: list<int> naming 0 and now: float and bounds: Bounds
    When advance_schedule is called
    Then the actions are kill and reap for worker 1, then kill and reap for worker 0

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  Scenario: advance_schedule leaves a busy worker with neither a Sight nor a refusal busy
    Given schedule: Schedule with one busy worker past its deadline and sights: list<Sight> that is empty and refused: list<int> that is empty and now: float and bounds: Bounds
    When advance_schedule is called
    Then the worker stays busy, no outcome is recorded, no action is listed and done is false

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  Scenario: advance_schedule tells a storage fault from a catch by the error number
    Given schedule: Schedule with one busy worker and sights: list<Sight> and refused: list<int> and now: float and bounds: Bounds, where the delivered message has ending os_error with errno ENOSPC, then EDQUOT, then ENOENT
    When advance_schedule is called
    Then the outcomes are undecided with storage_bound, undecided with storage_bound, and caught

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  Scenario: advance_schedule sends pending jobs to idle workers and is done when none remain
    Given a schedule with one pending job and one idle worker, then a schedule with no pending and no busy job, and sights: list<Sight> empty and refused: list<int> empty and now: float and bounds: Bounds
    When advance_schedule is called for each
    Then the first lists a send action with that job and is not done
    And the second is done

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  # spec: 9.6
  Scenario: advance_schedule disposes of a worker the parent judged and names the judged job on its reap
    Given schedule: Schedule with one busy worker and sights: list<Sight> and refused: list<int> and now: float and bounds: Bounds, where the worker in turn has a failed channel, is dead with no result, is over the memory cap and is past its deadline, each with no pending job and then with one
    When advance_schedule is called for each
    Then with no pending job the actions are kill then reap, and the worker is not listed idle
    And with one pending job the actions are kill, reap, spawn and send for that number, in that order, and the send carries the pending job
    And the reap carries the judged job, and the kill and spawn actions have job NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  # spec: 9.6
  Scenario: advance_schedule reaps a live worker that delivered a result whatever ending it reports
    Given schedule: Schedule with one busy worker and sights: list<Sight> and refused: list<int> and now: float and bounds: Bounds, where the worker is alive and delivered a result whose ending in turn is returned, alarm, memory_error, worker_exception and cleanup_failed, each with no pending job and then with one
    When advance_schedule is called for each
    Then no kill is listed, and the reap carries the held job
    And with no pending job reap is the one action and the worker is not listed idle
    And with one pending job the actions are reap, spawn and send for that number, in that order, and the send carries the pending job

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  # spec: 9.6
  Scenario: advance_schedule spawns only as many new processes as there are pending jobs without an idle number
    Given schedule: Schedule with busy workers 0 and 1, no idle number and one pending job, and sights: list<Sight> where both delivered a result, worker 0 first, and refused: list<int> empty and now: float and bounds: Bounds
    When advance_schedule is called
    Then the actions are reap and spawn for worker 0, reap for worker 1, then send for worker 0
    And worker 1 is not listed idle

  # hd: python/honest-mutation/honest-mutation.hd::apply_reaps
  Scenario: apply_reaps turns a judged change whose cleanup failed into a harness fault
    Given outcomes: dict<int, Outcome> holding undecided time_bound at one position and caught at another, and reasons: dict<int, str> and failed: list<Action> with one reap action whose job is at the first position
    When apply_reaps is called
    Then that position becomes undecided with harness_fault and its reason is 'the worker cleanup failed'
    And the other outcome is unchanged and stopped is NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::apply_reaps
  Scenario: apply_reaps applies a failed cleanup to the unchanged source at position -1
    Given outcomes holding survived at position -1 and reasons and failed with one reap action whose job has position -1
    When apply_reaps is called
    Then position -1 becomes undecided with harness_fault and stopped is NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::apply_reaps
  Scenario: apply_reaps stops the run for a failed cleanup with no judged change
    Given outcomes and reasons and failed with one reap action whose job is NOTHING
    When apply_reaps is called
    Then every outcome and reason is unchanged
    And stopped is harness_fault

  # hd: python/honest-mutation/honest-mutation.hd::apply_reaps
  Scenario: apply_reaps handles a judged and an unjudged failed cleanup together
    Given outcomes holding caught at one position and reasons and failed with one reap action carrying that job and one whose job is NOTHING
    When apply_reaps is called
    Then that position becomes undecided with harness_fault and stopped is harness_fault

  # hd: python/honest-mutation/honest-mutation.hd::apply_reaps
  Scenario: apply_reaps changes nothing when no cleanup failed
    Given outcomes and reasons and failed: list<Action> that is empty
    When apply_reaps is called
    Then outcomes and reasons are unchanged and stopped is NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::tally_gate
  Scenario: tally_gate fails the gate for each unexcused or unplaced condition
    Given inventory: Inventory and outcomes: dict<int, Outcome> and baseline: Outcome that survived and declared: dict<str, str> | NOTHING that in turn hold an undeclared survivor, an undeclared undecided change, an unplaceable change, an unparsed unit, and declared NOTHING, each with stopped: IncompleteCause | NOTHING that is NOTHING
    When tally_gate is called for each
    Then gate_status is 1 for each

  # hd: python/honest-mutation/honest-mutation.hd::tally_gate
  Scenario: tally_gate sets aside only what the declaration excuses
    Given outcomes holding a declared survivor, a declared time_bound change, a declared memory_bound change, a declared storage_bound change and a declared harness_fault change, with baseline survived and stopped NOTHING
    When tally_gate is called
    Then set_aside is 1, counting the survivor only
    And undecided holds the four undecided changes, the time_bound and memory_bound ones excused and the storage_bound and harness_fault ones not
    And gate_status is 1

  # hd: python/honest-mutation/honest-mutation.hd::tally_gate
  Scenario: tally_gate passes a run whose only misses are excused
    Given a declared survivor, a declared time_bound change and a declared memory_bound change, every other change caught, baseline survived and stopped NOTHING
    When tally_gate is called
    Then gate_status is 0
    And the two bound changes are still listed in undecided, marked excused

  # hd: python/honest-mutation/honest-mutation.hd::tally_gate
  Scenario: tally_gate writes each listed change as its kind and label
    Given an inventory with, in order, two undeclared survivors, two undecided changes sharing one label and two unplaceable changes, with baseline survived and stopped NOTHING
    When tally_gate is called
    Then each undeclared and unspliced line is the change kind, two spaces and the label, in inventory order
    And each undecided entry has that line and its own inventory position

  # hd: python/honest-mutation/honest-mutation.hd::tally_gate
  Scenario: tally_gate counts a no_change candidate neither in total nor as unspliced
    Given an inventory whose changes are all caught, then the same inventory with one more candidate whose splice is unspliced no_change, with baseline survived and stopped NOTHING
    When tally_gate is called for each
    Then total and unspliced are the same in both and gate_status is 0

  # hd: python/honest-mutation/honest-mutation.hd::tally_gate
  Scenario: tally_gate fails a stopped run that no declaration excuses
    Given inventory: Inventory and outcomes: dict<int, Outcome> all caught, no unparsed unit, baseline: Outcome survived, declared: dict<str, str> | NOTHING as a record and stopped harness_fault
    When tally_gate is called
    Then gate_status is 1

  # hd: python/honest-mutation/honest-mutation.hd::tally_gate
  Scenario: tally_gate fails a baseline that did not survive even with no candidates
    Given inventory: Inventory with no candidate and no unparsed unit, outcomes: dict<int, Outcome> empty, baseline: Outcome caught, then undecided, declared as a record and stopped NOTHING
    When tally_gate is called for each
    Then gate_status is 1 for each

  # hd: python/honest-mutation/honest-mutation.hd::tally_gate
  Scenario: tally_gate fails a change that can run and has no outcome
    Given an inventory of two changes that can run, an outcome caught for the first only, baseline survived, declared naming the second and stopped NOTHING
    When tally_gate is called
    Then gate_status is 1 and total is 2
    And the second change is in none of undeclared, undecided and unspliced, and is counted neither as caught nor as set aside

  # hd: python/honest-mutation/honest-mutation.hd::tally_gate
  # spec: 9.6, 9.7.6
  Scenario: tally_gate fails a repeated located identity although every change was caught
    Given inventory: Inventory with two located candidates of one identity and no unparsed unit, outcomes: dict<int, Outcome> caught at both positions, baseline survived, declared as an empty record and stopped NOTHING
    When tally_gate is called
    Then gate_status is 1
    And total is 2, caught is 2, set_aside is 0 and undeclared, undecided and unspliced are empty
    And stopped is still NOTHING and the outcomes are unchanged

  # hd: python/honest-mutation/honest-mutation.hd::tally_gate
  # spec: 9.6, 9.7.6
  Scenario: tally_gate lets no declaration excuse a repeated identity
    Given inventory: Inventory with two located candidates of one identity, both survived, declared naming each label, baseline survived and stopped NOTHING
    When tally_gate is called
    Then gate_status is 1
    And total is 2, set_aside is 2 and undeclared, undecided and unspliced are empty

  # hd: python/honest-mutation/honest-mutation.hd::tally_gate
  # spec: 9.7.6
  Scenario: tally_gate passes equal unlocated candidates that were all caught
    Given inventory: Inventory with two equal candidates with span NOTHING and splice NOTHING, both caught, no unparsed unit, baseline survived, declared as an empty record and stopped NOTHING
    When tally_gate is called
    Then gate_status is 0 and total is 2

  # hd: python/honest-mutation/honest-mutation.hd::build_capture
  Scenario: build_capture lists the whole inventory even when the unchanged source did not pass
    Given inventory: Inventory with two candidates and one unparsed unit, outcomes: dict<int, Outcome> empty, baseline: Outcome caught and gate_status: int 1 and stopped: IncompleteCause | NOTHING that is NOTHING
    When build_capture is called
    Then the capture has baseline failed, both changes as not_run, that unparsed unit and gate_status 1
    And the capture has stopped NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::build_capture
  Scenario: build_capture passes an explicit stop to the capture unchanged
    Given inventory and outcomes holding every change caught, baseline: Outcome survived, gate_status 1 and stopped harness_fault
    When build_capture is called
    Then the capture has stopped harness_fault and gate_status 1, with every change still caught

  # hd: python/honest-mutation/honest-mutation.hd::print_module
  Scenario: print_module adds one line for each unparsed unit after a passing baseline
    Given module: str "fx" and a baseline: Outcome that survived and tally: Tally with one undeclared entry and one unspliced entry and inventory: Inventory whose unparsed is "src/honest_fx/b.py" then "src/honest_fx/a.py" and reasons: dict<int, str> and stopped: IncompleteCause | NOTHING that is NOTHING, with stdout and stderr recorded in one ordered record that names the stream of each message
    When print_module is called
    Then the record begins with the stderr line 'mutate: honest-fx — src/honest_fx/b.py did not parse, no mutants' and then the stderr line 'mutate: honest-fx — src/honest_fx/a.py did not parse, no mutants'
    And the host's present lines for the run follow them on the host's streams, and neither unparsed line is written again

  # hd: python/honest-mutation/honest-mutation.hd::print_module
  Scenario: print_module says on stderr that a worker cleanup failed when the run was stopped
    Given module: str and baseline and tally: Tally and inventory and reasons, with stopped harness_fault, then NOTHING
    When print_module is called for each
    Then the first adds one stderr line saying a worker cleanup failed
    And the second adds no such line

  # hd: python/honest-mutation/honest-mutation.hd::print_module
  Scenario: print_module prints only the host's line for a baseline that did not survive
    Given module: str "fx" and tally: Tally and inventory: Inventory whose unparsed is "src/honest_fx/b.py" then "src/honest_fx/a.py" and reasons: dict<int, str> with a text at position -1, stopped NOTHING, and baseline: Outcome undecided, then caught
    When print_module is called for each
    Then each writes first on stderr the line 'mutate: honest-fx — src/honest_fx/b.py did not parse, no mutants' and then the line 'mutate: honest-fx — src/honest_fx/a.py did not parse, no mutants'
    And after them the first writes the host's present unmutated-source-is-UNDECIDED line, with the reason at position -1, on stderr
    And after them the second writes the host's present suite-does-not-pass line on stderr
    And neither writes a count line, a change line or the unspliced block

  # hd: python/honest-mutation/honest-mutation.hd::print_module
  # spec: 9.6
  Scenario: print_module writes the cleanup line after the unparsed lines and the baseline's lines
    Given module: str "fx" and tally: Tally and inventory: Inventory whose unparsed is "src/honest_fx/a.py" and reasons: dict<int, str> with a text at position -1 and stopped harness_fault, and baseline: Outcome survived, then undecided, then caught, with stdout and stderr recorded in one ordered record that names the stream of each message
    When print_module is called for each
    Then each record begins with the stderr line 'mutate: honest-fx — src/honest_fx/a.py did not parse, no mutants', followed by the lines for that baseline
    And the last message of each record is the one stderr line saying a worker cleanup failed

  # hd: python/honest-mutation/honest-mutation.hd::print_module
  Scenario: print_module prints the host's present lines for a passing baseline
    Given a baseline that survived, tally: Tally with one undeclared entry, one excused and one unexcused undecided entry and one unspliced entry, inventory, reasons for both undecided positions and stopped NOTHING
    When print_module is called
    Then it writes the host's present lines on the host's streams: the count line, whose undecided number is the length of tally.undecided, then a SURVIVED line for the undeclared entry
    And for each undecided entry its UNDECIDED line and its reason, followed by 'declared' for the excused one and the host's present UNDECLARED text for the other
    And the present unspliced block

  # hd: python/honest-mutation/honest-mutation.hd::print_module
  # spec: 9.6
  Scenario: print_module delivers every message of the working stream when the other fails
    Given module: str and tally: Tally and inventory: Inventory and reasons: dict<int, str> that give lines on both streams, with a passing baseline and stopped harness_fault, where stderr fails and stdout works, then the reverse
    When print_module is called for each
    Then nothing is raised
    And the working stream receives each of its messages unchanged and in order, and none of the other stream's messages

  # hd: python/honest-mutation/honest-mutation.hd::print_module
  # spec: 9.6
  Scenario: print_module attempts later messages after one is lost on the same stream
    Given arguments that give several stdout messages and a stdout with no file descriptor whose first write raises OSError and whose later writes succeed
    When print_module is called for each
    Then nothing is raised
    And each later message arrives in order and the first is not retried

  # hd: python/honest-mutation/honest-mutation.hd::print_closing
  # spec: 9.7.1
  Scenario: print_closing writes the all-caught line to stdout for gate status 0
    Given gate_status: int 0
    When print_closing is called
    Then stdout receives exactly the line "mutate: every mutant is caught or declared equivalent — the suite is mutation-adequate."
    And stderr receives nothing

  # hd: python/honest-mutation/honest-mutation.hd::print_closing
  # spec: 9.7.1
  Scenario: print_closing writes the advice to stderr for a nonzero gate status
    Given gate_status: int 1
    When print_closing is called
    Then stderr receives exactly the line "mutate: add a conformance case that catches each survivor above, or declare it equivalent with a reason in conformance/mutants_setaside.json. An UNDECIDED mutant is not a survivor and not a catch: its run never finished, so nothing judged it. Give it room to finish, or declare it non-terminating with that reason once someone has looked."
    And stdout receives nothing

  # hd: python/honest-mutation/honest-mutation.hd::print_closing
  # spec: 9.6
  Scenario: print_closing loses the closing line without moving it to the other stream
    Given gate_status: int 0 with a stdout that is in turn failing on write, failing on flush, None and closed, and gate_status 1 with a stderr in each of those states, the other stream working
    When print_closing is called for each
    Then nothing is raised and each answer is NOTHING
    And the other stream receives nothing

  # hd: python/honest-mutation/honest-mutation.hd::serve_jobs
  # spec: 9.6
  Scenario: serve_jobs serves one job and returns
    Given root: str, module: str, worker: int, timeout_seconds: int, tasks: handle holding one Job dict, results: handle, fixture: Fixture | NOTHING and held: handle | NOTHING
    When serve_jobs is called
    Then one WorkerMessage is sent on results and it returns NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::run_worker
  # spec: 9.6
  Scenario: run_worker serves one job and leaves a second task unread
    Given tasks: handle holding two Job dicts
    When run_worker is called
    Then prepare_worker runs once, the first job goes through run_suite and exactly one WorkerMessage is sent
    And the second Job is still unread in tasks

  # hd: python/honest-mutation/honest-mutation.hd::run_worker
  # spec: 9.6
  Scenario: run_worker returns without a message when told to stop before a job
    Given tasks: handle holding NOTHING
    When run_worker is called with fixture: Fixture, then NOTHING
    Then it returns NOTHING, runs no suite and sends no message for each
    And drop_targets is not called for either

  # hd: python/honest-mutation/honest-mutation.hd::run_worker
  Scenario: run_worker drops fixture targets only with a fixture directory
    Given fixture: Fixture, then NOTHING, and one job whose suite run does not end worker_exception
    When run_worker is called for each
    Then drop_targets runs after the suite and before the message in the first and not in the second

  # hd: python/honest-mutation/honest-mutation.hd::run_worker
  # spec: 9.6
  Scenario: run_worker reports an exception outside the suite as worker_exception
    Given a job whose preparation, then whose restore, raises an exception, then a suite run that raises a BaseException it does not classify, each in its own job process
    When run_worker is called for each
    Then each process sends exactly one message, with ending worker_exception and never a caught ending

  # hd: python/honest-mutation/honest-mutation.hd::run_worker
  # spec: 9.6
  Scenario: run_worker reports a job process with no working directory as worker_exception
    Given a job process whose working directory is deleted after preparation and before its suite run
    When run_worker is called
    Then the runner is not executed and the one message has ending worker_exception
    And the parent's outcome for that job is undecided with harness_fault

  # hd: python/honest-mutation/honest-mutation.hd::run_worker
  Scenario: run_worker ends without a message when preparation of the worker fails
    Given root: str with no run_conformance.py for module: str, and one Job waiting in tasks
    When run_worker runs in its worker process
    Then the process ends and results holds no message
    And the parent's outcome for that job is undecided with harness_fault

  # hd: python/honest-mutation/honest-mutation.hd::run_worker
  # spec: 9.6
  Scenario: run_worker sends a worker_exception without attempting cleanup
    Given fixture: Fixture and a loaded postgres_fixture module whose _drop_targets records each call and raises, and one job whose suite run ends worker_exception
    When run_worker is called
    Then drop_targets is not called
    And exactly one message is sent, with ending worker_exception and errno NOTHING, not cleanup_failed

  # hd: python/honest-mutation/honest-mutation.hd::run_worker
  # spec: 9.6
  Scenario: run_worker sends cleanup_failed for every fault of the cleanup
    Given fixture: Fixture and one job whose suite run does not end worker_exception, with a loaded postgres_fixture module whose _drop_targets raises SystemExit, then KeyboardInterrupt, then an error that cannot be turned into text, then whose lookup of _drop_targets raises, each in its own job process
    When run_worker is called for each
    Then no exception leaves run_worker and each process sends exactly one message, with ending cleanup_failed and errno NOTHING
    And each reason is exactly 'PostgreSQL fixture cleanup failed'
    And the parent's outcome for each job is undecided with harness_fault

  # hd: python/honest-mutation/honest-mutation.hd::prepare_worker
  # spec: 9.6
  Scenario: prepare_worker sets mutation mode before any suite code
    Given a process in which HONEST_MUTATION is unset, then set to 0, and a runner that records the value when compiled and run
    When prepare_worker is called for each and the suite then runs
    Then HONEST_MUTATION is 1 before the runner is compiled and while it runs

  # hd: python/honest-mutation/honest-mutation.hd::prepare_worker
  # spec: 9.6
  Scenario: prepare_worker loads the suite from under the given root
    Given root: str naming a fixture tree and module: str and fixture: Fixture, then NOTHING
    When prepare_worker is called for each
    Then root/honest-<module>/conformance is first on the import path, argv is the runner path and the finder is installed
    And the Suite holds the runner path, its compiled code, the package honest_<module> and the finder
    And only when fixture is present, HONEST_MUTATION_POSTGRES_TARGET is fixture.target and fixture.directory is the temporary directory through both TMPDIR and tempfile.tempdir

  # Compatibility control declared on prepare_worker: under a campaign target, postgres_fixture resets schema public instead of creating databases. A target is clean only until the next call. Open for the test author: laws_hp.py line 174 keeps a target in a list for later use, so check that no later call resets it before that use.
  # hd: python/honest-mutation/honest-mutation.hd::prepare_worker
  # spec: 9.6
  Scenario: prepare_worker gives the persist fixture a campaign target that it resets by schema
    Given root: str and module: str persist and fixture: Fixture whose role has no CREATEDB
    When prepare_worker is called and the suite then calls postgres_target and postgres_connection one after another, writing a table in schema public between the calls
    Then each call drops schema public of the job database with CASCADE, creates it again and answers a target on that database, so the earlier table is gone
    And postgres_fixture starts no cluster and runs no CREATE DATABASE, DROP DATABASE or other cluster-wide statement

  # hd: python/honest-mutation/honest-mutation.hd::prepare_worker
  # spec: 9.6
  Scenario: prepare_worker raises a refused campaign connection or reset
    Given fixture: Fixture whose target refuses the connection, then refuses the schema reset
    When prepare_worker is called and the suite asks for a target, for each
    Then the refusal is raised and the check is not skipped

  # hd: python/honest-mutation/honest-mutation.hd::prepare_worker
  # spec: 9.6
  Scenario: prepare_worker removes inherited PostgreSQL settings for a fixture
    Given a process that holds PGHOSTADDR, PGHOST, PGPORT, PGSERVICE, PGOPTIONS and PGPASSWORD, with fixture: Fixture, then with fixture NOTHING
    When prepare_worker is called for each
    Then with a fixture no environment variable starts with PG and HONEST_MUTATION_POSTGRES_TARGET and TMPDIR are set
    And with NOTHING every one of those variables is unchanged

  # hd: python/honest-mutation/honest-mutation.hd::receive_job
  # spec: 9.6
  Scenario: receive_job blocks for the one task of its process
    Given tasks: handle that delivers a Job dict later, then one that delivers NOTHING
    When receive_job is called for each
    Then it waits and returns the Job, then returns NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::run_suite
  Scenario: run_suite serves the job's source from memory
    Given suite: Suite and job: Job whose source differs from the file on disk and timeout_seconds: int
    When run_suite is called
    Then the suite observes job.source as module job.fqmn under the file name job.path
    And no file is written, and job.position has no effect

  # hd: python/honest-mutation/honest-mutation.hd::run_suite
  # spec: 9.6
  Scenario: run_suite discards loaded target and conformance modules before the runner
    Given suite: Suite and job: Job and timeout_seconds: int, in a process that already loaded a module of the target package and a conformance module that binds a target callable
    When run_suite is called
    Then the suite observes job.source through the conformance module, not the modules loaded before

  # hd: python/honest-mutation/honest-mutation.hd::run_suite
  # spec: 9.6
  Scenario: run_suite locates a loaded module without a __file__ by its __path__
    Given suite: Suite and job: Job and timeout_seconds: int, in a process that already loaded a conformance namespace package whose __file__ is absent, then one whose __file__ is empty, and a module outside the target package with neither __file__ nor __path__
    When run_suite is called for each
    Then the loaded conformance package is discarded before the runner
    And the module with neither is kept

  # hd: python/honest-mutation/honest-mutation.hd::run_suite
  # spec: 9.6
  Scenario: run_suite names how the suite ended
    Given runners that in turn return, exit with no code, exit zero, exit 2 without fixtured, raise MemoryError, raise OSError with ENOSPC, raise TimeoutError, raise ValueError, and a job source that raises while loading
    When run_suite is called for each
    Then the endings are returned, exit_zero, exit_zero, exit_nonzero, memory_error, os_error with errno ENOSPC, suite_exception, suite_exception and suite_exception

  # hd: python/honest-mutation/honest-mutation.hd::run_suite
  # spec: 9.6
  Scenario: run_suite answers worker_exception without running the runner when the process has no working directory
    Given suite: Suite and job: Job and timeout_seconds: int, in a process whose working directory is deleted, with a runner that writes a marker by absolute path and raises OSError with ENOENT
    When run_suite is called
    Then it answers ending worker_exception with errno NOTHING, nothing is raised and no marker exists
    And a healthy original directory with a missing nested job directory also returns worker_exception before any suite code runs

  # hd: python/honest-mutation/honest-mutation.hd::run_suite
  # spec: 9.6
  Scenario: run_suite reports an OSError raised by the suite with its error number
    Given suite: Suite and job: Job and timeout_seconds: int, in a process with a working directory, with a runner that writes a marker and raises OSError with ENOENT
    When run_suite is called
    Then the marker exists and the ending is os_error with errno ENOENT

  # hd: python/honest-mutation/honest-mutation.hd::run_suite
  Scenario: run_suite answers alarm only for its own alarm and restores the process
    Given timeout_seconds: int 1 and a runner that changes standard library state and a signal handler, prints to stdout and stderr and does not finish
    When run_suite is called
    Then the ending is alarm and nothing the runner printed reaches either stream
    And the saved state and handlers are restored and the finder is cleared

  # hd: python/honest-mutation/honest-mutation.hd::run_suite
  # spec: 9.6
  Scenario: run_suite answers worker_exception for a fault while preparing the job
    Given suite: Suite and timeout_seconds: int and a job: Job whose preparation raises an exception, with a runner that writes a marker
    When run_suite is called
    Then it answers ending worker_exception with errno NOTHING and nothing is raised
    And no marker exists

  # hd: python/honest-mutation/honest-mutation.hd::run_suite
  # spec: 9.6
  Scenario: run_suite answers worker_exception for a fault while restoring after the suite
    Given suite: Suite and job: Job and timeout_seconds: int, with a runner that writes a marker and returns, then one that raises OSError with ENOENT, and a restore step that raises
    When run_suite is called for each
    Then the marker exists and the answer is ending worker_exception with errno NOTHING, whatever the runner did
    And nothing is raised

  # No scenario: a restore step that raises ends the restore there. The declaration fixes no order of restore steps.
  # hd: python/honest-mutation/honest-mutation.hd::run_suite
  # spec: 9.6
  Scenario: run_suite answers worker_exception for a BaseException that no ending names
    Given suite: Suite and job: Job and timeout_seconds: int, with a runner that changes standard library state and a signal handler and raises KeyboardInterrupt
    When run_suite is called
    Then it answers ending worker_exception with errno NOTHING and nothing is raised
    And the saved state and handlers are restored and the finder is cleared

  # hd: python/honest-mutation/honest-mutation.hd::drop_targets
  Scenario: drop_targets answers whether cleanup succeeded and keeps no error text
    Given no loaded postgres_fixture module, then one whose _drop_targets succeeds, then one whose _drop_targets raises an exception, then one whose _drop_targets raises a BaseException that is not an Exception, then one whose lookup of _drop_targets raises, then one whose _drop_targets raises an error that records any attempt to turn it into text
    When drop_targets is called for each
    Then it answers true, true after calling it once, and false for the other four
    And the last error was not turned into text
    And no BaseException leaves drop_targets

  # hd: python/honest-mutation/honest-mutation.hd::drop_targets
  # spec: 9.6
  Scenario: drop_targets has no database to drop in a campaign
    Given a loaded postgres_fixture module that ran under a campaign target
    When drop_targets is called
    Then it answers true and drops no database, which stays for the parent's fixture removal unit

  # hd: python/honest-mutation/honest-mutation.hd::worker_message
  # spec: 9.6
  Scenario: worker_message lets a cleanup error replace what the run observed
    Given run: SuiteRun os_error with an errno and cleaned: bool false and timeout_seconds: int
    When worker_message is called
    Then ending is cleanup_failed, errno NOTHING and reason 'PostgreSQL fixture cleanup failed'

  # hd: python/honest-mutation/honest-mutation.hd::worker_message
  Scenario: worker_message copies the ending and gives a reason only for an undecided run
    Given cleaned true and timeout_seconds 30, with endings returned, exit_zero, exit_nonzero, suite_exception, alarm, memory_error, os_error and worker_exception
    When worker_message is called for each
    Then ending and errno are copied and the first four have reason NOTHING
    And alarm has reason 'did not finish within 30s', memory_error 'the suite ran out of memory', os_error 'the suite stopped on operating system error <errno>' and worker_exception 'the worker raised outside the suite'

  # hd: python/honest-mutation/honest-mutation.hd::send_message
  Scenario: send_message sends the message dict
    Given results: handle and message: WorkerMessage
    When send_message is called
    Then the other end receives a plain dict with exactly the keys ending, errno, reason and law, and the answer is NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::read_replication_laws
  # spec: 9.6
  Scenario: read_replication_laws reads the listed identifiers
    Given root: str and module: str, with a list of two identifiers, then no file, then an unreadable file, a non-list, a repeated identifier and a value that is not an identifier
    When read_replication_laws is called for each
    Then the first answers both in file order, the second is empty and the rest are NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::run_preflight
  # spec: 9.6
  Scenario: run_preflight calls the fixture preflight
    Given fixture: handle and search_path: str | NOTHING and server_program: str | NOTHING
    When run_preflight is called
    Then fixture.preflight receives server_program and search_path and its answer is returned unchanged

  # hd: python/honest-mutation/honest-mutation.hd::open_job_primaries
  # spec: 9.6
  Scenario: open_job_primaries opens one primary for each law and stops at the first fault
    Given fixture: handle and laws: list<str> of three and directory: str and search_path: str | NOTHING and server_program: str | NOTHING, once with every open succeeding and once with the second failing
    When open_job_primaries is called for each
    Then the first holds three primaries under <directory>/primary-<law> with fault NOTHING
    And the second holds only the first primary and the fault, and the third law is not opened

  # hd: python/honest-mutation/honest-mutation.hd::open_job_primaries
  # spec: 9.6
  Scenario: open_job_primaries leaves nothing when an open raises
    Given fixture: handle whose third open raises, and laws: list<str> of three
    When open_job_primaries is called
    Then both opened primaries are closed and the same exception leaves

  # hd: python/honest-mutation/honest-mutation.hd::close_job_primaries
  # spec: 9.6
  Scenario: close_job_primaries closes every held primary
    Given fixture: handle and held: JobPrimaries of three, where the first close answers false, then where the first raises, then where all answer true
    When close_job_primaries is called for each
    Then close_primary runs for all three each time
    And the answers are false, false and true and nothing is raised

  # hd: python/honest-mutation/honest-mutation.hd::read_law
  # spec: 9.6
  Scenario: read_law accepts only one identifier
    Given directory: str whose law file holds one identifier of 128 characters, then 129, then two lines, then upper case, then exception text, then no file
    When read_law is called for each
    Then the first answers the identifier and the rest answer NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report starts no worker after a failed preflight
    Given argv: list<str> and root: str and bounds: Bounds and workers: int and search_path: str | NOTHING and server_program: str | NOTHING, for a module with listed laws, once with a preflight fault and once with an unreadable law list
    When schedule_report is called for each
    Then no primary is opened and no process is spawned for that module
    And every job is undecided with harness_fault and none is caught or survived

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  # Needs controlled proof: A1, A2 of replication-fixture.feature. The shared control loses a row only when writers overlap, so the later proof must force the overlap
  Scenario: schedule_report isolates the primaries of each job
    Given argv: list<str> and root: str and bounds: Bounds and workers: int of 7 and search_path: str | NOTHING and server_program: str | NOTHING, for seven concurrent jobs of a module with listed laws, each writing its own row
    When schedule_report is called
    Then preflight runs once before the first spawn
    And no two jobs and no two laws share an address or a data directory, and each job reads only its own row
    And the control that gives all seven one shared primary loses a row

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report reports a fixture fault as harness_fault and never as caught
    Given argv: list<str> and root: str and bounds: Bounds and workers: int and search_path: str | NOTHING and server_program: str | NOTHING, for jobs where a primary fails to open, and where a suite exits nonzero and then the close of a primary answers false
    When schedule_report is called for each
    Then the first job spawns no process
    And both jobs are undecided with harness_fault and carry no law
    And a job whose suite exits nonzero with every close true is caught

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  # Needs controlled proof: A1, A5 of replication-fixture.feature
  Scenario: schedule_report closes primaries on every way out
    Given argv: list<str> and root: str and bounds: Bounds and workers: int and search_path: str | NOTHING and server_program: str | NOTHING, for a survived job, a caught job, a timed-out job, a failed spawn, a partial open, an exception and a signal
    When schedule_report is called for each
    Then every held primary is closed before its job directory is removed

  # hd: python/honest-mutation/honest-mutation.hd::spawn_worker
  # spec: 9.6
  Scenario: spawn_worker hands the addresses to its worker
    Given root: str and module: str and worker: int and bounds: Bounds and fixture: Fixture | NOTHING and addresses: dict<str, str>
    When spawn_worker is called
    Then serve_jobs receives addresses unchanged

  # hd: python/honest-mutation/honest-mutation.hd::serve_jobs
  # spec: 9.6
  Scenario: serve_jobs passes the addresses to run_worker
    Given addresses: dict<str, str> among its arguments
    When serve_jobs is called
    Then run_worker receives addresses unchanged

  # hd: python/honest-mutation/honest-mutation.hd::run_worker
  # spec: 9.6
  Scenario: run_worker reads the law after the suite
    Given addresses: dict<str, str> and fixture: Fixture, then NOTHING, with a suite that fails in a named law
    When run_worker is called for each
    Then with a fixture read_law(fixture.directory) runs after run_suite and worker_message receives its answer
    And without one worker_message receives NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::prepare_worker
  # spec: 9.6
  Scenario: prepare_worker sets the local addresses and removes vendor variables
    Given root: str and module: str and fixture: Fixture and addresses: dict<str, str> of loopback addresses, with TURSO_KEY and a LIBSQL_ variable set to dummy values
    When prepare_worker is called
    Then no variable starting TURSO_ or LIBSQL_ remains
    And HONEST_LAW_FILE is <fixture.directory>/law and HONEST_REPLICATION_PRIMARIES is the JSON object of addresses

  # hd: python/honest-mutation/honest-mutation.hd::worker_message
  # spec: 9.6
  Scenario: worker_message keeps the law only for an ending that can be caught
    Given run: SuiteRun of each ending and cleaned: bool and timeout_seconds: int and law: str | NOTHING naming a law
    When worker_message is called for each
    Then law is kept for exit_nonzero, suite_exception and os_error and is NOTHING for every other ending, including cleanup_failed

  # hd: python/honest-mutation/honest-mutation.hd::start_schedule
  # spec: 9.6
  Scenario: start_schedule has no laws yet
    Given any jobs
    When start_schedule is called
    Then Schedule.laws is empty

  # hd: python/honest-mutation/honest-mutation.hd::advance_schedule
  # spec: 9.6
  Scenario: advance_schedule copies the law of a delivered message
    Given a delivered message with a law and one with law NOTHING
    When advance_schedule is called
    Then Schedule.laws holds the first at its job position and nothing for the second

  # hd: python/honest-mutation/honest-mutation.hd::build_capture
  # spec: 9.6
  Scenario: build_capture passes the laws to the capture
    Given inventory: Inventory and outcomes: dict<int, Outcome> and laws: dict<int, str> among its arguments
    When build_capture is called
    Then capture_run receives laws unchanged

  # hd: python/honest-mutation/honest-mutation.hd::bind_addresses
  # spec: 9.6
  Scenario: bind_addresses answers only verified primaries of this job
    Given laws: list<str> and held: JobPrimaries and directory: str, once complete, then each of: a held fault, a missing law, an extra primary, a directory of another job, a non-loopback address, an address that differs from its port, two equal ports, and complete laws named code and advice
    When bind_addresses is called for each
    Then the complete cases map each law to its own address with fault NOTHING
    And the held fault is answered as it is and every other case is binding_refused with no address

  # hd: python/honest-mutation/honest-mutation.hd::run_suite
  # spec: 9.6
  Scenario: run_suite types exit 2 of a fixtured job as fixture_fault
    Given suite: Suite and job: Job and timeout_seconds: int and fixtured: bool, with a runner that exits 2 and one that exits 1, each fixtured and not
    When run_suite is called for each
    Then fixtured exit 2 is fixture_fault, unfixtured exit 2 is exit_nonzero and exit 1 is exit_nonzero in both

  # hd: python/honest-mutation/honest-mutation.hd::run_worker
  # spec: 9.6
  Scenario: run_worker marks a job with addresses as fixtured
    Given addresses: dict<str, str> that is not empty, then empty
    When run_worker is called for each
    Then run_suite receives fixtured true, then false

  # hd: python/honest-mutation/honest-mutation.hd::run_worker
  # spec: 9.6
  Scenario: run_worker runs no suite code for refused addresses
    Given addresses: dict<str, str> lacking a listed law
    When run_worker is called
    Then prepare_worker, receive_job and send_message are not called

  # hd: python/honest-mutation/honest-mutation.hd::run_worker
  # spec: 9.6
  Scenario: run_worker separates a job without replication laws from one that lacks addresses
    Given addresses: dict<str, str> that is empty, once for a module with no replication law and once for a module with one
    When run_worker is called
    Then the first is prepared and the second calls neither prepare_worker, receive_job nor send_message

  # hd: python/honest-mutation/honest-mutation.hd::worker_message
  # spec: 9.6
  Scenario: worker_message words a fixture fault and drops its law
    Given run: SuiteRun with ending fixture_fault and cleaned: bool true and law: str | NOTHING naming a law
    When worker_message is called
    Then reason is 'the replication fixture failed in the job' and law is NOTHING

  # hd: python/honest-mutation/honest-mutation.hd::prepare_worker
  # spec: 9.6
  Scenario: prepare_worker moves the home of a job that has addresses
    Given root: str and module: str and fixture: Fixture and addresses: dict<str, str> that is not empty
    When prepare_worker is called
    Then HOME and XDG_CONFIG_HOME are fixture.directory before the runner is compiled

  # hd: python/honest-mutation/honest-mutation.hd::prepare_worker
  # spec: 9.6
  Scenario: prepare_worker removes inherited job variables
    Given root: str and module: str and fixture: Fixture | NOTHING and addresses: dict<str, str> that is empty, with HONEST_REPLICATION_PRIMARIES and HONEST_LAW_FILE inherited
    When prepare_worker is called
    Then no inherited value of either variable remains

  # hd: python/honest-mutation/honest-mutation.hd::prepare_worker
  # spec: 9.6
  Scenario: prepare_worker keeps the non-replication route for a job without addresses
    Given root: str and module: str and fixture: Fixture | NOTHING and addresses: dict<str, str> that is empty, with HONEST_SYNC_SERVER, HOME and XDG_CONFIG_HOME set
    When prepare_worker is called
    Then HOME and XDG_CONFIG_HOME are unchanged, HONEST_REPLICATION_PRIMARIES is absent and HONEST_SYNC_SERVER is absent

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report refuses listed laws without a job directory
    Given argv: list<str> and root: str and bounds: Bounds and workers: int and search_path: str | NOTHING and server_program: str | NOTHING, for a module with listed laws that needs no PostgreSQL
    When schedule_report is called
    Then no process is spawned for it and every job is undecided with harness_fault

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  Scenario: schedule_report keeps every run file under the run parent it is handed
    Given stand-in initdb, pg_ctl and psql in a temporary directory and run_parent: str naming an empty directory beside them
    When schedule_report runs a database module to completion
    Then the base, run directory and owner record are made under run_parent and nothing is made under /tmp/honest-mutation-<uid>
    And read_base rejects a base there by the same type, owner and mode checks

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  Scenario: schedule_report starts no server under an unverified parent or a wrong base
    Given stand-in programs and a run_parent that others can write, then a link to a good directory, then a verified run_parent whose base has mode 0755
    When schedule_report runs a database module for each
    Then no stand-in program runs, nothing is created in the first two and the third base is left as it was

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report treats an unloadable fixture as a failed preflight
    Given a module with listed laws and no fixture file
    When schedule_report is called
    Then nothing is opened or spawned and every job is undecided with harness_fault

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report closes primaries after a failed spawn
    Given a module with listed laws where the first spawn_worker answers NOTHING
    When schedule_report is called
    Then that slot's primaries are closed once, before its directory is removed and before the slot opens again

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report closes primaries when an exception leaves
    Given a module with listed laws where an exception is raised while two slots hold primaries
    When schedule_report is called
    Then processes are reaped, then both are closed, then both directories are removed, and the same exception leaves

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report closes primaries after a signal at each checkpoint
    Given a signal seen after preflight, after an open, after a spawn and while jobs run
    When schedule_report is called for each
    Then no further primary is opened, every held one is closed before its directory is removed and the status is 128 plus the signal

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report reports a close that fails on the way out
    Given a signal while a slot holds primaries whose close answers false
    When schedule_report is called
    Then print_primaries_retained is called with them and the directory removal is still attempted

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  Scenario: schedule_report looks for programs only where search_places names them
    Given stand-in initdb, pg_ctl and psql in a temporary directory and a search_places that names only places inside the case
    When schedule_report runs a database module
    Then search_places receives search_path, read_binaries receives exactly the places it named, and the programs found there run

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report refuses a failed preflight before it prepares the database cluster
    Given a database module with listed laws, once with a preflight fault and once with an unreadable law list, and stand-in programs
    When the gate command runs it
    Then it exits 1, no program of the cluster runs, no run directory is made, no primary is opened and no suite runs

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report runs every module and refuses persist before any database program
    Given the selectors of the all-module script, with persist listing replication laws and no verified local replication
    When the gate command runs them
    Then every other module is judged, persist stays a selector and is refused, and it exits 1
    And no database or server program runs and no run directory is made

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report refuses persist when its replication metadata or fixture is unusable
    Given persist with a law list that is absent, empty, unreadable or not a list, or a fixture that is absent, unreadable or incomplete, alone and among all modules
    When the gate command runs
    Then persist is refused before any database or server program, run directory or primary, and every other module is judged
    And a fixture beside an unusable law list is not executed

  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  # spec: 9.6
  Scenario: schedule_report names why persist was refused and keeps its exit status
    Given persist with a missing, an empty and an unusable list, an unloadable fixture and a preflight that answers listener_unverified
    When the gate command runs each
    Then stderr names the refusal and its code, never a failed worker or the clock, and it exits 1
    And an evidence report keeps the undecided harness_fault observations

  # hd: python/honest-mutation/honest-mutation.hd::run_base
  Scenario: run_base builds a path only under a verified parent
    Given run_parent: str and parent: ParentFacts | NOTHING and uid: int for the system /tmp alias, a root directory with the sticky bit, a directory the user owns that only the user can write, and each of a group-writable, world-writable, foreign-owned, non-directory, absent, relative and non-normal parent, an untrusted link, a changed identity and a replaceable folder above
    When run_base is called for each
    Then it answers <run_parent>/honest-mutation-<uid> for the trusted ones and NOTHING for every other

  # hd: python/honest-mutation/honest-mutation.hd::run_base
  Scenario: run_base refuses a parent that another user could substitute
    Given run_parent: str and parent: ParentFacts | NOTHING and uid: int whose folders above, at any depth, are writable by a group or by others, owned by another user or not a directory
    And the same chain with those folders unwritable or sticky
    When run_base is called for each
    Then it answers NOTHING for each of the first and a path for each of the second

  # hd: python/honest-mutation/honest-mutation.hd::read_parent
  Scenario: read_parent answers the identity of the run parent and of every folder above it
    Given run_parent: str naming a directory, then a link to it, then a file, then nothing
    When read_parent is called for each
    Then the link reaches the directory but its entry is not a directory, the file is not a directory and the absent path answers NOTHING
    And the system /tmp of this machine is accepted as it stands

  # hd: python/honest-mutation/honest-mutation.hd::read_run
  # spec: 9.6
  Scenario: read_run answers what is on disk for a run
    Given a made run, then the same run with its directory gone, then with a link as its record
    When read_run is called for each
    Then it answers the user, the process, the base, the entry and the record, then an absent entry, then a present record that is NOTHING, and changes no file

  # hd: python/honest-mutation/honest-mutation.hd::removal_verdict
  # spec: 9.6
  Scenario: removal_verdict allows a removal only for the campaign's own unchanged run
    Given cluster: Cluster and seen: RunSeen for a made run, then with one fact at a time made foreign, changed, unreadable or absent
    When removal_verdict is called for each
    Then it answers delete for the made run, record_only when only the record or nothing is left, and refuse otherwise

  # hd: python/honest-mutation/honest-mutation.hd::run_located
  # spec: 9.6
  Scenario: run_located names the run folder a process may own
    Given directory: str and seen: RunSeen, with the folder that holds directory built by run_base from its parent, a base that is a directory of the user with mode 0700, and a last name of the process ID, a dash and 8 hexadecimal digits
    When run_located is called
    Then it answers true
    And it answers false for another parent, another base, a base of another mode or owner, another process ID and a name of the wrong form

  # hd: python/honest-mutation/honest-mutation.hd::own_run
  # spec: 9.6
  Scenario: own_run holds only for the run this process recorded
    Given directory: str and seen: RunSeen whose run is located, whose entry is a directory of the user, and whose record names this process, directory and the identity of the entry
    When own_run is called
    Then it answers true
    And it answers false when the run is not located, the entry is absent, not a directory or owned by another user, the record is absent or names another process, directory or identity

  # hd: python/honest-mutation/honest-mutation.hd::removal_verdict
  # spec: 9.6
  Scenario: remove_run keeps a run while any job entry remains in it
    Given a made run holding, in turn, a job directory without a record, one whose identity differs from its record, a record without a directory, a link named as a job and a directory that cannot be listed
    When remove_job_directory is called for the job and then remove_run for the run
    Then the job without a record and the replaced job are refused, remove_run answers false and attempts no removal, and every file is unchanged
    And the cluster stop then asks for print_retained, which writes the recovery line unchanged
    And a run whose job directories were removed by remove_job_directory is removed

  # hd: python/honest-mutation/honest-mutation.hd::delete_recorded
  # spec: 9.6
  Scenario: delete_recorded removes only the entry with the identity it is given
    Given a made run, with its identity, a different identity and NOTHING
    When delete_recorded is called
    Then a different identity and NOTHING remove nothing and answer false, and the identity removes the directory and then the record

  # hd: python/honest-mutation/honest-mutation.hd::job_removal_verdict
  # spec: 9.6
  Scenario: job_removal_verdict allows a removal only for the run's own unchanged job directory
    Given fixture: Fixture and seen: JobSeen for a made job directory, then with one fact at a time made foreign, changed, unreadable or absent
    When job_removal_verdict is called for each
    Then it answers delete for the made directory, record_only when only the record or nothing is left, and refuse otherwise

  # hd: python/honest-mutation/honest-mutation.hd::read_job
  # spec: 9.6
  Scenario: read_job reads one job entry and its record without changing them
    Given fixture: Fixture whose directory is present, absent and not readable, each with a record beside it that is valid, absent, a link or not JSON
    When read_job is called
    Then entry holds present, is_directory, owner and identity from one lstat, or NOTHING when the lstat fails other than as absent
    And record holds the named directory and identity only for a valid record, and nothing is changed

  # hd: python/honest-mutation/honest-mutation.hd::load_fixture
  # spec: 9.6
  Scenario: load_fixture loads the module under the root and refuses anything less
    Given root: str and module: str, with a complete fixture file, then none, one that raises on load and one lacking close_primary
    When load_fixture is called for each
    Then the first holds a handle with fault NOTHING and the rest are fixture_unloadable
    And sys.path is unchanged

  # hd: python/honest-mutation/honest-mutation.hd::addresses_admitted
  # spec: 9.6
  Scenario: addresses_admitted admits exactly the listed loopback addresses
    Given listed: list<str> | NOTHING and addresses: dict<str, str> and fixture: Fixture | NOTHING, valid with and without laws, then NOTHING listed, a missing key, an extra key, another host, port 0, equal values and addresses without a fixture
    When addresses_admitted is called for each
    Then only the valid cases are true

  # hd: python/honest-mutation/honest-mutation.hd::print_primaries_retained
  # spec: 9.6
  Scenario: print_primaries_retained names only the ports
    Given held: JobPrimaries of two
    When print_primaries_retained is called
    Then one stderr line names both ports and no path or address

  # hd: python/honest-mutation/honest-mutation.hd::required_laws
  # spec: 9.6
  Scenario: required_laws refuses an empty list of an isolated module
    Given module: str of persist and of another module, and listed: list<str> | NOTHING that is empty, filled and NOTHING
    When required_laws is called for each
    Then persist with an empty list answers NOTHING and every other pair answers listed unchanged

  # hd: python/honest-mutation/honest-mutation.hd::law_fault
  # spec: 9.6
  Scenario: law_fault names why a law list refuses a module
    Given read: list<str> | NOTHING and listed: list<str> | NOTHING and holds_primaries: bool for an unusable, a missing, an unsupported, an accepted and an empty optional list
    When law_fault is called for each
    Then it answers replication_laws_unusable, replication_laws_missing, replication_laws_unsupported, NOTHING and NOTHING, each fault with advice

  # hd: python/honest-mutation/honest-mutation.hd::print_replication_refusal
  # spec: 9.6
  Scenario: print_replication_refusal writes the unparsed lines and the cause
    Given module: str and unparsed: list<str> holding one unit and fault: FixtureFault with a code and advice, then a closed stderr
    When print_replication_refusal is called for each
    Then stderr holds the unparsed line and then one refusal line with the code and the advice
    And the closed stream raises nothing

  # hd: python/honest-mutation/honest-mutation.hd::claim_process_live
  Scenario: claim_process_live distinguishes the same process from a reused process number
    Given a claim and the observed start of its process number
    When claim_process_live checks the claim
    Then an unverifiable start or a matching start protects the claim
    And a missing process or a different start leaves it stale

  # hd: python/honest-mutation/honest-mutation.hd::expire_suite
  Scenario: expire_suite raises the worker alarm when SIGALRM arrives
    Given the worker registered its suite handler for SIGALRM
    When the suite exceeds its alarm
    Then expire_suite raises the worker alarm directly and run_suite records alarm
    And a different signal returns without raising

  # hd: python/honest-mutation/honest-mutation.hd::suite_alarm_requested
  Scenario: suite_alarm_requested classifies the delivered signal
    Given the delivered signal number
    When the worker alarm handler calls suite_alarm_requested
    Then it returns whether the signal is the configured suite alarm

  # hd: python/honest-mutation/honest-mutation.hd::matches_suite_signal
  Scenario: matches_suite_signal identifies the configured alarm
    Given a delivered and a configured signal number
    When matches_suite_signal compares them
    Then it returns whether the numbers match

  Scenario: run_suite distinguishes the Honest Test cleanup marker from ordinary suite errors
    Then Honest Test exit 86 yields an undecided harness fault
    And ordinary OSError and another suite's exit 86 remain caught

  Scenario: build_inventory shares execution for verified physical edits while retaining all candidate labels
    Given duplicate labels for one verified edit and distinct ranges, files and replacements
    When build_inventory enumerates jobs
    Then the first label in each exact physical group owns its sole job
    And each member retains its original label and shared run position

  Scenario: share_results copies the first observation only to siblings in the group
    Given two raw labels for one job and candidates without a job result
    When share_results expands that job's results
    Then the sibling labels carry the same observation, reason or law
    And absence of a result does not supply a verdict

  Scenario: schedule_report dispatches one job for two verified labels and records both observations
    Given an inert selector whose generator produces two labels for one physical edit
    When schedule_report executes the unchanged suite and the edit
    Then there is one edit submission and both evidence entries name the same shared run

  Scenario: build_inventory splices verified numeric byte ranges without interpreting the display label
    Given generated candidates with pinned byte ranges and human labels that need not match a node stamp
    When build_inventory verifies the candidates against the source snapshot
    Then only the exact bytes at the range are changed
    And missing, invalid, or mismatched ranges supply no job


  # hd: python/honest-mutation/honest-mutation.hd::schedule_report
  Scenario: schedule_report publishes an incomplete numeric generation refusal
    Given a source with a numeric conversion refused by the interpreter
    When schedule_report runs with an evidence request
    Then it fails before the baseline and publishes the numeric stage as the incomplete cause
    And neither a candidate observation nor a parse failure is reported for that source
