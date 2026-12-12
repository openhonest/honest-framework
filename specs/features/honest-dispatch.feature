Feature: Honest Dispatch last-mile delivery
  Delivery uses an explicitly registered adapter and accounts for every packet.

  Scenario: dispatch_fault returns the classified bare failure
    Given an application using the declared dispatch contract
    When it exercises dispatch_fault
    Then A delivery failure follows its declared retry classification.

  Scenario: empty_registry starts with an empty value registry
    Given an application using the declared dispatch contract
    When it exercises empty_registry
    Then Independent applications can start with empty registries.

  Scenario: adapter_is_valid checks the required adapter contract
    Given an application using the declared dispatch contract
    When it exercises adapter_is_valid
    Then A channel must supply its exact name, recognizer, validators and delivery call.

  Scenario: register_channel registers without mutating either registry
    Given an application using the declared dispatch contract
    When it exercises register_channel
    Then Registration rejects malformed adapters and duplicate channel names.

  Scenario: registered_channel returns the exact channel or nothing
    Given an application using the declared dispatch contract
    When it exercises registered_channel
    Then Channel lookup uses exact names without fallback.

  Scenario: registered_channels returns the registered channel set
    Given an application using the declared dispatch contract
    When it exercises registered_channels
    Then The registered channel names describe the registry value.

  Scenario: packet_is_valid admits only structurally valid packets
    Given an application using the declared dispatch contract
    When it exercises packet_is_valid
    Then Required identifiers and structured payload must be supplied by the caller.

  Scenario: checked_outcome checks the adapter outcome against the packet
    Given an application using the declared dispatch contract
    When it exercises checked_outcome
    Then The boundary admits only matching receipts and classified adapter faults.

  Scenario: invoke_adapter contains callback exceptions at the boundary
    Given an application using the declared dispatch contract
    When it exercises invoke_adapter
    Then An unhandled callback exception becomes a framework adapter fault.

  Scenario: dispatch_packet applies the ordered delivery checks
    Given an application using the declared dispatch contract
    When it exercises dispatch_packet
    Then The packet reaches the adapter only after its recipient and payload pass.

  Scenario: deliver hands a single packet to delivery
    Given an application using the declared dispatch contract
    When it exercises deliver
    Then Single-packet delivery returns a receipt or a bare fault.

  Scenario: deliver_plan runs every delivery independently in order
    Given an application using the declared dispatch contract
    When it exercises deliver_plan
    Then Plan delivery preserves order and accounts for every input.

  Scenario: execute_plan collects all independent outcomes
    Given an application using the declared dispatch contract
    When it exercises execute_plan
    Then A failed packet leaves the other packets eligible for delivery.

  Scenario: dispatch_honesty reports the adapter fixture outcomes
    Given an application using the declared dispatch contract
    When it exercises dispatch_honesty
    Then An adapter must pass all five observable fixture classes.

  Scenario: verify_adapter checks the outcomes of all five fixtures
    Given an application using the declared dispatch contract
    When it exercises verify_adapter
    Then Verification rejects framework adapter errors and preflight sends.
