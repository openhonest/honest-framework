Feature: honest-rules threshold validation, observation evaluation, and firing rollups

  Scenario: validate_rule_def enforces allowed metrics, closed operators, and finite numeric thresholds
    Given a rule with valid metric, operator, severity, and numeric threshold
    When validate_rule_def is called
    Then status is "valid" and non-numeric thresholds return Fault threshold_invalid

  Scenario: evaluate_rule rejects missing or None metrics instead of coercing to zero
    Given an lt rule and an observation missing the target metric
    When evaluate_rule is called
    Then Fault metric_missing is returned and fired is never True

  Scenario: summarize_firing_window validates clock and fired_epoch fields
    Given valid firings and non-negative now_epoch
    When summarize_firing_window is called
    Then 90d and 365d counts are returned and malformed firings return Fault firing_invalid

  Scenario: run_rule_batch propagates rule and clock faults
    Given rules and an invalid negative clock
    When run_rule_batch is called
    Then Fault invalid_clock is propagated cleanly
