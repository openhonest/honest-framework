Feature: DOM observation sources

  Scenario: matchesMutation identifies affected manifest elements
    Given a mutation within an observed element, or an added or removed subtree matching its selector
    When matchesMutation reads the record and selector
    Then it identifies the entry as affected and ignores unrelated records

  Scenario: notify batches affected keys through one scheduled frame
    Given several notifications for one manifest before a scheduled frame
    When notify records the affected keys
    Then the frame reads the current DOM once and reports those keys once unless the subscription was cancelled
