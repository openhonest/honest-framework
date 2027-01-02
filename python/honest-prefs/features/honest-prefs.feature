Feature: honest-prefs user display preferences and strictly typed org settings

  Scenario: validate_user_prefs enforces closed appearance and density vocabularies
    Given valid user prefs with dark appearance and compact density
    When validate_user_prefs is called
    Then status is "valid" and unknown appearance returns Fault appearance_invalid

  Scenario: validate_org_setting strictly enforces boolean, integer, and enum types
    Given boolean value 1 or integer value 2.5 or None
    When validate_org_setting is called
    Then Fault setting_value_invalid is returned without crashing

  Scenario: apply_setting_change checks actor_id before validating value
    Given a change missing actor_id and with None value
    When apply_setting_change is called
    Then Fault actor_missing is returned
