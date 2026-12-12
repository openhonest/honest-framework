Feature: Organism registration

  Scenario: registerOrganisms mounts validated styles and registrations with teardown
    Given explicitly discovered organism descriptors and a host
    When registerOrganisms validates them and mounts their scoped styles and routes
    Then duplicate blocks in the batch or the host registry and invalid contracts fail before mounting
    And cleanup releases every successful acquisition in reverse order on failure or teardown
