Feature: Honest Dispatch callback execution

  Scenario: _run_dispatch resumes delivery with each observed callback result
    Given an adapter whose recipient, payload and transport callbacks record their calls
    When the caller delivers a valid packet
    Then the callbacks run once each in delivery order and the caller receives the transport receipt

  Scenario: _run_dispatch yields the completed delivery result
    Given a malformed packet that requires no adapter callback
    When the caller delivers the packet
    Then the caller receives the invalid packet fault and the adapter sees no calls

  Scenario: dispatch_packet orders adapter checks before transport
    Then the transport is requested only after the recipient and payload are accepted

  Scenario: execute_plan retains an outcome per input packet
    Then outcomes include accepted and refused packets in input order

  Scenario: verify_adapter observes every declared fixture class
    Then the report contains one verdict for each fixture class in order
