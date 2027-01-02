Feature: honest-access RBAC, hierarchical reach, route and mutation guards

  Scenario: check_user_status allows active and denies inactive or archived
    Given status "active" and status "inactive"
    When check_user_status is called
    Then active succeeds and inactive returns Fault account_inactive

  Scenario: resolve_start_route picks declared startRoute or fallback
    Given principal with startRoute "/dashboard"
    When resolve_start_route is called
    Then "/dashboard" is returned

  Scenario: expand_org_descendants traverses multi-level org hierarchy
    Given org nodes root -> region -> branch
    When expand_org_descendants is called from root
    Then all three node IDs are returned

  Scenario: resolve_principal_permissions unions permissions across grants
    Given user grants and role definitions
    When resolve_principal_permissions is called
    Then sorted unique permissions are returned

  Scenario: resolve_grant_resources evaluates all five reach kinds
    Given root, subtree, owned, assigned, and workspace grants
    When resolve_grant_resources is called
    Then matching resource IDs are returned and unknown reach returns no_match

  Scenario: resolve_reachable_resources filters grants by required permission
    Given multiple grants for a user
    When resolve_reachable_resources is called
    Then sorted reachable resource IDs are returned

  Scenario: guard_route allows permitted users and denies or redirects others
    Given an active user and required permission
    When guard_route is called
    Then allowed reflects permission membership

  Scenario: guard_mutation enforces reach level for mutate_owned and manage_root
    Given an assigned reach grant attempting mutate_owned
    When guard_mutation is called
    Then Fault reach_insufficient is returned

  Scenario: verify_live_grants revokes stale session grants versions
    Given session version 1 and live version 2
    When verify_live_grants is called
    Then Fault grants_version_stale is returned

  Scenario: filter_records_by_resources restricts records to reachable resources
    Given records with resourceId and reachable IDs
    When filter_records_by_resources is called
    Then only reachable records are returned
