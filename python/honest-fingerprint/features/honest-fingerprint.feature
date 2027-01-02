Feature: honest-fingerprint canonical JSON hashing and UTC visit ledger

  Scenario: canonicalize_record produces deterministic JSON and rejects NaN or sets
    Given a valid mapping with required keys
    When canonicalize_record is called
    Then sorted compact JSON is returned and NaN or set values return Fault payload_value_invalid

  Scenario: compute_fingerprint computes exact sha256 and sha512 digests
    Given a valid record and algo "sha256"
    When compute_fingerprint is called
    Then the exact 64-char sha256 hex digest is returned

  Scenario: verify_fingerprint confirms matching digest and flags tampering
    Given a valid record and its expected sha256 digest
    When verify_fingerprint is called
    Then verified is True and mismatched digests return Fault fingerprint_mismatch

  Scenario: record_visit_entry validates ISO-8601 UTC timestamps and closed outcomes
    Given an empty ledger and a valid UTC visit event
    When record_visit_entry is called
    Then a new ledger copy is returned and non-UTC timestamps return Fault timestamp_invalid
