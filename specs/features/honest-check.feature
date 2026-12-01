Feature: honest-check — 167 declared functions, 295 scenarios

  The checker and command declarations describe one distribution. Each scenario names
  the HD file that owns its function. The source-taking entries hand caller buffers to
  their parser orchestrators. The command admits its own inputs and shares the parsed checks.

  # --- The per-file engine: context builder and rule core -----------------------

  # hd: python/honest-check/honest-check.hd::build_context
  Scenario: build_context
    Given source: bytes contains syntactically valid Python and path: str is its original .py path and rule_config: RuleConfig contains the project rule settings
    When build_context is called
    Then it returns a CheckContext with an error-free Python root, the original source bytes and path, and the full node walk from that root.
    And for mod.py containing `from honest_type import vocabulary as v` with empty project settings, the aliases are {"v": "vocabulary"} and the resolved rule settings are {"HC-OR003": {"min_run": 3}}.
    And for other.py containing `x = 1` with project settings {"HC-OR003": {"min_run": 5}}, the aliases are {} and the resolved rule settings are {"HC-OR003": {"min_run": 5}}.

  # hd: python/honest-check/honest-check.hd::check_source
  Scenario: check_source
    Given context: CheckContext and declaration: Declaration | DefinitionRoles | NOTHING
    When check_source is called
    Then it runs every rule in the RuleId catalogue (startup_rules and non_startup_rules) over the declaration graph the context carries by threading it through check_construction and check_per_file, then runs apply_suppression over their combined findings; the three boundary rules HC-P002, HC-P004 and HC-P005 consult declaration only on the path where they would otherwise flag a non-boundary function and drop the finding when the .hd marks that same function boundary_in, boundary_out or reader, while NOTHING leaves the decorator verdict standing; it returns the list of every Diagnostic the rules produced (an empty list means clean), opens no file, executes none of the code it inspects, parses nothing itself, and raises nothing
    And a recovered tree yields the existing HC-SYN finding before other rule findings

  # hd: python/honest-check/honest-check.hd::check_source
  Scenario: check_source runs per-file rules with exact definition roles
    Given a context for catch.py containing b"def load():\n    try:\n        pass\n    except ValueError:\n        pass\n"
    When check_source is called with DefinitionRoles mapping function start byte 0 to reader
    Then it returns no HC-P002 findings
    When check_source is called with an empty DefinitionRoles map or a map assigning reader to byte 1
    Then each call returns one HC-P002 error at catch.py:2:5

  # hd: python/honest-check/honest-check.hd::read_source
  Scenario: read_source
    Given path: str
    When read_source is called
    Then it reads the one file's complete contents from disk and returns them as raw bytes, not a decoded string, because honest-parse parses bytes and reports byte offsets; path is always a concrete, honest-parse-recognized source file that discovery already filtered to, so it does not decode, parse, check or write; the spec states no fault for a path that becomes unreadable after discovery, so it declares none and names no absence case; its one side effect is reading the file

  # hd: python/honest-check/honest-check.hd::resolve_rule_config
  Scenario: resolve_rule_config
    Given data: dict<str, any>
    When resolve_rule_config is called
    Then it builds the [rules] RuleConfig from the parsed honest-check.toml table, returning {"HC-OR003": {"min_run": N}} when the project set min_run and the empty map otherwise; it is pure, calls nothing, and fills in no documented default, because assemble_context supplies the documented min_run = 3 later

  # hd: python/honest-check/honest-check.hd::load_config
  Scenario: load_config
    Given no arguments
    When load_config is called
    Then it finds honest-check.toml in the nearest ancestor directory, reads it, and hands back the raw parsed [rules] table as data (the empty dict when no [rules] section or no file exists); it takes no argument because the startup door has no --config flag, builds no record of its own, and calls nothing; its one side effect is reading the file

  # hd: python/honest-check/honest-check.hd::check_paths
  Scenario: check_paths
    Given paths: list<str> names files in an isolated project with honest-check.toml containing b"[rules]\n", and severity: str is error or info
    And clean.py contains b"answer = 42\n", broken.py contains b"p = chain(links=[])\nbroken =\n", and info.py contains b'v = vocabulary({"a": {1}, "b": lambda x: x == 1})\n'
    When check_paths is called with paths and severity by name, for empty paths and for clean.py alone at error, and for clean.py, broken.py and info.py in that order at each severity
    Then every call returns normally with empty stdout and stderr
    And the empty and clean calls each return exactly {"all": [], "blocking": []}
    And for the three-file calls, all contains exactly these records in order
    And the first record is {"rule_id": "HC-SYN", "severity": "error", "message": "source does not parse", "source_location": "broken.py", "context": "", "fixable": false}
    And the second record is {"rule_id": "HC011", "severity": "info", "message": "predicate recognizer cannot be sampled statically; see the runtime check", "source_location": "info.py:1:5", "context": 'v = vocabulary({"a": {1}, "b": lambda x: x == 1})', "fixable": false}
    And blocking contains exactly the HC-SYN finding at severity error and both findings in the same order at severity info
    Given the parser reader supplies the original envelope from parsing the exact bytes of broken.py with explicit grammar "zzz"
    When check_paths is called with paths naming broken.py alone and severity "error"
    Then it returns that envelope by identity with empty stdout and stderr

  # hd: python/honest-check/honest-check.hd::blocking_findings
  Scenario: blocking_findings
    Given diagnostics: list<Diagnostic> and threshold: int
    When blocking_findings is called
    Then it returns only the diagnostics whose severity reaches the blocking threshold, so the blocking decision is made off the door; it is pure

  # hd: python/honest-check/honest-check.hd::startup_check
  Scenario: startup_check
    Given paths: list<str> includes a Python application source with a framework chain built with an empty link list, on_error: str is warn, raise or halt in separate calls and severity: str is error
    When startup_check is called
    Then the error-severity HC007 finding blocks startup at that threshold.
    And for warn it writes the blocking violations to stderr and returns the full findings list to the host.
    And for raise it raises HonestCheckError carrying the full report with the completed-analysis message and arguments, without writing to stderr or setting a parse_failure attribute.
    And for halt it writes the blocking violations to stderr and exits with code 1.
    Given a separate isolated project with honest-check.toml containing b"[rules]\n"
    And paths are ["clean.py", "broken.py", "info.py"]
    And sources maps paths to exact bytes as { "clean.py": b"answer = 42\n", "broken.py": b"p = chain(links=[])\nbroken =\n", "info.py": b'v = vocabulary({"a": {1}, "b": lambda x: x == 1})\n', }
    And syntax is { "rule_id": "HC-SYN", "severity": "error", "message": "source does not parse", "source_location": "broken.py", "context": "", "fixable": False, }
    And info is { "rule_id": "HC011", "severity": "info", "message": "predicate recognizer cannot be sampled statically; see the runtime check", "source_location": "info.py:1:5", "context": 'v = vocabulary({"a": {1}, "b": lambda x: x == 1})', "fixable": False, }
    And blocking_stderr is "broken.py: error HC-SYN: source does not parse\n"
    And full_message is "broken.py: error HC-SYN: source does not parse\n" "info.py:1:5: info HC011: predicate recognizer cannot be sampled statically; see the runtime check"
    When startup_check(paths, action, "error") is called separately for each action below
    Then each call produces exactly the corresponding outcome
    And for action `warn`, stdout is `""`, stderr is `blocking_stderr`, and the outcome is `Returns [syntax, info] in order`
    And for action `raise`, stdout is `""`, stderr is `""`, and the outcome is `HonestCheckError with args == (full_message,), str(exc) == full_message, and no parse_failure attribute`
    And for action `halt`, stdout is `""`, stderr is `blocking_stderr`, and the outcome is `SystemExit with type(exc.code) is int and exc.code == 1`
    When startup_check(["clean.py"], "raise", "error") is called in the same project
    Then it completes normally, returns [], and leaves stdout and stderr empty
    When startup_check is called at severity error with only clean.py or only info.py, separately for warn, raise, halt and the unknown action "continue"
    Then each call returns normally with [] for clean.py and [info] for info.py, and stdout is empty
    And stderr is "" for raise and "\n" for each other action
    When startup_check is called with all three paths, "continue" and severity error
    Then it returns [syntax, info] in order with empty stdout and exactly blocking_stderr on stderr

  # hd: python/honest-check/honest-check.hd::startup_terminal_policy
  Scenario: startup_terminal_policy prepares each action for an unknown grammar
    Given result: ParseFailure is the original envelope from the published parser for b"broken =\n" with explicit grammar "zzz", with code "unknown_grammar" and detail {"language": "zzz"}
    And on_error: StartupAction | str | NOTHING is absent, "warn", "raise", "halt" or "continue" in separate calls
    When startup_terminal_policy is called
    Then every call returns a plan normally with empty stdout and stderr
    And an absent action prepares the original envelope as its value with no writes or exceptions
    And warn prepares the original envelope as its value, exactly one stderr payload equal to the provider message, and no exception
    And raise prepares no writes and exactly one HonestCheckError with the provider message as its sole argument and the original envelope as its parse_failure
    And halt prepares exactly one stderr payload equal to the provider message and one SystemExit with integer code 1
    And "continue" prepares an absent value with no writes or exceptions

  # hd: python/honest-check/honest-check.hd::_run_startup
  Scenario: _run_startup completes after ordered intact and recovered input
    Given paths: list<str> is ["clean.py", "broken.py"] or [] in separate calls, severity: str is "error" and on_error: str | NOTHING is "halt"
    And the isolated project has honest-check.toml containing b"[rules]\n", clean.py containing b"answer = 42\n" and broken.py containing b"p = chain(links=[])\nbroken =\n"
    When _run_startup is called
    Then each call reads configuration once and reads and parses each listed source exactly once in caller order, with grammar "python" and the exact file bytes
    And for the two files it writes exactly "broken.py: error HC-SYN: source does not parse\n" to stderr and returns a plan with one prepared SystemExit with integer code 1
    And for empty paths it writes exactly "\n" to stderr and returns a plan with value [] and no exception
    And both calls return normally with empty stdout

  # hd: python/honest-check/honest-check.hd::write_startup_error
  Scenario: write_startup_error writes a rendered payload and newline
    Given text: str is "broken.py: error HC-SYN: source does not parse" or "" in separate calls
    When write_startup_error is called
    Then each call returns true, leaves stdout empty and writes exactly text followed by one newline to stderr

  # --- The CLI pure core --------------------------------------------------------

  # hd: python/honest-check/honest-check-command.hd::parse_args
  Scenario: parse_args
    Given argv: list<str>
    When parse_args is called
    Then it turns the raw argument vector into the resolved CliArgs, reading the positional paths and the flags and resolving absence at the boundary to explicit bounded values: an omitted --format becomes 'human', an omitted --severity becomes 'warning', an omitted --declaration or --exports becomes the empty string, and --rule/--no-rule/--report/--config are collected into include_rules/exclude_rules/report_mode/config_path; it opens no file, performs no check, ignores --fix and --watch, and returns the CliArgs

  # hd: python/honest-check/honest-check-command.hd::enforced_rules_of
  Scenario: enforced_rules_of
    Given level: AdoptionLevel
    When enforced_rules_of is called
    Then it returns every HC rule enforced at the given adoption level under the cumulative section 9.4 membership: always_rules at every level, plus structural_rules at Structural, plus boundary_rules at Boundary, plus typed_rules at Typed, plus declared_rules at Declared (the whole 58-rule AdoptionRule set); its length is the enforced_count the adoption line prints, and a rule absent from the result is one prepare_report downgrades to info; it reads nothing and returns pure data

  # hd: python/honest-check/honest-check-command.hd::prepare_report
  Scenario: prepare_report
    Given diagnostics: list<Diagnostic> and args: CliArgs and adoption: AdoptionLevel
    When prepare_report is called
    Then it applies, in order, the adoption downgrade (every diagnostic whose rule is not in enforced_rules_of(adoption) is downgraded to info), the --severity threshold in args (findings below it are dropped), and the --rule/--no-rule filters in args; it counts the survivors into errors, warnings and infos, fills rule_counts when args.report_mode is set and leaves it empty otherwise, and records adoption, enforced_count and total_count (58); it does not re-resolve suppression (check_source did that), reads nothing, and returns the CheckReport

  # hd: python/honest-check/honest-check-command.hd::format_human
  Scenario: format_human
    Given report: CheckReport
    When format_human is called
    Then it renders the human-readable default: the adoption line, then one block per diagnostic (a file:line:col header split from source_location, the message and reference line, and the quoted context lines), closing with the 'Found N errors, M warnings.' tally; when report.report_mode is set it instead renders the per-rule table from report.rule_counts; it returns the finished text and performs no I/O

  # hd: python/honest-check/honest-check-command.hd::format_json
  Scenario: format_json
    Given report: CheckReport
    When format_json is called
    Then it renders the JSON machine format: an object with version, timestamp, a summary carrying errors, warnings, infos, adoption and enforced_rules, and a diagnostics array whose entries split source_location into file, line and col and carry rule, severity, message, context and fixable; it carries the per-rule counts when report.report_mode is set; it returns the JSON text and performs no I/O

  # hd: python/honest-check/honest-check-command.hd::format_github
  Scenario: format_github
    Given report: CheckReport
    When format_github is called
    Then it renders GitHub Actions workflow-command annotations: one ::error line for an error-severity finding and ::warning otherwise, each carrying file, line and col and title=<rule id> with the message as the body, and the adoption line as a leading annotation; it returns the annotation text and performs no I/O

  # hd: python/honest-check/honest-check-command.hd::format_junit
  Scenario: format_junit
    Given report: CheckReport
    When format_junit is called
    Then it renders a <testsuites name="honest-check"> JUnit XML document with one <testsuite> per file and a <testcase>/<failure> per finding; it returns the XML text and performs no I/O

  # hd: python/honest-check/honest-check-command.hd::resolve_exit_code
  Scenario: resolve_exit_code
    Given report: CheckReport
    When resolve_exit_code is called
    Then it returns ExitCode '0' always when report.report_mode is true (--report reports, it does not judge), otherwise '1' when report.errors is greater than zero and '0' when no error survived; it never returns '2', which is reserved for a configuration error or internal failure the door applies

  # hd: python/honest-check/honest-check-command.hd::resolve_exit_code
  Scenario: resolve_exit_code returns zero for completed report mode with errors
    Given report: CheckReport has report_mode true and at least one surviving error
    When resolve_exit_code is called
    Then it returns ExitCode '0'

  # --- The declaration-crossing core (--declaration) ----------------------------

  # hd: python/honest-check/honest-check-command.hd::pair_source
  Scenario: pair_source
    Given path: str and text: bytes
    When pair_source is called
    Then it joins one discovered path with its already-read bytes into a SourceFile, the record the whole-package cores are fed; it reads nothing, opens nothing and decides nothing, and returns the SourceFile carrying the path and the raw bytes

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all reads literal export names including an empty list
    Given export_context: CheckContext over normalized exports.py bytes containing one module-level __all__ assignment to ["read", "write", "read"] or []
    When _read_all is called
    Then it returns the set containing "read" and "write" for the first assignment and the empty set for the second

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all returns NOTHING when no unique literal export list is present
    Given export_context: CheckContext over normalized exports.py bytes for a nonempty initializer with no __all__ assignment, a computed assignment, multiple competing assignments, a list with a non-string item, or a list with a nonliteral item
    And a control export_context: CheckContext over normalized exports.py bytes whose recovered root retains the intact sole module-level assignment __all__ = ["read", "write", "read"] and a syntax error elsewhere
    And a second control export_context: CheckContext over normalized exports.py bytes containing __all__ = ["read"] on the first line and def broken( on the second line, with the intact sole module-level assignment retained in the recovered root
    When _read_all is called
    Then it returns NOTHING for each initializer
    And it returns {"read", "write"} for the control
    And it returns {"read"} for the second control

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all distinguishes direct export list writes from ordinary reads
    Given export_context: CheckContext over normalized exports.py bytes containing the literal module-level assignment __all__ = ["read"] followed in separate cases by __all__.extra = "write", __all__[0] = "write", the plain read alias = __all__.copy, or the assignment collector[__all__] = 1 that reads __all__ as a key
    When _read_all is called
    Then it returns NOTHING for each write attempt on __all__ and the set containing only "read" for each read of __all__

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all returns an intact export list despite unrelated syntax damage
    Given export_context: CheckContext over normalized exports.py bytes whose recovered root retains the intact sole module-level assignment __all__ = ["read", "write", "read"] and a syntax error elsewhere
    When _read_all is called
    Then it returns the set containing "read" and "write", using the supplied context without reading a file, executing code or emitting a diagnostic

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all returns NOTHING when recovery leaves damaged export evidence
    Given export_context: CheckContext over normalized exports.py bytes whose recovered root contains a module-level __all__ assignment with a missing closing bracket in its literal list
    And a control export_context: CheckContext over normalized exports.py bytes whose recovered root retains the intact sole module-level assignment __all__ = ["read", "write", "read"] and a syntax error elsewhere
    When _read_all is called
    Then it returns NOTHING because the damage makes the export list uncertain
    And it returns {"read", "write"} for the control

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all returns NOTHING when recovery separates an unfinished export write
    Given export_context: CheckContext built from normalized exports.py bytes `b'__all__ = ["read"]\n__all__ = [\n'`, whose recovered root retains the complete first assignment and a separate syntax error on the unfinished second write
    And a matched control export_context: CheckContext built from normalized exports.py bytes `b'__all__ = ["read"]\nother = [\n'`, whose recovered root retains the same complete assignment and a separate syntax error on the unrelated unfinished write
    When _read_all is called
    Then it returns NOTHING for the unfinished export write because the damage makes the export list uncertain
    And it returns {"read"} for the matched control

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all returns NOTHING when recovery retains competing export evidence
    Given export_context: CheckContext over normalized exports.py bytes whose recovered root retains two competing module-level assignments __all__ = ["read"] and __all__ = ["write"] and a syntax error elsewhere
    And a control export_context: CheckContext over normalized exports.py bytes whose recovered root retains the intact sole module-level assignment __all__ = ["read", "write", "read"] and a syntax error elsewhere
    When _read_all is called
    Then it returns NOTHING because the competing assignments make the export list ambiguous
    And it returns {"read", "write"} for the control

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_exported_names
  Scenario: _exported_names returns an empty set when export source is omitted
    Given export_context: CheckContext | NOTHING is NOTHING because the initializer was omitted
    And a supplied control context from build_context(b'__all__ = ["read"]\n', "exports.py", {})
    When _exported_names is called with each input
    Then _exported_names(NOTHING) returns exactly set()
    And the supplied control returns exactly {"read"}

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_exported_names
  Scenario: _exported_names preserves the supplied initializer result
    Given export_context: CheckContext | NOTHING carries normalized initializer bytes containing a literal list with "read", a literal empty list, or a computed export list
    When _exported_names is called
    Then it returns the set containing "read", the empty set, or NOTHING, respectively

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::exported_exception_names
  Scenario: exported_exception_names recognizes explicit and builtin type exception classes
    Given sources: list<SourceFile> supplies package definitions, and export_source: bytes has literal __all__ listing "ExplicitError" declared as a class inheriting Exception and "ConstructedError" assigned using the unshadowed builtin type with literal bases (Exception,)
    When exported_exception_names is called
    Then it returns the set containing only "ExplicitError" and "ConstructedError"
    And The binding scan uses original initializer bytes and the literal list comes from the separate normalized context.

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::exported_exception_names
  Scenario: exported_exception_names resolves a same-package from-import to its public alias
    Given sources: list<SourceFile> includes a same-package file declaring LocalError as an Exception subclass and export_source: bytes lists "PublicError" in literal __all__ and binds it with a from-import alias of LocalError
    And sources also supplies exactly one Python __init__.py whose bytes match export_source
    When exported_exception_names is called
    Then it returns the set containing only "PublicError"
    And The binding scan uses original initializer bytes and the literal list comes from the separate normalized context.

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::exported_exception_names
  Scenario: exported_exception_names excludes unresolved and non-exception bindings
    Given sources: list<SourceFile> does not contain the source for one exported from-import and export_source: bytes lists that import, a dynamically rebound name, an ordinary class, and an ordinary function in literal __all__
    When exported_exception_names is called
    Then it returns an empty set

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::exported_exception_names
  Scenario: exported_exception_names uses supplied initializer bytes for direct bindings
    Given export_source: bytes contains a literal __all__ naming LocalError and directly declares LocalError as an Exception subclass, and sources: list<SourceFile> contains only an initializer whose bytes differ and whose LocalError is an ordinary class
    When exported_exception_names is called
    Then it returns the set containing only "LocalError", using the supplied initializer bytes
    And The binding scan uses original initializer bytes and the literal list comes from the separate normalized context.

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::exported_exception_names
  Scenario: exported_exception_names requires one byte-identical Python initializer for from-imports
    Given export_source: bytes lists "PublicError" in literal __all__ and binds it with a from-import alias of LocalError, and sources: list<SourceFile> has matching LocalError exception definitions for the candidate packages
    And separate cases supply no initializer, a mismatched Python initializer, only byte-identical non-Python source as the initializer, two byte-identical Python initializer paths in either order, a single matching Python initializer whose import target is supplied only as non-Python source, or a single matching Python initializer with a Python target and additional byte-identical non-Python source
    When exported_exception_names is called
    Then only the last case returns the set containing "PublicError" and the other cases return the empty set
    And The binding scan uses original initializer bytes and the literal list comes from the separate normalized context.

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::exported_exception_names
  Scenario: exported_exception_names follows only one same-package import hop
    Given sources: list<SourceFile> has a unique Python initializer matching export_source: bytes, the initializer imports its listed public alias from one same-package Python file, and that file imports its binding from another same-package file containing an Exception subclass
    When exported_exception_names is called
    Then it returns the empty set because the exception requires a second import hop

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::cross_declaration
  Scenario: cross_declaration accepts a verified raised exception export without function arity
    Given sources: list<SourceFile> and export_source: bytes establish an actual exported exception class, declaration: Declaration names the same public binding in raises without a function card for it, and rule_ids: list<CrossingRule> contains only HC-REF005
    When cross_declaration is called
    Then it returns no HC-REF005 finding for that exception export

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::cross_declaration
  Scenario: cross_declaration requires a verified exception export to be named in raises
    Given sources: list<SourceFile> and export_source: bytes establish an actual exported exception class, declaration: Declaration omits its public name from raises and has no function card for it, and rule_ids: list<CrossingRule> contains only HC-REF005
    When cross_declaration is called
    Then it returns the HC-REF005 missing-declaration finding for that public name

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::cross_declaration
  Scenario: cross_declaration keeps findings for unresolved exports and ordinary functions despite raises
    Given sources: list<SourceFile> and export_source: bytes expose an unresolved from-import, an ordinary function with no function card, and an ordinary function whose definition and function card have different arity, declaration: Declaration names all three export names in raises, and rule_ids: list<CrossingRule> contains only HC-REF005
    When cross_declaration is called
    Then it returns missing-declaration findings for the unresolved binding and the ordinary function without a card, and the arity finding for the declared function

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::cross_declaration
  Scenario: cross_declaration reports a supplied initializer with no export list
    Given sources: list<SourceFile> and declaration: Declaration agree on the package functions, export_source: bytes is a supplied nonempty Python initializer without __all__, and rule_ids: list<CrossingRule> contains only HC-REF005
    When cross_declaration is called
    Then it returns an HC-REF005 error explaining that the package needs a literal export list

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::cross_declaration
  Scenario: cross_declaration reports a supplied initializer with a computed export list
    Given sources: list<SourceFile> and declaration: Declaration agree on the package functions, export_source: bytes is a supplied nonempty Python initializer assigning __all__ from a function call, and rule_ids: list<CrossingRule> contains only HC-REF005
    When cross_declaration is called
    Then it returns an HC-REF005 error explaining that the package needs a literal export list

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::cross_declaration
  Scenario: cross_declaration uses a synthetic label for an invalid initializer without a known path
    Given sources: list<SourceFile> supplies neither a known initializer path nor a package root, export_source: bytes supplies a nonempty invalid export declaration, declaration: Declaration has no source location identifying the package, and rule_ids: list<CrossingRule> contains only HC-REF005
    When cross_declaration is called
    Then it returns an HC-REF005 error for the invalid export list at the synthetic label "__init__.py"
    And the diagnostic makes no claim that a file at that label exists

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::cross_declaration
  Scenario: cross_declaration preserves arity findings when the export list is invalid
    Given sources: list<SourceFile> defines one function with two parameters, declaration: Declaration declares that function with one parameter, export_source: bytes contains a nonempty initializer with a computed __all__, and rule_ids: list<CrossingRule> contains only HC-REF005
    When cross_declaration is called
    Then it reports the invalid export list and the independent arity mismatch without inferring per-export findings from the invalid list

  # hd: python/honest-check/honest-check.hd::cross_declaration
  Scenario: cross_declaration
    Given sources: list<SourceFile> and declaration: Declaration and export_source: bytes and rule_ids: list<CrossingRule>
    When cross_declaration is called
    Then it passes the supplied paths and exact byte buffers, along with any supplied crossing options, to cross_declaration_from_sources in the existing argument order. It returns the ordinary result or the unchanged ParseFailure.

  # hd: python/honest-check/honest-check.hd::check_references
  Scenario: check_references
    Given sources: list<SourceFile> and format_vocabulary: FormatVocabulary | NOTHING
    When check_references is called
    Then it passes the supplied paths and exact byte buffers, along with any supplied crossing options, to check_references_from_sources in the existing argument order. It returns the ordinary result or the unchanged ParseFailure.

  # hd: python/honest-check/honest-check.hd::check_roles
  Scenario: check_roles
    Given sources: list<SourceFile> and declaration: Declaration | NOTHING
    When check_roles is called
    Then it passes the supplied paths and exact byte buffers, along with any supplied crossing options, to check_roles_from_sources in the existing argument order. It returns the ordinary result or the unchanged ParseFailure.

  # hd: python/honest-check/honest-check.hd::check_auth
  Scenario: check_auth
    Given sources: list<SourceFile>
    When check_auth is called
    Then it passes the supplied paths and exact byte buffers, along with any supplied crossing options, to check_auth_from_sources in the existing argument order. It returns the ordinary result or the unchanged ParseFailure.

  # --- The CLI boundaries -------------------------------------------------------

  # hd: python/honest-check/honest-check-command.hd::discover_files
  Scenario: discover_files
    Given paths: list<str> and exclude: list<str>
    When discover_files is called
    Then for each requested path it keeps a file whose extension honest-parse recognizes and that no exclude glob matches, recursively walks a directory keeping every such file, and filters out a directory, a nonexistent path and a file of an unrecognized extension, so every path that reaches read_source is a concrete recognized source file; it asks honest-parse whether each extension is recognized (it names no language itself) and returns the flat list; its one side effect is reading the file

  # hd: python/honest-check/honest-check-command.hd::resolve_project_config
  Scenario: resolve_project_config
    Given data: dict<str, any>
    When resolve_project_config is called
    Then it builds the [check] ProjectConfig from the parsed honest-check.toml table, resolving the exclude globs, the adoption level (the strictest 'Declared' when the key is absent or names no level the vocabulary carries), and the format_manifest path, and yields the default config for the empty table; it is pure

  # hd: python/honest-check/honest-check-command.hd::load_project_config
  Scenario: load_project_config
    Given no arguments
    When load_project_config is called
    Then it finds honest-check.toml in the nearest ancestor directory and hands back the raw parsed [check] table as data: whatever the file declared under [check], and the empty dict when there is no [check] section or no file; it takes no argument, builds no record of its own, and calls nothing, so the documented defaults (exclude the empty list, adoption 'Declared', format_manifest the empty string) are applied later by resolve_project_config off the boundary, not here; it is distinct from load_config which reads the [rules] table of the same file; its one side effect is reading the file

  # hd: python/honest-check/honest-check-command.hd::write_report
  Scenario: write_report
    Given text: str
    When write_report is called
    Then it prints the already-rendered report text to standard output and returns whether the write completed; it neither formats nor decides anything and calls nothing inward; its one side effect is writing stdout

  # hd: python/honest-check/honest-check-command.hd::read_fault
  Scenario: read_fault
    Given reason: str
    When read_fault is called
    Then it builds honest-check's own {problem, remedy} Fault off the boundary from the raw read-failure reason read_declaration returned, filling problem (what went wrong, carried from the reason) and remedy (correct the --declaration path, or fix the declaration so honest-design can parse it); it is pure, reads nothing, raises nothing, and returns the one Fault run_check routes to the door, which discharges it as exit code 2

  # hd: python/honest-check/honest-check-command.hd::read_declaration
  Scenario: read_declaration
    Given hd_path: str
    When read_declaration is called
    Then it reads the named .hd file's text and parses it through honest-design's read_hd, returning the parsed Declaration on success and a raw read-failure reason (a plain str, never honest-check's Fault) when the .hd is missing or honest-design cannot parse it; run_check calls it only when CliArgs.declaration is non-empty; it does not check or construct the declaration shape; its one side effect is reading the file

  # hd: python/honest-check/honest-check-command.hd::read_format_manifest
  Scenario: read_format_manifest
    Given path: str
    When read_format_manifest is called
    Then it returns the NOTHING absence arm for an empty path, standing HC-REF004 down, and for a configured path reads honest-format's manifest.json and returns the FormatVocabulary it carries (each enumerated hf-* attribute mapped to its closed list of values); the spec states no fault for a configured path that cannot be read or does not parse, so it names none and answers NOTHING; it does not scan templates or scrape the client runtime; its one side effect is reading the file

  # --- The CLI orchestrator: one scenario per decision path ---------------------

  # hd: python/honest-check/honest-check-command.hd::run_check
  Scenario: run_check runs in base mode
    Given argv: list<str> whose CliArgs.declaration is the empty string (base mode)
    And the exact bytes of honest-check.toml in a fresh temporary working directory are b'[check]\nadoption = "Declared"\nformat_manifest = "manifest.json"\n'
    And the exact bytes of manifest.json are b'{"hf-format":["currency"]}\n'
    And the project contains the following relative paths and exact bytes
    And the file at 'routes.ts' has bytes b'@helper\ndef route_table():\n    return [{"method": "GET", "path": "/items/{id}"}]\nbroken =\n'
    And the file at 'pages/item.htm' has bytes b'<a class="card" hx-get="/items/{{item.id}}">Item</a><button hx-post="/items/{{item.id}}" hf-format="bogus">Save</button>\n'
    And the file at 'assets/card.css' has bytes b'.card { color: black; }\n'
    And the file at 'pkg/root.py' has bytes b'@helper\ndef run(kind): return handlers[kind]\n'
    And the file at 'pkg/work.py' has bytes b'# caf\xc3\xa9\ndef picked(): pass\ndef stranded(): pass\nhandlers = {"only": picked, "literal": 1}\nunused = {"x": stranded}\nbroken =\n'
    And the file at 'svc/provider.tsx' has bytes b'register_auth_provider(provider)\nbroken =\n'
    And the file at 'svc/links.py' has bytes b'# caf\xc3\xa9\n@link(authorizes=True)\ndef clean(actor): return actor\n@link(authorizes=True)\ndef gated(request): return "actor"\n@link(authorizes=False)\ndef ordinary(request): return request\nbroken =\n'
    And the file at 'pages/item.html' has bytes b'<button hx-post="/items/{{item.id}}" hf-format="bogus">Save</button>\n'
    And the file at 'routes.php' has bytes b'<?php function route_table() { return []; }\n'
    And the flags are ["--format", "json", "--severity", "error", "--rule", "HC-REF001", "--rule", "HC-REF004", "--rule", "HC-R001", "--rule", "HC-A002"]
    And the mixed invocation uses ["routes.ts", "pages/item.htm", "assets/card.css", "pkg/root.py", "pkg/work.py", "svc/provider.tsx", "svc/links.py"] followed by those flags
    When run_check is called
    Then it resolves project settings and discovers inputs. It reads the source bytes, uses _recognized to select code for parsing, and assembles each context from its root, exact bytes, original path and rule settings. It supplies the legacy declaration, split discovery evidence, or NOTHING from discover_declaration to the per-file pass. It supplies raw reference sources, eligible parsed code contexts and the configured format vocabulary to the whole-program pass. Recovered roots remain available, and the per-file pass emits HC-SYN before ordinary findings. Raw template and stylesheet bytes supply reference evidence independently of their per-file roots. It folds the findings, renders and writes the selected report to stdout, and returns the resolved exit code.
    And for the mixed invocation of the real honest_check.orchestrate.run_check, status is the string "1" and stderr is empty
    And the decoded stdout report has summary.errors equal to 4, summary.warnings equal to 0, and summary.infos equal to 0
    And its complete diagnostics array is exactly this ordered list [ {"file":"pages/item.htm","line":null,"col":null,"rule":"HC-REF001","severity":"error","message":"template action targets POST '/items/{{item.id}}', which no route mounts","context":"","fixable":false}, {"file":"pages/item.htm","line":null,"col":null,"rule":"HC-REF004","severity":"error","message":"attribute hf-format='bogus' names no member of the declared format vocabulary","context":"","fixable":false}, {"file":"pkg/work.py","line":3,"col":1,"rule":"HC-R001","severity":"error","message":"orphan function: no role, not reachable","context":"def stranded(): pass","fixable":false}, {"file":"svc/links.py","line":5,"col":1,"rule":"HC-A002","severity":"error","message":"actor trusted from request input instead of the boundary","context":"def gated(request): return \"actor\"","fixable":false} ]
    When run_check is called with ["pages/item.html", "routes.php"] followed by the same flags in the same configured directory
    Then status is the string "1" and stderr is empty
    And the decoded stdout report contains exactly one diagnostic, identical to the HC-REF004 record above with file set to "pages/item.html"

  # hd: python/honest-check/honest-check-command.hd::run_check
  Scenario: run_check applies declared split roles only to their owned Python definitions in base mode
    Given an isolated package named honest-check with the current honest-check.hd and honest-check-command.hd
    And src/honest_check/boundary.py contains b"def read_format_manifest(path):\n    try:\n        pass\n    except ValueError:\n        pass\n"
    And the exact bytes of the legacy honest-check.hd are b'module honest-check\n  note "Legacy single-declaration fixture."\n  inputs = { "file" : "A format manifest." }\n  type FormatVocabulary = list<str> note "Format names for the fixture."\n  reader fn read_format_manifest : (path: str) -> FormatVocabulary | NOTHING side_effect reads "file" note "Read a format manifest."\n' and the legacy variant uses only that declaration
    And the exact bytes of the ownership row in pyproject.toml are b'[[tool.honest-check.role-owners]]\nsource = "src/honest_check/boundary.py"\ndefinition = "read_format_manifest"\nowner = "honest-check-command.hd::read_format_manifest"\n'
    And separate collision variants keep the valid row and either add src/honest_check/collision.py or append a nested definition to boundary.py
    And collision.py contains b"def read_format_manifest():\n    try:\n        pass\n    except ValueError:\n        pass\n"
    And the nested variant appends b"\ndef wrapper():\n    def read_format_manifest():\n        try:\n            pass\n        except ValueError:\n            pass\n" to the unchanged original bytes
    When run_check selects the fixture's Python sources from the package root with --format json --severity error --rule HC-P002 and no --declaration or --report, separately for each variant
    Then stderr is empty and the JSON diagnostics contain exactly the listed locations with rule HC-P002 and severity error
    And summary.errors equals the number of listed errors and run_check returns the corresponding exit string
    And for the variant `Both current declarations and the valid row`, HC-P002 errors are `None` and the exit string is `"0"`
    And for the variant `Ownership row omitted`, HC-P002 errors are `Original try at src/honest_check/boundary.py:2:5` and the exit string is `"1"`
    And for the variant `Definition changed to read_format_manifest_missing`, HC-P002 errors are `Original try at src/honest_check/boundary.py:2:5` and the exit string is `"1"`
    And for the variant `Owner changed to honest-check-command.hd::missing`, HC-P002 errors are `Original try at src/honest_check/boundary.py:2:5` and the exit string is `"1"`
    And for the variant `A second identical ownership row`, HC-P002 errors are `Original try at src/honest_check/boundary.py:2:5` and the exit string is `"1"`
    And for the variant `Ownership row omitted and # hd: read_format_manifest inserted directly above the reader definition`, HC-P002 errors are `Original try shifted to src/honest_check/boundary.py:3:5` and the exit string is `"1"`
    And for the variant `Valid row and collision.py`, HC-P002 errors are `Only the try at src/honest_check/collision.py:2:5` and the exit string is `"1"`
    And for the variant `Valid row and nested same-name definition`, HC-P002 errors are `Only the appended try at src/honest_check/boundary.py:9:9` and the exit string is `"1"`
    And for the variant `Only the literal legacy honest-check.hd, with no ownership metadata`, HC-P002 errors are `None` and the exit string is `"0"`
    And for the variant `Neither HD file and no ownership metadata`, HC-P002 errors are `Original try at src/honest_check/boundary.py:2:5` and the exit string is `"1"`

    Given the literal split package from the discovery scenario below, in separate variants
    When run_check is called from its root with the argv for each variant below
    Then stderr is empty and the decoded JSON diagnostics and direct return are exactly as listed
    And for the source variant `Append b"    broken =\n" to src/boundary.py` with argv `["src/boundary.py", "--rule", "HC-SYN", "--format", "json"]`, diagnostics are `[{"file": "src/boundary.py", "line": null, "col": null, "rule": "HC-SYN", "severity": "error", "message": "source does not parse", "context": "", "fixable": false}]` and the return is `"1"`
    And for the source variant `Same recovered Python bytes` with argv `["src/boundary.py", "--rule", "HC-P002", "--format", "json"]`, diagnostics are `[]` and the return is `"0"`
    And for the source variant `Add src/boundary.js containing b"const value = 1;\n"` with argv `["src/boundary.js", "--rule", "HC-P002", "--format", "json"]`, diagnostics are `[]` and the return is `"0"`

  # hd: python/honest-check/honest-check-command.hd::run_check
  Scenario: run_check completes configured declaration crossing
    Given argv: list<str> selects worker.py and includes --declaration demo.hd, --format json, --severity error, and --rule set to the rule in each case
    And demo.hd contains b'module demo\n\n  layer correctness\n\n  fn handle : () -> int note "returns one synchronously"\n'
    And the clean worker.py contains b"async def handle():\n    return 1\n\ndef extra():\n    return 2\n"
    When run_check is called
    Then it renders and writes the completed report to stdout and returns its exit code.
    # Source review of the migrated call graph verifies one read and one parse per admitted input,
    # exact byte and original path provenance, and reuse of prepared contexts.
    # Ordinary source roots serve all relevant declaration-crossing rules, including HC-R003 alone.
    # Only additional initializer and export preparation depends on HC-REF005 being active,
    # including when an empty rule selection runs all rules. For export evidence, review that
    # the normalized literal export list is read before original initializer and binding roots
    # are requested, with normalized exports.py bytes kept separate from original bytes and paths.
    And the clean worker with --rule HC-R003 produces exactly one HC-R003/error at worker.py:1:1 and returns "1"
    And with b"\nbroken =\n" appended to the same worker.py bytes, the same declaration and --rule HC-R003 produce exactly one diagnostic, the same HC-R003/error at worker.py:1:1, in the completed JSON report
    And for the recovered worker, the returned string is "1" without --report and "0" with --report
    And in the clean --rule HC-REF005 cases, argv also includes --exports __init__.py. With b'from .worker import handle\n\n__all__ = ["handle"]\n' as the initializer bytes, the report has no diagnostics and the call returns "0". With b'from .worker import extra\n\n__all__ = ["extra"]\n', the report has exactly one HC-REF005/error on line 4 and the call returns "1".

    Given a separate isolated configured fixture with demo.hd containing b'module demo\n\n  layer correctness\n\n  fn read : () -> int note "returns one"\n'
    And worker.py contains b"def read():\n    return 1\n"
    When run_check is called with ["worker.py", "--declaration", "demo.hd", "--exports", export_path, "--rule", "HC-REF005", "--format", "json"], inserting export_path immediately after "worker.py" for each positional case
    Then stderr is empty and the decoded JSON diagnostics and direct return string are as listed for each separate case
    And for export_path `exports.js`, positional source `Yes`, and exact export bytes `b'__all__ = ["read"]\n'`, diagnostics are `[]` and the return is `"0"`
    And for export_path `exports.js`, positional source `Yes`, and exact export bytes `b"__all__ = make_exports()\n"`, diagnostics are `Invalid list` and the return is `"1"`
    And for export_path `exports.js`, positional source `Yes`, and exact export bytes `b"__all__ = []\n" or b""`, diagnostics are `[]` and the return is `"0"`
    And for export_path `__init__.py`, positional source `Yes and no, separately`, and exact export bytes `b'__all__ = ["read"]\n' and b'__all__ = ["read"]\r\n', separately for each positional choice`, diagnostics are `[]` and the return is `"0"`
    And for export_path `__init__.py`, positional source `Yes`, and exact export bytes `b'# heading\r\n__all__ = ["read"]\r\n'`, diagnostics are `[]` and the return is `"0"`
    And Invalid list means exactly [{"file": "exports.js", "line": null, "col": null, "rule": "HC-REF005", "severity": "error", "message": "the package initializer requires one literal export list in __all__", "context": "", "fixable": false}]
    # Mutation discriminator for the first export case. Inverting the existing-context grammar equality
    # reuses the JavaScript root for the Python export list and yields "1" with Invalid list.

  # hd: python/honest-check/honest-check-command.hd::run_check
  Scenario: run_check returns a fault when the configured declaration cannot be read
    Given argv: list<str> selects the worker.py with b"\nbroken =\n" appended from the configured crossing case and passes "missing declarations/./absent.hd" as the exact --declaration argument for a file that does not exist, with and without --report
    When run_check is called
    Then it returns exactly {"problem": "the --declaration path missing declarations/./absent.hd names no file", "remedy": "correct the --declaration path, or fix the declaration so honest-design can parse it"} in both cases
    And stdout and stderr are empty in both cases

  # hd: python/honest-check/honest-check-command.hd::_run_command
  Scenario: _run_command writes the ordinary report and returns the completed recipient plan
    Given an isolated project with empty directory empty and honest-check.toml containing b'[check]\nadoption = "Declared"\n'
    And clean.py contains b"answer = 42\n" and broken.py contains b"p = chain(links=[])\nbroken =\n"
    And argv: list<str> is ["clean.py", "--rule", "HC-SYN"], ["empty", "--rule", "HC-SYN"], ["broken.py", "--rule", "HC-SYN"], or ["broken.py", "--rule", "HC-SYN", "--report"]
    And each argv is used separately with recipient: CliRecipient set to "direct", "python" and "shell"
    When _run_command is called
    Then each call returns normally with a CliTerminalPlan whose stderr_lines and exceptions are both [] and leaves stderr empty
    And for clean.py and empty, stdout is exactly "honest-check: adoption level Declared — 58 of 58 rules enforced.\nFound 0 errors, 0 warnings.\n" and value is "0" for direct and Python and int 0 for shell
    And for broken.py in ordinary mode, stdout is exactly "honest-check: adoption level Declared — 58 of 58 rules enforced.\nbroken.py: error HC-SYN\nsource does not parse\n\nFound 1 errors, 0 warnings.\n" and value is "1" for direct and Python and int 1 for shell
    And for broken.py in report mode, stdout is exactly "honest-check: adoption level Declared — 58 of 58 rules enforced.\nHC-SYN: 1\nFound 1 errors, 0 warnings.\n" and value is "0" for direct and Python and int 0 for shell

  # hd: python/honest-check/honest-check-command.hd::_run_command
  Scenario: _run_command verifies a direct exception from a separate initializer
    Given argv: list<str> is ["worker.py", "--declaration", "demo.hd", "--exports", "external/__init__.py", "--rule", "HC-REF005", "--format", "json"] and recipient: CliRecipient is "direct"
    And each row uses an isolated project with honest-check.toml containing b'[check]\nadoption = "Declared"\n' and worker.py containing b"def combine(left, right): return left + right\n"
    And demo.hd contains b'module demo\n  layer correctness\n  fn combine : (left: int) -> int raises DirectError note "Combines values."\n'
    And the real external/__init__.py is supplied only through --exports, with worker.py as the sole ordinary source
    And the LF row uses initializer bytes b'class DirectError(Exception): pass\n__all__ = ["DirectError"]\nraise DirectError()\n'
    And the CRLF row uses initializer bytes b'class DirectError(Exception): pass\r\n__all__ = ["DirectError"]\r\nraise DirectError()\r\n'
    And the lone-CR row uses initializer bytes b'# comment\rclass DirectError(Exception): pass\r__all__=["DirectError"]\r'
    When _run_command is called
    Then in each row it returns a CliTerminalPlan with value "1", stderr_lines [], and exceptions [], and stderr is empty
    And in the LF and CRLF rows, stdout decodes as one JSON report whose diagnostics are exactly [{"file": "worker.py", "line": 1, "col": 1, "rule": "HC-REF005", "severity": "error", "message": "'combine' is declared with 1 parameters and defined with 2", "context": "def combine(left, right): return left + right", "fixable": false}]
    And in the lone-CR row, stdout decodes as one JSON report whose diagnostics contain exactly these two records, each once
    And one record has file equal to `worker.py`, line equal to `null`, col equal to `null`, rule equal to `HC-REF005`, severity equal to `error`, message equal to `the declaration names DirectError, which the code defines nowhere`, context equal to `""`, fixable equal to `false`
    And one record has file equal to `worker.py`, line equal to `1`, col equal to `1`, rule equal to `HC-REF005`, severity equal to `error`, message equal to `'combine' is declared with 1 parameters and defined with 2`, context equal to `def combine(left, right): return left + right`, fixable equal to `false`
    And normalization exposes the literal export list in the lone-CR row while the authoritative original bytes supply no DirectError binding

  # hd: python/honest-check/honest-check-command.hd::_run_command
  Scenario: _run_command skips the separate export input when HC-REF005 is excluded
    Given an isolated project with honest-check.toml containing b'[check]\nadoption = "Declared"\n', worker.py containing b"def read(): return 1\n", and demo.hd containing b'module demo\n  layer correctness\n  fn read : () -> int note "Returns one."\n'
    And the separate, non-positional exports.py contains b'__all__ = ["Ghost", 1]\r\n'
    And recipient: CliRecipient is "direct" and argv: list<str> is ["worker.py", "--declaration", "demo.hd", "--exports", "exports.py", "--format", "json"] followed separately by ["--rule", "HC-REF005"], ["--no-rule", "HC-REF005"], ["--rule", "HC-REF005", "--no-rule", "HC-REF005"], or ["--rule", "HC-R003"]
    And a passive filesystem observer records opens of the real exports.py during each invocation
    When _run_command is called
    Then stderr is empty and the returned plan has stderr_lines [] and exceptions [] in every case
    And with only --rule HC-REF005, exports.py is opened once, the plan value is "1", and the JSON report contains exactly one error at exports.py with rule HC-REF005 and message "the package initializer requires one literal export list in __all__"
    And with either explicit exclusion or with only --rule HC-R003, exports.py is never opened, the plan value is "0", and the JSON report has diagnostics []

  # hd: python/honest-check/honest-check-command.hd::_run_command
  Scenario: _run_command executes the prepared stderr write for failed declaration admission
    Given an isolated project with broken.py containing b"p = chain(links=[])\nbroken =\n" and no file named "missing declarations/./absent.hd"
    And argv: list<str> is ["broken.py", "--declaration", "missing declarations/./absent.hd", "--rule", "HC-SYN"], separately with and without appended "--report"
    And each argv is used separately with recipient: CliRecipient set to "direct", "python" and "shell"
    When _run_command is called
    Then every call returns a CliTerminalPlan normally and leaves stdout empty
    And the direct plan has value {"problem": "the --declaration path missing declarations/./absent.hd names no file", "remedy": "correct the --declaration path, or fix the declaration so honest-design can parse it"}, stderr_lines [], and exceptions [], with empty stderr
    And the admission message is exactly "the --declaration path missing declarations/./absent.hd names no file — correct the --declaration path, or fix the declaration so honest-design can parse it"
    And the Python plan has absent value, stderr_lines [], and exactly one HonestCheckError whose args is the one-element tuple containing the admission message and which has no parse_failure attribute, with empty stderr
    And the shell plan has absent value, stderr_lines containing just the admission message, and exactly one SystemExit whose code has type int and equals 2
    And the shell call writes exactly the admission message followed by one newline to stderr
    # Source review verifies that failed admission precludes source analysis, each fresh parse schedules
    # successors only from ready, and only ordinary completion can write a report.

  # hd: python/honest-check/honest-check-command.hd::cli_terminal_policy
  Scenario: cli_terminal_policy prepares completed codes for each recipient
    Given result: ExitCode is "0" or "1", each paired separately with recipient: CliRecipient "direct", "python" and "shell"
    When cli_terminal_policy is called
    Then every call returns normally with stderr_lines [] and exceptions [] and leaves stdout and stderr empty
    And value is the input string for direct and Python and exactly int 0 or int 1 respectively for shell

  # hd: python/honest-check/honest-check-command.hd::cli_terminal_policy
  Scenario: cli_terminal_policy prepares a declaration admission fault for each recipient
    Given result: CliAdmissionFault is {"problem": "the --declaration path missing declarations/./absent.hd names no file", "remedy": "correct the --declaration path, or fix the declaration so honest-design can parse it"}
    And recipient: CliRecipient is "direct", "python" or "shell" in separate calls
    When cli_terminal_policy is called
    Then every call returns normally and leaves stdout and stderr empty
    And the admission message is exactly "the --declaration path missing declarations/./absent.hd names no file — correct the --declaration path, or fix the declaration so honest-design can parse it"
    And the direct plan has the input fault as value by identity, stderr_lines [], and exceptions []
    And the Python plan has absent value, stderr_lines [], and exactly one HonestCheckError whose args is the one-element tuple containing the admission message and which has no parse_failure attribute
    And the shell plan has absent value, stderr_lines containing just the admission message without a newline, and exactly one SystemExit whose code has type int and equals 2

  # hd: python/honest-check/honest-check-command.hd::cli_terminal_policy
  Scenario: cli_terminal_policy prepares the original no-tree failure for each recipient
    Given result: ParseFailure is the original envelope from parse(b"broken =\n", "zzz")
    And its err has code "unknown_grammar", category "server", detail {"language": "zzz"}, and message "no grammar named 'zzz'; honest-parse carries css, elixir, go, hd, html, javascript, jinja, php, python, ruby"
    And recipient: CliRecipient is "direct", "python" or "shell" in separate calls
    When cli_terminal_policy is called
    Then every call returns normally and leaves stdout and stderr empty
    And the direct plan has value CliParseDisposition with message equal to the provider message and parse_failure identical to the original envelope, stderr_lines [], and exceptions []
    And the Python plan has absent value, stderr_lines [], and exactly one HonestCheckError whose args is the one-element tuple containing the provider message and whose parse_failure is the original envelope by identity
    And the shell plan has absent value, stderr_lines containing just the provider message without a newline, and exactly one SystemExit whose code has type int and equals 2
    And the original envelope retains its exact code, category, detail and message after every call

  # hd: python/honest-check/honest-check-command.hd::write_cli_error
  Scenario: write_cli_error writes one prepared message and one newline
    Given text: str is "the --declaration path missing declarations/./absent.hd names no file — correct the --declaration path, or fix the declaration so honest-design can parse it" or "no grammar named 'zzz'; honest-parse carries css, elixir, go, hd, html, javascript, jinja, php, python, ruby" in separate calls
    When write_cli_error is called
    Then each call returns true, leaves stdout empty and writes exactly text followed by one newline to stderr

  # --- The CLI door -------------------------------------------------------------

  # hd: python/honest-check/honest-check-command.hd::main
  Scenario: main
    Given argv: list<str> omits the program name and selects a directory to check
    When main is called
    Then it returns the Python string "0" for a clean completed run, such as a directory containing only clean.py with a choose(flag) function that returns 1.
    And it returns the Python string "1" for a completed run with a surviving error, such as a directory containing only bad.py with a choose(flag) function that returns 1 under an if flag branch and otherwise returns 0.
    And passing --declaration with a nonexistent nope.hd path for the clean directory raises HonestCheckError without writing output.

  # hd: python/honest-check/honest-check-command.hd::cli_parse_disposition
  Scenario: cli_parse_disposition preserves the parser message and failure
    Given parse_failure: ParseFailure is the original unknown_grammar envelope from parse(b"broken =\n", "zzz")
    When cli_parse_disposition is called
    Then it returns CliParseDisposition with the parser fault message and parse_failure identical to the input envelope, preserving code, message, category and detail.
    And it performs no reporting, raising or process exit.

  # hd: python/honest-check/honest-check-command.hd::entry_point
  Scenario: entry_point reports declaration admission failure through the shell in either mode
    Given argv: list<str> passes "missing declarations/./absent.hd" as the exact --declaration argument for a file that does not exist, in separate cases with and without --report
    When the honest-check console entry and python -m honest_check.cli each invoke entry_point with those arguments
    Then each process writes exactly "the --declaration path missing declarations/./absent.hd names no file — correct the --declaration path, or fix the declaration so honest-design can parse it" followed by one newline to stderr, leaves stdout empty and exits with status 2 in both modes
    And a direct call to run_check with the same arguments returns a Fault before source analysis, report preparation or report writing
    And the Fault has exactly the problem "the --declaration path missing declarations/./absent.hd names no file" and the remedy "correct the --declaration path, or fix the declaration so honest-design can parse it"
    And a direct call to main with the same arguments raises HonestCheckError whose str(error) is exactly the diagnostic text
    And error.args is the one-element tuple containing that exact message and error has no parse_failure attribute
    And both direct calls leave stdout and stderr empty
    Given the module's in-process launch uses process argv ["--declaration", "--declaration", "missing declarations/./absent.hd"] in regular mode and appends "--report" in report mode
    When honest_check.cli executes as __main__ in the current process with the first "--declaration" preserved as argv[0]
    Then each launch raises SystemExit with type(code) exactly int and code equal to 2
    And each launch leaves stdout empty and writes the same exact diagnostic followed by one newline to stderr

  # hd: python/honest-check/honest-check-command.hd::entry_point
  Scenario: entry_point returns exact integer status for completed shell calls
    Given process argv is ["--declaration", "--format", "json", path] with path selecting a standalone Python file, in separate calls for clean.py containing `b"def choose(flag):\n    return 1\n"` and bad.py containing `b"def choose(flag):\n    if flag:\n        return 1\n    return 0\n"`
    And each file is in an isolated project with no local configuration or declaration and the arguments omit --report
    When entry_point is called
    Then it drops argv[0] and returns exactly int 0 for clean.py and exactly int 1 for bad.py, completing both calls without raising
    And each call writes a JSON report to stdout with zero errors for clean.py and one HC-P001 error for bad.py, and leaves stderr empty
    And the installed honest-check console script and python -m honest_check.cli, each launched with the same arguments after argv[0], exit with status 0 for clean.py and status 1 for bad.py

  # hd: python/honest-check/honest-check-command.hd::main
  Scenario: main returns zero when report mode completes with errors
    Given argv: list<str> includes --report and analysis completes with at least one surviving error
    When main is called
    Then the completed report is written to stdout and main returns exit code 0

  # --- The cross-module seam rules (HC-REF006, HC-REF007) -----------------------

  # spec: HC-REF006, HC-REF007 and HC-REF012
  # hd: python/honest-check/honest-check.hd::_is_world
  Scenario: _is_world identifies recognized world and resource targets
    Given target: str is "DOM", "HTTP", "file", "env:POOL_SIZE", "honest-persist", or ""
    When _is_world is called
    Then it returns true for the four world or resource targets and false for "honest-persist" and the empty target

  # spec: HC-REF006, HC-REF007 and HC-REF012
  # hd: python/honest-check/honest-check.hd::_bare_seam
  Scenario: _bare_seam keeps only a standalone bare module target
    Given caller: str is "save" and effect: SideEffect is a parsed writes effect without module or door information
    And the target is "", "file", "env:POOL_SIZE", "not a module", or "honest-persist"
    When _bare_seam is called
    Then it returns an empty list for the first four targets
    And for "honest-persist" it returns one Seam with caller "save", module "honest-persist", an empty door, and direction writes

  # spec: HC-REF006, HC-REF007 and HC-REF012
  # hd: python/honest-check/honest-check.hd::_seam_of
  Scenario: _seam_of preserves a qualified seam and skips an empty target
    Given caller: str is "save" and effect: SideEffect is a parsed reads_writes effect targeting "honest-persist.open", the bare module "honest-persist", or ""
    When _seam_of is called
    Then the qualified effect returns one Seam with caller "save", module "honest-persist", door "open" and direction reads_writes
    And the bare module returns the same record with an empty door, and the empty target returns an empty list

  # hd: python/honest-check/honest-check.hd::declared_seams
  Scenario: declared_seams
    Given module: Declaration is parsed without semantic validation and its first function "save" declares targets "", "DOM", and "honest-persist" in that order, and its second function "load" declares targets "env:POOL_SIZE" and "honest-parse.parse_source" in that order
    And "save" declares writes for the bare module and "load" declares reads for the qualified seam
    When declared_seams is called
    Then it returns, in order, one Seam for caller "save", module "honest-persist", empty door and direction writes, and one Seam for caller "load", module "honest-parse", door "parse_source" and direction reads
    And it returns an empty list when the module has only empty or world targets
    And it opens no file and does not certify side-effect validity

  # hd: python/honest-check/honest-check.hd::check_hc_ref006
  Scenario: check_hc_ref006
    Given module: Declaration and declarations: dict<str, Declaration> and path: str
    When check_hc_ref006 is called
    Then it invokes declared_seams and, for each seam, skips a seam whose door is the empty string (that bare-module case is HC-REF008's) and a seam whose named module is not a key in declarations (not assumed absent, because a gate whose answer changes with how it was invoked is not a gate); for a seam whose named module is present but declares no function of the seam's door name it emits one HC-REF006 error naming the caller, the module and the door; path stamps each diagnostic's source_location; it reads nothing, returns one Diagnostic per dead seam at error severity, and raises nothing

  # hd: python/honest-check/honest-check.hd::check_hc_ref007
  Scenario: check_hc_ref007
    Given module: Declaration and declarations: dict<str, Declaration> and path: str
    When check_hc_ref007 is called
    Then it invokes declared_seams and applies the same two skips as HC-REF006 (door the empty string, named module not in declarations); for a seam whose named module declares a function of the door name but whose role is not boundary_in it emits one HC-REF007 error naming the caller, the module, the door and the role the module gave that door; path stamps each diagnostic's source_location; it reads nothing, returns one Diagnostic per such seam at error severity, and raises nothing

  # hd: python/honest-check/honest-check.hd::run_seam_rules
  Scenario: run_seam_rules
    Given declarations: dict<str, Declaration> and paths: dict<str, str> and manifest_deps: dict<str, list<str>> and in_scope: list<str>
    When run_seam_rules is called
    Then for each module named in in_scope (or every loaded module when in_scope is empty) it returns that module's HC-REF006 side-effect, HC-REF007 side-effect, pure-call and HC-REF012 findings in that order. It resolves against the complete declarations map and passes check_ref012 four required arguments in order: the resolved set from distribution_dependencies, including an empty set, the full manifest list (empty when absent), the loaded workspace names and the owner path. It returns the flat diagnostics and performs no I/O.

  # hd: python/honest-check/honest-check.hd::run_seam_rules
  Scenario: run_seam_rules checks scoped pure calls alongside I/O seams
    Given declarations: dict<str, Declaration> includes an in-scope caller with one pure call to a valid target, one pure call to a known target that fails the pure-role requirement, and an I/O seam to a missing door
    And all target modules are outside the reporting scope and present in declarations
    And paths: dict<str, str> gives the declaration paths, manifest_deps: dict<str, list<str>> names both pure-call targets' modules as dependencies of the caller, and in_scope: list<str> names only the caller
    When run_seam_rules is called
    Then it reports HC-REF007 for the invalid pure target and HC-REF012 for that dependency
    And it reports no HC-REF012 for the dependency with a resolved pure call
    And it reports HC-REF006 for the I/O seam to the missing door

  # hd: python/honest-check/honest-check.hd::run_seam_rules
  Scenario: run_seam_rules uses an out-of-scope caller sibling and target sibling for coverage
    Given declarations loads app, worker, data and door, app and data have no coupling, door.open is boundary_in, paths is {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd", "data": "packages/data/data.hd", "door": "packages/data/door.hd"}, and manifest_deps is {"app": ["data"]}, worker.load declares side_effect reads "door.open", and in_scope=["app"]
    When run_seam_rules is called
    Then it returns []

  # hd: python/honest-check/honest-check.hd::run_seam_rules
  Scenario: run_seam_rules reports missing coverage at the owner and invalid landings at their callers
    Given declarations loads app, worker, data and door, app and data have no coupling, door.open is boundary_in, paths is {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd", "data": "packages/data/data.hd", "door": "packages/data/door.hd"}, and manifest_deps is {"app": ["data"]}, and worker.load declares reads "door.missing" and reads "door.interior", where door.missing is absent and door.interior is a plain fn. Run independently with in_scope=["app"], ["worker"], and []
    When run_seam_rules is called
    Then it returns ordered (rule_id, severity, source_location) triples. For ["app"] it returns only ("HC-REF012", "error", "packages/app/app.hd") naming "data". For ["worker"] it returns ("HC-REF006", "error", "packages/app/worker.hd") naming "load" and "door.missing", followed by ("HC-REF007", "error", "packages/app/worker.hd") naming "load" and "door.interior". For [] with declarations in app, worker, data, door insertion order it returns the owner finding followed by those two worker findings

  # hd: python/honest-check/honest-check.hd::run_seam_rules
  Scenario: run_seam_rules passes empty evidence for invalid seams on the manifest owner
    Given declarations loads app, worker, data and door, worker and data have no coupling, door.open is boundary_in, paths is {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd", "data": "packages/data/data.hd", "door": "packages/data/door.hd"}, and manifest_deps is {"app": ["data"]}, in_scope=["app"], and app.load in independent cases declares reads "data", "ghost.open", "data.missing", or "data.interior". ghost is unloaded, data.missing is absent, and data.interior is a plain fn
    When run_seam_rules is called
    Then the ordered rule IDs are [HC-REF012], [HC-REF012], [HC-REF006, HC-REF012], and [HC-REF007, HC-REF012] respectively. Every finding is an error at "packages/app/app.hd" and each HC-REF012 names "data"

  # hd: python/honest-check/honest-check.hd::run_seam_rules
  Scenario: run_seam_rules accepts a resolved pure call as dependency evidence
    Given declarations loads app and utils, app.read calls "utils.answer", and utils.answer is a published side-effect-free plain fn. Neither declaration names an I/O seam. paths={"app": "packages/app/app.hd", "utils": "packages/utils/utils.hd"}, manifest_deps={"app": ["utils"]}, and in_scope=["app"]
    When run_seam_rules is called
    Then it returns []

  # hd: python/honest-check/honest-check.hd::run_seam_rules
  Scenario: run_seam_rules errors on a dependency with neither a seam nor a pure call
    Given declarations loads app and utils in "packages/app/app.hd" and "packages/utils/utils.hd" respectively, app declares no seam or pure_call, manifest_deps={"app": ["external", "utils"]}, and in_scope=["app"]
    When run_seam_rules is called
    Then it returns exactly one HC-REF012 error naming "utils" at "packages/app/app.hd" with wording identifying a resolved side-effect seam or resolved pure_call as coverage

  # hd: python/honest-check/honest-check.hd::run_seam_rules
  Scenario: run_seam_rules errors on a dependency whose only pure call is non-callable
    Given declarations loads app and utils in "packages/app/app.hd" and "packages/utils/utils.hd" respectively, app.read calls "utils.answer" and has no I/O seam, manifest_deps={"app": ["utils"]}, and in_scope=["app"]. Independently use an absent utils.answer, a published plain fn with side effects, a boundary_in, and an unpublished side-effect-free plain fn
    When run_seam_rules is called
    Then it returns exactly two errors at "packages/app/app.hd" in each case. First comes HC-REF006 for the absent target or HC-REF007 for the other cases, naming "utils.answer". Second comes HC-REF012 naming "utils"

  # hd: python/honest-check/honest-check.hd::run_seam_rules
  Scenario: run_seam_rules needs no honest-parse deferral once honest-parse publishes its pure functions
    Given checklike models honest-check and parselike models honest-parse. checklike.check calls "parselike.node_text" and declares no I/O seam. parselike.node_text is a side-effect-free plain fn published by entry "import parselike" -> node_text. paths={"checklike": "packages/checklike/checklike.hd", "parselike": "packages/parselike/parselike.hd"}, manifest_deps={"checklike": ["parselike"]}, and in_scope=["checklike"]
    When run_seam_rules is called
    Then it returns []. With the publication entry removed, it returns exactly HC-REF007 followed by HC-REF012, both errors at "packages/checklike/checklike.hd", naming "parselike.node_text" and "parselike" respectively

  # hd: python/honest-check/honest-check.hd::resolve_pure_calls
  Scenario: resolve_pure_calls preserves resolved occurrences in declaration order
    Given module: Declaration has a reader declaring "utils.answer", "utils.other" and "utils.answer" in that order followed by a function without pure_calls, and declarations: dict<str, Declaration> includes the boundaryless utils module whose answer and other functions are plain fn with no side effects, each published as a pure way in through an explicit entry or export
    When resolve_pure_calls is called
    Then it returns the three occurrences in order with the reader as caller, utils as module, and status resolved

  # hd: python/honest-check/honest-check.hd::resolve_pure_calls
  Scenario: resolve_pure_calls returns unresolved for malformed targets
    Given module: Declaration contains a function declaring the unqualified pure_call target "answer", and declarations: dict<str, Declaration> holds the loaded declarations
    When resolve_pure_calls is called
    Then it returns one resolution with the authored target "answer", an empty module name and status unresolved

  # hd: python/honest-check/honest-check.hd::resolve_pure_calls
  Scenario: resolve_pure_calls returns unresolved for missing targets
    Given module: Declaration named consumer contains a function declaring "absent.answer", "utils.unknown" and "consumer.answer", and declarations: dict<str, Declaration> contains utils with no function named unknown and consumer with answer but no module named absent
    When resolve_pure_calls is called
    Then it returns unresolved for all three occurrences in annotation order, preserving each authored target and parsed module name

  # hd: python/honest-check/honest-check.hd::resolve_pure_calls
  Scenario: resolve_pure_calls returns invalid_role for impure targets
    Given module: Declaration contains a function declaring separate pure calls to a known boundary role, a plain fn declaring a side effect, and a side-effect-free plain fn in a module with a boundary, and declarations: dict<str, Declaration> includes those target modules and functions
    When resolve_pure_calls is called
    Then it returns invalid_role for each occurrence in annotation order

  # hd: python/honest-check/honest-check.hd::pure_call_findings
  Scenario: pure_call_findings reports ordered errors at the caller declaration path
    Given calls: list<PureCallResolution> contains an invalid_role occurrence by caller "load" for "world.read", a resolved occurrence, and an unresolved occurrence by caller "build" for "absent.answer", and path: str is "consumer.hd"
    When pure_call_findings is called
    Then it returns two errors at "consumer.hd" in order, first HC-REF007 naming "load" and "world.read", then HC-REF006 naming "build" and "absent.answer"

  # hd: python/honest-check/honest-check.hd::check_seams
  Scenario: check_seams
    Given declarations: dict<str, Declaration> and paths: dict<str, str> and manifest_deps: dict<str, list<str>> and in_scope: list<str>
    When check_seams is called
    Then it is the single door the honest-pre-commit dogfood gate reaches into the cross-module seam checks: it hands its four inputs straight to run_seam_rules and returns the combined diagnostic list, holding no resolution logic itself; the declarations arrive already parsed, so it opens no file; it returns the flat list of every HC-REF006, HC-REF007 and HC-REF012 Diagnostic over the in-scope modules (resolved against every declaration) and raises nothing

  # hd: python/honest-check/honest-check.hd::distribution_dependencies
  Scenario: distribution_dependencies includes only resolved calls from the caller distribution
    Given module_name is "app" and declarations loads app, worker, outsider, utils, math, world and external. Their registered paths are packages/app/app.hd, packages/app/worker.hd, packages/other/outsider.hd, packages/utils/utils.hd, packages/math/math.hd, packages/world/world.hd and packages/external/external.hd respectively. No declaration supplies an I/O seam. app.read calls "utils.answer", worker.read calls "math.answer", "missing.answer" and "world.answer", and outsider.read calls "external.answer". utils.answer, math.answer and external.answer are side-effect-free plain fn functions published by entries. world.answer is boundary_in and missing is unloaded. calls_by_module contains the corresponding resolved, unresolved and invalid_role occurrences
    When distribution_dependencies is called
    Then the exact covered set is {"utils", "math"}

  # hd: python/honest-check/honest-check.hd::distribution_dependencies
  Scenario: distribution_dependencies credits a caller in the exact registered parent folder
    Given module_name is "app", declarations loads app, worker, data and door, app and data declare no coupling, worker.load declares side_effect reads "door.open", door.open is boundary_in, and calls_by_module is {}, and paths is {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd", "data": "packages/data/data.hd", "door": "packages/data/door.hd"}
    And rerun independently with worker registered at "packages/app/nested/worker.hd" and "elsewhere/app/worker.hd"
    When distribution_dependencies is called
    Then the exact covered set is {"data", "door"} for the original paths and the empty set for each changed worker path

  # hd: python/honest-check/honest-check.hd::distribution_dependencies
  Scenario: distribution_dependencies credits target names in the exact registered parent folder
    Given module_name is "app", declarations loads app, worker, data and door, app and data declare no coupling, worker.load declares side_effect reads "door.open", door.open is boundary_in, and calls_by_module is {}, and paths is {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd", "data": "packages/data/data.hd", "door": "packages/data/door.hd"}
    And rerun independently with data registered at "packages/data/nested/data.hd" and "elsewhere/data/data.hd"
    When distribution_dependencies is called
    Then the exact covered set is {"data", "door"} for the original paths and {"door"} for each changed data path

  # hd: python/honest-check/honest-check.hd::distribution_dependencies
  Scenario: distribution_dependencies excludes callers with unknown registered paths
    Given module_name is "app", declarations loads app, worker, data and door, app and data declare no coupling, worker.load declares side_effect reads "door.open", door.open is boundary_in, and calls_by_module is {}, and paths is {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd", "data": "packages/data/data.hd", "door": "packages/data/door.hd"}
    And independently omit app, set app to "", omit worker, set worker to "", omit both, and set both to "" in paths
    And run a separate control with both original caller registrations: "app" at "packages/app/app.hd" and "worker" at "packages/app/worker.hd"
    When distribution_dependencies is called
    Then the exact covered set is set() in each of the six missing or empty caller path cases and {"data", "door"} with both original caller registrations

  # hd: python/honest-check/honest-check.hd::distribution_dependencies
  Scenario: distribution_dependencies excludes targets with unknown registered paths
    Given module_name is "app", declarations loads app, worker, data and door, app and data declare no coupling, worker.load declares side_effect reads "door.open", door.open is boundary_in, and calls_by_module is {}, and paths is {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd", "data": "packages/data/data.hd", "door": "packages/data/door.hd"}
    And independently omit door, set door to "", omit data, set data to "", omit both, and set both to "" in paths
    When distribution_dependencies is called
    Then the exact covered set is the empty set when door has no path, including when both have no path, and {"door"} when only data has no path

  # hd: python/honest-check/honest-check.hd::distribution_dependencies
  Scenario: distribution_dependencies excludes unloaded names from folder membership
    Given module_name is "app", declarations loads app, worker, data and door, app and data declare no coupling, worker.load declares side_effect reads "door.open", door.open is boundary_in, and calls_by_module is {}, and paths is {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd", "data": "packages/data/data.hd", "door": "packages/data/door.hd"}
    And add "ghost": "packages/data/ghost.hd" to paths, and retain ghost outside declarations
    When distribution_dependencies is called
    Then the exact covered set is {"data", "door"}

  # hd: python/honest-check/honest-check.hd::distribution_dependencies
  Scenario: distribution_dependencies resolves the exact authored seam target before crediting siblings
    Given module_name is "app", declarations loads app, worker, data and door, app and data declare no coupling, worker.load declares side_effect reads "door.open", door.open is boundary_in, and calls_by_module is {}, and paths is {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd", "data": "packages/data/data.hd", "door": "packages/data/door.hd"}
    And add boundary_in data.open and independently replace the authored target with "door.missing", "ghost.open" or "door". For the "door.missing" case, also declare boundary_in data.missing. In a fourth case keep "door.open" and change door.open to a plain fn
    And run a separate control with data.open still declared as boundary_in, the authored target "door.open", and door.open declared as boundary_in
    When distribution_dependencies is called
    Then the exact covered set is set() for "door.missing", "ghost.open", "door", and "door.open" declared as a plain fn. It is {"data", "door"} for the "door.open" boundary_in control

  # hd: python/honest-check/honest-check.hd::distribution_dependencies
  Scenario: distribution_dependencies excludes resolved couplings within the caller folder
    Given module_name is "app", declarations loads app, worker, data and door, app and data declare no coupling, worker.load declares side_effect reads "door.open", door.open is boundary_in, and calls_by_module is {}, and paths is {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd", "data": "packages/data/data.hd", "door": "packages/data/door.hd"}
    When distribution_dependencies is called
    Then the exact covered set is {"data", "door"}
    Given door and data are registered at "packages/app/door.hd" and "packages/app/data.hd"
    When distribution_dependencies is called
    Then the exact covered set is the empty set

  # hd: python/honest-check/honest-check.hd::distribution_dependencies
  Scenario: distribution_dependencies credits a target sibling through a published pure call
    Given module_name is "app", declarations loads app, worker, data and door, app and data declare no coupling, worker.read calls "door.answer", no declaration supplies an I/O seam, and paths is {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd", "data": "packages/data/data.hd", "door": "packages/data/door.hd"}. In independent cases door.answer is a published side-effect-free plain fn, the same fn without publication, a published plain fn with side effects, a boundary_in, or absent with a published pure data.answer in the same folder. calls_by_module contains the corresponding resolution from resolve_pure_calls
    When distribution_dependencies is called
    Then the exact covered set is {"data", "door"} for the published side-effect-free plain fn and the empty set for each other case

  # hd: python/honest-check/honest-check.hd::distribution_dependencies
  Scenario: distribution_dependencies deduplicates repeated seams and pure calls
    Given module_name is "app", declarations loads app, worker, data and door, app and data declare no coupling, worker.load declares side_effect reads "door.open", door.open is boundary_in, and door also publishes side-effect-free plain fn answer, and paths is {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd", "data": "packages/data/data.hd", "door": "packages/data/door.hd"}. worker also declares a second seam to "door.open" and two pure_call occurrences of "door.answer". calls_by_module is keyed by worker and supplies both resolved occurrences
    When distribution_dependencies is called
    Then it returns the set {"data", "door"} with each name present once

  # hd: python/honest-check/honest-check.hd::check_seams
  Scenario: check_seams accepts a resolved pure call as manifest dependency evidence
    Given declarations: dict<str, Declaration> includes a manifest owner and its sibling logical module with a resolved pure call to a boundaryless dependency outside the reporting scope whose target the dependency publishes as a pure way in through an explicit entry or export, paths: dict<str, str> puts the owner and sibling in the same manifest directory, manifest_deps: dict<str, list<str>> lists the dependency for the owner, and in_scope: list<str> names only the owner
    When check_seams is called
    Then it reports no HC-REF012 diagnostic for that dependency even without an I/O seam to it

  # hd: python/honest-check/honest-check.hd::check_seams
  Scenario: check_seams rejects a failed pure call as manifest dependency evidence
    Given declarations: dict<str, Declaration> includes a caller with a pure call to a known target that fails the pure-role requirement and no seam to that dependency, paths: dict<str, str> supplies each declaration path, manifest_deps: dict<str, list<str>> names the dependency for the caller, and in_scope: list<str> includes the caller
    When check_seams is called
    Then it reports HC-REF007 for the invalid target and HC-REF012 for the dependency without valid evidence

  # hd: python/honest-check/honest-check.hd::check_ref012
  Scenario: check_ref012
    Given module: Declaration and manifest_deps: list<str> and workspace_module_names: list<str> and path: str
    When check_ref012 is called
    Then it invokes declared_seams to collect the modules this declaration already names a cross-module seam onto (the module field of each Seam), then for each dependency in manifest_deps it skips one outside workspace_module_names (an external package, no seam to hold it to) and emits one HC-REF012 error for a workspace dependency the declaration names no seam onto, so a packaging import that otherwise lives only in Python is forced onto the record; it reads nothing, opens no file, returns the list<Diagnostic> of HC-REF012 errors (empty when every workspace dependency is already a declared seam), and raises nothing

  # hd: python/honest-check/honest-check.hd::check_ref012
  Scenario: check_ref012 requires explicit empty evidence despite a legacy local seam
    Given the legacy comparison fixture is demo.caller with side_effect reads "honest-parse.parse_source", which covers ["honest-parse"] in the direct check_ref012 scenario
    And the four required inputs in order are module=set(), manifest_deps=["honest-parse"], workspace_module_names=["honest-parse", "honest-type"], and path="demo/demo.hd"
    When check_ref012 is called
    Then it returns exactly one HC-REF012 error at "demo/demo.hd" naming "honest-parse" and identifying a resolved side-effect seam and a resolved pure_call as ways to cover the dependency

  # hd: python/honest-check/honest-check.hd::check_ref012
  Scenario: check_ref012 uses only supplied resolved names in manifest order
    Given the four required inputs in order are module={"covered"}, manifest_deps=["missing_b", "external", "covered", "missing_a"], workspace_module_names=["covered", "missing_a", "missing_b"], and path="packages/app/app.hd"
    When check_ref012 is called
    Then it returns exactly two HC-REF012 errors at "packages/app/app.hd", for "missing_b" then "missing_a"

  # hd: python/honest-check/honest-check.hd::_ref012_one
  Scenario: _ref012_one returns no diagnostic for an external dependency
    Given dependency="external", covered_names=set(), workspace=["data"], path="packages/app/app.hd", and missing_coverage_message="Add coupling evidence."
    When _ref012_one is called
    Then it returns []

  # hd: python/honest-check/honest-check.hd::_ref012_one
  Scenario: _ref012_one returns no diagnostic for a covered workspace dependency
    Given dependency="data", covered_names={"data"}, workspace=["data"], path="packages/app/app.hd", and missing_coverage_message="Add coupling evidence."
    When _ref012_one is called
    Then it returns []

  # hd: python/honest-check/honest-check.hd::_ref012_one
  Scenario: _ref012_one emits one error with the supplied path and wording
    Given dependency="data", covered_names={"other"}, workspace=["data", "other"], path="packages/app/app.hd", and missing_coverage_message="Add coupling evidence."
    When _ref012_one is called
    Then it returns exactly one diagnostic with rule_id="HC-REF012", severity="error", source_location="packages/app/app.hd", context="" and fixable=false. The message names "data" and ends with "Add coupling evidence."

  # hd: python/honest-check/honest-check.hd::_seam_diagnostic
  Scenario: _seam_diagnostic preserves the supplied rule path and message
    Given rule_id="HC-REF007", path="packages/app/worker.hd", and message="worker.load calls data.interior."
    When _seam_diagnostic is called
    Then it returns {"rule_id": "HC-REF007", "severity": "error", "source_location": "packages/app/worker.hd", "message": "worker.load calls data.interior.", "context": "", "fixable": false}

  # hd: python/honest-check/honest-check.hd::choose
  Scenario: choose returns the value selected by either flag
    Given when_true=["data", "door"] and when_false=["worker"]
    When choose is called once with flag=true and once with flag=false, in that order
    Then the results in order are ["data", "door"] and ["worker"]

  # hd: python/honest-check/honest-check.hd::pick
  Scenario: pick calls only the selected thunk for either flag
    Given the true case has when_true returning ["data"] and when_false raising AssertionError("false thunk called")
    And the false case has when_true raising AssertionError("true thunk called") and when_false returning ["worker"]
    When pick is called with flag=true in the true case and flag=false in the false case, in that order
    Then the results in order are ["data"] and ["worker"], with no exception in either call

  # hd: python/honest-check/honest-check.hd::read_or
  Scenario: read_or preserves a present empty value and returns the supplied fallback on a miss
    Given table={"app": [], "worker": ["data"]} and fallback=["door"]
    When read_or is called with key="app" and then with key="missing"
    Then the results in order are [] and ["door"]

  # --- The shared extraction API (exported for honest-test) ---------------------

  # hd: python/honest-check/honest-check.hd::resolve_aliases
  Scenario: resolve_aliases
    Given root: Node and source: bytes
    When resolve_aliases is called
    Then it reads every import statement off the parsed tree and returns the map from each local name an honest-framework import bound to that import's canonical framework name (a direct alias maps v -> vocabulary, a module alias maps ht.* -> honest_type.*); assemble_context calls it to seed each CheckContext's alias map, and nothing outside honest-check imports it; it opens no file, executes none of the code it reads, returns the empty map when nothing framework is imported, and raises nothing

  # hd: python/honest-check/honest-check.hd::resolve_aliases
  Scenario: resolve_aliases returns the exact map for the closed Python module set
    Given root: Node is the Python syntax-tree root parsed from source: bytes
    And source is b"import honest_type as type_api\nimport honest_test as test_api\nimport honest_persist as persist_api\nimport honest_dom as dom_api\nimport honest_page as page_api\nimport honest_format as format_api\nimport honest_check as check_api\nimport honest_design as design_api\nimport honest_parse as parse_api\nimport honest_auth as auth_api\nimport honest_state as state_api\nimport honest_observe as observe_api\nimport honest_components as components_api\nimport honest_compose as compose_api\nimport honest_type\nimport os\n"
    When resolve_aliases is called
    Then it returns exactly {"type_api.*": "honest_type.*", "test_api.*": "honest_test.*", "persist_api.*": "honest_persist.*", "dom_api.*": "honest_dom.*", "page_api.*": "honest_page.*", "format_api.*": "honest_format.*", "check_api.*": "honest_check.*", "design_api.*": "honest_design.*", "parse_api.*": "honest_parse.*", "auth_api.*": "honest_auth.*", "state_api.*": "honest_state.*", "observe_api.*": "honest_observe.*", "components_api.*": "honest_components.*", "compose_api.*": "honest_compose.*", "honest_type.*": "honest_type.*"}
    And it opens no files, executes no imports and raises nothing

  # --- The shared AST helper layer ----------------------------------------------

  # hd: python/honest-check/honest-check.hd::diagnostic
  Scenario: diagnostic
    Given ctx: CheckContext and rule_id: str and severity: str and message: str and node: Node
    When diagnostic is called
    Then it returns one Diagnostic assembled the one way every rule shares: it fills rule_id, severity and message from its arguments, derives source_location as file:line:col from node's byte span within ctx (the path from ctx, the line and column from the span over ctx's source bytes), quotes context verbatim from that line and leaves it the empty string when the finding has no single line to quote, and sets fixable from whether rule_id names a rule in honest-check's conservative auto-fix subset; it reads nothing and raises nothing, since a violation is data, not an exception

  # hd: python/honest-check/honest-check.hd::literal_string
  Scenario: literal_string
    Given node: Node
    When literal_string is called
    Then it returns the Python string a `string` node spells, with its quotes stripped

  # hd: python/honest-check/honest-check.hd::string_members
  Scenario: string_members
    Given ctx: CheckContext and node: Node
    When string_members is called
    Then it returns the string values a set, list or tuple node holds, in source order

  # hd: python/honest-check/honest-check.hd::call_arguments
  Scenario: call_arguments
    Given ctx: CheckContext and call_node: Node
    When call_arguments is called
    Then it returns the positional nodes and the keyword-name-to-value-node map of a call

  # hd: python/honest-check/honest-check.hd::canonical_name
  Scenario: canonical_name
    Given ctx: CheckContext and call_node: Node
    When canonical_name is called
    Then it returns the framework constructor name a call resolves to (a direct constructor-name call, or an aliased one resolved through the import), or NOTHING when the call is not a framework constructor

  # hd: python/honest-check/honest-check.hd::base_types_of
  Scenario: base_types_of
    Given ctx: CheckContext and dictionary_node: Node
    When base_types_of is called
    Then it returns the base-type map of a vocabulary's first argument, each name mapped to a (kind, payload) where kind is 'set' with a frozenset of members or 'predicate' with the recognizer's value node (an opaque recognizer honest-check cannot run), serving HC009

  # hd: python/honest-check/honest-check.hd::predicate_is_risky
  Scenario: predicate_is_risky
    Given value: Node
    When predicate_is_risky is called
    Then it returns true when a predicate's expression holds a node that throws on a non-matching input — a call to bare `int` or `float`, a subscript access, or a `/` or `//` division — because a predicate that throws is a recognizer that rejects by exception (HC009)

  # hd: python/honest-check/honest-check.hd::enclosing_function
  Scenario: enclosing_function
    Given node: Node
    When enclosing_function is called
    Then it returns the nearest enclosing function_definition of the node, climbing parents, or NOTHING at module scope

  # hd: python/honest-check/honest-check.hd::underscore_self_name
  Scenario: underscore_self_name
    Given target: Node
    When underscore_self_name is called
    Then it returns the attribute name of a `self._name` assignment target whose name starts with an underscore, or NOTHING when the target is not that shape (HC-P007)

  # hd: python/honest-check/honest-check.hd::called_name
  Scenario: called_name
    Given ctx: CheckContext and call_node: Node
    When called_name is called
    Then it returns the name a call invokes — a bare identifier, or the final attribute of a dotted call such as window.addEventListener — or NOTHING (HC-P011)

  # spec: HC-P011
  # hd: python/honest-check/honest-check.hd::called_name
  Scenario: called_name returns the final name of a qualified JavaScript call
    Given ctx: CheckContext for JavaScript source and call_node: Node for view.componentDidMount()
    When called_name is called
    Then it returns "componentDidMount"

  # hd: python/honest-check/honest-check.hd::own_body
  Scenario: own_body
    Given fdef: Node
    When own_body is called
    Then it returns the body descendants belonging to the function itself, not descending into a deeper nested def, lambda or decorated def, whose statements are the inner scope's own

  # spec: HC008
  # hd: python/honest-check/honest-check.hd::own_body
  Scenario: own_body includes expression roots and excludes nested JavaScript bodies
    Given fdef: Node is an inline JavaScript arrow with an expression body Math.random(), or a function expression with a block returning process.env and a nested function returning document.cookie
    When own_body is called
    Then the arrow result includes its Math.random() call node itself
    And the block result includes its own return of process.env and excludes the nested return and document.cookie read

  # spec: HC008
  # hd: python/honest-check/honest-check.hd::_descend
  Scenario: _descend retains JavaScript scope nodes without visiting their bodies
    Given node: Node is a JavaScript block containing a direct statement, a nested function declaration with a distinct read in its body, and another direct statement, in that order
    When _descend is called
    Then it returns named descendants in source order including both direct statements and the nested function boundary node
    And it omits the nested function descendants, including its read

  # hd: python/honest-check/honest-check.hd::nonlocal_names
  Scenario: nonlocal_names
    Given statements: list<Node>
    When nonlocal_names is called
    Then it returns the names declared by the `nonlocal` statements directly in a function body

  # hd: python/honest-check/honest-check.hd::decorators_of
  Scenario: decorators_of
    Given ctx: CheckContext and fdef: Node
    When decorators_of is called
    Then it returns the decorator nodes applied to a function — the decorator children of the enclosing decorated_definition — or the empty list for an undecorated function, the boundary signal HC-P002/HC-P004/HC-P005 and the cache signal HC-P006 read

  # hd: python/honest-check/honest-check.hd::decorator_expression
  Scenario: decorator_expression
    Given decorator: Node
    When decorator_expression is called
    Then it returns the expression a decorator applies — the identifier, attribute or call after the `@` — which a parsed decorator always carries as its first named child

  # hd: python/honest-check/honest-check.hd::decorator_target
  Scenario: decorator_target
    Given decorator: Node
    When decorator_target is called
    Then it returns the final name a decorator names — `boundary` from @boundary, `lru_cache` from @functools.lru_cache(maxsize=1) — or NOTHING when it is neither a plain nor a dotted name

  # hd: python/honest-check/honest-check.hd::is_boundary_decorator
  Scenario: is_boundary_decorator
    Given ctx: CheckContext and decorator: Node
    When is_boundary_decorator is called
    Then it returns true when a decorator declares its function a boundary — @boundary (bare or called) or @link(boundary=True)

  # hd: python/honest-check/honest-check.hd::_declared_door
  Scenario: _declared_door reads the selected function's declared role
    Given the two function definition nodes from b"def load():\n    outer = 1\n    def load():\n        inner = 2\n"
    When _declared_door is called on each definition with the context roles below
    Then it returns the listed booleans
    And with context roles `{0: "reader"}`, the outer result is `true` and the inner result is `false`
    And with context roles `{0: "boundary_in"}`, the outer result is `true` and the inner result is `false`
    And with context roles `{0: "boundary_out"}`, the outer result is `true` and the inner result is `false`
    And with context roles `{0: "link"}`, the outer result is `false` and the inner result is `false`
    And with context roles `{1: "reader"}`, the outer result is `false` and the inner result is `false`
    And with context roles `{}`, the outer result is `false` and the inner result is `false`
    And with context roles `{"load": "reader"}`, the outer result is `true` and the inner result is `true`
    And with context roles `{"other": "reader"}`, the outer result is `false` and the inner result is `false`
    And with context roles `{"load": "link"}`, the outer result is `false` and the inner result is `false`

  # hd: python/honest-check/honest-check.hd::in_non_boundary_function
  Scenario: in_non_boundary_function
    Given ctx: CheckContext and node: Node
    When in_non_boundary_function is called
    Then it returns true when a node's nearest enclosing function exists, carries no boundary decorator, and has no door role — the scope HC-P002, HC-P004 and HC-P005 fire in — and false at module scope or inside a boundary function
    And with legacy role evidence it looks up the function name

  # hd: python/honest-check/honest-check.hd::in_non_boundary_function
  Scenario: in_non_boundary_function uses the nearest function start byte for split roles
    Given the parsed bytes b"def load():\n    outer = 1\n    def load():\n        inner = 2\n" and exact roles {0: reader}
    When in_non_boundary_function is called for the two assignment nodes
    Then it returns false for outer and true for inner
    When the same nodes are checked with empty exact roles
    Then it returns true for both

  # hd: python/honest-check/honest-check.hd::is_immutable_value
  Scenario: is_immutable_value
    Given value: Node
    When is_immutable_value is called
    Then it returns true when a module-level binding's right side is provably immutable — a number, a string, a bool, None, a tuple literal, a negated immutable, or a frozenset(...) call — and false for everything else (a list, dict or set literal, a comprehension, and so on)

  # hd: python/honest-check/honest-check.hd::module_mutable_globals
  Scenario: module_mutable_globals
    Given ctx: CheckContext
    When module_mutable_globals is called
    Then it returns the module-level names bound to a mutable (or not provably immutable) value, the globals a read of which makes a link impure; a name bound to an immutable value and an imported or def/class name are not included (HC008)

  # hd: python/honest-check/honest-check.hd::param_names
  Scenario: param_names
    Given param: Node
    When param_names is called
    Then it returns the names a single parameter node binds — a bare identifier, or the name of a typed or defaulted parameter — binding nothing for a splat or other shape

  # hd: python/honest-check/honest-check.hd::link_locals
  Scenario: link_locals
    Given fdef: Node and body: list<Node>
    When link_locals is called
    Then it returns the names local to a link — its parameters plus the names it assigns in its own body — so a read of one of these is not a read of a module global (HC008)

  # hd: python/honest-check/honest-check.hd::is_attribute_suffix
  Scenario: is_attribute_suffix
    Given node: Node
    When is_attribute_suffix is called
    Then it returns true when an identifier is the attribute part of an `x.name` access, because reading config.timeout reads config, not a global called timeout (HC008)

  # hd: python/honest-check/honest-check.hd::is_keyword_name
  Scenario: is_keyword_name
    Given node: Node
    When is_keyword_name is called
    Then it returns true when an identifier is a keyword argument's name — the `k` in f(k=v) — which names a parameter of the callee, not a global read (HC008)

  # hd: python/honest-check/honest-check.hd::watched
  Scenario: watched
    Given target: Node and watch: set<str>
    When watched is called
    Then it returns true when the bare or dotted spelling of a call target or supplied read reference is on the watch list — an exact entry matches by equality and an entry carrying a `*` matches as a glob (a trailing `.*` names any attribute of a module, a trailing `*` is a prefix, a `*` between dots is one segment)
    And a supplied os.environ attribute matches an exact os.environ entry, a supplied __file__ identifier matches __file__, and the unqualified identifier environ does not match os.environ

  # spec: HC008
  # hd: python/honest-check/honest-check.hd::watched
  Scenario: watched resolves static JavaScript member names independent of spacing
    Given target: Node is Math.random, Math . random, Math["random"], or makeMath().random, and watch: set<str> contains only "Math.random"
    When watched is called
    Then it returns true for the first two references and false for the computed member and the call-result receiver

  # hd: python/honest-check/honest-check.hd::watched
  Scenario: watched matches static Ruby methods and Go selectors
    Given target: Node is parsed from a Ruby File.read or IO.read call or a Go os.Open or ioutil.ReadFile selector, with the corresponding spelling on watch: set<str>
    When watched is called
    Then each target matches its own spelling
    And a differently named receiver or operand does not match that spelling
    And a Ruby static receiver spelling containing a namespace separator retains that separator for matching

  # hd: python/honest-check/honest-check.hd::_call_target_watched
  Scenario: _call_target_watched matches only supported static operation heads
    Given ctx: CheckContext and call: Node for each matching static head, using Python os.open, JavaScript fetch and direct new XMLHttpRequest(), Ruby File.read and IO.read, and Go os.Open and ioutil.ReadFile
    And watch: set<str> contains the corresponding static spellings
    When _call_target_watched is called
    Then each listed operation matches
    And a JavaScript computed member or a member on a call result does not match the corresponding static spelling
    And an operation with a different static head and a constructor with a different name do not match the supplied spellings

  # hd: python/honest-check/honest-check.hd::_hc_p004
  Scenario: _hc_p004 reports watched operations in named non-boundary host functions
    Given ctx: CheckContext parses JavaScript named function declarations calling fetch and members of localStorage and sessionStorage or directly constructing XMLHttpRequest
    And Ruby named methods and singleton methods call File.read and IO.read, and Go named functions and methods call os.Open and ioutil.ReadFile
    And each language also has a non-watched call inside a named function and a watched operation outside a named callable
    When _hc_p004 is called
    Then it returns one HC-P004 error at each watched operation in a named non-boundary function
    And neither the non-watched calls nor the operations outside named callables produce HC-P004 errors

  # hd: python/honest-check/honest-check.hd::_hc_p004
  Scenario: _hc_p004 uses the nearest owner and its own boundary evidence
    Given ctx: CheckContext contains a JavaScript named function declaration with a // honest: boundary comment immediately above it, and a separate named function declaration with the comment on its declaration line
    And each contains a watched operation and an unmarked nested named function with another watched operation
    And other cases contain a watched operation in a recognized named JavaScript, Ruby or Go function with a same-name companion declaration role of boundary_in, boundary_out or reader
    And a separate JavaScript function containing a watched operation has the comment separated from its declaration by a blank line
    When _hc_p004 is called
    Then the only HC-P004 errors occur at the watched operations in the unmarked nested functions and in the function separated from its comment by a blank line

  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file reports HC-P004 for named JavaScript Ruby and Go functions
    Given ctx: CheckContext parses a named non-boundary function calling fetch in JavaScript, File.read in Ruby, or os.Open in Go
    And the same operation also appears inside a recognized same-name host function whose companion declaration marks it as a boundary
    When check_per_file is called
    Then its HC-P004 findings contain one error at the watched call in the non-boundary function and none at the call in the declared boundary

  # hd: python/honest-check/honest-check.hd::is_main_guard
  Scenario: is_main_guard
    Given ctx: CheckContext and node: Node
    When is_main_guard is called
    Then it returns true when an `if` node is exactly the script guard `if __name__ == "__main__"` — the one `if` HC-P001 exempts — reading the condition only to recognize this guard; an elif_clause is never the guard and any other `if` fires on the keyword alone

  # hd: python/honest-check/honest-check.hd::within_class_init
  Scenario: within_class_init
    Given ctx: CheckContext and node: Node
    When within_class_init is called
    Then it returns true when a node's nearest enclosing function is an `__init__` that is a method of a class — the scope HC-P007 reads for hidden instance state

  # hd: python/honest-check/honest-check.hd::mutated_names
  Scenario: mutated_names
    Given ctx: CheckContext and statements: list<Node>
    When mutated_names is called
    Then it returns the names an assignment or augmented assignment targets directly in a function body — the left of each `x = ...` or `x += ...` whose target is a plain identifier

  # hd: python/honest-check/honest-check.hd::is_empty_default
  Scenario: is_empty_default
    Given ctx: CheckContext and value: Node
    When is_empty_default is called
    Then it returns true when a parameter's default stands for absence rather than a baked-in value — None, False, a zero number, an empty string, an empty list/dict/tuple literal, or an empty-constructor call — and false for a populated literal or a non-zero number (HC-P015)

  # spec: HC-P015
  # hd: python/honest-check/honest-check.hd::_number_is_zero
  Scenario: _number_is_zero recognizes zero by literal value and syntax
    Given value: Node is the parsed Python expression for each case
    When _number_is_zero is called
    Then it returns true for `0`, `0_0`, `0x0`, `0O_0`, `0B_0`, `0.0`, `0e3`, `0J`, `(-0x0)`, and `((+0.0))`
    And it returns false for `0x1`, `0o7`, `0b10`, `1e-3`, `1j`, `-(1)`, `(+0.5)`, `~0`, `0 + 0`, `zero`, and `make_zero()`
    And it inspects each expression without evaluating it

  # spec: HC-P015
  # hd: python/honest-check/honest-check.hd::is_empty_default
  Scenario: is_empty_default accepts zero spellings and rejects nonzero defaults
    Given ctx: CheckContext is for Python and value: Node is a default expression for 0x0, 0O_0, 0B_0, 0_0, 0.0, 0e3, 0j, (-0), (+0.0), 0x2, -1.5, or 1j
    When is_empty_default is called
    Then the zero spellings including the signed and parenthesized zeros return true, and each nonzero default returns false

  # hd: python/honest-check/honest-check.hd::dotted_target
  Scenario: dotted_target
    Given ctx: CheckContext and call_node: Node
    When dotted_target is called
    Then it returns the dotted name a call invokes — `open`, `os.system`, `requests.get`, `urllib.request.urlopen` — or NOTHING when the target is not a plain or dotted name, such as a call on a call's result (HC008)

  # hd: python/honest-check/honest-check.hd::link_is_impure
  Scenario: link_is_impure
    Given ctx: CheckContext and fdef: Node and watch: set<str> and mutable_globals: set<str>
    When link_is_impure is called
    Then it returns true when a link's own body calls a watched function or reads a module-level mutable global, the body search not descending into a nested def or lambda (HC008)
    And with the corresponding watch entries and no file-local mutable globals, its own body reads of os.environ, sys.argv, sys.version, sys.path, __file__ or __name__ each make the link impure, including sys.argv as the base of sys.argv[0]
    And string text, an attribute suffix alone, a name used only as a write target, and reads confined to a nested def or lambda do not make the link impure

  # spec: HC008
  # hd: python/honest-check/honest-check.hd::link_is_impure
  Scenario: link_is_impure detects watched JavaScript calls and value reads
    Given ctx: CheckContext is for JavaScript, fdef: Node is an inline link callback, watch: set<str> contains "Math.random", "process.env", "process.argv" and "document.cookie", and mutable_globals: set<str> is empty
    And independent callback bodies call Math.random(), read process.env, read process.argv, read document.cookie, assign document.cookie without reading it, read the suffix env through another receiver, contain the string "process.env", or contain a nested callback whose body alone reads process.env
    When link_is_impure is called
    Then it returns true for the direct member call and the three own-body value reads
    And it returns false for the write-only target, unrelated suffix, string and nested callback cases

  # hd: python/honest-check/honest-check.hd::has_decorator
  Scenario: has_decorator
    Given ctx: CheckContext and fdef: Node and name: str
    When has_decorator is called
    Then it returns true when a function carries a decorator whose target is `name`, bare or called — the @link HC008 and HC001 read, or the @orchestrator HC-OR001 and HC-OR003 read

  # hd: python/honest-check/honest-check.hd::local_function_links
  Scenario: local_function_links
    Given ctx: CheckContext
    When local_function_links is called
    Then it returns each function defined in this file mapped to whether it carries a @link decorator, so a chain positional resolving to one of these names is a local link declaration honest-check can read (HC001)

  # hd: python/honest-check/honest-check.hd::canonical_body
  Scenario: canonical_body
    Given fdef: Node
    When canonical_body is called
    Then it returns a function body's structural signature with every literal value blanked — each body node reduced to its grammar type, except an identifier which keeps its name — so two bodies match when they differ only in the constants they name (HC-P014)

  # hd: python/honest-check/honest-check.hd::body_has_call
  Scenario: body_has_call
    Given fdef: Node
    When body_has_call is called
    Then it returns true when a function's own body contains a call, the mark of behaviour worth sharing, because a body with no call carries no logic two functions could collapse into one (HC-P014)

  # hd: python/honest-check/honest-check.hd::body_statement_count
  Scenario: body_statement_count
    Given fdef: Node
    When body_statement_count is called
    Then it returns the count of statements in a function's own body, not descending into nested scopes, the threshold that keeps a two-member group from firing on a trivial shared shape (HC-P014)

  # hd: python/honest-check/honest-check.hd::persist_write_targets
  Scenario: persist_write_targets
    Given ctx: CheckContext
    When persist_write_targets is called
    Then it returns the dotted call targets that resolve to a honest-persist database writer through this file's own imports (HC-ST001)

  # hd: python/honest-check/honest-check.hd::dom_collect_names
  Scenario: dom_collect_names
    Given ctx: CheckContext
    When dom_collect_names is called
    Then it returns the local names this JavaScript file binds to honest-dom's `collect` through its own imports, the empty result when the file imports `collect` from no honest-dom module, which stands HC-ST002 down

  # hd: python/honest-check/honest-check.hd::value_calls_collect
  Scenario: value_calls_collect
    Given value_node: Node and collect_names: any
    When value_calls_collect is called
    Then it returns true when a bound value calls one of the resolved `collect` names anywhere inside it (HC-ST002)

  # hd: python/honest-check/honest-check.hd::longest_shared_run
  Scenario: longest_shared_run
    Given ctx: CheckContext and calls_a: list<str> and calls_b: list<str>
    When longest_shared_run is called
    Then it returns the length of the longest run of consecutive equivalent call names two call sequences share — a contiguous common substring over the two lists found by the standard row-by-row dynamic program — and 0 when they share no adjacent run (HC-OR003)

  # spec: HC-OR003 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::longest_shared_run
  Scenario: longest_shared_run counts only consecutive matches across both sequences
    Given ctx: CheckContext and each pair of calls_a: list<str> and calls_b: list<str> below
    When longest_shared_run is called
    Then it returns 0 for `[]` and `["a"]`, for `["a"]` and `[]`, and for `["a", "b"]` and `["x", "y"]`
    And it returns 1 for `["a"]` and `["a"]`
    And it returns 2 for `["a", "b", "c"]` and `["x", "a", "b"]`, for those two lists in the opposite order, and for `["a", "b", "gap", "c"]` and `["a", "b", "c"]`
    And it returns 3 for `["r", "gap", "r", "r", "s"]` and `["r", "r", "other", "r", "r", "s"]`
    And it counts only consecutive matches, starting a new run after a mismatch

  # hd: python/honest-check/honest-check.hd::link_declares_emits
  Scenario: link_declares_emits
    Given ctx: CheckContext and fdef: Node
    When link_declares_emits is called
    Then it returns true when a function carries a @link decorator that passes an `emits` keyword — the emits vocabulary HC-P017 requires of an HTTP-producing link — read from the decorator call the way is_boundary_decorator reads `boundary`

  # hd: python/honest-check/honest-check.hd::construction_maps
  Scenario: construction_maps
    Given ctx: CheckContext
    When construction_maps is called
    Then it returns each file-local variable bound to a vocabulary(...) or a binding(...) call, mapped to that construction call node; a name bound to anything else, or one honest-check cannot resolve to those two constructors, is not included (HC004, HC005)

  # hd: python/honest-check/honest-check.hd::features_vocabulary
  Scenario: features_vocabulary
    Given ctx: CheckContext
    When features_vocabulary is called
    Then it returns the feature-flag vocabulary this module declares — each flag name mapped to the set of states its FEATURES[flag]["states"] set names — read only from a module-scope FEATURES dict literal (HC-HF001, HC-HF002)
    And both a readable empty FEATURES literal and no readable local FEATURES literal return an empty map

  # hd: python/honest-check/honest-check.hd::feature_state_flag
  Scenario: feature_state_flag
    Given ctx: CheckContext and call_node: Node
    When feature_state_flag is called
    Then it returns the flag a feature_state(state, "flag") call names — its second positional string literal — or NOTHING when the call names fewer than two positionals or a dynamic (non-literal) flag, the call resolved by name through called_name (HC-HF rules)

  # hd: python/honest-check/honest-check.hd::module_dict_literals
  Scenario: module_dict_literals
    Given ctx: CheckContext
    When module_dict_literals is called
    Then it returns each module-scope name bound to a dict literal, mapped to the set of string keys the literal declares; a name bound to anything but a module-scope dict literal is not included (HC-HF002)

  # hd: python/honest-check/honest-check.hd::module_dict_literals
  Scenario: module_dict_literals distinguishes an empty FEATURES literal from an unreadable binding
    Given ctx: CheckContext is for source with FEATURES = {}, no FEATURES binding, or FEATURES assigned a call result
    When module_dict_literals is called
    Then the returned map contains FEATURES mapped to an empty set for the literal, and contains no FEATURES key in the other cases

  # hd: python/honest-check/honest-check.hd::_value_names
  Scenario: _value_names reads an optional capture base name
    Given ctx: CheckContext resolves maybe imported by from honest_type import maybe to the Honest Type constructor, and node: Node | NOTHING is "Part", maybe("Part"), maybe(dynamic_name), unrelated.maybe("Part"), or NOTHING
    When _value_names is called
    Then it returns the singleton set containing "Part" for the literal and its canonical optional form, and an empty set for the dynamic, unrelated qualified or absent case

  # hd: python/honest-check/honest-check.hd::vocabulary_types
  Scenario: vocabulary_types
    Given ctx: CheckContext and vocab_call: Node
    When vocabulary_types is called
    Then it returns the type surface of a vocabulary(...) call — its base-type names, its composed-type names, the base names its composed types require, and the base names its composed types capture — reading the first-argument dictionary through base_types_of (HC004, HC005)

  # hd: python/honest-check/honest-check.hd::vocabulary_types
  Scenario: vocabulary_types preserves composed names from positional declarations
    Given ctx: CheckContext and vocab_call: Node for a vocabulary declaring base type "Part" and composed type "Combined" in its second positional argument
    When vocabulary_types is called
    Then it returns base_names containing "Part" and composed_type_names containing "Combined"

  # hd: python/honest-check/honest-check.hd::vocabulary_types
  Scenario: vocabulary_types preserves composed names from keyword declarations
    Given ctx: CheckContext and vocab_call: Node for a vocabulary declaring base type "Part" and composed type "Combined" in its composed_types keyword argument
    When vocabulary_types is called
    Then it returns base_names containing "Part" and composed_type_names containing "Combined"

  # hd: python/honest-check/honest-check.hd::vocabulary_types
  Scenario: vocabulary_types returns empty composed fields when declarations are omitted
    Given ctx: CheckContext and vocab_call: Node for a vocabulary declaring base type "Part" with no composed declarations
    When vocabulary_types is called
    Then it returns base_names containing "Part" and empty composed_type_names and composed

  # hd: python/honest-check/honest-check.hd::vocabulary_types
  Scenario: vocabulary_types preserves the base name inside an optional capture
    Given ctx: CheckContext contains a vocabulary with one composed type named by the literal "Combined" and a second with a dynamic name argument, both capturing maybe("Part") imported from Honest Type, and vocab_call: Node is that vocabulary call
    When vocabulary_types is called
    Then each composed declaration contains "Part" in captures_bases
    And the first declaration carries its own "Combined" literal Node in name_node and the second carries NOTHING

  # hd: python/honest-check/honest-check.hd::binding_keys
  Scenario: binding_keys
    Given ctx: CheckContext and binding_call: Node
    When binding_keys is called
    Then it returns the type names a binding(...) call binds — the keys of its first-argument table (HC004, HC005)

  # hd: python/honest-check/honest-check.hd::vocabulary_binding_pairs
  Scenario: vocabulary_binding_pairs
    Given ctx: CheckContext
    When vocabulary_binding_pairs is called
    Then it returns each (vocabulary calls, binding call) a classify or link pairs by name: a classify(tokens, vocab, bind=b) pairs positional 2 with the `bind` keyword with the one vocab as its vocabulary list, and a link(accepts=v, emits=e, bind=b) pairs by its keywords (HC004, HC005)

  # --- The two rule sub-cores and the suppression pass --------------------------

  # spec: HC008
  # hd: python/honest-check/honest-check.hd::_links
  Scenario: _links selects direct top-level JavaScript link callbacks
    Given ctx: CheckContext contains program-scope const initializers link({}, () => Math.random()) and link({accepts: V}, function () { return process.env; })
    And separate controls use a bare function declaration, lib.link, a referenced callback, a nested wrapper, a nonliteral options expression or literal options with an explicit boundary property
    When _links is called
    Then it returns only the two inline callbacks with statically readable metadata that omits boundary, including the expression and block bodies

  # hd: python/honest-check/honest-check.hd::check_construction
  Scenario: check_construction
    Given ctx: CheckContext
    When check_construction is called
    Then it runs the construction-time rules — HC001, HC003, HC006, HC007, HC011 and the state-machine rules HC-SM01, HC-SM02, HC-SM05 — dispatched by the framework constructor each call site resolves to, reaching the shared vocabulary-and-binding helper layer (canonical_name, call_arguments, string_members, literal_string, base_types_of, vocabulary_types, binding_keys, construction_maps, vocabulary_binding_pairs) and building each finding with diagnostic; the per-rule logic nests here as data, it returns the construction-time findings, and it raises nothing
    And for a recognized non-boundary Python link whose only impurity is reading a name on the Python watch list it returns one HC008 warning for the link
    And a boundary link with the same watched read contributes no HC008 warning

  # spec: HC008
  # hd: python/honest-check/honest-check.hd::check_construction
  Scenario: check_construction anchors JavaScript HC008 warnings to inline callbacks
    Given ctx: CheckContext contains separate program-scope const direct links with static options omitting boundary and inline callbacks, one an arrow expression that calls Math.random() and another a function block that reads process.env
    And other controls are an explicit boundary wrapper with the same watched call, a direct link whose only such read is nested, and a direct link without watched behavior
    When check_construction is called
    Then it returns exactly one HC008 warning anchored to each of the two impure inline callbacks and no HC008 warning for the controls

  # spec: HC008, Honest Check §4.2
  # hd: python/honest-check/honest-check.hd::check_construction
  Scenario: check_construction warns for published JavaScript watch-list calls
    Given ctx: CheckContext is for JavaScript source with a separate program-scope declaration `const name = link({}, () => expression)` for each call below
    And the calls include `fs.readFile()`, `fsp.readFile()`, `fetch()`, `http.request()`, `https.request()`, and `navigator.sendBeacon()`
    And the calls include `localStorage.getItem()`, `sessionStorage.setItem()`, `indexedDB.open()`, and `caches.open()`
    And the calls include `process.stdout.write()`, `process.stderr.write()`, `process.stdin.read()`, `console.log()`, `console.error()`, `console.warn()`, `console.info()`, and `console.debug()`
    And the calls include `pg.query()`, `mongodb.connect()`, `redis.createClient()`, `mysql.createConnection()`, and `sqlite3.open()`
    And the calls include `Math.random()`, `crypto.getRandomValues()`, `crypto.randomUUID()`, `Date.now()`, `performance.now()`, and `process.cwd()`
    When check_construction is called
    Then it returns one HC008 warning anchored to each watched inline callback

  # hd: python/honest-check/honest-check.hd::check_construction
  Scenario: check_construction checks optional capture base names with HC006
    Given ctx: CheckContext contains composed types named "First" and "Second" on different source lines, both capturing maybe("Part") imported from Honest Type, in a vocabulary that either declares "Part" as a base type or omits it
    When check_construction is called
    Then there is no HC006 error for the declared base
    And the missing base produces two HC006 errors naming the unknown captured base "Part", one at the "First" literal name node and one at the "Second" literal name node

  # spec: HC-P003, §5.3
  # hd: python/honest-check/honest-check.hd::_hc_p003
  Scenario: _hc_p003 reports implicit object inheritance when no actual Python base is declared
    Given ctx: CheckContext parses four Python classes with no base list, an empty base list, only metaclass=ABCMeta, and only a keyword dictionary expansion
    When _hc_p003 is called
    Then it returns one HC-P003 error at each class declaration in source order
    And each error identifies the absence of a declared base

  # spec: HC-P003, §5.3
  # hd: python/honest-check/honest-check.hd::_hc_p003
  Scenario: _hc_p003 accepts the four approved direct Python bases
    Given ctx: CheckContext parses separate Python classes directly inheriting TypedDict, Protocol, ABC, and Exception
    And a fifth class directly inherits ABC and supplies metaclass=ABCMeta and a keyword dictionary expansion
    When _hc_p003 is called
    Then it returns no HC-P003 error

  # spec: HC-P003, §5.3
  # hd: python/honest-check/honest-check.hd::_hc_p003
  Scenario: _hc_p003 reports each disallowed direct Python base in source order
    Given ctx: CheckContext parses a Python class with direct bases TypedDict, NamedTuple, and Enum in that order
    And a following class has direct bases ABCMeta and Exception in that order
    When _hc_p003 is called
    Then it returns two HC-P003 errors at the first class declaration naming NamedTuple and Enum in that order
    And it returns one HC-P003 error at the second class declaration naming ABCMeta

  # spec: HC-P003, §5.3
  # hd: python/honest-check/honest-check.hd::_hc_p003
  Scenario: _hc_p003 preserves class-level fallback for disputed and unresolved Python bases
    Given ctx: CheckContext parses four Python classes whose base lists, in source order, are (BaseException), (typing.Protocol), (Protocol, BaseException), and (Protocol, typing.Protocol)
    When _hc_p003 is called
    Then it returns exactly two HC-P003 errors in source order, one anchored to each of the first two class declarations
    And it returns no HC-P003 finding for either class with the approved direct Protocol sibling

  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file
    Given ctx: CheckContext
    When check_per_file is called
    Then it runs the static per-file rules — the HC-P purity rules including HC-P014, the chain and link rules HC009, HC010, HC004 and HC005, the per-file state rules HC-ST001 and HC-ST002, and the HC-HF feature-flag rules — folded over the declaration graph, reaching the shared AST helper layer (the scope, decorator, impurity, state and feature helpers) and building each finding with diagnostic; the per-rule logic nests here as data, it returns the per-file findings, and it raises nothing

  # spec: HC-P003, §5.3
  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file reports a disallowed Python base alongside an approved base
    Given ctx: CheckContext parses a Python class with direct bases Protocol and Enum and metaclass=ABCMeta
    When check_per_file is called
    Then its HC-P003 findings contain exactly one error at the class declaration naming Enum

  # spec: HC-P015
  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file reports only real-valued Python numeric defaults
    Given ctx: CheckContext contains a Python function whose distinct default parameters have values 0x0, 0O_0, 0B_0, 0_0, 0.0, 0e3, 0j, (-0), (+0.0), 0x2, -1.5, and 1j
    When check_per_file is called
    Then it returns one HC-P015 error at each of the last three default parameters and none at the zero defaults

  # spec: HC-P011
  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file reports qualified JavaScript lifecycle calls
    Given ctx: CheckContext contains one JavaScript call to view.componentDidMount(), one to componentDidMount(), and one to view.render()
    When check_per_file is called
    Then each componentDidMount call produces one HC-P011 error at its call location naming the lifecycle hook
    And the message directs the caller to HTMX attributes or server-rendered HTML
    And view.render() produces no HC-P011 finding
    And qualified componentWillUnmount and componentDidUpdate calls in JavaScript and qualified ngOnInit and ngOnDestroy calls in TypeScript each produce the same error naming their own hook

  # spec: HC-P017 and Honest Page template rendering
  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file identifies a declared template response without an emits vocabulary
    Given ctx: CheckContext contains a Python function annotated to return TemplateResponse and it has no declared emits vocabulary
    When check_per_file is called
    Then it returns one HC-P017 error located at the response-producing function

  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file reports an unknown literal flag against an explicitly empty FEATURES vocabulary
    Given ctx: CheckContext contains a module-level FEATURES = {} and calls feature_state(state, "missing") and feature_state(state, dynamic_flag)
    When check_per_file is called
    Then the literal call produces one HC-HF001 error at the call naming "missing", and the nonliteral call produces no HC-HF001 error

  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file skips local feature rules when FEATURES is absent or unreadable
    Given ctx: CheckContext contains feature_state(state, "missing") and either lacks a local FEATURES binding or assigns FEATURES from a nonliteral expression
    When check_per_file is called
    Then it returns no HC-HF001 or HC-HF002 findings from those calls

  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file reports an emitted type neither produced nor accepted without a companion declaration
    Given ctx: CheckContext represents a source link declaring an emitted type absent from both its manifest assignments and its accepted types, with no companion .hd
    When check_per_file is called
    Then its findings include an HC010 warning for the missing type

  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file allows an emitted type produced by a manifest assignment
    Given ctx: CheckContext represents a source link whose only declared emitted type is produced by a manifest assignment
    When check_per_file is called
    Then its findings contain no HC010 warning

  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file allows an emitted type accepted by the link
    Given ctx: CheckContext represents a source link whose only declared emitted type is accepted by that link and is absent from its manifest assignments
    When check_per_file is called
    Then its findings contain no HC010 warning

  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file does not warn on a link with no declared emitted types
    Given ctx: CheckContext represents a source link with no declared emitted types
    When check_per_file is called
    Then its findings contain no HC010 warning

  # hd: python/honest-check/honest-check.hd::check_construction
  Scenario: check_construction leaves HC010 to the per-file rule group
    Given ctx: CheckContext represents a source link declaring an emitted type absent from both its manifest assignments and its accepted types
    When check_construction is called
    Then its findings contain no HC010 warning

  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file allows an explicit binding for a declared base type
    Given ctx: CheckContext for an explicit binding whose key names a base type in the applicable vocabulary
    When check_per_file is called
    Then its findings contain no HC005 warning for that key

  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file allows an explicit binding for a declared composed type
    Given ctx: CheckContext for an explicit binding whose key names a composed type in the applicable vocabulary
    When check_per_file is called
    Then its findings contain no HC005 warning for that key

  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file warns for an unknown explicit binding key
    Given ctx: CheckContext for an explicit binding with one key absent from both the applicable base and composed names
    When check_per_file is called
    Then its findings include one HC005 warning naming that key

  # hd: python/honest-check/honest-check.hd::check_per_file
  Scenario: check_per_file skips automatic binding
    Given ctx: CheckContext for a vocabulary use with automatic binding
    When check_per_file is called
    Then its findings contain no HC005 warning for that use

  # hd: python/honest-check/honest-check.hd::check_construction
  Scenario: check_construction leaves HC005 to the per-file rule group
    Given ctx: CheckContext for a file with a vocabulary and an explicit binding
    When check_construction is called
    Then the construction-time findings contain no HC005 diagnostic

  # spec: Honest Check §7 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_is_directive
  Scenario: _is_directive recognizes the stripped honest prefix
    Given text: str is "  honest: ignore HC-P004", "honest:", "note: honest: ignore HC-P004", or "just a comment"
    When _is_directive is called
    Then it returns true for the first two strings and false for the last two

  # spec: Honest Check §7 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_directive_record
  Scenario: _directive_record extracts recognized rules and reason presence
    Given comment: Node is an actual comment at source line 2 containing "honest: disable HC-P004, HC-P005 HC-P011: a reason: with a colon"
    When _directive_record is called
    Then it returns the same node, line 2, verb disable, exactly the rule set HC-P004, HC-P005 and HC-P011, and has_reason true
    And a recognized directive with an all-whitespace reason has has_reason false
    And an unrecognized verb or empty rule list returns NOTHING

  # spec: Honest Check §7 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_directives
  Scenario: _directives retains the ranges each recognized directive owns
    Given ctx: CheckContext contains a disable of HC-P004 and HC-P005 on line 1, a repeated disable of HC-P004 on line 2, an enable of HC-P004 on line 4, and an ignore of HC-P011 on line 5
    When _directives is called
    Then it returns the four recognized directives in source order
    And the first owns HC-P004 from line 2 through 3 and HC-P005 from line 2 through NOTHING
    And the repeated disable and the enable own no ranges, and the ignore owns HC-P011 only on line 5

  # spec: Honest Check §7 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_diag_line
  Scenario: _diag_line reads the line from the right of a source location
    Given diag: Diagnostic has source_location "drive:folder/demo.py:17:4" or only "demo.py"
    When _diag_line is called
    Then it returns 17 for the location with a line and NOTHING for the file-only location

  # spec: Honest Check §7 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_matches
  Scenario: _matches checks inclusive ranges and excludes policy findings
    Given directive: ScopedSuppression owns HC-P004 from line 2 through 4, and diag: Diagnostic varies by rule and source line
    When _matches is called
    Then HC-P004 matches at lines 2 and 4 but not at lines 1 and 5, and a different rule or a location with no line does not match
    And a diagnostic for HC-SUP001 or HC-SUP002 never matches, even when the directive names that rule and owns its line
    And an enable with no ranges never matches

  # spec: Honest Check §7 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_resolve_one
  Scenario: _resolve_one preserves findings while downgrading matching severity
    Given diag: Diagnostic is an error with rule, location, message, context and fixability, and directives: list<ScopedSuppression> either contains a matching range or does not
    When _resolve_one is called
    Then in the matching case it returns a copy with severity info and all other fields unchanged
    And in the unmatched case it returns the original finding unchanged

  # spec: Honest Check §7 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_suppression_findings
  Scenario: _suppression_findings reports dead and missing reason findings in order
    Given ctx: CheckContext contains a reasoned matching ignore, a blank-reason redundant disable with no owned range, a matching ignore without a reason, and an enable, in that source order
    And directives: list<ScopedSuppression> contains their recognized directives and owned ranges and raw_diagnostics: list<Diagnostic> contains the original findings that match the two ignores
    When _suppression_findings is called
    Then it returns HC-SUP001 followed by HC-SUP002 at the redundant disable and HC-SUP002 at the matching reasonless ignore
    And the reasoned matching ignore and the enable each contribute no policy finding

  # spec: Honest Check §7 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::apply_suppression
  Scenario: apply_suppression closes only the enabled rule in a mixed list
    Given ctx: CheckContext has a top-of-file comment "honest: disable HC-P004, HC-P005 HC-P011: legacy behavior" on line 1 and "honest: enable HC-P004" on line 3
    And raw_diagnostics: list<Diagnostic> contains an error for each listed rule on line 2 and each on line 4
    When apply_suppression is called
    Then all three line 2 findings become info
    And on line 4 HC-P004 keeps error severity while HC-P005 and HC-P011 become info because their ranges never closed
    And it preserves raw finding order and adds no policy finding

  # spec: Honest Check §7 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::apply_suppression
  Scenario: apply_suppression reports redundant disables and blank reasons
    Given ctx: CheckContext has "honest: disable HC-P004: legacy I/O" on line 1 and a second disable for HC-P004 on line 2 whose reason after the colon is only whitespace
    And raw_diagnostics: list<Diagnostic> contains one HC-P004 error on line 3
    When apply_suppression is called
    Then the original disable downgrades the line 3 finding to info
    And the redundant disable does not replace its range or claim its finding
    And the redundant directive adds HC-SUP001 followed by HC-SUP002 at line 2

  # spec: Honest Check §7 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::apply_suppression
  Scenario: apply_suppression ignores unrecognized verbs and preserves policy findings
    Given ctx: CheckContext contains a comment "honest: reverb HC-P004: unrecognized verb" on line 1 and a comment "honest: ignore HC-SUP001, HC-SUP002: attempted suppression" on line 2
    And raw_diagnostics: list<Diagnostic> contains one HC-P004 error on line 1 and the two policy errors HC-SUP001 and HC-SUP002 on line 2
    When apply_suppression is called
    Then all raw findings keep their severity and order
    And reverb neither suppresses nor creates a policy finding
    And the recognized ignore adds one HC-SUP001 for matching no eligible finding

  # hd: python/honest-check/honest-check.hd::apply_suppression
  Scenario: apply_suppression
    Given ctx: CheckContext and raw_diagnostics: list<Diagnostic>
    When apply_suppression is called
    Then it reads the inline and file-level suppression directives off the parse in ctx and applies them to raw_diagnostics: a suppressed finding is downgraded to info rather than dropped, a directive that suppressed nothing is reported as HC-SUP001 (dead directive) and a directive carrying no reason as HC-SUP002, each built with diagnostic; it returns the suppression-resolved diagnostics and raises nothing

  # --- The generalized HC-REF012 cross-module pure dependency (§HC-REF012) -------

  # hd: python/honest-check/honest-check.hd::pure_target_is_callable
  Scenario: pure_target_is_callable
    Given target: str is one qualified "<module>.<function>" pure_call string and declarations: dict<str, Declaration> is every loaded module's parsed .hd keyed by module name
    When pure_target_is_callable is called
    Then it splits target once on the first dot into the target module name and the target function name, reads the target module's Declaration off declarations without constructing one, touches no world and opens no file, and returns the single boolean, true only when the target module name is a key in declarations and that module declares a function of the target name whose role is the plain fn, declares no side effect at all, and is published by the target module as a pure way in through a valid entry or export; it raises nothing

  # hd: python/honest-check/honest-check.hd::pure_target_is_callable
  Scenario: pure_target_is_callable returns true for a published pure fn
    Given target: str is "utils.answer" and declarations: dict<str, Declaration> includes utils, which declares answer as a plain fn with no side effects and publishes it through a valid entry or export
    When pure_target_is_callable is called
    Then it returns true, because the target names a function another module publishes as a pure way in, the same published-pure-function evidence HC-REF007 and the entry checker resolve

  # hd: python/honest-check/honest-check.hd::pure_target_is_callable
  Scenario: pure_target_is_callable returns false for a target the module does not declare
    Given target: str is "utils.absent" and declarations: dict<str, Declaration> includes utils, which declares no function named absent
    When pure_target_is_callable is called
    Then it returns false, because the function does not exist and a missing function is not callable

  # hd: python/honest-check/honest-check.hd::pure_target_is_callable
  Scenario: pure_target_is_callable returns false for a side-effecting target
    Given target: str is "utils.read_file" and declarations: dict<str, Declaration> includes utils, which declares read_file with at least one declared side effect
    When pure_target_is_callable is called
    Then it returns false, because a side-effecting target is a side-effect seam and not a pure dependency, and naming a world-touching call as a pure dependency would hide the I/O it does

  # hd: python/honest-check/honest-check.hd::pure_target_is_callable
  Scenario: pure_target_is_callable returns false for a target whose role is edge
    Given target: str is "utils.edgefn" and declarations: dict<str, Declaration> includes utils, which declares edgefn with the retired edge role
    When pure_target_is_callable is called
    Then it returns false, because the edge role names no new surface and is refused here the way the spec retires it

  # hd: python/honest-check/honest-check.hd::pure_target_is_callable
  Scenario: pure_target_is_callable returns false for an interior unpublished function
    Given target: str is "utils.helper" and declarations: dict<str, Declaration> includes utils, which declares helper as a plain fn with no side effects but exposes it through no entry or export, so no entry reaches it
    When pure_target_is_callable is called
    Then it returns false, because a pure dependency onto an unexported interior function is the same reach into the core HC-REF007 refuses for a seam

  # hd: python/honest-check/honest-check.hd::pure_target_is_callable
  Scenario: pure_target_is_callable returns false for a boundaryless module function with no entry or export
    Given target: str is "utils.helper" and declarations: dict<str, Declaration> includes utils, a module that declares no boundary and names helper as a plain fn with no side effects but reaches it through no entry and no export
    When pure_target_is_callable is called
    Then it returns false, because declaring no boundary does not publish a module's whole surface: a boundaryless library still holds interior helpers an outside module must not reach, so a plain pure fn in a boundaryless library is published and callable only when an explicit entry or export reaches it, and a boundaryless fn with no entry and no export is interior and refused here the same way HC-REF007 refuses a reach into the core

  # hd: python/honest-check/honest-check.hd::pure_target_is_callable
  Scenario: pure_target_is_callable returns false for a malformed target with no module half
    Given target: str is "answer" with no dot and declarations: dict<str, Declaration> holds the loaded declarations
    When pure_target_is_callable is called
    Then it returns false, because a string with no dot has no module half and is not a callable target

  # hd: python/honest-check/honest-check.hd::resolve_pure_calls
  Scenario: resolve_pure_calls returns invalid_role for an edge target
    Given module: Declaration contains a function declaring a pure call to a target whose function exists in a module in view but carries the retired edge role, and declarations: dict<str, Declaration> includes that target module and function
    When resolve_pure_calls is called
    Then it returns invalid_role for the occurrence, because the function exists but is not the plain fn role, so pure_target_is_callable says false and the occurrence provides no dependency evidence

  # hd: python/honest-check/honest-check.hd::resolve_pure_calls
  Scenario: resolve_pure_calls returns invalid_role for an interior unpublished target
    Given module: Declaration contains a function declaring a pure call to a plain side-effect-free fn in a module in view that no entry or export publishes, and declarations: dict<str, Declaration> includes that target module and function
    When resolve_pure_calls is called
    Then it returns invalid_role for the occurrence, because the function exists but is interior and unpublished, so pure_target_is_callable says false and the occurrence provides no dependency evidence

  # --- Parser seam and prepared checking inputs ---------------------------------

  # hd: python/honest-check/honest-check.hd::build_context
  Scenario: build_context preserves Python fallback and a recovered root
    Given source: bytes is UTF-8 Python containing a non-ASCII comment before a valid import and a syntax error after it and path: str has no recognized extension and rule_config: RuleConfig supplies project settings
    When build_context is called
    Then it selects Python and returns a context containing the recovered root, unchanged source bytes and original diagnostic path. The import node still slices the original byte buffer at its parser offsets.
    Given source: bytes is b"answer = 42\n", path: str is "path-host.unregistered" and rule_config: RuleConfig is {}
    When build_context is called
    Then it returns a context with an error-free Python root over the original bytes and the diagnostic path "path-host.unregistered"

  # hd: python/honest-check/honest-check.hd::advance_parse
  Scenario: advance_parse prepares the context for an intact tree
    Given source: bytes is b"answer = 42\n", path: str is "pkg/module.py" and rule_config: RuleConfig is {"HC-OR003": {"min_run": 7}}
    And parsed: ParsedTree is the real parser result for source with grammar "python"
    When advance_parse is called
    Then value is a context with the parser's own root, its error flag is false, and the context preserves the original byte buffer by identity, path and settings
    And ready contains exactly that same context by identity

  # hd: python/honest-check/honest-check.hd::advance_parse
  Scenario: advance_parse prepares the context for a recovered tree
    Given source: bytes is b"broken =\n", path: str is "pkg/module.py" and rule_config: RuleConfig is {"HC-OR003": {"min_run": 7}}
    And parsed: ParsedTree is the real parser result for source with grammar "python"
    When advance_parse is called
    Then value is a context with the parser's own root, its error flag is true, and the context preserves the original byte buffer by identity, path and settings
    And ready contains exactly that same context by identity

  # hd: python/honest-check/honest-check.hd::advance_parse
  Scenario: advance_parse preserves the failure for an explicit unknown grammar
    Given source: bytes is b"broken =\n", path: str is "pkg/module.py" and rule_config: RuleConfig is {"HC-OR003": {"min_run": 7}}
    And parsed: ParseFailure is the real parser result for source with explicit grammar "zzz"
    When advance_parse is called
    Then value is the original envelope by identity, with code "unknown_grammar" and detail {"language": "zzz"}
    And ready is empty and no context is assembled

  # hd: python/honest-check/honest-check.hd::context_from_source
  Scenario: context_from_source assembles a recovered context
    Given source: bytes is b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n' and path: str is "src/exports.unrecognized" and rule_config: RuleConfig is {"HC-OR003": {"min_run": 5}}
    When context_from_source is called
    Then it returns a CheckContext with a recovered Python module root whose has_error is true, the exact source bytes, the original path "src/exports.unrecognized" and rule_config {"HC-OR003": {"min_run": 5}}.
    And the recovered context includes the intact assignment node spanning [8, 43), which slices the original source bytes to b'__all__ = ["read", "write", "read"]'.

  # hd: python/honest-check/honest-check.hd::read_parsed_tree
  Scenario: read_parsed_tree keeps grammar recovery and parser failures distinct
    Given source: bytes and grammar: str
    When read_parsed_tree is called
    Then Calls the published grammar-directed parse door with the complete source bytes and explicit registered grammar name. Returns its original tree, including syntax recovery, or its unchanged failure for an unsupported grammar.

  # hd: python/honest-check/honest-check.hd::assemble_context
  Scenario: assemble_context preserves byte spans on a recovered tree
    Given source: bytes is the normalized Python fixture b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n', root: Node is its recovered parser root with has_error true, path: str is "exports.py" and rule_config: RuleConfig is {}
    When assemble_context is called
    Then it returns CheckContext with the supplied root, exact source bytes and path, and the nodes from that root. The root, assignment, list and ERROR retain their half-open byte spans [0, 53), [8, 43), [18, 43) and [44, 52), respectively.
    And aliases is {} because the fixture has no framework imports. The roles field maps function names to honest-design GrammarRole values and is {} for this source-only input. Declaration-aware consumers receive their declaration separately.
    And rule_config is {"HC-OR003": {"min_run": 3}}. Assembly performs no parsing, I/O or rule evaluation.

  # hd: python/honest-check/honest-check.hd::normalize_exports
  Scenario: normalize_exports separates normalized export-list bytes from binding evidence
    Given export_source: bytes
    When normalize_exports is called
    Then Normalizes CRLF and lone CR to LF in the supplied Python initializer bytes for the literal export-list scan. Keeps the original byte buffer available to the binding scan.

  # hd: python/honest-check/honest-check.hd::export_inputs
  Scenario: export_inputs pairs independently prepared initializer contexts
    Given original: CheckContext | NOTHING is prepared from b'class ReadError(Exception):\r\n    pass\r\n__all__ = ["ReadError"]\r\n' at "pkg/__init__.py" when supplied
    And normalized: CheckContext | NOTHING is independently prepared from the LF-normalized bytes at "exports.py", or from b'__all__ = ["Ghost", 1]\n' at "exports.py" for the invalid-list case
    And invalid_list_location: str | NOTHING is "pkg/__init__.py" for the invalid-list case
    When export_inputs is called with each input tuple
    Then it returns exactly the ExportInputs record for each case below, with each named context equal to the supplied context
    And for arguments `original, normalized, NOTHING`, original is `original`, normalized is `normalized`, and invalid_list_location is `NOTHING`
    And for arguments `NOTHING, normalized, NOTHING`, original is `NOTHING`, normalized is `normalized`, and invalid_list_location is `NOTHING`
    And for arguments `NOTHING, invalid context, "pkg/__init__.py"`, original is `NOTHING`, normalized is `invalid context`, and invalid_list_location is `"pkg/__init__.py"`
    And for arguments `NOTHING, NOTHING, NOTHING`, original is `NOTHING`, normalized is `NOTHING`, and invalid_list_location is `NOTHING`

  # hd: python/honest-check/honest-check.hd::exported_exception_names_from_sources
  Scenario: exported_exception_names_from_sources returns only verified advertised exceptions
    Given sources: list<SourceFile> contains b"class LocalError(Exception): pass\n" at "pkg/errors.py" and exact initializer bytes at "pkg/__init__.py", with raw equal to (b"class DirectError(Exception): pass\r\n" b"from .errors import LocalError as PublicError\r\n" b"class Plain: pass\r\n" b'__all__ = ["DirectError", "PublicError", "Plain"]\r\n')
    And export_source: bytes is supplied separately as b"", b'__all__ = ["Ghost", 1]\r\n', b"__all__ = []\r\n", or raw
    And in a separate row, sources is [] and export_source is exactly b'# comment\rclass DirectError(Exception): pass\r__all__=["DirectError"]\r'
    When exported_exception_names_from_sources is called
    Then it returns exactly set() for each of the omitted, invalid, and literal-empty lists
    And it returns exactly {"DirectError", "PublicError"} for raw
    And it returns exactly set() in the separate row because the authoritative original bytes supply no DirectError binding even though the normalized export list advertises DirectError
    And in an additional row with export_source equal to raw, the same pkg/errors.py record, and two byte-identical pkg/__init__.py records at the same path, it returns exactly {"DirectError", "PublicError"}

  # hd: python/honest-check/honest-check.hd::cross_declaration_from_sources
  Scenario: cross_declaration_from_sources preserves diagnostic source provenance on recovered Python
    Given sources: list<SourceFile> contains b"pass\n" at "pkg/first.py" followed by b"# caf\xc3\xa9\ndef combine(left, right): return left + right\nbroken =\n" at the extensionless "pkg/worker"
    And declaration: Declaration is read from an HD module declaring fn combine : (left: int) -> int
    And export_source: bytes is b'__all__ = ["combine", "Ghost"]\n'
    And rule_ids: list<CrossingRule> is ["HC-REF005"]
    When cross_declaration_from_sources is called
    Then it returns exactly these findings
    And the finding has rule_id `HC-REF005`, severity `error`, source_location `pkg/first.py`, message `the declaration names Ghost, which the code defines nowhere`, context `""`, and fixable `False`
    And the finding has rule_id `HC-REF005`, severity `error`, source_location `pkg/worker:2:1`, message `'combine' is declared with 1 parameters and defined with 2`, context `def combine(left, right): return left + right`, and fixable `False`
    When cross_declaration_from_sources is called with the same inputs and rule_ids equal to ["HC-R003"]
    Then it returns exactly []
    When cross_declaration_from_sources is called with ["HC-REF005"], the same declaration, and export_source equal to b'__all__ = ["Ghost", 1]\r\n', for each source list below
    Then it returns exactly one invalid-list finding with rule_id "HC-REF005", severity "error", message "the package initializer requires one literal export list in __all__", context "", fixable False, and the corresponding source_location
    And for sources `first and worker plus pkg/__init__.py with bytes identical to export_source`, the invalid-list finding has source_location `pkg/__init__.py`
    And for sources `first and worker plus pkg/__init__.py with the same text in LF bytes`, the invalid-list finding has source_location `pkg`
    And for sources `first and worker plus pkg/one/__init__.py and pkg/two/__init__.py, both byte-identical to export_source, in either initializer order`, the invalid-list finding has source_location `pkg`
    And for sources `[]`, the invalid-list finding has source_location `__init__.py`
    And each nonempty source list also returns exactly the arity finding above, while the empty source list returns only the invalid-list finding
    When cross_declaration_from_sources is called with sources equal to [], declaration parsed from b'module demo\n  layer correctness\n', export_source equal to b'', and rule_ids equal to []
    Then it returns exactly []

  # hd: python/honest-check/honest-check.hd::cross_declaration_from_sources
  Scenario: cross_declaration_from_sources verifies a direct exception in a separate CRLF initializer
    Given sources: list<SourceFile> contains only b"def combine(left, right): return left + right\n" at "pkg/worker.py"
    And declaration: Declaration is the parsed HD module demo in layer correctness with the sole card fn combine : (left: int) -> int raises DirectError note "Combines values."
    And the CRLF row uses export_source: bytes equal to b'class DirectError(Exception): pass\r\n__all__ = ["DirectError"]\r\n', passed with both CRLF endings preserved
    And the lone-CR row uses export_source: bytes equal to b'# comment\rclass DirectError(Exception): pass\r__all__=["DirectError"]\r'
    And rule_ids: list<CrossingRule> is ["HC-REF005"]
    When cross_declaration_from_sources is called
    Then in the CRLF row it returns exactly one finding with rule_id "HC-REF005", severity "error", source_location "pkg/worker.py:1:1", message "'combine' is declared with 1 parameters and defined with 2", context "def combine(left, right): return left + right", and fixable False
    And in the lone-CR row it returns exactly these two findings, each once
    And one record has rule_id equal to `HC-REF005`, severity equal to `error`, source_location equal to `pkg/worker.py`, message equal to `the declaration names DirectError, which the code defines nowhere`, context equal to `""`, fixable equal to `False`
    And one record has rule_id equal to `HC-REF005`, severity equal to `error`, source_location equal to `pkg/worker.py:1:1`, message equal to `'combine' is declared with 1 parameters and defined with 2`, context equal to `def combine(left, right): return left + right`, fixable equal to `False`
    And normalization exposes the literal export list in the lone-CR row while the authoritative original bytes supply no DirectError binding

  # hd: python/honest-check/honest-check.hd::cross_declaration_from_sources
  Scenario: cross_declaration_from_sources leaves a re-export unverified with two matching initializer paths
    Given declaration: Declaration is parsed from b'module demo\n  layer correctness\n  fn read : () -> int raises PublicError note "Returns one."\n' and rule_ids: list<CrossingRule> is ["HC-REF005"]
    And export_source: bytes is b'from .errors import LocalError as PublicError\n__all__ = ["PublicError"]\n'
    And sources: list<SourceFile> starts with pkg/worker.py containing b"def read(): return 1\n", includes pkg/one/errors.py and pkg/two/errors.py each containing b"class LocalError(Exception): pass\n", and supplies export_source at either initializer alone or at both pkg/one/__init__.py and pkg/two/__init__.py in either initializer order
    When cross_declaration_from_sources is called
    Then each single-initializer case returns []
    And each two-initializer case returns exactly one finding with rule_id "HC-REF005", severity "error", source_location "pkg/worker.py", message "the declaration names PublicError, which the code defines nowhere", context "", and fixable False

  # hd: python/honest-check/honest-check.hd::cross_parsed_declaration
  Scenario: cross_parsed_declaration uses the defining file for package-wide diagnostics
    Given contexts: list<CheckContext> contains the context for b"pass\n" at "pkg/first.py" first and the context for b"# caf\xc3\xa9\ndef combine(left, right): return left + right\n" at "pkg/worker.py" second
    And declaration: Declaration is read from an HD module declaring fn combine : (left: int) -> int
    And initializer: ExportInputs pairs independently prepared original and normalized contexts from b'__all__ = ["combine", "Ghost"]\n' at "__init__.py" and "exports.py", respectively
    When cross_parsed_declaration is called with contexts, declaration, initializer, and rule_ids: list<CrossingRule> equal to ["HC-REF005"]
    Then it returns exactly these two findings
    And the finding has rule_id `HC-REF005`, severity `error`, source_location `pkg/first.py`, message `the declaration names Ghost, which the code defines nowhere`, context `""`, and fixable `False`
    And the finding has rule_id `HC-REF005`, severity `error`, source_location `pkg/worker.py:2:1`, message `'combine' is declared with 1 parameters and defined with 2`, context `def combine(left, right): return left + right`, and fixable `False`
    When cross_parsed_declaration is called with the same inputs and rule_ids equal to ["HC-R003"]
    Then it returns exactly []

  # hd: python/honest-check/honest-check.hd::cross_parsed_declaration
  Scenario: cross_parsed_declaration reports an invalid list at its resolved location without an original context
    Given contexts: list<CheckContext> contains the context for b"pass\n" at "pkg/first.py" first and the context for b"# caf\xc3\xa9\ndef combine(left, right): return left + right\n" at "pkg/worker.py" second
    And declaration: Declaration is read from an HD module declaring fn combine : (left: int) -> int
    And initializer: ExportInputs has original equal to NOTHING, normalized prepared from b'__all__ = ["Ghost", 1]\n' at "exports.py", and invalid_list_location equal to "pkg/__init__.py"
    And rule_ids: list<CrossingRule> is ["HC-REF005"]
    When cross_parsed_declaration is called
    Then it returns exactly these findings
    And the finding has rule_id `HC-REF005`, severity `error`, source_location `pkg/__init__.py`, message `the package initializer requires one literal export list in __all__`, context `""`, and fixable `False`
    And the finding has rule_id `HC-REF005`, severity `error`, source_location `pkg/worker.py:2:1`, message `'combine' is declared with 1 parameters and defined with 2`, context `def combine(left, right): return left + right`, and fixable `False`

  # Source review covers filtering before parsing, original byte and path pairing,
  # unchanged no-tree envelopes and early return, prepared passes using supplied
  # roots, and CLI reuse of admitted contexts.

  # hd: python/honest-check/honest-check.hd::check_references_from_sources
  Scenario: check_references_from_sources uses recovered eligible routes and raw references
    Given sources contains exactly the following SourceFile records in order
    And the source at "routes.ts" has bytes b'def route_table():\n    return [{"method": "GET", "path": "/items/{id}"}]\nbroken =\n'
    And the source at "pages/item.htm" has bytes b'<a class="card" hx-get="/items/{{item.id}}">Item</a><button hx-post="/items/{{item.id}}" hf-format="bogus">Save</button>\n'
    And the source at "assets/card.css" has bytes b'.card { color: black; }\n'
    And the source at "routes" has bytes b'def route_table(): return [{"method": "POST", "path": "/items/{id}"}]\n'
    And format_vocabulary is {"hf-format": ["currency"]}
    When check_references_from_sources is called with sources and format_vocabulary
    Then it returns exactly these diagnostics in order
    And the next finding has rule_id `HC-REF001`, severity `error`, source_location `pages/item.htm`, message `template action targets POST '/items/{{item.id}}', which no route mounts`, context `""`, and fixable `False`
    And the next finding has rule_id `HC-REF004`, severity `error`, source_location `pages/item.htm`, message `attribute hf-format='bogus' names no member of the declared format vocabulary`, context `""`, and fixable `False`
    And the recovered GET route resolves the GET action and the raw stylesheet resolves the card class
    And code evidence uses the case-sensitive suffixes .py, .js, .mjs, .cjs, .ts, .tsx, .rb, and .go, with Python fallback for routes.ts
    And the extensionless routes file supplies no POST route evidence

  # hd: python/honest-check/honest-check.hd::check_parsed_references
  Scenario: check_parsed_references resolves raw references using recovered route evidence
    Given the supplied Python context inputs are the following in order
    And the context input at "routes.ts" has bytes b'def route_table():\n    return [{"method": "GET", "path": "/items/{id}"}]\nbroken =\n'
    And each context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    And the routes.ts root has has_error true
    And sources contains exactly the following raw SourceFile records in order
    And the source at "pages/item.htm" has bytes b'<a class="card" hx-get="/items/{{item.id}}">Item</a><button hx-post="/items/{{item.id}}" hf-format="bogus">Save</button>\n'
    And the source at "assets/card.css" has bytes b'.card { color: black; }\n'
    And format_vocabulary is {"hf-format": ["currency"]}
    When check_parsed_references is called with sources, contexts, and format_vocabulary
    Then it returns exactly these diagnostics in order
    And the next finding has rule_id `HC-REF001`, severity `error`, source_location `pages/item.htm`, message `template action targets POST '/items/{{item.id}}', which no route mounts`, context `""`, and fixable `False`
    And the next finding has rule_id `HC-REF004`, severity `error`, source_location `pages/item.htm`, message `attribute hf-format='bogus' names no member of the declared format vocabulary`, context `""`, and fixable `False`
    And the recovered GET route resolves the GET action and the raw stylesheet resolves the card class

  # hd: python/honest-check/honest-check.hd::check_parsed_references
  Scenario: check_parsed_references ignores HTML-like text outside templates
    Given sources: list[SourceFile] contains exactly the record at "notes.txt" with bytes b'<div class="ghost"></div>\n' and contexts: list[CheckContext] is [] and format_vocabulary: FormatVocabulary | NOTHING is NOTHING
    When check_parsed_references is called
    Then it returns exactly []
    Given sources: list[SourceFile] contains exactly the record at "notes.html" with bytes b'<div class="ghost"></div>\n' and contexts: list[CheckContext] is [] and format_vocabulary: FormatVocabulary | NOTHING is NOTHING
    When check_parsed_references is called
    Then it returns exactly one diagnostic with rule_id `HC-REF003`, severity `error`, source_location `notes.html`, message `class 'ghost' resolves to no defined rule`, context `""`, and fixable `False`

  # hd: python/honest-check/honest-check.hd::check_parsed_references
  Scenario: check_parsed_references ignores CSS-like text outside stylesheets
    Given sources: list[SourceFile] contains exactly the records below in order and contexts: list[CheckContext] is [] and format_vocabulary: FormatVocabulary | NOTHING is NOTHING
    And the source at "pages/item.htm" has bytes b'<div class="ghost"></div>\n'
    And the source at "assets/ghost.txt" has bytes b'.ghost { color: black; }\n'
    When check_parsed_references is called
    Then it returns exactly one diagnostic with rule_id `HC-REF003`, severity `error`, source_location `pages/item.htm`, message `class 'ghost' resolves to no defined rule`, context `""`, and fixable `False`

  # hd: python/honest-check/honest-check.hd::check_roles_from_sources
  Scenario: check_roles_from_sources reaches a recovered function through a cross-file dispatch table
    Given sources contains exactly the following SourceFile records in order
    And the source at "pkg/entry" has bytes b'def run(kind): return handlers[kind]\n'
    And the source at "pkg/work.py" has bytes b'# caf\xc3\xa9\ndef picked(): pass\ndef stranded(): pass\nhandlers = {"only": picked, "literal": 1}\nunused = {"x": stranded}\nbroken =\n'
    And declaration is read with honest_design.read_hd from "module demo\n  layer correctness\n  fn run : (kind: str) -> int\n"
    When check_roles_from_sources is called with sources and declaration
    Then it returns exactly this diagnostic
    And the finding has rule_id `HC-R001`, severity `error`, source_location `pkg/work.py:3:1`, message `orphan function: no role, not reachable`, context `def stranded(): pass`, and fixable `False`
    And the declaration roots run, which reaches picked through handlers across files
    And role analysis accepts every supplied path, including pkg/entry through Python fallback
    When check_roles_from_sources is called with the same sources and declaration equal to NOTHING
    Then it returns exactly []

  # hd: python/honest-check/honest-check.hd::check_auth_from_sources
  Scenario: check_auth_from_sources uses recovered provider and actor body evidence
    Given sources contains exactly the following SourceFile records in order
    And the source at "svc/provider.ts" has bytes b'register_auth_provider(provider)\nbroken =\n'
    And the source at "svc/links.py" has bytes b'# caf\xc3\xa9\n@link(authorizes=True)\ndef clean(actor): return actor\n@link(authorizes=True)\ndef gated(request): return "actor"\n@link(authorizes=False)\ndef ordinary(request): return request\nbroken =\n'
    And the source at "svc/provider" has bytes b'register_auth_provider(ignored)\n'
    When check_auth_from_sources is called with sources
    Then it returns exactly one diagnostic with rule_id "HC-A002", severity "error", source_location "svc/links.py:5:1", message "actor trusted from request input instead of the boundary", context equal to `def gated(request): return "actor"`, and fixable False
    And provider and link evidence uses the case-sensitive suffixes .py, .js, .mjs, .cjs, .ts, .tsx, .rb, and .go, with Python fallback for svc/provider.ts
    When check_auth_from_sources is called after removing only svc/provider.ts from sources
    Then it returns exactly one diagnostic with rule_id "HC-A001", severity "warning", source_location "svc/links.py:3:1", message "no AuthProvider registered; actor-using operations are unverifiable", context equal to `def clean(actor): return actor`, and fixable False
    And the extensionless svc/provider remains supplied and contributes no provider evidence
    When check_auth_from_sources is called with the original sources and the same svc/links.py bytes except that def gated(request): return "actor" is replaced by def gated(actor): return request
    Then it returns exactly one diagnostic with rule_id "HC-A002", severity "error", source_location "svc/links.py:5:1", message "actor trusted from request input instead of the boundary", context equal to `def gated(actor): return request`, and fixable False

  # hd: python/honest-check/honest-check-command.hd::run_check
  Scenario: run_check reports a recovered syntax error in base mode
    Given argv: list<str> is ["broken.py", "--format", "json", "--severity", "error", "--rule", "HC-SYN"] in an isolated project and is tested with and without an appended --report
    And honest-check.toml contains [check] with adoption = "Declared" and broken.py contains b"p = chain(links=[])\nbroken =\n"
    When run_check is called
    Then stdout contains a JSON report whose diagnostics are exactly [{"file": "broken.py", "line": null, "col": null, "rule": "HC-SYN", "severity": "error", "message": "source does not parse", "context": "", "fixable": false}]
    And summary.errors is 1 and stderr is empty in both cases
    And the returned string is "1" without --report and "0" with --report

  # hd: python/honest-check/honest-check-command.hd::_recognized
  Scenario: _recognized
    Given paths "svc/provider.ts", "svc/view.tsx", "svc/other.php", and "svc/provider"
    When _recognized is called on each path
    Then it returns True for .ts, .tsx, and the registry-known .php
    And it returns False for the extensionless path

  # hd: python/honest-check/honest-check-command.hd::discover_declaration
  Scenario: discover_declaration
    Given path: str
    When discover_declaration is called
    Then in base mode it finds the nearest enclosing honest-*/honest-*.hd for the source path and reads its module through honest-design
    And in the single-HD case it returns absence when no declaration governs the source or its declaration cannot be parsed, leaving the rule pass without declared role evidence

  # hd: python/honest-check/honest-check-command.hd::discover_declaration
  Scenario: discover_declaration keeps split package inputs for definition resolution
    Given the base-mode fixture with literal src/honest_check/boundary.py bytes, both current HD files and the valid pyproject.toml row
    And a second identical row appears in the same TOML array
    When discover_declaration is called on the source path
    Then SplitRoleDiscovery.source_path is "src/honest_check/boundary.py", primary is the parsed honest-check module, siblings includes the parsed command module under "honest-check-command.hd", and metadata retains both rows in order
    When the TOML is absent or invalid in separate calls with the same HD files
    Then discovery still returns split evidence with the same source path and parsed declarations and metadata equal to {}
    When the literal legacy honest-check.hd from the base-mode fixture is the sole HD file
    Then discovery returns the Declaration obtained by parsing that text with honest_design.read_hd
    When neither HD file is present and no enclosing package declaration exists
    Then discovery returns NOTHING

    Given a separate literal package named honest-check with src/boundary.py containing b"def read():\n    try:\n        pass\n    except ValueError:\n        pass\n"
    And honest-check.hd contains b"module honest-check\n  layer correctness\n"
    And the exact bytes of honest-check-command.hd are b'module honest-check-command\n  layer correctness\n  inputs = { "file" : "fixture" }\n  reader fn read : () -> int side_effect reads "file" note "Read the fixture."\n'
    And the exact bytes of the package-root pyproject.toml are b'[[tool.honest-check.role-owners]]\nsource = "src/boundary.py"\ndefinition = "read"\nowner = "honest-check-command.hd::read"\n'
    When discover_declaration is called on src/boundary.py after each separate replacement below, using regular files
    Then source_path is "src/boundary.py" and primary equals the module parsed from honest-check.hd in every case
    And when replacing `honest-check-command.hd` with `b"\xff" or b"module {"`, siblings is `{}` and metadata is `The original TOML object with its one ownership row`
    And when replacing `pyproject.toml` with `b"[" or b"\xff"`, siblings is `{"honest-check-command.hd": the module parsed from the original sibling text}` and metadata is `{}`

  # hd: python/honest-check/honest-check-command.hd::file_check
  Scenario: file_check
    Given the already assembled context for src/honest_check/boundary.py in the base-mode fixture
    And separate calls supply the Declaration parsed from the base-mode fixture's literal legacy honest-check.hd with honest_design.read_hd, the split discovery evidence with the valid row, or NOTHING
    When file_check is called
    Then it pairs the unchanged assembled context with the supplied legacy declaration, split discovery evidence, or NOTHING

  # hd: python/honest-check/honest-check-command.hd::_check_each_file
  Scenario: _check_each_file
    Given files: list<FileCheck>
    When _check_each_file is called
    Then Runs the per-file rules using each prepared context and optional enclosing declaration. A recovered root produces the existing HC-SYN diagnostic before ordinary rules.

    Given separately prepared FileCheck inputs from the literal split package, one with b"    broken =\n" appended to src/boundary.py and one for src/boundary.js containing b"const value = 1;\n"
    When _check_each_file is called on each input separately
    Then the Python input has exactly one HC-SYN/error with message "source does not parse", source_location "src/boundary.py" without line or column, and no HC-P002
    And the JavaScript input uses the primary declaration and has no HC-SYN or HC-P002

  # hd: python/honest-check/honest-check-command.hd::_check_each_file
  Scenario: _check_each_file resolves sibling ownership from exact source definition and card
    Given the already assembled context for the base-mode fixture's literal src/honest_check/boundary.py and its split discovery evidence
    When _check_each_file receives the paired context and evidence with each metadata variant below, inspecting its HC-P002 findings
    Then the existing parse supplies the intact module-level read_format_manifest's start byte and the matched sibling card supplies reader only for the valid row
    And for the metadata variant `Exact source, definition and owner from the base-mode fixture`, HC-P002/error at src/honest_check/boundary.py:2:5 is `Absent`
    And for the metadata variant `Source changed to src/honest_check/./boundary.py`, HC-P002/error at src/honest_check/boundary.py:2:5 is `Present`
    And for the metadata variant `Definition changed to Read_format_manifest`, HC-P002/error at src/honest_check/boundary.py:2:5 is `Present`
    And for the metadata variant `Owner changed to honest-check-command.hd::missing`, HC-P002/error at src/honest_check/boundary.py:2:5 is `Present`
    And for the metadata variant `Valid row duplicated verbatim`, HC-P002/error at src/honest_check/boundary.py:2:5 is `Present`
    And for the metadata variant `No ownership rows`, HC-P002/error at src/honest_check/boundary.py:2:5 is `Present`
    And resolution performs no file reads or reparsing

    Given the literal split package defined in the discovery scenario, with discovery evidence and the Python context prepared before the call for each variant
    When _check_each_file receives the single FileCheck for src/boundary.py
    Then its HC-P002 findings are exactly the errors at the listed locations in order
    And for the variant `Original package or append a second TOML array entry containing only owner = "honest-check-command.hd::other"`, the ordered locations are `None`
    And for the variant `Delete owner from the original row, or append a second row copying the original definition and owner with source = "src/other.py"`, the ordered locations are `src/boundary.py:2:5`
    And for the variant `Append b"\n" followed by a second copy of the original Python bytes`, the ordered locations are `src/boundary.py:2:5 and src/boundary.py:8:5`
    And for the variant `Duplicate the reader card verbatim, or remove just that card`, the ordered locations are `src/boundary.py:2:5`
    And for the variant `Replace the sibling bytes with b"\xff" or b"module {" while retaining the valid claim`, the ordered locations are `src/boundary.py:2:5`
    And the duplicate-card and removed-card cases use the parsed sibling with two and zero matching cards, respectively
    And the unusable-sibling cases supply siblings equal to {} with the original ownership row intact

  # hd: python/honest-check/honest-check-command.hd::_check_each_file
  Scenario: _check_each_file rejects ownership rows with noncanonical package-relative paths
    Given files: list<FileCheck> contains one input prepared from the literal split package in the discovery scenario and its unchanged Python function bytes
    And separate variants use the original path and row, or replace only the row's source with "src//boundary.py", "src/./boundary.py", or "src/../src/boundary.py"
    And on a filesystem that permits backslashes in filenames, another variant uses the real file named `bad\name.py` inside src and sets the row's source to the exact discovered package-relative path containing that literal backslash
    And two further variants each use a fresh literal honest-check package with the same declarations and Python function bytes, and a single ownership row with definition = "read" and owner = "honest-check-command.hd::read"
    And the regular-file control writes the Python bytes to "src/bound.py" and sets the row's source to "src/bound.py"
    And the symlink variant writes the same Python bytes to "src/bound", creates "src/bound.py" as a real symbolic link to "bound", and sets the row's source to "src/bound"
    And both variants build the Python context from the bytes read through "src/bound.py" with that supplied path and an empty rule config, and use real discovery on "src/bound.py" to prepare the FileCheck
    And discovery reports source_path "src/bound.py" for the control and "src/bound" for the symlink, each exactly matching the corresponding ownership row
    And the inverse-symlink variant uses a fresh literal honest-check package with the same declarations and exact Python fixture bytes at "src/bound.py", creates "src/bound.ts" as a real symbolic link to "bound.py", and uses a single ownership row with source = "src/bound.py", definition = "read", and owner = "honest-check-command.hd::read"
    And it reads the bytes through "src/bound.ts", prepares the context with Python fallback, the supplied path "src/bound.ts", and an empty rule config, and pairs it with real discovery on "src/bound.ts", which reports source_path "src/bound.py"
    When _check_each_file is called
    Then the original case returns no HC-P002 findings
    And each row with an empty, dot, or parent segment returns exactly one HC-P002 error at src/boundary.py:2:5
    And the backslash variant returns exactly one HC-P002 error at `src/bad\name.py:2:5` even though its row's source equals the discovery path
    And the regular-file control grants the reader role and returns no HC-P002 findings
    And the symlink variant grants no reader role and returns exactly one HC-P002 error at src/bound.py:2:5 because its resolved source path has no .py suffix
    And the inverse-symlink variant uses the primary declaration rules and returns exactly one HC-P002 error at src/bound.ts:2:5

  # hd: python/honest-check/honest-check-command.hd::_whole_program
  Scenario: _whole_program
    Given raw project sources, their existing per-file contexts, and an optional format_vocabulary
    When _whole_program is called
    Then reference, role, and auth code evidence comes from contexts with the case-sensitive suffixes .py, .js, .mjs, .cjs, .ts, .tsx, .rb, and .go, in discovery order
    And discovered .ts and .tsx contexts use Python fallback and supply whole-program evidence
    And registry-only .php contexts are eligible for per-file checks and supply no whole-program code evidence
    And reference analysis also receives raw .html and .htm templates and .css stylesheets
    And role analysis receives declaration equal to NOTHING
    And the result concatenates reference, role, and auth findings in that order

  # hd: python/honest-check/honest-check.hd::grammar_for_path
  Scenario: grammar_for_path
    Given path: str is "src/check.js" on one call and "src/check.unrecognized" on another
    When grammar_for_path is called
    Then it returns "javascript" for "src/check.js" and "python" for "src/check.unrecognized".

  # hd: python/honest-check/honest-check.hd::root_of
  Scenario: root_of
    Given tree: ParsedTree is the recovered tree returned by honest_parse.parse for b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n' with grammar "python"
    When root_of is called
    Then it returns the exact tree.root_node, a module node with has_error true and full half-open byte span [0, 53).
    And the root retains the ERROR node at [44, 52).

  # hd: python/honest-check/honest-check.hd::empty_rule_config
  Scenario: empty_rule_config
    Given no input to empty_rule_config and a Python root for b"pass\n"
    When empty_rule_config is called
    Then type(result) is dict and result == {}
    When assemble_context is called with the root, b"pass\n", "pkg/first.py", and result
    Then the assembled rule_config is exactly {"HC-OR003": {"min_run": 3}}
    And result still equals {}

  # hd: python/honest-check/honest-check.hd::parsed_exception_names
  Scenario: parsed_exception_names
    Given the original initializer bytes raw are (b"class DirectError(Exception): pass\r\n" b"from .errors import LocalError as PublicError\r\n" b"class Plain: pass\r\n" b'__all__ = ["DirectError", "PublicError", "Plain"]\r\n')
    And the original context is built from raw at "pkg/__init__.py" and the normalized context is built independently from raw.replace(b"\r\n", b"\n") at "exports.py"
    And initializer: ExportInputs is built by calling export_inputs with the original and normalized contexts in that order
    And contexts: list<CheckContext> contains the original initializer context and the context for b"class LocalError(Exception): pass\n" at "pkg/errors.py"
    When parsed_exception_names is called directly with contexts and initializer
    Then it returns exactly {"DirectError", "PublicError"}
    When parsed_exception_names is called with only the package initializer context in contexts replaced by one built from raw.replace(b"\r\n", b"\n") at "pkg/__init__.py", using the same initializer
    Then it returns exactly {"DirectError"}

  # hd: python/honest-check/honest-check.hd::parsed_exception_names
  Scenario: parsed_exception_names returns the empty set when no names are advertised
    Given contexts: list<CheckContext> contains only the Python context built at "pkg/__init__.py" from each raw byte case, b"class DirectError(Exception): pass\r\n" and b"class DirectError(Exception): pass\r\n__all__ = []\r\n"
    And initializer: ExportInputs is built for each case with that original context, a context independently built from raw.replace(b"\r\n", b"\n") at "exports.py", and no invalid-list diagnostic location
    When parsed_exception_names is called
    Then each case returns exactly set()

  # hd: python/honest-check/honest-check.hd::_code_functions
  Scenario: _code_functions
    Given contexts: list<CheckContext>
    When _code_functions is called
    Then Indexes code function definitions by name across the package, retaining each definition's own source context for crossing diagnostics.

  # hd: python/honest-check/honest-check.hd::_first_ctx
  Scenario: _first_ctx
    Given contexts: list<CheckContext>
    When _first_ctx is called
    Then Returns the first supplied context for anchoring a package finding, or NOTHING for an empty package.

  # hd: python/honest-check/honest-check.hd::_called_names_in
  Scenario: _called_names_in
    Given ctx: CheckContext and fdef: Node
    When _called_names_in is called
    Then Returns the statically recognizable call names within fdef, using its own context for node text. Unrecognized call targets contribute no name.

  # hd: python/honest-check/honest-check.hd::_route_map
  Scenario: _route_map arms on an intact definition and keeps complete recovered routes
    Given the supplied Python context inputs are the following in order
    And the context input at "routes.ts" has bytes b'def route_table():\n    return [{"method": "GET", "path": "/items/{id}"}]\nbroken =\n'
    And each context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    And the routes.ts root has has_error true
    When _route_map is called with that sole context
    Then it returns exactly {"armed": True, "patterns": {("GET", "/items/{}")}}
    When _route_map is called with only the Python context for b'def route_table(): return []\n' at "routes.ts"
    Then it returns exactly {"armed": True, "patterns": set()}
    Given the recovered Python context at "routes.ts" is assembled from these bytes b'def route_table():\n    return [{"method": "GET", "path": "/items/{id}"}, {"method": "DELETE", "path": }, {"method": "POST", "path": "/items/{id}"}]\n'
    And the root has has_error true
    When _route_map is called with that sole context
    Then it returns exactly {"armed": True, "patterns": {("GET", "/items/{}"), ("POST", "/items/{}")}}
    When _route_map is called with only the Python fallback context at "routes.ts" for b'def route_table():\n', whose body has no statements
    Then it returns exactly {"armed": False, "patterns": set()}
    When _route_map is called with only the Python fallback context at "routes.ts" for b'def route_table(:\n    return [{"method":"GET","path":"/items"}]\n', whose damaged header has a recovered complete body
    Then it returns exactly {"armed": False, "patterns": set()}

  # hd: python/honest-check/honest-check.hd::_role_entries
  Scenario: _role_entries retains ordered definitions and their owning contexts
    Given the supplied Python context inputs are the following in order
    And the context input at "pkg/entry" has bytes b'def run(kind): return handlers[kind]\n'
    And the context input at "pkg/work.py" has bytes b'# caf\xc3\xa9\ndef picked(): pass\ndef stranded(): pass\nhandlers = {"only": picked, "literal": 1}\nunused = {"x": stranded}\nbroken =\n'
    And each context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    And pkg/entry has a clean root and pkg/work.py has a root with has_error true
    When _role_entries is called with those contexts
    Then it returns exactly these entries in order, each with its definition node from the supplied root and its corresponding supplied context
    And the next entry is `run` at `pkg/entry` with half-open definition byte span `[0, 36)`
    And the next entry is `picked` at `pkg/work.py` with half-open definition byte span `[8, 26)`
    And the next entry is `stranded` at `pkg/work.py` with half-open definition byte span `[27, 47)`

  # hd: python/honest-check/honest-check.hd::_referenced_names_in
  Scenario: _referenced_names_in finds the identifier that links run to handlers
    Given the supplied Python context inputs are the following in order
    And the context input at "pkg/entry" has bytes b'def run(kind): return handlers[kind]\n'
    And each context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    When _referenced_names_in is called with the supplied context and the run definition from its root
    Then it returns exactly {"run", "kind", "handlers"}

  # hd: python/honest-check/honest-check.hd::_roled_names
  Scenario: _roled_names takes the role root from the supplied declaration
    Given the supplied Python context inputs are the following in order
    And the context input at "pkg/entry" has bytes b'def run(kind): return handlers[kind]\n'
    And the context input at "pkg/work.py" has bytes b'# caf\xc3\xa9\ndef picked(): pass\ndef stranded(): pass\nhandlers = {"only": picked, "literal": 1}\nunused = {"x": stranded}\nbroken =\n'
    And each context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    And pkg/entry has a clean root and pkg/work.py has a root with has_error true
    And entries are the run, picked, and stranded entries collected by _role_entries from those contexts
    And declaration is read with honest_design.read_hd from "module demo\n  layer correctness\n  fn run : (kind: str) -> int\n"
    When _roled_names is called with entries and declaration
    Then it returns exactly {"run"}
    When _roled_names is called with the same entries and declaration equal to NOTHING
    Then it returns exactly set()

  # hd: python/honest-check/honest-check.hd::role_names
  Scenario: role_names supplies all known function names for dispatch analysis
    Given the supplied Python context inputs are the following in order
    And the context input at "pkg/entry" has bytes b'def run(kind): return handlers[kind]\n'
    And the context input at "pkg/work.py" has bytes b'# caf\xc3\xa9\ndef picked(): pass\ndef stranded(): pass\nhandlers = {"only": picked, "literal": 1}\nunused = {"x": stranded}\nbroken =\n'
    And each context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    And pkg/entry has a clean root and pkg/work.py has a root with has_error true
    And entries are the run, picked, and stranded entries collected by _role_entries from those contexts
    When role_names is called with entries
    Then it returns exactly {"run", "picked", "stranded"}

  # hd: python/honest-check/honest-check.hd::_dispatch_tables
  Scenario: _dispatch_tables unions qualifying targets across colliding table names
    Given the supplied Python context inputs are the following in order
    And the context input at "pkg/entry" has bytes b'def run(kind): return handlers[kind]\n'
    And the context input at "pkg/work.py" has bytes b'# caf\xc3\xa9\ndef picked(): pass\ndef stranded(): pass\nhandlers = {"only": picked, "literal": 1}\nunused = {"x": stranded}\nbroken =\n'
    And each context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    And pkg/entry has a clean root and pkg/work.py has a root with has_error true
    When _dispatch_tables is called with those contexts and names equal to {"run", "picked", "stranded"}
    Then it returns exactly {"handlers": {"picked"}, "unused": {"stranded"}}
    Given two Python contexts prepared the same way from b'handlers = {"a": picked}\n' at "pkg/first.py" and b'handlers = {"b": stranded, "literal": 1}\n' at "pkg/second.py", in that order
    When _dispatch_tables is called with the two collision contexts and names equal to {"picked", "stranded"}
    Then it returns exactly {"handlers": {"picked", "stranded"}}

  # hd: python/honest-check/honest-check.hd::_dispatch_tables
  Scenario: _dispatch_tables omits a named dictionary with zero known targets
    Given contexts: list[CheckContext] contains one Python context and names: set[str] is {"picked"}
    And the context input at "pkg/ignored.py" has bytes b'def picked(): pass\nignored = {"entry": unknown}\n'
    And the context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    And its root has has_error false
    When _dispatch_tables is called
    Then it returns exactly {}
    Given contexts: list[CheckContext] contains one Python context prepared the same way and names: set[str] is {"picked"}
    And the context input at "pkg/ignored.py" has bytes b'def picked(): pass\nignored = {"entry": picked}\n'
    And its root has has_error false
    When _dispatch_tables is called
    Then it returns exactly {"ignored": {"picked"}}

  # hd: python/honest-check/honest-check.hd::_call_graph
  Scenario: _call_graph connects direct calls and referenced dispatch tables
    Given app.py contains b"def run():\n    helper()\n    unknown()\n    return routes['ok']\n\ndef helper(): pass\n"
    And target.py contains b"def picked(): pass\ndef stranded(): pass\n"
    And entries are the top-level definitions from those contexts and tables is {"routes": {"picked"}}
    When _call_graph is called with entries and tables
    Then the graph is exactly {"run": {"helper", "dispatch:routes"}, "helper": set(), "picked": set(), "stranded": set(), "dispatch:routes": {"picked"}}

  # hd: python/honest-check/honest-check.hd::_reachable
  Scenario: _reachable follows a dispatch path through a cycle
    Given roots is {"run", "external"} and graph is {"run": {"dispatch:routes"}, "dispatch:routes": {"picked"}, "picked": {"run"}, "stranded": set()}
    When _reachable is called with roots and graph
    Then it returns exactly {"run", "external", "dispatch:routes", "picked"}

  # hd: python/honest-check/honest-check.hd::_emit_orphans
  Scenario: _emit_orphans follows cross-file dispatch and anchors the unreachable definition
    Given the supplied Python context inputs are the following in order
    And the context input at "pkg/entry" has bytes b'def run(kind): return handlers[kind]\n'
    And the context input at "pkg/work.py" has bytes b'# caf\xc3\xa9\ndef picked(): pass\ndef stranded(): pass\nhandlers = {"only": picked, "literal": 1}\nunused = {"x": stranded}\nbroken =\n'
    And each context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    And pkg/entry has a clean root and pkg/work.py has a root with has_error true
    And entries are the run, picked, and stranded entries collected by _role_entries from those contexts
    When _emit_orphans is called with those contexts, entries, and roled equal to {"run"}
    Then it returns exactly this diagnostic
    And the finding has rule_id `HC-R001`, severity `error`, source_location `pkg/work.py:3:1`, message `orphan function: no role, not reachable`, context `def stranded(): pass`, and fixable `False`

  # hd: python/honest-check/honest-check.hd::_references_actor
  Scenario: _references_actor requires an actor identifier reference in the body
    Given the supplied Python context inputs are the following in order
    And the context input at "svc/links.py" has bytes b'# caf\xc3\xa9\n@link(authorizes=True)\ndef clean(actor): return actor\n@link(authorizes=True)\ndef gated(request): return "actor"\n@link(authorizes=False)\ndef ordinary(request): return request\nbroken =\n'
    And each context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    And the svc/links.py root has has_error true
    And clean and gated are the entries collected by _authorizing_links from that context
    When _references_actor is called separately with clean and gated
    Then it returns True for clean and False for gated
    Given a second Python context at svc/links.py prepared with the same bytes except that def gated(request): return "actor" is replaced by def gated(actor): return request
    And its root has has_error true
    When _references_actor is called with the gated entry from the second context
    Then it returns False for the parameter-only occurrence

  # hd: python/honest-check/honest-check.hd::_authorizing_links
  Scenario: _authorizing_links retains authorizing definitions from a recovered root
    Given the supplied Python context inputs are the following in order
    And the context input at "svc/links.py" has bytes b'# caf\xc3\xa9\n@link(authorizes=True)\ndef clean(actor): return actor\n@link(authorizes=True)\ndef gated(request): return "actor"\n@link(authorizes=False)\ndef ordinary(request): return request\nbroken =\n'
    And each context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    And the svc/links.py root has has_error true
    When _authorizing_links is called with the supplied context
    Then it returns exactly these entries in order, each with its definition node from the supplied root and the supplied context
    And the next entry is `clean` with half-open definition byte span `[31, 61)`
    And the next entry is `gated` with half-open definition byte span `[85, 119)`

  # hd: python/honest-check/honest-check.hd::check_parsed_roles
  Scenario: check_parsed_roles reaches a recovered function through a cross-file dispatch table
    Given the supplied Python context inputs are the following in order
    And the context input at "pkg/entry" has bytes b'def run(kind): return handlers[kind]\n'
    And the context input at "pkg/work.py" has bytes b'# caf\xc3\xa9\ndef picked(): pass\ndef stranded(): pass\nhandlers = {"only": picked, "literal": 1}\nunused = {"x": stranded}\nbroken =\n'
    And each context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    And pkg/entry has a clean root and pkg/work.py has a root with has_error true
    And declaration is read with honest_design.read_hd from "module demo\n  layer correctness\n  fn run : (kind: str) -> int\n"
    When check_parsed_roles is called with contexts and declaration
    Then it returns exactly this diagnostic
    And the finding has rule_id `HC-R001`, severity `error`, source_location `pkg/work.py:3:1`, message `orphan function: no role, not reachable`, context `def stranded(): pass`, and fixable `False`
    And the declaration roots run, which reaches picked through handlers across files
    When check_parsed_roles is called with the same contexts and declaration equal to NOTHING
    Then it returns exactly []

  # hd: python/honest-check/honest-check.hd::check_parsed_auth
  Scenario: check_parsed_auth uses recovered provider and actor body evidence
    Given the supplied Python context inputs are the following in order
    And the context input at "svc/provider.ts" has bytes b'register_auth_provider(provider)\nbroken =\n'
    And the context input at "svc/links.py" has bytes b'# caf\xc3\xa9\n@link(authorizes=True)\ndef clean(actor): return actor\n@link(authorizes=True)\ndef gated(request): return "actor"\n@link(authorizes=False)\ndef ordinary(request): return request\nbroken =\n'
    And each context uses read_parsed_tree with "python", root_of, and assemble_context with the original bytes, path, and empty_rule_config()
    And both roots have has_error true
    When check_parsed_auth is called with contexts
    Then it returns exactly one diagnostic with rule_id "HC-A002", severity "error", source_location "svc/links.py:5:1", message "actor trusted from request input instead of the boundary", context equal to `def gated(request): return "actor"`, and fixable False
    When check_parsed_auth is called after removing only svc/provider.ts from contexts
    Then it returns exactly one diagnostic with rule_id "HC-A001", severity "warning", source_location "svc/links.py:3:1", message "no AuthProvider registered; actor-using operations are unverifiable", context equal to `def clean(actor): return actor`, and fixable False
    Given the original contexts with svc/links.py rebuilt from the same bytes except that def gated(request): return "actor" is replaced by def gated(actor): return request
    And the modified svc/links.py root has has_error true
    When check_parsed_auth is called with the two contexts in their original order
    Then it returns exactly one diagnostic with rule_id "HC-A002", severity "error", source_location "svc/links.py:5:1", message "actor trusted from request input instead of the boundary", context equal to `def gated(actor): return request`, and fixable False

  # hd: python/honest-check/honest-check.hd::_collect_locals
  Scenario: _collect_locals
    Given import_node: Node
    When _collect_locals is called
    Then Reads the import specifiers beneath the JavaScript import statement. Returns the local spellings bound to collect, including aliases, for the honest-dom import scan.

  # hd: python/honest-check/honest-check.hd::_language
  Scenario: _language
    Given ctx: CheckContext
    When _language is called
    Then it returns the selected grammar for the context path or Python on a suffix miss for a direct-call context.

  # hd: python/honest-check/honest-check.hd::_annotation_identifiers
  Scenario: _annotation_identifiers
    Given annotation: Node
    When _annotation_identifiers is called
    Then Returns identifier spellings in a supplied return annotation, including the annotation itself when it is a bare identifier.

  # hd: python/honest-check/honest-check.hd::_has_approved_base
  Scenario: _has_approved_base
    Given cls: Node
    When _has_approved_base is called
    Then In a Python class_definition, identify whether the superclasses argument list contains a direct identifier with one of the agreed Python spellings TypedDict, Protocol, ABC or Exception (§HC-P003, §5.3). A keyword argument, dictionary splat, qualified expression or unresolved alias supplies no approved direct spelling.

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all preserves raw backslashes and decodes ordinary escapes
    Given export_context: CheckContext built over normalized exports.py bytes `br'__all__ = [r"\n", "\n", "\xff"]' + b"\n"`
    When _read_all is called
    Then it returns exactly {"\\n", "\n", "ÿ"}, where the raw value is a backslash followed by n and the ordinary escape is one newline

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all rejects nonliteral string expressions and bytes
    Given export_context: CheckContext built over normalized exports.py bytes `b'__all__ = [f"{name}"]\n'` or `b'__all__ = [b"name"]\n'` in separate cases. The separate positive control uses only `b'__all__ = ["read"]\n'` in the same normalized exports.py context
    When _read_all is called
    Then each rejection case returns NOTHING, and the positive control returns `{"read"}`

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all rejects a malformed escape in a listed string
    Given export_context: CheckContext built over normalized exports.py bytes `br'__all__ = ["\xZ1"]' + b"\n"`. The separate positive control uses only `b'__all__ = ["read"]\n'` in the same normalized exports.py context
    When _read_all is called
    Then the rejection case returns NOTHING because the listed string cannot be decoded, and the positive control returns `{"read"}`

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all rejects a non-UTF-8 byte inside a listed string
    Given export_context: CheckContext built over normalized exports.py bytes `b'__all__ = ["\xff"]\n'` with no encoding declaration. The separate positive control uses only `b'__all__ = ["read"]\n'` in the same normalized exports.py context
    When _read_all is called
    Then the rejection case returns NOTHING because the invalid source byte makes the advertised string uncertain, and the positive control returns `{"read"}`

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all rejects a literal list with a competing import binding
    Given export_context: CheckContext built over normalized exports.py bytes beginning with `b'__all__ = ["read"]\n'` and followed in separate cases by `b"import __all__.nested\n"` or `b"from names import other as __all__\n"`. The separate positive control uses only `b'__all__ = ["read"]\n'` in the same normalized exports.py context
    When _read_all is called
    Then each rejection case returns NOTHING because the import also binds __all__, and the positive control returns `{"read"}`

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::_read_all
  Scenario: _read_all keeps a literal list when an import comment mentions its name
    Given export_context: CheckContext built over normalized exports.py bytes `b'__all__ = ["read"]\nfrom names import (\n    # __all__\n    other,\n)\n'`
    When _read_all is called
    Then it returns exactly {"read"}

  # spec: HC-REF005 (as cited by the declaration)
  # hd: python/honest-check/honest-check.hd::parsed_exception_names
  Scenario: parsed_exception_names verifies a parenthesized import alias with a comment
    Given contexts: list<CheckContext> contains the Python context at "pkg/__init__.py" for `b'from .errors import (\n    # explanatory comment\n    LocalError as PublicError,\n)\n__all__ = ["PublicError"]\n'` and the Python context at "pkg/errors.py" for `b"class LocalError(Exception): pass\n"`
    And initializer: ExportInputs carries the original initializer context and an independent "exports.py" context over the same bytes, with no invalid-list diagnostic location
    When parsed_exception_names is called
    Then it returns exactly {"PublicError"}
