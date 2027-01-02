Feature: honest-export RFC-4180 CSV serialization and PDF export packaging

  Scenario: validate_export_spec checks slugs, date_stamp, format, and columns
    Given a valid CSV export spec
    When validate_export_spec is called
    Then status is "valid" with canonical filename

  Scenario: escape_csv_cell escapes RFC-4180 special characters and turns None into empty string
    Given a cell with commas and quotes and a None cell
    When escape_csv_cell is called
    Then quotes are doubled and None returns empty string

  Scenario: serialize_csv_rows produces clean CSV without literal None strings
    Given columns and rows with a missing key
    When serialize_csv_rows is called
    Then missing values serialize as empty cells

  Scenario: build_export_package enforces exact filtered row count
    Given a CSV spec and matching row count
    When build_export_package is called
    Then a packaged CSV export payload is returned
