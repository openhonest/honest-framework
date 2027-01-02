Feature: honest-files pure upload validation, scan transitions, and HMAC signed access

  Scenario: sniff_magic_bytes detects PDF and rejects unknown bytes
    Given a PDF magic-byte header "255044462d"
    When sniff_magic_bytes is called
    Then mime_type is "application/pdf"

  Scenario: validate_upload_intake quarantines safe upload and rejects path traversal
    Given a safe PDF upload request within max_bytes
    When validate_upload_intake is called
    Then status is "quarantined" and traversal filenames return Fault filename_invalid

  Scenario: evaluate_scan_transition only activates quarantined records and propagates Faults
    Given a quarantined file record and verdict "clean"
    When evaluate_scan_transition is called
    Then status becomes "active" and non-quarantined or Fault records are rejected

  Scenario: issue_signed_access requires strict True has_reach and signs HMAC-SHA256 token
    Given an active file record and signing_key
    When issue_signed_access is called with has_reach True
    Then a keyed v1.<expires_at>.<hmac_sha256> token is returned and string "false" is denied

  Scenario: process_file_lifecycle runs intake, scan, and signed access end to end
    Given a complete valid upload, scan verdict, and access request
    When process_file_lifecycle is called
    Then allowed is True with a valid signed_token
