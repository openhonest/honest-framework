Feature: Python Gherkin CLI input and output

  Scenario: _read_feature_paths delegates the requested path to feature discovery
    Given a path supplied to the CLI
    When the discovery reader runs
    Then it returns the discovery module's answer unchanged

  Scenario: _resolve_feature_paths coordinates discovery and ordering
    Given a path targeted by feature discovery
    When the discovery operation runs
    Then it reads and orders the admissible feature paths

  Scenario: _read_clock_seconds reads the raw monotonic clock sample
    Given the CLI engine needs a clock sample
    When the clock reader runs
    Then it returns the monotonic clock's value in seconds

  Scenario: _read_feature_candidates snapshots the candidate feature paths
    Given a file, directory, or missing path
    When the filesystem reader runs
    Then it returns the directory paths or whether the input names a regular file

  Scenario: _ordered_feature_paths selects and orders admissible paths
    Given paths collected by the reader
    When the paths are normalized
    Then the feature paths are returned in order or rejected

  Scenario: _report_summary formats a feature report
    Given the source path and step totals
    When the report summary is prepared
    Then it names the source and both totals on one line

  Scenario: _write_summary writes the prepared line to stdout
    Given a prepared summary line
    When the stdout writer runs
    Then it writes exactly that line

  Scenario: _present_report coordinates report formatting and output
    Given a report supplied by a library caller
    When the summary operation runs
    Then it writes the prepared summary to stdout
