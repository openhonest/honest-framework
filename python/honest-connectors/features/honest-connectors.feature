Feature: honest-connectors feed freshness, field presence, and quarantine routing

  Scenario: evaluate_feed_freshness rejects missing as_of_epoch instead of defaulting to 0
    Given a feed_meta missing as_of_epoch
    When evaluate_feed_freshness is called
    Then Fault as_of_epoch_missing is returned

  Scenario: classify_field_presence deduplicates required fields
    Given a record and required_fields ["a", "a"]
    When classify_field_presence is called
    Then present is ["a"] with no duplicates

  Scenario: route_uncovered_records matches integer and string IDs consistently
    Given record id "456" and master_ids [456]
    When route_uncovered_records is called
    Then matched_count is 1 and quarantined_count is 0

  Scenario: process_feed_snapshot evaluates freshness before routing records
    Given a complete feed snapshot request
    When process_feed_snapshot is called
    Then freshness and routing summaries are returned
