Feature: Python Render filesystem outcomes

  Scenario: _read_text returns source text or its filesystem error
    Given a source path
    When the reader opens and reads the source
    Then it returns the original text or filesystem error

  Scenario: _read_outcome records text or a read error
    Given a raw source read result
    When the result is recorded
    Then the read outcome retains its text or error detail

  Scenario: _read_source_outcome coordinates the file read and outcome conversion
    Given a path to read
    When the read outcome operation runs
    Then it reads the file and returns the corresponding outcome

  Scenario: _write_text reports the destination's raw write result
    Given a prepared document and destination
    When the writer attempts the write
    Then it returns the original filesystem error or the successful driver result

  Scenario: _write_outcome records success or a write error
    Given a failed or successful destination write
    When the result is recorded
    Then the write outcome retains any filesystem error detail

  Scenario: _write_document_outcome coordinates the destination write and outcome conversion
    Given a prepared document and destination
    When the write outcome operation runs
    Then it writes the document and returns the corresponding outcome

  Scenario: _defer_truncation clears only the truncation flag
    Given the flags provided for opening a protected destination
    When the truncation flag is cleared
    Then the descriptor can be inspected before a distinct regular file is truncated
