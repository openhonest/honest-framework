Feature: Formatting through the shared DOM observer

  Scenario: subscribeFormat initializes and tracks declarative format bindings
    Given a document, the shared observer bus, and a clock
    When subscribeFormat subscribes and the bus delivers additions and hf-* attribute changes
    Then it scans the document once, formats new elements and descendants, re-formats changed elements, and returns the bus unsubscribe
