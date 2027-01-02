Feature: honest-notices scheduled announcements, dismissals, and exception closures

  Scenario: evaluate_notice_window classifies scheduled, active, and expired windows
    Given a notice with start_epoch 100 and end_epoch 200
    When evaluate_notice_window is called at 100
    Then status is "active" and priority matches severity

  Scenario: dismiss_notice deduplicates ids and rejects None
    Given dismissed_ids ["n1"] and notice_id "n1"
    When dismiss_notice is called
    Then dismissed_ids is ["n1"] with count 1 and None returns Fault notice_id_missing

  Scenario: filter_visible_notices returns sorted active undismissed notices
    Given notices across severities and dismissed ids
    When filter_visible_notices is called
    Then only active undismissed notices are returned in priority order

  Scenario: record_exception_closure validates item_id, reason, justification, and actor_id
    Given a valid closure request
    When record_exception_closure is called
    Then status is "closed" and None item_id returns Fault item_id_missing
