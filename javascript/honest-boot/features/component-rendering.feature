Feature: Boot component observation

  Scenario: querySubtree includes the matching root and its matching descendants
    Given a subtree including nested rendered components
    When querySubtree reads honest attributes and component identities
    Then activation initializes the matching subtree and emits a separate rendered event for every component root
