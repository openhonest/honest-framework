Feature: Honest State lookup refusals in Python

  # hd: python/honest-state/honest-state.hd::mutator_of
  Scenario: mutator_of returns a fault for an invalid state kind
    Given an input outside the state-kind vocabulary
    When mutator_of looks up its mutator
    Then it returns an invalid_state_kind fault with the input and allowed kinds

  # hd: python/honest-state/honest-state.hd::classify_dom_region
  Scenario: classify_dom_region returns a fault for an invalid source
    Given an input outside the region-source vocabulary
    When classify_dom_region looks up its classification
    Then it returns an invalid_region_source fault with the input and allowed sources
