Feature: honest-shell permission-filtered navigation, menus, staleness, and view state

  Scenario: filter_accessible_routes enforces list permissions and closed workspace sides
    Given routes, a list of granted permissions, and active_side "primary"
    When filter_accessible_routes is called
    Then matching routes are returned and string permissions return Fault permissions_invalid

  Scenario: evaluate_staleness flags newer server version and rejects negative or None versions
    Given client_version 1 and server_version 3
    When evaluate_staleness is called
    Then stale is True with delta 2 and None versions return Fault invalid_version

  Scenario: resolve_view_shell dispatches closed view states
    Given view state "ready"
    When resolve_view_shell is called
    Then show_content is True and unknown states return Fault view_state_invalid

  Scenario: filter_menu_entries prunes forbidden items and empty groups
    Given nested menu entries and granted permissions
    When filter_menu_entries is called
    Then only permitted menu entries and non-empty groups remain

  Scenario: build_shell_context handles first load with omitted versions
    Given a shell request without client_version or server_version
    When build_shell_context is called
    Then stale is False with no exception

  Scenario: is_menu_entry_allowed validates own and route permissions safely
    Given a menu entry requiring permission "view" and granted permissions ["view"]
    When is_menu_entry_allowed is called
    Then True is returned and malformed inputs return False

  Scenario: filter_single_menu_entry prunes unauthorized child entries
    Given a menu group with two child entries and one permitted child
    When filter_single_menu_entry is called
    Then only the permitted child remains in the group

