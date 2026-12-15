Feature: Interactions in server-rendered tabs, dialogs and menus

  Scenario: ownedControls respects nested component ownership
    Given controls matching the widget selector
    When a control has a different nearest component
    Then it is excluded from the widget's controls

  Scenario: eventControl finds the control that owns a click on its label
    Given a button containing a label and a nested component
    When the label or nested component receives an event
    Then the button handles only the label's event

  Scenario: navigationTarget wraps on the widget's axis
    Given an ordered list of controls
    When an arrow, Home or End is pressed on a control
    Then the destination wraps or jumps to the requested end

  Scenario: tabsHandle recognizes selection and navigation
    Given a tab group with button tabs
    When a tab receives a click or a horizontal navigation key
    Then the group requests selection and suppresses only the navigation key default

  Scenario: selectTab links selection to panel visibility
    Given tabs with aria-controls identifying server-rendered panels
    When one tab is selected
    Then only it receives focus, selection and a tab stop, and only its panel is shown

  Scenario: modalHandle reflects dialog visibility
    Given a native dialog with a declarative opener
    When a toggle event follows opening or dismissal
    Then aria-hidden reflects the current open state

  Scenario: dropdownHandle reflects popover visibility
    Given a menu with a native popover trigger
    When a toggle follows activation or light dismissal
    Then aria-hidden reflects whether the popover is open

  Scenario: menuNavigation moves focus among enabled menu buttons
    Given an enhanced dropdown
    When a vertical navigation key is pressed on an item
    Then the destination receives focus and the key default is prevented
